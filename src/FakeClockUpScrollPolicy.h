#pragma once
#import <Foundation/Foundation.h>
#import <QuartzCore/QuartzCore.h>

// Public, exact key-path compatibility policy. These identify scroll-offset
// candidates, not verified UIScrollView ownership: a whole-bounds size animation
// also remains at native timing. No delegate replacement or scroll physics hook.
static inline BOOL RTFCUShouldPreserveScrollTiming(CAAnimation *animation) {
    if (![animation isKindOfClass:[CAPropertyAnimation class]]) return NO;
    NSString *path = ((CAPropertyAnimation *)animation).keyPath;
    return [path isEqualToString:@"bounds"] ||
           [path isEqualToString:@"bounds.origin"] ||
           [path isEqualToString:@"bounds.origin.x"] ||
           [path isEqualToString:@"bounds.origin.y"];
}

static inline BOOL RTFCUShouldTimeScale(CAAnimation *animation, BOOL enabled,
                                      BOOL listed, BOOL restoring) {
    return enabled && listed && !restoring &&
           !RTFCUShouldPreserveScrollTiming(animation);
}
