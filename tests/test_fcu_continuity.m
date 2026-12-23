// Actual production Logos hooks, shared Foundation mocks; no UIKit rendering proof.
#define main RTScrollExistingMain
#include "test_scroll_compatibility.m"
#undef main

// The older fixture exposes only the private velocity selector. Add the public
// API as a runtime category, with an independently observable original setter.
@interface CASpringAnimation (RTContinuityFixture)
@property(nonatomic) CGFloat initialVelocity;
@end
static char initialValueKey, initialWritesKey, initialThrowKey, initialCallbackKey;
static int velocityAliasMode; // 0 separate originals, 1 public->legacy, 2 legacy->public
static void (*nativeLegacyVelocity)(id, SEL, CGFloat);
static NSUInteger initialWrites(id object) {
    return [objc_getAssociatedObject(object, &initialWritesKey) unsignedIntegerValue];
}
static void rawLegacyVelocity(id object, SEL selector, CGFloat value) {
    if (velocityAliasMode == 2) [(CASpringAnimation *)object setInitialVelocity:value];
    else nativeLegacyVelocity(object, selector, value);
}
@implementation CASpringAnimation (RTContinuityFixture)
- (CGFloat)initialVelocity {
    if (velocityAliasMode == 1) return self.velocity;
    return [objc_getAssociatedObject(self, &initialValueKey) doubleValue];
}
- (void)setInitialVelocity:(CGFloat)value {
    objc_setAssociatedObject(self, &initialWritesKey, @(initialWrites(self) + 1), OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    if ([objc_getAssociatedObject(self, &initialThrowKey) boolValue]) {
        objc_setAssociatedObject(self, &initialThrowKey, nil, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
        [NSException raise:@"RTContinuityExpected" format:@"raw initial velocity exception"];
    }
    void (^callback)(void) = objc_getAssociatedObject(self, &initialCallbackKey);
    objc_setAssociatedObject(self, &initialCallbackKey, nil, OBJC_ASSOCIATION_COPY_NONATOMIC);
    if (callback) callback();
    if (velocityAliasMode == 1) self.velocity = value;
    else objc_setAssociatedObject(self, &initialValueKey, @(value), OBJC_ASSOCIATION_RETAIN_NONATOMIC);
}
@end

static CASpringAnimation *springFor(NSString *path) {
    return (id)property(CASpringAnimation.class, path);
}
static NSUInteger liteReads;
@interface RTLiteProbe : CASpringAnimation @end
@implementation RTLiteProbe
- (NSString *)keyPath { liteReads++; return [super keyPath]; }
@end
static void velocityPublic(void) {
    active(0.65f);
    RTLiteProbe *probe = (id)property(RTLiteProbe.class, @"transform");
    liteReads = 0;
    probe.initialVelocity = -0.0; probe.velocity = 0.0;
    probe.damping = 0.0; probe.stiffness = -0.0;
    check(liteReads == 0, "zero-no-key-path-reads");
    check(signbit(probe.initialVelocity) && signbit(probe.stiffness), "signed-zero-forwarded");
    probe.initialVelocity = 1; probe.velocity = 2; probe.damping = 3; probe.stiffness = 4;
    check(liteReads == 4, "nonzero-rechecks-mutable-path");
    velocityAliasMode = 0;
    for (NSNumber *factor in @[@0.1f, @0.65f, @1.0f, @2.0f, @20.0f]) {
        active(factor.floatValue);
        for (NSNumber *value in @[@-3.25, @0.0, @4.75]) {
            CASpringAnimation *spring = springFor(@"transform");
            spring.initialVelocity = value.doubleValue;
            closeTo(spring.initialVelocity, value.doubleValue / durationMulti, "public-initial-velocity-scaled");
            check(initialWrites(spring) == 1, "public-original-once");
        }
    }
    check(RTFCUVelocityForward == NULL, "public-forward-state-cleared");
}
static void velocityBypass(void) {
    velocityAliasMode = 0; active(0.4f);
    for (NSString *path in @[@"bounds", @"bounds.origin", @"bounds.origin.x", @"bounds.origin.y"]) {
        CASpringAnimation *spring = springFor(path); spring.initialVelocity = 5.5;
        closeTo(spring.initialVelocity, 5.5, "public-scroll-native");
    }
    CASpringAnimation *spring = springFor(@"transform");
    configure(0.4f, NO, YES, YES, YES, NO); spring.initialVelocity = 5.5;
    closeTo(spring.initialVelocity, 5.5, "public-disabled-native");
    configure(0.4f, YES, YES, YES, YES, YES); spring.initialVelocity = 5.5;
    closeTo(spring.initialVelocity, 5.5, "public-unlisted-native");
    active(0.4f); isRestoring = YES; spring.initialVelocity = 5.5; isRestoring = NO;
    closeTo(spring.initialVelocity, 5.5, "public-restoring-native");
    RTScrollFixtureThermal = NSProcessInfoThermalStateSerious; RT_SCROLL_REFRESH_STATE();
    spring.initialVelocity = 5.5;
    closeTo(spring.initialVelocity, 5.5, "public-serious-native");
    active(0.4f);
    NSMutableDictionary *saving = [preferences mutableCopy]; saving[@"BalancedPower"] = @YES;
    preferences = saving; settingsChanged(NULL, NULL, NULL, NULL, NULL); spring.initialVelocity = 5.5;
    closeTo(spring.initialVelocity, 5.5, "public-saving-native");
    active(0.4f); check(RTFCUVelocityForward == NULL, "bypass-forward-state-cleared");
}
static void velocityAlias(BOOL publicFirst) {
    active(0.4f); velocityAliasMode = publicFirst ? 1 : 2;
    CASpringAnimation *spring = springFor(@"transform");
    if (publicFirst) spring.initialVelocity = 5.5; else spring.velocity = 5.5;
    closeTo(spring.initialVelocity, 5.5 / durationMulti,
            publicFirst ? "public-to-private-scaled-once" : "private-to-public-scaled-once");
    check(initialWrites(spring) == 1, "alias-public-original-once");
    if (publicFirst) check(spring.velocityWrites == 1, "alias-private-original-once");
    check(RTFCUVelocityForward == NULL, "alias-forward-state-cleared"); velocityAliasMode = 0;
}
static void velocityNested(void) {
    active(0.4f); velocityAliasMode = 0;
    CASpringAnimation *outer = springFor(@"transform"), *inner = springFor(@"opacity");
    objc_setAssociatedObject(outer, &initialCallbackKey, ^{
        inner.initialVelocity = -4.25;
        closeTo(inner.initialVelocity, -4.25 / durationMulti, "nested-other-object-scaled");
        check(RTFCUVelocityForward == (__bridge const void *)outer, "nested-restores-outer-object");
    }, OBJC_ASSOCIATION_COPY_NONATOMIC);
    outer.initialVelocity = 5.5;
    closeTo(outer.initialVelocity, 5.5 / durationMulti, "nested-outer-scaled");
    check(RTFCUVelocityForward == NULL, "nested-forward-state-cleared");
}
static void velocityException(void) {
    active(0.4f); velocityAliasMode = 0;
    CASpringAnimation *spring = springFor(@"transform");
    objc_setAssociatedObject(spring, &initialThrowKey, @YES, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    BOOL caught = NO;
    @try { spring.initialVelocity = 5.5; }
    @catch (NSException *exception) { caught = [exception.name isEqualToString:@"RTContinuityExpected"]; }
    check(caught, "initial-exception-propagates");
    check(RTFCUVelocityForward == NULL, "initial-exception-clears-forward");
    spring.initialVelocity = 5.5;
    closeTo(spring.initialVelocity, 5.5 / durationMulti, "after-initial-exception-scaled");
}
struct VelocityThreadResult { __unsafe_unretained CASpringAnimation *spring; BOOL fresh; double value; };
static void *velocityThreadProbe(void *context) {
    @autoreleasepool {
        struct VelocityThreadResult *result = context;
        result->fresh = RTFCUVelocityForward == NULL;
        result->spring.initialVelocity = -4.25; result->value = result->spring.initialVelocity;
    }
    return NULL;
}
static void velocityTLS(void) {
    active(0.4f); velocityAliasMode = 0; CASpringAnimation *spring = springFor(@"transform");
    RTFCUVelocityForward = (__bridge const void *)spring;
    struct VelocityThreadResult result = {spring, NO, 0}; pthread_t thread;
    int created = pthread_create(&thread, NULL, velocityThreadProbe, &result);
    check(created == 0, "velocity-thread-created");
    if (created == 0) {
        check(pthread_join(thread, NULL) == 0, "velocity-thread-joined");
        check(result.fresh, "velocity-other-thread-fresh");
        closeTo(result.value, -4.25 / durationMulti, "velocity-other-thread-scaled");
    }
    check(RTFCUVelocityForward == (__bridge const void *)spring, "velocity-parent-thread-unchanged");
    RTFCUVelocityForward = NULL;
}

static void continuityCase(NSString *name) {
    caseName = name; cases++;
    if ([name isEqualToString:@"public"]) velocityPublic();
    else if ([name isEqualToString:@"bypass"]) velocityBypass();
    else if ([name isEqualToString:@"public-to-private"]) velocityAlias(YES);
    else if ([name isEqualToString:@"private-to-public"]) velocityAlias(NO);
    else if ([name isEqualToString:@"nested"]) velocityNested();
    else if ([name isEqualToString:@"exception"]) velocityException();
    else if ([name isEqualToString:@"tls"]) velocityTLS();
    else [NSException raise:@"RTContinuityUnknownCase" format:@"%@", name];
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        @try {
            Method reader = class_getClassMethod(NSDictionary.class, @selector(dictionaryWithContentsOfFile:));
            method_setImplementation(reader, (IMP)readPreferences);
            Method legacy = class_getInstanceMethod(CASpringAnimation.class, @selector(setVelocity:));
            nativeLegacyVelocity = (void (*)(id, SEL, CGFloat))method_getImplementation(legacy);
            method_setImplementation(legacy, (IMP)rawLegacyVelocity);
            preferences = @{@"BalancedPower": @NO}; RTScrollFixtureEnterApp = YES;
            RT_SCROLL_INSTALL();
            NSArray *names = @[@"public", @"bypass", @"public-to-private", @"private-to-public",
                               @"nested", @"exception", @"tls"];
            if (argc == 3 && strcmp(argv[1], "--case") == 0)
                continuityCase([NSString stringWithUTF8String:argv[2]]);
            else if (argc == 1) for (NSString *name in names) continuityCase(name);
            else [NSException raise:@"RTContinuityUsage" format:@"expected optional --case NAME"];
            printf("RT_CONTINUITY_RESULT cases=%lu checks=%lu failures=%lu\n",
                   (unsigned long)cases, (unsigned long)checks, (unsigned long)failures);
            return failures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s: %s\n", exception.name.UTF8String, exception.reason.UTF8String);
            return 2;
        }
    }
}
