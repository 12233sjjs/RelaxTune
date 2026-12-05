// MemTrim-only Preferences hierarchy overlay; the FCU .12 stubs stay untouched.
#pragma once
#import <UIKit/UIKit.h>
@class PSSpecifier;
@interface PSViewController : UIViewController
@property(nonatomic, strong) PSSpecifier *specifier;
@property(nonatomic, strong) PSViewController *parentController;
@property(nonatomic, strong) PSViewController *rootController;
@property(nonatomic, strong) PSViewController *rtPushed;
@property(nonatomic) NSUInteger rtPushCount;
@property(nonatomic) BOOL rtPushAnimated;
- (void)pushController:(PSViewController *)controller animate:(BOOL)animated;
@end
