#import <Foundation/Foundation.h>
#include <stdatomic.h>

extern atomic_bool RTEnabled;
extern atomic_bool RTNetwork;
extern atomic_bool RTTCPNoDelay;
extern atomic_bool RTBalancedPower;
// Only read on the SpringBoard settings queue.
bool RTAdaptiveMode(void);
extern atomic_bool RTZombieReap;
void RTLoadSettings(BOOL springboard);
void RTLoadNetworkSettings(void);
void RTLoadPowerSettings(void);
BOOL RTShouldLoadAppHooks(void);
BOOL RTShouldLoadMainTweak(NSString *bundleIdentifier, BOOL isApplicationBundle);
void RTInstallAppNetworkHooksIfNeeded(void);
void RTInstallSocketHookIfNeeded(void);
