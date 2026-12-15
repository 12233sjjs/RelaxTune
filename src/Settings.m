#import "Settings.h"
#import <os/lock.h>

static const CFStringRef RTDomain = CFSTR("com.12233sjjs.relaxtune");
static os_unfair_lock RTListLock = OS_UNFAIR_LOCK_INIT;
static NSArray *RTExclusions;

BOOL RTIsTargetExcluded(NSString *identifier) {
    os_unfair_lock_lock(&RTListLock);
    NSArray *list = RTExclusions;
    os_unfair_lock_unlock(&RTListLock);
    return RTIsAnimationExcluded(identifier, list);
}

atomic_bool RTEnabled = true;
atomic_bool RTReduceHomeScreenFade = false;
atomic_bool RTAnimationExcluded = false; // Corrupt exclusion container: fail closed.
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

static void RTLoadDesktopSettingsAfterSync(BOOL enabled) {
    BOOL fade = RTRead(@"ReduceHomeScreenFade", NO);
    BOOL corrupt = NO;
    NSArray *snapshot = nil;
    if (enabled && fade) {
        id list = CFBridgingRelease(CFPreferencesCopyAppValue(
            CFSTR("AnimationExcludedApps"), RTDomain));
        corrupt = list && ![list isKindOfClass:NSArray.class];
        if (!corrupt) snapshot = [list copy];
    }
    if (!fade) atomic_store(&RTReduceHomeScreenFade, false);
    if (corrupt) atomic_store(&RTAnimationExcluded, true);
    os_unfair_lock_lock(&RTListLock);
    __attribute__((objc_precise_lifetime)) NSArray *oldList = RTExclusions;
    RTExclusions = snapshot;
    os_unfair_lock_unlock(&RTListLock);
    (void)oldList;
    if (!corrupt) atomic_store(&RTAnimationExcluded, false);
    if (fade) atomic_store(&RTReduceHomeScreenFade, true);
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

void RTLoadDesktopSettings(BOOL includePower) {
    CFPreferencesAppSynchronize(RTDomain);
    RTLoadDesktopSettingsAfterSync(atomic_load(&RTEnabled));
    if (includePower) RTLoadPowerSettingsAfterSync();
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
        RTLoadDesktopSettingsAfterSync(enabled);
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

BOOL RTIsAnimationExcluded(NSString *identifier, NSArray *excludedIdentifiers) {
    if (!identifier.length || ![excludedIdentifiers isKindOfClass:NSArray.class]) return NO;
    for (id entry in excludedIdentifiers) {
        if ([entry isKindOfClass:NSString.class] &&
            [entry caseInsensitiveCompare:identifier] == NSOrderedSame) return YES;
    }
    return NO;
}
