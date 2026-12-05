#pragma once
#import <Foundation/Foundation.h>
// Production settingsChanged is fed an in-memory dictionary by the fixture.
// Never resolve or access an actual jailbreak/device preference path.
static inline NSString *jbroot(NSString *path) {
    (void)path;
    return @"/RTScrollFixture/no-filesystem-preferences.plist";
}
