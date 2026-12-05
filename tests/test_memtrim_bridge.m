// Reuse the FCU mock/platform implementation read-only, never its production handler.
// Import overlays BEFORE renaming the old, narrower PSList-only push mock. The real
// push capture is implemented on PSViewController below; FCU source/stubs stay intact.
#import <Preferences/PSViewController.h>
#import <Preferences/PSListController.h>
#define main RTFCUInfrastructureMain
#define pushController mt_legacy_fcu_pushController
#include "test_preferences_bridge.m"
#undef pushController
#undef main

@implementation PSViewController
- (void)pushController:(PSViewController *)controller animate:(BOOL)animated {
    self.rtPushed = controller;
    self.rtPushCount++;
    self.rtPushAnimated = animated;
}
@end

static NSString *const MTUnrooted = @"/Library/PreferenceBundles/MemTrimPrefs.bundle";
static NSString *const MTRooted = @"/fixture/mt-jbroot-unique/Library/PreferenceBundles/MemTrimPrefs.bundle";
static NSString *MTBundleInfoPath;
static NSDictionary *MTBundleInfo;
#if RT_MEMTRIM_WRONG_SUPER
@interface MTPreferencesController : NSObject
@property(nonatomic, strong) PSSpecifier *specifier;
@property(nonatomic, strong) PSViewController *parentController;
@property(nonatomic, strong) PSViewController *rootController;
@end
#else
@interface MTPreferencesController : PSViewController
@end
#endif
@implementation MTPreferencesController
- (instancetype)init {
    RTInitCalls++;
    if (RTNilInit) return nil;
    if ((self = [super init])) {
        // Non-nil defaults make omission of a nil-context assignment observable.
        self.specifier = [PSSpecifier new];
        self.parentController = [PSViewController new];
        self.rootController = [PSViewController new];
    }
    return self;
}
@end

// Intercept only MemTrim candidate paths during the synchronous handler dispatch.
// The reused FCU swizzles are never installed by this executable.
static BOOL MTIntercept(NSString *path) {
    return RTActive && path && ([path isEqual:MTUnrooted] || [path isEqual:MTRooted] ||
        [path isEqual:RTResolvedPath]);
}
@interface NSBundle (MTFixture)
+ (instancetype)mt_fixture_bundleWithPath:(NSString *)path;
@end
@implementation NSBundle (MTFixture)
+ (instancetype)mt_fixture_bundleWithPath:(NSString *)path {
    if (!MTIntercept(path)) return [self mt_fixture_bundleWithPath:path];
    RTBundleCalls++;
    RTBundlePath = path;
    return RTNilBundle ? nil : (id)RTBundle;
}
@end
@interface NSFileManager (MTFixture)
- (BOOL)mt_fixture_fileExistsAtPath:(NSString *)path isDirectory:(BOOL *)directory;
@end
@implementation NSFileManager (MTFixture)
- (BOOL)mt_fixture_fileExistsAtPath:(NSString *)path isDirectory:(BOOL *)directory {
    if (!MTIntercept(path)) return [self mt_fixture_fileExistsAtPath:path isDirectory:directory];
    RTFileCalls++;
    RTFilePath = path;
    if (directory) *directory = RTDirectory;
    return RTExists;
}
@end
static void MTSwizzle(void) {
    method_exchangeImplementations(class_getClassMethod(NSBundle.class, @selector(bundleWithPath:)),
        class_getClassMethod(NSBundle.class, @selector(mt_fixture_bundleWithPath:)));
    method_exchangeImplementations(class_getInstanceMethod(NSFileManager.class, @selector(fileExistsAtPath:isDirectory:)),
        class_getInstanceMethod(NSFileManager.class, @selector(mt_fixture_fileExistsAtPath:isDirectory:)));
}
static void MTInvoke(PSListController *root, PSSpecifier *specifier) {
    ((void (*)(id, SEL, id))objc_msgSend)(root, NSSelectorFromString(@"rtOpenMemTrim:"), specifier);
}
static PSSpecifier *MTButton(PSListController *root) {
    PSSpecifier *found = nil;
    NSUInteger count = 0;
    for (PSSpecifier *specifier in [root specifiers]) {
        if ([[specifier propertyForKey:@"id"] isEqual:@"RTMemTrimSettings"]) {
            found = specifier;
            count++;
        }
    }
    CHECK(count == 1, "one-button");
    return found;
}
static void MTMetadata(PSListController *root, PSSpecifier *specifier) {
    CHECK([RTLoadedName isEqual:@"Root"] && RTLoadedTarget == root, "plist-target");
    CHECK([root specifiers] == [root specifiers], "specifier-cache");
    CHECK([[specifier propertyForKey:@"cell"] isEqual:@"PSButtonCell"], "button-cell");
    CHECK([[specifier propertyForKey:@"label"] isEqual:@"MemTrim 内存优化"], "button-label");
    CHECK([[specifier propertyForKey:@"action"] isEqual:@"rtOpenMemTrim:"], "button-action");
    CHECK(![specifier propertyForKey:@"bundle"] && ![specifier propertyForKey:@"detail"], "no-raw-loader-entry");
    SEL action = NSSelectorFromString([specifier propertyForKey:@"action"] ?: @"");
    CHECK([root respondsToSelector:action], "handler-exists");
    NSMethodSignature *signature = [root methodSignatureForSelector:action];
    CHECK(signature && signature.numberOfArguments == 3 &&
        strcmp(signature.methodReturnType, @encode(void)) == 0 &&
        strcmp([signature getArgumentTypeAtIndex:2], @encode(id)) == 0, "handler-signature");
    CHECK([root respondsToSelector:NSSelectorFromString(@"rtOpenFakeClockUp:")], "retained-fcu-handler");
    CHECK(PSViewController.superclass == UIViewController.class &&
        PSListController.superclass == PSViewController.class, "preferences-real-hierarchy");
#if RT_MEMTRIM_WRONG_SUPER
    CHECK(MTPreferencesController.superclass == NSObject.class &&
        ![MTPreferencesController isSubclassOfClass:PSViewController.class], "wrong-super-fixture");
#else
    CHECK(MTPreferencesController.superclass == PSViewController.class &&
        ![MTPreferencesController isSubclassOfClass:PSListController.class], "donor-view-not-list");
#endif
    CHECK([MTBundleInfoPath.stringByDeletingLastPathComponent.lastPathComponent
        isEqual:@"MemTrimPrefs.bundle"], "bundle-directory-mapping");
    CHECK([MTBundleInfo[@"CFBundleName"] isEqual:@"MemTrimPrefs"] &&
        [MTBundleInfo[@"CFBundleExecutable"] isEqual:@"MemTrimPrefs"] &&
        [MTBundleInfo[@"CFBundleIdentifier"] isEqual:@"com.crctdd.memtrim"] &&
        [MTBundleInfo[@"CFBundlePackageType"] isEqual:@"BNDL"], "bundle-info-mapping");
    CHECK([MTBundleInfo[@"NSPrincipalClass"] isEqual:@"MTPreferencesController"] &&
        NSClassFromString(MTBundleInfo[@"NSPrincipalClass"]) == MTPreferencesController.class,
        "bundle-principal-mapping");
}
static void MTRunCase(NSString *name) {
    RTCase = name;
    RTCases++;
    RTReset();
    RTResolvedPath = MTRooted;
    // The fake bundle returns the class selected by the REAL shipped Info.plist.
    RTPrincipal = NSClassFromString(MTBundleInfo[@"NSPrincipalClass"]);
    PSListController *root = RTRoot();
    CHECK(root != nil, "real-root-class");
    PSSpecifier *specifier = MTButton(root);
    MTMetadata(root, specifier);
    NSDictionary *originalProperties = [specifier.properties copy];
    PSViewController *contextRoot = [PSViewController new];
    root.rootController = contextRoot;
    root.specifier = [PSSpecifier new]; // Distinct from the button, even for a nil sender.
    PSSpecifier *callerSpecifier = root.specifier;
    if ([name isEqual:@"metadata"]) {
        BOOL directory = YES;
        RTActive = YES;
        @try {
            CHECK([[NSFileManager defaultManager] fileExistsAtPath:RTPlistPath isDirectory:&directory] &&
                !directory, "foundation-filesystem-passthrough");
            CHECK([NSBundle bundleWithPath:[RTPlistPath stringByAppendingString:@".absent-mt-bundle"]] == nil,
                "foundation-bundle-passthrough");
        } @finally { RTActive = NO; }
        CHECK(RTJBCalls == 0 && RTFileCalls == 0 && RTBundleCalls == 0, "only-target-paths-mocked");
        [[NSFileManager defaultManager] fileExistsAtPath:MTRooted isDirectory:NULL];
        [NSBundle bundleWithPath:MTRooted];
        CHECK(RTFileCalls == 0 && RTBundleCalls == 0, "inactive-swizzles-passthrough");
        CHECK(RTBridgePreferenceCalls == 0 && RTBridgeNotificationCalls == 0, "metadata-no-side-effects");
        CHECK([specifier.properties isEqual:originalProperties], "specifier-not-mutated");
        return;
    }
    BOOL success = [@[@"fresh", @"already-loaded", @"nil-root-context", @"nil-specifier", @"repeated-open"] containsObject:name];
    NSString *fallback = nil;
    if ([name isEqual:@"missing-path"]) { RTExists = NO; fallback = @"找不到内置 MemTrim"; }
    if ([name isEqual:@"nil-path"]) { RTResolvedPath = nil; fallback = @"找不到内置 MemTrim"; }
    if ([name isEqual:@"empty-path"]) { RTResolvedPath = @""; fallback = @"找不到内置 MemTrim"; }
    if ([name isEqual:@"not-directory"]) { RTDirectory = NO; fallback = @"找不到内置 MemTrim"; }
    if ([name isEqual:@"nil-bundle"]) { RTNilBundle = YES; fallback = @"无法识别内置 MemTrim"; }
    if ([name hasPrefix:@"load-error"] || [name isEqual:@"load-nil-error"]) {
        RTLoadOK = NO;
        fallback = @"内置 MemTrim 设置包加载失败";
    }
    if ([name isEqual:@"load-error"] || [name isEqual:@"load-error-no-description"]) {
        NSDictionary *info = @{
            NSLocalizedDescriptionKey: @"dyld MemTrim fixture description",
            NSLocalizedFailureReasonErrorKey: @"dependent MT image missing fixture",
            NSUnderlyingErrorKey: [NSError errorWithDomain:@"MTUnderlyingDYLD" code:23
                userInfo:@{NSLocalizedDescriptionKey: @"underlying MT loader detail"}],
            @"BridgeProbe": @"kept-memtrim-user-info"
        };
        Class errorClass = [name isEqual:@"load-error"] ? NSError.class : RTNoDescriptionError.class;
        RTLoadError = [[errorClass alloc] initWithDomain:@"MTFixtureDYLD" code:317 userInfo:info];
    }
    if ([name isEqual:@"already-loaded"]) { RTLoaded = YES; RTLoadOK = NO; }
    if ([name isEqual:@"absent-principal"]) { RTPrincipal = Nil; fallback = @"主控制器缺失或类型不正确"; }
    if ([name isEqual:@"wrong-name"]) { RTPrincipal = RTWrongNameController.class; fallback = @"主控制器缺失或类型不正确"; }
    if ([name isEqual:@"wrong-principal"]) { RTPrincipal = NSString.class; fallback = @"主控制器缺失或类型不正确"; }
    if ([name isEqual:@"wrong-subclass"]) fallback = @"主控制器缺失或类型不正确";
    if ([name isEqual:@"init-nil"]) { RTNilInit = YES; fallback = @"无法创建 MemTrim"; }
    if ([name isEqual:@"nil-root-context"]) root.rootController = nil;
    PSViewController *expectedRoot = root.rootController;
    PSSpecifier *supplied = [name isEqual:@"nil-specifier"] ? nil : specifier;
    NSUInteger invocations = [name isEqual:@"repeated-open"] ? 2u : 1u;
    PSViewController *first = nil;
    RTActive = YES;
    @try {
        for (NSUInteger i = 0; i < invocations; i++) {
            MTInvoke(root, supplied);
            if (i == 0) first = root.rtPushed;
        }
    } @finally { RTActive = NO; }
    CHECK(RTJBCalls == invocations && [RTJBInput isEqual:MTUnrooted], "root-resolution");
    BOOL validPath = RTResolvedPath.length != 0;
    CHECK(RTFileCalls == (validPath ? invocations : 0u), "file-check-count");
    if (validPath) CHECK([RTFilePath isEqual:RTResolvedPath], "rooted-file-path");
    BOOL validDirectory = validPath && RTExists && RTDirectory;
    CHECK(RTBundleCalls == (validDirectory ? invocations : 0u), "bundle-check-count");
    if (RTBundleCalls) CHECK([RTBundlePath isEqual:RTResolvedPath], "rooted-bundle-path");
    BOOL hasBundle = validDirectory && !RTNilBundle;
    CHECK(RTLoadedCalls == (hasBundle ? invocations : 0u), "loaded-check-count");
    CHECK(RTLoadCalls == (hasBundle && !RTLoaded ? invocations : 0u), "load-count");
    BOOL usableBundle = hasBundle && (RTLoaded || RTLoadOK);
    CHECK(RTPrincipalCalls == (usableBundle ? invocations : 0u), "principal-check-count");
    if (success) {
        CHECK(root.rtPushCount == invocations && root.rtPushAnimated, "native-push");
        CHECK(root.rtPushed && [root.rtPushed class] == MTPreferencesController.class, "correct-controller");
        CHECK(root.rtPushed.specifier == supplied, "specifier-context");
        CHECK(root.rtPushed.parentController == root, "parent-context");
        CHECK(root.rtPushed.rootController == expectedRoot, "root-context");
        CHECK(RTInitCalls == invocations, "init-once-per-open");
        CHECK(root.rtPresentationCount == 0 && !root.rtPresented, "no-success-alert");
        if (invocations == 2) CHECK(first && root.rtPushed != first, "fresh-controller-per-open");
    } else {
        CHECK(root.rtPushCount == 0 && !root.rtPushed, "no-error-push");
        CHECK(root.rtPresentationCount == 1 && root.rtPresentationAnimated, "one-error-alert");
        CHECK([root.rtPresented isKindOfClass:UIAlertController.class], "concrete-alert");
        UIAlertController *alert = (UIAlertController *)root.rtPresented;
        CHECK([alert.title isEqual:@"无法打开 MemTrim"] &&
            alert.preferredStyle == UIAlertControllerStyleAlert, "error-alert-title");
        CHECK(alert.actions.count == 1 && [alert.actions.firstObject.title isEqual:@"确定"] &&
            alert.actions.firstObject.style == UIAlertActionStyleCancel, "dismiss-action");
        CHECK(alert.message.length > 0 && ![alert.message containsString:@"(null)"], "concrete-fallback");
        RTContains(alert.message, RTResolvedPath.length ? RTResolvedPath : @"<未解析>", "error-path");
        RTContains(alert.message, @"无需另装独立 MemTrim", "recovery-guidance");
        if (![name isEqual:@"load-error"]) RTContains(alert.message, fallback, "failure-fallback");
        if (RTLoadError) {
            RTContains(alert.message, @"MTFixtureDYLD", "error-domain");
            RTContains(alert.message, @"317", "error-code");
            RTContains(alert.message, @"kept-memtrim-user-info", "error-userinfo");
            RTContains(alert.message, @"dependent MT image missing fixture", "error-failure-reason");
            RTContains(alert.message, @"MTUnderlyingDYLD", "underlying-domain");
            if ([name isEqual:@"load-error"]) RTContains(alert.message, @"dyld MemTrim fixture description", "error-description");
        }
        CHECK(RTInitCalls == ([name isEqual:@"init-nil"] ? 1u : 0u), "no-invalid-init");
    }
    CHECK(RTBridgePreferenceCalls == 0, "no-preference-access-or-mutation");
    CHECK(RTBridgeNotificationCalls == 0, "no-global-notification");
    CHECK(root.specifier == callerSpecifier && root.rootController == expectedRoot,
        "caller-context-preserved");
    CHECK([specifier.properties isEqual:originalProperties], "specifier-not-mutated");
}

static int MTBaselineProbe(void) {
    PSListController *root = RTRoot();
    if (!root || ![root respondsToSelector:NSSelectorFromString(@"rtOpenFakeClockUp:")] ||
        [root respondsToSelector:NSSelectorFromString(@"rtOpenMemTrim:")]) {
        fputs("MT_BASELINE_UNEXPECTED_SOURCE_OR_CATEGORY\n", stderr);
        return 87;
    }
    @try {
        MTInvoke(root, [PSSpecifier new]);
        fputs("MT_BASELINE_UNEXPECTED_HANDLER_PRESENT\n", stderr);
        return 87;
    } @catch (NSException *exception) {
        if ([exception.name isEqual:NSInvalidArgumentException] &&
            [exception.reason containsString:@"rtOpenMemTrim:"] &&
            [exception.reason containsString:@"unrecognized selector"]) {
            puts("RT_MEMTRIM_BASELINE_MISSING_HANDLER sentinel=86");
            return 86;
        }
        fprintf(stderr, "MT_BASELINE_UNEXPECTED_EXCEPTION %s\n", exception.description.UTF8String);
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
            else if ([argument isEqual:@"--bundle-info"] && i + 1 < argc) MTBundleInfoPath = @(argv[++i]);
            else if ([argument isEqual:@"--case"] && i + 1 < argc) onlyCase = @(argv[++i]);
            else { fprintf(stderr, "Unknown/incomplete argument: %s\n", argv[i]); return 2; }
        }
        if (baseline) return MTBaselineProbe();
        if (!RTPlistPath.length || !MTBundleInfoPath.length) {
            fputs("--plist and --bundle-info required\n", stderr); return 2;
        }
        NSData *infoData = [NSData dataWithContentsOfFile:MTBundleInfoPath];
        id info = infoData ? [NSPropertyListSerialization propertyListWithData:infoData
            options:NSPropertyListImmutable format:NULL error:NULL] : nil;
        if (![info isKindOfClass:NSDictionary.class] ||
            ![info[@"NSPrincipalClass"] isKindOfClass:NSString.class]) {
            fputs("Invalid bundle Info.plist/principal mapping\n", stderr); return 2;
        }
        MTBundleInfo = info;
        NSArray<NSString *> *normalCases = @[@"metadata", @"missing-path", @"nil-path", @"empty-path",
            @"not-directory", @"nil-bundle", @"load-error", @"load-nil-error", @"load-error-no-description",
            @"absent-principal", @"wrong-name", @"wrong-principal", @"init-nil", @"fresh", @"already-loaded",
            @"nil-root-context", @"nil-specifier", @"repeated-open"];
#if RT_MEMTRIM_WRONG_SUPER
        NSArray<NSString *> *cases = @[@"wrong-subclass"];
#else
        NSArray<NSString *> *cases = normalCases;
#endif
        if (onlyCase && ![cases containsObject:onlyCase]) {
            fputs("Case not available in this fixture variant\n", stderr); return 2;
        }
        MTSwizzle();
        for (NSString *name in cases) {
            if (onlyCase && ![onlyCase isEqual:name]) continue;
            @try { MTRunCase(name); }
            @catch (NSException *exception) {
                RTActive = NO;
                RTFailures++;
                fprintf(stderr, "UNEXPECTED_EXCEPTION case=%s %s\n", name.UTF8String, exception.description.UTF8String);
            }
        }
        MTSwizzle();
        printf("RT_MEMTRIM_RESULT cases=%lu checks=%lu failures=%lu\n", (unsigned long)RTCases,
            (unsigned long)RTChecks, (unsigned long)RTFailures);
        return RTFailures ? 1 : 0;
    }
}
