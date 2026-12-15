#pragma once
#import <dispatch/dispatch.h>
#include <string.h>
static uint64_t RTStubLock;
static uint32_t RTStubError;
static NSProcessInfoThermalState RTStubThermal;
@interface RTStubHeatInfo : NSObject
+ (NSProcessInfo *)processInfo;
@end
@implementation RTStubHeatInfo
+ (NSProcessInfo *)processInfo { return (NSProcessInfo *)[self new]; }
- (NSProcessInfoThermalState)thermalState { return RTStubThermal; }
@end
#define NSProcessInfo RTStubHeatInfo
static void (^RTStubLockChanged)(int);
static inline uint32_t notify_get_state(int token, uint64_t *out) {
    (void)token; *out = RTStubLock; return RTStubError;
}
static inline uint32_t notify_cancel(int token) { (void)token; RTStubLockChanged = nil; return 0; }
static inline uint32_t notify_register_dispatch(const char *name, int *token,
    dispatch_queue_t queue, void (^handler)(int)) {
    if (!strcmp(name, "com.apple.springboard.lockstate")) {
        RTStubLockChanged = [handler copy]; *token = 7; return 0;
    }
    (void)name; (void)queue; (void)handler;
    RTLazyRespringRegistrations++; *token = 1; return 0;
}
