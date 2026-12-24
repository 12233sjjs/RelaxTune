// Actual production Logos constructor/hooks precede this translation unit.
// Only public CA/identity/preferences/notification boundaries are isolated.
#define main RTLifecycleLegacyMain
#include "test_scroll_compatibility.m"
#undef main

static Method RTLifecycleMethods[7];
static IMP RTLifecycleOriginals[7];
static void snapshotMethods(void) {
    Class classes[] = {[CAAnimation class], [CASpringAnimation class], [CASpringAnimation class],
                       [CASpringAnimation class], [CASpringAnimation class], [CASpringAnimation class], [CALayer class]};
    SEL selectors[] = {@selector(setDuration:), @selector(setDuration:), @selector(setDamping:),
                       @selector(setStiffness:), @selector(setVelocity:), @selector(setInitialVelocity:),
                       @selector(addAnimation:forKey:)};
    for (unsigned i = 0; i < 7; i++) {
        RTLifecycleMethods[i] = class_getInstanceMethod(classes[i], selectors[i]);
        RTLifecycleOriginals[i] = method_getImplementation(RTLifecycleMethods[i]);
    }
}
static NSUInteger changedHooks(void) {
    NSUInteger count = 0;
    for (unsigned i = 0; i < 7; i++)
        count += method_getImplementation(RTLifecycleMethods[i]) != RTLifecycleOriginals[i];
    return count;
}
static NSUInteger addedPropertyParts(void) {
    return (class_getInstanceMethod([CAAnimation class], @selector(fcuOriginalDuration)) != NULL) +
        (class_getInstanceMethod([CAAnimation class], @selector(setFcuOriginalDuration:)) != NULL) +
        (class_getProperty([CAAnimation class], "fcuOriginalDuration") != NULL) +
        (class_getInstanceMethod([CASpringAnimation class], @selector(fcuSpringScaled)) != NULL) +
        (class_getInstanceMethod([CASpringAnimation class], @selector(setFcuSpringScaled:)) != NULL) +
        (class_getProperty([CASpringAnimation class], "fcuSpringScaled") != NULL);
}
// 40 checks per state; the same checks run even for incorrectly admitted mutants.
static void verifyState(BOOL hooksInstalled, BOOL admitted, BOOL allow, NSUInteger loads, NSUInteger files, NSUInteger thermalReads) {
    RTScrollExpectHooks = hooksInstalled;
    check(changedHooks() == (hooksInstalled ? 7u : 0u), "exact-installed-hook-count");
#ifdef RT_TEST_CURRENT_SNAPSHOT
    NSUInteger expectedPropertyParts = hooksInstalled ? 6u : 0u;
#else
    NSUInteger expectedPropertyParts = hooksInstalled ? 3u : 0u;
#endif
    check(addedPropertyParts() == expectedPropertyParts, "exact-added-property-count");
    check(RTScrollDarwinCount == (admitted ? 3u : 0u), "exact-darwin-observer-count");
    BOOL names = RTScrollDarwinCount == 3 &&
        [(__bridge NSString *)RTScrollDarwinNames[2] isEqualToString:@"com.12233sjjs.relaxtune.power"] &&
        [(__bridge NSString *)RTScrollDarwinNames[0] isEqualToString:@"com.12233sjjs.relaxtune.changed"] &&
        [(__bridge NSString *)RTScrollDarwinNames[1] isEqualToString:@Notify_Preferences];
    check(admitted ? names : RTScrollDarwinCount == 0, "original-darwin-notification-names");
    check(RTScrollPreferenceSyncs == loads, "exact-preferences-synchronize-count");
    check(RTScrollPreferenceReads == loads, "exact-preferences-value-read-count");
    check(RTScrollFileReads == files, "exact-fcu-plist-read-count");
    check(RTScrollFixtureThermalReads == thermalReads, "exact-thermal-read-count");
    check(RTScrollThermalSubscriptions == (admitted ? 1u : 0u) &&
          (RTFCUThermalObserver != nil) == admitted, "only-admitted-observes-thermal");
    check(RTScrollPowerSubscriptions == 0 && RTScrollFixturePowerReads == 0, "no-lpm-reads-or-observers");
    check((RTFCUPowerStateLock != nil) == admitted, "only-admitted-allocates-thermal-lock");
    exercise(@"opacity", !allow, [CABasicAnimation class], [CASpringAnimation class]);
    exercise(@"bounds.origin.y", YES, [CABasicAnimation class], [CASpringAnimation class]);
    for (Class cls in @[[CABasicAnimation class], [CASpringAnimation class]]) {
        CAPropertyAnimation *animation = property(cls, @"opacity");
        animation.duration = 3.25; animation.repeatCount = 2;
        CALayer *layer = [CALayer new]; [layer addAnimation:animation forKey:@"loop"];
        closeTo(animation.duration, 3.25, "repeat-original-duration-preserved");
        check(animation.durationWrites == (allow ? 2u : 1u), "repeat-original-setter-count");
        BOOL hasRecord = [animation respondsToSelector:@selector(fcuOriginalDuration)];
        check(hooksInstalled ? (hasRecord && animation.fcuOriginalDuration == nil) : !hasRecord,
              "repeat-record-consumed-or-never-installed");
        check(layer.addCalls == 1 && layer.lastAnimation == animation, "repeat-layer-forwarded-once");
    }
    check(!isRestoring, "repeat-tls-restored");
}
static void setPreference(NSString *key, id value, NSString *notification) {
    NSMutableDictionary *dict = [preferences mutableCopy]; dict[key] = value;
    preferences = dict; RTScrollPostDarwin(notification);
}
static void thermalEvent(NSProcessInfoThermalState value) {
    RTScrollFixtureThermal = value;
    [[NSNotificationCenter defaultCenter] postNotificationName:NSProcessInfoThermalStateDidChangeNotification object:nil];
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        @try {
            if (argc != 3 || strcmp(argv[1], "--case")) return 2;
            NSData *data = [[NSString stringWithUTF8String:argv[2]] dataUsingEncoding:NSUTF8StringEncoding];
            NSDictionary *input = [NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
            if (![input isKindOfClass:NSDictionary.class]) return 2;
            caseName = input[@"name"]; cases = 1;
            RTScrollFixtureBundleID = input[@"bundle"] == NSNull.null ? nil : input[@"bundle"];
            RTScrollFixtureHostID = input[@"host"] == NSNull.null ? nil : input[@"host"];
            RTScrollFixtureBundlePath = input[@"path"];
            RTScrollFixtureExecutable = input[@"executable"];
            BOOL admitted = [input[@"admitted"] boolValue], saving = [input[@"saving"] boolValue];
            BOOL engineEnabled = input[@"enabled"] ? [input[@"enabled"] boolValue] : YES;
            BOOL hooksInstalled = admitted && engineEnabled && !saving;
            BOOL whitelist = [input[@"whitelist"] boolValue], member = [input[@"member"] boolValue];
            BOOL malformed = [input[@"malformed"] boolValue];
            NSMutableDictionary *initial = [@{@"BalancedPower": @(saving), @"isEnabled": @(engineEnabled),
                @"disableSB": @NO, @"duration": @0.25, @"whitelistMode": @(whitelist)} mutableCopy];
            for (id identity in @[input[@"bundle"], input[@"host"]]) if ([identity isKindOfClass:NSString.class]) {
                initial[[@"Enable-" stringByAppendingString:identity]] = @(member);
                initial[[@"Disable-" stringByAppendingString:identity]] = @(member);
            }
            if (malformed) {
                initial[@"isEnabled"] = @[@YES];
                initial[@"disableSB"] = @{@"wrong": @YES};
                initial[@"duration"] = [NSNull null];
                initial[@"BalancedPower"] = @(NAN);
                initial[@"whitelistMode"] = @[@YES];
                initial[@"Enable-org.fixture"] = @[@YES];
            }
            preferences = initial;
            Method reader = class_getClassMethod([NSDictionary class], @selector(dictionaryWithContentsOfFile:));
            if (!reader) return 2;
            method_setImplementation(reader, (IMP)readPreferences);
            snapshotMethods();
            check(changedHooks() == 0 && addedPropertyParts() == 0, "clean-runtime-before-constructor");
            check(RTScrollDarwinCount == 0 && RTScrollPreferenceSyncs == 0 && RTScrollFileReads == 0 &&
                  RTScrollFixtureThermalReads == 0, "automatic-non-ui-startup-is-inert");
            RTScrollFixtureEnterApp = YES;
            RT_SCROLL_INSTALL();
            NSString *expectedID = input[@"resolved"] == NSNull.null ? nil : input[@"resolved"];
            check(bundleID == expectedID || [bundleID isEqualToString:expectedID], "host-bundle-resolution-preserved");
            check(isSpringBoard == admitted, "exact-existing-process-classification");
            id expectedPath = input[@"resolvedHostPath"];
            check(expectedPath == NSNull.null ? RTScrollFixtureResolvedHostPath == nil :
                  [RTScrollFixtureResolvedHostPath isEqualToString:expectedPath], "exact-host-bundle-path-resolution");
            check(admitted ? RTScrollThermalReadsAtRegistration == 1 : RTScrollThermalReadsAtRegistration == 0,
                  "thermal-read-before-registration");
            NSUInteger loads = admitted ? 1 : 0, files = loads, thermal = admitted ? 2 : 0;
            verifyState(hooksInstalled, admitted, admitted && engineEnabled && !saving, loads, files, thermal);
#ifdef RT_TEST_CURRENT_SNAPSHOT
            if (malformed) {
                NSUInteger baselineLoads = RTScrollPreferenceSyncs, baselineFiles = RTScrollFileReads;
                RTFCUConfig desktopConfig = RTFCUReadConfig();
                BOOL savedSpringBoard = isSpringBoard;
                NSString *savedBundleID = bundleID;
                isSpringBoard = NO; bundleID = @"org.fixture";
                RTFCUConfig appConfig = RTFCUReadConfig();
                RTFCULoadEngine(&appConfig);
                isSpringBoard = savedSpringBoard; bundleID = savedBundleID;
                BOOL rootsSafe = YES;
                NSDictionary *savedPreferences = preferences;
                for (id root in @[NSNull.null, @[], @"wrong-root"]) {
                    preferences = (id)root;
                    RTFCUConfig rootConfig = RTFCUReadConfig();
                    RTFCULoadEngine(&rootConfig);
                    rootsSafe = rootsSafe && rootConfig.enabled && rootConfig.listed &&
                        fabsf(rootConfig.multiplier - 0.65f) < 0.00001f;
                }
                preferences = nil;
                RTFCUConfig nilRootConfig = RTFCUReadConfig(); RTFCULoadEngine(&nilRootConfig);
                rootsSafe = rootsSafe && nilRootConfig.enabled && nilRootConfig.listed &&
                    fabsf(nilRootConfig.multiplier - 0.65f) < 0.00001f;
                preferences = (id)savedPreferences;
                BOOL durationsSafe = YES;
                NSArray *badDurations = @[@(NAN), @(INFINITY), @(-INFINITY), @0, @-1, @0.0005, @20.1];
                for (NSNumber *bad in badDurations) {
                    NSMutableDictionary *candidate = [savedPreferences mutableCopy]; candidate[@"duration"] = bad;
                    preferences = candidate;
                    RTFCUConfig candidateConfig = RTFCUReadConfig(); RTFCULoadEngine(&candidateConfig);
                    durationsSafe = durationsSafe && fabsf(candidateConfig.multiplier - 0.65f) < 0.00001f;
                }
                NSMutableDictionary *valid = [savedPreferences mutableCopy];
                for (NSNumber *number in @[@0.001, @0.65, @1.0, @20.0]) {
                    valid[@"duration"] = number; preferences = valid;
                    RTFCUConfig validConfig = RTFCUReadConfig(); RTFCULoadEngine(&validConfig);
                    float expected = number.floatValue < 0.65f ? 0.65f : number.floatValue;
                    durationsSafe = durationsSafe && fabsf(validConfig.multiplier - expected) < 0.00001f;
                }
                preferences = (id)savedPreferences;
                check(desktopConfig.enabled && desktopConfig.listed && !desktopConfig.saving && !desktopConfig.smart &&
                      fabsf(desktopConfig.multiplier - 0.65f) < 0.00001f &&
                      appConfig.enabled && !appConfig.listed &&
                      fabsf(appConfig.multiplier - 0.65f) < 0.00001f,
                      "malformed-pref-fallbacks");
                check(rootsSafe, "malformed-root-fallbacks");
                check(durationsSafe, "invalid-duration-fallbacks");
                BOOL finiteLegacyModes = YES;
                for (NSNumber *modeValue in @[@2.5, @-1]) {
                    NSMutableDictionary *modePreferences = [savedPreferences mutableCopy];
                    modePreferences[@"BalancedPower"] = modeValue; preferences = modePreferences;
                    settingsChanged(NULL, NULL, CFSTR("com.12233sjjs.relaxtune.power"), NULL, NULL);
                    finiteLegacyModes = finiteLegacyModes && RTFCUReadConfig().saving && !RTFCUReadConfig().smart;
                }
                preferences = (id)savedPreferences;
                settingsChanged(NULL, NULL, CFSTR("com.12233sjjs.relaxtune.power"), NULL, NULL);
                check(finiteLegacyModes && !RTFCUReadConfig().saving && !RTFCUReadConfig().smart,
                      "finite-mode-legacy-bool-preserved-nonfinite-defaulted");
                RTFCUConfig beforeThrow = RTFCUReadConfig();
                RTScrollFixtureThrowFileRead = YES;
                settingsChanged(NULL, NULL, CFSTR(Notify_Preferences), NULL, NULL);
                RTScrollFixtureThrowFileRead = NO;
                RTFCUConfig afterThrow = RTFCUReadConfig();
                check(beforeThrow.enabled == afterThrow.enabled && beforeThrow.listed == afterThrow.listed &&
                      beforeThrow.saving == afterThrow.saving && beforeThrow.smart == afterThrow.smart &&
                      beforeThrow.multiplier == afterThrow.multiplier,
                      "preference-exception-preserves-snapshot");
                NSMutableDictionary *repaired = [savedPreferences mutableCopy];
                repaired[@"isEnabled"] = @YES; repaired[@"disableSB"] = @NO;
                repaired[@"duration"] = @1.0; repaired[@"whitelistMode"] = @YES;
                preferences = repaired;
                settingsChanged(NULL, NULL, CFSTR(Notify_Preferences), NULL, NULL);
                check(fabsf(RTFCUReadConfig().multiplier - 1.0f) < 0.00001f,
                      "valid-preference-refresh-recovers");
                preferences = (id)savedPreferences;
                settingsChanged(NULL, NULL, CFSTR(Notify_Preferences), NULL, NULL);
                loads += RTScrollPreferenceSyncs - baselineLoads;
                files += RTScrollFileReads - baselineFiles;
            }
#endif
            // Both notifications and all manual mode transitions preserve admission.
            RTScrollPostDarwin(@"com.12233sjjs.relaxtune.network");
            RTScrollPostDarwin(@"com.12233sjjs.relaxtune.desktop");
            RTScrollPostDarwin(@"com.12233sjjs.relaxtune.enabled");
            setPreference(@"BalancedPower", @YES, @"com.12233sjjs.relaxtune.changed");
            loads += admitted; files += admitted; verifyState(hooksInstalled, admitted, NO, loads, files, thermal);
            setPreference(@"BalancedPower", @NO, @"com.12233sjjs.relaxtune.power");
            hooksInstalled = admitted && engineEnabled; loads += admitted;
            verifyState(hooksInstalled, admitted, hooksInstalled, loads, files, thermal);
            RTScrollFixtureLowPower = YES;
            [[NSNotificationCenter defaultCenter] postNotificationName:NSProcessInfoPowerStateDidChangeNotification object:nil];
            verifyState(hooksInstalled, admitted, hooksInstalled, loads, files, thermal);
            thermalEvent(NSProcessInfoThermalStateSerious); thermal += admitted;
            verifyState(hooksInstalled, admitted, NO, loads, files, thermal);
            thermalEvent(NSProcessInfoThermalStateCritical); thermal += admitted;
            verifyState(hooksInstalled, admitted, NO, loads, files, thermal);
            thermalEvent(NSProcessInfoThermalStateFair); thermal += admitted;
            verifyState(hooksInstalled, admitted, hooksInstalled, loads, files, thermal);
            setPreference(@"isEnabled", @NO, @Notify_Preferences);
            files += admitted; verifyState(hooksInstalled, admitted, NO, loads, files, thermal);
            setPreference(@"isEnabled", @YES, @Notify_Preferences);
            hooksInstalled = admitted; files += admitted;
            verifyState(hooksInstalled, admitted, admitted, loads, files, thermal);
            setPreference(@"disableSB", @YES, @Notify_Preferences); files += admitted;
            verifyState(hooksInstalled, admitted, NO, loads, files, thermal);
            setPreference(@"disableSB", @NO, @Notify_Preferences);
            files += admitted; verifyState(hooksInstalled, admitted, hooksInstalled, loads, files, thermal);
            NSDictionary *saved = [preferences copy];
            for (unsigned mode = 0; mode < 2; mode++) {
                NSMutableDictionary *dict = [preferences mutableCopy]; dict[@"BalancedPower"] = @(mode);
                dict[@"whitelistMode"] = @(!whitelist);
                for (id identity in @[input[@"bundle"], input[@"host"]]) if ([identity isKindOfClass:NSString.class]) {
                    dict[[@"Enable-" stringByAppendingString:identity]] = @(!member);
                    dict[[@"Disable-" stringByAppendingString:identity]] = @(!member);
                }
                preferences = dict; RTScrollPostDarwin(@"com.12233sjjs.relaxtune.changed");
                loads += admitted; files += admitted; verifyState(hooksInstalled, admitted, admitted && !mode, loads, files, thermal);
                check([preferences isEqualToDictionary:dict], "notifications-never-rewrite-preferences");
            }
            check(malformed ? [saved[@"duration"] isEqual:NSNull.null] :
                  ([saved[@"duration"] isEqual:@0.25] && [preferences[@"duration"] isEqual:@0.25]),
                  "saved-duration-never-migrated");
            printf("RT_FCU_LIFECYCLE cases=1 checks=%lu failures=%lu\n", (unsigned long)checks, (unsigned long)failures);
            return failures ? 1 : 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "UNEXPECTED_EXCEPTION %s: %s\n", exception.name.UTF8String, exception.reason.UTF8String);
            return 2;
        }
    }
}
