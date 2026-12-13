#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

@implementation RTLazyVisualBundle
+ (instancetype)mainBundle {
    static RTLazyVisualBundle *bundle;
    if (!bundle) bundle = [self new];
    return bundle;
}
- (NSString *)bundleIdentifier { return @"com.apple.springboard"; }
- (NSString *)bundlePath { return @"/fixture/SpringBoard.app"; }
@end
static id RTTargetID;
static unsigned RTTargetFault;
@implementation RTLazyVisualApplicationIcon
- (BOOL)respondsToSelector:(SEL)s {
    if (s == @selector(applicationBundleID) && RTTargetFault == 1) return NO;
    return [super respondsToSelector:s];
}
- (NSMethodSignature *)methodSignatureForSelector:(SEL)s {
    if (s == @selector(applicationBundleID) && RTTargetFault == 2)
        return [NSMethodSignature signatureWithObjCTypes:"d@:"];
    return [super methodSignatureForSelector:s];
}
- (id)applicationBundleID {
    if (RTTargetFault == 3) [NSException raise:@"Test" format:@"unavailable"];
    if (RTTargetFault == 4) return nil;
    return RTTargetID ?: @"com.example.blocked";
}
@end
@implementation RTLazyVisualFolderIcon @end
@implementation RTLazyVisualLockManager
+ (instancetype)sharedInstance {
    static RTLazyVisualLockManager *manager;
    if (!manager) manager = [self new];
    return manager;
}
- (BOOL)isUILocked { return RTLazyVisualLocked; }
- (BOOL)isLockScreenVisible { return RTLazyVisualLockVisible; }
- (BOOL)isUIUnlocking { return RTLazyVisualUnlocking; }
@end
@implementation RTLazyVisualScale
+ (NSMethodSignature *)instanceMethodSignatureForSelector:(SEL)selector {
    return RTLazyVisualInstallSignature(0, selector, [super instanceMethodSignatureForSelector:selector]);
}
- (instancetype)init {
    self = [super init];
    if (self) { _nativeFade = YES; _icon = [RTLazyVisualApplicationIcon new]; }
    return self;
}
- (BOOL)fadesHomeScreen { self.originalCalls++; return self.nativeFade; }
- (id)targetIcon { return self.icon; }
@end
@implementation RTLazyVisualCrossfade
+ (NSMethodSignature *)instanceMethodSignatureForSelector:(SEL)selector {
    return RTLazyVisualInstallSignature(1, selector, [super instanceMethodSignatureForSelector:selector]);
}
- (instancetype)init {
    self = [super init];
    if (self) { _nativeFade = YES; _icon = [RTLazyVisualApplicationIcon new]; }
    return self;
}
- (BOOL)fadesHomeScreen { self.originalCalls++; return self.nativeFade; }
- (id)targetIcon { return self.icon; }
@end

static unsigned RTLazyVisualChecks, RTLazyVisualFailures;
static const char *RTLazyVisualCase;
static void check(BOOL condition, const char *name) {
    RTLazyVisualChecks++;
    if (!condition) {
        RTLazyVisualFailures++;
        fprintf(stderr, "ASSERTION_FAILED case=%s check=%s\n", RTLazyVisualCase, name);
    }
}
static void loadVisualSettings(BOOL enabled, BOOL fade, BOOL excluded) {
    unsigned reads = RTLazyVisualPreferenceReads, lists = RTLazyVisualExclusionReads;
    RTLoadSettings(YES);
    check(atomic_load(&RTEnabled) == enabled && atomic_load(&RTReduceHomeScreenFade) == fade,
          "springboard-publishes-switches");
    check(RTLazyVisualPreferenceReads == reads + (enabled && fade ? 5u : 4u) &&
          RTLazyVisualExclusionReads == lists + (enabled && fade ? 1u : 0u),
          "exclusion-read-only-for-active-fade");
    check(RTIsTargetExcluded(@"com.example.blocked") == excluded, "reload-publishes-current-exclusion");
}
static void preferences(BOOL enabled, BOOL fade) {
    RTLazyVisualPreferences = @{ @"Enabled": @(enabled), @"ReduceHomeScreenFade": @(fade) };
    loadVisualSettings(enabled, fade, NO);
}
static void request(BOOL springboard) {
    RTInstallVisualDimmingHooks(springboard);
}
static void installMethods(void) {
    RTLazyVisualScaleMethod = class_getInstanceMethod(RTLazyVisualScale.class,
                                                       @selector(fadesHomeScreen));
    RTLazyVisualCrossfadeMethod = class_getInstanceMethod(RTLazyVisualCrossfade.class,
                                                           @selector(fadesHomeScreen));
    RTLazyVisualOriginalIMPs[0] = method_getImplementation(RTLazyVisualScaleMethod);
    RTLazyVisualOriginalIMPs[1] = method_getImplementation(RTLazyVisualCrossfadeMethod);
}
static IMP scaleOriginal(void) { return method_getImplementation(RTLazyVisualScaleMethod); }
static IMP crossOriginal(void) { return method_getImplementation(RTLazyVisualCrossfadeMethod); }
static void expectNoHooks(IMP scale, IMP cross, const char *name) {
    check(RTLazyVisualScaleInstalls == 0 && RTLazyVisualCrossfadeInstalls == 0, name);
    check(method_getImplementation(RTLazyVisualScaleMethod) == scale &&
          method_getImplementation(RTLazyVisualCrossfadeMethod) == cross,
          "disabled-imp-preserved");
    check(RTLazyVisualUnhooks == 0, "never-unhook");
}
static void expectBothHooks(const char *name) {
    check(RTLazyVisualScaleInstalls == 1 && RTLazyVisualCrossfadeInstalls == 1, name);
    check(RTLazyVisualUnhooks == 0, "never-unhook-after-install");
}
static BOOL scaleFade(RTLazyVisualScale *animator) { return [animator fadesHomeScreen]; }
static BOOL crossFade(RTLazyVisualCrossfade *animator) { return [animator fadesHomeScreen]; }
static void probePair(RTLazyVisualScale *s, RTLazyVisualCrossfade *c, BOOL expected, const char *name) {
    unsigned beforeS = s.originalCalls, beforeC = c.originalCalls;
    BOOL resultS = scaleFade(s), resultC = crossFade(c); // Never short-circuit a probe.
    check(resultS == expected && resultC == expected, name);
    check(s.originalCalls == beforeS + 1 && c.originalCalls == beforeC + 1,
          "original-exact-once");
}
// Direct, serialized install requests are the interface used by the main-queue
// notifier. Real Settings.m reloads are executed; this is not a Darwin bus test.
static void notify(BOOL enabled, BOOL fade) { preferences(enabled, fade); request(YES); }

static void initialDisabled(void) {
    IMP scale = scaleOriginal(), cross = crossOriginal();
    RTLazyVisualPreferences = @{}; loadVisualSettings(YES, NO, NO); request(YES);
    check(atomic_load(&RTEnabled) && !atomic_load(&RTReduceHomeScreenFade), "real-default-settings");
    expectNoHooks(scale, cross, "initial-disabled-no-hooks");
    check(RTLazyVisualClassLookups == 0, "initial-disabled-no-class-query");
    RTLazyVisualScale *s = [RTLazyVisualScale new];
    RTLazyVisualCrossfade *c = [RTLazyVisualCrossfade new];
    probePair(s, c, YES, "initial-disabled-native");
    notify(YES, YES); expectBothHooks("enable-notification-installs");
    probePair(s, c, NO, "enable-notification-reduces");
}
static void masterOff(void) {
    IMP scale = scaleOriginal(), cross = crossOriginal();
    preferences(NO, YES); request(YES);
    expectNoHooks(scale, cross, "master-off-no-hooks");
    check(RTLazyVisualClassLookups == 0, "master-off-no-class-query");
    RTLazyVisualScale *s = [RTLazyVisualScale new];
    RTLazyVisualCrossfade *c = [RTLazyVisualCrossfade new];
    probePair(s, c, YES, "master-off-native");
    notify(YES, YES); expectBothHooks("master-enable-notification-installs");
    probePair(s, c, NO, "master-enable-notification-reduces");
}
static void nonSpringBoard(void) {
    IMP scale = scaleOriginal(), cross = crossOriginal();
    preferences(YES, YES); request(NO);
    expectNoHooks(scale, cross, "non-springboard-no-hooks");
    request(YES);
    expectBothHooks("springboard-retry-installs");
}
static void retryClass(unsigned index, BOOL missing, SEL selector, int fault, const char *assertion) {
    if (missing) RTLazyVisualMissing[index] = YES;
    else {
        RTLazyVisualSignatureClass = (int)index;
        RTLazyVisualSignatureSelector = selector;
        RTLazyVisualSignatureFault = fault;
    }
    preferences(YES, YES); request(YES);
    check(RTLazyVisualScaleInstalls == (index == 0 ? 0u : 1u) &&
          RTLazyVisualCrossfadeInstalls == (index == 1 ? 0u : 1u),
          "first-attempt-only-available-class");
    Method rejected = index == 0 ? RTLazyVisualScaleMethod : RTLazyVisualCrossfadeMethod;
    check(method_getImplementation(rejected) == RTLazyVisualOriginalIMPs[index],
          "invalid-or-missing-keeps-native-imp");
    for (unsigned i = 0; i < 3; i++) request(YES);
    check(RTLazyVisualScaleInstalls == (index == 0 ? 0u : 1u) &&
          RTLazyVisualCrossfadeInstalls == (index == 1 ? 0u : 1u),
          "retry-while-unavailable-no-install");
    RTLazyVisualMissing[index] = NO; RTLazyVisualSignatureClass = -1;
    request(YES);
    check(RTLazyVisualScaleInstalls == 1 && RTLazyVisualCrossfadeInstalls == 1, assertion);
    check(method_getImplementation(rejected) != RTLazyVisualOriginalIMPs[index],
          "retry-actually-changes-native-imp");
    probePair([RTLazyVisualScale new], [RTLazyVisualCrossfade new], NO, "retry-reduced");
    unsigned scaleInstalls = RTLazyVisualScaleInstalls, crossInstalls = RTLazyVisualCrossfadeInstalls;
    request(YES);
    check(RTLazyVisualScaleInstalls == scaleInstalls &&
          RTLazyVisualCrossfadeInstalls == crossInstalls, "retry-no-duplicate");
}
static void repeatedRequests(void) {
    preferences(YES, YES); request(YES);
    expectBothHooks("repeated-initial-install");
    probePair([RTLazyVisualScale new], [RTLazyVisualCrossfade new], NO, "repeated-hook-behavior");
    unsigned scale = RTLazyVisualScaleInstalls, cross = RTLazyVisualCrossfadeInstalls;
    unsigned lookups = RTLazyVisualClassLookups, signatures = RTLazyVisualSignatureQueries;
    IMP scaleImp = method_getImplementation(RTLazyVisualScaleMethod);
    IMP crossImp = method_getImplementation(RTLazyVisualCrossfadeMethod);
    for (unsigned i = 0; i < 8; i++) notify(YES, YES);
    check(RTLazyVisualScaleInstalls == scale && RTLazyVisualCrossfadeInstalls == cross,
          "repeated-notification-idempotence");
    check(RTLazyVisualClassLookups == lookups && RTLazyVisualSignatureQueries == signatures,
          "installed-classes-not-requeried");
    check(method_getImplementation(RTLazyVisualScaleMethod) == scaleImp &&
          method_getImplementation(RTLazyVisualCrossfadeMethod) == crossImp,
          "repeated-imp-stable");
    // Deliberately no method invocation after repeated requests: a no-CAS mutant
    // corrupts the original chain. Counter assertions kill it, not recursion.
}
static void offOn(void) {
    notify(YES, YES); expectBothHooks("off-on-initial-install");
    IMP scale = method_getImplementation(RTLazyVisualScaleMethod);
    IMP cross = method_getImplementation(RTLazyVisualCrossfadeMethod);
    RTLazyVisualScale *s = [RTLazyVisualScale new];
    RTLazyVisualCrossfade *c = [RTLazyVisualCrossfade new];
    for (unsigned i = 0; i < 3; i++) {
        notify(YES, NO);
        probePair(s, c, YES, "feature-off-native");
        check(method_getImplementation(RTLazyVisualScaleMethod) == scale &&
              method_getImplementation(RTLazyVisualCrossfadeMethod) == cross,
              "feature-off-hooks-retained");
        notify(YES, YES);
        probePair(s, c, NO, "feature-on-reduced");
    }
    notify(NO, YES);
    probePair(s, c, YES, "master-off-native");
    check(method_getImplementation(RTLazyVisualScaleMethod) == scale &&
          method_getImplementation(RTLazyVisualCrossfadeMethod) == cross,
          "master-off-hooks-retained");
    notify(YES, YES);
    probePair(s, c, NO, "master-on-reduced");
    expectBothHooks("off-on-no-duplicates");
    check(method_getImplementation(RTLazyVisualScaleMethod) == scale &&
          method_getImplementation(RTLazyVisualCrossfadeMethod) == cross,
          "off-on-hook-retained");
}
static void eligibility(const char *detail) {
    if (strcmp(detail, "excluded") == 0) {
        RTLazyVisualPreferences = @{@"Enabled": @YES, @"ReduceHomeScreenFade": @YES,
            @"AnimationExcludedApps": @[@17, @"COM.EXAMPLE.BLOCKED"]};
        loadVisualSettings(YES, YES, YES);
    } else {
        preferences(YES, YES);
        if (strcmp(detail, "locked") == 0) RTLazyVisualLocked = YES;
        else if (strcmp(detail, "motion") == 0) RTLazyVisualReduceMotion = YES;
        else { check(NO, "known-eligibility-detail"); return; }
    }
    request(YES);
    expectBothHooks("ineligible-runtime-still-installs");
    RTLazyVisualScale *s = [RTLazyVisualScale new];
    RTLazyVisualCrossfade *c = [RTLazyVisualCrossfade new];
    probePair(s, c, YES, "runtime-ineligible-native");
    RTLazyVisualLocked = NO; RTLazyVisualReduceMotion = NO;
    if (strcmp(detail, "excluded") == 0) {
        RTTargetID = @"com.example.other";
        probePair(s, c, NO, "different-icon-reduced");
        for (RTTargetFault = 1; RTTargetFault <= 4; RTTargetFault++)
            probePair(s, c, YES, "unavailable-identity-native");
        RTTargetFault = 0;
        for (id invalid in @[@"", @42, @"bad identity", @"app..name", @"com.apple.springboard"]) {
            RTTargetID = invalid;
            probePair(s, c, YES, "invalid-identity-native");
        }
        RTTargetID = nil;
        probePair(s, c, YES, "same-blocked-target-again");
        RTLazyVisualPreferences = @{@"ReduceHomeScreenFade": @YES,
            @"AnimationExcludedApps": @[@"com.apple.springboard"]};
        loadVisualSettings(YES, YES, NO);
        probePair(s, c, NO, "springboard-is-not-the-target");
        RTLazyVisualPreferences = @{@"ReduceHomeScreenFade": @YES,
            @"AnimationExcludedApps": @"corrupt"};
        loadVisualSettings(YES, YES, NO);
        probePair(s, c, YES, "invalid-container-native");
        // A live exclusion must not stick across either gate closing.
        preferences(YES, NO);
        RTLazyVisualPreferences = @{@"ReduceHomeScreenFade": @YES,
            @"AnimationExcludedApps": @[@"com.example.blocked"]};
        loadVisualSettings(YES, YES, YES);
        preferences(NO, YES);
        preferences(YES, YES);
    }
    // No extra install request: eligibility must remain live inside replacement.
    probePair(s, c, NO, "eligibility-reenabled-without-install");
    RTLazyVisualLockVisible = YES; probePair(s, c, YES, "visible-lock-native");
    RTLazyVisualLockVisible = NO; RTLazyVisualUnlocking = YES;
    probePair(s, c, YES, "unlocking-native");
    RTLazyVisualUnlocking = NO; probePair(s, c, NO, "unlocked-live-state");
    expectBothHooks("eligibility-no-sticky-install");
}
static void originalFalse(void) {
    preferences(YES, YES); request(YES); expectBothHooks("original-false-installed");
    RTLazyVisualScale *s = [RTLazyVisualScale new];
    RTLazyVisualCrossfade *c = [RTLazyVisualCrossfade new];
    s.nativeFade = NO; c.nativeFade = NO;
    probePair(s, c, NO, "native-false-preserved");
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        RTLazyVisualCase = argc > 1 ? argv[1] : "initial-disabled";
        const char *detail = argc > 2 ? argv[2] : "";
        installMethods();
        @try {
            if (strcmp(RTLazyVisualCase, "initial-disabled") == 0) initialDisabled();
            else if (strcmp(RTLazyVisualCase, "master-off") == 0) masterOff();
            else if (strcmp(RTLazyVisualCase, "non-springboard") == 0) nonSpringBoard();
            else if (strcmp(RTLazyVisualCase, "missing-retry") == 0) {
                if (strcmp(detail, "scale") == 0) retryClass(0, YES, NULL, 0, "missing-scale-retry");
                else if (strcmp(detail, "crossfade") == 0) retryClass(1, YES, NULL, 0, "missing-crossfade-retry");
                else { check(NO, "known-missing-detail"); }
            } else if (strcmp(RTLazyVisualCase, "invalid-retry") == 0) {
                int fault = argc == 4 ? atoi(argv[3]) : 0;
                if (fault < 1 || fault > 3) { check(NO, "known-signature-fault"); }
                else if (strcmp(detail, "scale-fade") == 0) retryClass(0, NO, @selector(fadesHomeScreen), fault, "invalid-scale-fade-retry");
                else if (strcmp(detail, "scale-target") == 0) retryClass(0, NO, @selector(targetIcon), fault, "invalid-scale-target-retry");
                else if (strcmp(detail, "cross-fade") == 0) retryClass(1, NO, @selector(fadesHomeScreen), fault, "invalid-crossfade-fade-retry");
                else if (strcmp(detail, "cross-target") == 0) retryClass(1, NO, @selector(targetIcon), fault, "invalid-crossfade-target-retry");
                else { check(NO, "known-invalid-detail"); }
            } else if (strcmp(RTLazyVisualCase, "repeated") == 0) repeatedRequests();
            else if (strcmp(RTLazyVisualCase, "off-on") == 0) offOn();
            else if (strcmp(RTLazyVisualCase, "eligibility") == 0) eligibility(detail);
            else if (strcmp(RTLazyVisualCase, "original-false") == 0) originalFalse();
            else { fprintf(stderr, "UNKNOWN_CASE %s\n", RTLazyVisualCase); return 2; }
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s\n", exception.name.UTF8String);
            check(NO, "no-unexpected-exception");
        }
        NSDictionary *sample = @{ @"case": @(RTLazyVisualCase),
            @"detail": @(detail), @"scale_installs": @(RTLazyVisualScaleInstalls),
            @"crossfade_installs": @(RTLazyVisualCrossfadeInstalls),
            @"class_lookups": @(RTLazyVisualClassLookups),
            @"install_signature_queries": @(RTLazyVisualSignatureQueries),
            @"signature_fault": @(argc == 4 ? atoi(argv[3]) : 0),
            @"preference_reads": @(RTLazyVisualPreferenceReads),
            @"unhooks": @(RTLazyVisualUnhooks) };
        NSData *data = [NSJSONSerialization dataWithJSONObject:sample options:0 error:NULL];
        printf("RT_LAZY_VISUAL_SAMPLE %s\n", [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding].UTF8String);
        printf("RT_LAZY_VISUAL_RESULT cases=1 checks=%u failures=%u\n",
               RTLazyVisualChecks, RTLazyVisualFailures);
        return RTLazyVisualFailures ? 1 : 0;
    }
}
