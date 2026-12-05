// Test-only UIKit surface. Foundation/NSBundle/NSFileManager stay native.
#pragma once
#import <Foundation/Foundation.h>
#import <CoreFoundation/CoreFoundation.h>

typedef NS_ENUM(NSInteger, UIBarButtonItemStyle) { UIBarButtonItemStylePlain };
typedef NS_ENUM(NSInteger, UIAlertControllerStyle) { UIAlertControllerStyleAlert };
typedef NS_ENUM(NSInteger, UIAlertActionStyle) {
    UIAlertActionStyleDefault, UIAlertActionStyleCancel, UIAlertActionStyleDestructive
};
typedef NS_ENUM(NSInteger, UITextAutocapitalizationType) { UITextAutocapitalizationTypeNone };
typedef NS_ENUM(NSInteger, UITextAutocorrectionType) { UITextAutocorrectionTypeNo };
@class UIBarButtonItem, UIAlertAction, UITextField;
@interface UINavigationItem : NSObject
@property(nonatomic, strong) UIBarButtonItem *rightBarButtonItem;
@end
@interface UIViewController : NSObject
@property(nonatomic, copy) NSString *title;
@property(nonatomic, strong) UINavigationItem *navigationItem;
@property(nonatomic, strong) UIViewController *rtPresented;
@property(nonatomic) NSUInteger rtPresentationCount;
@property(nonatomic) BOOL rtPresentationAnimated;
- (void)viewDidLoad;
- (void)presentViewController:(UIViewController *)controller animated:(BOOL)animated
                   completion:(void (^)(void))completion;
@end
@interface UIBarButtonItem : NSObject
- (instancetype)initWithTitle:(NSString *)title style:(UIBarButtonItemStyle)style
                       target:(id)target action:(SEL)action;
@end
@interface UITextField : NSObject
@property(nonatomic, copy) NSString *placeholder;
@property(nonatomic, copy) NSString *text;
@property(nonatomic) UITextAutocapitalizationType autocapitalizationType;
@property(nonatomic) UITextAutocorrectionType autocorrectionType;
@end
@interface UIAlertAction : NSObject
@property(nonatomic, copy) NSString *title;
@property(nonatomic) UIAlertActionStyle style;
+ (instancetype)actionWithTitle:(NSString *)title style:(UIAlertActionStyle)style
                       handler:(void (^)(UIAlertAction *))handler;
@end
@interface UIAlertController : UIViewController
@property(nonatomic, copy) NSString *message;
@property(nonatomic) UIAlertControllerStyle preferredStyle;
@property(nonatomic, strong) NSMutableArray<UIAlertAction *> *actions;
@property(nonatomic, strong) NSMutableArray<UITextField *> *textFields;
+ (instancetype)alertControllerWithTitle:(NSString *)title message:(NSString *)message
                         preferredStyle:(UIAlertControllerStyle)style;
- (void)addAction:(UIAlertAction *)action;
- (void)addTextFieldWithConfigurationHandler:(void (^)(UITextField *))handler;
@end

// Fence every preference/notification API used by the real translation unit.
// Count calls without touching the developer's/CI user's persistent domains.
extern NSUInteger RTBridgePreferenceCalls, RTBridgeNotificationCalls;
Boolean RTBridgeSynchronize(CFStringRef domain);
CFPropertyListRef RTBridgeCopyValue(CFStringRef key, CFStringRef domain);
void RTBridgeSetValue(CFStringRef key, CFPropertyListRef value, CFStringRef domain);
CFNotificationCenterRef RTBridgeDarwinCenter(void);
void RTBridgePost(CFNotificationCenterRef center, CFNotificationName name,
                  const void *object, CFDictionaryRef info, Boolean immediately);
#define CFPreferencesAppSynchronize RTBridgeSynchronize
#define CFPreferencesCopyAppValue RTBridgeCopyValue
#define CFPreferencesSetAppValue RTBridgeSetValue
#define CFNotificationCenterGetDarwinNotifyCenter RTBridgeDarwinCenter
#define CFNotificationCenterPostNotification RTBridgePost
