// The wrapper includes actual internal-Logos production output before this file.
// Reuse ALL real setter stubs/assertions; never copy the production hook bodies.
#define main RTBalancedLegacyMain
#include "test_scroll_compatibility.m"
#undef main
static NSString *RTBalancedBundleID = @"org.fixture";
@implementation RTBalancedBundle
+ (instancetype)mainBundle { static id value; if (!value) value = [self new]; return value; }
+ (instancetype)bundleWithPath:(NSString *)path { (void)path; return [self mainBundle]; }
- (NSString *)bundleIdentifier { return RTBalancedBundleID; }
- (NSString *)bundlePath { return @"/Fixture.app"; }
@end
static void powerEvent(BOOL low, NSProcessInfoThermalState thermal, NSString *name) {
    RTScrollFixtureLowPower = low; RTScrollFixtureThermal = thermal;
    [[NSNotificationCenter defaultCenter] postNotificationName:name object:nil];
}
static void balanced(BOOL value) {
    NSMutableDictionary *dict = [preferences mutableCopy];
    dict[@"BalancedPower"] = @(value); preferences = dict;
    RTScrollPostDarwin(@"com.12233sjjs.relaxtune.changed");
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
        BOOL allow = original && (!mode || (desktop && !low && thermal < 2));
        probe(allow);
    }
}
static void notifications(void) {
    setup(YES, YES, YES, YES, YES, NO);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification);
    probe(YES);
    NSUInteger before = RTScrollFixturePowerReads;
    powerEvent(YES, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification);
    check(RTScrollFixturePowerReads > before, "power-notification-refreshes-cache"); probe(NO);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification); probe(YES);
    before = RTScrollFixtureThermalReads;
    powerEvent(NO, NSProcessInfoThermalStateSerious, NSProcessInfoThermalStateDidChangeNotification);
    check(RTScrollFixtureThermalReads > before, "thermal-notification-refreshes-cache"); probe(NO);
    powerEvent(NO, NSProcessInfoThermalStateCritical, NSProcessInfoThermalStateDidChangeNotification); probe(NO);
    powerEvent(NO, NSProcessInfoThermalStateFair, NSProcessInfoThermalStateDidChangeNotification); probe(YES);
    powerEvent(YES, NSProcessInfoThermalStateFair, NSProcessInfoPowerStateDidChangeNotification);
    powerEvent(YES, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification); probe(NO);
    // Neither notification alone may accidentally erase the other constraint.
    powerEvent(NO, NSProcessInfoThermalStateSerious, NSProcessInfoPowerStateDidChangeNotification); probe(NO);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoThermalStateDidChangeNotification); probe(YES);
}
static void preferenceToggle(void) {
    setup(YES, NO, YES, YES, YES, NO); probe(NO);
    NSDictionary *saved = [preferences copy];
    balanced(NO); probe(YES);
    NSMutableDictionary *expected = [saved mutableCopy]; expected[@"BalancedPower"] = @NO;
    check([preferences isEqualToDictionary:expected], "toggle-does-not-rewrite-fcu-preferences");
    balanced(YES); probe(NO);
    setup(YES, YES, YES, YES, YES, NO);
    powerEvent(YES, NSProcessInfoThermalStateCritical, NSProcessInfoPowerStateDidChangeNotification); probe(NO);
    balanced(NO); probe(YES); // mode-off restores legacy eligibility, not global enable.
    setup(NO, YES, NO, YES, YES, NO); probe(NO);
    setup(NO, YES, YES, YES, YES, YES); probe(NO);
}
static void noQueries(void) {
    setup(YES, YES, YES, YES, YES, NO);
    powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification);
    NSUInteger p = RTScrollFixturePowerReads, t = RTScrollFixtureThermalReads;
    // State changes WITHOUT notifications must not be read by the hot setters.
    RTScrollFixtureLowPower = YES; RTScrollFixtureThermal = NSProcessInfoThermalStateCritical;
    for (unsigned i = 0; i < 32; i++) probe(YES);
    check(p == RTScrollFixturePowerReads && t == RTScrollFixtureThermalReads, "no-per-setter-os-queries");
}
static void stale(void) {
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]])
    for (NSString *path in @[@"opacity", @"bounds"])
    for (unsigned suppression = 0; suppression < 3; suppression++) {
        BOOL desktop = suppression != 0;
        setup(NO, desktop, YES, YES, YES, NO);
        powerEvent(NO, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification);
        CAPropertyAnimation *animation = property(cls, @"opacity");
        animation.duration = 3.25;
        check(animation.fcuOriginalDuration != nil, "stale-record-created");
        balanced(YES);
        if (suppression == 1)
            powerEvent(YES, NSProcessInfoThermalStateNominal, NSProcessInfoPowerStateDidChangeNotification);
        if (suppression == 2)
            powerEvent(NO, NSProcessInfoThermalStateSerious, NSProcessInfoThermalStateDidChangeNotification);
        animation.keyPath = path; animation.duration = 5.5; animation.repeatCount = 2;
        check(animation.fcuOriginalDuration == nil, "suppressed-new-write-clears-stale-record");
        CALayer *layer = [CALayer new]; [layer addAnimation:animation forKey:@"suppressed-loop"];
        closeTo(animation.duration, 5.5, "suppressed-repeat-keeps-new-native-duration");
        check(layer.addCalls == 1 && layer.lastAnimation == animation, "suppressed-repeat-forwarded-once");
        check(animation.durationWrites == 2, "suppressed-repeat-no-stale-restore-write");
    }
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        @try {
            if (argc != 3 || strcmp(argv[1], "--case")) return 2;
            caseName = [NSString stringWithUTF8String:argv[2]]; cases = 1;
            if (![caseName hasPrefix:@"startup-"]) RTBalancedBundleID = @"com.apple.springboard";
            if ([caseName containsString:@"desktop"] || [caseName containsString:@"fair"] ||
                [caseName containsString:@"serious"] || [caseName containsString:@"lpm"])
                RTBalancedBundleID = @"com.apple.springboard";
            if ([caseName containsString:@"widget"]) RTBalancedBundleID = @"com.apple.chrono.WidgetRenderer.extension";
            if ([caseName containsString:@"lpm"]) RTScrollFixtureLowPower = YES;
            if ([caseName containsString:@"serious"]) RTScrollFixtureThermal = NSProcessInfoThermalStateSerious;
            if ([caseName containsString:@"fair"]) RTScrollFixtureThermal = NSProcessInfoThermalStateFair;
            Method reader = class_getClassMethod([NSDictionary class], @selector(dictionaryWithContentsOfFile:));
            if (!reader) return 2;
            method_setImplementation(reader, (IMP)readPreferences);
            preferences = @{@"duration": @0.4, @"isEnabled": @YES, @"Enable-org.fixture": @YES};
            check(atomic_load(&RTFCUBalancedPower), "conservative-balanced-static-default");
            check(atomic_load(&RTFCUPowerConstrained), "conservative-power-static-default");
            RTScrollFixtureEnterApp = YES;
            RT_SCROLL_INSTALL();
            BOOL observingDesktop = ![RTBalancedBundleID isEqualToString:@"org.fixture"];
            check(observingDesktop ? (RTScrollFixturePowerReads > 0 &&
                  RTScrollThermalReadsAtRegistration > 0 &&
                  RTScrollFixtureThermalReads > RTScrollThermalReadsAtRegistration) :
                  (RTScrollFixturePowerReads == 0 && RTScrollFixtureThermalReads == 0),
                  "thermal-read-before-registration-and-snapshot-after");
            check(observingDesktop ? (RTFCUPowerObserver != nil && RTFCUThermalObserver != nil) :
                  (RTFCUPowerObserver == nil && RTFCUThermalObserver == nil), "only-desktop-observes-power");
            check(atomic_load(&RTFCUBalancedPower), "missing-balanced-preference-defaults-on");
            if ([caseName hasPrefix:@"startup-"]) {
                BOOL desktop = ![RTBalancedBundleID isEqualToString:@"org.fixture"];
                check(isSpringBoard == desktop, "actual-constructor-process-classification");
                probe(desktop && !RTScrollFixtureLowPower && RTScrollFixtureThermal < NSProcessInfoThermalStateSerious);
            } else if ([caseName isEqualToString:@"matrix"]) matrix();
            else if ([caseName isEqualToString:@"notifications"]) notifications();
            else if ([caseName isEqualToString:@"preferences"]) preferenceToggle();
            else if ([caseName isEqualToString:@"no-queries"]) noQueries();
            else if ([caseName isEqualToString:@"stale"]) stale();
            else return 2;
            printf("RT_BALANCED_RESULT cases=%lu checks=%lu failures=%lu\n", (unsigned long)cases,
                   (unsigned long)checks, (unsigned long)failures);
            return failures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s: %s\n", exception.name.UTF8String, exception.reason.UTF8String);
            return 2;
        }
    }
}
