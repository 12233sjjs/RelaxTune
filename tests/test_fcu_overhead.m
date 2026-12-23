// Actual generated Logos code precedes this file in the runner translation unit.
// Reuse CA/Foundation stubs and setup; NEVER reimplement the hooked property.
#define main RTOverheadLegacyMain
#include "test_scroll_compatibility.m"
#undef main

#ifndef RT_OVERHEAD_BASELINE
#error Runner must identify the independently compiled baseline/current variant
#endif
static IMP RTOverheadGetterIMP, RTOverheadSetterIMP;
static BOOL RTOverheadCounting;
static NSUInteger RTOverheadGets, RTOverheadSets, RTOverheadNilSets;
static id RTOverheadGetter(id object, SEL selector) {
    if (RTOverheadCounting) RTOverheadGets++;
    return ((id (*)(id, SEL))RTOverheadGetterIMP)(object, selector);
}
static void RTOverheadSetter(id object, SEL selector, id value) {
    if (RTOverheadCounting) {
        if (value != nil) RTOverheadSets++; else RTOverheadNilSets++;
    }
    ((void (*)(id, SEL, id))RTOverheadSetterIMP)(object, selector, value);
}
static void RTOverheadInstallCounters(void) {
    Method getter = class_getInstanceMethod([CAAnimation class], @selector(fcuOriginalDuration));
    Method setter = class_getInstanceMethod([CAAnimation class], @selector(setFcuOriginalDuration:));
    if (!getter || !setter) [NSException raise:@"RTOverheadMissingProperty" format:@"Logos property absent"];
    RTOverheadGetterIMP = method_setImplementation(getter, (IMP)RTOverheadGetter);
    RTOverheadSetterIMP = method_setImplementation(setter, (IMP)RTOverheadSetter);
    if (!RTOverheadGetterIMP || !RTOverheadSetterIMP)
        [NSException raise:@"RTOverheadMissingIMP" format:@"actual IMP absent"];
}
// Only intercept the factory in duration cases, after the real constructor.
// Scope each window to a single setter on this thread. Neither setup, getters,
// nor worker activity on other threads can contribute to this count.
typedef struct { NSUInteger calls, boxes; } RTOverheadBoxCounts;
static __thread RTOverheadBoxCounts *RTOverheadBoxWindow;
static IMP RTOverheadNumberIMP;
static id RTOverheadNumberWithDouble(id cls, SEL selector, double value) {
    if (RTOverheadBoxWindow) RTOverheadBoxWindow->boxes++;
    return ((id (*)(id, SEL, double))RTOverheadNumberIMP)(cls, selector, value);
}
static void RTOverheadInstallBoxCounter(void) {
    Method factory = class_getClassMethod([NSNumber class], @selector(numberWithDouble:));
    if (!factory) [NSException raise:@"RTOverheadMissingFactory" format:@"numberWithDouble: absent"];
    RTOverheadNumberIMP = method_setImplementation(factory, (IMP)RTOverheadNumberWithDouble);
    if (!RTOverheadNumberIMP) [NSException raise:@"RTOverheadMissingIMP" format:@"factory IMP absent"];
}
static void RTOverheadBoxSet(RTOverheadBoxCounts *counts, CAAnimation *animation, double value) {
    counts->calls++;
    RTOverheadBoxWindow = counts;
    @try { animation.duration = value; }
    @finally { RTOverheadBoxWindow = NULL; }
}
static void RTOverheadBoxFinish(NSString *segment, RTOverheadBoxCounts counts, NSUInteger expected) {
    printf("RT_FCU_BOXES variant=%s case=%s segment=%s calls=%lu boxes=%lu\n",
           RT_OVERHEAD_BASELINE ? "baseline" : "current", caseName.UTF8String, segment.UTF8String,
           (unsigned long)counts.calls, (unsigned long)counts.boxes);
    check(counts.boxes == expected, "exact-box-request-count");
}
static void RTOverheadBegin(void) {
    RTOverheadGets = RTOverheadSets = RTOverheadNilSets = 0;
    RTOverheadCounting = YES;
}
static void RTOverheadEnd(NSString *segment, NSUInteger iterations,
                          NSUInteger gets, NSUInteger sets, NSUInteger nilSets) {
    // Freeze BEFORE assertion getters: assertions/setup must not inflate counts.
    RTOverheadCounting = NO;
    const NSUInteger getsSnapshot = RTOverheadGets, setsSnapshot = RTOverheadSets;
    const NSUInteger nilSetsSnapshot = RTOverheadNilSets;
    printf("RT_FCU_OPS variant=%s case=%s segment=%s iterations=%lu gets=%lu sets=%lu nilsets=%lu\n",
           RT_OVERHEAD_BASELINE ? "baseline" : "current", caseName.UTF8String, segment.UTF8String,
           (unsigned long)iterations, (unsigned long)getsSnapshot,
           (unsigned long)setsSnapshot, (unsigned long)nilSetsSnapshot);
    check(getsSnapshot == gets, "exact-get-count");
    check(setsSnapshot == sets, "exact-nonnil-set-count");
    check(nilSetsSnapshot == nilSets, "exact-nil-set-count");
}
static void RTOverheadMode(BOOL balanced, BOOL desktop, BOOL lowPower) {
    configure(0.4f, YES, YES, YES, desktop, NO);
    NSMutableDictionary *dict = [preferences mutableCopy];
    dict[@"BalancedPower"] = @(balanced); preferences = dict;
    RTScrollFixtureLowPower = lowPower;
    RTScrollFixtureThermal = NSProcessInfoThermalStateNominal;
    RTFCURefreshPowerState();
    settingsChanged(NULL, NULL, NULL, NULL, NULL);
}
static NSString *RTOverheadClassName(Class cls) {
    return cls == [CASpringAnimation class] ? @"spring" : @"basic";
}
static const NSUInteger RTOverheadFresh = 32, RTOverheadWrites = 4;
static void RTOverheadHot(BOOL spring, BOOL scroll, BOOL eligible) {
    BOOL hooklessApp = !RT_OVERHEAD_BASELINE && !scroll && !eligible;
    // Ordinary current Apps enter the actual ctor and must never acquire hooks.
    // Desktop cases still exercise the original installed-hook state machine.
    if (!hooklessApp) RTOverheadMode(!scroll && !eligible, scroll || eligible, NO);
    Class cls = spring ? [CASpringAnimation class] : [CABasicAnimation class];
    CALayer *layer = [CALayer new];
    NSMutableArray *animations = [NSMutableArray new];
    for (NSUInteger i = 0; i < RTOverheadFresh; i++)
        [animations addObject:property(cls, scroll ? @"bounds.origin.y" : @"opacity")];
    NSUInteger iterations = RTOverheadFresh * RTOverheadWrites;
    RTOverheadBegin();
    for (CAPropertyAnimation *animation in animations)
        for (NSUInteger j = 0; j < RTOverheadWrites; j++) {
            animation.duration = 3.25; [layer addAnimation:animation forKey:@"hot"];
        }
    NSUInteger gets = RT_OVERHEAD_BASELINE ? iterations :
        (eligible || hooklessApp ? 0 : iterations) +
        (!RT_OVERHEAD_BASELINE && scroll ? iterations : 0);
    NSUInteger nilSets = RT_OVERHEAD_BASELINE && !eligible ? iterations * (spring ? 2 : 1) : 0;
    RTOverheadEnd(RTOverheadClassName(cls), iterations, gets, eligible ? iterations : 0, nilSets);
    for (CAPropertyAnimation *animation in animations) {
        closeTo(animation.duration, eligible ? 3.25 * durationMulti : 3.25, "hot-duration-preserved");
        check(animation.durationWrites == RTOverheadWrites, "hot-original-setter-count");
        BOOL hasRecord = [animation respondsToSelector:@selector(fcuOriginalDuration)];
        check(hooklessApp ? !hasRecord : (hasRecord && (eligible ?
              animation.fcuOriginalDuration.doubleValue == 3.25 : animation.fcuOriginalDuration == nil)),
              "hot-record-semantics");
        check(!spring || ((CASpringAnimation *)animation).springDurationWrites == RTOverheadWrites,
              "hot-superclass-forward-count");
    }
    check(layer.addCalls == iterations && layer.lastAnimation == animations.lastObject &&
          [layer.lastKey isEqualToString:@"hot"], "hot-layer-forwarding");
    check(!isRestoring, "hot-tls-unchanged");
}
static void RTOverheadRepeat(float repeat, double original) {
    RTOverheadMode(NO, YES, NO);
    BOOL restore = repeat > 0;
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]]) {
        CAPropertyAnimation *animation = property(cls, @"opacity");
        animation.repeatCount = repeat;
        CALayer *layer = [CALayer new];
        RTOverheadBegin();
        animation.duration = original;
        [layer addAnimation:animation forKey:@"repeat"];
        RTOverheadEnd(RTOverheadClassName(cls), 1, RT_OVERHEAD_BASELINE || restore ? 1 : 0, 1, restore ? 1 : 0);
        closeTo(animation.duration, restore ? original : original * durationMulti, "repeat-duration-semantics");
        check(animation.durationWrites == (restore ? 2u : 1u),
              original == 0 ? "zero-original-restored" : "repeat-original-setter-count");
        check(restore ? animation.fcuOriginalDuration == nil : animation.fcuOriginalDuration.doubleValue == original,
              "repeat-record-semantics");
        check(layer.addCalls == 1 && layer.lastAnimation == animation && [layer.lastKey isEqualToString:@"repeat"],
              "repeat-layer-forwarding");
        check(!isRestoring, "repeat-tls-unchanged");
        // A second add may read, but must never restore a consumed record twice.
        RTOverheadBegin(); [layer addAnimation:animation forKey:@"again"];
        RTOverheadEnd([RTOverheadClassName(cls) stringByAppendingString:@"-again"], 1,
                      RT_OVERHEAD_BASELINE || restore ? 1 : 0, 0, 0);
        check(animation.durationWrites == (restore ? 2u : 1u) && layer.addCalls == 2,
              "repeat-record-consumed-once");
    }
}
static void RTOverheadExternal(void) {
    // This case runs in a fresh process: no eligible FCU setDuration ever ran.
    // A process-ever-record shortcut would incorrectly skip this external record.
    RTOverheadMode(YES, NO, NO);
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]]) {
        CAPropertyAnimation *animation = property(cls, @"opacity");
        animation.duration = 9.0;
        animation.fcuOriginalDuration = @7.25;
        animation.repeatCount = 2;
        CALayer *layer = [CALayer new];
        RTOverheadBegin(); [layer addAnimation:animation forKey:@"external"];
        RTOverheadEnd(RTOverheadClassName(cls), 1, 1, 0, 1);
        closeTo(animation.duration, 7.25, "external-record-restored");
        check(animation.fcuOriginalDuration == nil && animation.durationWrites == 2, "external-record-consumed");
        check(layer.addCalls == 1 && layer.lastAnimation == animation, "external-layer-forwarding");
        check(!isRestoring, "external-tls-unchanged");
    }
}
static void RTOverheadStale(NSString *mode) {
    BOOL desktopSaving = [mode isEqualToString:@"desktop-saving"];
    BOOL thermal = [mode isEqualToString:@"thermal"];
    BOOL scroll = [mode isEqualToString:@"scroll"];
    // .15 saving keeps cool desktop eligible; .17 requires normal desktop.
    // For a mode-only transition, .15 uses App off->on, .17 desktop normal->saving.
    BOOL desktop = !RT_OVERHEAD_BASELINE || ![mode isEqualToString:@"balanced"];
    BOOL initialMode = RT_OVERHEAD_BASELINE && (desktopSaving || thermal);
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]]) {
        RTOverheadMode(initialMode, desktop, NO);
        CAPropertyAnimation *animation = property(cls, @"opacity");
        animation.duration = 3.25;
        check(animation.fcuOriginalDuration.doubleValue == 3.25, "stale-old-record-created");
        closeTo(animation.duration, 3.25 * durationMulti, "stale-old-duration-scaled");
        if (scroll) animation.keyPath = @"bounds.origin.x";
        else if ([mode isEqualToString:@"disabled"]) {
            if (RT_OVERHEAD_BASELINE) configure(0.4f, NO, YES, YES, YES, NO);
            else configure(1.0f, YES, YES, YES, YES, NO); // old record must clear at native-speed transition
        }
        else if ([mode isEqualToString:@"unlisted"]) configure(0.4f, YES, YES, YES, YES, YES);
        else if (thermal) {
            RTScrollFixtureThermal = NSProcessInfoThermalStateSerious;
            RTFCURefreshPowerState();
        } else if (desktopSaving) {
            // Old .15: its desktop LPM gate. Current: manual saving, LPM is OFF.
            RTOverheadMode(YES, YES, RT_OVERHEAD_BASELINE);
        } else {
            RTOverheadMode(YES, desktop, NO);
        }
        animation.repeatCount = 2;
        CALayer *layer = [CALayer new];
        BOOL spring = cls == [CASpringAnimation class];
        RTOverheadBegin();
        animation.duration = 5.5;
        [layer addAnimation:animation forKey:@"new-native"];
        RTOverheadEnd(RTOverheadClassName(cls), 1,
                      RT_OVERHEAD_BASELINE ? 1 : 2, 0,
                      RT_OVERHEAD_BASELINE && spring ? 2 : 1);
        closeTo(animation.duration, 5.5, "suppressed-repeat-keeps-new-native-duration");
        check(animation.fcuOriginalDuration == nil && animation.durationWrites == 2,
              "suppressed-old-record-cleared");
        check(layer.addCalls == 1 && layer.lastAnimation == animation && [layer.lastKey isEqualToString:@"new-native"],
              "stale-layer-forwarding");
        check(!isRestoring, "stale-tls-unchanged");
    }
}
static void RTOverheadDeferredRepeat(BOOL cached) {
    RTOverheadMode(NO, YES, NO);
    const double original = cached ? 0.30 : 3.25;
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]]) {
        CAPropertyAnimation *animation = property(cls, @"opacity");
        CALayer *layer = [CALayer new];
        RTOverheadBoxCounts counts = {0};
        RTOverheadBegin();
        if (cached) RTOverheadBoxSet(&counts, animation, original);
        else animation.duration = original;
        [layer addAnimation:animation forKey:@"once"];
        RTOverheadEnd(RTOverheadClassName(cls), 1, RT_OVERHEAD_BASELINE ? 1 : 0, 1, 0);
        if (cached) RTOverheadBoxFinish(RTOverheadClassName(cls), counts, RT_OVERHEAD_BASELINE);
        check(animation.duration == original * durationMulti, "deferred-first-add-scaled");
        check(animation.fcuOriginalDuration != nil && animation.fcuOriginalDuration.doubleValue == original,
              "deferred-first-add-keeps-record");
        check(animation.durationWrites == 1 && layer.addCalls == 1, "deferred-first-forward-once");
        animation.repeatCount = 2;
        RTOverheadBegin();
        [layer addAnimation:animation forKey:@"later-repeat"];
        RTOverheadEnd([RTOverheadClassName(cls) stringByAppendingString:@"-later"], 1, 1, 0, 1);
        check(animation.duration == original, "deferred-repeat-restores-pending-original");
        check(animation.fcuOriginalDuration == nil && animation.durationWrites == 2,
              "deferred-repeat-consumes-record");
        check(layer.addCalls == 2 && layer.lastAnimation == animation &&
              [layer.lastKey isEqualToString:@"later-repeat"], "deferred-repeat-forward-once");
        check(!isRestoring, "deferred-repeat-tls-unchanged");
    }
}
// No tolerance: even one ULP of rounding onto a common value is a failure.
static const double RTOverheadCommon[] = {0.25, 0.30, 0.35, 0.5, 0.2, 0.4};
static BOOL RTOverheadExact(double actual, double expected) {
    if (isnan(expected)) return isnan(actual);
    return actual == expected && signbit(actual) == signbit(expected);
}
static void RTOverheadDurationSample(RTOverheadBoxCounts *counts, BOOL spring, double value, BOOL edge) {
    Class cls = spring ? [CASpringAnimation class] : [CABasicAnimation class];
    CAPropertyAnimation *animation = property(cls, @"opacity");
    CALayer *layer = [CALayer new];
    animation.repeatCount = 2;
    NSUInteger before = counts->boxes;
    RTOverheadBoxSet(counts, animation, value);
    NSNumber *record = animation.fcuOriginalDuration;
    check(record && RTOverheadExact(record.doubleValue, value), "duration-exact-original-record");
    check(animation.durationWrites == 1 && RTOverheadExact(animation.duration, value * durationMulti),
          "duration-exact-scaled-once");
    if (edge) check(counts->boxes == before + 1, "edge-needs-ordinary-boxing");
    [layer addAnimation:animation forKey:@"repeat"];
    BOOL restored = RTOverheadExact(animation.duration, value) && !animation.fcuOriginalDuration &&
                    animation.durationWrites == 2 && layer.addCalls == 1 && layer.lastAnimation == animation &&
                    !isRestoring;
    [layer addAnimation:animation forKey:@"again"];
    check(restored && animation.durationWrites == 2 && layer.addCalls == 2 && !animation.fcuOriginalDuration &&
          RTOverheadExact(animation.duration, value) && !isRestoring, "duration-exact-repeat-restored-once");
    if (edge) check(layer.lastAnimation == animation && [layer.lastKey isEqualToString:@"again"],
                    "edge-repeat-forwarded-again");
    if (spring) check(((CASpringAnimation *)animation).springDurationWrites == 2,
                      "duration-spring-forward-and-restore-once");
}
static void RTOverheadDurations(BOOL spring, BOOL cached) {
    RTOverheadMode(NO, YES, NO);
    const double fallback[] = {3.25, 0.0, -1.25, (double)0.30f};
    RTOverheadBoxCounts counts = {0};
    for (NSUInteger i = 0; i < (cached ? 6 : 4); i++)
        RTOverheadDurationSample(&counts, spring, cached ? RTOverheadCommon[i] : fallback[i], NO);
    check(counts.calls == (cached ? 6 : 4), "duration-setter-count");
    RTOverheadBoxFinish(spring ? @"spring" : @"basic", counts, !cached ? 4 : (RT_OVERHEAD_BASELINE ? 6 : 0));
}
static void RTOverheadExactness(void) {
    RTOverheadMode(NO, YES, NO);
    RTOverheadBoxCounts counts = {0};
    for (NSUInteger i = 0; i < 6; i++) {
        RTOverheadDurationSample(&counts, NO, nextafter(RTOverheadCommon[i], -INFINITY), YES);
        RTOverheadDurationSample(&counts, YES, nextafter(RTOverheadCommon[i], INFINITY), YES);
    }
    RTOverheadDurationSample(&counts, NO, -0.0, YES);
    RTOverheadDurationSample(&counts, YES, NAN, YES);
    check(counts.calls == 14, "edge-setter-count");
    RTOverheadBoxFinish(@"edges", counts, 14);
}
// Both threads alternate the four ctor records and their two neighbors. Keep
// checks and property counters off the worker; publish results via pthread_join.
typedef struct {
    BOOL spring;
    RTOverheadBoxCounts counts;
    NSUInteger scaled[4], recorded[4], restored[4], forwarded[4], requests[4];
} RTOverheadWorker;
static void *RTOverheadMixed(void *context) {
    RTOverheadWorker *worker = context;
    @autoreleasepool {
        Class cls = worker->spring ? [CASpringAnimation class] : [CABasicAnimation class];
        CAPropertyAnimation *animation = property(cls, @"opacity");
        CALayer *layer = [CALayer new];
        animation.repeatCount = 2;
        for (NSUInteger round = 0; round < 16; round++) {
            BOOL neighbor = round % 2 != 0;
            for (NSUInteger i = 0; i < 4; i++) {
                double value = RTOverheadCommon[i];
                if (neighbor) value = nextafter(value, round % 4 == 1 ? -INFINITY : INFINITY);
                NSUInteger before = worker->counts.boxes;
                RTOverheadBoxSet(&worker->counts, animation, value);
                if (worker->counts.boxes - before == (RT_OVERHEAD_BASELINE || neighbor ? 1u : 0u))
                    worker->requests[i]++;
                if (animation.duration == value * durationMulti) worker->scaled[i]++;
                NSNumber *record = animation.fcuOriginalDuration;
                BOOL valid = record && record.doubleValue == value;
#if !RT_OVERHEAD_BASELINE
                if (!neighbor) valid = valid && record == RTFCUCommonOriginalDurations[i];
#endif
                if (valid) worker->recorded[i]++;
                [layer addAnimation:animation forKey:@"mixed"];
                if (animation.duration == value && !animation.fcuOriginalDuration && !isRestoring)
                    worker->restored[i]++;
                NSUInteger writes = 2 * worker->counts.calls;
                if (animation.durationWrites == writes && layer.addCalls == worker->counts.calls &&
                    (!worker->spring || ((CASpringAnimation *)animation).springDurationWrites == writes))
                    worker->forwarded[i]++;
            }
        }
    }
    return NULL;
}
static void RTOverheadConcurrent(void) {
    RTOverheadMode(NO, YES, NO);
    RTOverheadWorker workers[2] = {{.spring = NO}, {.spring = YES}};
    pthread_t thread;
    int created = pthread_create(&thread, NULL, RTOverheadMixed, &workers[1]);
    check(created == 0, "duration-worker-created");
    if (created != 0) return;
    RTOverheadMixed(&workers[0]);
    int joined = pthread_join(thread, NULL);
    check(joined == 0, "duration-worker-joined");
    if (joined != 0) return;
    RTOverheadBoxCounts total = {0};
    for (NSUInteger n = 0; n < 2; n++) {
        RTOverheadWorker *worker = &workers[n];
        check(worker->counts.calls == 64, "duration-worker-setters");
        total.calls += worker->counts.calls;
        total.boxes += worker->counts.boxes;
        for (NSUInteger i = 0; i < 4; i++) {
            check(worker->requests[i] == 16, "duration-mixed-box-per-input");
            check(worker->scaled[i] == 16, "duration-mixed-scaled-once");
            check(worker->recorded[i] == 16, "duration-mixed-exact-record");
            check(worker->restored[i] == 16, "duration-mixed-exact-restore");
            check(worker->forwarded[i] == 16, "duration-mixed-forward-count");
        }
    }
    check(!isRestoring && !RTOverheadBoxWindow, "duration-mixed-parent-tls");
    RTOverheadBoxFinish(@"mixed", total, RT_OVERHEAD_BASELINE ? 128 : 64);
}
static void RTOverheadNilAnimation(void) {
    RTOverheadMode(NO, YES, NO);
    CALayer *layer = [CALayer new];
    RTOverheadBegin(); [layer addAnimation:nil forKey:nil];
    RTOverheadEnd(@"nil", 1, 0, 0, 0);
    check(layer.addCalls == 1 && layer.lastAnimation == nil && layer.lastKey == nil,
          "nil-animation-forwarded-unchanged");
    check(!isRestoring, "nil-animation-tls-unchanged");
}
static void RTOverheadRun(NSString *name) {
    caseName = name; cases++;
    if ([name isEqualToString:@"app-basic"]) RTOverheadHot(NO, NO, NO);
    else if ([name isEqualToString:@"app-spring"]) RTOverheadHot(YES, NO, NO);
    else if ([name isEqualToString:@"scroll-basic"]) RTOverheadHot(NO, YES, NO);
    else if ([name isEqualToString:@"scroll-spring"]) RTOverheadHot(YES, YES, NO);
    else if ([name isEqualToString:@"eligible-basic"]) RTOverheadHot(NO, NO, YES);
    else if ([name isEqualToString:@"eligible-spring"]) RTOverheadHot(YES, NO, YES);
    else if ([name isEqualToString:@"repeat-zero"]) RTOverheadRepeat(0, 3.25);
    else if ([name isEqualToString:@"repeat-negative"]) RTOverheadRepeat(-2, 3.25);
    else if ([name isEqualToString:@"repeat-nan"]) RTOverheadRepeat(NAN, 3.25);
    else if ([name isEqualToString:@"repeat-infinite"]) RTOverheadRepeat(INFINITY, 3.25);
    else if ([name isEqualToString:@"repeat-negative-infinite"]) RTOverheadRepeat(-INFINITY, 3.25);
    else if ([name isEqualToString:@"repeat-positive"]) RTOverheadRepeat(2, 3.25);
    else if ([name isEqualToString:@"zero-original"]) RTOverheadRepeat(2, 0);
    else if ([name isEqualToString:@"external-first"]) RTOverheadExternal();
    else if ([name isEqualToString:@"stale-balanced"]) RTOverheadStale(@"balanced");
    else if ([name isEqualToString:@"stale-desktop-saving"]) RTOverheadStale(@"desktop-saving");
    else if ([name isEqualToString:@"stale-scroll"]) RTOverheadStale(@"scroll");
    else if ([name isEqualToString:@"stale-disabled"]) RTOverheadStale(@"disabled");
    else if ([name isEqualToString:@"stale-unlisted"]) RTOverheadStale(@"unlisted");
    else if ([name isEqualToString:@"stale-thermal"]) RTOverheadStale(@"thermal");
    else if ([name isEqualToString:@"nonrepeat-to-repeat"]) RTOverheadDeferredRepeat(NO);
    else if ([name isEqualToString:@"duration-cache-basic"]) RTOverheadDurations(NO, YES);
    else if ([name isEqualToString:@"duration-cache-spring"]) RTOverheadDurations(YES, YES);
    else if ([name isEqualToString:@"duration-fallback-basic"]) RTOverheadDurations(NO, NO);
    else if ([name isEqualToString:@"duration-fallback-spring"]) RTOverheadDurations(YES, NO);
    else if ([name isEqualToString:@"duration-exactness"]) RTOverheadExactness();
    else if ([name isEqualToString:@"duration-cache-deferred-repeat"]) RTOverheadDeferredRepeat(YES);
    else if ([name isEqualToString:@"duration-cache-concurrent"]) RTOverheadConcurrent();
    else if ([name isEqualToString:@"nil-animation"]) RTOverheadNilAnimation();
    // Retain the existing semantic/TLS assertions with counters OFF. The worker
    // thread never races global counter increments or counter-window toggles.
    else if ([name isEqualToString:@"legacy-restore-exception"]) exceptionRestore();
    else if ([name isEqualToString:@"legacy-nested-restore"]) nestedRestore();
    else if ([name isEqualToString:@"legacy-tls-isolation"]) tlsIsolation();
    else [NSException raise:@"RTOverheadUnknownCase" format:@"%@", name];
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        @try {
            if (argc != 3 || strcmp(argv[1], "--case") != 0)
                [NSException raise:@"RTOverheadUsage" format:@"one fresh process per --case NAME"];
            Method reader = class_getClassMethod([NSDictionary class], @selector(dictionaryWithContentsOfFile:));
            if (!reader) [NSException raise:@"RTOverheadMissingReader" format:@"Foundation reader missing"];
            method_setImplementation(reader, (IMP)readPreferences);
            NSString *selected = [NSString stringWithUTF8String:argv[2]];
            BOOL appCase = [selected hasPrefix:@"app-"];
            RTScrollFixtureBundleID = appCase ? @"org.fixture" : @"com.apple.springboard";
            preferences = @{@"BalancedPower": @(appCase)}; RTScrollFixtureEnterApp = YES;
            RT_SCROLL_INSTALL();
            if (!appCase || RT_OVERHEAD_BASELINE ||
                class_getInstanceMethod([CAAnimation class], @selector(fcuOriginalDuration)))
                RTOverheadInstallCounters();
            if ([selected hasPrefix:@"duration-"]) RTOverheadInstallBoxCounter();
            RTOverheadRun(selected);
            printf("RT_FCU_OVERHEAD_RESULT variant=%s cases=%lu checks=%lu failures=%lu\n",
                   RT_OVERHEAD_BASELINE ? "baseline" : "current", (unsigned long)cases,
                   (unsigned long)checks, (unsigned long)failures);
            return failures ? 1 : 0;
        } @catch (NSException *exception) {
            RTOverheadCounting = NO;
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s: %s\n", exception.name.UTF8String, exception.reason.UTF8String);
            return 2;
        }
    }
}
