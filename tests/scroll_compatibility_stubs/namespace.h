#ifndef RT_SCROLL_FIXTURE_NAMESPACE_H
#define RT_SCROLL_FIXTURE_NAMESPACE_H
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>

// Fake public CA classes never register Apple's runtime class names.
static inline Class RTScrollFixtureGetClass(const char *name) {
#define RT_SCROLL_MAP(cls) if (strcmp(name, #cls) == 0) return objc_getClass("RTScrollFixture_" #cls);
    RT_SCROLL_MAP(CAAnimation)
    RT_SCROLL_MAP(CAPropertyAnimation)
    RT_SCROLL_MAP(CABasicAnimation)
    RT_SCROLL_MAP(CASpringAnimation)
    RT_SCROLL_MAP(CALayer)
#undef RT_SCROLL_MAP
    return objc_getClass(name);
}
#define objc_getClass RTScrollFixtureGetClass
#define CAAnimation RTScrollFixture_CAAnimation
#define CAPropertyAnimation RTScrollFixture_CAPropertyAnimation
#define CABasicAnimation RTScrollFixture_CABasicAnimation
#define CASpringAnimation RTScrollFixture_CASpringAnimation
#define CALayer RTScrollFixture_CALayer

// Let the unmodified production constructor skip automatic process startup,
// then enter its real %init once, explicitly, from main. No device preferences.
extern BOOL RTScrollFixtureEnterApp;
@interface RTScrollFixture_ProcessInfo : NSObject
+ (instancetype)processInfo;
@property(nonatomic, readonly) NSArray<NSString *> *arguments;
@end
#define NSProcessInfo RTScrollFixture_ProcessInfo
#endif
