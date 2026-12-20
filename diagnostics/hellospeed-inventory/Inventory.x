#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <mach-o/dyld.h>
#import <dlfcn.h>

#define LOGP(s, ...) NSLog(@"[HSDIAG] " s, ##__VA_ARGS__)
static void HSDScan(void) {
    int count = objc_getClassList(NULL, 0);
    if (count <= 0 || count > 50000) { LOGP(@"scan skipped: class count outside bound"); return; }
    Class *classes = (__unsafe_unretained Class *)calloc((size_t)count, sizeof(Class));
    if (!classes) { LOGP(@"scan skipped: allocation failed"); return; }
    int got = objc_getClassList(classes, count);
    unsigned int emitted = 0; const unsigned int limit = 80;
    for (int i = 0; i < got && emitted < limit; i++) {
        Class cls = classes[i];
        for (int metaPass = 0; metaPass < 2 && emitted < limit; metaPass++) {
            Class target = metaPass ? object_getClass(cls) : cls;
            unsigned int n = 0; Method *methods = class_copyMethodList(target, &n);
            for (unsigned int j = 0; methods && j < n && emitted < limit; j++) {
                IMP imp = method_getImplementation(methods[j]); Dl_info info;
                if (!dladdr((const void *)imp, &info) || !info.dli_fname || !info.dli_fbase || !strstr(info.dli_fname, "0HelloSpeed")) continue;
                uintptr_t off = (uintptr_t)imp - (uintptr_t)info.dli_fbase;
                SEL sel = method_getName(methods[j]); const char *types = method_getTypeEncoding(methods[j]);
                LOGP(@"%@ %@ %@ types=%s image=%@ +0x%lx", metaPass ? @"class" : @"instance", NSStringFromClass(cls), NSStringFromSelector(sel), types ?: "?", [NSString stringWithUTF8String:info.dli_fname], (unsigned long)off);
                emitted++;
            }
            free(methods);
        }
    }
    free(classes);
    LOGP(@"one-shot complete; matches=%u; cap=%u; zero is inconclusive", emitted, limit);
}
%ctor {
    @autoreleasepool {
        NSString *bid = NSBundle.mainBundle.bundleIdentifier;
        if (![bid isEqualToString:@"com.apple.springboard"]) return;
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(20 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{ @autoreleasepool { HSDScan(); } });
    }
}
