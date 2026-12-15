#pragma once
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>

// Public, exact key-path compatibility policy. These identify scroll-offset
// candidates, not verified UIScrollView ownership: a whole-bounds size animation
// also remains at native timing. No delegate replacement or scroll physics hook.
static inline BOOL RTFCUShouldPreserveScrollTiming(CAAnimation *animation) {
    if (![animation isKindOfClass:[CAPropertyAnimation class]]) return NO;
    NSString *path = ((CAPropertyAnimation *)animation).keyPath;
    // The protected literals are ASCII. Reject impossible UTF-16 lengths
    // before exact comparison; never cache a mutable animation's key path.
    switch (path.length) {
        case 6:  return [path isEqualToString:@"bounds"];
        case 13: return [path isEqualToString:@"bounds.origin"];
        case 15: return [path isEqualToString:@"bounds.origin.x"] ||
                        [path isEqualToString:@"bounds.origin.y"];
        default: return NO;
    }
}

static inline BOOL RTFCUShouldTimeScale(CAAnimation *animation, BOOL enabled,
                                      BOOL listed, BOOL restoring) {
    return enabled && listed && !restoring &&
           !RTFCUShouldPreserveScrollTiming(animation);
}
