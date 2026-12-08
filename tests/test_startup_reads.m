// Actual Settings/Tweak/Network/Refresh are included before this fixture.
// Reuse only platform implementations and assertion helpers, not policy copies.
#define RT_STARTUP_REAL_REFRESH 1
#define main RTUnusedLazyLifecycleMain
#include "test_lazy_network.m"
#undef main

static void startOne(char name) {
    switch (name) {
        case 'T': RT_LAZY_TWEAK_CTOR(); break;
        case 'N': RT_STARTUP_NETWORK_CTOR(); break;
        case 'R': RT_STARTUP_REFRESH_CTOR(); break;
        default: abort();
    }
}
int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 8) return 2;
        const char *kind=argv[1], *order=argv[2];
        BOOL enabled=atoi(argv[3]), network=atoi(argv[4]), tcp=atoi(argv[5]);
        unsigned expectedLoads=(unsigned)atoi(argv[6]);
        BOOL mutateBetween=atoi(argv[7]);
        RTLazyCase="startup"; RTLazyOrder=order;
        @try {
            RTLazyMethods[0]=class_getClassMethod(RTLazySessionConfiguration.class,@selector(defaultSessionConfiguration));
            RTLazyMethods[1]=class_getClassMethod(RTLazySessionConfiguration.class,@selector(ephemeralSessionConfiguration));
            RTLazyOriginalIMPs[0]=currentIMP(0);RTLazyOriginalIMPs[1]=currentIMP(1);
            RTLazySocketEntry=&RTLazyOriginalSocket;
            BOOL app=strcmp(kind,"app")==0, sb=strcmp(kind,"springboard")==0;
            RTLazyBundleID=sb?@"com.apple.springboard":@"com.example.startup";
            RTLazyBundlePath=app||sb?@"/fixture/Example.app":@"/fixture/Extension.appex";
            setPreferences(enabled,network,tcp);
            BOOL firstRefresh=order[0]=='R';
            for (unsigned i=0;order[i];i++) {
                startOne(order[i]);
                if (i==0 && mutateBetween) setPreferences(!enabled,!network,!tcp);
            }
            unsigned loads=RTLazySyncs,reads=RTLazyPreferenceReads;
            check(loads==expectedLoads,"startup-exact-load-count");
            check(reads==loads*15,"startup-exact-preference-read-count");
            BOOL finalEnabled=mutateBetween?!enabled:enabled;
            BOOL finalNetwork=mutateBetween?!network:network;
            BOOL finalTCP=mutateBetween?!tcp:tcp;
            check(atomic_load(&RTEnabled)==finalEnabled && atomic_load(&RTNetwork)==finalNetwork &&
                  atomic_load(&RTTCPNoDelay)==finalTCP,"latest-constructor-settings-not-cached");
            BOOL refreshEnabled=mutateBetween&&!firstRefresh?!enabled:enabled;
            check(RTStartupDlopenCalls==(unsigned)refreshEnabled,"highrefresh-original-startup-policy");
            check(RTLazyObserverCount==(unsigned)(app||sb),"original-observer-count");
            if (!mutateBetween) installs(app&&enabled&&network,app&&enabled&&tcp,"startup-network-policy");
            if (app||sb) {
                for (unsigned i=0;i<4;i++) {
                    unsigned syncs=RTLazySyncs;
                    notify(i%2==0,YES,YES);
                    check(RTLazySyncs==syncs+1,"notification-always-reloads");
                    check(RTStartupDlopenCalls==(unsigned)refreshEnabled,"no-highrefresh-live-reload");
                }
                if(app) {configurations(NO);sockets(NO);installs(1,1,"network-notification-still-works");}
            }
            check(RTLazyPreferenceWrites==0,"no-setting-migration");
            check(RTLazyTimerCreates==0 && RTLazyTimerCancels==0,"no-new-timer");
            printf("RT_STARTUP_SAMPLE loads=%u reads=%u dlopen=%u\n",loads,reads,RTStartupDlopenCalls);
            printf("RT_STARTUP_RESULT checks=%u failures=%u\n",RTLazyChecks,RTLazyFailures);
            return RTLazyFailures?1:0;
        } @catch(NSException *e) {
            fprintf(stderr,"UNEXPECTED_EXCEPTION %s\n",e.description.UTF8String);return 3;
        }
    }
}
