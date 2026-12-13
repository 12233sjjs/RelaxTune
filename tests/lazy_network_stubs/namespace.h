#pragma once
// Single-translation-unit native fixture; import Apple headers BEFORE aliases.
#import <Foundation/Foundation.h>
#import <CoreFoundation/CoreFoundation.h>
#import <objc/runtime.h>
#import <dispatch/dispatch.h>
#import <sys/wait.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <dlfcn.h>
#include <errno.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

@interface RTLazyBundle : NSObject
+ (instancetype)mainBundle;
@property(nonatomic, readonly) NSString *bundleIdentifier;
@property(nonatomic, readonly) NSString *bundlePath;
@end
@interface RTLazySessionConfiguration : NSObject
+ (instancetype)defaultSessionConfiguration;
+ (instancetype)ephemeralSessionConfiguration;
@property(nonatomic) BOOL waitsForConnectivity;
@end

static NSDictionary *RTLazyPreferences;
static NSMutableDictionary *RTLazyPreferenceReadKeys;
// One-shot seam for a real observer callback arriving during a preference read.
static dispatch_block_t RTLazyDuringRead;
static NSString *RTLazyBundleID = @"com.example.lazyfixture";
static NSString *RTLazyBundlePath = @"/fixture/Example.app";
static unsigned RTLazySyncs, RTLazyPreferenceWrites, RTLazyPreferenceReads;
static unsigned RTLazyURLInstalls[2], RTLazyURLUnhooks, RTLazyURLOriginals[2], RTLazyWaitWrites;
static Method RTLazyMethods[2];
static IMP RTLazyOriginalIMPs[2];
static BOOL RTLazyOriginalWaits;
static id RTLazyLastConfiguration;
static unsigned RTLazyLookups, RTLazyFunctionInstalls, RTLazySocketOriginals, RTLazyOptions;
static BOOL RTLazySymbolAvailable = YES;
static int RTLazyResultFD = 41, RTLazyResultErrno = EAGAIN;
static int RTLazyLastDomain, RTLazyLastType, RTLazyLastProtocol;
static int RTLazyOptionFD, RTLazyOptionLevel, RTLazyOptionName, RTLazyOptionValue;
static socklen_t RTLazyOptionLength;
static int (*RTLazySocketEntry)(int, int, int);
static void *RTLazyReplacement;
static unsigned RTLazyObserverCount, RTLazyAsyncEnqueued, RTLazyAsyncDrained;
static CFNotificationCallback RTLazyCallbacks[8];
static CFStringRef RTLazyNames[8];
static NSMutableArray *RTLazyPending;
static unsigned RTLazyVisualCalls, RTLazyRespringRegistrations;
static unsigned RTLazyTimerCreates, RTLazyTimerCancels;

static CFPropertyListRef RTLazyCopyPreference(CFStringRef key, CFStringRef domain) CF_RETURNS_RETAINED;
static CFPropertyListRef RTLazyCopyPreference(CFStringRef key, CFStringRef domain) {
    if (!CFEqual(domain, CFSTR("com.12233sjjs.relaxtune"))) abort();
    RTLazyPreferenceReads++;
    NSString *name = (__bridge NSString *)key;
    if (!RTLazyPreferenceReadKeys) RTLazyPreferenceReadKeys = [NSMutableDictionary new];
    RTLazyPreferenceReadKeys[name] = @([RTLazyPreferenceReadKeys[name] unsignedIntValue] + 1);
    id value = RTLazyPreferences[name];
    if (RTLazyDuringRead) {
        dispatch_block_t callback = RTLazyDuringRead;
        RTLazyDuringRead = nil;
        callback();
    }
    return CFBridgingRetain(value);
}
static Boolean RTLazySynchronize(CFStringRef domain) { (void)domain; RTLazySyncs++; return true; }
static void RTLazySetPreference(CFStringRef key, CFPropertyListRef value, CFStringRef domain) {
    (void)key; (void)value; (void)domain; RTLazyPreferenceWrites++;
}
static CFNotificationCenterRef RTLazyDarwinCenter(void) { return NULL; }
static void RTLazyAddObserver(CFNotificationCenterRef c, const void *o, CFNotificationCallback callback,
    CFStringRef name, const void *object, CFNotificationSuspensionBehavior behavior) {
    (void)c; (void)o; (void)object; (void)behavior;
    if (RTLazyObserverCount == 8) abort();
    RTLazyNames[RTLazyObserverCount] = name;
    RTLazyCallbacks[RTLazyObserverCount++] = callback;
}
static void RTLazyAsync(dispatch_queue_t queue, dispatch_block_t block) {
    if (queue != dispatch_get_main_queue()) abort();
    if (!RTLazyPending) RTLazyPending = [NSMutableArray new];
    [RTLazyPending addObject:[block copy]]; RTLazyAsyncEnqueued++;
}
static IMP RTLazySetImplementation(Method method, IMP implementation) {
    for (unsigned i = 0; i < 2; i++) if (method == RTLazyMethods[i]) {
        RTLazyURLInstalls[i]++;
        if (implementation == RTLazyOriginalIMPs[i]) RTLazyURLUnhooks++;
    }
    return method_setImplementation(method, implementation);
}
static Class RTLazyGetClass(const char *name) {
    if (strcmp(name, "NSURLSessionConfiguration") == 0) return objc_getClass("RTLazySessionConfiguration");
    return objc_getClass(name);
}
static int RTLazyOriginalSocket(int domain, int type, int protocol) {
    RTLazySocketOriginals++;
    RTLazyLastDomain = domain; RTLazyLastType = type; RTLazyLastProtocol = protocol;
    errno = RTLazyResultErrno; return RTLazyResultFD;
}
static void *RTLazyDlsym(void *handle, const char *name) {
    if (handle != RTLD_DEFAULT || strcmp(name, "socket") != 0) abort();
    RTLazyLookups++;
    return RTLazySymbolAvailable ? (void *)&RTLazyOriginalSocket : NULL;
}
static int RTLazySetSockOpt(int fd, int level, int name, const void *value, socklen_t length) {
    RTLazyOptions++; RTLazyOptionFD = fd; RTLazyOptionLevel = level; RTLazyOptionName = name;
    RTLazyOptionLength = length;
    RTLazyOptionValue = length == sizeof(int) && value ? *(const int *)value : -1;
    errno = EIO; return -1; // Real policy must ignore failure AND restore original errno.
}
static id RTLazyTimerCreate(dispatch_source_type_t t, uintptr_t h, unsigned long m, dispatch_queue_t q) {
    (void)t; (void)h; (void)m; (void)q; RTLazyTimerCreates++; return [NSObject new];
}
static void RTLazyTimerSet(id t, dispatch_time_t s, uint64_t i, uint64_t l) { (void)t; (void)s; (void)i; (void)l; }
static void RTLazyTimerHandler(id t, dispatch_block_t b) { (void)t; (void)b; }
static void RTLazyTimerCancel(id t) { (void)t; RTLazyTimerCancels++; }
static void RTLazyTimerResume(id t) { (void)t; }
static pid_t RTLazyWait(pid_t p, int *s, int o) { (void)p; (void)s; (void)o; return -1; }

#define NSBundle RTLazyBundle
#define NSURLSessionConfiguration RTLazySessionConfiguration
#define objc_getClass RTLazyGetClass
#define method_setImplementation RTLazySetImplementation
#define CFPreferencesCopyAppValue RTLazyCopyPreference
#define CFPreferencesAppSynchronize RTLazySynchronize
#define CFPreferencesSetAppValue RTLazySetPreference
#define CFNotificationCenterGetDarwinNotifyCenter RTLazyDarwinCenter
#define CFNotificationCenterAddObserver RTLazyAddObserver
#define dispatch_async RTLazyAsync
#define dlsym RTLazyDlsym
#define setsockopt RTLazySetSockOpt
#define dispatch_source_t id
#define dispatch_source_create RTLazyTimerCreate
#define dispatch_source_set_timer RTLazyTimerSet
#define dispatch_source_set_event_handler RTLazyTimerHandler
#define dispatch_source_cancel RTLazyTimerCancel
#define dispatch_resume RTLazyTimerResume
#define waitpid RTLazyWait
