#import <Foundation/Foundation.h>
#import <substrate.h>
#import <dlfcn.h>
#import "Settings.h"
#include "NetworkPolicy.h"

static int (*RTOriginalSocket)(int, int, int);
static atomic_bool RTSocketHookInstalled = false;

static int RTSocket(int domain, int type, int protocol) {
    int fd = RTOriginalSocket(domain, type, protocol);
    if (!atomic_load(&RTEnabled) || !atomic_load(&RTTCPNoDelay)) return fd;
    RTConfigureNewSocket(fd, domain, type, protocol, true);
    return fd;
}

void RTInstallSocketHookIfNeeded(void) {
    // Hot reload usually needs no install. A failed symbol lookup still clears
    // the claim below, allowing a later notification to retry.
    if (atomic_load(&RTSocketHookInstalled) || !atomic_load(&RTEnabled) || !atomic_load(&RTTCPNoDelay) ||
        [NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.apple.springboard"] ||
        !RTShouldLoadAppHooks()) return;
    bool expected = false;
    if (!atomic_compare_exchange_strong(&RTSocketHookInstalled, &expected, true)) return;
    void *symbol = dlsym(RTLD_DEFAULT, "socket");
    if (!symbol) {
        atomic_store(&RTSocketHookInstalled, false);
        return;
    }
    MSHookFunction(symbol, (void *)&RTSocket, (void **)&RTOriginalSocket);
}

// Tweak.x loads current settings and then calls this installer at startup.
// Keep one owner for startup and settings notifications: no redundant network
// constructor/preference read, no cached settings and no additional observer.
