#pragma once
#import "balanced_power_stubs/namespace.h"
// Keep the existing isolated OS and Darwin providers, but record subscriptions
// independently of production's retained internal power-state symbol names.
static NSUInteger RTModePowerSubscriptions, RTModeThermalSubscriptions, RTModePreferenceWrites;
@interface RTManualModeNotificationCenter : RTScrollFixture_NotificationCenter @end
#undef NSNotificationCenter
#define NSNotificationCenter RTManualModeNotificationCenter
static void RTModeSetPreference(CFStringRef key, CFPropertyListRef value, CFStringRef domain) {
    (void)key; (void)value; (void)domain; RTModePreferenceWrites++;
}
#define CFPreferencesSetAppValue RTModeSetPreference
