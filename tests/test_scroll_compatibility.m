// Compiled in ONE translation unit after unmodified, real internal-Logos output.
// No copy of the production policy or hooks lives here. No QuartzCore framework.
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>
#import <objc/runtime.h>
#include <math.h>
#include <pthread.h>
#include <string.h>

#ifdef RT_TEST_CURRENT_SNAPSHOT
#define durationMulti (RTFCUReadConfig().multiplier)
#define isEnabled (RTFCUReadConfig().enabled)
#define listedApps (RTFCUReadConfig().listed)
#endif
BOOL RTScrollFixtureEnterApp = NO;
NSString *RTScrollFixtureBundleID = @"com.apple.springboard";
NSString *RTScrollFixtureBundlePath = @"/Fixture.app";
NSString *RTScrollFixtureHostID, *RTScrollFixtureExecutable, *RTScrollFixtureResolvedHostPath;
static BOOL RTScrollExpectHooks = YES;
@implementation RTScrollFixture_Bundle
+ (instancetype)mainBundle { static id bundle; if (!bundle) bundle = [self new]; return bundle; }
+ (instancetype)bundleWithPath:(NSString *)path {
    RTScrollFixtureResolvedHostPath = path;
    return [self new];
}
- (NSString *)bundleIdentifier {
    return self == [RTScrollFixture_Bundle mainBundle] ? RTScrollFixtureBundleID : RTScrollFixtureHostID;
}
- (NSString *)bundlePath { return RTScrollFixtureBundlePath; }
@end
BOOL RTScrollFixtureLowPower = NO;
NSProcessInfoThermalState RTScrollFixtureThermal = NSProcessInfoThermalStateNominal;
NSUInteger RTScrollFixturePowerReads, RTScrollFixtureThermalReads;
static NSUInteger RTScrollThermalReadsAtRegistration;
static NSUInteger RTScrollThermalSubscriptions, RTScrollPowerSubscriptions, RTScrollThermalActive;
static id RTScrollThermalToken;
@implementation RTScrollFixture_NotificationCenter
+ (instancetype)defaultCenter { static id value; if (!value) value = [self new]; return value; }
- (id<NSObject>)addObserverForName:(NSNotificationName)name object:(id)object
    queue:(NSOperationQueue *)queue usingBlock:(void (^)(NSNotification *))block {
    if ([name isEqualToString:NSProcessInfoPowerStateDidChangeNotification]) RTScrollPowerSubscriptions++;
    if ([name isEqualToString:NSProcessInfoThermalStateDidChangeNotification]) {
        RTScrollThermalSubscriptions++;
        RTScrollThermalReadsAtRegistration = RTScrollFixtureThermalReads;
        RTScrollThermalActive++;
    }
    id token = [super addObserverForName:name object:object queue:queue usingBlock:block];
    if ([name isEqualToString:NSProcessInfoThermalStateDidChangeNotification]) RTScrollThermalToken = token;
    return token;
}
- (void)removeObserver:(id)observer {
    if (observer && observer == RTScrollThermalToken) { RTScrollThermalToken = nil; if (RTScrollThermalActive) RTScrollThermalActive--; }
    [super removeObserver:observer];
}
@end
@implementation RTScrollFixture_ProcessInfo
+ (instancetype)processInfo { static id value; if (!value) value = [self new]; return value; }
- (NSArray<NSString *> *)arguments {
    return RTScrollFixtureEnterApp ? @[(RTScrollFixtureExecutable ?: @"/Fixture.app/fixture")] : @[@"/fixture"];
}
- (BOOL)isLowPowerModeEnabled { RTScrollFixturePowerReads++; return RTScrollFixtureLowPower; }
- (NSProcessInfoThermalState)thermalState { RTScrollFixtureThermalReads++; return RTScrollFixtureThermal; }
@end

@implementation CAAnimation
@synthesize duration = _duration;
- (void)setDuration:(CFTimeInterval)value {
    self.durationWrites++;
    if (self.throwOnNextDuration) {
        self.throwOnNextDuration = NO;
        [NSException raise:@"RTScrollExpected" format:@"raw setter exception"];
    }
    void (^callback)(void) = self.duringDuration;
    self.duringDuration = nil;
    if (callback) callback();
    _duration = value;
}
@end
@implementation CAPropertyAnimation @end
@implementation CABasicAnimation @end
@implementation CASpringAnimation
@synthesize damping = _damping, stiffness = _stiffness, velocity = _velocity, initialVelocity = _initialVelocity;
- (void)setDamping:(CGFloat)v { self.dampingWrites++; _damping = v; }
- (void)setStiffness:(CGFloat)v { self.stiffnessWrites++; _stiffness = v; }
- (void)setVelocity:(CGFloat)v { self.velocityWrites++; _velocity = v; }
- (void)setInitialVelocity:(CGFloat)v { _initialVelocity = v; }
- (CFTimeInterval)settlingDuration {
    return self.stiffness > 0 ? 2.0 / sqrt(self.stiffness) : 0.0;
}
// A real superclass call is deliberate: catches accidental double scaling in
// CAAnimation when a spring's original setter traverses the CA setter hook.
- (void)setDuration:(CFTimeInterval)v { self.springDurationWrites++; [super setDuration:v]; }
@end
@implementation CALayer
- (void)addAnimation:(CAAnimation *)animation forKey:(NSString *)key {
    self.addCalls++;
    self.lastAnimation = animation;
    self.lastKey = key;
}
@end
@interface RTScrollFixture_BasicSubclass : CABasicAnimation @end
@implementation RTScrollFixture_BasicSubclass @end
@interface RTScrollFixture_SpringSubclass : CASpringAnimation @end
@implementation RTScrollFixture_SpringSubclass @end
@interface RTScrollNativeSettlingAnimation : CASpringAnimation @end
@implementation RTScrollNativeSettlingAnimation
- (CFTimeInterval)settlingDuration { return 0.2; }
@end

static NSDictionary *preferences;
static BOOL RTScrollFixtureThrowFileRead;
static CFPropertyListRef RTScrollCopyAppValue(CFStringRef key, CFStringRef domain) {
    RTScrollPreferenceReads++;
    if (!CFEqual(key, CFSTR("BalancedPower")) || !CFEqual(domain, CFSTR("com.12233sjjs.relaxtune")))
        [NSException raise:@"RTScrollUnexpectedCFRead" format:@"unexpected preference key/domain"];
    return CFBridgingRetain(preferences[@"BalancedPower"]);
}
static NSString *caseName;
static NSUInteger checks, failures, cases;
static id readPreferences(id cls, SEL selector, NSString *path) {
    RTScrollFileReads++;
    (void)cls; (void)selector;
    if (![path isEqualToString:@"/RTScrollFixture/no-filesystem-preferences.plist"])
        [NSException raise:@"RTScrollUnexpectedRead" format:@"unexpected preferences path"];
    if (RTScrollFixtureThrowFileRead)
        [NSException raise:@"RTScrollExpectedPreferenceRead" format:@"fixture preference read failure"];
    return preferences;
}
static void check(BOOL okay, const char *name) {
    checks++;
    if (!okay) {
        failures++;
        fprintf(stderr, "ASSERTION_FAILED case=%s check=%s\n", caseName.UTF8String, name);
    }
}
static void closeTo(double value, double expected, const char *name) {
    check(isfinite(value) && fabs(value - expected) <= 1e-5 * fmax(1, fabs(expected)), name);
}
static void configure(float factor, BOOL enabled, BOOL whitelist, BOOL inList, BOOL springboard, BOOL disable) {
    preferences = @{@"duration": @(factor), @"isEnabled": @(enabled),
                    @"whitelistMode": @(whitelist), @"Enable-org.fixture": @(inList),
                    @"Disable-org.fixture": @(inList), @"disableSB": @(disable), @"BalancedPower": @NO};
    bundleID = @"org.fixture";
    isSpringBoard = springboard;
    isRestoring = NO;
    settingsChanged(NULL, NULL, NULL, NULL, NULL);
}
static void active(float factor) {
    // Exercise actual eligible setters, not the now-always-native App path.
    // Keep configure() neutral: the independent mode suite owns its snapshots.
    configure(factor, YES, YES, YES, YES, NO);
    RTScrollFixtureLowPower = NO;
    RTScrollFixtureThermal = NSProcessInfoThermalStateNominal;
    RT_SCROLL_REFRESH_STATE();
}
static CAPropertyAnimation *property(Class cls, NSString *path) {
    CAPropertyAnimation *value = [cls new]; value.keyPath = path; return value;
}
static void exercise(NSString *path, BOOL preserve, Class basicClass, Class springClass) {
    double f = durationMulti;
    CAPropertyAnimation *basic = property(basicClass, path);
    basic.duration = 3.25;
    closeTo(basic.duration, preserve ? 3.25 : 3.25 * f,
            preserve ? "basic-duration-native" : "basic-duration-scaled");
    check(basic.durationWrites == 1, "basic-original-once");
    CASpringAnimation *spring = (id)property(springClass, path);
    spring.damping = 17.25; spring.stiffness = 121.5; spring.velocity = -2.75; spring.duration = 3.25;
    closeTo(spring.damping, preserve ? 17.25 : 17.25 / f,
            preserve ? "spring-damping-native" : "spring-damping-scaled");
    // The original multiplies FLOAT durationMulti operands before promotion.
    closeTo(spring.stiffness, preserve ? 121.5 : 121.5 / (durationMulti * durationMulti),
            preserve ? "spring-stiffness-native" : "spring-stiffness-scaled");
    closeTo(spring.velocity, preserve ? -2.75 : -2.75 / f,
            preserve ? "spring-velocity-native" : "spring-velocity-scaled");
    closeTo(spring.duration, preserve ? 3.25 : 3.25 * f,
            preserve ? "spring-duration-native" : "spring-duration-scaled-once");
    check(spring.durationWrites == 1 && spring.springDurationWrites == 1, "spring-original-chain-once");
    check(spring.dampingWrites == 1 && spring.stiffnessWrites == 1 && spring.velocityWrites == 1,
          "spring-raw-setters-once");
    BOOL basicHasRecord = [basic respondsToSelector:@selector(fcuOriginalDuration)];
    BOOL springHasRecord = [spring respondsToSelector:@selector(fcuOriginalDuration)];
    check(RTScrollExpectHooks ? (basicHasRecord && (preserve ? basic.fcuOriginalDuration == nil :
          basic.fcuOriginalDuration.doubleValue == 3.25)) : !basicHasRecord, "basic-duration-record");
    check(RTScrollExpectHooks ? (springHasRecord && (preserve ? spring.fcuOriginalDuration == nil :
          spring.fcuOriginalDuration.doubleValue == 3.25)) : !springHasRecord, "spring-duration-record");
}
static void protectedPath(NSString *path) {
    const float factors[] = {0.1f, 0.4f, 1.0f, 2.0f};
    for (unsigned i = 0; i < 4; i++) {
        active(factors[i]); exercise(path, YES, [CABasicAnimation class], [CASpringAnimation class]);
    }
}
static void unrelated(void) {
    const float factors[] = {0.1f, 0.4f, 1.0f, 2.0f};
    for (unsigned i = 0; i < 4; i++) {
        active(factors[i]);
        for (NSString *path in @[@"opacity", @"transform", @"position"])
            exercise(path, factors[i] == 1.0f, [CABasicAnimation class], [CASpringAnimation class]);
    }
}
static void conservative(void) {
    active(0.4f);
    // Exact spelling only: neither prefix/fuzzy matches nor unknown paths exempt.
    for (id path in @[[NSNull null], @"", @"Bounds", @"bounds.size", @"bounds.origin.z",
                      @"bounds.origin.x.extra", @"prefix.bounds", @"unknown"]) {
        exercise(path == [NSNull null] ? nil : path, NO, [CABasicAnimation class], [CASpringAnimation class]);
    }
    CAAnimation *nonproperty = [CAAnimation new]; nonproperty.duration = 3.25;
    closeTo(nonproperty.duration, 3.25 * durationMulti, "nonproperty-duration-scaled");
    CALayer *nilLayer = [CALayer new]; [nilLayer addAnimation:nil forKey:nil];
    check(nilLayer.addCalls == 1, "nil-animation-forwarded-once");
    check(!nilLayer.lastAnimation && !nilLayer.lastKey, "nil-animation-arguments-unchanged");
    check(!isRestoring, "nil-animation-no-restore");
    for (NSString *path in @[@"bounds", @"bounds.origin", @"bounds.origin.x", @"bounds.origin.y"])
        exercise(path, YES, [RTScrollFixture_BasicSubclass class], [RTScrollFixture_SpringSubclass class]);
    exercise(@"opacity", NO, [RTScrollFixture_BasicSubclass class], [RTScrollFixture_SpringSubclass class]);
}
static void bypass(NSString *mode) {
    active(0.4f); // Prove the other gates permit scaling before isolating one.
    if ([mode isEqualToString:@"disabled"]) configure(0.4f, NO, YES, YES, YES, NO);
    else if ([mode isEqualToString:@"unlisted"]) configure(0.4f, YES, YES, YES, YES, YES);
    else if ([mode isEqualToString:@"blacklisted"]) configure(0.4f, YES, NO, YES, NO, NO);
    else configure(0.4f, YES, YES, YES, YES, YES);
    check(!isEnabled || !listedApps, "settings-bypass-state");
    // Record checks below belong to active scaling only; bypass must not record.
    CABasicAnimation *basic = (id)property([CABasicAnimation class], @"opacity");
    basic.duration = 3.25;
    closeTo(basic.duration, 3.25, "bypass-basic-native");
    CASpringAnimation *spring = (id)property([CASpringAnimation class], @"transform");
    spring.damping = 17.25; spring.stiffness = 121.5; spring.velocity = -2.75; spring.duration = 3.25;
    closeTo(spring.damping, 17.25, "bypass-damping-native");
    closeTo(spring.stiffness, 121.5, "bypass-stiffness-native");
    closeTo(spring.velocity, -2.75, "bypass-velocity-native");
    closeTo(spring.duration, 3.25, "bypass-spring-native");
    check(!basic.fcuOriginalDuration && !spring.fcuOriginalDuration, "bypass-no-record");
}
static void repeating(void) {
    active(0.4f);
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]]) {
        CAPropertyAnimation *animation = property(cls, @"opacity");
        animation.duration = 3.25; animation.repeatCount = 4;
        CALayer *layer = [CALayer new]; [layer addAnimation:animation forKey:@"loop"];
        closeTo(animation.duration, 3.25, "repeat-native-duration");
        check(layer.addCalls == 1 && layer.lastAnimation == animation && [layer.lastKey isEqualToString:@"loop"],
              "repeat-original-forwarding");
        check(animation.durationWrites == 2 && !animation.fcuOriginalDuration, "repeat-record-consumed");
        check(!isRestoring, "repeat-tls-restored");
        [layer addAnimation:animation forKey:@"again"];
        check(animation.durationWrites == 2 && layer.addCalls == 2, "repeat-not-restored-twice");
    }
    CABasicAnimation *once = (id)property([CABasicAnimation class], @"opacity");
    once.duration = 3.25; [[CALayer new] addAnimation:once forKey:nil];
    closeTo(once.duration, 3.25 * durationMulti, "nonrepeat-still-scaled");
    CABasicAnimation *scroll = (id)property([CABasicAnimation class], @"bounds");
    scroll.duration = 3.25; scroll.repeatCount = 2;
    [[CALayer new] addAnimation:scroll forKey:@"scroll"];
    closeTo(scroll.duration, 3.25, "repeat-scroll-native");
    check(scroll.durationWrites == 1, "repeat-scroll-no-record-restore");
}
static void exceptionRestore(void) {
    active(0.4f);
    CABasicAnimation *animation = (id)property([CABasicAnimation class], @"opacity");
    animation.duration = 3.25; animation.repeatCount = 2; animation.throwOnNextDuration = YES;
    CALayer *layer = [CALayer new]; BOOL caught = NO;
    @try { [layer addAnimation:animation forKey:@"throws"]; }
    @catch (NSException *exception) { caught = [exception.name isEqualToString:@"RTScrollExpected"]; }
    check(caught && layer.addCalls == 0, "expected-original-exception-propagates");
    check(!animation.fcuOriginalDuration, "exception-record-consumed");
    CABasicAnimation *after = (id)property([CABasicAnimation class], @"opacity"); after.duration = 3.25;
    closeTo(after.duration, 3.25 * durationMulti, "after-exception-duration-scaled");
    check(!isRestoring, "exception-tls-restored");
}
static void nestedRestore(void) {
    active(0.4f);
    CABasicAnimation *outer = (id)property([CABasicAnimation class], @"opacity");
    CABasicAnimation *inner = (id)property([CABasicAnimation class], @"transform");
    outer.duration = inner.duration = 3.25; outer.repeatCount = inner.repeatCount = 2;
    outer.duringDuration = ^{
        [[CALayer new] addAnimation:inner forKey:@"inner"];
        check(isRestoring, "nested-previous-tls-preserved");
        CASpringAnimation *probe = (id)property([CASpringAnimation class], @"opacity"); probe.damping = 17.25;
        closeTo(probe.damping, 17.25, "nested-restoring-damping-native");
    };
    [[CALayer new] addAnimation:outer forKey:@"outer"];
    closeTo(outer.duration, 3.25, "outer-duration-native");
    closeTo(inner.duration, 3.25, "inner-duration-native");
    check(!isRestoring, "nested-outer-tls-restored");
}
struct ThreadResult { BOOL freshTLS; double duration; };
static void *threadProbe(void *context) {
    @autoreleasepool {
        struct ThreadResult *result = context; result->freshTLS = !isRestoring;
        CABasicAnimation *animation = (id)property([CABasicAnimation class], @"opacity");
        animation.duration = 3.25; result->duration = animation.duration;
    }
    return NULL;
}
static void tlsIsolation(void) {
    active(0.4f); isRestoring = YES;
    struct ThreadResult result = {NO, 0}; pthread_t thread;
    int created = pthread_create(&thread, NULL, threadProbe, &result);
    check(created == 0, "thread-created");
    if (created == 0) {
        check(pthread_join(thread, NULL) == 0, "thread-joined");
        check(result.freshTLS, "other-thread-fresh-tls");
        closeTo(result.duration, 3.25 * durationMulti, "other-thread-duration-scaled");
    }
    check(isRestoring, "parent-thread-tls-unchanged"); isRestoring = NO;
}
static void lateKeypath(void) {
    active(0.4f);
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]]) {
        CAPropertyAnimation *animation = [cls new]; animation.duration = 3.25;
        animation.keyPath = @"bounds.origin";
        closeTo(animation.duration, 3.25 * durationMulti, "late-keypath-recorded-scaled");
        [[CALayer new] addAnimation:animation forKey:@"late-scroll"];
        closeTo(animation.duration, 3.25, "late-keypath-restored-at-commit");
        check(!animation.fcuOriginalDuration && animation.durationWrites == 2,
              "protected-new-write-no-stale-restore");
    }
}
static void springSettling(void) {
    active(0.4f);
    for (Class cls in @[[CASpringAnimation class], [RTScrollFixture_SpringSubclass class]]) {
        CASpringAnimation *animation = [cls new];
        animation.stiffness = 100.0;
        closeTo(animation.stiffness, 100.0 / (durationMulti * durationMulti),
                "settling-stiffness-scaled");
        double settled = animation.settlingDuration;
        animation.duration = settled;
        closeTo(animation.duration, settled, "settling-derived-not-double-scaled");
        check(animation.durationWrites == 1, "settling-derived-write-once");
        closeTo(animation.fcuOriginalDuration.doubleValue, settled / durationMulti,
                "settling-derived-native-original");
        animation.repeatCount = 2;
        [[CALayer new] addAnimation:animation forKey:@"settling-repeat"];
        closeTo(animation.duration, settled / durationMulti, "settling-derived-repeat-native");
        check(!animation.fcuOriginalDuration && animation.durationWrites == 2 && !isRestoring,
              "settling-derived-repeat-consumed");
        CASpringAnimation *explicit = [cls new];
        explicit.stiffness = 100.0;
        explicit.duration = 1.0;
        closeTo(explicit.duration, durationMulti, "settling-explicit-still-scaled");
        closeTo(explicit.fcuOriginalDuration.doubleValue, 1.0, "settling-explicit-original");
    }
    CASpringAnimation *untouched = [RTScrollNativeSettlingAnimation new];
    double nativeDuration = untouched.settlingDuration;
    untouched.duration = nativeDuration;
    closeTo(untouched.duration, nativeDuration * durationMulti, "settling-unscaled-fallback-scaled");
    closeTo(untouched.fcuOriginalDuration.doubleValue, nativeDuration, "settling-unscaled-original");
}
static void runCase(NSString *name) {
    caseName = name; cases++;
    if ([name isEqualToString:@"protected-bounds"]) protectedPath(@"bounds");
    else if ([name isEqualToString:@"protected-origin"]) protectedPath(@"bounds.origin");
    else if ([name isEqualToString:@"protected-x"]) protectedPath(@"bounds.origin.x");
    else if ([name isEqualToString:@"protected-y"]) protectedPath(@"bounds.origin.y");
    else if ([name isEqualToString:@"unrelated"]) unrelated();
    else if ([name isEqualToString:@"conservative"]) conservative();
    else if ([@[@"disabled", @"unlisted", @"blacklisted", @"springboard-disabled"] containsObject:name]) bypass(name);
    else if ([name isEqualToString:@"blacklist-allowed"]) {
        configure(0.4f, YES, NO, NO, NO, NO);
        // Keep legacy blacklist parsing, but .17 never scales ordinary Apps.
        check(isEnabled && listedApps, "blacklist-allowed-state");
        exercise(@"opacity", YES, [CABasicAnimation class], [CASpringAnimation class]);
    } else if ([name isEqualToString:@"repeating"]) repeating();
    else if ([name isEqualToString:@"restore-exception"]) exceptionRestore();
    else if ([name isEqualToString:@"nested-restore"]) nestedRestore();
    else if ([name isEqualToString:@"tls-isolation"]) tlsIsolation();
    else if ([name isEqualToString:@"late-keypath"]) lateKeypath();
    else if ([name isEqualToString:@"spring-settling"]) springSettling();
    else [NSException raise:@"RTScrollUnknownCase" format:@"%@", name];
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        @try {
            // Replace only the preference read in this isolated process. No disk
            // preferences, notification posts, installed donor or device writes.
            Method reader = class_getClassMethod([NSDictionary class], @selector(dictionaryWithContentsOfFile:));
            if (!reader) [NSException raise:@"RTScrollMissingReader" format:@"Foundation reader missing"];
            method_setImplementation(reader, (IMP)readPreferences);
            preferences = @{@"BalancedPower": @NO}; RTScrollFixtureEnterApp = YES;
            RT_SCROLL_INSTALL();
            NSArray<NSString *> *normalCases = @[
                @"protected-bounds", @"protected-origin", @"protected-x", @"protected-y",
                @"unrelated", @"conservative", @"disabled", @"unlisted", @"blacklisted",
                @"springboard-disabled", @"blacklist-allowed", @"repeating", @"restore-exception",
                @"nested-restore", @"tls-isolation", @"late-keypath", @"spring-settling"
            ];
            if (argc == 3 && strcmp(argv[1], "--case") == 0) runCase([NSString stringWithUTF8String:argv[2]]);
            else if (argc == 1) for (NSString *name in normalCases) runCase(name);
            else [NSException raise:@"RTScrollUsage" format:@"expected optional --case NAME"];
            printf("RT_SCROLL_RESULT cases=%lu checks=%lu failures=%lu\n",
                   (unsigned long)cases, (unsigned long)checks, (unsigned long)failures);
            return failures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s: %s\n", exception.name.UTF8String, exception.reason.UTF8String);
            return 2;
        }
    }
}
