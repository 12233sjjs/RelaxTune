// FakeClockUp derivative for RelaxTune 0.5.43 TEST (Apache-2.0).
// Original: novi / ichitaso; upstream 753f09310664a55b018b44459f3ee56beacacd81.
// RelaxTune changes: scroll-offset timing exemption; finally-safe loop restore;
// performance/saving/smart modes with thermal protection; saved FCU values preserved.
// Does not disable UIScrollView bouncing, inertia, or pull-to-refresh.
#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "../third_party/fakeclockup/upstream/Common.h"
#import "FakeClockUpScrollPolicy.h"
#import "BalancedPowerPolicy.h"
#import "FCUTransitionPolicy.h"
#include <stdatomic.h>
#include <math.h>

static BOOL isUIAppProcess(void) {
    NSString *path = [NSProcessInfo processInfo].arguments.firstObject;
    return [path containsString:@".app/"] || [path containsString:@".appex/"];
}
static NSString *hostBundleID(void) {
    NSBundle *bundle = [NSBundle mainBundle];
    if ([bundle.bundlePath.pathExtension isEqualToString:@"appex"]) {
        NSString *appPath = bundle.bundlePath.stringByDeletingLastPathComponent.stringByDeletingLastPathComponent;
        return [NSBundle bundleWithPath:appPath].bundleIdentifier ?: bundle.bundleIdentifier;
    }
    return bundle.bundleIdentifier;
}
static NSString *bundleID;
static BOOL isSpringBoard;
// Exactly one word: a reader can never pair an old admission with a new
// multiplier. Writers serialize the read-modify-publish, not animation work.
typedef struct {
    float multiplier;
    bool enabled, listed, saving, smart;
} RTFCUConfig;
_Static_assert(sizeof(RTFCUConfig) == 8 && __atomic_always_lock_free(8, 0), "lock-free snapshot");
static _Atomic(RTFCUConfig) RTFCUSettings;
// A single sample covers both policies even when a mode change races a notification.
enum { RTFCUNominal = 0, RTFCUConstrained = 1, RTFCUFair = 2 };
static NSLock *RTFCUWriterLock;
static RTFCUConfig RTFCUReadConfig(void) { return atomic_load(&RTFCUSettings); }
// Bounded immutable records for common desktop animation durations. These are
// populated once before hooks are installed; the setter hot path only reads them.
static NSNumber *RTFCUCommonOriginalDurations[6];
static __thread BOOL isRestoring;
static __thread const void *RTFCUSpringForward;
// Public initialVelocity and legacy velocity may forward to one another.
// Scope the bypass to this animation and this thread, never the whole process.
static __thread const void *RTFCUVelocityForward;
// Historical internal names retained; this cache now contains thermal state only.
static atomic_uint RTFCUPowerConstrained = RTFCUConstrained;
static NSLock *RTFCUPowerStateLock;
static id RTFCUThermalObserver;
static atomic_bool RTFCUHooksInstalled = false;
// At most one main-queue admission check is pending while hooks are dormant.
static atomic_bool RTFCUHookCheckQueued = false;
static void RTFCUEnsureHooksForCurrentConfig(void);

static BOOL RTFCUConfigWantsTiming(RTFCUConfig config) {
    return config.enabled && config.listed && config.multiplier != 1.0f && !config.saving;
}

static BOOL RTFCUEffectiveListedApps(RTFCUConfig config) {
    unsigned thermal = atomic_load(&RTFCUPowerConstrained);
    return config.listed && RTBalancedAllowsAnimation(
        config.saving, isSpringBoard,
        config.smart ? thermal != RTFCUNominal : thermal == RTFCUConstrained);
}

static void RTFCURefreshPowerState(void) {
    // Notifications may arrive on a global queue. Serialize state snapshots;
    // animation setters only read the resulting atomics and never take a lock.
    [RTFCUPowerStateLock lock];
    NSProcessInfo *process = [NSProcessInfo processInfo];
    NSProcessInfoThermalState thermal = process.thermalState;
    BOOL constrained = thermal == NSProcessInfoThermalStateSerious ||
        thermal == NSProcessInfoThermalStateCritical;
    // Treat unknown states like Fair: only an explicit Nominal admits smart.
    unsigned state = constrained ? RTFCUConstrained :
        (thermal == NSProcessInfoThermalStateNominal ? RTFCUNominal : RTFCUFair);
    atomic_store(&RTFCUPowerConstrained, state);
    [RTFCUPowerStateLock unlock];
    RTFCUEnsureHooksForCurrentConfig();
}

static void RTFCUStartPowerObservation(void) {
    RTFCUPowerStateLock = [NSLock new];
    // Foundation requires thermalState access before thermal notification
    // registration. Snapshot again after subscribing to close the startup gap.
    (void)[NSProcessInfo processInfo].thermalState;
    NSNotificationCenter *center = [NSNotificationCenter defaultCenter];
    RTFCUThermalObserver = [center addObserverForName:NSProcessInfoThermalStateDidChangeNotification
        object:nil queue:nil usingBlock:^(NSNotification *notification) {
            RTFCURefreshPowerState();
        }];
    RTFCURefreshPowerState();
}

static BOOL RTFCUBoolPreference(NSDictionary *dict, NSString *key, BOOL fallback) {
    id value = dict[key];
    return [value isKindOfClass:NSNumber.class] ? [value boolValue] : fallback;
}

static float RTFCUFloatPreference(NSDictionary *dict, NSString *key, float fallback) {
    id value = dict[key];
    if (![value isKindOfClass:NSNumber.class]) return fallback;
    double number = [value doubleValue];
    if (!isfinite(number)) return fallback;
    float result = (float)number;
    return isfinite(result) ? result : fallback;
}

static void RTFCULoadEngine(RTFCUConfig *config) {
    id loaded = [NSDictionary dictionaryWithContentsOfFile:PREF_PATH];
    NSDictionary *dict = [loaded isKindOfClass:NSDictionary.class] ? loaded : @{};
    BOOL isEnabled = RTFCUBoolPreference(dict, @"isEnabled", YES);
    BOOL disableSB = RTFCUBoolPreference(dict, @"disableSB", NO);
    BOOL listedApps = !disableSB;
    if (!isSpringBoard) {
        BOOL whitelistMode = RTFCUBoolPreference(dict, kWhitelistMode, YES);
        NSString *prefix = whitelistMode ? kEnablePrefix : kDisablePrefix;
        BOOL inList = bundleID && RTFCUBoolPreference(
            dict, [prefix stringByAppendingString:bundleID], NO);
        listedApps = whitelistMode ? inList : !inList;
    }
    float durationMulti;
    float duration = RTFCUFloatPreference(dict, @"duration", 0.4f);
    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;
    durationMulti = RTFCUTransitionMultiplier(durationMulti);
    config->enabled = isEnabled;
    config->listed = listedApps;
    config->multiplier = durationMulti;
}

static void settingsChanged(CFNotificationCenterRef center, void *observer, CFStringRef name,
                            const void *object, CFDictionaryRef userInfo) {
    // Startup and legacy broadcasts read both stores. Typed notifications
    // reload only their own domain, preserving the other part of the snapshot.
    BOOL engineOnly = name && CFEqual(name, CFSTR(Notify_Preferences));
    BOOL modeOnly = name && CFEqual(name, CFSTR("com.12233sjjs.relaxtune.power"));
    [RTFCUWriterLock lock];
    @try {
        RTFCUConfig next = RTFCUReadConfig();
        if (!engineOnly) {
            CFStringRef domain = CFSTR("com.12233sjjs.relaxtune");
            CFPreferencesAppSynchronize(domain);
            id balanced = CFBridgingRelease(CFPreferencesCopyAppValue(CFSTR("BalancedPower"), domain));
            BOOL numeric = [balanced isKindOfClass:NSNumber.class];
            BOOL finiteMode = numeric && isfinite([balanced doubleValue]);
            next.smart = finiteMode && [balanced isEqualToNumber:@2];
            next.saving = finiteMode && !next.smart && [balanced boolValue];
        }
        if (!modeOnly) RTFCULoadEngine(&next);
        atomic_store(&RTFCUSettings, next);
    } @catch (NSException *exception) {
        // Keep the last fully published snapshot if a preference bridge throws.
        (void)exception;
    } @finally { [RTFCUWriterLock unlock]; }
    RTFCUEnsureHooksForCurrentConfig();
}

@interface CAAnimation (FakeClockUp)
@property (nonatomic, strong) NSNumber *fcuOriginalDuration;
@end

@interface CASpringAnimation (FakeClockUp)
@property (nonatomic, strong) NSNumber *fcuSpringScaled;
@end

// Exact equality recognizes only these finite double values. Signed zero,
// NaNs, and every adjacent representable value fall through to ordinary boxing.
static void RTFCUInitializeCommonOriginalDurations(void) {
    RTFCUCommonOriginalDurations[0] = @0.25;
    RTFCUCommonOriginalDurations[1] = @0.30;
    RTFCUCommonOriginalDurations[2] = @0.35;
    RTFCUCommonOriginalDurations[3] = @0.5;
    RTFCUCommonOriginalDurations[4] = @0.2;
    RTFCUCommonOriginalDurations[5] = @0.4;
}
static NSNumber *RTFCUOriginalDurationNumber(CFTimeInterval duration) {
    if (duration == 0.25) return RTFCUCommonOriginalDurations[0];
    if (duration == 0.30) return RTFCUCommonOriginalDurations[1];
    if (duration == 0.35) return RTFCUCommonOriginalDurations[2];
    if (duration == 0.5) return RTFCUCommonOriginalDurations[3];
    if (duration == 0.2) return RTFCUCommonOriginalDurations[4];
    if (duration == 0.4) return RTFCUCommonOriginalDurations[5];
    return @(duration);
}

// Only called after the current setter has already chosen native timing.
static void RTFCUClearStaleDuration(CAAnimation *animation) {
    if (!isRestoring) {
        if (animation.fcuOriginalDuration != nil) animation.fcuOriginalDuration = nil;
    }
}

%hook CASpringAnimation
%property (nonatomic, strong) NSNumber *fcuSpringScaled;
- (void)setDamping:(CGFloat)damping {
    if (damping == 0.0) { %orig; return; }
    RTFCUConfig config = RTFCUReadConfig();
    if (!RTFCUConfigWantsTiming(config)) { %orig; return; }
    if (RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)) {
        self.fcuSpringScaled = @YES;
        damping /= config.multiplier;
    }
    %orig(damping);
}
- (void)setStiffness:(CGFloat)stiffness {
    if (stiffness == 0.0) { %orig; return; }
    RTFCUConfig config = RTFCUReadConfig();
    if (!RTFCUConfigWantsTiming(config)) { %orig; return; }
    if (RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)) {
        self.fcuSpringScaled = @YES;
        stiffness /= (config.multiplier * config.multiplier);
    }
    %orig(stiffness);
}
- (void)setInitialVelocity:(CGFloat)velocity {
    if (RTFCUVelocityForward == (__bridge const void *)self) { %orig; return; }
    // Positive finite timing factors preserve signed zero. Keep alias guards active.
    if (velocity != 0.0) {
        RTFCUConfig config = RTFCUReadConfig();
        if (RTFCUConfigWantsTiming(config) &&
            RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)) {
            self.fcuSpringScaled = @YES;
            velocity = RTFCUTimeScaledVelocity(velocity, config.multiplier);
        }
    }
    const void *previous = RTFCUVelocityForward;
    RTFCUVelocityForward = (__bridge const void *)self;
    @try { %orig(velocity); }
    @finally { RTFCUVelocityForward = previous; }
}
- (void)setVelocity:(CGFloat)velocity {
    if (RTFCUVelocityForward == (__bridge const void *)self) { %orig; return; }
    // Positive finite timing factors preserve signed zero. Keep alias guards active.
    if (velocity != 0.0) {
        RTFCUConfig config = RTFCUReadConfig();
        if (RTFCUConfigWantsTiming(config) &&
            RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)) {
            self.fcuSpringScaled = @YES;
            velocity = RTFCUTimeScaledVelocity(velocity, config.multiplier);
        }
    }
    const void *previous = RTFCUVelocityForward;
    RTFCUVelocityForward = (__bridge const void *)self;
    @try { %orig(velocity); }
    @finally { RTFCUVelocityForward = previous; }
}
- (void)setDuration:(CFTimeInterval)duration {
    // Native restoration already suppresses scaling and stale-record cleanup.
    // The superclass hook also observes this thread-local flag.
    if (isRestoring) { %orig; return; }
    RTFCUConfig config = RTFCUReadConfig();
    if (!RTFCUConfigWantsTiming(config)) {
        RTFCUClearStaleDuration(self);
        const void *previous = RTFCUSpringForward;
        RTFCUSpringForward = (__bridge const void *)self;
        @try { %orig; }
        @finally { RTFCUSpringForward = previous; }
        return;
    }
    if (RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)) {
        // A duration read from the already-rescaled spring's settlingDuration
        // is accelerated by its physics parameters. Scaling it again cuts the
        // settle short. Only a value observed from this animation qualifies.
        BOOL durationAlreadyScaled = self.fcuSpringScaled != nil &&
            duration == self.settlingDuration;
        if (durationAlreadyScaled) {
            self.fcuOriginalDuration =
                RTFCUOriginalDurationNumber(duration / config.multiplier);
        } else {
            self.fcuOriginalDuration = RTFCUOriginalDurationNumber(duration);
            duration *= config.multiplier;
        }
    } else RTFCUClearStaleDuration(self);
    // Only bypass our own superclass forward, never another object or thread.
    const void *previous = RTFCUSpringForward;
    RTFCUSpringForward = (__bridge const void *)self;
    @try { %orig(duration); }
    @finally { RTFCUSpringForward = previous; }
}
%end

%hook CAAnimation
%property (nonatomic, strong) NSNumber *fcuOriginalDuration;
- (void)setDuration:(CFTimeInterval)duration {
    if (RTFCUSpringForward == (__bridge const void *)self || isRestoring) {
        %orig;
        return;
    }
    RTFCUConfig config = RTFCUReadConfig();
    if (!RTFCUConfigWantsTiming(config)) {
        RTFCUClearStaleDuration(self);
        %orig;
        return;
    }
    if (!RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)) {
        RTFCUClearStaleDuration(self);
        %orig;
        return;
    }
    if ([self isKindOfClass:%c(CASpringAnimation)]) { %orig; return; }
    self.fcuOriginalDuration = RTFCUOriginalDurationNumber(duration);
    %orig(duration * config.multiplier);
}
%end

%hook CALayer
- (void)addAnimation:(CAAnimation *)anim forKey:(NSString *)key {
    // A keyPath may be assigned after duration. Recheck protected scroll paths
    // at the commit boundary so the animation never enters Core Animation with
    // an FCU-scaled duration. This is one add-time check, not a frame hook.
    float repeatCount = anim ? anim.repeatCount : 0.0f;
    BOOL preserveScroll = anim && RTFCUShouldPreserveScrollTiming(anim);
    NSNumber *original = (preserveScroll || repeatCount > 0.0f)
        ? anim.fcuOriginalDuration : nil;
    if (original) {
        anim.fcuOriginalDuration = nil;
        BOOL previous = isRestoring;
        isRestoring = YES;
        @try { anim.duration = original.doubleValue; }
        @finally { isRestoring = previous; }
    }
    %orig;
}
%end

// Install once, on the UI thread, only after the current snapshot admits desktop
// timing. Thermal and preference observers remain active while hooks are dormant.
static void RTFCUEnsureHooksForCurrentConfig(void) {
    if (atomic_load(&RTFCUHooksInstalled)) return;
    if (!NSThread.isMainThread) {
        // Inactive notifications need no queued block. An active request is
        // only a hint: the main-thread path below still checks the latest state.
        RTFCUConfig pendingConfig = RTFCUReadConfig();
        if (!(RTFCUConfigWantsTiming(pendingConfig) &&
              RTFCUEffectiveListedApps(pendingConfig))) return;
        if (atomic_exchange(&RTFCUHookCheckQueued, true)) return;
        dispatch_async(dispatch_get_main_queue(), ^{
            // Clear before rechecking so a racing publication can request a
            // follow-up; clearing afterward could strand the final update.
            atomic_store(&RTFCUHookCheckQueued, false);
            RTFCUEnsureHooksForCurrentConfig();
        });
        return;
    }
    if (atomic_load(&RTFCUHooksInstalled)) return;
    RTFCUConfig config = RTFCUReadConfig();
    if (!RTFCUConfigWantsTiming(config) || !RTFCUEffectiveListedApps(config)) return;
    bool expected = false;
    if (!atomic_compare_exchange_strong(&RTFCUHooksInstalled, &expected, true)) return;
    RTFCUInitializeCommonOriginalDurations();
    %init;
}

%ctor {
    @autoreleasepool {
        if (!isUIAppProcess()) return;
        bundleID = hostBundleID();
        isSpringBoard = [bundleID isEqualToString:@"com.apple.springboard"] ||
                       [bundleID hasPrefix:@"com.apple.chrono.WidgetRenderer"];
        // Ordinary apps/extensions are native in all modes: do not install
        // hooks or subscribe/read settings for a process that cannot use FCU.
        if (!isSpringBoard) return;
        // Only desktop/WidgetRenderer needs thermal observation, never system LPM.
        RTFCUWriterLock = [NSLock new];
        if (isSpringBoard) RTFCUStartPowerObservation();
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
                                        settingsChanged, CFSTR("com.12233sjjs.relaxtune.changed"), NULL,
                                        CFNotificationSuspensionBehaviorCoalesce);
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
                                        settingsChanged, CFSTR(Notify_Preferences), NULL,
                                        CFNotificationSuspensionBehaviorCoalesce);
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
                                        settingsChanged, CFSTR("com.12233sjjs.relaxtune.power"), NULL,
                                        CFNotificationSuspensionBehaviorCoalesce);
        settingsChanged(NULL, NULL, NULL, NULL, NULL);
    }
}
