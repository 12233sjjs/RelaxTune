#pragma once
#import "../scroll_compatibility_stubs/namespace.h"
// Namespace only process identity; do not replace any production classifier.
@interface RTBalancedBundle : NSObject
+ (instancetype)mainBundle;
+ (instancetype)bundleWithPath:(NSString *)path;
@property(nonatomic, readonly) NSString *bundleIdentifier;
@property(nonatomic, readonly) NSString *bundlePath;
@end
#define NSBundle RTBalancedBundle
