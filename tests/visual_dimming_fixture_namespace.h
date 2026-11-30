#ifndef RT_VISUAL_DIMMING_FIXTURE_NAMESPACE_H
#define RT_VISUAL_DIMMING_FIXTURE_NAMESPACE_H
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <string.h>

// No production-named private classes are registered by this test process.
extern int RTVisualFixtureMode;
static inline const char *RTVisualFixtureClassName(const char *name) {
    if (!name) return name;
    if (strcmp(name, "SBScaleIconZoomAnimator") == 0 ||
        strcmp(name, "SBCrossfadeIconZoomAnimator") == 0) {
        if (RTVisualFixtureMode == 1) return "RTVisualFixture_BadFadeAnimator";
        if (RTVisualFixtureMode == 2) return "RTVisualFixture_BadTargetAnimator";
    }
    if (strcmp(name, "SBCrossfadeIconZoomAnimator") == 0) {
        if (RTVisualFixtureMode == 6) return "RTVisualFixture_DriftCrossfade";
        if (RTVisualFixtureMode == 7) return "RTVisualFixture_InheritedCrossfade";
    }
    if (strcmp(name, "SBLockScreenManager") == 0) {
        if (RTVisualFixtureMode == 3) return "RTVisualFixture_AbsentLockManager";
        if (RTVisualFixtureMode == 4) return "RTVisualFixture_BadLockManager";
        if (RTVisualFixtureMode == 8) return "RTVisualFixture_PartialLockManager";
    }
    if (RTVisualFixtureMode == 5 && strcmp(name, "SBApplicationIcon") == 0)
        return "RTVisualFixture_AbsentApplicationIcon";
#define RT_VISUAL_MAP_CLASS(cls) \
    if (strcmp(name, #cls) == 0) return "RTVisualFixture_" #cls;
    RT_VISUAL_MAP_CLASS(SBScaleIconZoomAnimator)
    RT_VISUAL_MAP_CLASS(SBCrossfadeIconZoomAnimator)
    RT_VISUAL_MAP_CLASS(SBApplicationIcon)
    RT_VISUAL_MAP_CLASS(SBFolderIcon)
    RT_VISUAL_MAP_CLASS(SBFolderIconZoomAnimator)
    RT_VISUAL_MAP_CLASS(SBLockScreenManager)
#undef RT_VISUAL_MAP_CLASS
    return name;
}
static inline Class RTVisualFixtureClassFromString(NSString *name) {
    return NSClassFromString([NSString stringWithUTF8String:RTVisualFixtureClassName(name.UTF8String)]);
}
static inline Class RTVisualFixtureGetClass(const char *name) {
    return objc_getClass(RTVisualFixtureClassName(name));
}
#define NSClassFromString RTVisualFixtureClassFromString
#define objc_getClass RTVisualFixtureGetClass
#define SBScaleIconZoomAnimator RTVisualFixture_SBScaleIconZoomAnimator
#define SBCrossfadeIconZoomAnimator RTVisualFixture_SBCrossfadeIconZoomAnimator
#define SBApplicationIcon RTVisualFixture_SBApplicationIcon
#define SBFolderIcon RTVisualFixture_SBFolderIcon
#define SBFolderIconZoomAnimator RTVisualFixture_SBFolderIconZoomAnimator
#define SBLockScreenManager RTVisualFixture_SBLockScreenManager
#endif
