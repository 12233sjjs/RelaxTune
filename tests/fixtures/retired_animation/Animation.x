#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import <objc/runtime.h>
#import "Settings.h"
#import "AnimationSettings.h"

static __thread unsigned RTAnimationDepth;
static __thread unsigned RTPropertyAnimationDepth;
static __thread unsigned RTPropertyAnimationBlockDepth;
static __thread BOOL RTBypassingNestedDuration;
static __thread BOOL RTUnlockTransition;
static __thread BOOL RTWakeTransition;
static __thread unsigned RTFolderAnimationDepth;
static char RTLockSettingsKey;
static char RTFolderSettingsKey;
static Class RTFolderSettingsClass;
typedef NS_ENUM(NSInteger, RTLockSettingsKind) { RTWakeSettings = 1, RTUnlockSettings };

// A completion starts a new stage, even when UIKit finishes synchronously.
// Save state at invocation (not registration), so deferred callbacks cannot
// resurrect a stale forwarding scope. Leave folder/wake/unlock policy intact.
typedef struct {
    unsigned animationDepth;
    unsigned propertyDepth;
    unsigned propertyBlockDepth;
    BOOL bypassingNestedDuration;
} RTCompletionTimingState;

static RTCompletionTimingState RTBeginCompletionStage(void) {
    RTCompletionTimingState previous = {
        RTAnimationDepth, RTPropertyAnimationDepth, RTPropertyAnimationBlockDepth,
        RTBypassingNestedDuration
    };
    RTAnimationDepth = 0;
    RTPropertyAnimationDepth = 0;
    RTPropertyAnimationBlockDepth = 0;
    RTBypassingNestedDuration = NO;
    return previous;
}

static void RTRestoreCompletionStage(RTCompletionTimingState previous) {
    RTAnimationDepth = previous.animationDepth;
    RTPropertyAnimationDepth = previous.propertyDepth;
    RTPropertyAnimationBlockDepth = previous.propertyBlockDepth;
    RTBypassingNestedDuration = previous.bypassingNestedDuration;
}

typedef void (^RTUIKitCompletion)(BOOL);
static RTUIKitCompletion RTIndependentUIKitCompletion(RTUIKitCompletion completion) {
    if (!completion) return nil;
    return ^(BOOL finished) {
        RTCompletionTimingState previous = RTBeginCompletionStage();
        @try { completion(finished); }
        @finally { RTRestoreCompletionStage(previous); }
    };
}

typedef void (^RTPropertyCompletion)(UIViewAnimatingPosition);
static RTPropertyCompletion RTIndependentPropertyCompletion(RTPropertyCompletion completion) {
    if (!completion) return nil;
    return ^(UIViewAnimatingPosition position) {
        RTCompletionTimingState previous = RTBeginCompletionStage();
        @try { completion(position); }
        @finally { RTRestoreCompletionStage(previous); }
    };
}

typedef void (^RTPropertyAnimationsBlock)(void);
static RTPropertyAnimationsBlock RTCoreAnimationProtectedPropertyBlock(
        RTPropertyAnimationsBlock animations) {
    if (!animations) return nil;
    return ^{
        RTPropertyAnimationBlockDepth++;
        @try { animations(); }
        @finally { RTPropertyAnimationBlockDepth--; }
    };
}

static double RTCurrentAcceleration(void) {
    return atomic_load(RTUnlockTransition ? &RTUnlockAcceleration : &RTAnimationFactor);
}

// One decision per timing pair; never cache accessibility or preference state
// across calls. A zero level takes the original path, including SBF object identity.
static double RTActiveAnimationAcceleration(void) {
    if (RTWakeTransition || RTFolderAnimationDepth || !atomic_load(&RTEnabled) ||
        atomic_load(&RTAnimationExcluded)) return 0.0;
    if (RTUnlockTransition ? !atomic_load(&RTUnlockAnimations) : !atomic_load(&RTAnimations))
        return 0.0;
    double acceleration = RTCurrentAcceleration();
    if (!isfinite(acceleration) || acceleration <= 0.0 ||
        UIAccessibilityIsReduceMotionEnabled()) return 0.0;
    return acceleration;
}

static BOOL RTAnimationHooksActive(void) {
    return RTActiveAnimationAcceleration() > 0.0;
}

// FakeClockUp 1.0.0 documents a Core Animation duration hook and restores
// repeating animations to native timing. Here direct layer additions get a
// narrower, non-mutating treatment: only common one-shot CA animations outside
// UIKit/property timing scopes, and never SpringBoard-owned animation objects.
static BOOL RTCoreAnimationSystemExcluded;
static char RTCoreAnimationScaledKey;
static double RTCoreAnimationAcceleration(CAAnimation *animation) {
    if (!animation || RTCoreAnimationSystemExcluded || RTAnimationDepth ||
        RTPropertyAnimationDepth || RTPropertyAnimationBlockDepth ||
        RTBypassingNestedDuration || RTUnlockTransition ||
        RTWakeTransition || RTFolderAnimationDepth || !atomic_load(&RTEnabled) ||
        !atomic_load(&RTAnimations) || atomic_load(&RTAnimationExcluded) ||
        objc_getAssociatedObject(animation, &RTCoreAnimationScaledKey) ||
        [animation isKindOfClass:[CASpringAnimation class]] ||
        !([animation isKindOfClass:[CABasicAnimation class]] ||
          [animation isKindOfClass:[CAKeyframeAnimation class]] ||
          [animation isKindOfClass:[CATransition class]])) return 0.0;
    // Read repetition metadata before the preference/accessibility path. A
    // looping animation must retain its cadence (cursor blink, jiggle, etc.).
    if (animation.repeatCount != 0.0 || animation.repeatDuration != 0.0 ||
        !isfinite(animation.duration) || animation.duration < 0.12 ||
        animation.duration > 1.0) return 0.0;
    return RTActiveAnimationAcceleration();
}

static RTAnimationTiming RTResolvedTiming(NSTimeInterval duration, NSTimeInterval delay,
                                          BOOL ownsTiming) {
    RTAnimationTiming original = { duration, delay };
    if (!ownsTiming || !(duration >= 0.12 && duration <= 1.0)) return original;
    double acceleration = RTActiveAnimationAcceleration();
    return acceleration > 0.0 ? RTScaledTiming(duration, delay, acceleration) : original;
}

static RTAnimationTiming RTUIKitTiming(NSTimeInterval duration, NSTimeInterval delay,
                                      UIViewAnimationOptions options) {
    BOOL ownsTiming = !RTBypassingNestedDuration &&
        (RTAnimationDepth == 1 || (RTAnimationDepth > 1 &&
         (options & UIViewAnimationOptionOverrideInheritedDuration) != 0));
    return RTResolvedTiming(duration, delay, ownsTiming);
}

static NSTimeInterval RTPropertyDuration(NSTimeInterval duration) {
    return RTResolvedTiming(duration, 0.0, RTPropertyAnimationDepth == 0).duration;
}

static double RTNumberForKey(id object, NSString *key) {
    if (![object respondsToSelector:NSSelectorFromString(key)]) return 0.0;
    id value = [object valueForKey:key];
    return [value respondsToSelector:@selector(doubleValue)] ? [value doubleValue] : 0.0;
}

static void RTApply120FrameRate(id settings) {
    // Retained as a no-op so the timing paths are otherwise unchanged.
    // Only the imported ProMotion120 module now owns frame-rate policy.
    (void)settings;
}

static id RTObjectForKey(id object, NSString *key) {
    if (!object || ![object respondsToSelector:NSSelectorFromString(key)]) return nil;
    @try {
        return [object valueForKey:key];
    } @catch (__unused NSException *exception) {
        return nil;
    }
}

static id RTSmoothBSAnimationSettings(double duration, double delay, double speed,
                                      double acceleration, id timing) {
    static Class factoryClass;
    static dispatch_once_t once;
    dispatch_once(&once, ^{
        factoryClass = NSClassFromString(@"BSAnimationSettings");
    });
    id settings = RTCreateAnimationSettings(factoryClass, duration, delay, speed,
                                            acceleration, timing);
    RTApply120FrameRate(settings);
    return settings;
}

%group RTUIKitAnimations
%hook UIView
+ (void)animateWithDuration:(NSTimeInterval)duration animations:(void (^)(void))animations {
    if (!RTAnimationHooksActive()) {
        %orig(duration, animations);
        return;
    }
    [self animateWithDuration:duration delay:0 options:0
                   animations:animations completion:nil];
}
+ (void)animateWithDuration:(NSTimeInterval)duration animations:(void (^)(void))animations
                completion:(void (^)(BOOL))completion {
    if (!RTAnimationHooksActive()) {
        %orig(duration, animations, completion);
        return;
    }
    [self animateWithDuration:duration delay:0 options:0
                   animations:animations completion:completion];
}
+ (void)animateWithDuration:(NSTimeInterval)duration delay:(NSTimeInterval)delay
                   options:(UIViewAnimationOptions)options animations:(void (^)(void))animations
                completion:(void (^)(BOOL))completion {
    RTAnimationDepth++;
    @try {
        RTAnimationTiming timing = RTUIKitTiming(duration, delay, options);
        NSTimeInterval value = timing.duration;
        NSTimeInterval wait = timing.delay;
        %orig(value, wait, options, animations, RTIndependentUIKitCompletion(completion));
    } @finally { RTAnimationDepth--; }
}
+ (void)animateWithDuration:(NSTimeInterval)duration delay:(NSTimeInterval)delay
    usingSpringWithDamping:(CGFloat)damping initialSpringVelocity:(CGFloat)velocity
                   options:(UIViewAnimationOptions)options animations:(void (^)(void))animations
                completion:(void (^)(BOOL))completion {
    RTAnimationDepth++;
    BOOL wasBypassingNestedDuration = RTBypassingNestedDuration;
    @try {
        RTAnimationTiming timing = RTUIKitTiming(duration, delay, options);
        if (timing.duration == duration && timing.delay == delay) {
            // Native timing still owns a nesting scope. In particular, a short
            // or long parent must not turn inherited children into top-level calls.
            %orig(duration, delay, damping, velocity, options, animations,
                  RTIndependentUIKitCompletion(completion));
            return;
        }
        void (^forwardedAnimations)(void) = animations;
        if (animations) {
            forwardedAnimations = ^{
                BOOL bypass = RTBypassingNestedDuration;
                RTBypassingNestedDuration = wasBypassingNestedDuration;
                @try { animations(); }
                @finally { RTBypassingNestedDuration = bypass; }
            };
        }
        RTBypassingNestedDuration = YES;
        %orig(timing.duration, timing.delay, damping, velocity,
              options, forwardedAnimations, RTIndependentUIKitCompletion(completion));
    } @finally {
        RTBypassingNestedDuration = wasBypassingNestedDuration;
        RTAnimationDepth--;
    }
}
%end
%end

%group RTUnlockSpringHooks
%hook UIView
+ (void)_animateUsingSpringWithTension:(double)tension friction:(double)friction
                          interactive:(BOOL)interactive animations:(void (^)(void))animations
                           completion:(void (^)(BOOL))completion {
    if (RTAnimationDepth || !RTUnlockTransition || !RTAnimationHooksActive() || interactive ||
        !isfinite(tension) || tension <= 0 || !isfinite(friction) || friction <= 0) {
        %orig(tension, friction, interactive, animations, completion);
        return;
    }
    CASpringAnimation *spring = [CASpringAnimation animation];
    spring.mass = 1.0;
    spring.stiffness = tension;
    spring.damping = friction;
    spring.initialVelocity = 0.0;
    double duration = spring.settlingDuration;
    if (!isfinite(duration) || duration <= 0.0 || duration > 10.0) {
        %orig(tension, friction, interactive, animations, completion);
        return;
    }
    // This call already has its final duration; the public UIKit hook must not scale it again.
    RTAnimationDepth++;
    @try {
        [self animateWithDuration:duration / RTAnimationSpeed(RTCurrentAcceleration()) delay:0
            options:UIViewAnimationOptionAllowUserInteraction | UIViewAnimationOptionCurveEaseOut |
                    UIViewAnimationOptionBeginFromCurrentState
            animations:animations completion:completion];
    } @finally { RTAnimationDepth--; }
}
%end
%end

%group RTPropertyAnimations
%hook UIViewPropertyAnimator
- (id)initWithDuration:(NSTimeInterval)duration curve:(UIViewAnimationCurve)curve
           animations:(void (^)(void))animations {
    NSTimeInterval value = RTPropertyDuration(duration);
    RTPropertyAnimationsBlock protected = RTCoreAnimationProtectedPropertyBlock(animations);
    RTPropertyAnimationDepth++;
    @try { return %orig(value, curve, protected); }
    @finally { RTPropertyAnimationDepth--; }
}
- (id)initWithDuration:(NSTimeInterval)duration timingParameters:(id<UITimingCurveProvider>)timing {
    NSTimeInterval value = RTPropertyDuration(duration);
    RTPropertyAnimationDepth++;
    @try { return %orig(value, timing); }
    @finally { RTPropertyAnimationDepth--; }
}
- (id)initWithDuration:(NSTimeInterval)duration controlPoint1:(CGPoint)p1
        controlPoint2:(CGPoint)p2 animations:(void (^)(void))animations {
    NSTimeInterval value = RTPropertyDuration(duration);
    RTPropertyAnimationsBlock protected = RTCoreAnimationProtectedPropertyBlock(animations);
    RTPropertyAnimationDepth++;
    @try { return %orig(value, p1, p2, protected); }
    @finally { RTPropertyAnimationDepth--; }
}
- (id)initWithDuration:(NSTimeInterval)duration dampingRatio:(CGFloat)damping
           animations:(void (^)(void))animations {
    NSTimeInterval value = RTPropertyDuration(duration);
    RTPropertyAnimationsBlock protected = RTCoreAnimationProtectedPropertyBlock(animations);
    RTPropertyAnimationDepth++;
    @try { return %orig(value, damping, protected); }
    @finally { RTPropertyAnimationDepth--; }
}
+ (id)runningPropertyAnimatorWithDuration:(NSTimeInterval)duration delay:(NSTimeInterval)delay
                                 options:(UIViewAnimationOptions)options
                              animations:(void (^)(void))animations
                              completion:(void (^)(UIViewAnimatingPosition))completion {
    RTAnimationTiming timing = RTResolvedTiming(duration, delay, RTPropertyAnimationDepth == 0);
    NSTimeInterval value = timing.duration;
    NSTimeInterval wait = timing.delay;
    unsigned wasPropertyAnimationDepth = RTPropertyAnimationDepth;
    RTPropertyAnimationsBlock protected = RTCoreAnimationProtectedPropertyBlock(animations);
    void (^forwardedAnimations)(void) = protected;
    if (protected) {
        forwardedAnimations = ^{
            unsigned depth = RTPropertyAnimationDepth;
            RTPropertyAnimationDepth = wasPropertyAnimationDepth;
            @try { protected(); }
            @finally { RTPropertyAnimationDepth = depth; }
        };
    }
    RTPropertyAnimationDepth++;
    @try {
        return %orig(value, wait, options, forwardedAnimations,
                     RTIndependentPropertyCompletion(completion));
    }
    @finally { RTPropertyAnimationDepth--; }
}
%end
%end

%group RTCoreAnimationHooks
%hook CALayer
- (void)addAnimation:(CAAnimation *)animation forKey:(NSString *)key {
    double acceleration = RTCoreAnimationAcceleration(animation);
    if (acceleration <= 0.0) {
        %orig(animation, key);
        return;
    }
    CAAnimation *scaled = nil;
    @try { scaled = [animation copy]; }
    @catch (__unused NSException *exception) { scaled = nil; }
    if (!scaled || scaled == animation) {
        %orig(animation, key);
        return;
    }
    double duration = animation.duration / RTAnimationSpeed(acceleration);
    if (!isfinite(duration) || duration <= 0.0) {
        %orig(animation, key);
        return;
    }
    scaled.duration = duration;
    objc_setAssociatedObject(scaled, &RTCoreAnimationScaledKey, @YES,
                             OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    %orig(scaled, key);
}
%end
%end

%group RTSBFNonSpring
%hook SBFAnimationSettings
- (id)BSAnimationSettings {
    id original = %orig;
    if (RTFolderAnimationDepth || objc_getAssociatedObject(self, &RTFolderSettingsKey)) {
        RTApply120FrameRate(original);
        return original;
    }
    NSNumber *kind = objc_getAssociatedObject(self, &RTLockSettingsKey);
    if (kind.integerValue == RTWakeSettings) {
        RTApply120FrameRate(original);
        return original;
    }
    BOOL previous = RTUnlockTransition;
    if (kind.integerValue == RTUnlockSettings) RTUnlockTransition = YES;
    @try {
        double acceleration = RTActiveAnimationAcceleration();
        if (acceleration > 0.0) {
            double duration = RTNumberForKey(self, @"duration");
            double speed = RTNumberForKey(self, @"speed");
            if (!isfinite(duration) || duration <= 0.0) {
                duration = RTNumberForKey(original, @"duration");
                speed = 1.0;
            }
            id settings = RTSmoothBSAnimationSettings(duration, RTNumberForKey(self, @"delay"), speed,
                                                      acceleration, RTObjectForKey(original, @"timingFunction"));
            if (settings) return settings;
        }
    } @finally { RTUnlockTransition = previous; }
    RTApply120FrameRate(original);
    return original;
}
%end
%end

static id RTMarkLockSettings(id settings, RTLockSettingsKind kind) {
    if (settings) objc_setAssociatedObject(settings, &RTLockSettingsKey, @(kind), OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    return settings;
}

static id RTMarkFolderSettings(id owner, id settings) {
    if (settings && RTFolderSettingsClass && [owner isKindOfClass:RTFolderSettingsClass])
        objc_setAssociatedObject(settings, &RTFolderSettingsKey, @YES, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    return settings;
}

%group RTFolderCentralSettingsHooks
%hook SBHIconAnimationSettings
- (id)centralAnimationSettings {
    id original = %orig;
    return RTMarkFolderSettings(self, original);
}
%end
%end

%group RTFolderScaleSettingsHooks
%hook SBHScaleZoomSettings
- (id)crossfadeSettings {
    id original = %orig;
    return RTMarkFolderSettings(self, original);
}
- (id)effectiveCrossfadeAnimationSettings {
    id original = %orig;
    return RTMarkFolderSettings(self, original);
}
- (id)iconGridFadeSettings {
    id original = %orig;
    return RTMarkFolderSettings(self, original);
}
- (id)outerFolderFadeSettings {
    id original = %orig;
    return RTMarkFolderSettings(self, original);
}
%end
%end

%group RTFolderInnerSettingsHooks
%hook SBHFolderZoomSettings
- (id)innerFolderFadeSettings {
    id original = %orig;
    return RTMarkFolderSettings(self, original);
}
%end
%end

%group RTFolderOuterAnimationHooks
%hook SBFolderIconZoomAnimator
- (void)_prepareAnimation {
    RTFolderAnimationDepth++;
    @try {
        %orig;
    }
    @finally { RTFolderAnimationDepth--; }
}
- (void)_performAnimationToFraction:(double)fraction withCentralAnimationSettings:(id)settings
                             delay:(double)delay alreadyAnimating:(BOOL)animating
                  sharedCompletion:(id)completion {
    RTFolderAnimationDepth++;
    @try {
        %orig(fraction, settings, delay, animating, completion);
    }
    @finally { RTFolderAnimationDepth--; }
}
%end
%end

%group RTFolderInnerAnimationHooks
%hook _SBInnerFolderIconZoomAnimator
- (void)_prepareAnimation {
    RTFolderAnimationDepth++;
    @try {
        %orig;
    }
    @finally { RTFolderAnimationDepth--; }
}
- (void)_animateToFraction:(double)fraction afterDelay:(double)delay withSharedCompletion:(id)completion {
    RTFolderAnimationDepth++;
    @try {
        %orig(fraction, delay, completion);
    }
    @finally { RTFolderAnimationDepth--; }
}
%end
%end

static double RTWakeSpeed(double original) {
    if (!atomic_load(&RTEnabled) || !atomic_load(&RTWakeAnimations) ||
        atomic_load(&RTAnimationExcluded) || UIAccessibilityIsReduceMotionEnabled() ||
        !isfinite(original) || original <= 0.0) return original;
    return RTSmoothPlaybackSpeed(original, atomic_load(&RTWakeAcceleration));
}

%group RTWakeSpeedHooks
%hook SBFWakeAnimationSettings
- (double)speedMultiplierForWake {
    double original = %orig;
    return RTWakeSpeed(original);
}
%end
%end

%group RTWakeControllerSpeedHooks
%hook SBScreenWakeAnimationController
+ (double)_animationSpeedForBacklightChangeSource:(long long)source isWake:(BOOL)wake {
    double original = %orig;
    return wake ? RTWakeSpeed(original) : original;
}
%end
%end

%group RTWakeContextHooks
%hook SBScreenWakeAnimationController
- (void)_startWakeAnimationsForWaking:(BOOL)waking animationSettings:(id)settings {
    BOOL previous = RTWakeTransition;
    RTWakeTransition = YES;
    @try {
        %orig(waking, settings);
    }
    @finally { RTWakeTransition = previous; }
}
%end
%end

%group RTWakeSettingsHooks
%hook SBFWakeAnimationSettings
- (id)contentWakeSettings {
    id original = %orig;
    return RTMarkLockSettings(original, RTWakeSettings);
}
- (id)awakeWallpaperFilterSettings {
    id original = %orig;
    return RTMarkLockSettings(original, RTWakeSettings);
}
- (id)sleepWallpaperFilterSettings {
    id original = %orig;
    return RTMarkLockSettings(original, RTWakeSettings);
}
%end
%end

%group RTUnlockSettingsHooks
%hook CSLockScreenSettings
- (id)unlockWallpaperOutSettings {
    id original = %orig;
    return RTMarkLockSettings(original, RTUnlockSettings);
}
- (id)unlockWallpaperInSettings {
    id original = %orig;
    return RTMarkLockSettings(original, RTUnlockSettings);
}
- (id)unlockToPhoneWallpaperOutSettings {
    id original = %orig;
    return RTMarkLockSettings(original, RTUnlockSettings);
}
- (id)unlockToPhoneWallpaperInSettings {
    id original = %orig;
    return RTMarkLockSettings(original, RTUnlockSettings);
}
%end
%end

static BOOL RTLockScreenVisible(void) {
    Class managerClass = NSClassFromString(@"SBLockScreenManager");
    SEL shared = NSSelectorFromString(@"sharedInstance");
    NSMethodSignature *sharedSignature = [managerClass methodSignatureForSelector:shared];
    if (sharedSignature.numberOfArguments != 2 || sharedSignature.methodReturnType[0] != '@') return NO;
    id manager = ((id (*)(id, SEL))objc_msgSend)(managerClass, shared);
    for (NSString *name in @[@"isUILocked", @"isLockScreenVisible"]) {
        SEL selector = NSSelectorFromString(name);
        NSMethodSignature *signature = [manager methodSignatureForSelector:selector];
        if (signature.numberOfArguments == 2 &&
            (signature.methodReturnType[0] == 'B' || signature.methodReturnType[0] == 'c') &&
            ((BOOL (*)(id, SEL))objc_msgSend)(manager, selector)) return YES;
    }
    return NO;
}

%group RTUnlockTransitionHooks
%hook SBCoverSheetSlidingViewController
- (void)_finishTransitionToPresented:(BOOL)presented animated:(BOOL)animated
                      withCompletion:(id)completion {
    BOOL previous = RTUnlockTransition;
    // CoverSheet presentation and finger tracking keep native timing.
    RTUnlockTransition = !presented && animated && RTLockScreenVisible();
    @try {
        %orig(presented, animated, completion);
    } @finally { RTUnlockTransition = previous; }
}
%end
%end

static BOOL RTMethodMatches(Class cls, NSString *name, const char *result, NSUInteger count) {
    NSMethodSignature *signature = [cls instanceMethodSignatureForSelector:NSSelectorFromString(name)];
    return signature && signature.numberOfArguments == count &&
        strcmp(signature.methodReturnType, result) == 0;
}

static BOOL RTBoolArgument(NSMethodSignature *signature, NSUInteger index) {
    const char *type = [signature getArgumentTypeAtIndex:index];
    return type[0] == 'B' || type[0] == 'c';
}

void RTInstallAnimationHooks(BOOL springboard) {
    NSString *bundleIdentifier = NSBundle.mainBundle.bundleIdentifier;
    RTCoreAnimationSystemExcluded = springboard ||
        [bundleIdentifier isEqualToString:@"com.apple.springboard.SpringBoardOutofCallUI"];
    %init(RTUIKitAnimations);
    %init(RTPropertyAnimations);
    %init(RTCoreAnimationHooks);
    Class settingsClass = NSClassFromString(@"SBFAnimationSettings");
    if (springboard && RTMethodMatches(settingsClass, @"BSAnimationSettings", @encode(id), 2)) {
        %init(RTSBFNonSpring);
    }
    if (!springboard) return;
    RTFolderSettingsClass = NSClassFromString(@"SBHFolderZoomSettings");
    Class iconSettings = NSClassFromString(@"SBHIconAnimationSettings");
    if (RTFolderSettingsClass && RTMethodMatches(iconSettings, @"centralAnimationSettings", @encode(id), 2)) {
        %init(RTFolderCentralSettingsHooks);
    }
    Class scaleSettings = NSClassFromString(@"SBHScaleZoomSettings");
    if (RTFolderSettingsClass && RTMethodMatches(scaleSettings, @"crossfadeSettings", @encode(id), 2) &&
        RTMethodMatches(scaleSettings, @"effectiveCrossfadeAnimationSettings", @encode(id), 2) &&
        RTMethodMatches(scaleSettings, @"iconGridFadeSettings", @encode(id), 2) &&
        RTMethodMatches(scaleSettings, @"outerFolderFadeSettings", @encode(id), 2)) {
        %init(RTFolderScaleSettingsHooks);
    }
    if (RTMethodMatches(RTFolderSettingsClass, @"innerFolderFadeSettings", @encode(id), 2)) {
        %init(RTFolderInnerSettingsHooks);
    }
    Class outerFolder = NSClassFromString(@"SBFolderIconZoomAnimator");
    NSMethodSignature *outer = [outerFolder instanceMethodSignatureForSelector:NSSelectorFromString(
        @"_performAnimationToFraction:withCentralAnimationSettings:delay:alreadyAnimating:sharedCompletion:")];
    if (RTMethodMatches(outerFolder, @"_prepareAnimation", @encode(void), 2) &&
        outer.numberOfArguments == 7 && strcmp(outer.methodReturnType, @encode(void)) == 0 &&
        strcmp([outer getArgumentTypeAtIndex:2], @encode(double)) == 0 &&
        [outer getArgumentTypeAtIndex:3][0] == '@' &&
        strcmp([outer getArgumentTypeAtIndex:4], @encode(double)) == 0 &&
        RTBoolArgument(outer, 5) && [outer getArgumentTypeAtIndex:6][0] == '@') {
        %init(RTFolderOuterAnimationHooks);
    }
    Class innerFolder = NSClassFromString(@"_SBInnerFolderIconZoomAnimator");
    NSMethodSignature *inner = [innerFolder instanceMethodSignatureForSelector:NSSelectorFromString(
        @"_animateToFraction:afterDelay:withSharedCompletion:")];
    if (RTMethodMatches(innerFolder, @"_prepareAnimation", @encode(void), 2) &&
        inner.numberOfArguments == 5 && strcmp(inner.methodReturnType, @encode(void)) == 0 &&
        strcmp([inner getArgumentTypeAtIndex:2], @encode(double)) == 0 &&
        strcmp([inner getArgumentTypeAtIndex:3], @encode(double)) == 0 &&
        [inner getArgumentTypeAtIndex:4][0] == '@') {
        %init(RTFolderInnerAnimationHooks);
    }
    Class wake = NSClassFromString(@"SBFWakeAnimationSettings");
    Class controller = NSClassFromString(@"SBScreenWakeAnimationController");
    NSMethodSignature *wakeSpeed = [controller methodSignatureForSelector:NSSelectorFromString(
        @"_animationSpeedForBacklightChangeSource:isWake:")];
    if (wakeSpeed.numberOfArguments == 4 && strcmp(wakeSpeed.methodReturnType, @encode(double)) == 0 &&
        strcmp([wakeSpeed getArgumentTypeAtIndex:2], @encode(long long)) == 0 && RTBoolArgument(wakeSpeed, 3)) {
        %init(RTWakeControllerSpeedHooks);
    } else if (RTMethodMatches(wake, @"speedMultiplierForWake", @encode(double), 2)) {
        %init(RTWakeSpeedHooks);
    }
    NSMethodSignature *wakeContext = [controller instanceMethodSignatureForSelector:NSSelectorFromString(
        @"_startWakeAnimationsForWaking:animationSettings:")];
    if (wakeContext.numberOfArguments == 4 && strcmp(wakeContext.methodReturnType, @encode(void)) == 0 &&
        RTBoolArgument(wakeContext, 2) && [wakeContext getArgumentTypeAtIndex:3][0] == '@') {
        %init(RTWakeContextHooks);
    }
    if (RTMethodMatches(wake, @"contentWakeSettings", @encode(id), 2) &&
        RTMethodMatches(wake, @"awakeWallpaperFilterSettings", @encode(id), 2) &&
        RTMethodMatches(wake, @"sleepWallpaperFilterSettings", @encode(id), 2)) {
        %init(RTWakeSettingsHooks);
    }
    Class lock = NSClassFromString(@"CSLockScreenSettings");
    if (RTMethodMatches(lock, @"unlockWallpaperOutSettings", @encode(id), 2) &&
        RTMethodMatches(lock, @"unlockWallpaperInSettings", @encode(id), 2) &&
        RTMethodMatches(lock, @"unlockToPhoneWallpaperOutSettings", @encode(id), 2) &&
        RTMethodMatches(lock, @"unlockToPhoneWallpaperInSettings", @encode(id), 2)) {
        %init(RTUnlockSettingsHooks);
    }
    Class sliding = NSClassFromString(@"SBCoverSheetSlidingViewController");
    SEL finish = NSSelectorFromString(@"_finishTransitionToPresented:animated:withCompletion:");
    NSMethodSignature *signature = [sliding instanceMethodSignatureForSelector:finish];
    NSMethodSignature *spring = [UIView methodSignatureForSelector:NSSelectorFromString(
        @"_animateUsingSpringWithTension:friction:interactive:animations:completion:")];
    if (signature.numberOfArguments == 5 && strcmp(signature.methodReturnType, @encode(void)) == 0 &&
        RTBoolArgument(signature, 2) && RTBoolArgument(signature, 3) &&
        [signature getArgumentTypeAtIndex:4][0] == '@' &&
        spring.numberOfArguments == 7 && strcmp(spring.methodReturnType, @encode(void)) == 0 &&
        strcmp([spring getArgumentTypeAtIndex:2], @encode(double)) == 0 &&
        strcmp([spring getArgumentTypeAtIndex:3], @encode(double)) == 0 &&
        RTBoolArgument(spring, 4) && [spring getArgumentTypeAtIndex:5][0] == '@' &&
        [spring getArgumentTypeAtIndex:6][0] == '@') {
        %init(RTUnlockSpringHooks);
        %init(RTUnlockTransitionHooks);
    }
}
