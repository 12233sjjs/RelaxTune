#pragma once
#import <UIKit/UIKit.h>
@class PSSpecifier;
@interface PSListController : UIViewController {
@protected
    NSArray *_specifiers;
}
@property(nonatomic, strong) PSSpecifier *specifier;
@property(nonatomic, strong) PSListController *parentController;
@property(nonatomic, strong) PSListController *rootController;
@property(nonatomic, strong) PSListController *rtPushed;
@property(nonatomic) NSUInteger rtPushCount;
@property(nonatomic) BOOL rtPushAnimated;
- (NSArray *)loadSpecifiersFromPlistName:(NSString *)name target:(id)target;
- (NSArray *)specifiers;
- (void)pushController:(PSListController *)controller animate:(BOOL)animated;
@end
