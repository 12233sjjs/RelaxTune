// Actual source files and internal-Logos modules are included before this fixture.
// Reuse only the explicit platform stubs/assertions from the lazy-network fixture.
#define main RTUnusedLazyLifecycleMain
#include "test_lazy_network.m"
#undef main

#ifdef RT_STARTUP_HAS_REFRESH
void RTStartupRefreshRateDidChange(void) { RTStartupRefreshNotifications++; }
#endif

static id RTStartupLegacy;
static id legacyValue(const char *name) {
    if (!strcmp(name, "false")) return @NO;
    if (!strcmp(name, "invalid")) return @"legacy-invalid";
    return @YES;
}
static unsigned startupReadsPerLoad(void) {
#ifdef RT_STARTUP_HAS_REFRESH
    return 15;
#else
    return 13;
#endif
}
static unsigned highRefreshReads(void) {
    return [RTLazyPreferenceReadKeys[@"HighRefresh"] unsignedIntValue];
}
static void setModeAndNotify(BOOL enabled, BOOL balanced, BOOL zombieReap) {
    NSMutableDictionary *saved = [RTLazyPreferences mutableCopy];
    saved[@"Enabled"] = @(enabled);
    saved[@"BalancedPower"] = @(balanced);
    saved[@"ZombieReap"] = @(zombieReap);
    RTLazyPreferences = [saved copy];
    unsigned syncs = RTLazySyncs, reads = RTLazyPreferenceReads;
    post(); drain();
    check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + startupReadsPerLoad(),
          "notification-mode-performs-one-real-settings-reload");
    check(atomic_load(&RTEnabled) == enabled && atomic_load(&RTBalancedPower) == balanced &&
          atomic_load(&RTZombieReap) == zombieReap, "notification-mode-publishes-current-settings");
    check([RTLazyPreferences[@"HighRefresh"] isEqual:RTStartupLegacy], "legacy-highrefresh-value-survives-notification");
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 9) return 2;
        const char *kind = argv[1], *order = argv[2];
        BOOL enabled = atoi(argv[3]), network = atoi(argv[4]), tcp = atoi(argv[5]);
        unsigned expectedLoads = (unsigned)atoi(argv[6]);
        BOOL mutateBetween = atoi(argv[7]);
        RTStartupLegacy = legacyValue(argv[8]);
        RTLazyCase = "startup"; RTLazyOrder = order;
        BOOL app = !strcmp(kind, "app"), springboard = !strcmp(kind, "springboard");
        RTLazyBundleID = springboard ? @"com.apple.springboard" : (app ? @"com.example.startup" : @"com.example.extension");
        RTLazyBundlePath = app || springboard ? @"/fixture/Example.app" : @"/fixture/Example.appex";
        RTLazyPreferences = @{ @"Enabled": @(enabled), @"Network": @(network), @"TCPNoDelay": @(tcp),
            @"HighRefresh": RTStartupLegacy, @"Audio": RTStartupLegacy, @"BalancedPower": @NO, @"ZombieReap": @YES };
        RTLazyMethods[0] = class_getClassMethod(RTLazySessionConfiguration.class, @selector(defaultSessionConfiguration));
        RTLazyMethods[1] = class_getClassMethod(RTLazySessionConfiguration.class, @selector(ephemeralSessionConfiguration));
        RTLazyOriginalIMPs[0] = currentIMP(0); RTLazyOriginalIMPs[1] = currentIMP(1);
        RTLazySocketEntry = &RTLazyOriginalSocket;
        @try {
            for (unsigned i = 0; order[i]; i++) {
                if (order[i] == 'T') RT_LAZY_TWEAK_CTOR();
#ifdef RT_STARTUP_HAS_REFRESH
                else if (order[i] == 'R') RT_STARTUP_REFRESH_CTOR();
#else
                else if (order[i] == 'R') abort();
#endif
                else abort();
                if (i == 0 && mutateBetween) setPreferences(!enabled, !network, !tcp);
            }
            unsigned loads = RTLazySyncs, reads = RTLazyPreferenceReads;
            unsigned expectedActualLoads = RT_STARTUP_BASELINE ?
                ((app || springboard) ? 2U : 1U) : ((app || springboard) ? 1U : 0U);
            check(loads == expectedLoads && loads == expectedActualLoads, "startup-exact-load-count");
            check(reads == loads * startupReadsPerLoad(), "startup-exact-preference-read-count");
            check([RTLazyPreferenceReadKeys[@"Audio"] unsignedIntValue] == (RT_STARTUP_BASELINE ? loads : 0U),
                  "audio-read-count-matches-version");
#ifdef RT_STARTUP_HAS_REFRESH
            check(highRefreshReads() == loads, "baseline-reads-legacy-highrefresh-once-per-settings-load");
#else
            check(highRefreshReads() == 0, "current-never-reads-legacy-highrefresh");
#endif
            check([RTLazyPreferences[@"HighRefresh"] isEqual:RTStartupLegacy], "legacy-highrefresh-value-unchanged-at-startup");
            BOOL expectedEnabled = enabled, expectedNetwork = network, expectedTCP = tcp;
            if (!RT_STARTUP_BASELINE && !app && !springboard) {
                // No remaining constructor is eligible in this process. Saved
                // values are deliberately unread: retain actual static defaults.
                expectedEnabled = YES; expectedNetwork = YES; expectedTCP = NO;
            } else if (mutateBetween && ((app || springboard) || (RT_STARTUP_BASELINE && !app && !springboard && order[0] == 'T'))) {
                expectedEnabled = !enabled; expectedNetwork = !network; expectedTCP = !tcp;
            }
            check(atomic_load(&RTEnabled) == expectedEnabled && atomic_load(&RTNetwork) == expectedNetwork &&
                  atomic_load(&RTTCPNoDelay) == expectedTCP, "latest-actual-constructor-settings-not-cached");
            BOOL highRefresh = [RTStartupLegacy isKindOfClass:NSNumber.class] ? [RTStartupLegacy boolValue] : YES;
            BOOL refreshEnabled = enabled;
            if (mutateBetween && RT_STARTUP_BASELINE && order[0] != 'R') refreshEnabled = !enabled;
            unsigned expectedDlopen = RT_STARTUP_BASELINE && refreshEnabled && highRefresh;
            check(RTStartupDlopenCalls == expectedDlopen, "provider-load-policy-matches-version-and-saved-values");
            check(RTLazyObserverCount == (unsigned)(app || springboard), "actual-main-observer-eligibility");
            check(RTLazyVisualCalls == (unsigned)(app || springboard), "remaining-visual-startup-request");
            check(RTLazyRespringRegistrations == (unsigned)springboard, "springboard-respring-registration-remains");
            if (!mutateBetween) installs(app && enabled && network, app && enabled && tcp, "startup-network-policy");
            if (springboard && enabled) check(RTLazyTimerCreates == 1 && RTZombieTimer != nil,
                "springboard-startup-keeps-enabled-zombie-timer");
            if (app) {
                unsigned readsBefore = RTLazyPreferenceReads, highReadsBefore = highRefreshReads();
                notify(YES, YES, YES);
                check(RTLazyPreferenceReads == readsBefore + startupReadsPerLoad(), "app-notification-one-complete-settings-reload");
#ifdef RT_STARTUP_HAS_REFRESH
                check(highRefreshReads() == highReadsBefore + 1, "baseline-notification-rereads-legacy-key");
#else
                check(highRefreshReads() == highReadsBefore, "current-notification-never-reads-legacy-key");
#endif
                check(RTLazyVisualCalls == 1, "app-notification-does-not-request-springboard-visuals");
                check([RTLazyPreferences[@"HighRefresh"] isEqual:RTStartupLegacy], "app-notification-preserves-legacy-value");
                check(RTStartupDlopenCalls == expectedDlopen, "provider-load-remains-startup-only");
                configurations(YES); sockets(YES); installs(1, 1, "app-notification-keeps-network-hooks");
                check(RTLazyLookups == 1, "app-notification-does-not-repeat-socket-resolution");
            } else if (springboard) {
                unsigned readsBefore = RTLazyPreferenceReads, highReadsBefore = highRefreshReads();
                notify(YES, YES, YES);
                check(RTLazyPreferenceReads == readsBefore + startupReadsPerLoad(), "springboard-notification-one-complete-settings-reload");
#ifdef RT_STARTUP_HAS_REFRESH
                check(highRefreshReads() == highReadsBefore + 1, "baseline-springboard-notification-rereads-legacy-key");
#else
                check(highRefreshReads() == highReadsBefore, "current-springboard-notification-never-reads-legacy-key");
#endif
                check(RTLazyVisualCalls == 2, "springboard-notification-requests-remaining-visual-install");
                check([RTLazyPreferences[@"HighRefresh"] isEqual:RTStartupLegacy], "springboard-notification-preserves-legacy-value");
                check(RTStartupDlopenCalls == expectedDlopen, "provider-load-remains-startup-only");
                unsigned cancels = RTLazyTimerCancels, creates = RTLazyTimerCreates;
                setModeAndNotify(YES, YES, YES);
                check(RTLazyVisualCalls == 3 && RTLazyTimerCancels == cancels + 1 && RTZombieTimer == nil,
                      "springboard-notification-cancels-zombie-timer-in-balanced-mode");
                setModeAndNotify(YES, NO, YES);
                check(RTLazyVisualCalls == 4 && RTLazyTimerCreates == creates + 1 && RTZombieTimer != nil,
                      "springboard-notification-restores-zombie-timer-in-normal-mode");
#ifdef RT_STARTUP_HAS_REFRESH
                check(RTStartupRefreshNotifications == 3, "baseline-refresh-callback-is-counted-but-not-reloaded");
#endif
                installs(0, 0, "springboard-does-not-install-app-network-hooks");
            } else {
                check(RTLazyObserverCount == 0 && RTLazyVisualCalls == 0 && RTLazyRespringRegistrations == 0,
                      "nonapp-has-no-main-startup-side-effects");
                check(RTLazyTimerCreates == 0 && RTLazyTimerCancels == 0, "nonapp-has-no-main-timer");
            }
            check([RTLazyPreferences[@"Audio"] isEqual:RTStartupLegacy], "legacy-audio-value-remains-opaque");
            check([RTLazyPreferenceReadKeys[@"Audio"] unsignedIntValue] == (RT_STARTUP_BASELINE ? RTLazySyncs : 0U),
                  "audio-never-read-by-current-startup-or-notifications");
            check(RTLazyPreferenceWrites == 0, "startup-and-notifications-never-write-preferences");
            check([RTLazyPreferences[@"HighRefresh"] isEqual:RTStartupLegacy], "legacy-value-remains-opaque-through-regression");
            printf("RT_STARTUP_SAMPLE loads=%u reads=%u highrefresh=%u dlopen=%u\n",
                loads, reads, highRefreshReads(), RTStartupDlopenCalls);
            printf("RT_STARTUP_RESULT checks=%u failures=%u\n", RTLazyChecks, RTLazyFailures);
            return RTLazyFailures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s\n", exception.description.UTF8String);
            return 3;
        }
    }
}
