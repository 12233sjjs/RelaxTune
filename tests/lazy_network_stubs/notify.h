#pragma once
#import <dispatch/dispatch.h>
static inline uint32_t notify_register_dispatch(const char *name, int *token,
    dispatch_queue_t queue, void (^handler)(int)) {
    (void)name; (void)queue; (void)handler;
    RTLazyRespringRegistrations++; *token = 1; return 0;
}
