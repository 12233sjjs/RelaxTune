#pragma once
#import <Foundation/Foundation.h>
#import <CoreFoundation/CoreFoundation.h>
#import <objc/runtime.h>
#import <objc/message.h>
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>

@interface RTLazyVisualBundle : NSObject
+ (instancetype)mainBundle;
@property(nonatomic, readonly) NSString *bundleIdentifier;
@property(nonatomic, readonly) NSString *bundlePath;
@end
@interface RTLazyVisualScale : NSObject
@property(nonatomic) BOOL nativeFade;
@property(nonatomic) id icon;
@property(nonatomic) unsigned originalCalls;
- (BOOL)fadesHomeScreen;
- (id)targetIcon;
@end
@interface RTLazyVisualCrossfade : NSObject
@property(nonatomic) BOOL nativeFade;
@property(nonatomic) id icon;
@property(nonatomic) unsigned originalCalls;
- (BOOL)fadesHomeScreen;
- (id)targetIcon;
@end
@interface RTLazyVisualApplicationIcon : NSObject @end
@interface RTLazyVisualFolderIcon : NSObject @end
@interface RTLazyVisualLockManager : NSObject
+ (instancetype)sharedInstance;
- (BOOL)isUILocked;
- (BOOL)isLockScreenVisible;
- (BOOL)isUIUnlocking;
@end
// Invalid installation signatures are metadata faults over BOOL/object IMPs.
// This allows signature-check mutations to fail controlled assertions, never
// invoking a mismatched ABI. The pinned hotpath suite covers real bad ABIs.
static BOOL RTLazyVisualMissing[2];
static int RTLazyVisualSignatureClass = -1;
static SEL RTLazyVisualSignatureSelector;
static int RTLazyVisualSignatureFault;
static unsigned RTLazyVisualSignatureQueries;
static NSMethodSignature *RTLazyVisualInstallSignature(unsigned index, SEL selector,
                                                       NSMethodSignature *real) {
    RTLazyVisualSignatureQueries++;
    if ((int)index != RTLazyVisualSignatureClass || selector != RTLazyVisualSignatureSelector) return real;
    if (RTLazyVisualSignatureFault == 1) return [NSMethodSignature signatureWithObjCTypes:"d@:"];
    if (RTLazyVisualSignatureFault == 2) return [NSMethodSignature signatureWithObjCTypes:"B@:@"];
    if (RTLazyVisualSignatureFault == 3) return nil;
    return real;
}
static BOOL RTLazyVisualReduceMotion;
static BOOL RTLazyVisualLocked, RTLazyVisualLockVisible, RTLazyVisualUnlocking;
static NSDictionary *RTLazyVisualPreferences;
static unsigned RTLazyVisualPreferenceReads, RTLazyVisualExclusionReads;
static unsigned RTLazyVisualClassLookups;
static unsigned RTLazyVisualScaleInstalls, RTLazyVisualCrossfadeInstalls;
static unsigned RTLazyVisualUnhooks;
static Method RTLazyVisualScaleMethod, RTLazyVisualCrossfadeMethod;
static IMP RTLazyVisualOriginalIMPs[2];

static CFPropertyListRef RTLazyVisualCopyPreference(CFStringRef key, CFStringRef domain) {
    if (!CFEqual(domain, CFSTR("com.12233sjjs.relaxtune"))) abort();
    RTLazyVisualPreferenceReads++;
    if (CFEqual(key, CFSTR("AnimationExcludedApps"))) RTLazyVisualExclusionReads++;
    return CFBridgingRetain(RTLazyVisualPreferences[(__bridge NSString *)key]);
}
static Boolean RTLazyVisualSynchronize(CFStringRef domain) {
    (void)domain; return true;
}
static Class RTLazyVisualClassForName(const char *name) {
    if (!name) return Nil;
    if (strcmp(name, "SBScaleIconZoomAnimator") == 0) {
        return RTLazyVisualMissing[0] ? Nil : objc_getClass("RTLazyVisualScale");
    }
    if (strcmp(name, "SBCrossfadeIconZoomAnimator") == 0) {
        return RTLazyVisualMissing[1] ? Nil : objc_getClass("RTLazyVisualCrossfade");
    }
    if (strcmp(name, "SBApplicationIcon") == 0) return objc_getClass("RTLazyVisualApplicationIcon");
    if (strcmp(name, "SBFolderIcon") == 0) return objc_getClass("RTLazyVisualFolderIcon");
    if (strcmp(name, "SBLockScreenManager") == 0) return objc_getClass("RTLazyVisualLockManager");
    return objc_getClass(name);
}
static Class RTLazyVisualClassFromString(NSString *name) {
    RTLazyVisualClassLookups++;
    return RTLazyVisualClassForName(name.UTF8String);
}
static Class RTLazyVisualGetClass(const char *name) {
    RTLazyVisualClassLookups++;
    return RTLazyVisualClassForName(name);
}
static IMP RTLazyVisualSetImplementation(Method method, IMP implementation) {
    if (method == RTLazyVisualScaleMethod) {
        RTLazyVisualScaleInstalls++;
        if (implementation == RTLazyVisualOriginalIMPs[0]) RTLazyVisualUnhooks++;
    }
    if (method == RTLazyVisualCrossfadeMethod) {
        RTLazyVisualCrossfadeInstalls++;
        if (implementation == RTLazyVisualOriginalIMPs[1]) RTLazyVisualUnhooks++;
    }
    return method_setImplementation(method, implementation);
}
static BOOL RTLazyVisualAccessibilityReduceMotion(void) { return RTLazyVisualReduceMotion; }

#define NSBundle RTLazyVisualBundle
#define NSClassFromString RTLazyVisualClassFromString
#define objc_getClass RTLazyVisualGetClass
#define method_setImplementation RTLazyVisualSetImplementation
#define CFPreferencesCopyAppValue RTLazyVisualCopyPreference
#define CFPreferencesAppSynchronize RTLazyVisualSynchronize
#define UIAccessibilityIsReduceMotionEnabled RTLazyVisualAccessibilityReduceMotion
#define SBScaleIconZoomAnimator RTLazyVisualScale
#define SBCrossfadeIconZoomAnimator RTLazyVisualCrossfade
#define SBApplicationIcon RTLazyVisualApplicationIcon
#define SBLockScreenManager RTLazyVisualLockManager
