#import <Foundation/Foundation.h>
#include <stdatomic.h>

extern atomic_bool RTEnabled;
extern atomic_bool RTReduceHomeScreenFade;
// Fail closed for a corrupt list container. App-specific decisions are live.
extern atomic_bool RTAnimationExcluded;
BOOL RTIsTargetExcluded(NSString *identifier);
extern atomic_bool RTNetwork;
extern atomic_bool RTTCPNoDelay;
extern atomic_bool RTBalancedPower;
// Only read on the SpringBoard settings queue.
bool RTAdaptiveMode(void);
extern atomic_bool RTZombieReap;
void RTLoadSettings(BOOL springboard);
void RTLoadNetworkSettings(void);
void RTLoadDesktopSettings(BOOL includePower);
void RTLoadPowerSettings(void);
BOOL RTShouldLoadAppHooks(void);
BOOL RTShouldLoadMainTweak(NSString *bundleIdentifier, BOOL isApplicationBundle);
BOOL RTIsAnimationExcluded(NSString *identifier, NSArray *excludedIdentifiers);
void RTInstallAppNetworkHooksIfNeeded(void);
void RTInstallSocketHookIfNeeded(void);
void RTInstallVisualDimmingHooks(BOOL springboard);
