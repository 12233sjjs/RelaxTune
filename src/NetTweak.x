// Application-process network module (RelaxTuneNet.dylib).
// Loaded only by com.apple.UIKit-linked application processes. It owns the
// socket and NSURLSession hooks and nothing else: no desktop timing, no visual
// dimming, no thermal observation, no timer. Startup reads exactly the three
// keys this process can act on.
#import <UIKit/UIKit.h>
#import <notify.h>
#import <dispatch/dispatch.h>
#import "NetSettings.h"
#import "Network.x"

static atomic_bool RTAppHooksInstalled = false;
static atomic_bool RTAppReloadQueued = false;
static atomic_uint RTAppPendingReloads = 0;

static void RTApplyAppSettings(void) {
    RTLoadAppSettings();
    RTInstallAppNetworkHooksIfNeeded();
    RTInstallSocketHookIfNeeded();
}

static void RTQueueAppReload(void) {
    if (atomic_exchange(&RTAppReloadQueued, true)) return;
    dispatch_async(dispatch_get_main_queue(), ^{
        atomic_store(&RTAppPendingReloads, 0);
        RTApplyAppSettings();
        atomic_store(&RTAppReloadQueued, false);
        // A write racing this snapshot always gets one follow-up turn.
        if (atomic_load(&RTAppPendingReloads) != 0 &&
            !atomic_exchange(&RTAppReloadQueued, true)) RTQueueAppReload();
    });
}

static void RTAppSettingsChanged(CFNotificationCenterRef center, void *observer,
                                  CFStringRef name, const void *object,
                                  CFDictionaryRef info) {
    (void)center; (void)observer; (void)name; (void)object; (void)info;
    atomic_fetch_add(&RTAppPendingReloads, 1);
    RTQueueAppReload();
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

void RTInstallAppNetworkHooksIfNeeded(void) {
    if (atomic_load(&RTAppHooksInstalled) || !atomic_load(&RTEnabled) ||
        !atomic_load(&RTNetwork) || !RTShouldLoadAppHooks()) return;
    bool expected = false;
    if (atomic_compare_exchange_strong(&RTAppHooksInstalled, &expected, true)) {
        %init(RTApps);
    }
}

%ctor {
    @autoreleasepool {
        // The filter already limits this library to UIKit processes; the .app
        // check keeps repositories/daemons that merely link UIKit native.
        if (!RTShouldLoadAppHooks()) return;
        CFNotificationCenterRef center = CFNotificationCenterGetDarwinNotifyCenter();
        CFNotificationCenterAddObserver(center, NULL, RTAppSettingsChanged,
            CFSTR("com.12233sjjs.relaxtune.changed"), NULL,
            CFNotificationSuspensionBehaviorDeliverImmediately);
        CFNotificationCenterAddObserver(center, NULL, RTAppSettingsChanged,
            CFSTR("com.12233sjjs.relaxtune.enabled"), NULL,
            CFNotificationSuspensionBehaviorDeliverImmediately);
        CFNotificationCenterAddObserver(center, NULL, RTAppSettingsChanged,
            CFSTR("com.12233sjjs.relaxtune.network"), NULL,
            CFNotificationSuspensionBehaviorDeliverImmediately);
        RTApplyAppSettings();
    }
}