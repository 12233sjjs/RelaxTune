#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import "Common.h"

// Enabled only Apps
static BOOL isUIAppProcess(void) {
    NSString *path = [NSProcessInfo processInfo].arguments.firstObject;
    //NSLog(@"isUIAppProcess:%@",path);
    return [path containsString:@".app/"] || [path containsString:@".appex/"];
}
// App extensions follow their host app's list setting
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

#pragma mark - Settings

static BOOL isEnabled;
static BOOL disableSB;
static BOOL listedApps;
static float durationMulti;

static void settingsChanged(CFNotificationCenterRef center, void *observer, CFStringRef name, const void *object, CFDictionaryRef userInfo) {
    NSDictionary *dict = [NSDictionary dictionaryWithContentsOfFile:PREF_PATH];
    
    isEnabled = (BOOL)[dict[@"isEnabled"] ?: @YES boolValue];
    disableSB = (BOOL)[dict[@"disableSB"] ?: @NO boolValue];
    // Whitelist: enabled only in listed apps / Blacklist: disabled in listed apps
    BOOL whitelistMode = (BOOL)[dict[kWhitelistMode] ?: @YES boolValue];
    
    if (isSpringBoard) {
        // Own switch, independent of Whitelist Mode
        listedApps = !disableSB;
    } else {
        NSString *prefix = whitelistMode ? kEnablePrefix : kDisablePrefix;
        BOOL inList = bundleID && [dict[[prefix stringByAppendingString:bundleID]] boolValue];
        listedApps = whitelistMode ? inList : !inList;
    }
    NSLog(@"isSpringBoard:%d listedApps:%d bundleID:%@", isSpringBoard, listedApps, bundleID);
    float duration = (float)[dict[@"duration"] ?: @0.4 floatValue];
    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;
}

@interface CAAnimation (FakeClockUp)
@property (nonatomic, strong) NSNumber *fcuOriginalDuration;
@end

// Set while restoring a repeating animation's duration
static __thread BOOL isRestoring;

#pragma mark - Spring Animation
// Time-scales the spring by durationMulti; bounce stays the same (mass unchanged)
%hook CASpringAnimation
- (void)setDamping:(CGFloat)damping {
    %orig(isEnabled && listedApps ? damping / durationMulti : damping);
}

- (void)setStiffness:(CGFloat)stiffness {
    %orig(isEnabled && listedApps ? stiffness / (durationMulti * durationMulti) : stiffness);
}

- (void)setVelocity:(CGFloat)velocity {
    %orig(isEnabled && listedApps ? velocity / durationMulti : velocity);
}

- (void)setDuration:(CFTimeInterval)duration {
    if (isRestoring || !isEnabled || !listedApps) {
        %orig;
        return;
    }
    self.fcuOriginalDuration = @(duration);
    %orig(duration * durationMulti);
}
%end

#pragma mark - Animation Duration
%hook CAAnimation
%property (nonatomic, strong) NSNumber *fcuOriginalDuration;

- (void)setDuration:(CFTimeInterval)duration {
    //NSLog(@"setDuration CAAnimation:%f", duration);
    // Prevents double scaling if CASpringAnimation's %orig reaches here
    if (isRestoring || !isEnabled || !listedApps || [self isKindOfClass:%c(CASpringAnimation)]) {
        %orig;
        return;
    }
    self.fcuOriginalDuration = @(duration);
    %orig(duration * durationMulti);
}
%end

#pragma mark - Repeating Animation
%hook CALayer
- (void)addAnimation:(CAAnimation *)anim forKey:(NSString *)key {
    // Keep looping animations (cursor blink, icon jiggle) at normal speed
    NSNumber *original = anim.fcuOriginalDuration;
    if (original && anim.repeatCount > 0) {
        anim.fcuOriginalDuration = nil;
        isRestoring = YES;
        anim.duration = original.doubleValue;
        isRestoring = NO;
    }
    %orig;
}
%end

%ctor {
    @autoreleasepool {
        // Enabled only Apps
        if (!isUIAppProcess()) return;

        bundleID = hostBundleID();
        // Widget renderers follow the SpringBoard switch
        isSpringBoard = [bundleID isEqualToString:@"com.apple.springboard"]
                     || [bundleID hasPrefix:@"com.apple.chrono.WidgetRenderer"];
        // Settings Changed
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(),
                                        NULL,
                                        settingsChanged,
                                        CFSTR(Notify_Preferences),
                                        NULL,
                                        CFNotificationSuspensionBehaviorCoalesce);

        settingsChanged(NULL, NULL, NULL, NULL, NULL);

        %init;
    }
}
