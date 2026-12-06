// Included AFTER actual Tweak.x internal-Logos output. No timer-policy copy.
static unsigned RTTimerRefreshes, RTTimerChecks, RTTimerFailures;
void RTRefreshRateDidChange(void) { RTTimerRefreshes++; }
void RTInstallVisualDimmingHooks(BOOL springboard) { (void)springboard; }
static void timerCheck(BOOL okay, const char *name) {
    RTTimerChecks++;
    if (!okay) { RTTimerFailures++; fprintf(stderr, "ASSERTION_FAILED timer=%s\n", name); }
}
int main(void) {
    @autoreleasepool {
        RTTimerPreferences = @{}; RTLoadSettings();
        timerCheck(atomic_load(&RTBalancedPower), "actual-settings-defaults-balanced-on");
        timerCheck(!atomic_load(&RTZombieReap), "actual-settings-zombie-default-off");
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @YES}; RTLoadSettings();
        timerCheck(!atomic_load(&RTBalancedPower) && atomic_load(&RTZombieReap), "actual-settings-explicit-off-restores-legacy");
        RTTimerPreferences = @{@"BalancedPower": @"invalid", @"ZombieReap": @YES}; RTLoadSettings();
        timerCheck(atomic_load(&RTBalancedPower) && atomic_load(&RTZombieReap), "actual-settings-invalid-mode-defaults-on");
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
                timerCheck(RTTimerInterval == 5 * NSEC_PER_SEC && RTTimerLeeway == NSEC_PER_SEC, "legacy-five-second-interval");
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
        timerCheck(RTTimerPreferenceSyncs == before + 1 && RTTimerRefreshes == 1, "actual-settings-callback-updates-policy");
        timerCheck(atomic_load(&RTBalancedPower) && atomic_load(&RTZombieReap) && RTZombieTimer == nil, "actual-settings-keeps-optin-suppressed");
        RTTimerPreferences = @{@"BalancedPower": @NO, @"ZombieReap": @YES};
        RTSettingsChanged(NULL, NULL, NULL, NULL, NULL);
        timerCheck(!atomic_load(&RTBalancedPower) && RTZombieTimer != nil, "actual-settings-callback-restores-timer");
        timerCheck(RTTimerPreferenceWrites == 0, "preferences-never-written");
        printf("RT_BALANCED_TIMER checks=%u failures=%u\n", RTTimerChecks, RTTimerFailures);
        return RTTimerFailures ? 1 : 0;
    }
}
