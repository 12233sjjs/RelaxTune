#import <UIKit/UIKit.h>
#import <objc/message.h>
#import <objc/runtime.h>
#import "Settings.h"
#include <string.h>

// Never hook UIView.alpha, CALayer.opacity, snapshot crossfades or backlight.
// Unknown classes, signatures, target icons and lock state keep native behavior.
static BOOL RTVisualBoolSignature(NSMethodSignature *signature) {
    if (!signature || signature.numberOfArguments != 2) return NO;
    const char *type = signature.methodReturnType;
    return strcmp(type, @encode(BOOL)) == 0 || strcmp(type, @encode(bool)) == 0;
}

static BOOL RTVisualObjectSignature(NSMethodSignature *signature) {
    return signature && signature.numberOfArguments == 2 &&
        strcmp(signature.methodReturnType, @encode(id)) == 0;
}

static BOOL RTVisualDeviceUnlocked(void) {
    Class managerClass = NSClassFromString(@"SBLockScreenManager");
    SEL shared = NSSelectorFromString(@"sharedInstance");
    if (!RTVisualObjectSignature([managerClass methodSignatureForSelector:shared])) return NO;
    id manager = ((id (*)(id, SEL))objc_msgSend)(managerClass, shared);
    if (!manager) return NO;
    for (NSString *name in @[@"isUILocked", @"isLockScreenVisible", @"isUIUnlocking"]) {
        SEL selector = NSSelectorFromString(name);
        NSMethodSignature *signature = [manager methodSignatureForSelector:selector];
        if (!RTVisualBoolSignature(signature)) return NO;
        if (((BOOL (*)(id, SEL))objc_msgSend)(manager, selector)) return NO;
    }
    return YES;
}

static BOOL RTVisualShouldReduceFade(id animator) {
    if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade) ||
        atomic_load(&RTAnimationExcluded) || UIAccessibilityIsReduceMotionEnabled()) return NO;
    Class cls = object_getClass(animator);
    if (cls != NSClassFromString(@"SBScaleIconZoomAnimator") &&
        cls != NSClassFromString(@"SBCrossfadeIconZoomAnimator")) return NO;
    @try {
        if (!RTVisualBoolSignature([animator methodSignatureForSelector:
                NSSelectorFromString(@"fadesHomeScreen")])) return NO;
        Class appIconClass = NSClassFromString(@"SBApplicationIcon");
        SEL target = NSSelectorFromString(@"targetIcon");
        if (!appIconClass ||
            !RTVisualObjectSignature([animator methodSignatureForSelector:target])) return NO;
        id icon = ((id (*)(id, SEL))objc_msgSend)(animator, target);
        if (![icon isKindOfClass:appIconClass]) return NO;
        return RTVisualDeviceUnlocked();
    } @catch (__unused NSException *exception) {
        return NO;
    }
}

%group RTScaleHomeScreenFadeHooks
%hook SBScaleIconZoomAnimator
- (BOOL)fadesHomeScreen {
    BOOL original = %orig;
    return original && RTVisualShouldReduceFade(self) ? NO : original;
}
%end
%end

%group RTCrossfadeHomeScreenFadeHooks
%hook SBCrossfadeIconZoomAnimator
- (BOOL)fadesHomeScreen {
    BOOL original = %orig;
    return original && RTVisualShouldReduceFade(self) ? NO : original;
}
%end
%end

static BOOL RTVisualCanHook(Class cls) {
    return cls && RTVisualBoolSignature([cls instanceMethodSignatureForSelector:
        NSSelectorFromString(@"fadesHomeScreen")]) &&
        RTVisualObjectSignature([cls instanceMethodSignatureForSelector:
        NSSelectorFromString(@"targetIcon")]);
}

void RTInstallVisualDimmingHooks(BOOL springboard) {
    if (!springboard) return;
    Class scale = NSClassFromString(@"SBScaleIconZoomAnimator");
    Class crossfade = NSClassFromString(@"SBCrossfadeIconZoomAnimator");
    if (RTVisualCanHook(scale)) {
        %init(RTScaleHomeScreenFadeHooks);
    }
    if (RTVisualCanHook(crossfade)) {
        %init(RTCrossfadeHomeScreenFadeHooks);
    }
}
