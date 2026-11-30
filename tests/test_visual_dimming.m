#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#import <objc/message.h>
#import "Settings.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int RTVisualFixtureMode;
static BOOL reducedMotion, missingManager, throwsManager;
static BOOL locked, lockVisible, unlocking;
BOOL UIAccessibilityIsReduceMotionEnabled(void) { return reducedMotion; }

@interface SBApplicationIcon : NSObject @end
@implementation SBApplicationIcon @end
@interface SBFolderIcon : NSObject @end
@implementation SBFolderIcon @end
@interface RTVisualFixture_AppSubclass : SBApplicationIcon @end
@implementation RTVisualFixture_AppSubclass @end

@interface SBLockScreenManager : NSObject
+ (instancetype)sharedInstance;
- (BOOL)isUILocked;
- (BOOL)isLockScreenVisible;
- (BOOL)isUIUnlocking;
@end
@implementation SBLockScreenManager
+ (instancetype)sharedInstance {
    if (throwsManager) [NSException raise:@"FixtureLock" format:@"expected test exception"];
    static SBLockScreenManager *manager;
    if (!manager) manager = [self new];
    return missingManager ? nil : manager;
}
- (BOOL)isUILocked { return locked; }
- (BOOL)isLockScreenVisible { return lockVisible; }
- (BOOL)isUIUnlocking { return unlocking; }
@end

@interface SBScaleIconZoomAnimator : NSObject
@property id icon;
@property BOOL nativeFade;
@property BOOL throwsTarget;
@property NSUInteger originalCalls;
- (id)targetIcon;
- (BOOL)fadesHomeScreen;
@end
@implementation SBScaleIconZoomAnimator
- (instancetype)init {
    self = [super init];
    if (self) { _nativeFade = YES; _icon = [SBApplicationIcon new]; }
    return self;
}
- (id)targetIcon {
    if (self.throwsTarget) [NSException raise:@"FixtureTarget" format:@"expected test exception"];
    return self.icon;
}
- (BOOL)fadesHomeScreen { self.originalCalls++; return self.nativeFade; }
@end
@interface SBCrossfadeIconZoomAnimator : SBScaleIconZoomAnimator @end
@implementation SBCrossfadeIconZoomAnimator
- (BOOL)fadesHomeScreen { self.originalCalls++; return self.nativeFade; }
@end
@interface SBFolderIconZoomAnimator : SBScaleIconZoomAnimator @end
@implementation SBFolderIconZoomAnimator @end
@interface RTVisualFixture_UnknownAnimator : SBCrossfadeIconZoomAnimator @end
@implementation RTVisualFixture_UnknownAnimator @end

@interface RTVisualFixture_BadFadeAnimator : NSObject
- (double)fadesHomeScreen;
- (id)targetIcon;
@end
@implementation RTVisualFixture_BadFadeAnimator
- (double)fadesHomeScreen { return 0.75; }
- (id)targetIcon { return [SBApplicationIcon new]; }
@end
@interface RTVisualFixture_BadTargetAnimator : NSObject
- (BOOL)fadesHomeScreen;
- (double)targetIcon;
@end
@implementation RTVisualFixture_BadTargetAnimator
- (BOOL)fadesHomeScreen { return YES; }
- (double)targetIcon { return 0.25; }
@end
@interface RTVisualFixture_BadLockManager : NSObject
+ (instancetype)sharedInstance;
- (int)isUILocked;
@end
@implementation RTVisualFixture_BadLockManager
+ (instancetype)sharedInstance { return [self new]; }
- (int)isUILocked { return 0; }
@end

@interface RTVisualFixture_PartialLockManager : NSObject
+ (instancetype)sharedInstance;
- (BOOL)isUILocked;
@end
@implementation RTVisualFixture_PartialLockManager
+ (instancetype)sharedInstance { return [self new]; }
- (BOOL)isUILocked { return NO; }
@end

// Register ABI drift dynamically so the compiler does not reject a deliberately
// incompatible override. Its BOOL super call must retain the native result.
static double driftFade(id self, SEL selector) {
    struct objc_super parent = { self, [SBScaleIconZoomAnimator class] };
    BOOL value = ((BOOL (*)(struct objc_super *, SEL))objc_msgSendSuper)(&parent, selector);
    return value ? 0.75 : 0.25;
}
static Class registerCrossfade(BOOL drift) {
    const char *name = drift ? "RTVisualFixture_DriftCrossfade" : "RTVisualFixture_InheritedCrossfade";
    Class cls = objc_allocateClassPair([SBScaleIconZoomAnimator class], name, 0);
    assert(cls);
    if (drift) assert(class_addMethod(cls, @selector(fadesHomeScreen), (IMP)driftFade, "d@:"));
    objc_registerClassPair(cls);
    return cls;
}

static void baseline(void) {
    atomic_store(&RTEnabled, true);
    atomic_store(&RTReduceHomeScreenFade, true);
    atomic_store(&RTAnimationExcluded, false);
    atomic_store(&RTAnimations, true);
    locked = lockVisible = unlocking = reducedMotion = missingManager = throwsManager = NO;
}
static void expect(SBScaleIconZoomAnimator *animator, BOOL value) {
    NSUInteger calls = animator.originalCalls;
    assert([animator fadesHomeScreen] == value);
    assert(animator.originalCalls == calls + 1);
}
static void testAnimator(SBScaleIconZoomAnimator *animator) {
    baseline();
    atomic_store(&RTReduceHomeScreenFade, false); expect(animator, YES);
    atomic_store(&RTReduceHomeScreenFade, true); expect(animator, NO);
    atomic_store(&RTEnabled, false); expect(animator, YES);
    atomic_store(&RTEnabled, true);
    atomic_store(&RTAnimationExcluded, true); expect(animator, YES);
    atomic_store(&RTAnimationExcluded, false);
    reducedMotion = YES; expect(animator, YES); reducedMotion = NO;
    locked = YES; expect(animator, YES); locked = NO;
    lockVisible = YES; expect(animator, YES); lockVisible = NO;
    unlocking = YES; expect(animator, YES); unlocking = NO;
    missingManager = YES; expect(animator, YES); missingManager = NO;
    throwsManager = YES; expect(animator, YES); throwsManager = NO;
    animator.throwsTarget = YES; expect(animator, YES); animator.throwsTarget = NO;
    animator.icon = [SBFolderIcon new]; expect(animator, YES);
    animator.icon = nil; expect(animator, YES);
    animator.icon = [NSObject new]; expect(animator, YES);
    animator.icon = [RTVisualFixture_AppSubclass new]; expect(animator, NO);
    animator.nativeFade = NO; expect(animator, NO);
    animator.nativeFade = YES;
    // The visual setting is independent of animation speed/acceleration.
    atomic_store(&RTAnimations, false); expect(animator, NO);
    atomic_store(&RTAnimations, true);
    atomic_store(&RTReduceHomeScreenFade, false); expect(animator, YES);
}

int main(int argc, const char **argv) {
    @autoreleasepool {
        const char *mode = argc > 1 ? argv[1] : "normal";
        if (strcmp(mode, "--bad-fade-abi") == 0) RTVisualFixtureMode = 1;
        else if (strcmp(mode, "--bad-target-abi") == 0) RTVisualFixtureMode = 2;
        else if (strcmp(mode, "--missing-manager") == 0) RTVisualFixtureMode = 3;
        else if (strcmp(mode, "--bad-lock-abi") == 0) RTVisualFixtureMode = 4;
        else if (strcmp(mode, "--missing-app-class") == 0) RTVisualFixtureMode = 5;
        else if (strcmp(mode, "--subclass-abi-drift") == 0) RTVisualFixtureMode = 6;
        else if (strcmp(mode, "--inherited-crossfade") == 0) RTVisualFixtureMode = 7;
        else if (strcmp(mode, "--partial-lock-state") == 0) RTVisualFixtureMode = 8;
        Class dynamicCrossfade = Nil;
        if (RTVisualFixtureMode == 6 || RTVisualFixtureMode == 7)
            dynamicCrossfade = registerCrossfade(RTVisualFixtureMode == 6);
        baseline();
        BOOL springboard = strcmp(mode, "--app-process") != 0;
        RTInstallVisualDimmingHooks(springboard);
        if (RTVisualFixtureMode == 1) {
            assert([[RTVisualFixture_BadFadeAnimator new] fadesHomeScreen] == 0.75);
        } else if (RTVisualFixtureMode == 2) {
            assert([[RTVisualFixture_BadTargetAnimator new] fadesHomeScreen] == YES);
        } else if (RTVisualFixtureMode == 6) {
            id animator = [dynamicCrossfade new];
            assert(((double (*)(id, SEL))objc_msgSend)(animator, @selector(fadesHomeScreen)) == 0.75);
            assert([(SBScaleIconZoomAnimator *)animator originalCalls] == 1);
        } else if (RTVisualFixtureMode == 7) {
            expect([dynamicCrossfade new], NO);
        } else if (RTVisualFixtureMode || !springboard) {
            expect([SBScaleIconZoomAnimator new], YES);
            expect([SBCrossfadeIconZoomAnimator new], YES);
        } else {
            testAnimator([SBScaleIconZoomAnimator new]);
            testAnimator([SBCrossfadeIconZoomAnimator new]);
            baseline();
            expect([SBFolderIconZoomAnimator new], YES);
            expect([RTVisualFixture_UnknownAnimator new], YES);
        }
        printf("PASS: desktop fade fixture %s\n", mode);
    }
    return 0;
}
