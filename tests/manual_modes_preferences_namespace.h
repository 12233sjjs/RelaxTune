#pragma once
#import <Foundation/Foundation.h>
#import <CoreFoundation/CoreFoundation.h>
#include <stdio.h>
#include <math.h>
static NSDictionary *RTModeStore;
static NSString *RTModeLastChannel;
static unsigned RTModeReads, RTModeSyncs, RTModeWrites, RTModePosts;
static CFPropertyListRef RTModeCopy(CFStringRef key, CFStringRef domain) CF_RETURNS_RETAINED;
static CFPropertyListRef RTModeCopy(CFStringRef key, CFStringRef domain) {
    if (!CFEqual(domain, CFSTR("com.12233sjjs.relaxtune"))) abort();
    RTModeReads++; return CFBridgingRetain(RTModeStore[(__bridge NSString *)key]);
}
static Boolean RTModeSync(CFStringRef domain) {
    if (!CFEqual(domain, CFSTR("com.12233sjjs.relaxtune"))) abort();
    RTModeSyncs++; return true;
}
static void RTModeWrite(CFStringRef key, CFPropertyListRef value, CFStringRef domain) {
    if (!CFEqual(domain, CFSTR("com.12233sjjs.relaxtune"))) abort();
    RTModeWrites++; NSMutableDictionary *copy = [RTModeStore mutableCopy];
    copy[(__bridge NSString *)key] = (__bridge id)value; RTModeStore = copy;
}
static void RTModePost(CFNotificationCenterRef center, CFStringRef name, const void *object, CFDictionaryRef info, Boolean immediate) {
    (void)center; (void)object; (void)info; (void)immediate;
    RTModeLastChannel = [(__bridge NSString *)name copy];
    RTModePosts++;
}
#define CFPreferencesCopyAppValue RTModeCopy
#define CFPreferencesAppSynchronize RTModeSync
#define CFPreferencesSetAppValue RTModeWrite
#define CFNotificationCenterPostNotification RTModePost
@interface PSSpecifier : NSObject
@property(nonatomic, strong) NSDictionary *properties;
- (id)propertyForKey:(NSString *)key;
@end
@interface RTRootController : NSObject
- (id)readPreferenceValue:(PSSpecifier *)specifier;
- (void)setPreferenceValue:(id)value specifier:(PSSpecifier *)specifier;
@end
