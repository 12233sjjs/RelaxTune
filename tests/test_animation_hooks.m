#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "Settings.h"
#import "AnimationSettings.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#ifndef RT_ANIMATION_FIXTURE_NAMESPACE_H
#error "Force-include tests/animation_fixture_namespace.h for both test translation units"
#endif

static BOOL reducedMotion;
static NSMutableArray<NSNumber *> *durations;
static double lastDelay;
static UIViewAnimationOptions lastOptions;
static BOOL originalSpring;
static BOOL raiseDuringUnlock;
static BOOL raiseDuringFolder;
static BOOL lockScreenVisible = YES;
static BOOL useWakeFallback;
static BOOL executeRunningAnimations;
static BOOL directSpringTiming;
static unsigned reduceMotionQueries;
static BOOL changeFactorOnQuery;
static id lastNativeSettings;
static CGPoint lastP1, lastP2;
static CGFloat lastDamping, lastVelocity, lastDampingRatio;

// Deterministic delayed delivery: retain a native callback, return to the caller,
// then explicitly deliver it later on this thread (including inside a new scope).
// No wall-clock sleeps or production callback scheduling are involved.
static BOOL deferFixtureCompletions;
static BOOL fixtureFinished = YES;
static UIViewAnimatingPosition fixturePosition = UIViewAnimatingPositionEnd;
static NSMutableArray *deferredFixtureCompletions;
static NSUInteger nativeUIKitCompletions, nativePropertyCompletions;
static BOOL lastUIKitCompletionWasNil, lastPropertyCompletionWasNil;
static void (^afterUIKitCompletion)(void);
static void (^afterPropertyCompletion)(void);
static void (^wakeFixtureAnimations)(void);
static double nativeRunningPropertyDuration;

static void fixtureCompleteUIKit(void (^completion)(BOOL)) {
    lastUIKitCompletionWasNil = completion == nil;
    if (!completion) return;
    BOOL finished = fixtureFinished;
    void (^tail)(void) = afterUIKitCompletion;
    void (^delivery)(void) = ^{
        nativeUIKitCompletions++;
        completion(finished);
        if (tail) tail();
    };
    if (deferFixtureCompletions) {
        if (!deferredFixtureCompletions) deferredFixtureCompletions = [NSMutableArray array];
        [deferredFixtureCompletions addObject:[delivery copy]];
    } else delivery();
}
static void fixtureCompleteProperty(void (^completion)(UIViewAnimatingPosition)) {
    lastPropertyCompletionWasNil = completion == nil;
    if (!completion) return;
    UIViewAnimatingPosition position = fixturePosition;
    void (^tail)(void) = afterPropertyCompletion;
    void (^delivery)(void) = ^{
        nativePropertyCompletions++;
        completion(position);
        if (tail) tail();
    };
    if (deferFixtureCompletions) {
        if (!deferredFixtureCompletions) deferredFixtureCompletions = [NSMutableArray array];
        [deferredFixtureCompletions addObject:[delivery copy]];
    } else delivery();
}
static void deliverOneFixtureCompletion(void) {
    assert(deferredFixtureCompletions.count == 1);
    void (^delivery)(void) = deferredFixtureCompletions.firstObject;
    [deferredFixtureCompletions removeObjectAtIndex:0];
    delivery();
}
BOOL UIAccessibilityIsReduceMotionEnabled(void) {
    reduceMotionQueries++;
    if (changeFactorOnQuery) {
        changeFactorOnQuery = NO;
        atomic_store(&RTAnimationFactor, 3.0);
    }
    return reducedMotion;
}

@implementation UIScreen
+ (instancetype)mainScreen {
    static UIScreen *screen;
    if (!screen) { screen = [UIScreen new]; screen.maximumFramesPerSecond = 60; }
    return screen;
}
@end
@implementation UICubicTimingParameters
- (instancetype)initWithAnimationCurve:(UIViewAnimationCurve)curve {
    if ((self = [super init])) _curve = curve;
    return self;
}
@end
@implementation UIView
+ (void)animateWithDuration:(double)d animations:(void (^)(void))a {
    [self animateWithDuration:d delay:0 options:0 animations:a completion:nil];
}
+ (void)animateWithDuration:(double)d animations:(void (^)(void))a completion:(void (^)(BOOL))c {
    [self animateWithDuration:d delay:0 options:0 animations:a completion:c];
}
+ (void)animateWithDuration:(double)d delay:(double)delay options:(UIViewAnimationOptions)o
                animations:(void (^)(void))a completion:(void (^)(BOOL))c {
    [durations addObject:@(d)]; lastDelay = delay; lastOptions = o;
    if (a) a();
    if (c) fixtureCompleteUIKit(c); else lastUIKitCompletionWasNil = YES;
}
+ (void)animateWithDuration:(double)d delay:(double)delay usingSpringWithDamping:(CGFloat)damping
     initialSpringVelocity:(CGFloat)v options:(UIViewAnimationOptions)o
                animations:(void (^)(void))a completion:(void (^)(BOOL))c {
    originalSpring = YES;
    lastDamping = damping; lastVelocity = v;
    if (directSpringTiming) {
        // A valid public implementation need not delegate to the other hooked
        // UIView entry. Do not let a fixture-only delegation hide lost scaling.
        [durations addObject:@(d)]; lastDelay = delay; lastOptions = o;
        if (a) a();
        if (c) fixtureCompleteUIKit(c); else lastUIKitCompletionWasNil = YES;
        return;
    }
    [self animateWithDuration:d delay:delay options:o animations:a completion:c];
}
+ (void)_animateUsingSpringWithTension:(double)t friction:(double)f interactive:(BOOL)i
                           animations:(void (^)(void))a completion:(void (^)(BOOL))c {
    originalSpring = YES;
    [durations addObject:@0.5];
    if (a) a();
    if (c) fixtureCompleteUIKit(c); else lastUIKitCompletionWasNil = YES;
}
@end
@implementation UIViewPropertyAnimator
- (instancetype)initWithDuration:(double)d timingParameters:(id<UITimingCurveProvider>)t {
    if ((self = [super init])) { _duration = d; _timing = t; }
    return self;
}
- (instancetype)initWithDuration:(double)d curve:(UIViewAnimationCurve)c animations:(void (^)(void))a {
    return [self initWithDuration:d timingParameters:[[UICubicTimingParameters alloc] initWithAnimationCurve:c]];
}
- (instancetype)initWithDuration:(double)d controlPoint1:(CGPoint)p1 controlPoint2:(CGPoint)p2 animations:(void (^)(void))a {
    lastP1 = p1; lastP2 = p2;
    return [self initWithDuration:d timingParameters:nil];
}
- (instancetype)initWithDuration:(double)d dampingRatio:(CGFloat)r animations:(void (^)(void))a {
    originalSpring = YES; lastDampingRatio = r;
    return [self initWithDuration:d timingParameters:nil];
}
+ (instancetype)runningPropertyAnimatorWithDuration:(double)d delay:(double)delay options:(UIViewAnimationOptions)o
                                        animations:(void (^)(void))a completion:(void (^)(UIViewAnimatingPosition))c {
    lastDelay = delay; lastOptions = o;
    UIViewPropertyAnimator *animator = [[self alloc] initWithDuration:d curve:(o >> 16) & 3 animations:a];
    nativeRunningPropertyDuration = animator.duration;
    if (executeRunningAnimations && a) a();
    if (c) fixtureCompleteProperty(c); else lastPropertyCompletionWasNil = YES;
    return animator;
}
@end

// The iOS 16 factory result is immutable and intentionally has no setSpeed:.
@interface RTTestAnimationSettings : NSObject
@property (readonly) double duration;
@property (readonly) double delay;
@property (readonly) id timingFunction;
+ (id)settingsWithDuration:(double)d delay:(double)delay timingFunction:(id)timing;
@end
@implementation RTTestAnimationSettings
+ (id)settingsWithDuration:(double)d delay:(double)delay timingFunction:(id)t {
    RTTestAnimationSettings *settings = [self new];
    settings->_duration = d; settings->_delay = delay; settings->_timingFunction = t;
    return settings;
}
@end
// Test-only class name: the unprefixed name may already exist in BaseBoard.
// Keep the BSAnimationSettings export selector unchanged below.
@interface RTAnimationFixture_BSAnimationSettings : RTTestAnimationSettings
@end
@implementation RTAnimationFixture_BSAnimationSettings
@end

@interface SBFAnimationSettings : NSObject
@property double duration;
@property double delay;
@property double speed;
@property (strong) id timingFunction;
- (id)BSAnimationSettings;
@end
@implementation SBFAnimationSettings
- (id)BSAnimationSettings {
    lastNativeSettings = [RTTestAnimationSettings settingsWithDuration:self.duration delay:self.delay timingFunction:self.timingFunction];
    return lastNativeSettings;
}
@end

@interface SBHIconAnimationSettings : NSObject
@property (strong) SBFAnimationSettings *centralAnimationSettings;
@end
@implementation SBHIconAnimationSettings
@end
@interface SBHScaleZoomSettings : SBHIconAnimationSettings
@property (strong) SBFAnimationSettings *crossfadeSettings;
@property (strong) SBFAnimationSettings *iconGridFadeSettings;
@property (strong) SBFAnimationSettings *outerFolderFadeSettings;
- (id)effectiveCrossfadeAnimationSettings;
@end
@implementation SBHScaleZoomSettings
- (id)effectiveCrossfadeAnimationSettings { return self.crossfadeSettings; }
@end
@interface SBHFolderZoomSettings : SBHScaleZoomSettings
@property (strong) SBFAnimationSettings *innerFolderFadeSettings;
@end
@implementation SBHFolderZoomSettings
@end
@interface SBHFolderOpenSettings : SBHFolderZoomSettings
@end
@implementation SBHFolderOpenSettings
@end
@interface SBHFolderCloseSettings : SBHFolderZoomSettings
@end
@implementation SBHFolderCloseSettings
@end

static double folderExportDuration;
static BOOL folderExportNative;
static double folderPropertyDuration;
static void folderFixtureAnimation(void) {
    [UIView animateWithDuration:0.5 delay:0.2 usingSpringWithDamping:0.4
        initialSpringVelocity:1 options:UIViewAnimationOptionCurveLinear
        animations:^{} completion:nil];
    UIViewPropertyAnimator *a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5
        curve:UIViewAnimationCurveLinear animations:^{}];
    folderPropertyDuration = a.duration;
    assert([(UICubicTimingParameters *)a.timing curve] == UIViewAnimationCurveLinear);
}
@interface SBFolderIconZoomAnimator : NSObject
- (void)_prepareAnimation;
- (void)_performAnimationToFraction:(double)fraction withCentralAnimationSettings:(id)settings
    delay:(double)delay alreadyAnimating:(BOOL)animating sharedCompletion:(id)completion;
@end
@implementation SBFolderIconZoomAnimator
- (void)_prepareAnimation { folderFixtureAnimation(); }
- (void)_performAnimationToFraction:(double)fraction withCentralAnimationSettings:(id)settings
    delay:(double)delay alreadyAnimating:(BOOL)animating sharedCompletion:(id)completion {
    if (raiseDuringFolder) [NSException raise:@"folder fixture" format:@"failure"];
    id result = [settings BSAnimationSettings];
    folderExportDuration = [result duration];
    folderExportNative = [result isMemberOfClass:RTTestAnimationSettings.class];
    folderFixtureAnimation();
    if (completion) ((void (^)(void))completion)();
}
@end
@interface _SBInnerFolderIconZoomAnimator : NSObject
- (void)_prepareAnimation;
- (void)_animateToFraction:(double)fraction afterDelay:(double)delay withSharedCompletion:(id)completion;
@end
@implementation _SBInnerFolderIconZoomAnimator
- (void)_prepareAnimation { folderFixtureAnimation(); }
- (void)_animateToFraction:(double)fraction afterDelay:(double)delay withSharedCompletion:(id)completion {
    folderFixtureAnimation();
    if (completion) ((void (^)(void))completion)();
}
@end

@interface SBFWakeAnimationSettings : NSObject
@property (strong) SBFAnimationSettings *contentWakeSettings;
@property (strong) SBFAnimationSettings *awakeWallpaperFilterSettings;
@property (strong) SBFAnimationSettings *sleepWallpaperFilterSettings;
- (double)speedMultiplierForWake;
- (double)speedMultiplierForLiftToWake;
@end
@implementation SBFWakeAnimationSettings
- (double)speedMultiplierForWake { return 1.2; }
- (double)speedMultiplierForLiftToWake { return 1.4; }
@end

@interface SBScreenWakeAnimationController : NSObject
+ (double)_animationSpeedForBacklightChangeSource:(long long)source isWake:(BOOL)wake;
- (void)_startWakeAnimationsForWaking:(BOOL)wake animationSettings:(id)settings;
@end
@implementation SBScreenWakeAnimationController
+ (NSMethodSignature *)methodSignatureForSelector:(SEL)selector {
    if (useWakeFallback && selector == NSSelectorFromString(@"_animationSpeedForBacklightChangeSource:isWake:"))
        return nil;
    return [super methodSignatureForSelector:selector];
}
+ (double)_animationSpeedForBacklightChangeSource:(long long)source isWake:(BOOL)wake {
    SBFWakeAnimationSettings *settings = [SBFWakeAnimationSettings new];
    double speed = source == 20 ? settings.speedMultiplierForLiftToWake : 1.0;
    return wake ? speed * settings.speedMultiplierForWake : speed;
}
- (void)_startWakeAnimationsForWaking:(BOOL)wake animationSettings:(id)settings {
    [UIView animateWithDuration:0.5 animations:^{}];
    if (wakeFixtureAnimations) wakeFixtureAnimations();
}
@end

@interface SBLockScreenManager : NSObject
+ (id)sharedInstance;
- (BOOL)isUILocked;
- (BOOL)isLockScreenVisible;
@end
@implementation SBLockScreenManager
+ (id)sharedInstance {
    static SBLockScreenManager *manager;
    if (!manager) manager = [self new];
    return manager;
}
- (BOOL)isUILocked { return lockScreenVisible; }
- (BOOL)isLockScreenVisible { return lockScreenVisible; }
@end

@interface CSLockScreenSettings : NSObject
@property (strong) SBFAnimationSettings *unlockWallpaperOutSettings;
@property (strong) SBFAnimationSettings *unlockWallpaperInSettings;
@property (strong) SBFAnimationSettings *unlockToPhoneWallpaperOutSettings;
@property (strong) SBFAnimationSettings *unlockToPhoneWallpaperInSettings;
@end
@implementation CSLockScreenSettings
@end

@interface SBCoverSheetSlidingViewController : NSObject
- (void)_finishTransitionToPresented:(BOOL)presented animated:(BOOL)animated withCompletion:(id)completion;
@end
@implementation SBCoverSheetSlidingViewController
- (void)_finishTransitionToPresented:(BOOL)presented animated:(BOOL)animated withCompletion:(id)completion {
    if (raiseDuringUnlock) [NSException raise:@"fixture" format:@"unlock failure"];
    [UIView _animateUsingSpringWithTension:300 friction:34 interactive:NO animations:^{}
        completion:completion];
}
@end

static void testFixtureClasses(void) {
    // Verify raw prefixed runtime names as well as every redirected lookup.
    // Token pasting/stringification intentionally bypass the type-name aliases.
#define RT_ASSERT_FIXTURE_CLASS(cls) \
    assert(NSClassFromString(@"RTAnimationFixture_" @#cls) == RTAnimationFixture_ ## cls.class); \
    assert(NSClassFromString(@#cls) == RTAnimationFixture_ ## cls.class); \
    assert(objc_getClass(#cls) == RTAnimationFixture_ ## cls.class);
    RT_ANIMATION_FIXTURE_CLASSES(RT_ASSERT_FIXTURE_CLASS)
#undef RT_ASSERT_FIXTURE_CLASS
}

static void RTAssertNear(double actual, double expected, unsigned line) {
    if (!(fabs(actual - expected) < 1e-9)) {
        fprintf(stderr, "near mismatch at line %u: actual=%.12f expected=%.12f\n", line, actual, expected);
        abort();
    }
}
#define near(actual, expected) RTAssertNear((actual), (expected), __LINE__)
// 0.5 changes eligible timing only: caller options, curves and public spring
// parameters must survive; do not restore the old forced ease-out conversion.
static void testUIKit(void) {
    __block unsigned completionCount = 0;
    [UIView animateWithDuration:0.5 animations:^{} completion:^(BOOL done) {
        assert(done); completionCount++;
    }];
    near(durations.lastObject.doubleValue, 0.5 / 1.9); assert(completionCount == 1);
    assert(lastOptions == 0);
    originalSpring = NO;
    UIViewAnimationOptions springOptions = UIViewAnimationOptionAllowUserInteraction | UIViewAnimationOptionCurveLinear;
    [UIView animateWithDuration:0.5 delay:0.2 usingSpringWithDamping:0.4 initialSpringVelocity:1
        options:springOptions animations:^{
            assert(lastOptions == springOptions); near(lastDelay, 0.2 / 1.9);
            [UIView animateWithDuration:0.3 animations:^{}];
            [UIView animateWithDuration:0.3 delay:0.1
                options:UIViewAnimationOptionOverrideInheritedDuration | UIViewAnimationOptionCurveEaseIn
                animations:^{} completion:nil];
            near(durations.lastObject.doubleValue, 0.3 / 1.9);
            near(lastDelay, 0.1 / 1.9);
            UIViewPropertyAnimator *nestedProperty = [[UIViewPropertyAnimator alloc]
                initWithDuration:0.3 curve:UIViewAnimationCurveLinear animations:^{}];
            near(nestedProperty.duration, 0.3 / 1.9);
            UIViewAnimationOptions inheritedSpringOptions = UIViewAnimationOptionCurveLinear;
            [UIView animateWithDuration:0.3 delay:0.1 usingSpringWithDamping:0.4
                initialSpringVelocity:1 options:inheritedSpringOptions animations:^{} completion:nil];
            near(durations.lastObject.doubleValue, 0.3);
            near(lastDelay, 0.1);
            UIViewAnimationOptions nestedSpringOptions = UIViewAnimationOptionOverrideInheritedDuration |
                UIViewAnimationOptionCurveLinear;
            [UIView animateWithDuration:0.3 delay:0.1 usingSpringWithDamping:0.4
                initialSpringVelocity:1 options:nestedSpringOptions animations:^{} completion:nil];
            near(durations.lastObject.doubleValue, 0.3 / 1.9);
            near(lastDelay, 0.1 / 1.9);
        } completion:^(BOOL done) { assert(done); completionCount++; }];
    assert(originalSpring && completionCount == 2);
    near(lastDamping, 0.4); near(lastVelocity, 1);
    near(durations[durations.count - 5].doubleValue, 0.5 / 1.9);
    near(durations[durations.count - 4].doubleValue, 0.3);
    near(durations[durations.count - 3].doubleValue, 0.3 / 1.9);
    near(durations[durations.count - 2].doubleValue, 0.3);
    near(durations.lastObject.doubleValue, 0.3 / 1.9); // regular and spring override children scale once
    [UIView animateWithDuration:0.5 delay:0.2 options:UIViewAnimationOptionAllowUserInteraction animations:^{} completion:nil];
    near(lastDelay, 0.2 / 1.9);
    assert(lastOptions == UIViewAnimationOptionAllowUserInteraction);
    UIViewAnimationOptions callerOptions = UIViewAnimationOptionCurveEaseIn | UIViewAnimationOptionBeginFromCurrentState;
    [UIView animateWithDuration:0.5 delay:0.2 options:callerOptions animations:^{} completion:nil];
    assert(lastOptions == callerOptions);
}
static void testPropertyAnimator(void) {
    UIViewPropertyAnimator *a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5
        curve:UIViewAnimationCurveLinear animations:^{}];
    near(a.duration, 0.5 / 1.9);
    assert([(UICubicTimingParameters *)a.timing curve] == UIViewAnimationCurveLinear);
    a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5 timingParameters:nil];
    near(a.duration, 0.5 / 1.9); assert(a.timing == nil);
    UICubicTimingParameters *timing = [[UICubicTimingParameters alloc] initWithAnimationCurve:UIViewAnimationCurveEaseIn];
    a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5 timingParameters:timing];
    near(a.duration, 0.5 / 1.9); assert(a.timing == timing);
    a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5 controlPoint1:CGPointMake(1, 0)
        controlPoint2:CGPointMake(1, 0) animations:^{}];
    near(a.duration, 0.5 / 1.9);
    near(lastP1.x, 1); near(lastP1.y, 0); near(lastP2.x, 1); near(lastP2.y, 0);
    originalSpring = NO;
    a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5 dampingRatio:0.4 animations:^{}];
    near(a.duration, 0.5 / 1.9); assert(originalSpring); near(lastDampingRatio, 0.4);
    __block unsigned finished = 0;
    a = [UIViewPropertyAnimator runningPropertyAnimatorWithDuration:0.5 delay:0.2
        options:UIViewAnimationOptionAllowUserInteraction animations:^{} completion:^(UIViewAnimatingPosition p) {
            assert(p == UIViewAnimatingPositionEnd); finished++;
        }];
    near(a.duration, 0.5 / 1.9); near(lastDelay, 0.2 / 1.9); assert(finished == 1);
    assert(lastOptions == UIViewAnimationOptionAllowUserInteraction);
    a = [[UIViewPropertyAnimator alloc] initWithDuration:5 curve:UIViewAnimationCurveLinear animations:^{}];
    near(a.duration, 5); assert([(UICubicTimingParameters *)a.timing curve] == UIViewAnimationCurveLinear);
}
static void testSpringBoard(void) {
    RTTestAnimationSettings *legacy = [RTTestAnimationSettings settingsWithDuration:0.3 delay:0.15 timingFunction:nil];
    SEL setter = NSSelectorFromString(@"setSpeed:");
    if ([legacy respondsToSelector:setter])
        ((void (*)(id, SEL, double))objc_msgSend)(legacy, setter, 1.25);
    near(legacy.duration, 0.3); // reproduces the 0.4.4 no-op on an immutable result
    SBFAnimationSettings *source = [SBFAnimationSettings new];
    source.duration = 0.3; source.delay = 0.15; source.speed = 1;
    // The production factory must preserve the caller's timing object, not
    // synthesize a fixed curve; a missing timing function must remain nil.
    id timing = [NSObject new];
    source.timingFunction = timing;
    assert(NSClassFromString(@"BSAnimationSettings") == RTAnimationFixture_BSAnimationSettings.class);
    id result = [source BSAnimationSettings];
    assert(![result respondsToSelector:NSSelectorFromString(@"setSpeed:")]);
    near([result duration], 0.3 / 1.9); near([result delay], 0.15 / 1.9); near(source.duration, 0.3);
    assert([result timingFunction] == timing);
    assert([result isMemberOfClass:RTAnimationFixture_BSAnimationSettings.class]);
    source.timingFunction = nil;
    result = [source BSAnimationSettings];
    assert([result isMemberOfClass:RTAnimationFixture_BSAnimationSettings.class]);
    assert([result timingFunction] == nil);
    near([result duration], 0.3 / 1.9); near([result delay], 0.15 / 1.9);
    source.speed = 2;
    near([[source BSAnimationSettings] duration], 0.3 / 3.8);
    atomic_store(&RTAnimationFactor, 2);
    near([[source BSAnimationSettings] duration], 0.3 / 5.6);
    atomic_store(&RTAnimationFactor, 1);
    assert(!RTCreateAnimationSettings(Nil, 0.3, 0, 1, 1, nil));
    assert(!RTCreateAnimationSettings(RTAnimationFixture_BSAnimationSettings.class, NAN, 0, 1, 1, nil));
    RTTestAnimationSettings *fixture = RTCreateAnimationSettings(RTAnimationFixture_BSAnimationSettings.class, 0.3, 0, 1, 1, nil);
    near(fixture.duration, 0.3 / 1.9); assert(fixture.timingFunction == nil);
    source.duration = 3;
    near([[source BSAnimationSettings] duration], 3);
}

static void testAccelerationDirection(void) {
    SBFAnimationSettings *source = [SBFAnimationSettings new];
    source.duration = 0.5; source.speed = 1;
    for (unsigned i = 0; i <= 100; i++) {
        double level = i / 10.0;
        double expected = 0.5 / (1.0 + 0.9 * level);
        atomic_store(&RTAnimationFactor, level);
        [UIView animateWithDuration:0.5 animations:^{}];
        near(durations.lastObject.doubleValue, expected);
        UIViewPropertyAnimator *a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5
            curve:UIViewAnimationCurveLinear animations:^{}];
        near(a.duration, expected);
        near([[source BSAnimationSettings] duration], expected);
        [UIView animateWithDuration:0.5 delay:0.2 options:0 animations:^{} completion:nil];
        near(durations.lastObject.doubleValue, expected);
        near(lastDelay, 0.2 / (1.0 + 0.9 * level));
    }
    atomic_store(&RTAnimationFactor, 1);
}

static SBFAnimationSettings *lockAnimation(void) {
    SBFAnimationSettings *s = [SBFAnimationSettings new]; s.duration = 0.5; s.speed = 1;
    return s;
}

static void testFolderAnimations(void) {
    atomic_store(&RTAnimationFactor, 10);
    for (Class cls in @[SBHFolderOpenSettings.class, SBHFolderCloseSettings.class]) {
        SBHFolderZoomSettings *settings = [cls new];
        settings.centralAnimationSettings = lockAnimation();
        settings.crossfadeSettings = lockAnimation();
        settings.iconGridFadeSettings = lockAnimation();
        settings.outerFolderFadeSettings = lockAnimation();
        settings.innerFolderFadeSettings = lockAnimation();
        for (SBFAnimationSettings *s in @[settings.centralAnimationSettings, settings.crossfadeSettings,
            settings.effectiveCrossfadeAnimationSettings, settings.iconGridFadeSettings,
            settings.outerFolderFadeSettings, settings.innerFolderFadeSettings]) {
            for (unsigned repeat = 0; repeat < 2; repeat++) {
                id result = [s BSAnimationSettings];
                near([result duration], 0.5);
                assert([result isMemberOfClass:RTTestAnimationSettings.class]);
            }
        }
    }
    SBHScaleZoomSettings *appSettings = [SBHScaleZoomSettings new];
    appSettings.centralAnimationSettings = lockAnimation();
    appSettings.crossfadeSettings = lockAnimation();
    near([[appSettings.centralAnimationSettings BSAnimationSettings] duration], 0.05);
    near([[appSettings.effectiveCrossfadeAnimationSettings BSAnimationSettings] duration], 0.05);

    SBFolderIconZoomAnimator *outer = [SBFolderIconZoomAnimator new];
    _SBInnerFolderIconZoomAnimator *inner = [_SBInnerFolderIconZoomAnimator new];
    __block unsigned completed = 0;
    for (unsigned opening = 0; opening <= 1; opening++) {
        originalSpring = NO;
        [outer _prepareAnimation];
        assert(originalSpring); near(durations.lastObject.doubleValue, 0.5);
        [outer _performAnimationToFraction:opening withCentralAnimationSettings:lockAnimation()
            delay:0.2 alreadyAnimating:NO sharedCompletion:^{
                [inner _animateToFraction:opening afterDelay:0.2 withSharedCompletion:^{ completed++; }];
            }];
        assert(originalSpring && folderExportNative);
        near(folderExportDuration, 0.5); near(folderPropertyDuration, 0.5);
        near(durations.lastObject.doubleValue, 0.5); near(lastDelay, 0.2);
        assert((lastOptions & (3 << 16)) == UIViewAnimationOptionCurveLinear);
        [inner _prepareAnimation];
        near(durations.lastObject.doubleValue, 0.5);
    }
    assert(completed == 2);
    raiseDuringFolder = YES;
    @try {
        [outer _performAnimationToFraction:1 withCentralAnimationSettings:nil delay:0
            alreadyAnimating:NO sharedCompletion:nil];
    } @catch (NSException *exception) { assert([exception.name isEqualToString:@"folder fixture"]); }
    raiseDuringFolder = NO;
    [UIView animateWithDuration:0.5 animations:^{}];
    near(durations.lastObject.doubleValue, 0.05);
    atomic_store(&RTAnimationFactor, 1);
}

static void testPhaseTiming(void) {
    atomic_store(&RTAnimationFactor, 1);
    __block double nestedPropertyDuration = 0.0;
    __block double nestedRunningDuration = 0.0;
    __block double nestedRunningDelay = 0.0;
    __block double runningCallbackPropertyDuration = 0.0;
    [UIView animateWithDuration:0.5 delay:0.2 options:UIViewAnimationOptionCurveLinear animations:^{
        [UIView animateWithDuration:0.3 delay:0.1 options:UIViewAnimationOptionCurveEaseIn
            animations:^{} completion:nil];
        near(durations.lastObject.doubleValue, 0.3); // inherits the outer duration on iOS
        [UIView animateWithDuration:0.3 delay:0.1
            options:UIViewAnimationOptionOverrideInheritedDuration | UIViewAnimationOptionCurveEaseIn
            animations:^{} completion:nil];
        near(durations.lastObject.doubleValue, 0.3 / 1.9);
        near(lastDelay, 0.1 / 1.9);
        assert((lastOptions & (3 << 16)) == UIViewAnimationOptionCurveEaseIn);
        UIViewPropertyAnimator *nested = [[UIViewPropertyAnimator alloc] initWithDuration:0.3
            curve:UIViewAnimationCurveLinear animations:^{}];
        nestedPropertyDuration = nested.duration;
        executeRunningAnimations = YES;
        UIViewPropertyAnimator *running = [UIViewPropertyAnimator
            runningPropertyAnimatorWithDuration:0.3 delay:0.1 options:UIViewAnimationOptionCurveLinear
            animations:^{
                UIViewPropertyAnimator *callbackAnimator = [[UIViewPropertyAnimator alloc]
                    initWithDuration:0.3 curve:UIViewAnimationCurveLinear animations:^{}];
                runningCallbackPropertyDuration = callbackAnimator.duration;
            } completion:nil];
        executeRunningAnimations = NO;
        nestedRunningDuration = running.duration;
        nestedRunningDelay = lastDelay;
    } completion:nil];
    near(durations[durations.count - 3].doubleValue, 0.5 / 1.9);
    near(durations[durations.count - 2].doubleValue, 0.3); near(lastDelay, 0.1 / 1.9);
    near(nestedPropertyDuration, 0.3 / 1.9);
    near(nestedRunningDuration, 0.3 / 1.9); near(nestedRunningDelay, 0.1 / 1.9);
    near(runningCallbackPropertyDuration, 0.3 / 1.9);
    [UIView animateWithDuration:5 delay:0.2 options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 5); near(lastDelay, 0.2);
    [UIView animateWithDuration:0.5 delay:0.2 usingSpringWithDamping:0.4 initialSpringVelocity:1
        options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.5 / 1.9); near(lastDelay, 0.2 / 1.9);
}

static void testLockAnimations(void) {
    SBFWakeAnimationSettings *wake = [SBFWakeAnimationSettings new];
    CSLockScreenSettings *lock = [CSLockScreenSettings new];
    SBCoverSheetSlidingViewController *sliding = [SBCoverSheetSlidingViewController new];
    wake.contentWakeSettings = lockAnimation();
    wake.awakeWallpaperFilterSettings = lockAnimation();
    wake.sleepWallpaperFilterSettings = lockAnimation();
    lock.unlockWallpaperOutSettings = lockAnimation();
    lock.unlockWallpaperInSettings = lockAnimation();
    lock.unlockToPhoneWallpaperOutSettings = lockAnimation();
    lock.unlockToPhoneWallpaperInSettings = lockAnimation();
    atomic_store(&RTWakeAnimations, true); atomic_store(&RTWakeAcceleration, 5);
    atomic_store(&RTUnlockAnimations, true); atomic_store(&RTUnlockAcceleration, 2);
    for (unsigned mainEnabled = 0; mainEnabled <= 1; mainEnabled++) {
        atomic_store(&RTAnimations, mainEnabled);
        atomic_store(&RTAnimationFactor, 10);
        near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:0 isWake:YES], 1.2 * 5.5);
        near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:20 isWake:YES], 1.2 * 1.4 * 5.5);
        near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:20 isWake:NO], 1.4);
        [[SBScreenWakeAnimationController new] _startWakeAnimationsForWaking:YES animationSettings:nil];
        near(durations.lastObject.doubleValue, 0.5); // caller already applied the wake speed
        for (SBFAnimationSettings *s in @[wake.contentWakeSettings, wake.awakeWallpaperFilterSettings,
                                        wake.sleepWallpaperFilterSettings])
            near([[s BSAnimationSettings] duration], 0.5);
        for (SBFAnimationSettings *s in @[lock.unlockWallpaperOutSettings, lock.unlockWallpaperInSettings,
                                        lock.unlockToPhoneWallpaperOutSettings, lock.unlockToPhoneWallpaperInSettings])
            near([[s BSAnimationSettings] duration], 0.5 / 2.8);
        originalSpring = NO;
        __block unsigned completed = 0;
        [sliding _finishTransitionToPresented:NO animated:YES withCompletion:^(BOOL finished) {
            assert(finished); completed++;
        }];
        CASpringAnimation *spring = [CASpringAnimation animation];
        spring.mass = 1; spring.stiffness = 300; spring.damping = 34; spring.initialVelocity = 0;
        near(durations.lastObject.doubleValue, spring.settlingDuration / 2.8);
        assert(!originalSpring && completed == 1);
    }
    // Changing unlock must not affect wake; zero restores the source speed/settings.
    atomic_store(&RTUnlockAcceleration, 0);
    near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:0 isWake:YES], 1.2 * 5.5);
    near([[lock.unlockWallpaperInSettings BSAnimationSettings] duration], 0.5);
    originalSpring = NO;
    [sliding _finishTransitionToPresented:NO animated:YES withCompletion:nil];
    assert(originalSpring);
    atomic_store(&RTWakeAcceleration, 0);
    near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:20 isWake:YES], 1.2 * 1.4);
    atomic_store(&RTUnlockAcceleration, 10); atomic_store(&RTWakeAcceleration, 10);
    atomic_store(&RTUnlockAnimations, false); atomic_store(&RTWakeAnimations, false);
    near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:20 isWake:YES], 1.2 * 1.4);
    near([[lock.unlockWallpaperInSettings BSAnimationSettings] duration], 0.5);
    originalSpring = NO;
    [sliding _finishTransitionToPresented:NO animated:YES withCompletion:nil];
    assert(originalSpring);
    atomic_store(&RTUnlockAnimations, true);
    originalSpring = NO;
    [sliding _finishTransitionToPresented:YES animated:YES withCompletion:nil];
    assert(originalSpring); // presenting the cover sheet is not unlocking
    lockScreenVisible = NO;
    originalSpring = NO;
    [sliding _finishTransitionToPresented:NO animated:YES withCompletion:nil];
    assert(originalSpring); // dismissing Notification Center is not unlocking
    lockScreenVisible = YES;
    originalSpring = NO;
    [UIView _animateUsingSpringWithTension:300 friction:34 interactive:NO animations:^{} completion:nil];
    assert(originalSpring); // unlocked context must not leak
    raiseDuringUnlock = YES;
    @try { [sliding _finishTransitionToPresented:NO animated:YES withCompletion:nil]; }
    @catch (NSException *exception) { assert([exception.name isEqualToString:@"fixture"]); }
    raiseDuringUnlock = NO;
    [UIView animateWithDuration:0.5 animations:^{}];
    near(durations.lastObject.doubleValue, 0.05);
    atomic_store(&RTWakeAnimations, true);
    for (unsigned i = 0; i <= 100; i++) {
        double level = i / 10.0;
        atomic_store(&RTWakeAcceleration, level);
        atomic_store(&RTUnlockAcceleration, level);
        near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:20 isWake:YES],
             1.2 * 1.4 * (1.0 + 0.9 * level));
        near([[lock.unlockWallpaperInSettings BSAnimationSettings] duration], 0.5 / (1.0 + 0.9 * level));
    }
    for (unsigned reason = 0; reason < 3; reason++) {
        atomic_store(&RTEnabled, reason != 0);
        atomic_store(&RTAnimationExcluded, reason == 1); reducedMotion = reason == 2;
        atomic_store(&RTWakeAnimations, true);
        near([SBScreenWakeAnimationController _animationSpeedForBacklightChangeSource:20 isWake:YES], 1.2 * 1.4);
        near([[lock.unlockWallpaperInSettings BSAnimationSettings] duration], 0.5);
    }
    atomic_store(&RTEnabled, true); atomic_store(&RTAnimations, true);
    atomic_store(&RTAnimationExcluded, false); reducedMotion = NO;
    atomic_store(&RTWakeAnimations, false); atomic_store(&RTUnlockAnimations, false);
    atomic_store(&RTAnimationFactor, 1);
}
static void testTimingSnapshot(void) {
    atomic_store(&RTAnimationFactor, 1);
    reduceMotionQueries = 0;
    [UIView animateWithDuration:0.5 delay:0.2 options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.5 / 1.9); near(lastDelay, 0.2 / 1.9);
    assert(reduceMotionQueries == 1);
    reduceMotionQueries = 0;
    [UIView animateWithDuration:0.5 delay:0.2 usingSpringWithDamping:0.4
        initialSpringVelocity:1 options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.5 / 1.9); near(lastDelay, 0.2 / 1.9);
    assert(reduceMotionQueries == 1);
    reduceMotionQueries = 0;
    UIViewPropertyAnimator *a = [UIViewPropertyAnimator runningPropertyAnimatorWithDuration:0.5
        delay:0.2 options:0 animations:^{} completion:nil];
    near(a.duration, 0.5 / 1.9); near(lastDelay, 0.2 / 1.9);
    assert(reduceMotionQueries == 1);
    // A preference update during the accessibility query must not split a pair.
    changeFactorOnQuery = YES;
    [UIView animateWithDuration:0.5 delay:0.2 options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.5 / 1.9); near(lastDelay, 0.2 / 1.9);
    [UIView animateWithDuration:0.5 delay:0.2 options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.5 / 3.7); near(lastDelay, 0.2 / 3.7);
    reducedMotion = YES;
    [UIView animateWithDuration:0.5 delay:0.2 options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.5); near(lastDelay, 0.2);
    reducedMotion = NO;
    atomic_store(&RTAnimationFactor, 0);
    reduceMotionQueries = 0;
    SBFAnimationSettings *source = [SBFAnimationSettings new];
    source.duration = 0.5; source.delay = 0.2; source.speed = 2;
    id nativeResult = [source BSAnimationSettings];
    assert(nativeResult == lastNativeSettings);
    [UIView animateWithDuration:0.5 delay:0.2 options:0 animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.5); near(lastDelay, 0.2);
    assert(reduceMotionQueries == 0);
    atomic_store(&RTAnimationFactor, 1);
    for (NSNumber *duration in @[@0.05, @5.0]) {
        reduceMotionQueries = 0;
        [UIView animateWithDuration:duration.doubleValue delay:0.2 options:0 animations:^{} completion:nil];
        near(durations.lastObject.doubleValue, duration.doubleValue); near(lastDelay, 0.2);
        assert(reduceMotionQueries == 0);
    }
}

static void testSpringScope(void) {
    atomic_store(&RTAnimationFactor, 1);
    for (NSNumber *duration in @[@0.05, @5.0]) {
        [UIView animateWithDuration:duration.doubleValue delay:0.2 usingSpringWithDamping:0.4
            initialSpringVelocity:1 options:0 animations:^{
                near(durations.lastObject.doubleValue, duration.doubleValue); near(lastDelay, 0.2);
                [UIView animateWithDuration:0.3 delay:0.1 options:0 animations:^{} completion:nil];
                near(durations.lastObject.doubleValue, 0.3); near(lastDelay, 0.1);
                [UIView animateWithDuration:0.3 delay:0.1
                    options:UIViewAnimationOptionOverrideInheritedDuration animations:^{} completion:nil];
                near(durations.lastObject.doubleValue, 0.3 / 1.9); near(lastDelay, 0.1 / 1.9);
            } completion:nil];
    }
    for (NSNumber *duration in @[@0.5, @5.0]) {
        BOOL caught = NO;
        @try {
            [UIView animateWithDuration:duration.doubleValue delay:0.2 usingSpringWithDamping:0.4
                initialSpringVelocity:1 options:0 animations:^{
                    [NSException raise:@"spring fixture" format:@"failure"];
                } completion:nil];
        } @catch (NSException *exception) {
            assert([exception.name isEqualToString:@"spring fixture"]); caught = YES;
        }
        assert(caught);
        [UIView animateWithDuration:0.5 delay:0.2 options:0 animations:^{} completion:nil];
        near(durations.lastObject.doubleValue, 0.5 / 1.9); near(lastDelay, 0.2 / 1.9);
    }
}

// Completion-stage tests deliberately use 1.5 (2.35x), not the default level.
typedef NS_ENUM(NSUInteger, RTHandoffParent) {
    RTHandoffRegular, RTHandoffSimple, RTHandoffSpringForward,
    RTHandoffSpringDirect, RTHandoffProperty, RTHandoffParentCount
};
static void resetHandoffFixture(void) {
    assert(deferredFixtureCompletions.count == 0);
    deferFixtureCompletions = NO;
    fixtureFinished = YES; fixturePosition = UIViewAnimatingPositionEnd;
    afterUIKitCompletion = nil; afterPropertyCompletion = nil;
    atomic_store(&RTEnabled, true); atomic_store(&RTAnimations, true);
    atomic_store(&RTAnimationExcluded, false); atomic_store(&RTAnimationFactor, 1.5);
    reducedMotion = NO;
}
static NSUInteger nativeCompletionCount(void) {
    return nativeUIKitCompletions + nativePropertyCompletions;
}
static void startHandoffParent(RTHandoffParent kind, double duration,
        void (^animations)(void), void (^completion)(NSInteger)) {
    void (^uikit)(BOOL) = nil;
    void (^property)(UIViewAnimatingPosition) = nil;
    if (completion) {
        uikit = ^(BOOL done) { completion(done); };
        property = ^(UIViewAnimatingPosition position) { completion(position); };
    }
    BOOL wasDirect = directSpringTiming;
    @try {
        switch (kind) {
            case RTHandoffRegular:
                [UIView animateWithDuration:duration delay:0.2 options:UIViewAnimationOptionCurveLinear
                    animations:animations completion:uikit]; break;
            case RTHandoffSimple:
                [UIView animateWithDuration:duration animations:animations completion:uikit]; break;
            case RTHandoffSpringForward:
            case RTHandoffSpringDirect:
                directSpringTiming = kind == RTHandoffSpringDirect;
                [UIView animateWithDuration:duration delay:0.2 usingSpringWithDamping:0.4
                    initialSpringVelocity:1 options:UIViewAnimationOptionCurveLinear
                    animations:animations completion:uikit]; break;
            case RTHandoffProperty:
                [UIViewPropertyAnimator runningPropertyAnimatorWithDuration:duration delay:0.2
                    options:UIViewAnimationOptionCurveLinear animations:animations completion:property]; break;
            default: assert(!"invalid handoff parent");
        }
    } @finally { directSpringTiming = wasDirect; }
}
// Check both directions across the UIKit/property boundary, not just same-API chains.
static void expectIndependentHandoffChildren(double speed) {
    [UIView animateWithDuration:0.3 delay:0.1 options:UIViewAnimationOptionCurveLinear
        animations:^{} completion:nil];
    near(durations.lastObject.doubleValue, 0.3 / speed); near(lastDelay, 0.1 / speed);
    assert(lastOptions == UIViewAnimationOptionCurveLinear);
    [UIView animateWithDuration:0.3 animations:^{}];
    near(durations.lastObject.doubleValue, 0.3 / speed);
    UIViewPropertyAnimator *a = [[UIViewPropertyAnimator alloc] initWithDuration:0.3
        curve:UIViewAnimationCurveLinear animations:^{}];
    near(a.duration, 0.3 / speed);
    a = [UIViewPropertyAnimator runningPropertyAnimatorWithDuration:0.3 delay:0.1
        options:UIViewAnimationOptionCurveLinear animations:^{} completion:nil];
    near(a.duration, 0.3 / speed); near(lastDelay, 0.1 / speed);
    BOOL wasDirect = directSpringTiming;
    @try {
        for (unsigned direct = 0; direct < 2; direct++) {
            directSpringTiming = direct;
            [UIView animateWithDuration:0.3 delay:0.1 usingSpringWithDamping:0.4 initialSpringVelocity:1
                options:UIViewAnimationOptionCurveLinear animations:^{} completion:nil];
            near(durations.lastObject.doubleValue, 0.3 / speed); near(lastDelay, 0.1 / speed);
            near(lastDamping, 0.4); near(lastVelocity, 1);
        }
    } @finally { directSpringTiming = wasDirect; }
}
static void testHandoffMatrix(void) {
    for (NSUInteger kind = 0; kind < RTHandoffParentCount; kind++) {
        for (NSNumber *duration in @[@0.5, @0.0, @0.05, @0.119999, @0.12, @1.0, @1.000001, @5.0]) {
            for (unsigned delayed = 0; delayed < 2; delayed++) {
                for (unsigned value = 0; value < 3; value++) {
                    resetHandoffFixture();
                    fixtureFinished = value != 0; fixturePosition = (UIViewAnimatingPosition)value;
                    NSInteger expected = kind == RTHandoffProperty ? (NSInteger)fixturePosition : fixtureFinished;
                    deferFixtureCompletions = delayed;
                    __block BOOL returned = NO;
                    __block unsigned calls = 0, animationCalls = 0;
                    NSUInteger before = nativeCompletionCount();
                    startHandoffParent((RTHandoffParent)kind, duration.doubleValue, ^{
                        animationCalls++;
                        double speed = duration.doubleValue >= 0.12 && duration.doubleValue <= 1.0 ? 2.35 : 1.0;
                        double nativeDuration = kind == RTHandoffProperty ? nativeRunningPropertyDuration : durations.lastObject.doubleValue;
                        near(nativeDuration, duration.doubleValue / speed);
                        near(lastDelay, (kind == RTHandoffSimple ? 0.0 : 0.2) / speed);
                        assert(lastOptions == (kind == RTHandoffSimple ? 0 : UIViewAnimationOptionCurveLinear));
                    }, ^(NSInteger actual) {
                        assert(animationCalls == 1);
                        assert(returned == (BOOL)delayed);
                        assert(actual == expected); calls++;
                        expectIndependentHandoffChildren(2.35);
                    });
                    returned = YES;
                    if (delayed) {
                        assert(calls == 0 && nativeCompletionCount() == before);
                        // The fake native call captured its arguments at registration.
                        fixtureFinished = !fixtureFinished;
                        fixturePosition = UIViewAnimatingPositionEnd;
                        deferFixtureCompletions = NO;
                        deliverOneFixtureCompletion();
                    }
                    assert(calls == 1 && nativeCompletionCount() == before + 1);
                    assert(deferredFixtureCompletions.count == 0);
                }
            }
        }
        resetHandoffFixture();
        NSUInteger before = nativeCompletionCount();
        startHandoffParent((RTHandoffParent)kind, 0.5, nil, nil);
        assert(nativeCompletionCount() == before && deferredFixtureCompletions.count == 0);
        assert(kind == RTHandoffProperty ? lastPropertyCompletionWasNil : lastUIKitCompletionWasNil);
        deferFixtureCompletions = YES;
        startHandoffParent((RTHandoffParent)kind, 0.5, nil, nil);
        assert(nativeCompletionCount() == before && deferredFixtureCompletions.count == 0);
    }
    resetHandoffFixture();
}

static void testHandoffGates(void) {
    for (NSUInteger kind = 0; kind < RTHandoffParentCount; kind++) {
        for (unsigned gate = 0; gate < 5; gate++) {
            for (unsigned delayed = 0; delayed < 2; delayed++) {
                resetHandoffFixture();
                atomic_store(&RTEnabled, gate != 0);
                atomic_store(&RTAnimations, gate != 1);
                atomic_store(&RTAnimationFactor, gate == 2 ? 0 : 1.5);
                atomic_store(&RTAnimationExcluded, gate == 3); reducedMotion = gate == 4;
                deferFixtureCompletions = delayed;
                __block unsigned calls = 0;
                startHandoffParent((RTHandoffParent)kind, 0.5, ^{}, ^(NSInteger value) {
                    assert(value == (kind == RTHandoffProperty ? UIViewAnimatingPositionEnd : YES));
                    calls++;
                    expectIndependentHandoffChildren(1.0);
                    // No activation/acceleration snapshot may be cached by the wrapper.
                    atomic_store(&RTEnabled, true); atomic_store(&RTAnimations, true);
                    atomic_store(&RTAnimationExcluded, false); atomic_store(&RTAnimationFactor, 1.5);
                    reducedMotion = NO;
                    expectIndependentHandoffChildren(2.35);
                });
                if (delayed) {
                    assert(calls == 0); deferFixtureCompletions = NO;
                    deliverOneFixtureCompletion();
                }
                assert(calls == 1);
            }
        }
    }
    resetHandoffFixture();
}
static void testHandoffInheritance(void) {
    for (NSNumber *kind in @[@(RTHandoffRegular), @(RTHandoffSimple),
                            @(RTHandoffSpringForward), @(RTHandoffSpringDirect)]) {
        resetHandoffFixture();
        startHandoffParent((RTHandoffParent)kind.unsignedIntegerValue, 0.5, ^{
            [UIView animateWithDuration:0.3 delay:0.1 options:0 animations:^{} completion:nil];
            near(durations.lastObject.doubleValue, 0.3); near(lastDelay, 0.1);
            startHandoffParent(RTHandoffRegular, 0.5, nil, ^(NSInteger value) {
                assert(value == YES); expectIndependentHandoffChildren(2.35);
            });
            // Completion isolation must restore the *outer* animations scope.
            [UIView animateWithDuration:0.3 delay:0.1 options:0 animations:^{} completion:nil];
            near(durations.lastObject.doubleValue, 0.3); near(lastDelay, 0.1);
            [UIView animateWithDuration:0.3 delay:0.1 options:UIViewAnimationOptionOverrideInheritedDuration
                animations:^{} completion:nil];
            near(durations.lastObject.doubleValue, 0.3 / 2.35); near(lastDelay, 0.1 / 2.35);
        }, nil);
    }
}
// Deliver an old callback while a DIFFERENT live scope is active. This detects
// registration-time snapshots as well as restore-to-zero and lost bypass bugs.
static void testHandoffDeferredContexts(void) {
    for (NSUInteger kind = 0; kind < RTHandoffParentCount; kind++) {
        for (unsigned scope = 0; scope < 3; scope++) {
            for (unsigned raises = 0; raises < 2; raises++) {
                resetHandoffFixture();
                fixtureFinished = NO; fixturePosition = UIViewAnimatingPositionCurrent;
                NSException *failure = [NSException exceptionWithName:@"handoff deferred"
                    reason:@"expected completion exception" userInfo:nil];
                __block unsigned calls = 0;
                deferFixtureCompletions = YES;
                startHandoffParent((RTHandoffParent)kind, 0.5, nil, ^(NSInteger value) {
                    assert(value == (kind == RTHandoffProperty ? UIViewAnimatingPositionCurrent : NO));
                    calls++; expectIndependentHandoffChildren(2.35);
                    if (raises) [failure raise];
                });
                assert(calls == 0 && deferredFixtureCompletions.count == 1);
                deferFixtureCompletions = NO;
                void (^deliverInScope)(void) = ^{
                    BOOL caught = NO;
                    @try { deliverOneFixtureCompletion(); }
                    @catch (NSException *exception) { assert(exception == failure); caught = YES; }
                    assert(caught == (BOOL)raises && calls == 1);
                    assert(deferredFixtureCompletions.count == 0);
                    UIViewAnimationOptions options = scope == 2 ? UIViewAnimationOptionOverrideInheritedDuration : 0;
                    [UIView animateWithDuration:0.3 delay:0.1 options:options animations:^{} completion:nil];
                    double uiSpeed = scope == 1 ? 2.35 : 1.0;
                    near(durations.lastObject.doubleValue, 0.3 / uiSpeed); near(lastDelay, 0.1 / uiSpeed);
                    UIViewPropertyAnimator *a = [[UIViewPropertyAnimator alloc] initWithDuration:0.3
                        curve:UIViewAnimationCurveLinear animations:^{}];
                    near(a.duration, scope == 1 ? 0.3 : 0.3 / 2.35);
                };
                if (scope == 0) {
                    startHandoffParent(RTHandoffRegular, 0.5, deliverInScope, nil);
                } else if (scope == 1) {
                    afterPropertyCompletion = deliverInScope;
                    startHandoffParent(RTHandoffProperty, 0.5, nil, ^(NSInteger value) { (void)value; });
                } else {
                    afterUIKitCompletion = deliverInScope;
                    startHandoffParent(RTHandoffSpringDirect, 0.5, nil, ^(NSInteger value) { (void)value; });
                }
                afterUIKitCompletion = nil; afterPropertyCompletion = nil;
                assert(calls == 1);
                expectIndependentHandoffChildren(2.35);
            }
        }
    }
}
static void testHandoffExceptions(void) {
    for (NSUInteger kind = 0; kind < RTHandoffParentCount; kind++) {
        resetHandoffFixture();
        NSException *failure = [NSException exceptionWithName:@"handoff synchronous"
            reason:@"must propagate unchanged" userInfo:nil];
        __block unsigned calls = 0;
        NSUInteger before = nativeCompletionCount();
        BOOL caught = NO;
        @try {
            startHandoffParent((RTHandoffParent)kind, 0.5, nil, ^(NSInteger value) {
                assert(value == (kind == RTHandoffProperty ? UIViewAnimatingPositionEnd : YES));
                calls++; expectIndependentHandoffChildren(2.35); [failure raise];
            });
        } @catch (NSException *exception) { assert(exception == failure); caught = YES; }
        assert(caught && calls == 1 && nativeCompletionCount() == before + 1);
        expectIndependentHandoffChildren(2.35);
        caught = NO; before = nativeCompletionCount();
        @try {
            startHandoffParent((RTHandoffParent)kind, 0.5, ^{ [failure raise]; }, nil);
        } @catch (NSException *exception) { assert(exception == failure); caught = YES; }
        assert(caught && nativeCompletionCount() == before);
        expectIndependentHandoffChildren(2.35);
    }
}
static void testHandoffDeferredLifetimeAndPolicy(void) {
    for (NSUInteger kind = 0; kind < RTHandoffParentCount; kind++) {
        resetHandoffFixture();
        __weak NSObject *weakToken;
        __block unsigned calls = 0;
        deferFixtureCompletions = YES;
        @autoreleasepool {
            NSObject *token = [NSObject new];
            weakToken = token;
            startHandoffParent((RTHandoffParent)kind, 0.5, nil, ^(NSInteger value) {
                assert(value == (kind == RTHandoffProperty ? UIViewAnimatingPositionEnd : YES));
                assert(token == weakToken); calls++;
                // Configuration changed AFTER registration must be read at delivery.
                expectIndependentHandoffChildren(3.7);
                atomic_store(&RTAnimations, false);
                expectIndependentHandoffChildren(1.0);
            });
        }
        assert(weakToken != nil && calls == 0 && deferredFixtureCompletions.count == 1);
        atomic_store(&RTAnimationFactor, 3.0);
        deferFixtureCompletions = NO;
        @autoreleasepool { deliverOneFixtureCompletion(); }
        assert(calls == 1 && deferredFixtureCompletions.count == 0);
        assert(weakToken == nil); // native retention must not outlive delivery
    }
    resetHandoffFixture();
}
static void testHandoffProtectedContexts(void) {
    resetHandoffFixture();
    SBFolderIconZoomAnimator *folder = [SBFolderIconZoomAnimator new];
    for (NSUInteger kind = 0; kind < RTHandoffParentCount; kind++) {
        [folder _performAnimationToFraction:1 withCentralAnimationSettings:lockAnimation()
            delay:0 alreadyAnimating:NO sharedCompletion:^{
                startHandoffParent((RTHandoffParent)kind, 0.5, nil, ^(NSInteger value) {
                    assert(value == (kind == RTHandoffProperty ? UIViewAnimatingPositionEnd : YES));
                    expectIndependentHandoffChildren(1.0);
                });
            }];
        wakeFixtureAnimations = ^{
            startHandoffParent((RTHandoffParent)kind, 0.5, nil, ^(NSInteger value) {
                assert(value == (kind == RTHandoffProperty ? UIViewAnimatingPositionEnd : YES));
                expectIndependentHandoffChildren(1.0);
            });
        };
        [[SBScreenWakeAnimationController new] _startWakeAnimationsForWaking:YES animationSettings:nil];
        wakeFixtureAnimations = nil;
        expectIndependentHandoffChildren(2.35);
    }
    BOOL wasVisible = lockScreenVisible;
    lockScreenVisible = YES;
    atomic_store(&RTUnlockAnimations, true); atomic_store(&RTUnlockAcceleration, 2);
    [[SBCoverSheetSlidingViewController new] _finishTransitionToPresented:NO animated:YES
        withCompletion:^(BOOL done) { assert(done); expectIndependentHandoffChildren(2.8); }];
    atomic_store(&RTUnlockAnimations, false); atomic_store(&RTUnlockAcceleration, 0);
    lockScreenVisible = wasVisible;
    expectIndependentHandoffChildren(2.35);
}
static double RTLayerStoredDuration(CAAnimation *animation, NSString *key) {
    CALayer *layer = [CALayer layer];
    [layer addAnimation:animation forKey:key];
    CAAnimation *stored = [layer animationForKey:key];
    assert(stored != nil);
    return stored.duration;
}
static void testCoreAnimationTiming(void) {
    resetHandoffFixture(); atomic_store(&RTAnimationFactor, 1.0); // 1.9x
    CABasicAnimation *basic = [CABasicAnimation animationWithKeyPath:@"opacity"];
    basic.duration = 0.5;
    near(RTLayerStoredDuration(basic, @"basic"), 0.5 / 1.9);
    near(basic.duration, 0.5); // Caller-owned animation remains untouched.

    CAKeyframeAnimation *keyframe = [CAKeyframeAnimation animationWithKeyPath:@"position"];
    keyframe.duration = 0.4;
    near(RTLayerStoredDuration(keyframe, @"keyframe"), 0.4 / 1.9);
    CATransition *transition = [CATransition animation];
    transition.duration = 0.3;
    near(RTLayerStoredDuration(transition, @"transition"), 0.3 / 1.9);

    CABasicAnimation *loop = [CABasicAnimation animationWithKeyPath:@"opacity"];
    loop.duration = 0.5; loop.repeatCount = 2;
    near(RTLayerStoredDuration(loop, @"loop-count"), 0.5);
    loop = [CABasicAnimation animationWithKeyPath:@"opacity"];
    loop.duration = 0.5; loop.repeatDuration = 2;
    near(RTLayerStoredDuration(loop, @"loop-duration"), 0.5);

    CAAnimationGroup *group = [CAAnimationGroup animation];
    group.duration = 0.5;
    near(RTLayerStoredDuration(group, @"group"), 0.5);
    CASpringAnimation *spring = [CASpringAnimation animationWithKeyPath:@"position"];
    spring.duration = 0.5;
    near(RTLayerStoredDuration(spring, @"spring"), 0.5);
    CABasicAnimation *edge = [CABasicAnimation animationWithKeyPath:@"opacity"];
    edge.duration = 0.119999;
    near(RTLayerStoredDuration(edge, @"short"), 0.119999);
    edge = [CABasicAnimation animationWithKeyPath:@"opacity"];
    edge.duration = 1.000001;
    near(RTLayerStoredDuration(edge, @"long"), 1.000001);

    __block double nested = NAN;
    [UIView animateWithDuration:0.5 animations:^{
        CABasicAnimation *animation = [CABasicAnimation animationWithKeyPath:@"opacity"];
        animation.duration = 0.5;
        nested = RTLayerStoredDuration(animation, @"inside-uikit");
    } completion:nil];
    near(nested, 0.5);
    BOOL wasExecuting = executeRunningAnimations;
    executeRunningAnimations = YES;
    [UIViewPropertyAnimator runningPropertyAnimatorWithDuration:0.5 delay:0 options:0
        animations:^{
            CABasicAnimation *animation = [CABasicAnimation animationWithKeyPath:@"opacity"];
            animation.duration = 0.5;
            nested = RTLayerStoredDuration(animation, @"inside-property");
        } completion:nil];
    executeRunningAnimations = wasExecuting;
    near(nested, 0.5);
    edge = [CABasicAnimation animationWithKeyPath:@"opacity"]; edge.duration = 0.5;
    near(RTLayerStoredDuration(edge, @"after-property-block"), 0.5 / 1.9);

    atomic_store(&RTEnabled, false);
    edge = [CABasicAnimation animationWithKeyPath:@"opacity"]; edge.duration = 0.5;
    near(RTLayerStoredDuration(edge, @"disabled"), 0.5);
    atomic_store(&RTEnabled, true); atomic_store(&RTAnimations, false);
    edge = [CABasicAnimation animationWithKeyPath:@"opacity"]; edge.duration = 0.5;
    near(RTLayerStoredDuration(edge, @"animation-off"), 0.5);
    atomic_store(&RTAnimations, true); atomic_store(&RTAnimationExcluded, true);
    edge = [CABasicAnimation animationWithKeyPath:@"opacity"]; edge.duration = 0.5;
    near(RTLayerStoredDuration(edge, @"excluded"), 0.5);
    atomic_store(&RTAnimationExcluded, false); reducedMotion = YES;
    edge = [CABasicAnimation animationWithKeyPath:@"opacity"]; edge.duration = 0.5;
    near(RTLayerStoredDuration(edge, @"reduce-motion"), 0.5);
    reducedMotion = NO; atomic_store(&RTAnimationFactor, 0.0);
    edge = [CABasicAnimation animationWithKeyPath:@"opacity"]; edge.duration = 0.5;
    near(RTLayerStoredDuration(edge, @"zero"), 0.5);
    resetHandoffFixture(); atomic_store(&RTAnimationFactor, 1.0);
}
static int probeCoreAnimationTiming(void) {
    resetHandoffFixture(); atomic_store(&RTAnimationFactor, 1.0);
    CABasicAnimation *animation = [CABasicAnimation animationWithKeyPath:@"opacity"];
    animation.duration = 0.5;
    double actual = RTLayerStoredDuration(animation, @"probe-core-animation");
    BOOL pass = fabs(actual - 0.5 / 1.9) < 1e-9;
    BOOL knownBaseline = fabs(actual - 0.5) < 1e-9;
    printf("direct Core Animation duration: %.9f expected %.9f %s\n", actual, 0.5 / 1.9,
        pass ? "PASS" : knownBaseline ? "BASELINE_NATIVE" : "UNEXPECTED_FAILURE");
    return pass ? 0 : knownBaseline ? 42 : 43;
}
static void testCoreAnimationSpringBoardBypass(void) {
    resetHandoffFixture(); atomic_store(&RTAnimationFactor, 1.0);
    CABasicAnimation *animation = [CABasicAnimation animationWithKeyPath:@"opacity"];
    animation.duration = 0.5;
    near(RTLayerStoredDuration(animation, @"springboard-native"), 0.5);
}
static void testCompletionHandoff(BOOL springboard) {
    BOOL wasDirect = directSpringTiming, wasRunning = executeRunningAnimations;
    executeRunningAnimations = YES;
    testHandoffMatrix(); testHandoffGates(); testHandoffInheritance();
    testHandoffDeferredContexts(); testHandoffExceptions();
    testHandoffDeferredLifetimeAndPolicy();
    if (springboard) testHandoffProtectedContexts();
    resetHandoffFixture(); atomic_store(&RTAnimationFactor, 1);
    directSpringTiming = wasDirect; executeRunningAnimations = wasRunning;
    puts("PASS: completion handoff; level 1.5 = 2.35x timing, native args/nil/exceptions, deferred execution scopes, inheritance and gates");
}
static int probeCompletionHandoff(void) {
    resetHandoffFixture();
    __block unsigned calls = 0;
    __block NSInteger actualValue = -1;
    __block double parentDuration = NAN, parentDelay = NAN;
    __block double actualDuration = NAN, actualDelay = NAN;
    startHandoffParent(RTHandoffRegular, 0.5, ^{
        parentDuration = durations.lastObject.doubleValue; parentDelay = lastDelay;
    }, ^(NSInteger value) {
        actualValue = value; calls++;
        [UIView animateWithDuration:0.3 delay:0.1 options:0 animations:^{} completion:nil];
        actualDuration = durations.lastObject.doubleValue; actualDelay = lastDelay;
    });
    BOOL valid = calls == 1 && actualValue == YES &&
        fabs(parentDuration - 0.5 / 2.35) < 1e-9 && fabs(parentDelay - 0.2 / 2.35) < 1e-9;
    BOOL pass = valid && fabs(actualDuration - 0.3 / 2.35) < 1e-9 &&
        fabs(actualDelay - 0.1 / 2.35) < 1e-9;
    // Only the exact ae4a67e failure signature is a controlled reproduction.
    // Missing callbacks, different timing, signals and crashes are NOT exit 42.
    BOOL knownMismatch = valid && fabs(actualDuration - 0.3) < 1e-9 &&
        fabs(actualDelay - 0.1) < 1e-9;
    printf("completion-handoff timing: calls=%u value=%ld duration=%.12f delay=%.12f expected=%.12f/%.12f %s\n",
        calls, (long)actualValue, actualDuration, actualDelay, 0.3 / 2.35, 0.1 / 2.35,
        pass ? "PASS" : knownMismatch ? "REPRODUCED_MISMATCH" : "UNEXPECTED_FAILURE");
    return pass ? 0 : knownMismatch ? 42 : 43;
}


static int probeDirectSpring(void) {
    [UIView animateWithDuration:0.5 delay:0 options:0 animations:^{
        [UIView animateWithDuration:0.3 delay:0.1 usingSpringWithDamping:0.4
            initialSpringVelocity:1 options:UIViewAnimationOptionOverrideInheritedDuration
            animations:^{} completion:nil];
    } completion:nil];
    double actual = durations.lastObject.doubleValue;
    double delay = lastDelay;
    BOOL pass = fabs(actual - 0.3 / 1.9) < 1e-9 && fabs(delay - 0.1 / 1.9) < 1e-9;
    printf("direct-spring timing: duration=%.9f delay=%.9f expected=%.9f/%.9f %s\n",
        actual, delay, 0.3 / 1.9, 0.1 / 1.9, pass ? "PASS" : "REPRODUCED_MISMATCH");
    return pass ? 0 : 42;
}

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        useWakeFallback = argc > 1 && strcmp(argv[1], "--wake-fallback") == 0;
        BOOL probe = argc > 1 && strcmp(argv[1], "--probe-spring-direct") == 0;
        BOOL completionProbe = argc > 1 && strcmp(argv[1], "--probe-completion-handoff") == 0;
        BOOL appProcess = argc > 1 && (strcmp(argv[1], "--app-process") == 0 ||
                                          strcmp(argv[1], "--probe-core-animation") == 0);
        BOOL coreProbe = argc > 1 && strcmp(argv[1], "--probe-core-animation") == 0;
        directSpringTiming = probe || appProcess || (argc > 1 && strcmp(argv[1], "--spring-direct") == 0);
        durations = [NSMutableArray array];
        atomic_store(&RTHighRefresh, false);
        atomic_store(&RTAnimationFactor, 1);
        testFixtureClasses();
        RTInstallAnimationHooks(!appProcess);
        if (probe) return probeDirectSpring();
        if (coreProbe) return probeCoreAnimationTiming();
        if (completionProbe) return probeCompletionHandoff();
        if (appProcess) {
            testUIKit(); testPropertyAnimator(); testPhaseTiming(); testSpringScope();
            testCoreAnimationTiming();
            testCompletionHandoff(NO);
            puts("PASS: app-process public/Core Animation timing, direct springs and scope recovery");
            return 0;
        }
        testUIKit(); testPropertyAnimator(); testSpringBoard();
        testCoreAnimationSpringBoardBypass();
        testAccelerationDirection(); testPhaseTiming(); testTimingSnapshot(); testSpringScope(); testFolderAnimations(); testLockAnimations();
        testCompletionHandoff(YES);
        for (unsigned reason = 0; reason < 4; reason++) {
            atomic_store(&RTEnabled, reason != 0);
            atomic_store(&RTAnimations, reason != 1);
            atomic_store(&RTAnimationExcluded, reason == 2);
            reducedMotion = reason == 3;
            [UIView animateWithDuration:0.5 animations:^{}];
            near(durations.lastObject.doubleValue, 0.5);
            UIViewPropertyAnimator *a = [[UIViewPropertyAnimator alloc] initWithDuration:0.5
                curve:UIViewAnimationCurveLinear animations:^{}];
            near(a.duration, 0.5);
            assert([(UICubicTimingParameters *)a.timing curve] == UIViewAnimationCurveLinear);
            SBFAnimationSettings *source = [SBFAnimationSettings new]; source.duration = 0.3; source.speed = 1;
            near([[source BSAnimationSettings] duration], 0.3);
        }
        puts("PASS: Logos fixtures; synchronized delay/duration, native folders, nesting, acceleration, wake/unlock, callbacks, gating");
    }
    return 0;
}
