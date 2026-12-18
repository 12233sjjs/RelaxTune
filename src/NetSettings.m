#import "NetSettings.h"

static const CFStringRef RTNetDomain = CFSTR("com.12233sjjs.relaxtune");

atomic_bool RTEnabled = true;
atomic_bool RTNetwork = true;
atomic_bool RTTCPNoDelay = false;

static BOOL RTNetRead(NSString *key, BOOL fallback) {
    CFPropertyListRef value = CFPreferencesCopyAppValue((__bridge CFStringRef)key, RTNetDomain);
    if (!value) return fallback;
    id object = CFBridgingRelease(value);
    if (![object isKindOfClass:NSNumber.class]) return fallback;
    return [object boolValue];
}

BOOL RTShouldLoadAppHooks(void) {
    return [NSBundle.mainBundle.bundlePath.pathExtension isEqualToString:@"app"];
}

// Application startup reads three keys, in one synchronized pass, and publishes
// the master switch last so a concurrent notification still sees a full snapshot.
void RTLoadAppSettings(void) {
    CFPreferencesAppSynchronize(RTNetDomain);
    BOOL enabled = RTNetRead(@"Enabled", YES);
    if (!enabled) {
        atomic_store(&RTEnabled, false);
        return;
    }
    atomic_store(&RTNetwork, RTNetRead(@"Network", YES));
    atomic_store(&RTTCPNoDelay, RTNetRead(@"TCPNoDelay", NO));
    atomic_store(&RTEnabled, true);
}