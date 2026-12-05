// FakeClockUp derivative for RelaxTune 0.5.14 TEST (Apache-2.0).
// Original: novi / ichitaso; upstream 753f09310664a55b018b44459f3ee56beacacd81.
// RelaxTune changes: scroll-offset timing exemption; finally-safe loop restore.
// Does not disable UIScrollView bouncing, inertia, or pull-to-refresh.
#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "../third_party/fakeclockup/upstream/Common.h"
#import "FakeClockUpScrollPolicy.h"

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
static __thread BOOL isRestoring;

static void settingsChanged(CFNotificationCenterRef center, void *observer, CFStringRef name,
                            const void *object, CFDictionaryRef userInfo) {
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
}

@interface CAAnimation (FakeClockUp)
@property (nonatomic, strong) NSNumber *fcuOriginalDuration;
@end

// A reused animation may have recorded a previous, accelerated duration. A new
// protected-path duration must not later restore that stale value for a loop.
static void RTFCUClearStaleDuration(CAAnimation *animation) {
    if (!isRestoring && isEnabled && listedApps &&
        RTFCUShouldPreserveScrollTiming(animation)) animation.fcuOriginalDuration = nil;
}

%hook CASpringAnimation
- (void)setDamping:(CGFloat)damping {
    %orig(RTFCUShouldTimeScale(self, isEnabled, listedApps, isRestoring)
              ? damping / durationMulti : damping);
}
- (void)setStiffness:(CGFloat)stiffness {
    %orig(RTFCUShouldTimeScale(self, isEnabled, listedApps, isRestoring)
              ? stiffness / (durationMulti * durationMulti) : stiffness);
}
- (void)setVelocity:(CGFloat)velocity {
    %orig(RTFCUShouldTimeScale(self, isEnabled, listedApps, isRestoring)
              ? velocity / durationMulti : velocity);
}
- (void)setDuration:(CFTimeInterval)duration {
    if (!RTFCUShouldTimeScale(self, isEnabled, listedApps, isRestoring)) {
        RTFCUClearStaleDuration(self);
        %orig;
        return;
    }
    self.fcuOriginalDuration = @(duration);
    %orig(duration * durationMulti);
}
%end

%hook CAAnimation
%property (nonatomic, strong) NSNumber *fcuOriginalDuration;
- (void)setDuration:(CFTimeInterval)duration {
    if (!RTFCUShouldTimeScale(self, isEnabled, listedApps, isRestoring) ||
        [self isKindOfClass:%c(CASpringAnimation)]) {
        RTFCUClearStaleDuration(self);
        %orig;
        return;
    }
    self.fcuOriginalDuration = @(duration);
    %orig(duration * durationMulti);
}
%end

%hook CALayer
- (void)addAnimation:(CAAnimation *)anim forKey:(NSString *)key {
    NSNumber *original = anim.fcuOriginalDuration;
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
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
                                        settingsChanged, CFSTR(Notify_Preferences), NULL,
                                        CFNotificationSuspensionBehaviorCoalesce);
        settingsChanged(NULL, NULL, NULL, NULL, NULL);
        %init;
    }
}
