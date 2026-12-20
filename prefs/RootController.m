#import <Preferences/PSListController.h>
#import <Preferences/PSSpecifier.h>
#import <Preferences/PSTableCell.h>
#import <UIKit/UIKit.h>
#import <notify.h>
#import <roothide.h>

static CFStringRef const RTDomain = CFSTR("com.12233sjjs.relaxtune");

static id RTReadPreference(NSString *key) {
    CFPreferencesAppSynchronize(RTDomain);
    return CFBridgingRelease(CFPreferencesCopyAppValue((__bridge CFStringRef)key, RTDomain));
}

static void RTWritePreference(NSString *key, id value) {
    CFPreferencesSetAppValue((__bridge CFStringRef)key, (__bridge CFPropertyListRef)value, RTDomain);
    CFPreferencesAppSynchronize(RTDomain);
    // One notification per write. Unknown keys retain legacy full refresh.
    CFStringRef channel = CFSTR("com.12233sjjs.relaxtune.changed");
    if ([key isEqualToString:@"Network"] || [key isEqualToString:@"TCPNoDelay"])
        channel = CFSTR("com.12233sjjs.relaxtune.network");
    else if ([key isEqualToString:@"ZombieReap"])
        channel = CFSTR("com.12233sjjs.relaxtune.power");
    else if ([key isEqualToString:@"BalancedPower"])
        channel = CFSTR("com.12233sjjs.relaxtune.power");
    else if ([key isEqualToString:@"Enabled"])
        channel = CFSTR("com.12233sjjs.relaxtune.enabled");
    CFNotificationCenterPostNotification(CFNotificationCenterGetDarwinNotifyCenter(),
        channel, NULL, NULL, YES);
}

@interface RTRootController : PSListController
@end

@implementation RTRootController
- (void)viewDidLoad {
    [super viewDidLoad];
    self.navigationItem.rightBarButtonItem =
        [[UIBarButtonItem alloc] initWithTitle:@"注销" style:UIBarButtonItemStylePlain
                                       target:self action:@selector(rtRespring)];
}
- (void)rtRespring {
    UIAlertController *alert =
        [UIAlertController alertControllerWithTitle:@"注销 SpringBoard"
                                            message:@"保存设置并重新加载桌面？"
                                     preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"取消" style:UIAlertActionStyleCancel handler:nil]];
    [alert addAction:[UIAlertAction actionWithTitle:@"注销" style:UIAlertActionStyleDefault
                                            handler:^(UIAlertAction *action) {
        notify_post("com.12233sjjs.relaxtune.respring");
    }]];
    [self presentViewController:alert animated:YES completion:nil];
}
- (NSArray *)specifiers {
    if (!_specifiers) _specifiers = [self loadSpecifiersFromPlistName:@"Root" target:self];
    return _specifiers;
}
// Root.plist is parsed by this controller, not by PreferenceLoader's top-level
// entry converter. Resolve and load the external bundle before creating its UI.
- (void)rtOpenFakeClockUp:(PSSpecifier *)specifier {
    NSString *path = jbroot(@"/Library/PreferenceBundles/FakeClockUp.bundle");
    NSError *error = nil;
    NSString *failure = nil;
    NSBundle *bundle = nil;
    BOOL isDirectory = NO;
    if (!path.length || ![[NSFileManager defaultManager] fileExistsAtPath:path isDirectory:&isDirectory] || !isDirectory) {
        failure = @"找不到内置 FakeClockUp 设置包目录。";
    } else if (!(bundle = [NSBundle bundleWithPath:path])) {
        failure = @"无法识别内置 FakeClockUp 设置包。";
    } else if (![bundle isLoaded] && ![bundle loadAndReturnError:&error]) {
        failure = @"内置 FakeClockUp 设置包加载失败。";
    } else {
        Class controllerClass = bundle.principalClass;
        if (!controllerClass ||
            ![NSStringFromClass(controllerClass) isEqualToString:@"FakeClockUpSettingsController"] ||
            ![controllerClass isSubclassOfClass:PSListController.class]) {
            failure = @"设置包主控制器缺失或类型不正确。";
        } else {
            PSListController *controller = [[controllerClass alloc] init];
            if (controller) {
                controller.specifier = specifier;
                controller.parentController = self;
                controller.rootController = self.rootController;
                [self pushController:controller animate:YES];
                return;
            }
            failure = @"无法创建 FakeClockUp 设置控制器。";
        }
    }
    // A nil bundle can fail without producing NSError. Always show a concrete
    // fallback, and preserve dyld/underlying NSError details when available.
    NSString *details = error ? [NSString stringWithFormat:@"%@\n%@ (%ld)\n%@",
        error.localizedDescription ?: failure, error.domain, (long)error.code, error.userInfo] : failure;
    NSString *message = [NSString stringWithFormat:@"%@\n\n路径：%@\n\n无需另装独立 FakeClockUp；请保留此错误信息用于排查。",
        details, path.length ? path : @"<未解析>"];
    NSLog(@"[RelaxTune] FakeClockUp settings load failed: %@", message);
    UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"无法打开 FakeClockUp"
        message:message preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"确定" style:UIAlertActionStyleCancel handler:nil]];
    [self presentViewController:alert animated:YES completion:nil];
}
- (id)readPreferenceValue:(PSSpecifier *)specifier {
    NSString *key = [specifier propertyForKey:@"key"];
    id value = RTReadPreference(key);
    // Reserve exactly 2 for balanced; preserve legacy NSNumber semantics otherwise.
    if ([key isEqualToString:@"BalancedPower"]) {
        if ([value isKindOfClass:NSNumber.class] && [value isEqualToNumber:@2]) return @2;
        return @([value isKindOfClass:NSNumber.class] ? [value boolValue] : NO);
    }
    return value ?: [specifier propertyForKey:@"default"];
}
- (void)setPreferenceValue:(id)value specifier:(PSSpecifier *)specifier {
    RTWritePreference([specifier propertyForKey:@"key"], value);
}
@end
