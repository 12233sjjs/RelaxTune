/* Boundary harness for copied actual FCU admission logic. No animation setter
 * logic is duplicated. Global noncapturing Blocks need no Blocks copy/runtime. */
#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <pthread.h>
typedef bool BOOL;
#define YES true
#define NO false
#define RTBalancedAllowsAnimation RTUnderlyingBalancedAllowsAnimation
#include "BalancedPowerPolicy.h"
#undef RTBalancedAllowsAnimation
static _Thread_local bool RTTestMainThread;
static bool raceAfterSnapshot;
static void RTTestPublishAfterSnapshot(void);
static bool RTBalancedAllowsAnimation(bool saving, bool desktop, bool constrained) {
    bool result = RTUnderlyingBalancedAllowsAnimation(saving, desktop, constrained);
    if (raceAfterSnapshot && RTTestMainThread) {
        raceAfterSnapshot = false;
        RTTestPublishAfterSnapshot();
    }
    return result;
}
#ifndef __APPLE__
void *_NSConcreteGlobalBlock[32];
#endif
typedef void (^RTTestBlock)(void);
static RTTestBlock blocks[2048];
static unsigned queued, dispatched, peak, installs, initializations, failures;
static pthread_mutex_t queueLock = PTHREAD_MUTEX_INITIALIZER;
static void check(bool value, const char *name) {
    if (!value) { ++failures; fprintf(stderr, "ASSERTION_FAILED %s\n", name); }
}
static int dispatch_get_main_queue(void) { return 1; }
static void dispatch_async(int queue, RTTestBlock block) {
    if (queue != 1) abort();
    pthread_mutex_lock(&queueLock);
    if (queued >= sizeof(blocks) / sizeof(blocks[0])) abort();
    blocks[queued++] = block; ++dispatched;
    if (queued > peak) peak = queued;
    pthread_mutex_unlock(&queueLock);
}
static void RTFCUInitializeCommonOriginalDurations(void) { ++initializations; }
static void RTTestInstall(void) {
    check(RTTestMainThread, "install-only-on-main"); ++installs;
}
/* ACTUAL_SOURCE */
static void RTTestPublishAfterSnapshot(void) {
    atomic_store(&RTFCUPowerConstrained, false);
    bool previous = RTTestMainThread;
    RTTestMainThread = false;
    RTFCUEnsureHooksForCurrentConfig();
    RTTestMainThread = previous;
}
static void drainOne(void) {
    pthread_mutex_lock(&queueLock);
    if (!queued) { pthread_mutex_unlock(&queueLock); return; }
    RTTestBlock block = blocks[0];
    memmove(blocks, blocks + 1, (--queued) * sizeof(blocks[0]));
    pthread_mutex_unlock(&queueLock);
    RTTestMainThread = true; block(); RTTestMainThread = false;
}
static void drain(void) { while (queued) drainOne(); }
static void *burst(void *ignored) {
    (void)ignored;
    for (unsigned i = 0; i < 128; ++i) RTFCUEnsureHooksForCurrentConfig();
    return NULL;
}
int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const char *name = argv[1];
    RTFCUConfig config = { .multiplier = 0.65f, .enabled = true, .listed = true };
    isSpringBoard = true;
    atomic_store(&RTFCUPowerConstrained, false);
    atomic_store(&RTFCUSettings, config);
    bool inactive = true;
    if (!strcmp(name,"disabled")) config.enabled = false;
    else if (!strcmp(name,"saving")) config.saving = true;
    else if (!strcmp(name,"unlisted")) config.listed = false;
    else if (!strcmp(name,"unity")) config.multiplier = 1.0f;
    else if (!strcmp(name,"thermal")) atomic_store(&RTFCUPowerConstrained, true);
    else if (!strcmp(name,"not-desktop")) isSpringBoard = false;
#if !RT_QUEUE_BASELINE
    else if (!strcmp(name,"smart-fair")) {
        config.smart = true;
        atomic_store(&RTFCUPowerConstrained, RTFCUFair);
    }
#endif
    else inactive = false;
    atomic_store(&RTFCUSettings, config);
    if (inactive) {
        burst(NULL);
        check(dispatched == (RT_QUEUE_BASELINE ? 128u : 0u), "inactive-zero-queued");
        drain(); check(installs == 0, "inactive-no-install");
    } else if (!strcmp(name,"burst") || !strcmp(name,"concurrent-burst")) {
        unsigned expected = RT_QUEUE_BASELINE ? 128u : 1u;
        if (!strcmp(name,"concurrent-burst")) {
            pthread_t threads[8]; expected = RT_QUEUE_BASELINE ? 1024u : 1u;
            for (unsigned i=0; i<8; ++i) if (pthread_create(threads+i, NULL, burst, NULL)) abort();
            for (unsigned i=0; i<8; ++i) if (pthread_join(threads[i], NULL)) abort();
        } else burst(NULL);
        check(queued == expected && peak == expected, "bounded-one-pending");
        drain(); check(installs == 1 && initializations == 1, "install-exact-once");
    } else if (!strcmp(name,"recheck-disabled") || !strcmp(name,"recheck-thermal") || !strcmp(name,"reenable")) {
        RTFCUEnsureHooksForCurrentConfig(); check(queued == 1, "active-request-queued");
        if (!strcmp(name,"recheck-disabled")) config.enabled = false;
        else atomic_store(&RTFCUPowerConstrained, true);
        atomic_store(&RTFCUSettings, config);
        drain(); check(installs == 0 && initializations == 0, "latest-state-no-install");
        if (!strcmp(name,"reenable")) {
            atomic_store(&RTFCUPowerConstrained, false);
            RTFCUEnsureHooksForCurrentConfig(); check(queued == 1, "reenable-queues-later");
            drain(); check(installs == 1, "reenable-installs");
        }
#if !RT_QUEUE_BASELINE
    } else if (!strcmp(name,"smart-recheck-recover")) {
        config.smart = true;
        atomic_store(&RTFCUSettings, config);
        RTFCUEnsureHooksForCurrentConfig(); check(queued == 1, "smart-nominal-queued");
        atomic_store(&RTFCUPowerConstrained, RTFCUFair);
        drain(); check(installs == 0, "smart-rechecks-fair");
        atomic_store(&RTFCUPowerConstrained, RTFCUNominal);
        RTFCUEnsureHooksForCurrentConfig(); drain();
        check(installs == 1 && initializations == 1, "smart-recovery-installs");
    } else if (!strcmp(name,"performance-fair")) {
        atomic_store(&RTFCUPowerConstrained, RTFCUFair);
        RTFCUEnsureHooksForCurrentConfig(); drain();
        check(installs == 1, "performance-fair-installs");
#endif
    } else if (!strcmp(name,"installed")) {
        RTFCUEnsureHooksForCurrentConfig(); drain();
        unsigned before = dispatched; burst(NULL);
        check(dispatched == before && queued == 0, "installed-zero-queued");
        drain(); check(installs == 1, "installed-idempotent");
    } else if (!strcmp(name,"main-first") || !strcmp(name,"main-recheck-race")) {
        bool racing = !strcmp(name,"main-recheck-race");
        if (racing) RTFCUEnsureHooksForCurrentConfig();
        RTTestMainThread = true; RTFCUEnsureHooksForCurrentConfig(); RTTestMainThread = false;
        drain(); check(installs == 1 && initializations == 1, "main-idempotent");
        check(dispatched == (racing ? 1u : 0u), "main-no-unneeded-queue");
    } else if (!strcmp(name,"after-snapshot")) {
        RTFCUEnsureHooksForCurrentConfig();
        atomic_store(&RTFCUPowerConstrained, true); raceAfterSnapshot = true;
        drainOne();
        check(installs == 0 && queued == 1, "racing-publication-followup");
        drain(); check(installs == 1 && initializations == 1, "latest-publication-installs");
    } else { check(false, "known-case"); }
    printf("RT_QUEUE_RESULT case=%s baseline=%d queued=%u dispatched=%u peak=%u installs=%u failures=%u\n",
           name, RT_QUEUE_BASELINE, queued, dispatched, peak, installs, failures);
    return failures ? 1 : 0;
}
