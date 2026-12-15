#import <Foundation/Foundation.h>
#import "Settings.h"
#include <assert.h>
#include <stdio.h>
#include "Animation.h"

static void testScopedPreferences(void) {
    CFStringRef domain = CFSTR("com.12233sjjs.relaxtune");
    NSArray<NSString *> *retired = @[@"Animations", @"AnimationFactor", @"AnimationAcceleration",
        @"WakeAcceleration", @"UnlockAcceleration", @"WakeAnimations", @"UnlockAnimations"];
    NSArray<NSString *> *keys = [retired arrayByAddingObjectsFromArray:@[@"Enabled", @"Network",
        @"TCPNoDelay", @"ReduceHomeScreenFade", @"AnimationExcludedApps", @"BalancedPower",
        @"ZombieReap", @"HighRefresh"]];
    NSMutableDictionary *original = [NSMutableDictionary dictionary];
    for (NSString *key in keys) {
        original[key] = CFBridgingRelease(CFPreferencesCopyAppValue((__bridge CFStringRef)key, domain)) ?: NSNull.null;
        CFPreferencesSetAppValue((__bridge CFStringRef)key, NULL, domain);
    }
    @try {
        RTLoadSettings(YES);
        assert(!atomic_load(&RTBalancedPower)); // Missing key means normal, not .16 saving.
        assert(CFPreferencesCopyAppValue(CFSTR("BalancedPower"), domain) == NULL);
        CFPreferencesSetAppValue(CFSTR("ZombieReap"), kCFBooleanTrue, domain);
        for (id legacy in @[@YES, @NO, @2, @(-1), @"invalid", @[], @{}]) {
            CFPreferencesSetAppValue(CFSTR("HighRefresh"), (__bridge CFPropertyListRef)legacy, domain);
            for (id value in @[@NO, @YES, @0, @1, @2, @(-1), @"invalid", @[], @{}]) {
                CFPreferencesSetAppValue(CFSTR("BalancedPower"), (__bridge CFPropertyListRef)value, domain);
                RTLoadSettings(YES);
                assert(RTAdaptiveMode() == [value isEqual:@2]);
                BOOL saving = ![value isEqual:@2] && [value isKindOfClass:NSNumber.class] && [value boolValue];
                assert(atomic_load(&RTBalancedPower) == saving);
                assert(atomic_load(&RTZombieReap));
                id stored = CFBridgingRelease(CFPreferencesCopyAppValue(CFSTR("BalancedPower"), domain));
                id storedLegacy = CFBridgingRelease(CFPreferencesCopyAppValue(CFSTR("HighRefresh"), domain));
                assert([stored isEqual:value]); // No migration, normalization or default writes.
                assert([storedLegacy isEqual:legacy]); // Legacy values remain opaque and untouched.
            }
        }
        // Retired values (including duration ratios) are opaque to BOTH loaders.
        // Use opposite app and desktop choices to catch cross-process publication.
        CFPreferencesSetAppValue(CFSTR("Enabled"), kCFBooleanFalse, domain);
        CFPreferencesSetAppValue(CFSTR("Network"), kCFBooleanFalse, domain);
        CFPreferencesSetAppValue(CFSTR("TCPNoDelay"), kCFBooleanTrue, domain);
        CFPreferencesSetAppValue(CFSTR("ReduceHomeScreenFade"), kCFBooleanTrue, domain);
        CFPreferencesSetAppValue(CFSTR("BalancedPower"), kCFBooleanTrue, domain);
        CFPreferencesSetAppValue(CFSTR("ZombieReap"), kCFBooleanFalse, domain);
        // Disabled app keeps its last network snapshot; re-enable must reload it.
        atomic_store(&RTNetwork, true);
        atomic_store(&RTTCPNoDelay, false);
        RTLoadSettings(NO);
        assert(!atomic_load(&RTEnabled) && atomic_load(&RTNetwork) && !atomic_load(&RTTCPNoDelay));
        RTLoadNetworkSettings();
        assert(atomic_load(&RTNetwork) && !atomic_load(&RTTCPNoDelay));
        CFPreferencesSetAppValue(CFSTR("Enabled"), kCFBooleanTrue, domain);
        RTLoadSettings(NO);
        assert(atomic_load(&RTEnabled) && !atomic_load(&RTNetwork) && atomic_load(&RTTCPNoDelay));
        assert(!atomic_load(&RTReduceHomeScreenFade) && !atomic_load(&RTBalancedPower) && atomic_load(&RTZombieReap));
        CFPreferencesSetAppValue(CFSTR("Enabled"), kCFBooleanTrue, domain);
        CFPreferencesSetAppValue(CFSTR("Network"), kCFBooleanTrue, domain);
        CFPreferencesSetAppValue(CFSTR("TCPNoDelay"), kCFBooleanFalse, domain);
        RTLoadSettings(YES);
        assert(atomic_load(&RTEnabled) && !atomic_load(&RTNetwork) && atomic_load(&RTTCPNoDelay));
        assert(atomic_load(&RTReduceHomeScreenFade) && atomic_load(&RTBalancedPower) && !atomic_load(&RTZombieReap));

        for (NSDictionary *snapshot in @[
            @{@"AnimationFactor": @10},
            @{@"AnimationFactor": @10, @"AnimationAcceleration": @0},
            @{@"Animations": @NO, @"AnimationFactor": @10, @"AnimationAcceleration": @0.96,
              @"WakeAcceleration": @2.34, @"UnlockAcceleration": @20,
              @"WakeAnimations": @YES, @"UnlockAnimations": @NO},
            @{@"Animations": @YES, @"AnimationAcceleration": @"invalid"}
        ]) {
            for (NSString *key in retired) {
                CFPreferencesSetAppValue((__bridge CFStringRef)key, (__bridge CFPropertyListRef)snapshot[key], domain);
            }
            for (NSNumber *board in @[@NO, @YES]) {
                RTLoadSettings(board.boolValue);
                assert(atomic_load(&RTEnabled) && atomic_load(&RTNetwork) && !atomic_load(&RTTCPNoDelay));
                assert(atomic_load(&RTReduceHomeScreenFade) && !atomic_load(&RTAnimationExcluded));
                assert(atomic_load(&RTBalancedPower) && !atomic_load(&RTZombieReap));
                for (NSString *key in retired) {
                    id stored = CFBridgingRelease(CFPreferencesCopyAppValue((__bridge CFStringRef)key, domain));
                    assert(snapshot[key] ? [stored isEqual:snapshot[key]] : stored == nil);
                }
            }
        }
        // Keep the independent, inert math checks without reviving any runtime settings.
        assert(RTClampFactor(3.0) == 3.0 && RTClampFactor(0.0) == 0.0);
        assert(RTClampFactor(0.96) == 1.0);
        assert(fabs(RTClampFactor(2.34) - 2.3) < 1e-12);
        assert(RTClampFactor(20) == 10.0);
    } @finally {
        for (NSString *key in keys) {
            id value = original[key];
            CFPreferencesSetAppValue((__bridge CFStringRef)key,
                value == NSNull.null ? NULL : (__bridge CFPropertyListRef)value, domain);
        }
        CFPreferencesAppSynchronize(domain);
    }
}

int main(void) {
    @autoreleasepool {
        assert(RTShouldLoadMainTweak(@"com.apple.springboard", NO));
        assert(RTShouldLoadMainTweak(@"com.example.blocked", YES));
        assert(RTShouldLoadMainTweak(@"com.example.allowed", YES));
        assert(RTShouldLoadMainTweak(@"com.tencent.smoba", YES));
        assert(RTShouldLoadMainTweak(nil, YES));
        assert(!RTShouldLoadMainTweak(@"com.example.daemon", NO));
        assert(RTShouldLoadMainTweak(@"com.example.daemon", YES));
        // App eligibility depends only on bundle type, not an external app list.
        assert(RTShouldLoadAppHooks() ==
            [NSBundle.mainBundle.bundlePath.pathExtension isEqualToString:@"app"]);
        assert(RTIsAnimationExcluded(@"com.example.blocked", @[@"com.example.blocked"]));
        assert(RTIsAnimationExcluded(@"com.example.blocked", @[@"COM.EXAMPLE.BLOCKED"]));
        assert(!RTIsAnimationExcluded(@"com.example.allowed", @[@"com.example.blocked"]));
        assert(!RTIsAnimationExcluded(nil, @[@"com.example.blocked"]));
        testScopedPreferences();
        puts("PASS: blacklist-independent app eligibility, target-ID exclusions, manual mode and .27 scoped preferences");
    }
    return 0;
}
