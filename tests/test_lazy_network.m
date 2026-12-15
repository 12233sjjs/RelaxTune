// Included AFTER verbatim Settings.m and actual Logos-generated Tweak/Network.
// Only platform boundaries and original API endpoints are mocked, not hook logic.
static unsigned RTLazyBundleQueries;
@implementation RTLazyBundle
+ (instancetype)mainBundle { static RTLazyBundle *bundle; if (!bundle) bundle = [self new]; return bundle; }
- (NSString *)bundleIdentifier { RTLazyBundleQueries++; return RTLazyBundleID; }
- (NSString *)bundlePath { RTLazyBundleQueries++; return RTLazyBundlePath; }
@end
@implementation RTLazySessionConfiguration
+ (instancetype)defaultSessionConfiguration {
    RTLazyURLOriginals[0]++;
    RTLazySessionConfiguration *config = [self new];
    config->_waitsForConnectivity = RTLazyOriginalWaits;
    RTLazyLastConfiguration = config;
    return config;
}
+ (instancetype)ephemeralSessionConfiguration {
    RTLazyURLOriginals[1]++;
    RTLazySessionConfiguration *config = [self new];
    config->_waitsForConnectivity = RTLazyOriginalWaits;
    RTLazyLastConfiguration = config;
    return config;
}
- (void)setWaitsForConnectivity:(BOOL)value { RTLazyWaitWrites++; _waitsForConnectivity = value; }
- (BOOL)waitsForConnectivity { return _waitsForConnectivity; }
@synthesize waitsForConnectivity = _waitsForConnectivity;
@end
void RTInstallVisualDimmingHooks(BOOL springboard) { (void)springboard; RTLazyVisualCalls++; }

static unsigned RTLazyChecks, RTLazyFailures;
static const char *RTLazyCase, *RTLazyOrder;
static void check(BOOL condition, const char *name) {
    RTLazyChecks++;
    if (!condition) {
        RTLazyFailures++;
        fprintf(stderr, "ASSERTION_FAILED case=%s check=%s\n", RTLazyCase, name);
    }
}
static IMP currentIMP(unsigned i) { return method_getImplementation(RTLazyMethods[i]); }
static void installs(unsigned url, unsigned tcp, const char *label) {
    check(RTLazyURLInstalls[0] == url && RTLazyURLInstalls[1] == url && RTLazyFunctionInstalls == tcp, label);
    check(RTLazyURLUnhooks == 0, "never-unhook-methods");
}
static void setPreferences(BOOL enabled, BOOL network, BOOL tcp) {
    NSMutableDictionary *saved = [RTLazyPreferences mutableCopy] ?: [NSMutableDictionary new];
    saved[@"Enabled"] = @(enabled); saved[@"Network"] = @(network); saved[@"TCPNoDelay"] = @(tcp);
    RTLazyPreferences = [saved copy];
}
// The .20 startup comparison includes this same fixture, but uses the frozen
// unscoped loader. Expected keys come from the scenario, never the output flags.
static NSArray *expectedReadKeys(BOOL springboard, BOOL enabled, BOOL reduceFade) {
#ifdef RT_STARTUP_HAS_REFRESH
    return @[@"Enabled", @"Network", @"TCPNoDelay", @"HighRefresh", @"Audio",
             @"ReduceHomeScreenFade", @"BalancedPower", @"ZombieReap", @"AnimationExcludedApps",
             @"Animations", @"WakeAnimations", @"UnlockAnimations", @"AnimationAcceleration",
             @"WakeAcceleration", @"UnlockAcceleration"];
#else
    if (!springboard) return enabled ? @[@"Enabled", @"Network", @"TCPNoDelay"] : @[@"Enabled"];
    NSArray *keys = @[@"Enabled", @"ReduceHomeScreenFade", @"BalancedPower", @"ZombieReap"];
    return enabled && reduceFade ? [keys arrayByAddingObject:@"AnimationExcludedApps"] : keys;
#endif
}
static void checkReadKeys(NSDictionary *before, NSArray *keys, unsigned loads, const char *label) {
    NSMutableDictionary *expected = [before mutableCopy] ?: [NSMutableDictionary new];
    for (NSString *key in keys) {
        if (loads) expected[key] = @([expected[key] unsignedIntValue] + loads);
    }
    check([expected isEqualToDictionary:RTLazyPreferenceReadKeys ?: @{}], label);
}
static BOOL fixtureSpringBoard(void) {
    return [RTLazyBundleID isEqualToString:@"com.apple.springboard"];
}
static void constructors(BOOL defaults) {
    // .20 removed the duplicate Network ctor; exercise the actual sole owner.
    BOOL springboard = fixtureSpringBoard();
    unsigned loads = springboard || [RTLazyBundlePath.pathExtension isEqualToString:@"app"];
    NSArray *keys = expectedReadKeys(springboard, defaults ? YES : [RTLazyPreferences[@"Enabled"] boolValue], NO); // Lazy scenarios never opt into fade.
    RT_LAZY_TWEAK_CTOR();
    check(RTLazySyncs == loads && RTLazyPreferenceReads == loads * keys.count, "cold-exact-settings-load");
    checkReadKeys(nil, keys, loads, "cold-exact-preference-keys");
}
static unsigned sendChannel(CFStringRef name) {
    unsigned matched = 0;
    for (unsigned i = 0; i < RTLazyObserverCount; i++) {
        if (CFEqual(RTLazyNames[i], name)) {
            matched++;
            RTLazyCallbacks[i](NULL, NULL, RTLazyNames[i], NULL, NULL);
        }
    }
    return matched;
}
static void post(void) {
    check(sendChannel(CFSTR("com.12233sjjs.relaxtune.changed")) == 1, "one-main-settings-observer");
}
static void drainOne(void) {
    if (!RTLazyPending.count) return;
    dispatch_block_t block = RTLazyPending.firstObject;
    [RTLazyPending removeObjectAtIndex:0]; RTLazyAsyncDrained++; block();
}
static void drain(void) {
    while (RTLazyPending.count) drainOne();
}
static void reloadOnce(BOOL enabled, BOOL reduceFade) {
    unsigned syncs = RTLazySyncs, reads = RTLazyPreferenceReads, queued = RTLazyAsyncEnqueued;
    NSDictionary *before = [RTLazyPreferenceReadKeys copy];
    NSArray *keys = expectedReadKeys(fixtureSpringBoard(), enabled, reduceFade);
    post();
    check(RTLazySyncs == syncs && RTLazyPreferenceReads == reads, "notification-defers-reload-to-main");
    check(RTLazyPending.count == 1 && RTLazyAsyncEnqueued == queued + 1, "notification-queues-once");
    drain();
    check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + keys.count,
          "notification-reloads-real-settings");
    checkReadKeys(before, keys, 1, "notification-exact-preference-keys");
}
static void notify(BOOL enabled, BOOL network, BOOL tcp) {
    BOOL previousNetwork = atomic_load(&RTNetwork), previousTCP = atomic_load(&RTTCPNoDelay);
    setPreferences(enabled, network, tcp);
    reloadOnce(enabled, [RTLazyPreferences[@"ReduceHomeScreenFade"] boolValue]);
#ifndef RT_STARTUP_HAS_REFRESH
    if (!enabled || fixtureSpringBoard()) { network = previousNetwork; tcp = previousTCP; }
#endif
    check(atomic_load(&RTEnabled) == enabled && atomic_load(&RTNetwork) == network &&
          atomic_load(&RTTCPNoDelay) == tcp, "notification-publishes-new-flags");
}
static void configurations(BOOL active) {
    for (unsigned native = 0; native < 2; native++) {
        RTLazyOriginalWaits = native;
        for (unsigned method = 0; method < 2; method++) {
            unsigned before0 = RTLazyURLOriginals[0], before1 = RTLazyURLOriginals[1], writes = RTLazyWaitWrites;
            RTLazySessionConfiguration *config = method == 0 ?
                [RTLazySessionConfiguration defaultSessionConfiguration] :
                [RTLazySessionConfiguration ephemeralSessionConfiguration];
            check(RTLazyURLOriginals[0] == before0 + (method == 0) &&
                  RTLazyURLOriginals[1] == before1 + (method == 1), "url-original-exact-once");
            check(config == RTLazyLastConfiguration, "url-preserves-original-object");
            check(config.waitsForConnectivity == (active || native), "url-waits-policy");
            check(RTLazyWaitWrites == writes + active, "url-exact-policy-write-count");
        }
    }
}
static void socketCall(int domain, int type, int protocol, int resultFD, BOOL option) {
    unsigned originals = RTLazySocketOriginals, options = RTLazyOptions;
    RTLazyResultFD = resultFD; RTLazyResultErrno = resultFD < 0 ? EBADF : EAGAIN;
    errno = EINTR;
    int result = RTLazySocketEntry(domain, type, protocol);
    int resultErrno = errno; // Freeze immediately, before checks/stdio/Foundation.
    check(RTLazySocketOriginals == originals + 1, "socket-original-exact-once");
    check(result == resultFD && resultErrno == RTLazyResultErrno, "socket-result-and-errno-preserved");
    check(RTLazyLastDomain == domain && RTLazyLastType == type && RTLazyLastProtocol == protocol,
          "socket-original-arguments-preserved");
    check(RTLazyOptions == options + option, "socket-policy-write-count");
    if (option) {
        check(RTLazyOptionFD == resultFD && RTLazyOptionLevel == IPPROTO_TCP &&
              RTLazyOptionName == TCP_NODELAY && RTLazyOptionValue == 1 &&
              RTLazyOptionLength == sizeof(int), "socket-tcp-option-exact-arguments");
    }
}
static void sockets(BOOL active) {
    socketCall(AF_INET, SOCK_STREAM, 0, 41, active);
    socketCall(AF_INET6, SOCK_STREAM, IPPROTO_TCP, 42, active);
    socketCall(AF_UNIX, SOCK_STREAM, 0, 43, NO);
    socketCall(AF_INET, SOCK_DGRAM, IPPROTO_UDP, 44, NO);
    socketCall(AF_INET, SOCK_STREAM, IPPROTO_UDP, 45, NO);
    socketCall(AF_INET, SOCK_STREAM, IPPROTO_TCP, -1, NO);
#ifdef SOCK_NONBLOCK
    socketCall(AF_INET, SOCK_STREAM | SOCK_NONBLOCK, 0, 46, active);
#endif
#ifdef SOCK_CLOEXEC
    socketCall(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0, 47, active);
#endif
}
static void routeMatrix(BOOL desktop) {
    unsigned syncs = RTLazySyncs, reads = RTLazyPreferenceReads, queued = RTLazyAsyncEnqueued;
    check(sendChannel(CFSTR("com.ichitaso.fakeclockup.prefschanged")) == 0, "main-ignores-fcu");
    if (desktop) {
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.network")) == 0, "desktop-ignores-network");
        check(RTLazyAsyncEnqueued == queued && RTLazySyncs == syncs, "unrelated-channel-no-reload");
        NSMutableDictionary *saved = [RTLazyPreferences mutableCopy];
        saved[@"Enabled"] = @YES; saved[@"ReduceHomeScreenFade"] = @YES;
        saved[@"AnimationExcludedApps"] = @[@"COM.EXAMPLE.BLOCKED"];
        saved[@"ZombieReap"] = @NO; RTLazyPreferences = [saved copy];
        NSDictionary *before = [RTLazyPreferenceReadKeys copy];
        queued = RTLazyAsyncEnqueued; syncs = RTLazySyncs;
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.desktop")) == 1, "desktop-routed");
        check(RTLazyPending.count == 1 && RTLazyAsyncEnqueued == queued + 1, "desktop-queues-once");
        drain();
        check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 3, "desktop-active-reads-list");
        checkReadKeys(before, @[@"ReduceHomeScreenFade", @"ZombieReap", @"AnimationExcludedApps"], 1,
                      "desktop-excludes-master-network-and-mode");
#ifndef RT_STARTUP_HAS_REFRESH
        check(RTIsTargetExcluded(@"com.example.blocked") && !RTIsTargetExcluded(@"com.example.other"),
              "desktop-channel-matches-only-target");
#endif
        saved[@"ReduceHomeScreenFade"] = @NO; RTLazyPreferences = [saved copy];
        before = [RTLazyPreferenceReadKeys copy]; syncs = RTLazySyncs; reads = RTLazyPreferenceReads;
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.desktop")) == 1, "desktop-off-routed");
        drain();
        check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 2, "desktop-reads-only-its-two-keys");
        checkReadKeys(before, @[@"ReduceHomeScreenFade", @"ZombieReap"], 1, "desktop-off-skips-list");
#ifndef RT_STARTUP_HAS_REFRESH
        check(!RTIsTargetExcluded(@"com.example.blocked"), "desktop-off-clears-target-list");
#endif
        reads = RTLazyPreferenceReads;
        saved = [RTLazyPreferences mutableCopy]; saved[@"BalancedPower"] = @YES;
        RTLazyPreferences = [saved copy];
        before = [RTLazyPreferenceReadKeys copy]; queued = RTLazyAsyncEnqueued; syncs = RTLazySyncs;
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.power")) == 1, "power-routed");
        drain();
        check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 1, "power-reads-only-mode");
        checkReadKeys(before, @[@"BalancedPower"], 1, "power-excludes-engine-keys");
        check(atomic_load(&RTBalancedPower), "power-publishes-mode");
        before = [RTLazyPreferenceReadKeys copy]; syncs = RTLazySyncs;
        reads = RTLazyPreferenceReads; queued = RTLazyAsyncEnqueued;
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.power")) == 1 &&
              sendChannel(CFSTR("com.12233sjjs.relaxtune.desktop")) == 1, "paired-channels");
        drain();
        check(RTLazySyncs == syncs + 1 && RTLazyAsyncEnqueued == queued + 1 &&
              RTLazyPreferenceReads == reads + 3, "paired-single-sync");
        checkReadKeys(before, @[@"ReduceHomeScreenFade", @"ZombieReap", @"BalancedPower"], 1, "paired-keys");
    } else {
        // Exercise real flag changes without installing more hooks in this cold-start sample.
        // The disabled master in the following burst then allows both keys to be reloaded.
        BOOL networkValue = NO, tcpValue = NO;
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.desktop")) == 0, "app-ignores-desktop");
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.power")) == 0, "app-ignores-mode");
        check(RTLazyAsyncEnqueued == queued && RTLazySyncs == syncs, "unrelated-channel-no-reload");
        NSMutableDictionary *saved = [RTLazyPreferences mutableCopy];
        saved[@"Network"] = @(networkValue); saved[@"TCPNoDelay"] = @(tcpValue); RTLazyPreferences = [saved copy];
        NSDictionary *before = [RTLazyPreferenceReadKeys copy]; queued = RTLazyAsyncEnqueued; syncs = RTLazySyncs;
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.network")) == 1, "network-routed");
        drain();
        check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 2, "network-reads-only-its-two-keys");
        checkReadKeys(before, @[@"Network", @"TCPNoDelay"], 1, "network-excludes-master-and-desktop");
        check(atomic_load(&RTNetwork) == networkValue && atomic_load(&RTTCPNoDelay) == tcpValue, "network-publishes-current-flags");
        reads = RTLazyPreferenceReads;
        // The disabled master reloads only its own key; the feature snapshot stays intact.
        saved[@"Enabled"] = @NO; saved[@"Network"] = @YES; saved[@"TCPNoDelay"] = @NO;
        saved[@"BalancedPower"] = @(atomic_load(&RTBalancedPower)); RTLazyPreferences = [saved copy];
        before = [RTLazyPreferenceReadKeys copy]; queued = RTLazyAsyncEnqueued; syncs = RTLazySyncs;
        sendChannel(CFSTR("com.12233sjjs.relaxtune.network"));
        sendChannel(CFSTR("com.12233sjjs.relaxtune.enabled"));
        check(RTLazyPending.count == 1 && RTLazyAsyncEnqueued == queued + 1, "cross-channel-burst-one-block");
        drain();
        check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 1, "cross-channel-burst-enabled-only");
        checkReadKeys(before, @[@"Enabled"], 1, "cross-channel-burst-unions-flags");
        check(!atomic_load(&RTEnabled) && atomic_load(&RTNetwork) == networkValue &&
              atomic_load(&RTTCPNoDelay) == tcpValue, "cross-channel-burst-retains-network-snapshot");
        // While disabled, targeted network notifications need no sync, key reads or install checks.
        saved = [RTLazyPreferences mutableCopy]; saved[@"Network"] = @NO; saved[@"TCPNoDelay"] = @YES;
        RTLazyPreferences = [saved copy]; before = [RTLazyPreferenceReadKeys copy];
        reads = RTLazyPreferenceReads; syncs = RTLazySyncs; queued = RTLazyAsyncEnqueued;
        check(sendChannel(CFSTR("com.12233sjjs.relaxtune.network")) == 1, "disabled-network-routed");
        drain();
        check(RTLazySyncs == syncs && RTLazyPreferenceReads == reads, "disabled-network-no-sync-or-reads");
        checkReadKeys(before, @[], 1, "disabled-network-exact-no-keys");
        check(!atomic_load(&RTEnabled) && !atomic_load(&RTNetwork) && !atomic_load(&RTTCPNoDelay),
              "disabled-network-retains-published-flags");
        // Re-enable via the full broadcast: latest network flags must publish.
        saved[@"Enabled"] = @YES; RTLazyPreferences = [saved copy];
        before = [RTLazyPreferenceReadKeys copy]; reads = RTLazyPreferenceReads; syncs = RTLazySyncs;
        sendChannel(CFSTR("com.12233sjjs.relaxtune.enabled")); drain();
        check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads == reads + 3, "reenable-full-latest-snapshot");
        checkReadKeys(before, @[@"Enabled", @"Network", @"TCPNoDelay"], 1, "reenable-full-snapshot-keys");
        check(atomic_load(&RTEnabled) && !atomic_load(&RTNetwork) && atomic_load(&RTTCPNoDelay),
              "reenable-publishes-latest-network-flags");
    }
}
static void cold(BOOL defaults, BOOL enabled, BOOL network, BOOL tcp) {
    if (defaults) RTLazyPreferences = @{}; else setPreferences(enabled, network, tcp);
    constructors(defaults);
    check(atomic_load(&RTEnabled) == enabled && atomic_load(&RTNetwork) == (enabled ? network : YES) &&
          atomic_load(&RTTCPNoDelay) == (enabled && tcp), "cold-settings-values");
    installs(enabled && network, enabled && tcp, "cold-admission-matrix");
    check(RTLazyLookups == (unsigned)(enabled && tcp), "no-disabled-socket-lookup");
    check(enabled && tcp ? (void *)RTLazySocketEntry == RTLazyReplacement && RTLazyReplacement != NULL :
          RTLazySocketEntry == &RTLazyOriginalSocket, "cold-actual-socket-entry");
    check((currentIMP(0) != RTLazyOriginalIMPs[0]) == (enabled && network) &&
          (currentIMP(1) != RTLazyOriginalIMPs[1]) == (enabled && network), "cold-actual-url-imps");
    check(RTLazyObserverCount == 3 && RTLazyVisualCalls == 1, "app-retains-main-startup-wiring");
    configurations(enabled && network); sockets(enabled && tcp);
    unsigned queries = RTLazyBundleQueries;
    for (unsigned i = 0; i < 3; i++) notify(enabled, network, tcp);
    check(RTLazyBundleQueries == queries, "no-repeat-identity-queries");
    installs(enabled && network, enabled && tcp, "repeated-notifications-no-install");
    check(RTLazyLookups == (unsigned)(enabled && tcp), "repeated-notifications-no-lookup");
    // The next scenario deliberately changes flags and may install TCP.
    // The first routed network-only event needs an enabled app.
    if (!enabled) notify(YES, NO, NO);
    routeMatrix(NO);
}
static void lifecycle(BOOL networkFirst) {
    setPreferences(YES, NO, NO); constructors(NO); installs(0, 0, "initially-off-no-installs");
    check(RTLazyLookups == 0, "initially-off-no-lookup");
    // The actual registered handler must reload, not use the previous atomics.
    notify(YES, networkFirst, !networkFirst);
    installs(networkFirst, !networkFirst, "first-notification-installs-only-own-feature");
    configurations(networkFirst); sockets(!networkFirst);
    for (unsigned i = 0; i < 5; i++) notify(YES, networkFirst, !networkFirst);
    installs(networkFirst, !networkFirst, "repeat-enabled-installs-once");
    notify(YES, YES, YES); installs(1, 1, "other-feature-installs-independently");
    configurations(YES); sockets(YES);
    IMP retained[2] = { currentIMP(0), currentIMP(1) };
    void *replacement = RTLazyReplacement;
    for (unsigned i = 0; i < 4; i++) {
        notify(YES, NO, NO); configurations(NO); sockets(NO);
        installs(1, 1, "feature-off-no-reinitialization");
        check(currentIMP(0) == retained[0] && currentIMP(1) == retained[1] &&
              RTLazyReplacement == replacement && (void *)RTLazySocketEntry == replacement,
              "feature-off-retains-original-hooks");
        notify(YES, YES, YES); configurations(YES); sockets(YES);
        installs(1, 1, "reenabled-no-reinitialization");
    }
    notify(NO, YES, YES); configurations(NO); sockets(NO);
    installs(1, 1, "master-off-no-reinitialization");
    check(currentIMP(0) == retained[0] && currentIMP(1) == retained[1] &&
          (void *)RTLazySocketEntry == replacement, "master-off-retains-hooks");
    notify(YES, YES, YES); configurations(YES); sockets(YES);
    installs(1, 1, "master-reenabled-no-reinitialization");
    check(RTLazyLookups == 1, "installed-socket-never-resolved-again");
}
static void burst(void) {
    setPreferences(NO, NO, NO); constructors(NO);
    NSDictionary *before = [RTLazyPreferenceReadKeys copy];
    setPreferences(YES, YES, YES); post();
    setPreferences(NO, YES, NO); post();
    setPreferences(YES, NO, YES); post();
    check(RTLazyAsyncEnqueued == 1 && RTLazyPending.count == 1 && !RTLazyAsyncDrained,
          "burst-queues-one-main-block");
    check(RTLazySyncs == 1 && RTLazyPreferenceReads == 1 && !atomic_load(&RTEnabled),
          "burst-no-early-reload");
    installs(0, 0, "burst-no-early-installs");
    drain();
    check(RTLazyAsyncDrained == 1 && RTLazySyncs == 2 && RTLazyPreferenceReads == 4,
          "burst-one-reload");
    checkReadKeys(before, expectedReadKeys(NO, YES, NO), 1, "burst-exact-app-keys");
    check(atomic_load(&RTEnabled) && !atomic_load(&RTNetwork) && atomic_load(&RTTCPNoDelay),
          "burst-publishes-latest-preferences");
    installs(0, 1, "burst-only-latest-feature-installs");
    configurations(NO); sockets(YES);
    notify(YES, YES, NO);
    installs(1, 1, "burst-next-event-not-lost");
    configurations(YES); sockets(NO);
}
static void duringRead(void) {
    setPreferences(NO, NO, NO); constructors(NO);
    NSDictionary *before = [RTLazyPreferenceReadKeys copy];
    setPreferences(YES, YES, NO); post();
    RTLazyDuringRead = ^{ post(); };
    drainOne();
    check(!RTLazyDuringRead && RTLazyAsyncDrained == 1 && RTLazyAsyncEnqueued == 2 &&
          RTLazyPending.count == 1, "mid-read-notification-queues-followup");
    check(RTLazySyncs == 2 && RTLazyPreferenceReads == 4, "mid-read-first-reload-only");
    installs(1, 0, "mid-read-first-install");
    // No further post. Only the callback during the first read can queue this.
    setPreferences(YES, NO, YES);
    drain();
    check(RTLazyAsyncDrained == 2 && RTLazySyncs == 3 && RTLazyPreferenceReads == 7,
          "mid-read-followup-runs-once");
    checkReadKeys(before, expectedReadKeys(NO, YES, NO), 2, "mid-read-exact-app-keys");
    check(atomic_load(&RTEnabled) && !atomic_load(&RTNetwork) && atomic_load(&RTTCPNoDelay),
          "mid-read-followup-latest-settings");
    installs(1, 1, "mid-read-followup-install");
    configurations(NO); sockets(YES);
}
static void masterDisabled(void) {
    // Simulate cached options so both installer guards are tested independently.
    atomic_store(&RTTCPNoDelay, true);
    setPreferences(NO, YES, YES); constructors(NO);
    installs(0, 0, "master-disabled-startup-no-installs");
    configurations(NO); sockets(NO);
    for (unsigned i = 0; i < 3; i++) notify(NO, YES, YES);
    installs(0, 0, "master-disabled-notifications-no-installs");
    check(RTLazyLookups == 0, "master-disabled-no-lookup");
    notify(YES, YES, YES);
    installs(1, 1, "master-enable-notification-installs-once");
    configurations(YES); sockets(YES);
}
static void rejectedProcess(BOOL springboard) {
    RTLazyBundleID = springboard ? @"com.apple.springboard" : @"com.example.daemon";
    RTLazyBundlePath = springboard ? @"/fixture/SpringBoard.app" : @"/fixture/Daemon";
    setPreferences(YES, YES, YES); constructors(NO);
    installs(0, 0, "process-guard-no-installs");
    // Deliberately seed app flags even on rejected processes, so the process
    // guards, not a default-false TCP flag, have to stop direct installation.
#ifdef RT_STARTUP_HAS_REFRESH
    RTLoadSettings();
#else
    RTLoadSettings(NO);
#endif
    check(atomic_load(&RTEnabled) && atomic_load(&RTNetwork) && atomic_load(&RTTCPNoDelay),
          "direct-installer-all-flags-enabled");
    for (unsigned i = 0; i < 3; i++) {
        RTInstallAppNetworkHooksIfNeeded(); RTInstallSocketHookIfNeeded();
    }
    installs(0, 0, "direct-installer-process-guard");
    check(RTLazyLookups == 0, "rejected-process-no-lookup");
    configurations(NO); sockets(NO);
    if (springboard) {
        check(RTLazyRespringRegistrations == 1 && RTLazyVisualCalls == 1, "springboard-retains-other-startup");
        notify(YES, YES, YES);
        installs(0, 0, "springboard-notification-no-network-install");
        check(RTLazyVisualCalls == 2, "springboard-notification-requests-visual-install");
        routeMatrix(YES);
    } else {
        check(RTLazyObserverCount == 0 && RTLazyVisualCalls == 0 && RTLazyRespringRegistrations == 0,
              "nonapp-no-main-startup");
    }
}
static void symbolRetry(void) {
    setPreferences(YES, YES, YES); RTLazySymbolAvailable = NO;
    constructors(NO);
    installs(1, 0, "missing-symbol-does-not-install");
    check(RTLazyLookups == 1, "single-owner-attempts-missing-symbol");
    check(RTLazySocketEntry == &RTLazyOriginalSocket, "missing-symbol-keeps-original-entry");
    configurations(YES); sockets(NO);
    RTLazySymbolAvailable = YES;
    unsigned lookups = RTLazyLookups;
    notify(YES, YES, YES);
    installs(1, 1, "notification-retries-missing-symbol");
    check(RTLazyLookups == lookups + 1, "retry-resolves-exactly-once");
    sockets(YES);
    for (unsigned i = 0; i < 3; i++) notify(YES, YES, YES);
    installs(1, 1, "retry-success-stays-installed");
    check(RTLazyLookups == lookups + 1, "retry-success-no-new-lookups");
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        RTLazyCase = argc > 1 ? argv[1] : "cold-default";
        RTLazyOrder = argc > 2 ? argv[2] : "single-main-startup";
        if (strcmp(RTLazyOrder, "single-main-startup")) return 2;
        @try {
            RTLazyMethods[0] = class_getClassMethod(RTLazySessionConfiguration.class, @selector(defaultSessionConfiguration));
            RTLazyMethods[1] = class_getClassMethod(RTLazySessionConfiguration.class, @selector(ephemeralSessionConfiguration));
            RTLazyOriginalIMPs[0] = currentIMP(0); RTLazyOriginalIMPs[1] = currentIMP(1);
            RTLazySocketEntry = &RTLazyOriginalSocket;
            if (strcmp(RTLazyCase, "cold-default") == 0) cold(YES, YES, YES, NO);
            else if (strcmp(RTLazyCase, "matrix") == 0 && argc == 6)
                cold(NO, atoi(argv[3]) != 0, atoi(argv[4]) != 0, atoi(argv[5]) != 0);
            else if (strcmp(RTLazyCase, "notify-network") == 0) lifecycle(YES);
            else if (strcmp(RTLazyCase, "notify-tcp") == 0) lifecycle(NO);
            else if (strcmp(RTLazyCase, "burst") == 0) burst();
            else if (strcmp(RTLazyCase, "during-read") == 0) duringRead();
            else if (strcmp(RTLazyCase, "master-disabled") == 0) masterDisabled();
            else if (strcmp(RTLazyCase, "springboard") == 0) rejectedProcess(YES);
            else if (strcmp(RTLazyCase, "nonapp") == 0) rejectedProcess(NO);
            else if (strcmp(RTLazyCase, "symbol-retry") == 0) symbolRetry();
            else { fprintf(stderr, "UNKNOWN_CASE %s\n", RTLazyCase); return 2; }
            check(RTLazyPreferenceWrites == 0, "never-writes-preferences");
            check(RTLazyTimerCreates == 0 && RTLazyTimerCancels == 0, "no-unrelated-timer-activity");
            check(RTLazyAsyncEnqueued == RTLazyAsyncDrained, "all-notification-work-drained");
            // Freeze platform counters before Foundation JSON/stdio work.
            NSDictionary *sample = @{ @"case": @(RTLazyCase), @"order": @(RTLazyOrder),
                @"url_default_installs": @(RTLazyURLInstalls[0]), @"url_ephemeral_installs": @(RTLazyURLInstalls[1]),
                @"url_installs": @(RTLazyURLInstalls[0] + RTLazyURLInstalls[1]),
                @"url_unhooks": @(RTLazyURLUnhooks), @"socket_installs": @(RTLazyFunctionInstalls),
                @"socket_lookups": @(RTLazyLookups), @"socket_originals": @(RTLazySocketOriginals),
                @"url_default_originals": @(RTLazyURLOriginals[0]), @"url_ephemeral_originals": @(RTLazyURLOriginals[1]),
                @"wait_writes": @(RTLazyWaitWrites), @"socket_options": @(RTLazyOptions),
                @"preference_syncs": @(RTLazySyncs), @"preference_writes": @(RTLazyPreferenceWrites),
                @"preference_reads": @(RTLazyPreferenceReads), @"keys": RTLazyPreferenceReadKeys ?: @{},
                @"queued": @(RTLazyAsyncEnqueued), @"drained": @(RTLazyAsyncDrained),
                @"bundle_queries": @(RTLazyBundleQueries), @"notification_observers": @(RTLazyObserverCount) };
            NSData *data = [NSJSONSerialization dataWithJSONObject:sample options:0 error:NULL];
            printf("RT_LAZY_SAMPLE %s\n", [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding].UTF8String);
            printf("RT_LAZY_RESULT cases=1 checks=%u failures=%u\n", RTLazyChecks, RTLazyFailures);
            return RTLazyFailures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s\n", exception.description.UTF8String); return 2;
        }
    }
}
