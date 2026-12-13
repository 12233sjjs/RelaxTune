#import <UIKit/UIKit.h>
#import <notify.h>
#import <sys/wait.h>
#import <dispatch/dispatch.h>
#import "Settings.h"
#import "BalancedPowerPolicy.h"
#include <stdlib.h>

static BOOL RTSpringBoard;
static atomic_bool RTSettingsReloadQueued = false;
static dispatch_source_t RTZombieTimer;
static int RTRespringToken = -1;
static atomic_bool RTAppNetworkHooksInstalled = false;
static void RTUpdateZombieReaping(void);

static void RTSettingsChanged(CFNotificationCenterRef center, void *observer,
                               CFStringRef name, const void *object, CFDictionaryRef info) {
    // Only one pending read per queue turn. Release the claim *before* the
    // snapshot so a write racing with the read can schedule a follow-up.
    if (atomic_exchange(&RTSettingsReloadQueued, true)) return;
    dispatch_async(dispatch_get_main_queue(), ^{
        atomic_store(&RTSettingsReloadQueued, false);
        RTLoadSettings(RTSpringBoard);
        if (!RTSpringBoard && RTShouldLoadAppHooks()) {
            RTInstallAppNetworkHooksIfNeeded();
            RTInstallSocketHookIfNeeded();
        }
        if (RTSpringBoard) RTInstallVisualDimmingHooks(YES);
        RTUpdateZombieReaping();
    });
}

static void RTUpdateZombieReaping(void) {
    if (!RTSpringBoard) return;
    BOOL enabled = RTBalancedShouldRunZombieTimer(atomic_load(&RTEnabled),
        atomic_load(&RTZombieReap), atomic_load(&RTBalancedPower));
    if (enabled && !RTZombieTimer) {
        dispatch_queue_t queue = dispatch_get_global_queue(QOS_CLASS_UTILITY, 0);
        RTZombieTimer = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, queue);
        dispatch_source_set_timer(RTZombieTimer,
            dispatch_time(DISPATCH_TIME_NOW, 5 * NSEC_PER_SEC),
            5 * NSEC_PER_SEC, NSEC_PER_SEC);
        dispatch_source_set_event_handler(RTZombieTimer, ^{
            int status;
            while (waitpid(-1, &status, WNOHANG) > 0) {}
        });
        dispatch_resume(RTZombieTimer);
    } else if (!enabled && RTZombieTimer) {
        dispatch_source_cancel(RTZombieTimer);
        RTZombieTimer = nil;
    }
}

%group RTApps

%hook NSURLSessionConfiguration
+ (NSURLSessionConfiguration *)defaultSessionConfiguration {
    NSURLSessionConfiguration *config = %orig;
    if (atomic_load(&RTEnabled) && atomic_load(&RTNetwork)) config.waitsForConnectivity = YES;
    return config;
}
+ (NSURLSessionConfiguration *)ephemeralSessionConfiguration {
    NSURLSessionConfiguration *config = %orig;
    if (atomic_load(&RTEnabled) && atomic_load(&RTNetwork)) config.waitsForConnectivity = YES;
    return config;
}
%end
%end

// Installation is process-lifetime only: turning a feature off leaves an
// existing hook in place, whose replacement still checks the current settings.
void RTInstallAppNetworkHooksIfNeeded(void) {
    if (RTSpringBoard || !RTShouldLoadAppHooks() ||
        [NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.apple.springboard"] ||
        !atomic_load(&RTEnabled) || !atomic_load(&RTNetwork)) return;
    bool expected = false;
    if (atomic_compare_exchange_strong(&RTAppNetworkHooksInstalled, &expected, true)) {
        %init(RTApps);
    }
}

%ctor {
    @autoreleasepool {
        NSBundle *mainBundle = NSBundle.mainBundle;
        NSString *bundleIdentifier = mainBundle.bundleIdentifier;
        BOOL isApplicationBundle = [mainBundle.bundlePath.pathExtension isEqualToString:@"app"];
        if (!RTShouldLoadMainTweak(bundleIdentifier, isApplicationBundle)) return;
        RTSpringBoard = [bundleIdentifier isEqualToString:@"com.apple.springboard"];
        // Restrict hooks to app processes without consulting external blacklists.
        if (!RTSpringBoard && !RTShouldLoadAppHooks()) return;
        RTLoadSettings(RTSpringBoard);
        CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL,
            RTSettingsChanged, CFSTR("com.12233sjjs.relaxtune.changed"), NULL,
            CFNotificationSuspensionBehaviorDeliverImmediately);
        // Animation acceleration is provided exclusively by the separately
        // packaged FakeClockUp module and its own preferences.
        RTInstallVisualDimmingHooks(RTSpringBoard);
        if (RTSpringBoard) {
            notify_register_dispatch("com.12233sjjs.relaxtune.respring", &RTRespringToken,
                                      dispatch_get_main_queue(), ^(int token) { exit(0); });
            RTUpdateZombieReaping();
        } else {
            RTInstallAppNetworkHooksIfNeeded();
            RTInstallSocketHookIfNeeded();
        }
    }
}
