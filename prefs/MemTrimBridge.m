#import <Preferences/PSListController.h>
#import <Preferences/PSViewController.h>
#import <Preferences/PSSpecifier.h>
#import <UIKit/UIKit.h>
#import <roothide.h>

// Keep the existing FakeClockUp bridge and all preference writes unchanged.
// MemTrim uses its own original bundle, preference domain and background service.
@interface RTRootController : PSListController
@end
@interface RTRootController (RTMemTrim)
- (void)rtOpenMemTrim:(PSSpecifier *)specifier;
@end

@implementation RTRootController (RTMemTrim)
- (void)rtOpenMemTrim:(PSSpecifier *)specifier {
    NSString *path = jbroot(@"/Library/PreferenceBundles/MemTrimPrefs.bundle");
    NSError *error = nil;
    NSString *failure = nil;
    NSBundle *bundle = nil;
    BOOL isDirectory = NO;
    if (!path.length || ![[NSFileManager defaultManager] fileExistsAtPath:path isDirectory:&isDirectory] || !isDirectory) {
        failure = @"找不到内置 MemTrim 设置包目录。";
    } else if (!(bundle = [NSBundle bundleWithPath:path])) {
        failure = @"无法识别内置 MemTrim 设置包。";
    } else if (![bundle isLoaded] && ![bundle loadAndReturnError:&error]) {
        failure = @"内置 MemTrim 设置包加载失败。";
    } else {
        Class controllerClass = bundle.principalClass;
        if (!controllerClass ||
            ![NSStringFromClass(controllerClass) isEqualToString:@"MTPreferencesController"] ||
            ![controllerClass isSubclassOfClass:PSViewController.class]) {
            failure = @"设置包主控制器缺失或类型不正确。";
        } else {
            PSViewController *controller = [[controllerClass alloc] init];
            if (controller) {
                controller.specifier = specifier;
                controller.parentController = self;
                controller.rootController = self.rootController;
                [self pushController:controller animate:YES];
                return;
            }
            failure = @"无法创建 MemTrim 设置控制器。";
        }
    }
    NSString *details = error ? [NSString stringWithFormat:@"%@\n%@ (%ld)\n%@",
        error.localizedDescription ?: failure, error.domain, (long)error.code, error.userInfo] : failure;
    NSString *message = [NSString stringWithFormat:@"%@\n\n路径：%@\n\n无需另装独立 MemTrim；请保留此错误信息用于排查。",
        details, path.length ? path : @"<未解析>"];
    NSLog(@"[RelaxTune] MemTrim settings load failed: %@", message);
    UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"无法打开 MemTrim"
        message:message preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"确定" style:UIAlertActionStyleCancel handler:nil]];
    [self presentViewController:alert animated:YES completion:nil];
}
@end
