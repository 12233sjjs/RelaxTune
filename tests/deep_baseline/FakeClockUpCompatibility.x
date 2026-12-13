// FakeClockUp derivative for RelaxTune 0.5.17 TEST (Apache-2.0).
// Original: novi / ichitaso; upstream 753f09310664a55b018b44459f3ee56beacacd81.
// RelaxTune changes: scroll-offset timing exemption; finally-safe loop restore;
// manual normal/saving modes with thermal protection; saved FCU values preserved.
// Does not disable UIScrollView bouncing, inertia, or pull-to-refresh.
#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "../third_party/fakeclockup/upstream/Common.h"
#import "FakeClockUpScrollPolicy.h"
#import "BalancedPowerPolicy.h"
#import "FCUTransitionPolicy.h"
#include <stdatomic.h>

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
static BOOL isEnabled;
static BOOL disableSB;
static BOOL listedApps;
static float durationMulti;
// Bounded immutable records for common desktop animation durations. These are
// populated once before hooks are installed; the setter hot path only reads them.
static NSNumber *RTFCUCommonOriginalDurations[4];
static __thread BOOL isRestoring;
static atomic_bool RTFCUBalancedPower = false;
// Historical internal names retained; this cache now contains thermal state only.
static atomic_bool RTFCUPowerConstrained = true;
static NSLock *RTFCUPowerStateLock;
static id RTFCUThermalObserver;

static BOOL RTFCUEffectiveListedApps(void) {
    return listedApps && RTBalancedAllowsAnimation(
        atomic_load(&RTFCUBalancedPower), isSpringBoard,
        atomic_load(&RTFCUPowerConstrained));
}

static void RTFCURefreshPowerState(void) {
    // Notifications may arrive on a global queue. Serialize state snapshots;
    // animation setters only read the resulting atomics and never take a lock.
    [RTFCUPowerStateLock lock];
    NSProcessInfo *process = [NSProcessInfo processInfo];
    NSProcessInfoThermalState thermal = process.thermalState;
    BOOL constrained = thermal == NSProcessInfoThermalStateSerious ||
        thermal == NSProcessInfoThermalStateCritical;
    atomic_store(&RTFCUPowerConstrained, constrained);
    [RTFCUPowerStateLock unlock];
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

static void settingsChanged(CFNotificationCenterRef center, void *observer, CFStringRef name,
                            const void *object, CFDictionaryRef userInfo) {
    // This new setting is read only; preserve every original FCU preference.
    CFStringRef domain = CFSTR("com.12233sjjs.relaxtune");
    CFPreferencesAppSynchronize(domain);
    id balanced = CFBridgingRelease(CFPreferencesCopyAppValue(CFSTR("BalancedPower"), domain));
    atomic_store(&RTFCUBalancedPower,
        [balanced isKindOfClass:NSNumber.class] ? [balanced boolValue] : NO);
    NSDictionary *dict = [NSDictionary dictionaryWithContentsOfFile:PREF_PATH];
    isEnabled = (BOOL)[dict[@"isEnabled"] ?: @YES boolValue];
    disableSB = (BOOL)[dict[@"disableSB"] ?: @NO boolValue];
    BOOL whitelistMode = (BOOL)[dict[kWhitelistMode] ?: @YES boolValue];
    if (isSpringBoard) {
        listedApps = !disableSB;
    } else {
        NSString *prefix = whitelistMode ? kEnablePrefix : kDisablePrefix;
        BOOL inList = bundleID && [dict[[prefix stringByAppendingString:bundleID]] boolValue];
        listedApps = whitelistMode ? inList : !inList;
    }
    float duration = (float)[dict[@"duration"] ?: @0.4 floatValue];
    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;
    durationMulti = RTFCUTransitionMultiplier(durationMulti);
}

@interface CAAnimation (FakeClockUp)
@property (nonatomic, strong) NSNumber *fcuOriginalDuration;
@end

// Exact equality recognizes only these finite double values. Signed zero,
// NaNs, and every adjacent representable value fall through to ordinary boxing.
static void RTFCUInitializeCommonOriginalDurations(void) {
    RTFCUCommonOriginalDurations[0] = @0.25;
    RTFCUCommonOriginalDurations[1] = @0.30;
    RTFCUCommonOriginalDurations[2] = @0.35;
    RTFCUCommonOriginalDurations[3] = @0.5;
}
static NSNumber *RTFCUOriginalDurationNumber(CFTimeInterval duration) {
    if (duration == 0.25) return RTFCUCommonOriginalDurations[0];
    if (duration == 0.30) return RTFCUCommonOriginalDurations[1];
    if (duration == 0.35) return RTFCUCommonOriginalDurations[2];
    if (duration == 0.5) return RTFCUCommonOriginalDurations[3];
    return @(duration);
}

// A new native duration invalidates a previous accelerated-duration record.
// Keep records during restoration and an eligible spring's superclass forward.
static void RTFCUClearStaleDuration(CAAnimation *animation) {
    if (!isRestoring && (!isEnabled || !RTFCUEffectiveListedApps() ||
        RTFCUShouldPreserveScrollTiming(animation))) {
        // The usual balanced/native path has no record. Avoid an unnecessary
        // associated-object write; a real stale record must still be cleared.
        if (animation.fcuOriginalDuration != nil) animation.fcuOriginalDuration = nil;
    }
}

%hook CASpringAnimation
- (void)setDamping:(CGFloat)damping {
    %orig(RTFCUShouldTimeScale(self, isEnabled, RTFCUEffectiveListedApps(), isRestoring)
              ? damping / durationMulti : damping);
}
- (void)setStiffness:(CGFloat)stiffness {
    %orig(RTFCUShouldTimeScale(self, isEnabled, RTFCUEffectiveListedApps(), isRestoring)
              ? stiffness / (durationMulti * durationMulti) : stiffness);
}
- (void)setVelocity:(CGFloat)velocity {
    %orig(RTFCUShouldTimeScale(self, isEnabled, RTFCUEffectiveListedApps(), isRestoring)
              ? velocity / durationMulti : velocity);
}
- (void)setDuration:(CFTimeInterval)duration {
    if (!RTFCUShouldTimeScale(self, isEnabled, RTFCUEffectiveListedApps(), isRestoring)) {
        RTFCUClearStaleDuration(self);
        %orig;
        return;
    }
    self.fcuOriginalDuration = RTFCUOriginalDurationNumber(duration);
    %orig(duration * durationMulti);
}
%end

%hook CAAnimation
%property (nonatomic, strong) NSNumber *fcuOriginalDuration;
- (void)setDuration:(CFTimeInterval)duration {
    if (!RTFCUShouldTimeScale(self, isEnabled, RTFCUEffectiveListedApps(), isRestoring) ||
        [self isKindOfClass:%c(CASpringAnimation)]) {
        RTFCUClearStaleDuration(self);
        %orig;
        return;
    }
    self.fcuOriginalDuration = RTFCUOriginalDurationNumber(duration);
    %orig(duration * durationMulti);
}
%end

%hook CALayer
- (void)addAnimation:(CAAnimation *)anim forKey:(NSString *)key {
    // Nonrepeating animations never consume this record; avoid the associated
    // lookup in that common case. Keep the original repeat/restore guard below.
    NSNumber *original = anim.repeatCount > 0 ? anim.fcuOriginalDuration : nil;
    if (original && anim.repeatCount > 0) {
        anim.fcuOriginalDuration = nil;
        BOOL previous = isRestoring;
        isRestoring = YES;
        @try { anim.duration = original.doubleValue; }
        @finally { isRestoring = previous; }
    }
    %orig;
}
%end

%ctor {
    @autoreleasepool {
        if (!isUIAppProcess()) return;
        bundleID = hostBundleID();
        isSpringBoard = [bundleID isEqualToString:@"com.apple.springboard"] ||
                       [bundleID hasPrefix:@"com.apple.chrono.WidgetRenderer"];
        // Ordinary apps/extensions are native in both modes: do not install
        // hooks or subscribe/read settings for a process that cannot use FCU.
        if (!isSpringBoard) return;
        // App timing is native in both manual modes. Only desktop/WidgetRenderer
        // needs thermal observation; system Low Power Mode is never queried here.
        if (isSpringBoard) RTFCUStartPowerObservation();
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
                                        settingsChanged, CFSTR("com.12233sjjs.relaxtune.changed"), NULL,
                                        CFNotificationSuspensionBehaviorCoalesce);
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
                                        settingsChanged, CFSTR(Notify_Preferences), NULL,
                                        CFNotificationSuspensionBehaviorCoalesce);
        settingsChanged(NULL, NULL, NULL, NULL, NULL);
        RTFCUInitializeCommonOriginalDurations();
        %init;
    }
}
