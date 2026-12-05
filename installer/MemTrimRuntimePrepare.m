#import <Foundation/Foundation.h>
#import <roothide.h>
#include "MemTrimRuntime.h"
#include <grp.h>
#include <pwd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char *argv[]) {
    (void)argv;
    @autoreleasepool {
        if (argc != 1) {fputs("RelaxTune MemTrim runtime: no arguments accepted\n", stderr);return 1;}
        struct passwd *mobile = getpwnam("mobile");
        if (!mobile || mobile->pw_uid == 0) {fputs("RelaxTune MemTrim runtime: mobile user unavailable\n", stderr);return 1;}
        uid_t uid = mobile->pw_uid;
        struct group *group = getgrnam("mobile");
        if (!group || group->gr_gid == 0) {fputs("RelaxTune MemTrim runtime: mobile group unavailable\n", stderr);return 1;}
        gid_t gid = group->gr_gid;
        NSString *resolved = jbroot(@"/var/mobile/Library/MemTrim");
        const char *representation = resolved.length ? resolved.fileSystemRepresentation : NULL;
        char *path = representation ? strdup(representation) : NULL;
        if (!path) {fputs("RelaxTune MemTrim runtime: RootHide path unavailable\n", stderr);return 1;}
        int result = RTPrepareMemTrimRuntime(path, uid, gid);
        free(path);
        return result;
    }
}
