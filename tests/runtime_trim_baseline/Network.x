#import <Foundation/Foundation.h>
#import <substrate.h>
#import <dlfcn.h>
#import "Settings.h"
#include "NetworkPolicy.h"

static int (*RTOriginalSocket)(int, int, int);
static atomic_bool RTSocketHookInstalled = false;

static int RTSocket(int domain, int type, int protocol) {
    int fd = RTOriginalSocket(domain, type, protocol);
    RTConfigureNewSocket(fd, domain, type, protocol,
        atomic_load(&RTEnabled) && atomic_load(&RTTCPNoDelay));
    return fd;
}

void RTInstallSocketHookIfNeeded(void) {
    if (!RTShouldLoadAppHooks() ||
        [NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.apple.springboard"] ||
        !atomic_load(&RTEnabled) || !atomic_load(&RTTCPNoDelay)) return;
    bool expected = false;
    if (!atomic_compare_exchange_strong(&RTSocketHookInstalled, &expected, true)) return;
    void *symbol = dlsym(RTLD_DEFAULT, "socket");
    if (!symbol) {
        atomic_store(&RTSocketHookInstalled, false);
        return;
    }
    MSHookFunction(symbol, (void *)&RTSocket, (void **)&RTOriginalSocket);
}

%ctor {
    @autoreleasepool {
        NSBundle *bundle = NSBundle.mainBundle;
        if (!RTShouldLoadAppHooks() ||
            [bundle.bundleIdentifier isEqualToString:@"com.apple.springboard"]) return;
        RTLoadSettings();
        RTInstallSocketHookIfNeeded();
    }
}
