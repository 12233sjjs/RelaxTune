// Compiled beside the ACTUAL prefs/RootController.m; no handler copy lives here.
#import <Foundation/Foundation.h>
#import <Preferences/PSListController.h>
#import <Preferences/PSSpecifier.h>
#import <Preferences/PSTableCell.h>
#import <roothide.h>
#import <objc/message.h>
#import <objc/runtime.h>
#include <stdio.h>
#include <string.h>

NSUInteger RTBridgePreferenceCalls, RTBridgeNotificationCalls;
Boolean RTBridgeSynchronize(CFStringRef domain) { RTBridgePreferenceCalls++; return true; }
CFPropertyListRef RTBridgeCopyValue(CFStringRef key, CFStringRef domain) {
    RTBridgePreferenceCalls++; return NULL;
}
void RTBridgeSetValue(CFStringRef key, CFPropertyListRef value, CFStringRef domain) {
    RTBridgePreferenceCalls++;
}
CFNotificationCenterRef RTBridgeDarwinCenter(void) { RTBridgeNotificationCalls++; return NULL; }
void RTBridgePost(CFNotificationCenterRef center, CFNotificationName name,
                  const void *object, CFDictionaryRef info, Boolean immediately) {
    RTBridgeNotificationCalls++;
}
int notify_post(const char *name) { RTBridgeNotificationCalls++; return 0; }

static NSString *RTPlistPath, *RTLoadedName;
static __weak id RTLoadedTarget;
@implementation UINavigationItem
@end
@implementation UIViewController
- (instancetype)init {
    if ((self = [super init])) _navigationItem = [UINavigationItem new];
    return self;
}
- (void)viewDidLoad {}
- (void)presentViewController:(UIViewController *)controller animated:(BOOL)animated
                   completion:(void (^)(void))completion {
    self.rtPresented = controller;
    self.rtPresentationCount++;
    self.rtPresentationAnimated = animated;
    if (completion) completion();
}
@end
@implementation UIBarButtonItem
- (instancetype)initWithTitle:(NSString *)title style:(UIBarButtonItemStyle)style
                       target:(id)target action:(SEL)action { return [super init]; }
@end
@implementation UITextField
@end
@implementation UIAlertAction
+ (instancetype)actionWithTitle:(NSString *)title style:(UIAlertActionStyle)style
                       handler:(void (^)(UIAlertAction *))handler {
    UIAlertAction *action = [self new];
    action.title = title;
    action.style = style;
    // Do not execute unrelated production action blocks during construction.
    return action;
}
@end
@implementation UIAlertController
+ (instancetype)alertControllerWithTitle:(NSString *)title message:(NSString *)message
                         preferredStyle:(UIAlertControllerStyle)style {
    UIAlertController *alert = [self new];
    alert.title = title;
    alert.message = message;
    alert.preferredStyle = style;
    alert.actions = [NSMutableArray new];
    alert.textFields = [NSMutableArray new];
    return alert;
}
- (void)addAction:(UIAlertAction *)action { [self.actions addObject:action]; }
- (void)addTextFieldWithConfigurationHandler:(void (^)(UITextField *))handler {
    UITextField *field = [UITextField new];
    [self.textFields addObject:field];
    if (handler) handler(field);
}
@end
@implementation PSSpecifier
- (id)propertyForKey:(NSString *)key { return self.properties[key]; }
@end
@implementation PSTableCell
@end
@implementation PSListController
- (NSArray *)loadSpecifiersFromPlistName:(NSString *)name target:(id)target {
    RTLoadedName = name;
    RTLoadedTarget = target;
    // Only the platform plist-to-specifier adapter is substituted.
    NSData *data = [NSData dataWithContentsOfFile:RTPlistPath];
    NSDictionary *plist = data ? [NSPropertyListSerialization propertyListWithData:data
        options:NSPropertyListImmutable format:NULL error:NULL] : nil;
    NSMutableArray *result = [NSMutableArray new];
    for (NSDictionary *item in plist[@"items"]) {
        PSSpecifier *specifier = [PSSpecifier new];
        specifier.properties = [item mutableCopy];
        [result addObject:specifier];
    }
    return result;
}
- (NSArray *)specifiers { return _specifiers; }
- (void)pushController:(PSListController *)controller animate:(BOOL)animated {
    self.rtPushed = controller;
    self.rtPushCount++;
    self.rtPushAnimated = animated;
}
@end

static BOOL RTActive, RTExists, RTDirectory, RTNilBundle, RTLoaded, RTLoadOK, RTNilInit;
static NSUInteger RTJBCalls, RTFileCalls, RTBundleCalls, RTLoadedCalls, RTLoadCalls;
static NSUInteger RTPrincipalCalls, RTInitCalls;
static NSString *RTResolvedPath, *RTJBInput, *RTFilePath, *RTBundlePath;
static NSError *RTLoadError;
static Class RTPrincipal;
static NSString *const RTUnrooted = @"/Library/PreferenceBundles/FakeClockUp.bundle";
static NSString *const RTRooted = @"/fixture/jbroot-unique/Library/PreferenceBundles/FakeClockUp.bundle";
NSString *RTBridgeJBRoot(NSString *path) {
    RTJBCalls++;
    RTJBInput = path;
    return RTResolvedPath;
}

// Separate process variant provides the exact name but NOT the required superclass.
#if RT_BRIDGE_WRONG_SUPER
@interface FakeClockUpSettingsController : NSObject
@property(nonatomic, strong) PSSpecifier *specifier;
@property(nonatomic, strong) PSListController *parentController;
@property(nonatomic, strong) PSListController *rootController;
@end
#else
@interface FakeClockUpSettingsController : PSListController
@end
#endif
@implementation FakeClockUpSettingsController
- (instancetype)init {
    RTInitCalls++;
    if (RTNilInit) return nil;
    return [super init];
}
@end
@interface RTWrongNameController : PSListController
@end
@implementation RTWrongNameController
@end
@interface RTNoDescriptionError : NSError
@end
@implementation RTNoDescriptionError
- (NSString *)localizedDescription { return nil; }
@end

@interface RTMockBundle : NSObject
@end
@implementation RTMockBundle
- (BOOL)isLoaded { RTLoadedCalls++; return RTLoaded; }
- (BOOL)loadAndReturnError:(NSError **)error {
    RTLoadCalls++;
    if (error) *error = RTLoadError;
    return RTLoadOK;
}
- (Class)principalClass { RTPrincipalCalls++; return RTPrincipal; }
@end
static RTMockBundle *RTBundle;
static BOOL RTInterceptPath(NSString *path) {
    // Do not intercept Foundation's own resource/bundle/filesystem operations.
    // Only synchronous calls from this handler for its two candidate paths qualify.
    return RTActive && path && ([path isEqual:RTResolvedPath] || [path isEqual:RTUnrooted]);
}
@interface NSBundle (RTBridgeSwizzle)
+ (instancetype)rt_bridge_bundleWithPath:(NSString *)path;
@end
@implementation NSBundle (RTBridgeSwizzle)
+ (instancetype)rt_bridge_bundleWithPath:(NSString *)path {
    if (!RTInterceptPath(path)) return [self rt_bridge_bundleWithPath:path];
    RTBundleCalls++;
    RTBundlePath = path;
    return RTNilBundle ? nil : (id)RTBundle;
}
@end
@interface NSFileManager (RTBridgeSwizzle)
- (BOOL)rt_bridge_fileExistsAtPath:(NSString *)path isDirectory:(BOOL *)directory;
@end
@implementation NSFileManager (RTBridgeSwizzle)
- (BOOL)rt_bridge_fileExistsAtPath:(NSString *)path isDirectory:(BOOL *)directory {
    if (!RTInterceptPath(path)) return [self rt_bridge_fileExistsAtPath:path isDirectory:directory];
    RTFileCalls++;
    RTFilePath = path;
    if (directory) *directory = RTDirectory;
    return RTExists;
}
@end
static void RTSwizzle(void) {
    method_exchangeImplementations(class_getClassMethod(NSBundle.class, @selector(bundleWithPath:)),
        class_getClassMethod(NSBundle.class, @selector(rt_bridge_bundleWithPath:)));
    method_exchangeImplementations(class_getInstanceMethod(NSFileManager.class, @selector(fileExistsAtPath:isDirectory:)),
        class_getInstanceMethod(NSFileManager.class, @selector(rt_bridge_fileExistsAtPath:isDirectory:)));
}

static NSUInteger RTFailures, RTChecks, RTCases;
static NSString *RTCase;
#define CHECK(condition, label) do { \
    RTChecks++; \
    if (!(condition)) { \
        RTFailures++; \
        fprintf(stderr, "ASSERTION_FAILED case=%s check=%s\n", RTCase.UTF8String, label); \
    } \
} while (0)
static void RTContains(NSString *text, NSString *token, const char *label) {
    CHECK(text && [text containsString:token], label);
}
static PSListController *RTRoot(void) {
    return [[NSClassFromString(@"RTRootController") alloc] init];
}
static void RTInvoke(PSListController *root, PSSpecifier *specifier) {
    ((void (*)(id, SEL, id))objc_msgSend)(root, NSSelectorFromString(@"rtOpenFakeClockUp:"), specifier);
}
static void RTReset(void) {
    RTActive = NO;
    RTExists = RTDirectory = RTLoadOK = YES;
    RTNilBundle = RTLoaded = RTNilInit = NO;
    RTJBCalls = RTFileCalls = RTBundleCalls = RTLoadedCalls = RTLoadCalls = 0;
    RTPrincipalCalls = RTInitCalls = RTBridgePreferenceCalls = RTBridgeNotificationCalls = 0;
    RTResolvedPath = RTRooted;
    RTJBInput = RTFilePath = RTBundlePath = nil;
    RTLoadError = nil;
    RTPrincipal = FakeClockUpSettingsController.class;
    RTLoadedName = nil;
    RTLoadedTarget = nil;
    RTBundle = [RTMockBundle new];
}
static PSSpecifier *RTButton(PSListController *root) {
    PSSpecifier *found = nil;
    NSUInteger count = 0;
    for (PSSpecifier *specifier in [root specifiers]) {
        if ([[specifier propertyForKey:@"id"] isEqual:@"RTFakeClockUpSettings"]) {
            found = specifier;
            count++;
        }
    }
    CHECK(count == 1, "one-button");
    return found;
}
static void RTMetadata(PSListController *root, PSSpecifier *specifier) {
    CHECK([RTLoadedName isEqual:@"Root"] && RTLoadedTarget == root, "plist-target");
    CHECK([root specifiers] == [root specifiers], "specifier-cache");
    CHECK([[specifier propertyForKey:@"cell"] isEqual:@"PSButtonCell"], "button-cell");
    CHECK([[specifier propertyForKey:@"action"] isEqual:@"rtOpenFakeClockUp:"], "button-action");
    CHECK(![specifier propertyForKey:@"bundle"] && ![specifier propertyForKey:@"detail"], "no-raw-loader-entry");
    SEL action = NSSelectorFromString([specifier propertyForKey:@"action"] ?: @"");
    CHECK([root respondsToSelector:action], "handler-exists");
    NSMethodSignature *signature = [root methodSignatureForSelector:action];
    CHECK(signature && signature.numberOfArguments == 3 &&
        strcmp(signature.methodReturnType, @encode(void)) == 0 &&
        strcmp([signature getArgumentTypeAtIndex:2], @encode(id)) == 0, "handler-signature");
}
static void RTRunCase(NSString *name) {
    RTCase = name;
    RTCases++;
    RTReset();
    PSListController *root = RTRoot();
    CHECK(root != nil, "real-root-class");
    PSSpecifier *specifier = RTButton(root);
    RTMetadata(root, specifier);
    NSDictionary *originalProperties = [specifier.properties copy];
    PSListController *contextRoot = [PSListController new];
    root.rootController = contextRoot;
    if ([name isEqual:@"metadata"]) {
        BOOL directory = YES;
        RTActive = YES;
        @try {
            CHECK([[NSFileManager defaultManager] fileExistsAtPath:RTPlistPath isDirectory:&directory] &&
                !directory, "foundation-filesystem-passthrough");
            NSString *unrelated = [RTPlistPath stringByAppendingString:@".missing-bundle-fixture"];
            CHECK([NSBundle bundleWithPath:unrelated] == nil, "foundation-bundle-passthrough");
        } @finally { RTActive = NO; }
        CHECK(RTFileCalls == 0 && RTBundleCalls == 0, "only-target-paths-mocked");
        [[NSFileManager defaultManager] fileExistsAtPath:RTRooted isDirectory:NULL];
        [NSBundle bundleWithPath:RTRooted];
        CHECK(RTFileCalls == 0 && RTBundleCalls == 0, "inactive-swizzles-passthrough");
        CHECK(RTBridgePreferenceCalls == 0 && RTBridgeNotificationCalls == 0, "metadata-no-side-effects");
        return;
    }
    BOOL success = [@[@"fresh", @"already-loaded", @"nil-root-context"] containsObject:name];
    NSString *fallback = nil;
    if ([name isEqual:@"missing-path"]) { RTExists = NO; fallback = @"找不到内置"; }
    if ([name isEqual:@"nil-path"]) { RTResolvedPath = nil; fallback = @"找不到内置"; }
    if ([name isEqual:@"empty-path"]) { RTResolvedPath = @""; fallback = @"找不到内置"; }
    if ([name isEqual:@"not-directory"]) { RTDirectory = NO; fallback = @"找不到内置"; }
    if ([name isEqual:@"nil-bundle"]) { RTNilBundle = YES; fallback = @"无法识别"; }
    if ([name hasPrefix:@"load-error"] || [name isEqual:@"load-nil-error"]) {
        RTLoadOK = NO;
        fallback = @"设置包加载失败";
    }
    if ([name isEqual:@"load-error"] || [name isEqual:@"load-error-no-description"]) {
        NSDictionary *info = @{
            NSLocalizedDescriptionKey: @"dyld fixture description",
            NSLocalizedFailureReasonErrorKey: @"dependent image missing fixture",
            NSUnderlyingErrorKey: [NSError errorWithDomain:@"UnderlyingDYLD" code:23
                userInfo:@{NSLocalizedDescriptionKey: @"underlying loader detail"}],
            @"BridgeProbe": @"kept-user-info"
        };
        Class errorClass = [name isEqual:@"load-error"] ? NSError.class : RTNoDescriptionError.class;
        RTLoadError = [[errorClass alloc] initWithDomain:@"RTFixtureDYLD" code:317 userInfo:info];
    }
    if ([name isEqual:@"already-loaded"]) {
        RTLoaded = YES;
        RTLoadOK = NO; // A needless load must be detected, not silently succeed.
    }
    if ([name isEqual:@"absent-principal"]) { RTPrincipal = Nil; fallback = @"主控制器缺失或类型不正确"; }
    if ([name isEqual:@"wrong-name"]) { RTPrincipal = RTWrongNameController.class; fallback = @"主控制器缺失或类型不正确"; }
    if ([name isEqual:@"wrong-principal"]) { RTPrincipal = NSString.class; fallback = @"主控制器缺失或类型不正确"; }
    if ([name isEqual:@"wrong-subclass"]) { fallback = @"主控制器缺失或类型不正确"; }
    if ([name isEqual:@"init-nil"]) { RTNilInit = YES; fallback = @"无法创建"; }
    if ([name isEqual:@"nil-root-context"]) root.rootController = nil;
    RTActive = YES;
    @try { RTInvoke(root, specifier); }
    @finally { RTActive = NO; }
    CHECK(RTJBCalls == 1 && [RTJBInput isEqual:RTUnrooted], "root-resolution");
    BOOL validPath = RTResolvedPath.length != 0;
    CHECK(RTFileCalls == (validPath ? 1u : 0u), "file-check-count");
    if (validPath) CHECK([RTFilePath isEqual:RTResolvedPath], "rooted-file-path");
    BOOL validDirectory = validPath && RTExists && RTDirectory;
    CHECK(RTBundleCalls == (validDirectory ? 1u : 0u), "bundle-check-count");
    if (RTBundleCalls) CHECK([RTBundlePath isEqual:RTResolvedPath], "rooted-bundle-path");
    BOOL hasBundle = validDirectory && !RTNilBundle;
    CHECK(RTLoadedCalls == (hasBundle ? 1u : 0u), "loaded-check-count");
    CHECK(RTLoadCalls == (hasBundle && !RTLoaded ? 1u : 0u), "load-count");
    BOOL usableBundle = hasBundle && (RTLoaded || RTLoadOK);
    CHECK(RTPrincipalCalls == (usableBundle ? 1u : 0u), "principal-check-count");
    if (success) {
        CHECK(root.rtPushCount == 1 && root.rtPushAnimated, "native-push");
        CHECK(root.rtPushed && [root.rtPushed class] == FakeClockUpSettingsController.class, "correct-controller");
        CHECK(root.rtPushed.specifier == specifier, "specifier-context");
        CHECK(root.rtPushed.parentController == root, "parent-context");
        CHECK(root.rtPushed.rootController == root.rootController, "root-context");
        CHECK(RTInitCalls == 1, "init-once");
        CHECK(root.rtPresentationCount == 0 && !root.rtPresented, "no-success-alert");
    } else {
        CHECK(root.rtPushCount == 0 && !root.rtPushed, "no-error-push");
        CHECK(root.rtPresentationCount == 1 && root.rtPresentationAnimated, "one-error-alert");
        CHECK([root.rtPresented isKindOfClass:UIAlertController.class], "concrete-alert");
        UIAlertController *alert = (UIAlertController *)root.rtPresented;
        CHECK([alert.title isEqual:@"无法打开 FakeClockUp"] &&
              alert.preferredStyle == UIAlertControllerStyleAlert, "error-alert-title");
        CHECK(alert.actions.count == 1 && [alert.actions.firstObject.title isEqual:@"确定"] &&
              alert.actions.firstObject.style == UIAlertActionStyleCancel, "dismiss-action");
        CHECK(alert.message.length > 0 && ![alert.message containsString:@"(null)"], "concrete-fallback");
        RTContains(alert.message, RTResolvedPath.length ? RTResolvedPath : @"<未解析>", "error-path");
        RTContains(alert.message, @"无需另装独立 FakeClockUp", "recovery-guidance");
        if (![name isEqual:@"load-error"]) RTContains(alert.message, fallback, "failure-fallback");
        if (RTLoadError) {
            RTContains(alert.message, @"RTFixtureDYLD", "error-domain");
            RTContains(alert.message, @"317", "error-code");
            RTContains(alert.message, @"kept-user-info", "error-userinfo");
            RTContains(alert.message, @"dependent image missing fixture", "error-failure-reason");
            RTContains(alert.message, @"UnderlyingDYLD", "underlying-domain");
            if ([name isEqual:@"load-error"]) RTContains(alert.message, @"dyld fixture description", "error-description");
        }
        CHECK(RTInitCalls == ([name isEqual:@"init-nil"] ? 1u : 0u), "no-invalid-init");
    }
    CHECK(RTBridgePreferenceCalls == 0, "no-preference-access-or-mutation");
    CHECK(RTBridgeNotificationCalls == 0, "no-global-notification");
    CHECK([specifier.properties isEqual:originalProperties], "specifier-not-mutated");
}

static int RTBaselineProbe(void) {
    PSListController *root = RTRoot();
    PSSpecifier *specifier = [PSSpecifier new];
    @try {
        // Dispatch the missing selector: absence alone is NOT our negative control.
        RTInvoke(root, specifier);
        fputs("BASELINE_UNEXPECTED_HANDLER_PRESENT\n", stderr);
        return 0;
    } @catch (NSException *exception) {
        if ([exception.name isEqual:NSInvalidArgumentException] &&
            [exception.reason containsString:@"rtOpenFakeClockUp:"] &&
            [exception.reason containsString:@"unrecognized selector"]) {
            puts("RT_BRIDGE_BASELINE_MISSING_HANDLER sentinel=86");
            return 86;
        }
        fprintf(stderr, "BASELINE_UNEXPECTED_EXCEPTION %s\n", exception.description.UTF8String);
        return 87;
    }
}
int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSString *onlyCase = nil;
        BOOL baseline = NO;
        for (int i = 1; i < argc; i++) {
            NSString *argument = @(argv[i]);
            if ([argument isEqual:@"--baseline-missing-handler"]) baseline = YES;
            else if ([argument isEqual:@"--plist"] && i + 1 < argc) RTPlistPath = @(argv[++i]);
            else if ([argument isEqual:@"--case"] && i + 1 < argc) onlyCase = @(argv[++i]);
            else { fprintf(stderr, "Unknown/incomplete argument: %s\n", argv[i]); return 2; }
        }
        if (baseline) return RTBaselineProbe();
        if (!RTPlistPath.length) { fputs("--plist required\n", stderr); return 2; }
        NSArray<NSString *> *normalCases = @[@"metadata", @"missing-path", @"nil-path", @"empty-path",
            @"not-directory", @"nil-bundle", @"load-error", @"load-nil-error",
            @"load-error-no-description", @"absent-principal", @"wrong-name", @"wrong-principal",
            @"init-nil", @"fresh", @"already-loaded", @"nil-root-context"];
#if RT_BRIDGE_WRONG_SUPER
        NSArray<NSString *> *cases = @[@"wrong-subclass"];
#else
        NSArray<NSString *> *cases = normalCases;
#endif
        if (onlyCase && ![cases containsObject:onlyCase]) {
            fputs("Case not available in this fixture variant\n", stderr); return 2;
        }
        RTSwizzle();
        for (NSString *name in cases) {
            if (onlyCase && ![onlyCase isEqual:name]) continue;
            @try { RTRunCase(name); }
            @catch (NSException *exception) {
                RTActive = NO;
                RTFailures++;
                fprintf(stderr, "UNEXPECTED_EXCEPTION case=%s %s\n", name.UTF8String,
                    exception.description.UTF8String);
            }
        }
        RTSwizzle(); // Exchange back before leaving this isolated executable.
        printf("RT_BRIDGE_RESULT cases=%lu checks=%lu failures=%lu\n",
            (unsigned long)RTCases, (unsigned long)RTChecks, (unsigned long)RTFailures);
        return RTFailures ? 1 : 0;
    }
}
