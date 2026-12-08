#ifndef RT_SCROLL_FIXTURE_NAMESPACE_H
#define RT_SCROLL_FIXTURE_NAMESPACE_H
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#import <CoreFoundation/CoreFoundation.h>
// Isolated in-process Darwin bridge; never post to the device/system bus.
static CFNotificationCallback RTScrollDarwinCallbacks[16];
static CFStringRef RTScrollDarwinNames[16];
static unsigned RTScrollDarwinCount;
static inline void RTScrollAddObserver(CFNotificationCenterRef center, const void *observer,
    CFNotificationCallback callback, CFStringRef name, const void *object,
    CFNotificationSuspensionBehavior behavior) {
    (void)center; (void)observer; (void)object; (void)behavior;
    if (RTScrollDarwinCount >= 16) abort();
    RTScrollDarwinNames[RTScrollDarwinCount] = name;
    RTScrollDarwinCallbacks[RTScrollDarwinCount++] = callback;
}
static inline void RTScrollPostDarwin(NSString *name) {
    for (unsigned i = 0; i < RTScrollDarwinCount; i++)
        if ([(__bridge NSString *)RTScrollDarwinNames[i] isEqualToString:name])
            RTScrollDarwinCallbacks[i](NULL, NULL, RTScrollDarwinNames[i], NULL, NULL);
}
#define CFNotificationCenterAddObserver RTScrollAddObserver
static CFPropertyListRef RTScrollCopyAppValue(CFStringRef key, CFStringRef domain) CF_RETURNS_RETAINED;
static NSUInteger RTScrollPreferenceSyncs, RTScrollPreferenceReads, RTScrollFileReads;
static inline Boolean RTScrollSynchronize(CFStringRef domain) {
    (void)domain; RTScrollPreferenceSyncs++; return true;
}
#define CFPreferencesCopyAppValue RTScrollCopyAppValue
#define CFPreferencesAppSynchronize RTScrollSynchronize

// Fake public CA classes never register Apple's runtime class names.
static inline Class RTScrollFixtureGetClass(const char *name) {
#define RT_SCROLL_MAP(cls) if (strcmp(name, #cls) == 0) return objc_getClass("RTScrollFixture_" #cls);
    RT_SCROLL_MAP(CAAnimation)
    RT_SCROLL_MAP(CAPropertyAnimation)
    RT_SCROLL_MAP(CABasicAnimation)
    RT_SCROLL_MAP(CASpringAnimation)
    RT_SCROLL_MAP(CALayer)
#undef RT_SCROLL_MAP
    return objc_getClass(name);
}
#define objc_getClass RTScrollFixtureGetClass
#define CAAnimation RTScrollFixture_CAAnimation
#define CAPropertyAnimation RTScrollFixture_CAPropertyAnimation
#define CABasicAnimation RTScrollFixture_CABasicAnimation
#define CASpringAnimation RTScrollFixture_CASpringAnimation
#define CALayer RTScrollFixture_CALayer

// A desktop identity admits the existing hook-logic suites. Lifecycle cases
// override these inputs; production isUIAppProcess/hostBundleID remain intact.
extern NSString *RTScrollFixtureBundleID, *RTScrollFixtureBundlePath;
extern NSString *RTScrollFixtureHostID, *RTScrollFixtureExecutable;
extern NSString *RTScrollFixtureResolvedHostPath;
@interface RTScrollFixture_Bundle : NSObject
+ (instancetype)mainBundle;
+ (instancetype)bundleWithPath:(NSString *)path;
@property(nonatomic, readonly) NSString *bundleIdentifier;
@property(nonatomic, readonly) NSString *bundlePath;
@end
#define NSBundle RTScrollFixture_Bundle

// Let the unmodified production constructor skip automatic process startup,
// then enter its real %init once, explicitly, from main. No device preferences.
extern BOOL RTScrollFixtureEnterApp;
@interface RTScrollFixture_ProcessInfo : NSObject
+ (instancetype)processInfo;
@property(nonatomic, readonly) NSArray<NSString *> *arguments;
@property(nonatomic, readonly, getter=isLowPowerModeEnabled) BOOL lowPowerModeEnabled;
@property(nonatomic, readonly) NSProcessInfoThermalState thermalState;
@end
extern BOOL RTScrollFixtureLowPower;
extern NSProcessInfoThermalState RTScrollFixtureThermal;
extern NSUInteger RTScrollFixturePowerReads, RTScrollFixtureThermalReads;
@interface RTScrollFixture_NotificationCenter : NSNotificationCenter
+ (instancetype)defaultCenter;
@end
#define NSNotificationCenter RTScrollFixture_NotificationCenter
#define NSProcessInfo RTScrollFixture_ProcessInfo
#endif
