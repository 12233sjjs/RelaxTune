#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <objc/message.h>
#import "Settings.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int RTVisualFixtureMode;
BOOL RTVisualFixtureWindow;
NSUInteger RTVisualFixtureSelectorConversions;
static NSUInteger signatureQueries, classQueries, checks, failures, cases;
static char trace[4096];
static const char *activeCase = "normal";
static SEL faultSelector, throwGetter;
static int signatureFault; // 1: wrong result, 2: wrong arity, 3: nil, 4: exception
static NSUInteger directNativeCalls;
static BOOL reducedMotion, missingManager, throwsManager;
static BOOL locked, lockVisible, unlocking;
void RTVisualFixtureRecord(const char *kind, const char *name) {
    if (!RTVisualFixtureWindow) return;
    if (strcmp(kind, "signature:") == 0) signatureQueries++;
    if (strcmp(kind, "class:") == 0) classQueries++;
    size_t length = strlen(trace);
    snprintf(trace + length, sizeof(trace) - length, "%s%s;", kind, name);
}
static void check(BOOL value, const char *name) {
    checks++;
    if (!value) {
        failures++;
        fprintf(stderr, "ASSERTION_FAILED case=%s check=%s\n", activeCase, name);
    }
}
static NSMethodSignature *fixtureSignature(SEL selector, NSMethodSignature *real) {
    RTVisualFixtureRecord("signature:", sel_getName(selector));
    if (selector != faultSelector) return real;
    if (signatureFault == 4) [NSException raise:@"FixtureSignature" format:@"expected"];
    if (signatureFault == 3) return nil;
    if (signatureFault == 2) return [NSMethodSignature signatureWithObjCTypes:"B@:@"];
    if (signatureFault == 1) return [NSMethodSignature signatureWithObjCTypes:"d@:"];
    return real;
}
static void getter(SEL selector) {
    RTVisualFixtureRecord("", sel_getName(selector));
    if (selector == throwGetter) [NSException raise:@"FixtureGetter" format:@"expected"];
}
BOOL UIAccessibilityIsReduceMotionEnabled(void) {
    RTVisualFixtureRecord("", "motion"); return reducedMotion;
}

@interface SBApplicationIcon : NSObject @end
@implementation SBApplicationIcon
- (NSString *)applicationBundleID { return @"com.example.allowed"; }
@end
@interface SBFolderIcon : NSObject @end
@implementation SBFolderIcon @end
@interface RTVisualFixture_AppSubclass : SBApplicationIcon @end
@implementation RTVisualFixture_AppSubclass @end

@interface SBLockScreenManager : NSObject
+ (instancetype)sharedInstance;
- (BOOL)isUILocked;
- (BOOL)isLockScreenVisible;
- (BOOL)isUIUnlocking;
@end
@implementation SBLockScreenManager
+ (NSMethodSignature *)methodSignatureForSelector:(SEL)selector {
    return fixtureSignature(selector, [super methodSignatureForSelector:selector]);
}
- (NSMethodSignature *)methodSignatureForSelector:(SEL)selector {
    return fixtureSignature(selector, [super methodSignatureForSelector:selector]);
}
+ (instancetype)sharedInstance {
    getter(_cmd);
    if (throwsManager) [NSException raise:@"FixtureLock" format:@"expected test exception"];
    static SBLockScreenManager *manager;
    if (!manager) manager = [self new];
    return missingManager ? nil : manager;
}
- (BOOL)isUILocked { getter(_cmd); return locked; }
- (BOOL)isLockScreenVisible { getter(_cmd); return lockVisible; }
- (BOOL)isUIUnlocking { getter(_cmd); return unlocking; }
@end

@interface SBScaleIconZoomAnimator : NSObject
@property id icon;
@property BOOL nativeFade;
@property BOOL throwsTarget;
@property NSUInteger originalCalls;
- (id)targetIcon;
- (BOOL)fadesHomeScreen;
@end
@implementation SBScaleIconZoomAnimator
- (instancetype)init {
    self = [super init];
    if (self) { _nativeFade = YES; _icon = [SBApplicationIcon new]; }
    return self;
}
- (NSMethodSignature *)methodSignatureForSelector:(SEL)selector {
    return fixtureSignature(selector, [super methodSignatureForSelector:selector]);
}
- (id)targetIcon {
    getter(_cmd);
    if (self.throwsTarget) [NSException raise:@"FixtureTarget" format:@"expected test exception"];
    return self.icon;
}
- (BOOL)fadesHomeScreen {
    RTVisualFixtureRecord("", "original"); self.originalCalls++; return self.nativeFade;
}
@end
@interface SBCrossfadeIconZoomAnimator : SBScaleIconZoomAnimator @end
@implementation SBCrossfadeIconZoomAnimator
- (BOOL)fadesHomeScreen {
    RTVisualFixtureRecord("", "original"); self.originalCalls++; return self.nativeFade;
}
@end
@interface SBFolderIconZoomAnimator : SBScaleIconZoomAnimator @end
@implementation SBFolderIconZoomAnimator @end
@interface RTVisualFixture_UnknownAnimator : SBCrossfadeIconZoomAnimator @end
@implementation RTVisualFixture_UnknownAnimator @end

@interface RTVisualFixture_BadFadeAnimator : NSObject
- (double)fadesHomeScreen;
- (id)targetIcon;
@end
@implementation RTVisualFixture_BadFadeAnimator
- (double)fadesHomeScreen { directNativeCalls++; return 0.75; }
- (id)targetIcon { return [SBApplicationIcon new]; }
@end
@interface RTVisualFixture_BadTargetAnimator : NSObject
- (BOOL)fadesHomeScreen;
- (double)targetIcon;
@end
@implementation RTVisualFixture_BadTargetAnimator
- (BOOL)fadesHomeScreen { directNativeCalls++; return YES; }
- (double)targetIcon { check(NO, "bad-target-imp-never-called"); return 0.25; }
@end
@interface RTVisualFixture_BadLockManager : NSObject
+ (instancetype)sharedInstance;
- (int)isUILocked;
@end
@implementation RTVisualFixture_BadLockManager
+ (instancetype)sharedInstance { return [self new]; }
- (int)isUILocked { return 0; }
@end

@interface RTVisualFixture_PartialLockManager : NSObject
+ (instancetype)sharedInstance;
- (BOOL)isUILocked;
@end
@implementation RTVisualFixture_PartialLockManager
+ (instancetype)sharedInstance { return [self new]; }
- (BOOL)isUILocked { return NO; }
@end

// Register ABI drift dynamically so the compiler does not reject a deliberately
// incompatible override. Its BOOL super call must retain the native result.
static double driftFade(id self, SEL selector) {
    struct objc_super parent = { self, [SBScaleIconZoomAnimator class] };
    BOOL value = ((BOOL (*)(struct objc_super *, SEL))objc_msgSendSuper)(&parent, selector);
    return value ? 0.75 : 0.25;
}
static Class registerCrossfade(BOOL drift) {
    const char *name = drift ? "RTVisualFixture_DriftCrossfade" : "RTVisualFixture_InheritedCrossfade";
    Class cls = objc_allocateClassPair([SBScaleIconZoomAnimator class], name, 0);
    assert(cls);
    if (drift) assert(class_addMethod(cls, @selector(fadesHomeScreen), (IMP)driftFade, "d@:"));
    objc_registerClassPair(cls);
    return cls;
}

static void baseline(void) {
    atomic_store(&RTEnabled, true);
    atomic_store(&RTReduceHomeScreenFade, true);
    atomic_store(&RTAnimationExcluded, false);
    atomic_store(&RTBalancedPower, false);
    locked = lockVisible = unlocking = reducedMotion = missingManager = throwsManager = NO;
    faultSelector = throwGetter = NULL;
    signatureFault = 0;
}
// Expected order is an independent protocol specification, not hook code.
static const char *expectedTrace(SBScaleIconZoomAnimator *animator, const char *stop) {
    static char expected[4096];
    const char *cross = object_getClass(animator) == [SBScaleIconZoomAnimator class] ? "" :
        "class:SBCrossfadeIconZoomAnimator;";
    snprintf(expected, sizeof(expected), "original;motion;class:SBScaleIconZoomAnimator;%s"
        "signature:fadesHomeScreen;class:SBApplicationIcon;signature:targetIcon;targetIcon;"
        "class:SBLockScreenManager;signature:sharedInstance;sharedInstance;"
        "signature:isUILocked;isUILocked;signature:isLockScreenVisible;isLockScreenVisible;"
        "signature:isUIUnlocking;isUIUnlocking;", cross);
    if (stop) {
        char *end = strstr(expected, stop);
        check(end != NULL, "expected-trace-marker-exists");
        if (end) end[strlen(stop)] = '\0';
    }
    return expected;
}
static NSUInteger occurrences(const char *haystack, const char *needle) {
    NSUInteger count = 0;
    while ((haystack = strstr(haystack, needle))) { count++; haystack += strlen(needle); }
    return count;
}
static void probe(SBScaleIconZoomAnimator *animator, BOOL value, const char *name,
                  const char *order) {
    NSUInteger before = animator.originalCalls;
    trace[0] = '\0'; signatureQueries = classQueries = RTVisualFixtureSelectorConversions = 0;
    RTVisualFixtureWindow = YES;
    BOOL result;
    @try { result = [animator fadesHomeScreen]; }
    @finally { RTVisualFixtureWindow = NO; }
    check(result == value, name);
    check(animator.originalCalls == before + 1, "original-exact-once");
    if (order) {
        check(strcmp(trace, order) == 0, "short-circuit-order");
        check(signatureQueries == occurrences(order, "signature:"), "signature-query-count");
        check(classQueries == occurrences(order, "class:"), "class-query-count");
    }
    printf("RT_VISUAL_SAMPLE {\"case\":\"%s\",\"check\":\"%s\",\"animator\":\"%s\","
           "\"result\":%d,\"original_calls\":%lu,\"selector_conversions\":%lu,"
           "\"signature_queries\":%lu,\"class_queries\":%lu,\"trace\":\"%s\"}\n",
           activeCase, name, class_getName(object_getClass(animator)), (int)result,
           (unsigned long)(animator.originalCalls - before),
           (unsigned long)RTVisualFixtureSelectorConversions,
           (unsigned long)signatureQueries, (unsigned long)classQueries, trace);
}
static void expect(SBScaleIconZoomAnimator *animator, BOOL value) {
    probe(animator, value, "native-abi-or-mode-preserved", NULL);
}
static void testCase(const char *name, SBScaleIconZoomAnimator *animator) {
    baseline(); animator.nativeFade = YES; animator.throwsTarget = NO;
    animator.icon = [SBApplicationIcon new];
    activeCase = name;
    if (strcmp(name, "hot-unlocked") == 0) {
        probe(animator, NO, "unlocked-reduced", expectedTrace(animator, NULL));
        probe(animator, NO, "unlocked-rechecked", expectedTrace(animator, NULL));
    } else if (strcmp(name, "disabled") == 0) {
        atomic_store(&RTEnabled, false);
        probe(animator, YES, "disabled-native", "original;");
        atomic_store(&RTEnabled, true); atomic_store(&RTReduceHomeScreenFade, false);
        probe(animator, YES, "setting-disabled-native", "original;");
        atomic_store(&RTReduceHomeScreenFade, true); atomic_store(&RTAnimationExcluded, true);
        probe(animator, YES, "excluded-native", "original;");
        atomic_store(&RTAnimationExcluded, false); reducedMotion = YES;
        probe(animator, YES, "reduced-motion-native", "original;motion;");
        reducedMotion = NO;
        probe(animator, NO, "reenabled-reduced", expectedTrace(animator, NULL));
    } else if (strcmp(name, "lock-state") == 0) {
        BOOL *states[] = { &locked, &lockVisible, &unlocking };
        const char *stops[] = { "isUILocked;", "isLockScreenVisible;", "isUIUnlocking;" };
        for (NSUInteger i = 0; i < 3; i++) {
            *states[i] = YES;
            // Include the signature AND getter, not just the matching substring.
            char stop[96]; snprintf(stop, sizeof(stop), "signature:%s%s", stops[i], stops[i]);
            probe(animator, YES, "locked-native", expectedTrace(animator, stop));
            *states[i] = NO;
            probe(animator, NO, "unlocked-after-lock", expectedTrace(animator, NULL));
        }
    } else if (strcmp(name, "target-types") == 0) {
        animator.icon = [SBFolderIcon new];
        probe(animator, YES, "folder-native", expectedTrace(animator, "targetIcon;targetIcon;"));
        animator.icon = nil;
        probe(animator, YES, "nil-target-native", expectedTrace(animator, "targetIcon;targetIcon;"));
        animator.icon = [NSObject new];
        probe(animator, YES, "unknown-target-native", expectedTrace(animator, "targetIcon;targetIcon;"));
        animator.icon = [RTVisualFixture_AppSubclass new];
        probe(animator, NO, "app-subclass-reduced", expectedTrace(animator, NULL));
    } else if (strcmp(name, "runtime-signatures") == 0) {
        SEL selectors[] = { @selector(fadesHomeScreen), @selector(targetIcon),
            @selector(sharedInstance), @selector(isUILocked),
            @selector(isLockScreenVisible), @selector(isUIUnlocking) };
        const char *assertions[] = { "animator-signature-native", "target-signature-native",
            "manager-signature-native", "locked-signature-native",
            "visible-signature-native", "unlocking-signature-native" };
        for (NSUInteger i = 0; i < 6; i++) {
            for (int fault = 1; fault <= 4; fault++) {
                faultSelector = selectors[i]; signatureFault = fault;
                char stop[96]; snprintf(stop, sizeof(stop), "signature:%s;", sel_getName(faultSelector));
                probe(animator, YES, assertions[i], expectedTrace(animator, stop));
                faultSelector = NULL; signatureFault = 0;
                probe(animator, NO, "signature-restored-reduced", expectedTrace(animator, NULL));
            }
        }
    } else if (strcmp(name, "getter-exceptions") == 0) {
        SEL selectors[] = { @selector(targetIcon), @selector(sharedInstance),
            @selector(isUILocked), @selector(isLockScreenVisible), @selector(isUIUnlocking) };
        for (NSUInteger i = 0; i < 5; i++) {
            throwGetter = selectors[i];
            char stop[128]; const char *getterName = sel_getName(throwGetter);
            snprintf(stop, sizeof(stop), "signature:%s;%s;", getterName, getterName);
            probe(animator, YES, "getter-exception-native", expectedTrace(animator, stop));
            throwGetter = NULL;
            probe(animator, NO, "getter-restored-reduced", expectedTrace(animator, NULL));
        }
        missingManager = YES;
        probe(animator, YES, "nil-manager-native", expectedTrace(animator, "sharedInstance;sharedInstance;"));
        missingManager = NO; throwsManager = YES;
        probe(animator, YES, "manager-exception-native", expectedTrace(animator, "sharedInstance;sharedInstance;"));
        throwsManager = NO; animator.throwsTarget = YES;
        probe(animator, YES, "target-exception-native", expectedTrace(animator, "targetIcon;targetIcon;"));
        animator.throwsTarget = NO;
    } else if (strcmp(name, "native-false") == 0) {
        animator.nativeFade = NO;
        probe(animator, NO, "native-false-preserved", "original;");
    } else if (strcmp(name, "animation-independent") == 0) {
        // Saving mode suppresses desktop acceleration; it must not disable fade reduction.
        atomic_store(&RTBalancedPower, true);
        probe(animator, NO, "speed-disabled-still-reduced", expectedTrace(animator, NULL));
        atomic_store(&RTBalancedPower, false);
        probe(animator, NO, "speed-enabled-still-reduced", expectedTrace(animator, NULL));
    } else if (strcmp(name, "dynamic-classes") == 0) {
        RTVisualFixtureMode = 5;
        probe(animator, YES, "late-missing-app-native", expectedTrace(animator, "class:SBApplicationIcon;"));
        RTVisualFixtureMode = 3;
        probe(animator, YES, "late-missing-manager-native", expectedTrace(animator, "class:SBLockScreenManager;"));
        RTVisualFixtureMode = 0;
        probe(animator, NO, "classes-restored-reduced", expectedTrace(animator, NULL));
    } else {
        check(NO, "known-case-required");
    }
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        const char *mode = argc > 1 ? argv[1] : "normal";
        const char *selected = argc == 3 && strcmp(mode, "--case") == 0 ? argv[2] : NULL;
        if (selected) mode = "normal";
        activeCase = mode;
        @try {
            if (strcmp(mode, "--bad-fade-abi") == 0) RTVisualFixtureMode = 1;
            else if (strcmp(mode, "--bad-target-abi") == 0) RTVisualFixtureMode = 2;
            else if (strcmp(mode, "--missing-manager") == 0) RTVisualFixtureMode = 3;
            else if (strcmp(mode, "--bad-lock-abi") == 0) RTVisualFixtureMode = 4;
            else if (strcmp(mode, "--missing-app-class") == 0) RTVisualFixtureMode = 5;
            else if (strcmp(mode, "--subclass-abi-drift") == 0) RTVisualFixtureMode = 6;
            else if (strcmp(mode, "--inherited-crossfade") == 0) RTVisualFixtureMode = 7;
            else if (strcmp(mode, "--partial-lock-state") == 0) RTVisualFixtureMode = 8;
            Class dynamicCrossfade = Nil;
            if (RTVisualFixtureMode == 6 || RTVisualFixtureMode == 7)
                dynamicCrossfade = registerCrossfade(RTVisualFixtureMode == 6);
            baseline();
            SEL fade = @selector(fadesHomeScreen);
            IMP scaleBefore = class_getMethodImplementation([SBScaleIconZoomAnimator class], fade);
            IMP crossBefore = class_getMethodImplementation([SBCrossfadeIconZoomAnimator class], fade);
            IMP badFadeBefore = class_getMethodImplementation([RTVisualFixture_BadFadeAnimator class], fade);
            IMP badTargetBefore = class_getMethodImplementation([RTVisualFixture_BadTargetAnimator class], fade);
            BOOL springboard = strcmp(mode, "--app-process") != 0;
            RTInstallVisualDimmingHooks(springboard);
            if (RTVisualFixtureMode == 1) {
                cases++;
                check(class_getMethodImplementation([RTVisualFixture_BadFadeAnimator class], fade) == badFadeBefore,
                      "bad-fade-native-imp-preserved");
                check([[RTVisualFixture_BadFadeAnimator new] fadesHomeScreen] == 0.75, "bad-fade-native-double");
                check(directNativeCalls == 1, "bad-fade-original-once");
            } else if (RTVisualFixtureMode == 2) {
                cases++;
                check(class_getMethodImplementation([RTVisualFixture_BadTargetAnimator class], fade) == badTargetBefore,
                      "bad-target-native-imp-preserved");
                check([[RTVisualFixture_BadTargetAnimator new] fadesHomeScreen] == YES, "bad-target-native-bool");
                check(directNativeCalls == 1, "bad-target-original-once");
            } else if (RTVisualFixtureMode == 6) {
                cases++;
                id animator = [dynamicCrossfade new];
                // The call here uses the REAL double ABI; the safe super call is BOOL.
                check(((double (*)(id, SEL))objc_msgSend)(animator, fade) == 0.75, "drift-native-double");
                check([(SBScaleIconZoomAnimator *)animator originalCalls] == 1, "drift-original-once");
            } else if (RTVisualFixtureMode == 7) {
                cases++; expect([dynamicCrossfade new], NO);
            } else if (RTVisualFixtureMode || !springboard) {
                cases++;
                if (!springboard) {
                    check(class_getMethodImplementation([SBScaleIconZoomAnimator class], fade) == scaleBefore,
                          "app-process-scale-unhooked");
                    check(class_getMethodImplementation([SBCrossfadeIconZoomAnimator class], fade) == crossBefore,
                          "app-process-crossfade-unhooked");
                }
                expect([SBScaleIconZoomAnimator new], YES);
                expect([SBCrossfadeIconZoomAnimator new], YES);
            } else {
                NSArray *normalCases = @[@"hot-unlocked", @"disabled", @"lock-state", @"target-types",
                    @"runtime-signatures", @"getter-exceptions", @"native-false",
                    @"animation-independent", @"dynamic-classes", @"unknown-classes"];
                for (NSString *name in normalCases) {
                    if (selected && strcmp(selected, name.UTF8String) != 0) continue;
                    cases++; activeCase = name.UTF8String;
                    if ([name isEqualToString:@"unknown-classes"]) {
                        baseline();
                        const char *order = "original;motion;class:SBScaleIconZoomAnimator;class:SBCrossfadeIconZoomAnimator;";
                        probe([SBFolderIconZoomAnimator new], YES, "folder-animator-native", order);
                        probe([RTVisualFixture_UnknownAnimator new], YES, "unknown-animator-native", order);
                    } else {
                        testCase(name.UTF8String, [SBScaleIconZoomAnimator new]);
                        testCase(name.UTF8String, [SBCrossfadeIconZoomAnimator new]);
                    }
                }
                check(cases > 0, "selected-case-exists");
            }
        } @catch (NSException *exception) {
            RTVisualFixtureWindow = NO;
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s\n", exception.name.UTF8String);
            check(NO, "no-unexpected-exception");
        }
        printf("RT_VISUAL_RESULT cases=%lu checks=%lu failures=%lu\n",
               (unsigned long)cases, (unsigned long)checks, (unsigned long)failures);
        if (!failures) printf("PASS: desktop fade fixture %s\n", mode);
    }
    return failures ? 1 : 0;
}
