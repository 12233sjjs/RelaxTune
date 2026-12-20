#import "Settings.h"

static const CFStringRef RTDomain = CFSTR("com.12233sjjs.relaxtune");
atomic_bool RTEnabled = true;
atomic_bool RTNetwork = true;
atomic_bool RTTCPNoDelay = false;
atomic_bool RTBalancedPower = false; // legacy name: saving, not adaptive
static bool RTAdaptive;
bool RTAdaptiveMode(void) { return RTAdaptive; }
atomic_bool RTZombieReap = false;

static int RTRead(NSString *key, BOOL fallback) {
    CFPropertyListRef value = CFPreferencesCopyAppValue((__bridge CFStringRef)key, RTDomain);
    if (!value) return fallback;
    id object = CFBridgingRelease(value);
    if (![object isKindOfClass:NSNumber.class]) return fallback;
    if ([key isEqualToString:@"BalancedPower"] && [object isEqualToNumber:@2]) return 2;
    return [object boolValue];
}

static void RTLoadSpringBoardSettingsAfterSync(void) {
    atomic_store(&RTZombieReap, RTRead(@"ZombieReap", NO));
}

static void RTLoadNetworkSettingsAfterSync(void) {
    atomic_store(&RTNetwork, RTRead(@"Network", YES));
    atomic_store(&RTTCPNoDelay, RTRead(@"TCPNoDelay", NO));
}

static void RTLoadPowerSettingsAfterSync(void) {
    int mode = RTRead(@"BalancedPower", NO);
    RTAdaptive = mode == 2;
    atomic_store(&RTBalancedPower, mode == 1);
}

// Typed notifications intentionally read only their feature's preferences.
void RTLoadNetworkSettings(void) {
    CFPreferencesAppSynchronize(RTDomain);
    // A targeted network notification while the master switch is off must not
    // touch feature preferences. The enabled/legacy broadcast reloads a full
    // snapshot when re-enabling, so it always observes the latest values.
    if (!atomic_load(&RTEnabled)) return;
    RTLoadNetworkSettingsAfterSync();
}

void RTLoadPowerSettings(void) {
    CFPreferencesAppSynchronize(RTDomain);
    RTLoadPowerSettingsAfterSync();
}

// Cold start and the legacy broadcast are complete snapshots, preserving the
// original per-process key set and the default semantics of every saved value.
void RTLoadSettings(BOOL springboard) {
    CFPreferencesAppSynchronize(RTDomain);
    BOOL enabled = RTRead(@"Enabled", YES);
    if (!enabled) atomic_store(&RTEnabled, false);
    if (springboard) {
        RTLoadSpringBoardSettingsAfterSync();
        RTLoadPowerSettingsAfterSync();
    } else if (enabled) RTLoadNetworkSettingsAfterSync();
    if (enabled) atomic_store(&RTEnabled, true);
}

BOOL RTShouldLoadAppHooks(void) {
    return [NSBundle.mainBundle.bundlePath.pathExtension isEqualToString:@"app"];
}

BOOL RTShouldLoadMainTweak(NSString *bundleIdentifier, BOOL isApplicationBundle) {
    return [bundleIdentifier isEqualToString:@"com.apple.springboard"] || isApplicationBundle;
}
