// Included AFTER actual Tweak.x internal-Logos output. No timer-policy copy.
#include <math.h>

static unsigned RTTimerVisualCalls, RTTimerChecks, RTTimerFailures;
void RTInstallVisualDimmingHooks(BOOL springboard) { (void)springboard; RTTimerVisualCalls++; }
// This fixture isolates the unchanged timer policy; network lifecycle is tested
// against both actual translation units by test_lazy_network.py.
void RTInstallSocketHookIfNeeded(void) {}
static void timerCheck(BOOL okay, const char *name) {
    RTTimerChecks++;
    if (!okay) { RTTimerFailures++; fprintf(stderr, "ASSERTION_FAILED timer=%s\n", name); }
}
int main(void) {
    @autoreleasepool {
        timerCheck(!atomic_load(&RTBalancedPower), "actual-settings-static-normal-default");
        RTTimerPreferences = @{}; RTLoadSettings(YES);
        timerCheck(!atomic_load(&RTBalancedPower), "actual-settings-defaults-normal");
        timerCheck(!atomic_load(&RTZombieReap), "actual-settings-zombie-default-off");
        timerCheck(RTTimerPreferences.count == 0, "missing-mode-not-materialized");
        for (id value in @[NSNull.null, @NO, @YES, @0, @1, @2, @(-1), @(NAN), @"invalid", @[], @{}]) {
            NSMutableDictionary *saved = [@{@"ZombieReap": @YES, @"HighRefresh": value, @"unrelated": @17} mutableCopy];
            if (value != NSNull.null) saved[@"BalancedPower"] = value;
            RTTimerPreferences = [saved copy]; RTLoadSettings(YES);
            BOOL saving = ![value isEqual:@2] && [value isKindOfClass:NSNumber.class] && [value boolValue];
            timerCheck(atomic_load(&RTBalancedPower) == saving && RTAdaptiveMode() == [value isEqual:@2] && atomic_load(&RTZombieReap), "actual-settings-saved-values-and-fallback");
            timerCheck([RTTimerPreferences isEqualToDictionary:saved], "saved-highrefresh-and-unrelated-values-unchanged");
        }
        timerCheck(RTTimerPreferenceWrites == 0, "preferences-never-written");
        for (unsigned desktop = 0; desktop < 2; desktop++)
        for (unsigned enabled = 0; enabled < 2; enabled++)
        for (unsigned optin = 0; optin < 2; optin++)
        for (unsigned balanced = 0; balanced < 2; balanced++) {
            RTSpringBoard = YES; atomic_store(&RTBalancedPower, true); RTUpdateZombieReaping();
            RTTimerCreates = RTTimerCancels = RTTimerResumes = RTTimerSchedules = RTTimerWaits = 0;
            RTTimerHandler = nil;
            RTSpringBoard = desktop;
            atomic_store(&RTEnabled, enabled); atomic_store(&RTZombieReap, optin); atomic_store(&RTBalancedPower, balanced);
            RTUpdateZombieReaping();
            BOOL expected = desktop && enabled && optin && !balanced;
            timerCheck(RTTimerCreates == expected, "actual-source-admission");
            timerCheck((RTZombieTimer != nil) == expected, "actual-timer-state");
            timerCheck(RTTimerSchedules == expected && RTTimerResumes == expected, "schedule-resume-once");
            timerCheck(RTTimerWaits == 0, "no-eager-child-reap");
            RTUpdateZombieReaping(); timerCheck(RTTimerCreates == expected, "no-duplicate-timer");
            if (expected) {
                timerCheck(RTTimerInterval == 30 * NSEC_PER_SEC && RTTimerLeeway == 3 * NSEC_PER_SEC, "low-load-interval-and-leeway");
                timerCheck(RTTimerHandler != nil, "event-handler-installed");
                if (RTTimerHandler) RTTimerHandler();
                timerCheck(RTTimerWaits == 1, "event-uses-nonblocking-reap");
                atomic_store(&RTBalancedPower, true); RTUpdateZombieReaping();
                timerCheck(RTTimerCancels == 1 && RTZombieTimer == nil, "balanced-toggle-cancels-existing-timer");
                timerCheck(atomic_load(&RTZombieReap), "opt-in-value-preserved");
                atomic_store(&RTBalancedPower, false); RTUpdateZombieReaping();
                timerCheck(RTTimerCreates == 2 && RTZombieTimer != nil, "legacy-timer-restored-after-toggle");
            }
        }
        RTSpringBoard = YES; atomic_store(&RTBalancedPower, true); RTUpdateZombieReaping();
        RTTimerPreferences = @{@"BalancedPower": @YES, @"ZombieReap": @YES};
        unsigned before = RTTimerPreferenceSyncs;
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTTimerPreferenceSyncs == before + 1 && RTTimerVisualCalls == 1, "actual-settings-callback-updates-policy-and-visual");
        timerCheck(atomic_load(&RTBalancedPower) && atomic_load(&RTZombieReap) && RTZombieTimer == nil, "actual-settings-keeps-optin-suppressed");
        RTTimerPreferences = @{@"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(!atomic_load(&RTBalancedPower) && RTZombieTimer != nil, "missing-mode-with-optin-restores-normal-timer");
        timerCheck(RTTimerPreferences[@"BalancedPower"] == nil && atomic_load(&RTZombieReap), "missing-mode-optin-never-migrated");
        RTTimerPreferences = @{@"BalancedPower": @YES, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(!atomic_load(&RTBalancedPower) && RTZombieTimer != nil, "actual-settings-callback-restores-timer");
        RTTimerPreferences = @{@"BalancedPower": @YES, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(atomic_load(&RTBalancedPower) && RTZombieTimer == nil, "settings-saving-cancels-live-timer");
        unsigned creates = RTTimerCreates, cancels = RTTimerCancels;
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(creates == RTTimerCreates && cancels == RTTimerCancels, "repeated-saving-callback-is-idempotent");
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTZombieTimer != nil && RTTimerCreates == creates + 1, "normal-callback-recreates-once");
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTTimerCreates == creates + 1, "repeated-normal-callback-is-idempotent");
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @YES, @"Enabled": @NO};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTZombieTimer == nil && RTTimerCancels == cancels + 1, "enabled-off-cancels-live-timer");
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @NO};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTZombieTimer == nil && RTTimerCreates == creates + 1, "optin-off-keeps-timer-stopped");
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTZombieTimer != nil && RTTimerCreates == creates + 2, "optin-reenabled-restarts-once");
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @NO};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTZombieTimer == nil && RTTimerCancels == cancels + 2, "optin-off-cancels-live-timer");
        timerCheck(RTTimerPreferenceWrites == 0, "preferences-never-written");
        timerCheck(!RTStubLockChanged && !RTHeatObserver, "inactive-no-observers");
        RTTimerPreferences = @{@"BalancedPower": @2, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTZombieTimer && RTTimerInterval == 120ull * NSEC_PER_SEC && RTTimerLeeway == 12ull * NSEC_PER_SEC, "smart-cadence");
        dispatch_block_t stale = RTTimerHandler;
        unsigned waits = RTTimerWaits;
        RTStubLock = 1; if (RTStubLockChanged) RTStubLockChanged(7);
        timerCheck(!RTZombieTimer, "lock-stops");
        if (stale) stale();
        timerCheck(stale && RTTimerWaits == waits, "stale-worker-inert");
        RTStubLock = 0; RTStubError = 1; RTUpdateZombieReaping();
        timerCheck(!RTZombieTimer, "unknown-lock-stops");
        RTStubError = 0; if (RTStubLockChanged) RTStubLockChanged(7);
        timerCheck(RTZombieTimer != nil, "unlock-restores");
        RTStubThermal = NSProcessInfoThermalStateFair;
        [NSNotificationCenter.defaultCenter postNotificationName:NSProcessInfoThermalStateDidChangeNotification object:nil];
        timerCheck(!RTZombieTimer, "smart-fair-stops");
        RTStubThermal = NSProcessInfoThermalStateNominal;
        [NSNotificationCenter.defaultCenter postNotificationName:NSProcessInfoThermalStateDidChangeNotification object:nil];
        timerCheck(RTZombieTimer != nil, "cool-restores");
        RTTimerPreferences = @{@"BalancedPower": @0, @"ZombieReap": @YES};
        RTStubThermal = NSProcessInfoThermalStateFair;
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(RTZombieTimer && RTTimerInterval == 30ull * NSEC_PER_SEC, "live-reconfigure");
        RTStubThermal = NSProcessInfoThermalStateSerious; RTUpdateZombieReaping();
        timerCheck(!RTZombieTimer, "serious-stops");
        RTTimerPreferences = @{@"BalancedPower": @1, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(!RTStubLockChanged && !RTHeatObserver, "saving-releases-observers");
        printf("RT_BALANCED_TIMER checks=%u failures=%u\n", RTTimerChecks, RTTimerFailures);
        return RTTimerFailures ? 1 : 0;
    }
}
