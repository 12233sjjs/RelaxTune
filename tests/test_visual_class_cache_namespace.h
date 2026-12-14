// Namespace and count only explicit source boundaries, not Foundation internals.
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <string.h>
extern unsigned RTVCCLookups[4];
extern unsigned RTVCCRegistrations;
static inline const char *RTVCCName(const char *name) {
    if (!strcmp(name, "SBScaleIconZoomAnimator")) return "RTVCC_SBScaleIconZoomAnimator";
    if (!strcmp(name, "SBCrossfadeIconZoomAnimator")) return "RTVCC_SBCrossfadeIconZoomAnimator";
    if (!strcmp(name, "SBApplicationIcon")) return "RTVCC_SBApplicationIcon";
    if (!strcmp(name, "SBLockScreenManager")) return "RTVCC_SBLockScreenManager";
    return name;
}
static inline Class RTVCCClassFromString(NSString *name) {
    const char *raw = name.UTF8String;
    const char *names[] = {"SBScaleIconZoomAnimator", "SBCrossfadeIconZoomAnimator",
        "SBApplicationIcon", "SBLockScreenManager"};
    for (unsigned i = 0; i < 4; i++) if (!strcmp(raw, names[i])) RTVCCLookups[i]++;
    return NSClassFromString([NSString stringWithUTF8String:RTVCCName(raw)]);
}
static inline Class RTVCCGetClass(const char *name) { return objc_getClass(RTVCCName(name)); }
static inline IMP RTVCCSetImplementation(Method method, IMP implementation) {
    RTVCCRegistrations++;
    return method_setImplementation(method, implementation);
}
static inline BOOL RTVCCAddMethod(Class cls, SEL selector, IMP imp, const char *types) {
    BOOL result = class_addMethod(cls, selector, imp, types);
    if (result) RTVCCRegistrations++;
    return result;
}
#define NSClassFromString RTVCCClassFromString
#define objc_getClass RTVCCGetClass
#define method_setImplementation RTVCCSetImplementation
#define class_addMethod RTVCCAddMethod
