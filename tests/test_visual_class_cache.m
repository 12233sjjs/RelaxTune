// Actual Logos replacements are linked into this fixture, never called by name.
#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <objc/runtime.h>
#import "Settings.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

atomic_bool RTEnabled = true, RTReduceHomeScreenFade = true, RTAnimationExcluded = false;
unsigned RTVCCLookups[4], RTVCCRegistrations;
static unsigned checks, failures, originals, signatures, identities, exclusions;
static BOOL motion, excluded, nativeFade = YES, locks[3];
static unsigned installFault, runtimeFault;
static SEL faultSelector, throwingGetter;
static id target;
static char lockOrder[8];
static unsigned lockIndex;
BOOL RTIsTargetExcluded(NSString *identifier) { (void)identifier; exclusions++; return excluded; }
BOOL UIAccessibilityIsReduceMotionEnabled(void) { return motion; }
static void check(BOOL value, const char *name) {
    checks++;
    if (!value) { failures++; fprintf(stderr, "ASSERTION_FAILED check=%s\n", name); }
}
static NSMethodSignature *signature(SEL selector, NSMethodSignature *real, unsigned fault) {
    signatures++;
    if (selector != faultSelector) return real;
    if (fault == 1) return [NSMethodSignature signatureWithObjCTypes:"d@:"];
    if (fault == 2) return [NSMethodSignature signatureWithObjCTypes:"B@:@"];
    if (fault == 3) return nil;
    if (fault == 4) [NSException raise:@"FixtureSignature" format:@"expected"];
    return real;
}
static void getter(SEL selector) {
    if (selector == throwingGetter) [NSException raise:@"FixtureGetter" format:@"expected"];
}
@interface RTVCC_BaseIcon : NSObject @end
@implementation RTVCC_BaseIcon
- (NSString *)applicationBundleID { getter(_cmd); identities++; return @"com.example.allowed"; }
- (NSMethodSignature *)methodSignatureForSelector:(SEL)sel {
    return signature(sel, [super methodSignatureForSelector:sel], runtimeFault);
}
@end
@interface RTVCC_BaseAnimator : NSObject
- (BOOL)fadesHomeScreen;
- (id)targetIcon;
@end
@implementation RTVCC_BaseAnimator
+ (NSMethodSignature *)instanceMethodSignatureForSelector:(SEL)sel {
    return signature(sel, [super instanceMethodSignatureForSelector:sel], installFault);
}
- (NSMethodSignature *)methodSignatureForSelector:(SEL)sel {
    return signature(sel, [super methodSignatureForSelector:sel], runtimeFault);
}
- (BOOL)fadesHomeScreen { originals++; return nativeFade; }
- (id)targetIcon { getter(_cmd); return target; }
@end
@interface RTVCC_BaseManager : NSObject @end
@implementation RTVCC_BaseManager
+ (instancetype)sharedInstance { getter(_cmd); static id manager; if (!manager) manager = [self new]; return manager; }
+ (NSMethodSignature *)methodSignatureForSelector:(SEL)sel {
    return signature(sel, [super methodSignatureForSelector:sel], runtimeFault);
}
- (NSMethodSignature *)methodSignatureForSelector:(SEL)sel {
    return signature(sel, [super methodSignatureForSelector:sel], runtimeFault);
}
- (BOOL)isUILocked { getter(_cmd); lockOrder[lockIndex++] = '0'; return locks[0]; }
- (BOOL)isLockScreenVisible { getter(_cmd); lockOrder[lockIndex++] = '1'; return locks[1]; }
- (BOOL)isUIUnlocking { getter(_cmd); lockOrder[lockIndex++] = '2'; return locks[2]; }
@end
static Class registerClass(const char *name, Class parent) {
    check(objc_getClass(name) == Nil, "truly-unregistered-before-late-load");
    Class cls = objc_allocateClassPair(parent, name, 0);
    check(cls != Nil, "allocate-late-class");
    if (!cls) exit(2);
    objc_registerClassPair(cls);
    check(objc_getClass(name) == cls, "real-runtime-late-registration");
    return cls;
}
static void probe(id animator, BOOL expected, const char *name) {
    unsigned before = originals, manager = RTVCCLookups[3];
    signatures = identities = exclusions = lockIndex = 0;
    memset(lockOrder, 0, sizeof(lockOrder));
    BOOL value = [(RTVCC_BaseAnimator *)animator fadesHomeScreen];
    check(value == expected, name);
    check(originals == before + 1, "original-exact-once");
    printf("RTVCC_SAMPLE {\"step\":\"%s\",\"result\":%d,\"originals\":%u,\"signatures\":%u,"
        "\"identities\":%u,\"exclusions\":%u,\"locks\":\"%s\",\"manager_lookups\":%u}\n",
        name, value, originals-before, signatures, identities, exclusions, lockOrder, RTVCCLookups[3]-manager);
}
static void installInvalid(Class cls, SEL selector) {
    IMP before = class_getMethodImplementation(cls, @selector(fadesHomeScreen));
    faultSelector = selector;
    for (installFault = 1; installFault <= 3; installFault++) {
        RTInstallVisualDimmingHooks(YES);
        check(class_getMethodImplementation(cls, @selector(fadesHomeScreen)) == before,
              "class-exists-not-install-admission");
    }
    installFault = 0; faultSelector = NULL;
    RTInstallVisualDimmingHooks(YES);
    check(class_getMethodImplementation(cls, @selector(fadesHomeScreen)) != before, "abi-restored-installs");
    unsigned registrations = RTVCCRegistrations;
    RTInstallVisualDimmingHooks(YES);
    check(RTVCCRegistrations == registrations, "installed-once");
}
int main(void) {
    @autoreleasepool {
        @try {
            atomic_store(&RTReduceHomeScreenFade, false);
            RTInstallVisualDimmingHooks(YES);
            atomic_store(&RTReduceHomeScreenFade, true);
            atomic_store(&RTEnabled, false);
            RTInstallVisualDimmingHooks(YES);
            atomic_store(&RTEnabled, true);
            RTInstallVisualDimmingHooks(NO);
            check(RTVCCLookups[0] + RTVCCLookups[1] == 0, "admission-no-cache-side-effects");
            RTInstallVisualDimmingHooks(YES); RTInstallVisualDimmingHooks(YES);
            check(RTVCCLookups[0] == 2 && RTVCCLookups[1] == 2, "missing-retries-every-attempt");
            Class scale = registerClass("RTVCC_SBScaleIconZoomAnimator", RTVCC_BaseAnimator.class);
            installInvalid(scale, @selector(fadesHomeScreen));
            check(RTVCCLookups[0] == (RTVCC_CACHED ? 3u : 6u), "installer-reuses-success-cache");
            id animator = [scale new];
            probe(animator, YES, "missing-app-native"); probe(animator, YES, "missing-app-native");
            check(RTVCCLookups[2] == 2, "missing-app-retries-every-query");
            Class app = registerClass("RTVCC_SBApplicationIcon", RTVCC_BaseIcon.class);
            target = [app new];
            probe(animator, YES, "missing-manager-native"); probe(animator, YES, "missing-manager-native");
            check(RTVCCLookups[3] == 2, "manager-missing-retry");
            registerClass("RTVCC_SBLockScreenManager", RTVCC_BaseManager.class);
            probe(animator, NO, "late-manager-reduced");
            Class cross = registerClass("RTVCC_SBCrossfadeIconZoomAnimator", RTVCC_BaseAnimator.class);
            unsigned crossBefore = RTVCCLookups[1];
            installInvalid(cross, @selector(targetIcon));
            check(RTVCCLookups[1] - crossBefore == (RTVCC_CACHED ? 1u : 4u), "cross-installer-reuses-success-cache");
            id crossAnimator = [cross new];
            unsigned warm[4]; memcpy(warm, RTVCCLookups, sizeof(warm));
            for (unsigned i = 0; i < 16; i++) {
                probe(animator, NO, "warm-scale-reduced");
                check(signatures == 7, "seven-live-signatures");
                check(!strcmp(lockOrder, "012"), "live-lock-order");
                probe(crossAnimator, NO, "warm-cross-reduced");
                check(signatures == 7, "seven-live-signatures");
            }
            check(RTVCCLookups[0]-warm[0] == (RTVCC_CACHED ? 0u : 32u), "warm-scale-cache");
            check(RTVCCLookups[1]-warm[1] == (RTVCC_CACHED ? 0u : 16u), "warm-cross-cache");
            check(RTVCCLookups[2]-warm[2] == (RTVCC_CACHED ? 0u : 32u), "warm-app-cache");
            check(RTVCCLookups[3]-warm[3] == 32, "manager-live-resolution");
            SEL selectors[] = { @selector(fadesHomeScreen), @selector(targetIcon),
                @selector(applicationBundleID), @selector(sharedInstance), @selector(isUILocked),
                @selector(isLockScreenVisible), @selector(isUIUnlocking) };
            for (unsigned i = 0; i < 7; i++) {
                faultSelector = selectors[i];
                for (runtimeFault = 1; runtimeFault <= 4; runtimeFault++) {
                    probe(animator, YES, "live-abi-fail-closed");
                    unsigned saved = runtimeFault; runtimeFault = 0;
                    probe(animator, NO, "abi-restored-reduced"); runtimeFault = saved;
                }
            }
            faultSelector = NULL; runtimeFault = 0;
            for (unsigned i = 1; i < 7; i++) {
                throwingGetter = selectors[i];
                probe(animator, YES, "getter-exception-fail-closed");
                throwingGetter = NULL; probe(animator, NO, "getter-restored-reduced");
            }
            for (unsigned i = 0; i < 3; i++) {
                locks[i] = YES; probe(animator, YES, "live-lock-native");
                check(lockIndex == i+1, "live-lock-short-circuit");
                locks[i] = NO; probe(animator, NO, "live-unlock-reduced");
            }
            motion = YES; probe(animator, YES, "live-motion-native"); motion = NO;
            excluded = YES; probe(animator, YES, "live-exclusion-native"); excluded = NO;
            atomic_store(&RTAnimationExcluded, true); probe(animator, YES, "live-exclusion-list-native");
            atomic_store(&RTAnimationExcluded, false);
            atomic_store(&RTEnabled, false); probe(animator, YES, "live-master-native"); atomic_store(&RTEnabled, true);
            atomic_store(&RTReduceHomeScreenFade, false); probe(animator, YES, "live-feature-native");
            atomic_store(&RTReduceHomeScreenFade, true);
            nativeFade = NO; probe(animator, NO, "native-false-preserved");
            check(signatures == 0, "native-false-no-signatures"); nativeFade = YES;
            Class subclass = registerClass("RTVCC_UnapprovedSubclass", scale);
            probe([subclass new], YES, "exact-class-only");
            target = [NSObject new]; probe(animator, YES, "non-app-target-native");
            target = [app new]; probe(animator, NO, "eligibility-restored-reduced");
            printf("RTVCC_COUNTS {\"scale\":%u,\"cross\":%u,\"app\":%u,\"manager\":%u,\"registrations\":%u}\n",
                RTVCCLookups[0], RTVCCLookups[1], RTVCCLookups[2], RTVCCLookups[3], RTVCCRegistrations);
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s\n", exception.name.UTF8String); return 2;
        }
    }
    printf("RTVCC_RESULT checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
