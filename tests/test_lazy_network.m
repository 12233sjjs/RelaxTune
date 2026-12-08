// Included AFTER verbatim Settings.m and actual Logos-generated Tweak/Network.
// Only platform boundaries and original API endpoints are mocked, not hook logic.
@implementation RTLazyBundle
+ (instancetype)mainBundle { static RTLazyBundle *bundle; if (!bundle) bundle = [self new]; return bundle; }
- (NSString *)bundleIdentifier { return RTLazyBundleID; }
- (NSString *)bundlePath { return RTLazyBundlePath; }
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
#ifndef RT_STARTUP_REAL_REFRESH
void RTRefreshRateDidChange(void) { RTLazyRefreshCalls++; }
#endif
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
    RTLazyPreferences = @{ @"Enabled": @(enabled), @"Network": @(network), @"TCPNoDelay": @(tcp) };
}
static void constructors(void) {
    // .20 removed the duplicate Network ctor; exercise the actual sole owner.
    RT_LAZY_TWEAK_CTOR();
}
static void post(void) {
    unsigned matched = 0;
    for (unsigned i = 0; i < RTLazyObserverCount; i++) {
        if (CFEqual(RTLazyNames[i], CFSTR("com.12233sjjs.relaxtune.changed"))) {
            matched++;
            RTLazyCallbacks[i](NULL, NULL, RTLazyNames[i], NULL, NULL);
        }
    }
    check(matched == 1, "one-main-settings-observer");
}
static void drain(void) {
    // No actual main run loop needed; preserve the queued reload->install order.
    while (RTLazyPending.count) {
        dispatch_block_t block = RTLazyPending.firstObject;
        [RTLazyPending removeObjectAtIndex:0]; RTLazyAsyncDrained++; block();
    }
}
static void notify(BOOL enabled, BOOL network, BOOL tcp) {
    unsigned syncs = RTLazySyncs, reads = RTLazyPreferenceReads;
    setPreferences(enabled, network, tcp); post();
    check(RTLazySyncs == syncs, "notification-defers-reload-to-main");
    drain();
    check(RTLazySyncs == syncs + 1 && RTLazyPreferenceReads > reads, "notification-reloads-real-settings");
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
static void cold(BOOL defaults, BOOL enabled, BOOL network, BOOL tcp) {
    if (defaults) RTLazyPreferences = @{}; else setPreferences(enabled, network, tcp);
    constructors();
    check(atomic_load(&RTEnabled) == enabled && atomic_load(&RTNetwork) == network &&
          atomic_load(&RTTCPNoDelay) == tcp, "cold-settings-values");
    installs(enabled && network, enabled && tcp, "cold-admission-matrix");
    check(RTLazyLookups == (unsigned)(enabled && tcp), "no-disabled-socket-lookup");
    check(enabled && tcp ? (void *)RTLazySocketEntry == RTLazyReplacement && RTLazyReplacement != NULL :
          RTLazySocketEntry == &RTLazyOriginalSocket, "cold-actual-socket-entry");
    check((currentIMP(0) != RTLazyOriginalIMPs[0]) == (enabled && network) &&
          (currentIMP(1) != RTLazyOriginalIMPs[1]) == (enabled && network), "cold-actual-url-imps");
    check(RTLazyObserverCount == 1 && RTLazyVisualCalls == 1, "app-retains-main-startup-wiring");
    configurations(enabled && network); sockets(enabled && tcp);
    for (unsigned i = 0; i < 3; i++) notify(enabled, network, tcp);
    installs(enabled && network, enabled && tcp, "repeated-notifications-no-install");
    check(RTLazyLookups == (unsigned)(enabled && tcp), "repeated-notifications-no-lookup");
}
static void lifecycle(BOOL networkFirst) {
    setPreferences(YES, NO, NO); constructors(); installs(0, 0, "initially-off-no-installs");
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
static void masterDisabled(void) {
    setPreferences(NO, YES, YES); constructors();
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
    setPreferences(YES, YES, YES); constructors();
    installs(0, 0, "process-guard-no-installs");
    RTLoadSettings(); // Exposed APIs must reject even when all flags are true.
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
        check(RTLazyRefreshCalls == 1, "springboard-notification-retains-refresh");
        check(RTLazyVisualCalls == 2, "springboard-notification-requests-visual-install");
    } else {
        check(RTLazyObserverCount == 0 && RTLazyVisualCalls == 0 && RTLazyRespringRegistrations == 0,
              "nonapp-no-main-startup");
    }
}
static void symbolRetry(void) {
    setPreferences(YES, YES, YES); RTLazySymbolAvailable = NO;
    constructors();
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
                @"notification_observers": @(RTLazyObserverCount) };
            NSData *data = [NSJSONSerialization dataWithJSONObject:sample options:0 error:NULL];
            printf("RT_LAZY_SAMPLE %s\n", [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding].UTF8String);
            printf("RT_LAZY_RESULT cases=1 checks=%u failures=%u\n", RTLazyChecks, RTLazyFailures);
            return RTLazyFailures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s\n", exception.description.UTF8String); return 2;
        }
    }
}
