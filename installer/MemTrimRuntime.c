#include "MemTrimRuntime.h"
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

static int rtGroupsAccepted(int count, const gid_t *groups, gid_t mobileGID) {
    return count == 0 || (count == 1 && groups != NULL && groups[0] == mobileGID);
}

static int rtFail(const char *operation) {
    fprintf(stderr, "RelaxTune MemTrim runtime: %s: errno=%d\n", operation, errno);
    return 1;
}

/* Query the count first, then copy exactly that one-entry representation.
 * Darwin may report the effective group; Linux may report an empty list. */
static int rtVerifyGroups(gid_t mobileGID) {
    gid_t groups[1];
    int count = getgroups(0, NULL);
    if (count < 0) return rtFail("query supplementary groups");
    if (count > 1) {
        errno = EPERM;
        return rtFail("unexpected supplementary groups");
    }
    if (count == 1) {
        int copied = getgroups(count, groups);
        if (copied < 0) return rtFail("copy supplementary groups");
        if (copied != count || !rtGroupsAccepted(copied, groups, mobileGID)) {
            errno = EPERM;
            return rtFail("supplementary group copy mismatch");
        }
    }
    return 0;
}

int RTPrepareMemTrimRuntime(const char *path, uid_t mobileUID, gid_t mobileGID) {
    /* Resolve paths/identities in the caller, but never mkdir/chown/chmod as root.
     * Existing mobile-owned directories remain usable; root-owned leftovers fail
     * closed rather than being repaired through a mobile-controlled pathname. */
    if (!path || path[0] != '/' || mobileUID == 0 || mobileGID == 0 ||
        getuid() != 0 || geteuid() != 0) {
        errno = EINVAL;
        return rtFail("invalid privileged invocation");
    }
    /* Darwin may report the effective group in getgroups(); explicitly request
     * the mobile group, then verify the platform's actual representation below. */
    if (setgroups(1, &mobileGID) != 0) return rtFail("set mobile supplementary group");
    if (setgid(mobileGID) != 0) return rtFail("drop group");
    /* With real/effective root this sets real/effective/saved UID on Darwin.
     * Do not replace it with seteuid (which would retain saved-root access). */
    if (setuid(mobileUID) != 0) return rtFail("drop user");

    if (getuid() != mobileUID || geteuid() != mobileUID ||
        getgid() != mobileGID || getegid() != mobileGID) {
        errno = EPERM;
        return rtFail("verify permanent mobile identity");
    }
    if (rtVerifyGroups(mobileGID) != 0) return 1;

    if (setuid(0) == 0) {
        errno = EPERM;
        return rtFail("root identity unexpectedly recoverable");
    }
    if (errno != EPERM) {
        errno = EPERM;
        return rtFail("root regain refusal returned unexpected errno");
    }
    if (getuid() != mobileUID || geteuid() != mobileUID ||
        getgid() != mobileGID || getegid() != mobileGID) {
        errno = EPERM;
        return rtFail("identity changed after root regain refusal");
    }
    if (rtVerifyGroups(mobileGID) != 0) return 1;

    /* From this point ALL path access and changes run as mobile, not root.
     * Even an intermediate symlink race cannot use this process to chown or
     * chmod a root-protected object. O_NOFOLLOW rejects an existing leaf link. */
    (void)umask(077);
    if (mkdir(path, 0700) != 0 && errno != EEXIST) return rtFail("create mobile runtime");
    int fd = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return rtFail("open runtime without following leaf symlink");
    struct stat info;
    if (fstat(fd, &info) != 0 || !S_ISDIR(info.st_mode) ||
        info.st_uid != mobileUID || info.st_gid != mobileGID) {
        int saved = errno ? errno : EPERM;
        (void)close(fd);errno = saved;
        return rtFail("runtime is not a mobile-owned directory");
    }
    int result = fchmod(fd, 0700);
    int saved = errno;
    (void)close(fd);
    if (result != 0) {errno = saved;return rtFail("set mobile runtime mode");}
    return 0;
}
