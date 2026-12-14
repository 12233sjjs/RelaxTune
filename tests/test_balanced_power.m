// The wrapper includes actual internal-Logos production output before this file.
// Reuse ALL real setter stubs/assertions; never copy the production hook bodies.
#define main RTBalancedLegacyMain
#include "test_scroll_compatibility.m"
#undef main
#include <sched.h>
@implementation RTManualModeNotificationCenter
- (id<NSObject>)addObserverForName:(NSNotificationName)name object:(id)object
    queue:(NSOperationQueue *)queue usingBlock:(void (^)(NSNotification *))block {
    if ([name isEqualToString:NSProcessInfoPowerStateDidChangeNotification]) RTModePowerSubscriptions++;
    if ([name isEqualToString:NSProcessInfoThermalStateDidChangeNotification]) RTModeThermalSubscriptions++;
    return [super addObserverForName:name object:object queue:queue usingBlock:block];
}
- (void)removeObserver:(id)observer {
    if (RTModeThermalSubscriptions > 0) RTModeThermalSubscriptions--;
    [super removeObserver:observer];
}
@end
static void powerEvent(BOOL low, NSProcessInfoThermalState thermal, NSString *name) {
    RTScrollFixtureLowPower = low; RTScrollFixtureThermal = thermal;
    [[NSNotificationCenter defaultCenter] postNotificationName:name object:nil];
}
static void balanced(BOOL value) {
    NSMutableDictionary *dict = [preferences mutableCopy];
    dict[@"BalancedPower"] = @(value); preferences = dict;
    RTScrollPostDarwin(@"com.12233sjjs.relaxtune.power");
}
static void setup(BOOL mode, BOOL desktop, BOOL enabled, BOOL whitelist, BOOL member, BOOL disabled) {
    configure(0.4f, enabled, whitelist, member, desktop, disabled);
    balanced(mode);
}
static void probe(BOOL allow) {
    exercise(@"opacity", !allow, [CABasicAnimation class], [CASpringAnimation class]);
    // Scroll policy is still exact even when balanced mode is off/desktop active.
    exercise(@"bounds.origin.y", YES, [CABasicAnimation class], [CASpringAnimation class]);
}
static void matrix(void) {
    for (unsigned mode = 0; mode < 2; mode++)
    for (unsigned desktop = 0; desktop < 2; desktop++)
    for (unsigned enabled = 0; enabled < 2; enabled++)
    for (unsigned whitelist = 0; whitelist < 2; whitelist++)
    for (unsigned member = 0; member < 2; member++)
    for (unsigned disabled = 0; disabled < 2; disabled++)
    for (unsigned low = 0; low < 2; low++)
    for (unsigned thermal = 0; thermal < 4; thermal++) {
        setup(mode, desktop, enabled, whitelist, member, disabled);
        powerEvent(low, (NSProcessInfoThermalState)thermal, NSProcessInfoPowerStateDidChangeNotification);
        powerEvent(low, (NSProcessInfoThermalState)thermal, NSProcessInfoThermalStateDidChangeNotification);
        BOOL original = enabled && (desktop ? !disabled : (whitelist ? member : !member));
        BOOL allow = original && !mode && desktop && thermal < NSProcessInfoThermalStateSerious;
        probe(allow);
    }
}
static void notifications(void) {
    setup(NO, YES, YES, YES, YES, NO);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification);
    probe(YES);
    NSUInteger p = RTScrollFixturePowerReads, t = RTScrollFixtureThermalReads;
    powerEvent(YES, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification);
    check(p == RTScrollFixturePowerReads && t == RTScrollFixtureThermalReads, "lpm-notification-does-not-refresh-cache"); probe(YES);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification);
    check(p == RTScrollFixturePowerReads && t == RTScrollFixtureThermalReads, "lpm-off-does-not-refresh-cache"); probe(YES);
    powerEvent(NO, NSProcessInfoThermalStateSerious, NSProcessInfoThermalStateDidChangeNotification);
    check(RTScrollFixtureThermalReads > t, "thermal-notification-refreshes-cache"); probe(NO);
    powerEvent(NO, NSProcessInfoThermalStateCritical, NSProcessInfoThermalStateDidChangeNotification); probe(NO);
    powerEvent(NO, NSProcessInfoThermalStateFair, NSProcessInfoThermalStateDidChangeNotification); probe(YES);
    powerEvent(YES, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification);
    check(RTScrollFixturePowerReads == p, "thermal-refresh-does-not-read-lpm"); probe(YES);
    t = RTScrollFixtureThermalReads;
    // Even a changed sensor value must not be sampled by a power notification.
    powerEvent(NO, NSProcessInfoThermalStateSerious, NSProcessInfoPowerStateDidChangeNotification);
    check(t == RTScrollFixtureThermalReads, "power-event-cannot-drive-thermal-cache"); probe(YES);
    powerEvent(NO, NSProcessInfoThermalStateSerious, NSProcessInfoThermalStateDidChangeNotification); probe(NO);
    balanced(YES);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification); probe(NO);
    t = RTScrollFixtureThermalReads;
    powerEvent(YES, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification);
    check(p == RTScrollFixturePowerReads && t == RTScrollFixtureThermalReads, "saving-lpm-does-not-refresh-cache"); probe(NO);
    balanced(NO); probe(YES);
}
static void preferenceToggle(void) {
    setup(NO, YES, YES, NO, NO, NO);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification);
    NSMutableDictionary *saved = [preferences mutableCopy];
    saved[@"duration"] = @0.25; saved[@"unrelated"] = @[@"preserve", @17];
    preferences = [saved copy]; RTScrollPostDarwin(@Notify_Preferences);
    for (id value in @[NSNull.null, @NO, @YES, @0, @1, @2, @(-1), @(NAN), @"true", @[], @{}]) {
        NSMutableDictionary *expected = [saved mutableCopy];
        if (value == NSNull.null) [expected removeObjectForKey:@"BalancedPower"];
        else expected[@"BalancedPower"] = value;
        preferences = [expected copy]; RTScrollPostDarwin(@"com.12233sjjs.relaxtune.power");
        BOOL saving = [value isKindOfClass:NSNumber.class] && [value boolValue];
        check(RTFCUReadConfig().saving == saving, "saved-bool-or-segment-number-keeps-meaning");
        probe(!saving);
        check([preferences isEqualToDictionary:expected], "toggle-does-not-rewrite-fcu-preferences");
        closeTo(durationMulti, 0.65, "effective-duration-lower-bound");
        closeTo([preferences[@"duration"] doubleValue], 0.25, "saved-duration-preserved");
    }
    // The original independent FCU notification still hot-loads its preferences.
    NSMutableDictionary *dict = [saved mutableCopy]; dict[@"isEnabled"] = @NO;
    preferences = dict; RTScrollPostDarwin(@Notify_Preferences); probe(NO);
    dict = [saved mutableCopy]; dict[@"disableSB"] = @YES;
    preferences = dict; RTScrollPostDarwin(@Notify_Preferences); probe(NO);
    preferences = [saved copy]; RTScrollPostDarwin(@Notify_Preferences); probe(YES);
    powerEvent(YES, NSProcessInfoThermalStateCritical, NSProcessInfoThermalStateDidChangeNotification);
    balanced(YES); probe(NO); balanced(NO); probe(NO);
    powerEvent(YES, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification); probe(YES);
    setup(NO, NO, YES, YES, YES, NO); probe(NO);
    balanced(YES); probe(NO);
}
static void noQueries(void) {
    setup(NO, YES, YES, YES, YES, NO);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification);
    NSUInteger p = RTScrollFixturePowerReads, t = RTScrollFixtureThermalReads;
    // State changes WITHOUT notifications must not be read by the hot setters.
    RTScrollFixtureLowPower = YES; RTScrollFixtureThermal = NSProcessInfoThermalStateCritical;
    for (unsigned i = 0; i < 32; i++) probe(YES);
    check(p == RTScrollFixturePowerReads && t == RTScrollFixtureThermalReads, "no-per-setter-os-queries");
    balanced(YES); probe(NO); balanced(NO); probe(YES);
    check(p == RTScrollFixturePowerReads && t == RTScrollFixtureThermalReads, "mode-hot-toggle-uses-cached-thermal-state");
}
static void stale(void) {
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]])
    for (NSString *path in @[@"opacity", @"bounds"])
    for (unsigned suppression = 0; suppression < 5; suppression++) {
        setup(NO, YES, YES, YES, YES, NO);
        powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification);
        CAPropertyAnimation *animation = property(cls, @"opacity");
        animation.duration = 3.25;
        check(animation.fcuOriginalDuration != nil, "stale-record-created");
        if (suppression == 0) setup(NO, NO, YES, YES, YES, NO);
        if (suppression == 1) balanced(YES);
        if (suppression == 2)
            powerEvent(NO, NSProcessInfoThermalStateSerious, NSProcessInfoThermalStateDidChangeNotification);
        if (suppression == 3) setup(NO, YES, NO, YES, YES, NO);
        if (suppression == 4) setup(NO, YES, YES, YES, YES, YES);
        animation.keyPath = path; animation.duration = 5.5; animation.repeatCount = 2;
        check(animation.fcuOriginalDuration == nil, "suppressed-new-write-clears-stale-record");
        CALayer *layer = [CALayer new]; [layer addAnimation:animation forKey:@"suppressed-loop"];
        closeTo(animation.duration, 5.5, "suppressed-repeat-keeps-new-native-duration");
        check(layer.addCalls == 1 && layer.lastAnimation == animation, "suppressed-repeat-forwarded-once");
        check(animation.durationWrites == 2, "suppressed-repeat-no-stale-restore-write");
    }
}
// Only the writer touches the mock preferences. A reader must never see
// a saving multiplier with the opposite mode or an independently torn flag.
static atomic_bool RTProbeReady, RTProbeGo;
static unsigned RTInconsistent, RTIterations;
static void *snapshotWorker(void *arg) {
    @autoreleasepool {
        atomic_store(&RTProbeReady, true);
        while (!atomic_load(&RTProbeGo)) sched_yield();
        for (unsigned i = 0; i < 20000; i++) {
            RTFCUConfig sample = RTFCUReadConfig();
            if (!(sample.listed && sample.enabled &&
                sample.multiplier == (sample.saving ? 1.25f : 0.75f))) RTInconsistent++;
            RTIterations++;
            if (i % 16 == 0) sched_yield();
        }
    }
    return NULL;
}
static void snapshotRace(void) {
    NSDictionary *a = @{@"BalancedPower": @NO, @"duration": @0.75};
    NSDictionary *b = @{@"BalancedPower": @YES, @"duration": @1.25};
    preferences = a; settingsChanged(NULL, NULL, NULL, NULL, NULL);
    pthread_t t; int code = pthread_create(&t, NULL, snapshotWorker, NULL);
    check(code == 0, "snapshot-thread-start");
    if (code) return;
    while (!atomic_load(&RTProbeReady)) sched_yield();
    atomic_store(&RTProbeGo, true);
    for (unsigned i = 0; i < 2000; i++) {
        preferences = i % 2 ? a : b;
        settingsChanged(NULL, NULL, NULL, NULL, NULL);
    }
    check(pthread_join(t, NULL) == 0, "snapshot-thread-finished");
    check(RTIterations == 20000 && !RTInconsistent, "coherent-mode-and-duration");
    CASpringAnimation *spring = (id)property([CASpringAnimation class], @"opacity");
    CABasicAnimation *other = (id)property([CABasicAnimation class], @"opacity");
    spring.duringDuration = ^{ other.duration = 4; };
    spring.duration = 4;
    check(spring.duration == 3 && other.duration == 3, "reentrant-unrelated-animation");
    BOOL caught = NO; spring.throwOnNextDuration = YES;
    @try { spring.duration = 5; }
    @catch (NSException *exception) { caught = [exception.name isEqualToString:@"RTScrollExpected"]; }
    check(caught && !RTFCUSpringForward, "exception-clears-spring-forward");
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        @try {
            if (argc != 3 || strcmp(argv[1], "--case")) return 2;
            caseName = [NSString stringWithUTF8String:argv[2]]; cases = 1;
            RTScrollFixtureBundleID = [caseName isEqualToString:@"startup-app"] ? @"org.fixture" : @"com.apple.springboard";
            if ([caseName containsString:@"widget"]) RTScrollFixtureBundleID = @"com.apple.chrono.WidgetRenderer.extension";
            if ([caseName containsString:@"lpm"]) RTScrollFixtureLowPower = YES;
            if ([caseName containsString:@"serious"]) RTScrollFixtureThermal = NSProcessInfoThermalStateSerious;
            if ([caseName containsString:@"critical"]) RTScrollFixtureThermal = NSProcessInfoThermalStateCritical;
            if ([caseName containsString:@"fair"]) RTScrollFixtureThermal = NSProcessInfoThermalStateFair;
            Method reader = class_getClassMethod([NSDictionary class], @selector(dictionaryWithContentsOfFile:));
            if (!reader) return 2;
            method_setImplementation(reader, (IMP)readPreferences);
            NSMutableDictionary *initial = [@{@"duration": @0.4, @"isEnabled": @YES, @"Enable-org.fixture": @YES} mutableCopy];
            if ([caseName isEqualToString:@"startup-saved-true"]) initial[@"BalancedPower"] = @YES;
            if ([caseName isEqualToString:@"startup-saved-false"]) initial[@"BalancedPower"] = @NO;
            if ([caseName isEqualToString:@"startup-invalid"]) initial[@"BalancedPower"] = @"invalid";
            preferences = initial;
            check(!RTFCUReadConfig().saving, "normal-static-default");
            check(atomic_load(&RTFCUPowerConstrained), "conservative-thermal-static-default");
            RTScrollFixtureEnterApp = YES;
            RT_SCROLL_INSTALL();
            BOOL observingDesktop = ![RTScrollFixtureBundleID isEqualToString:@"org.fixture"] && RTFCUConfigWantsTiming(RTFCUReadConfig());
            RTScrollExpectHooks = observingDesktop && ![caseName isEqualToString:@"startup-saved-true"] &&
                RTScrollFixtureThermal < NSProcessInfoThermalStateSerious;
            check(RTScrollFixturePowerReads == 0, "no-startup-lpm-read");
            check(observingDesktop ? (RTScrollThermalReadsAtRegistration > 0 &&
                  RTScrollFixtureThermalReads > RTScrollThermalReadsAtRegistration) :
                  (RTScrollFixtureThermalReads == 0),
                  "thermal-read-before-registration-and-snapshot-after");
            check(RTModePowerSubscriptions == 0, "never-observes-lpm");
            check(RTModeThermalSubscriptions == (observingDesktop ? 1u : 0u) &&
                  (RTFCUThermalObserver != nil) == observingDesktop, "only-desktop-observes-thermal");
            BOOL saving = [caseName isEqualToString:@"startup-saved-true"];
            check(RTFCUReadConfig().saving == saving, "missing-invalid-default-normal-and-saved-bool-preserved");
            if ([caseName hasPrefix:@"startup-"]) {
                check(isSpringBoard == ![RTScrollFixtureBundleID isEqualToString:@"org.fixture"], "actual-constructor-process-classification");
                probe(!saving && observingDesktop && RTScrollFixtureThermal < NSProcessInfoThermalStateSerious);
            } else if ([caseName isEqualToString:@"matrix"]) matrix();
            else if ([caseName isEqualToString:@"notifications"]) notifications();
            else if ([caseName isEqualToString:@"preferences"]) preferenceToggle();
            else if ([caseName isEqualToString:@"no-queries"]) noQueries();
            else if ([caseName isEqualToString:@"stale"]) stale();
            else if ([caseName isEqualToString:@"snapshot"]) snapshotRace();
            else return 2;
            check(RTModePreferenceWrites == 0, "fcu-never-writes-preferences");
            printf("RT_BALANCED_RESULT cases=%lu checks=%lu failures=%lu\n", (unsigned long)cases,
                   (unsigned long)checks, (unsigned long)failures);
            return failures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s: %s\n", exception.name.UTF8String, exception.reason.UTF8String);
            return 2;
        }
    }
}
