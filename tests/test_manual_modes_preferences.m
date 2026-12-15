// Compiled after verbatim RTRead/RTWrite + getter/setter extracted from the
// current production RootController.m. This file never implements those paths.
@implementation PSSpecifier
- (id)propertyForKey:(NSString *)key { return self.properties[key]; }
@end
static unsigned RTModeChecks, RTModeFailures;
static void modeCheck(BOOL okay, const char *name) {
    RTModeChecks++;
    if (!okay) { RTModeFailures++; fprintf(stderr, "ASSERTION_FAILED preferences=%s\n", name); }
}
int main(void) {
    @autoreleasepool {
        RTRootController *controller = [RTRootController new];
        PSSpecifier *specifier = [PSSpecifier new];
        NSArray *values = @[NSNull.null, @NO, @YES, @0, @1, @2, @(-1), @(NAN), @"true", @"invalid", @[], @{}];
        for (id value in values) {
            specifier.properties = @{@"key": @"BalancedPower", @"default": @NO};
            NSMutableDictionary *saved = [@{@"unrelated": @[@1, @2]} mutableCopy];
            if (value != NSNull.null) saved[@"BalancedPower"] = value;
            RTModeStore = [saved copy]; unsigned reads = RTModeReads, syncs = RTModeSyncs;
            id result = [controller readPreferenceValue:specifier];
            int expected = [value isEqual:@2] ? 2 : ([value isKindOfClass:NSNumber.class] && [value boolValue]);
            modeCheck([result isKindOfClass:NSNumber.class] && [result isEqual:@(expected)], "mode-getter-normalizes-to-bool");
            modeCheck([RTModeStore isEqualToDictionary:saved], "getter-keeps-saved-value-unmodified");
            modeCheck(RTModeReads == reads + 1 && RTModeSyncs == syncs + 1, "getter-uses-actual-preference-provider-once");
            modeCheck(RTModeWrites == 0 && RTModePosts == 0, "getter-never-writes-or-notifies");
        }
        for (id value in values) {
            specifier.properties = @{@"key": @"Unrelated", @"default": @9};
            RTModeStore = value == NSNull.null ? @{} : @{@"Unrelated": value};
            id result = [controller readPreferenceValue:specifier];
            modeCheck(result == (value == NSNull.null ? specifier.properties[@"default"] : value), "nonmode-getter-preserves-object-or-default");
            modeCheck(RTModeWrites == 0 && RTModePosts == 0, "nonmode-getter-never-writes");
        }
        // Exercise the actual routed setter, not a fixture reimplementation.
        for (id value in @[@0, @1, @NO, @YES, @2]) {
            specifier.properties = @{@"key": @"BalancedPower", @"default": @NO};
            RTModeStore = @{@"ZombieReap": @YES, @"HighRefresh": @YES, @"unrelated": @17};
            unsigned writes = RTModeWrites, syncs = RTModeSyncs, posts = RTModePosts;
            [controller setPreferenceValue:value specifier:specifier];
            modeCheck([RTModeStore[@"BalancedPower"] isEqual:value], "setter-saves-selected-mode");
            modeCheck(RTModeWrites == writes + 1 && RTModeSyncs == syncs + 1 && RTModePosts == posts + 1, "setter-persists-and-notifies-once");
            modeCheck([RTModeStore isEqualToDictionary:@{@"BalancedPower": value, @"ZombieReap": @YES, @"HighRefresh": @YES, @"unrelated": @17}], "setter-does-not-migrate-other-preferences");
        }
        NSDictionary *routes = @{@"BalancedPower": @"power", @"Enabled": @"enabled",
            @"Network": @"network", @"TCPNoDelay": @"network", @"ZombieReap": @"desktop",
            @"ReduceHomeScreenFade": @"desktop", @"AnimationExcludedApps": @"desktop", @"Unknown": @"changed"};
        for (NSString *key in routes) {
            specifier.properties = @{@"key": key};
            unsigned writes = RTModeWrites, posts = RTModePosts, syncs = RTModeSyncs;
            id value = [key isEqualToString:@"AnimationExcludedApps"] ? @[@"com.test.app"] : @YES;
            [controller setPreferenceValue:value specifier:specifier];
            modeCheck(RTModeWrites == writes + 1 && RTModePosts == posts + 1 && RTModeSyncs == syncs + 1 &&
                      [RTModeStore[key] isEqual:value] && [RTModeLastChannel isEqualToString:
                          [@"com.12233sjjs.relaxtune." stringByAppendingString:routes[key]]], "single-channel-route");
        }
        printf("RT_MODE_PREFERENCES checks=%u failures=%u\n", RTModeChecks, RTModeFailures);
        return RTModeFailures ? 1 : 0;
    }
}
