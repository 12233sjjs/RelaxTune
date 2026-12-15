#import <UIKit/UIKit.h>
#import <notify.h>
#import <sys/wait.h>
#import <dispatch/dispatch.h>
#import "Settings.h"
#import "BalancedPowerPolicy.h"
#include <stdlib.h>

enum {
    RTReloadFull = 1u << 0,
    RTReloadEnabled = 1u << 1,
    RTReloadNetwork = 1u << 2,
    RTReloadDesktop = 1u << 3,
    RTReloadPower = 1u << 4
};
static BOOL RTSpringBoard;
static atomic_bool RTSettingsReloadQueued = false;
static atomic_uint RTSettingsPending = 0;
static dispatch_source_t RTZombieTimer;
static int RTRespringToken = -1;
static atomic_bool RTAppNetworkHooksInstalled = false;
static void RTUpdateZombieReaping(void);

static unsigned RTSettingsFlags(CFStringRef name) {
    if (!name) return RTReloadFull;
    if (CFEqual(name, CFSTR("com.12233sjjs.relaxtune.changed"))) return RTReloadFull;
    if (CFEqual(name, CFSTR("com.12233sjjs.relaxtune.enabled"))) return RTReloadEnabled;
    if (CFEqual(name, CFSTR("com.12233sjjs.relaxtune.network"))) return RTReloadNetwork;
    if (CFEqual(name, CFSTR("com.12233sjjs.relaxtune.desktop"))) return RTReloadDesktop;
    if (CFEqual(name, CFSTR("com.12233sjjs.relaxtune.power"))) return RTReloadPower;
    return RTReloadFull; // Preserve a safe full reload for future/legacy callers.
}

static unsigned RTSettingsProcessMask(void) {
    return RTSpringBoard ? (RTReloadFull | RTReloadEnabled | RTReloadDesktop | RTReloadPower) :
                           (RTReloadFull | RTReloadEnabled | RTReloadNetwork);
}

static void RTApplySettingsFlags(unsigned flags) {
    flags &= RTSettingsProcessMask();
    if (!flags) return;
    // Only skip a *pure* network refresh after merging on the main queue.
    // A concurrent re-enable/full notification still loads the latest snapshot.
    if (flags == RTReloadNetwork && !atomic_load(&RTEnabled)) return;
    if (flags & (RTReloadFull | RTReloadEnabled)) {
        RTLoadSettings(RTSpringBoard);
    } else {
        if (flags & RTReloadDesktop) RTLoadDesktopSettings((flags & RTReloadPower) != 0);
        else if (flags & RTReloadPower) RTLoadPowerSettings();
        if (flags & RTReloadNetwork) RTLoadNetworkSettings();
    }
    if (!RTSpringBoard) {
        RTInstallAppNetworkHooksIfNeeded();
        RTInstallSocketHookIfNeeded();
    }
    if (RTSpringBoard && (flags & (RTReloadFull | RTReloadEnabled | RTReloadDesktop)))
        RTInstallVisualDimmingHooks(YES);
    if (RTSpringBoard && (flags & (RTReloadFull | RTReloadEnabled | RTReloadDesktop | RTReloadPower)))
        RTUpdateZombieReaping();
}

static void RTQueueSettingsReload(void) {
    dispatch_async(dispatch_get_main_queue(), ^{
        unsigned pending = atomic_exchange(&RTSettingsPending, 0);
        RTApplySettingsFlags(pending);
        atomic_store(&RTSettingsReloadQueued, false);
        // A write racing with the snapshot always gets one follow-up turn.
        if (atomic_load(&RTSettingsPending) != 0 &&
            !atomic_exchange(&RTSettingsReloadQueued, true)) RTQueueSettingsReload();
    });
}

static void RTSettingsChanged(CFNotificationCenterRef center, void *observer,
                               CFStringRef name, const void *object, CFDictionaryRef info) {
    unsigned flags = RTSettingsFlags(name) & RTSettingsProcessMask();
    if (!flags) return;
    atomic_fetch_or(&RTSettingsPending, flags);
    if (atomic_exchange(&RTSettingsReloadQueued, true)) return;
    RTQueueSettingsReload();
}

// SpringBoard only. Subscribe only while the opt-in task is eligible. All
// observer changes and timer ownership stay on the main queue, not the worker.
static int RTLockToken = -1;
static id RTHeatObserver;
static bool RTTimerAdaptive;
static atomic_uint RTTimerGeneration;

static BOOL RTCanReapNow(void) {
    if (RTLockToken < 0) {
        int token = -1;
        if (notify_register_dispatch("com.apple.springboard.lockstate", &token,
                dispatch_get_main_queue(), ^(int current) {
                    if (current == RTLockToken) RTUpdateZombieReaping();
                }) != 0) return NO;
        RTLockToken = token;
    }
    if (!RTHeatObserver) {
        RTHeatObserver = [NSNotificationCenter.defaultCenter
            addObserverForName:NSProcessInfoThermalStateDidChangeNotification
            object:nil queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
                (void)note;
                if (RTHeatObserver) RTUpdateZombieReaping();
            }];
    }
    uint64_t locked = 1;
    if (!RTHeatObserver || notify_get_state(RTLockToken, &locked) != 0 || locked != 0) return NO;
    NSProcessInfoThermalState thermal = [NSProcessInfo processInfo].thermalState;
    return thermal < (RTAdaptiveMode() ? NSProcessInfoThermalStateFair : NSProcessInfoThermalStateSerious);
}

static void RTUpdateZombieReaping(void) {
    if (!RTSpringBoard) return;
    BOOL enabled = RTBalancedShouldRunZombieTimer(atomic_load(&RTEnabled),
        atomic_load(&RTZombieReap), atomic_load(&RTBalancedPower));
    if (!enabled) {
        if (RTLockToken >= 0) { notify_cancel(RTLockToken); RTLockToken = -1; }
        if (RTHeatObserver) {
            [NSNotificationCenter.defaultCenter removeObserver:RTHeatObserver];
            RTHeatObserver = nil;
        }
    }
    BOOL run = enabled && RTCanReapNow();
    bool adaptive = RTAdaptiveMode();
    if (RTZombieTimer && (!run || RTTimerAdaptive != adaptive)) {
        atomic_fetch_add(&RTTimerGeneration, 1);
        dispatch_source_cancel(RTZombieTimer);
        RTZombieTimer = nil;
    }
    if (!run || RTZombieTimer) return;
    dispatch_queue_t queue = dispatch_get_global_queue(adaptive ? QOS_CLASS_BACKGROUND : QOS_CLASS_UTILITY, 0);
    RTZombieTimer = dispatch_source_create(DISPATCH_SOURCE_TYPE_TIMER, 0, 0, queue);
    if (!RTZombieTimer) return;
    RTTimerAdaptive = adaptive;
    unsigned generation = atomic_load(&RTTimerGeneration);
    uint64_t interval = (adaptive ? 120ull : 30ull) * NSEC_PER_SEC;
    dispatch_source_set_timer(RTZombieTimer, dispatch_time(DISPATCH_TIME_NOW, interval), interval, interval / 10);
    dispatch_source_set_event_handler(RTZombieTimer, ^{
        int status;
        while (generation == atomic_load(&RTTimerGeneration) && waitpid(-1, &status, WNOHANG) > 0) {}
    });
    dispatch_resume(RTZombieTimer);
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
    if (atomic_load(&RTAppNetworkHooksInstalled) || RTSpringBoard ||
        !atomic_load(&RTEnabled) || !atomic_load(&RTNetwork) || !RTShouldLoadAppHooks() ||
        [NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.apple.springboard"]) return;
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
        if (!RTSpringBoard && !RTShouldLoadAppHooks()) return;
        CFNotificationCenterRef center = CFNotificationCenterGetDarwinNotifyCenter();
        CFNotificationCenterAddObserver(center, NULL, RTSettingsChanged,
            CFSTR("com.12233sjjs.relaxtune.changed"), NULL, CFNotificationSuspensionBehaviorDeliverImmediately);
        CFNotificationCenterAddObserver(center, NULL, RTSettingsChanged,
            CFSTR("com.12233sjjs.relaxtune.enabled"), NULL, CFNotificationSuspensionBehaviorDeliverImmediately);
        CFNotificationCenterAddObserver(center, NULL, RTSettingsChanged, RTSpringBoard ?
            CFSTR("com.12233sjjs.relaxtune.desktop") : CFSTR("com.12233sjjs.relaxtune.network"),
            NULL, CFNotificationSuspensionBehaviorDeliverImmediately);
        if (RTSpringBoard) CFNotificationCenterAddObserver(center, NULL, RTSettingsChanged,
            CFSTR("com.12233sjjs.relaxtune.power"), NULL, CFNotificationSuspensionBehaviorDeliverImmediately);
        RTLoadSettings(RTSpringBoard);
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
