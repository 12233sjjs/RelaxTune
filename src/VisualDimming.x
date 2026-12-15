#import <UIKit/UIKit.h>
#import <objc/message.h>
#import <objc/runtime.h>
#import "Settings.h"
#include <string.h>
#include <stdint.h>

// Registered Objective-C classes live for this process. Publish only successful
// lookups: Nil is never a negative cache and can be retried after late loading.
// uintptr_t avoids ARC restrictions on atomic Objective-C object slots. No signatures, icons,
// managers or live eligibility state are retained here (three fixed slots only).
static atomic_uintptr_t RTVisualScaleClass = 0;
static atomic_uintptr_t RTVisualCrossfadeClass = 0;
static atomic_uintptr_t RTVisualAppIconClass = 0;

static Class RTVisualCachedClass(atomic_uintptr_t *slot, NSString *name) {
    uintptr_t value = atomic_load_explicit(slot, memory_order_acquire);
    if (value) return (__bridge Class)(void *)value;
    Class cls = NSClassFromString(name);
    if (!cls) return Nil;
    uintptr_t expected = 0;
    value = (uintptr_t)(__bridge void *)cls;
    if (!atomic_compare_exchange_strong_explicit(slot, &expected, value,
            memory_order_acq_rel, memory_order_acquire)) value = expected;
    return (__bridge Class)(void *)value;
}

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
    SEL shared = @selector(sharedInstance);
    if (!RTVisualObjectSignature([managerClass methodSignatureForSelector:shared])) return NO;
    id manager = ((id (*)(id, SEL))objc_msgSend)(managerClass, shared);
    if (!manager) return NO;
    // Fixed selectors need no per-query NSString conversion or NSArray literal.
    // Only selector names are static: signatures and live lock state are still
    // checked in the same short-circuit order on every query; nothing is cached.
    const SEL lockSelectors[] = {
        @selector(isUILocked), @selector(isLockScreenVisible), @selector(isUIUnlocking)
    };
    for (unsigned i = 0; i < sizeof(lockSelectors) / sizeof(lockSelectors[0]); ++i) {
        SEL selector = lockSelectors[i];
        NSMethodSignature *signature = [manager methodSignatureForSelector:selector];
        if (!RTVisualBoolSignature(signature)) return NO;
        if (((BOOL (*)(id, SEL))objc_msgSend)(manager, selector)) return NO;
    }
    return YES;
}

// A target is an application icon, not necessarily the frontmost app. Never
// guess a bundle ID from SpringBoard, display names or the previous transition.
static BOOL RTVisualTargetAllowed(id icon) {
    SEL getter = @selector(applicationBundleID);
    if (![icon respondsToSelector:getter] ||
        !RTVisualObjectSignature([icon methodSignatureForSelector:getter])) return NO;
    NSString *identifier = ((id (*)(id, SEL))objc_msgSend)(icon, getter);
    if (![identifier isKindOfClass:NSString.class]) return NO;
    NSUInteger length = identifier.length;
    if (!length || length > 255 ||
        [identifier caseInsensitiveCompare:@"com.apple.springboard"] == NSOrderedSame) return NO;
    // Bounded stack copy, never persisted. Keep the original ASCII grammar
    // and the per-query exclusion check on the original NSString.
    unichar units[255];
    [identifier getCharacters:units range:NSMakeRange(0, length)];
    BOOL component = NO, dotted = NO;
    for (NSUInteger i = 0; i < length; i++) {
        unichar ch = units[i];
        if (ch == '.') {
            if (!component) return NO;
            component = NO; dotted = YES;
        } else {
            if (!(ch == '-' || (ch >= '0' && ch <= '9') ||
                (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z'))) return NO;
            component = YES;
        }
    }
    return component && dotted && !RTIsTargetExcluded(identifier);
}

static BOOL RTVisualShouldReduceFade(id animator) {
    if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade) ||
        atomic_load(&RTAnimationExcluded) || UIAccessibilityIsReduceMotionEnabled()) return NO;
    Class cls = object_getClass(animator);
    if (cls != RTVisualCachedClass(&RTVisualScaleClass, @"SBScaleIconZoomAnimator") &&
        cls != RTVisualCachedClass(&RTVisualCrossfadeClass, @"SBCrossfadeIconZoomAnimator")) return NO;
    @try {
        if (!RTVisualBoolSignature([animator methodSignatureForSelector:
                @selector(fadesHomeScreen)])) return NO;
        Class appIconClass = RTVisualCachedClass(&RTVisualAppIconClass, @"SBApplicationIcon");
        SEL target = @selector(targetIcon);
        if (!appIconClass ||
            !RTVisualObjectSignature([animator methodSignatureForSelector:target])) return NO;
        id icon = ((id (*)(id, SEL))objc_msgSend)(animator, target);
        if (![icon isKindOfClass:appIconClass]) return NO;
        return RTVisualTargetAllowed(icon) && RTVisualDeviceUnlocked();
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
        @selector(fadesHomeScreen)]) &&
        RTVisualObjectSignature([cls instanceMethodSignatureForSelector:
        @selector(targetIcon)]);
}

void RTInstallVisualDimmingHooks(BOOL springboard) {
    if (!springboard) return;
    if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade)) return;
    // Process-lifetime hooks; live guards below the replacements handle disable.
    // A missing class/signature must not consume that class's installation chance.
    static atomic_bool scaleInstalled = false;
    static atomic_bool crossfadeInstalled = false;
    if (!atomic_load(&scaleInstalled)) {
        Class scale = RTVisualCachedClass(&RTVisualScaleClass, @"SBScaleIconZoomAnimator");
        bool expected = false;
        if (RTVisualCanHook(scale) &&
            atomic_compare_exchange_strong(&scaleInstalled, &expected, true)) {
            %init(RTScaleHomeScreenFadeHooks);
        }
    }
    if (!atomic_load(&crossfadeInstalled)) {
        Class crossfade = RTVisualCachedClass(&RTVisualCrossfadeClass, @"SBCrossfadeIconZoomAnimator");
        bool expected = false;
        if (RTVisualCanHook(crossfade) &&
            atomic_compare_exchange_strong(&crossfadeInstalled, &expected, true)) {
            %init(RTCrossfadeHomeScreenFadeHooks);
        }
    }
}
