#pragma once
#import <Foundation/Foundation.h>
#import <CoreFoundation/CoreFoundation.h>
#import <objc/runtime.h>
#import <dispatch/dispatch.h>
#import <sys/wait.h>
#include <stdatomic.h>
#include <stdio.h>
// Real Settings.m reads this isolated store, never the user's defaults domain.
static NSDictionary *RTTimerPreferences;
static unsigned RTTimerPreferenceWrites, RTTimerPreferenceSyncs;
static CFPropertyListRef RTTimerCopyPreference(CFStringRef key, CFStringRef domain) CF_RETURNS_RETAINED;
static CFPropertyListRef RTTimerCopyPreference(CFStringRef key, CFStringRef domain) {
    if (!CFEqual(domain, CFSTR("com.12233sjjs.relaxtune"))) abort();
    return CFBridgingRetain(RTTimerPreferences[(__bridge NSString *)key]);
}
static Boolean RTTimerSynchronize(CFStringRef domain) {
    if (!CFEqual(domain, CFSTR("com.12233sjjs.relaxtune"))) abort();
    RTTimerPreferenceSyncs++; return true;
}
static void RTTimerSetPreference(CFStringRef key, CFPropertyListRef value, CFStringRef domain) {
    (void)key; (void)value; (void)domain; RTTimerPreferenceWrites++;
}
#define CFPreferencesCopyAppValue RTTimerCopyPreference
#define CFPreferencesAppSynchronize RTTimerSynchronize
#define CFPreferencesSetAppValue RTTimerSetPreference
static unsigned RTTimerCreates, RTTimerCancels, RTTimerResumes, RTTimerSchedules, RTTimerWaits;
static uint64_t RTTimerInterval, RTTimerLeeway;
static void (^RTTimerHandler)(void);
static id RTTimerCreate(dispatch_source_type_t type, uintptr_t handle, unsigned long mask, dispatch_queue_t queue) {
    (void)type; (void)handle; (void)mask; (void)queue; RTTimerCreates++; return [NSObject new];
}
static void RTTimerSchedule(id timer, dispatch_time_t start, uint64_t interval, uint64_t leeway) {
    (void)timer; (void)start; RTTimerSchedules++; RTTimerInterval = interval; RTTimerLeeway = leeway;
}
static void RTTimerSetHandler(id timer, dispatch_block_t handler) { (void)timer; RTTimerHandler = [handler copy]; }
static void RTTimerCancel(id timer) { (void)timer; RTTimerCancels++; }
static void RTTimerResume(id timer) { (void)timer; RTTimerResumes++; }
static void RTTimerAsync(dispatch_queue_t queue, dispatch_block_t block) { (void)queue; block(); }
static pid_t RTTimerWait(pid_t pid, int *status, int options) {
    (void)status;
    if (pid != -1 || options != WNOHANG) abort();
    RTTimerWaits++; return -1;
}
static void RTTimerObserver(CFNotificationCenterRef c, const void *o, CFNotificationCallback cb,
    CFStringRef n, const void *obj, CFNotificationSuspensionBehavior b) {
    (void)c; (void)o; (void)cb; (void)n; (void)obj; (void)b;
}
#define dispatch_source_t id
#define dispatch_source_create RTTimerCreate
#define dispatch_source_set_timer RTTimerSchedule
#define dispatch_source_set_event_handler RTTimerSetHandler
#define dispatch_source_cancel RTTimerCancel
#define dispatch_resume RTTimerResume
#define dispatch_async RTTimerAsync
#define waitpid RTTimerWait
#define CFNotificationCenterAddObserver RTTimerObserver
