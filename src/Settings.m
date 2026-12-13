#import "Settings.h"

atomic_bool RTEnabled = true;
atomic_bool RTReduceHomeScreenFade = false;
atomic_bool RTAnimationExcluded = false;
atomic_bool RTNetwork = true;
atomic_bool RTTCPNoDelay = false;
atomic_bool RTBalancedPower = false; // Manual normal mode; retain any saved choice.
atomic_bool RTZombieReap = false;

static BOOL RTRead(NSString *key, BOOL fallback) {
    CFPropertyListRef value = CFPreferencesCopyAppValue((__bridge CFStringRef)key,
                                                      CFSTR("com.12233sjjs.relaxtune"));
    if (!value) return fallback;
    id object = CFBridgingRelease(value);
    return [object isKindOfClass:NSNumber.class] ? [object boolValue] : fallback;
}

// Process identity is established once by the main constructor. Both cold
// start and Darwin notifications use the same scoped loader.
void RTLoadSettings(BOOL springboard) {
    CFPreferencesAppSynchronize(CFSTR("com.12233sjjs.relaxtune"));
    BOOL enabled = RTRead(@"Enabled", YES);
    if (!enabled) atomic_store(&RTEnabled, false);
    if (springboard) {
        BOOL fade = RTRead(@"ReduceHomeScreenFade", NO);
        BOOL excluded = NO;
        if (enabled && fade) {
            id list = CFBridgingRelease(CFPreferencesCopyAppValue(
                CFSTR("AnimationExcludedApps"), CFSTR("com.12233sjjs.relaxtune")));
            excluded = RTIsAnimationExcluded(NSBundle.mainBundle.bundleIdentifier, list);
        }
        // Close the fade gate before clearing an old exclusion. On re-enable,
        // publish the current list decision before opening either gate.
        if (!fade) atomic_store(&RTReduceHomeScreenFade, false);
        atomic_store(&RTAnimationExcluded, excluded);
        if (fade) atomic_store(&RTReduceHomeScreenFade, true);
        atomic_store(&RTBalancedPower, RTRead(@"BalancedPower", NO));
        atomic_store(&RTZombieReap, RTRead(@"ZombieReap", NO));
    } else {
        atomic_store(&RTNetwork, RTRead(@"Network", YES));
        atomic_store(&RTTCPNoDelay, RTRead(@"TCPNoDelay", NO));
    }
    if (enabled) atomic_store(&RTEnabled, true);
}

BOOL RTShouldLoadAppHooks(void) {
    // Once injected, app hooks do not depend on RootHide's blacklist or game ID.
    // The injector still controls whether this library is loaded in the first place.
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
