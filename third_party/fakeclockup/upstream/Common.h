#import <os/log.h>
#include <roothide.h>

#define PREF_PATH jbroot(@"/var/mobile/Library/Preferences/com.ichitaso.fakeclockup.plist")
#define Notify_Preferences "com.ichitaso.fakeclockup.prefschanged"

#define kWhitelistMode @"whitelistMode"
#define kDisablePrefix @"Disable-"
#define kEnablePrefix @"Enable-"

#define TWEAK_TITLE @"FakeClockUp"
#define TWEAK_DESCRIPTION @"Speed up system and app animations"

#define SettingsColor(alphaValue) [UIColor colorWithRed:30.0f/255.0f green:144.0f/255.0f blue:255.0f/255.0f alpha:alphaValue]
#define PSTableColor(alphaValue) [UIColor colorWithRed:0.00 green:0.00 blue:0.00 alpha:alphaValue]
#define PSDarkColor(alphaValue) [UIColor colorWithRed:1.00 green:1.00 blue:1.00 alpha:alphaValue]

#define CREDITS @"© 2015-2026 Cannathea by ichitaso"

#ifdef DEBUG
#undef NSLog
    #define NSLog(fmt, ...) CustomOSLogBridge(fmt, ##__VA_ARGS__)
static inline void CustomOSLogBridge(NSString *format, ...) {
    if (!format) return;
    NSString *extendedFormat = [@"FakeClockUp:" stringByAppendingString:format];
    NSString *safeFormat = [extendedFormat stringByReplacingOccurrencesOfString:@"%{public}" withString:@"%"];
    safeFormat = [safeFormat stringByReplacingOccurrencesOfString:@"%{private}" withString:@"%"];
    va_list args;
    va_start(args, format);
    NSString *formattedMessage = [[NSString alloc] initWithFormat:safeFormat arguments:args];
    va_end(args);
    if (formattedMessage) {
        os_log(OS_LOG_DEFAULT, "%{public}s", [formattedMessage UTF8String]);
    }
}
#else
    #define NSLog(fmt, ...)
#endif
