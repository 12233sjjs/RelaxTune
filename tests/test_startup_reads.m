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
static unsigned startupReadsPerLoad(BOOL springboard, BOOL enabled, BOOL reduceFade) {
#ifdef RT_STARTUP_HAS_REFRESH
    return 15;
#else
    if (!springboard) return enabled ? 3 : 1;
    return enabled && reduceFade ? 5 : 4;
#endif
}
static unsigned highRefreshReads(void) {
    return [RTLazyPreferenceReadKeys[@"HighRefresh"] unsignedIntValue];
}
static void setModeAndNotify(BOOL balanced) {
    NSMutableDictionary *saved = [RTLazyPreferences mutableCopy];
    saved[@"BalancedPower"] = @(balanced);
    RTLazyPreferences = [saved copy];
#ifdef RT_STARTUP_HAS_REFRESH
    // Frozen .20 has no typed observer: this is the original full broadcast.
    reloadOnce(YES, NO);
    check(atomic_load(&RTBalancedPower) == balanced && atomic_load(&RTEnabled) &&
          atomic_load(&RTZombieReap), "baseline-notification-publishes-mode");
#else
    unsigned syncs = RTLazySyncs, reads = RTLazyPreferenceReads, visuals = RTLazyVisualCalls;
    NSDictionary *before = [RTLazyPreferenceReadKeys copy];
    check(sendChannel(CFSTR("com.12233sjjs.relaxtune.power")) == 1, "mode-notification-is-routed");
    check(RTLazyPending.count == 1, "mode-notification-queues-once");
    drain();
    check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 1,
          "notification-mode-reads-only-mode-key");
    checkReadKeys(before, @[@"BalancedPower"], 1, "mode-read-excludes-desktop-and-master");
    check(atomic_load(&RTBalancedPower) == balanced && atomic_load(&RTEnabled) &&
          atomic_load(&RTZombieReap), "notification-mode-publishes-mode-only");
    check(RTLazyVisualCalls == visuals, "mode-update-does-not-reinstall-fade-hooks");
#endif
    check([RTLazyPreferences[@"HighRefresh"] isEqual:RTStartupLegacy], "legacy-highrefresh-value-survives-notification");
}
#ifndef RT_STARTUP_HAS_REFRESH
static NSArray *matchingBlacklist(void) {
    return @[@17, @"com.example.other", @"COM.EXAMPLE.Blocked"];
}
static void fadeReload(BOOL enabled, BOOL reduceFade, id list, BOOL excluded) {
    NSMutableDictionary *saved = [RTLazyPreferences mutableCopy];
    saved[@"Enabled"] = @(enabled);
    saved[@"ReduceHomeScreenFade"] = @(reduceFade);
    saved[@"AnimationExcludedApps"] = list; // nil removes the preference
    RTLazyPreferences = [saved copy];
    unsigned visuals = RTLazyVisualCalls;
    reloadOnce(enabled, reduceFade);
    check(atomic_load(&RTEnabled) == enabled && atomic_load(&RTReduceHomeScreenFade) == reduceFade,
          "fade-reload-publishes-both-switches");
    check(RTIsTargetExcluded(@"com.example.blocked") == excluded, "fade-reload-exclusion-validity");
    check([RTLazyPreferences isEqualToDictionary:saved], "fade-preserves-saved-blacklist");
    check(RTLazyVisualCalls == visuals + 1, "fade-reload-one-visual-request");
    check(!atomic_load(&RTNetwork) && atomic_load(&RTTCPNoDelay), "fade-keeps-app-state");
}
static void fadeTransitions(void) {
    NSArray *match = matchingBlacklist();
    fadeReload(YES, YES, match, YES);
    fadeReload(YES, NO, match, NO);
    fadeReload(YES, YES, match, YES);
    fadeReload(NO, YES, match, NO);
    fadeReload(YES, YES, @[@42, @"com.apple.springboard.other"], NO);
    fadeReload(YES, YES, match, YES);
    fadeReload(YES, YES, @"com.apple.springboard", NO);
    fadeReload(YES, YES, nil, NO);
}
static void springboardBurst(void) {
    unsigned syncs = RTLazySyncs, reads = RTLazyPreferenceReads, queued = RTLazyAsyncEnqueued;
    unsigned visuals = RTLazyVisualCalls, cancels = RTLazyTimerCancels;
    NSDictionary *before = [RTLazyPreferenceReadKeys copy];
    NSMutableDictionary *saved = [RTLazyPreferences mutableCopy];
    saved[@"Enabled"] = @NO;
    RTLazyPreferences = [saved copy]; post();
    saved[@"Enabled"] = @YES; saved[@"ReduceHomeScreenFade"] = @NO;
    RTLazyPreferences = [saved copy]; post();
    saved[@"ReduceHomeScreenFade"] = @YES; saved[@"BalancedPower"] = @YES;
    saved[@"AnimationExcludedApps"] = matchingBlacklist();
    RTLazyPreferences = [saved copy]; post();
    check(RTLazyPending.count == 1 && RTLazyAsyncEnqueued == queued + 1, "springboard-burst-one-block");
    check(RTLazySyncs == syncs && RTLazyPreferenceReads == reads && RTLazyVisualCalls == visuals &&
          RTLazyTimerCancels == cancels, "springboard-burst-deferred");
    drain();
    check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 5 && RTLazyAsyncDrained == queued + 1,
          "springboard-burst-one-reload");
    checkReadKeys(before, expectedReadKeys(YES, YES, YES), 1, "springboard-burst-exact-keys");
    check(atomic_load(&RTEnabled) && atomic_load(&RTReduceHomeScreenFade) && RTIsTargetExcluded(@"com.example.blocked") &&
          atomic_load(&RTBalancedPower) && atomic_load(&RTZombieReap), "springboard-burst-latest-settings");
    check(RTLazyVisualCalls == visuals + 1 && RTLazyTimerCancels == cancels + 1 && !RTZombieTimer,
          "springboard-burst-one-visual-and-timer-update");
}
#endif
int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 10) return 2;
        BOOL reduceFade = atoi(argv[9]);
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
#ifndef RT_STARTUP_HAS_REFRESH
        NSMutableDictionary *saved = [RTLazyPreferences mutableCopy];
        saved[@"ReduceHomeScreenFade"] = @(reduceFade);
        saved[@"AnimationExcludedApps"] = app ? @[RTLazyBundleID] : matchingBlacklist();
        if (app) saved[@"BalancedPower"] = @YES;
        RTLazyPreferences = [saved copy];
#endif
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
            NSArray *keys = expectedReadKeys(springboard, enabled, reduceFade);
            check(reads == expectedLoads * startupReadsPerLoad(springboard, enabled, reduceFade),
                  "startup-exact-preference-read-count");
            checkReadKeys(nil, keys, expectedLoads, "startup-exact-preference-keys");
#ifndef RT_STARTUP_HAS_REFRESH
            if (springboard) {
                check(atomic_load(&RTReduceHomeScreenFade) == reduceFade && !atomic_load(&RTBalancedPower) &&
                      atomic_load(&RTZombieReap), "startup-springboard-settings");
                check(RTIsTargetExcluded(@"com.example.blocked") == (enabled && reduceFade), "startup-blacklist-gated");
                check(!RTIsTargetExcluded(@"com.apple.springboard"), "springboard-identity-is-not-target");
                check(atomic_load(&RTNetwork) && !atomic_load(&RTTCPNoDelay), "startup-no-app-publication");
            } else {
                check(!atomic_load(&RTReduceHomeScreenFade) && !atomic_load(&RTBalancedPower) &&
                      !atomic_load(&RTZombieReap) && !RTIsTargetExcluded(@"com.example.blocked"), "startup-no-springboard-publication");
            }
            check([RTLazyPreferences isEqualToDictionary:saved], "startup-preserves-all-preferences");
#endif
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
            if (!RT_STARTUP_BASELINE && (springboard || (app && !expectedEnabled))) { expectedNetwork = YES; expectedTCP = NO; }
            check(atomic_load(&RTEnabled) == expectedEnabled && atomic_load(&RTNetwork) == expectedNetwork &&
                  atomic_load(&RTTCPNoDelay) == expectedTCP, "latest-actual-constructor-settings-not-cached");
            BOOL highRefresh = [RTStartupLegacy isKindOfClass:NSNumber.class] ? [RTStartupLegacy boolValue] : YES;
            BOOL refreshEnabled = enabled;
            if (mutateBetween && RT_STARTUP_BASELINE && order[0] != 'R') refreshEnabled = !enabled;
            unsigned expectedDlopen = RT_STARTUP_BASELINE && refreshEnabled && highRefresh;
            check(RTStartupDlopenCalls == expectedDlopen, "provider-load-policy-matches-version-and-saved-values");
            check(RTLazyObserverCount == (RT_STARTUP_BASELINE ? (unsigned)(app || springboard) : (springboard ? 4U : (app ? 3U : 0U))), "actual-main-observer-eligibility");
            check(RTLazyVisualCalls == (unsigned)(app || springboard), "remaining-visual-startup-request");
            check(RTLazyRespringRegistrations == (unsigned)springboard, "springboard-respring-registration-remains");
            if (!mutateBetween) installs(app && enabled && network, app && enabled && tcp, "startup-network-policy");
            if (springboard && enabled) check(RTLazyTimerCreates == 1 && RTZombieTimer != nil,
                "springboard-startup-keeps-enabled-zombie-timer");
            if (app) {
                unsigned readsBefore = RTLazyPreferenceReads, highReadsBefore = highRefreshReads();
                notify(YES, YES, YES);
                check(RTLazyPreferenceReads == readsBefore + (RT_STARTUP_BASELINE ? startupReadsPerLoad(NO, YES, NO) : 3), "app-notification-one-complete-settings-reload");
#ifndef RT_STARTUP_HAS_REFRESH
                check(!atomic_load(&RTReduceHomeScreenFade) && !atomic_load(&RTBalancedPower) &&
                      !atomic_load(&RTZombieReap) && !RTIsTargetExcluded(@"com.example.blocked"), "app-reload-no-springboard-publication");
#endif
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
#ifndef RT_STARTUP_HAS_REFRESH
                // Also catch code resetting another process's state to defaults.
                // Seed a real nonempty desktop list using the production loader.
                NSMutableDictionary *seed = [RTLazyPreferences mutableCopy];
                seed[@"Enabled"] = @YES; seed[@"ReduceHomeScreenFade"] = @YES;
                seed[@"AnimationExcludedApps"] = matchingBlacklist();
                NSDictionary *appSnapshot = RTLazyPreferences; RTLazyPreferences = seed;
                RTLoadSettings(YES); RTLazyPreferences = appSnapshot;
                atomic_store(&RTBalancedPower, true); atomic_store(&RTZombieReap, true);
                notify(NO, NO, NO);
                check(atomic_load(&RTReduceHomeScreenFade) && RTIsTargetExcluded(@"com.example.blocked") &&
                      atomic_load(&RTBalancedPower) && atomic_load(&RTZombieReap), "app-reload-keeps-springboard-state");
                check([RTLazyPreferences[@"AnimationExcludedApps"] isEqual:saved[@"AnimationExcludedApps"]],
                      "app-preserves-saved-blacklist");
#endif
            } else if (springboard) {
                unsigned readsBefore = RTLazyPreferenceReads, highReadsBefore = highRefreshReads();
                notify(YES, YES, YES);
                check(RTLazyPreferenceReads == readsBefore + startupReadsPerLoad(YES, YES, reduceFade), "springboard-notification-one-complete-settings-reload");
#ifdef RT_STARTUP_HAS_REFRESH
                check(highRefreshReads() == highReadsBefore + 1, "baseline-springboard-notification-rereads-legacy-key");
#else
                check(highRefreshReads() == highReadsBefore, "current-springboard-notification-never-reads-legacy-key");
#endif
                check(RTLazyVisualCalls == 2, "springboard-notification-requests-remaining-visual-install");
                check([RTLazyPreferences[@"HighRefresh"] isEqual:RTStartupLegacy], "springboard-notification-preserves-legacy-value");
                check(RTStartupDlopenCalls == expectedDlopen, "provider-load-remains-startup-only");
                unsigned cancels = RTLazyTimerCancels, creates = RTLazyTimerCreates;
                setModeAndNotify(YES);
                check(RTLazyVisualCalls == (RT_STARTUP_BASELINE ? 3u : 2u) && RTLazyTimerCancels == cancels + 1 && RTZombieTimer == nil,
                      "springboard-notification-cancels-zombie-timer-in-balanced-mode");
                setModeAndNotify(NO);
                check(RTLazyVisualCalls == (RT_STARTUP_BASELINE ? 4u : 2u) && RTLazyTimerCreates == creates + 1 && RTZombieTimer != nil,
                      "springboard-notification-restores-zombie-timer-in-normal-mode");
#ifdef RT_STARTUP_HAS_REFRESH
                check(RTStartupRefreshNotifications == 3, "baseline-refresh-callback-is-counted-but-not-reloaded");
#else
                // Non-default sentinels distinguish no publication from a reset.
                atomic_store(&RTNetwork, false); atomic_store(&RTTCPNoDelay, true);
                fadeTransitions();
                springboardBurst();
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
