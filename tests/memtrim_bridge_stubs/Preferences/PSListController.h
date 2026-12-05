// Overlay only the real inheritance; reuse the original plist/platform adapters.
#pragma once
#import <Preferences/PSViewController.h>
@interface PSListController : PSViewController {
@protected
    NSArray *_specifiers;
}
- (NSArray *)loadSpecifiersFromPlistName:(NSString *)name target:(id)target;
- (NSArray *)specifiers;
@end
