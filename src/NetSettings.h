#ifndef RT_NET_SETTINGS_H
#define RT_NET_SETTINGS_H
#import <Foundation/Foundation.h>
#include <stdatomic.h>

// Application-process settings only. This translation unit is the sole owner of
// these symbols in RelaxTuneNet.dylib; the desktop dylib keeps its own copies in
// Settings.m, and the two libraries never load into the same process (the
// filters are disjoint), so no cross-library symbol is required.

extern atomic_bool RTEnabled;
extern atomic_bool RTNetwork;
extern atomic_bool RTTCPNoDelay;

// Reads exactly Enabled, Network and TCPNoDelay. No desktop, power, fade or
// zombie key is touched: an application process cannot act on them.
void RTLoadAppSettings(void);

BOOL RTShouldLoadAppHooks(void);

void RTInstallAppNetworkHooksIfNeeded(void);
void RTInstallSocketHookIfNeeded(void);

#endif