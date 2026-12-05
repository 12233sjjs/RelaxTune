#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>

#define MOBILE_UID ((uid_t)501)
#define MOBILE_GID ((gid_t)501)
#define TEST_FD 42
#define TEST_PATH "/var/mobile/Library/MemTrim"
enum groups { EMPTY, MOBILE, WRONG, EXTRA, COUNT_ERROR, COPY_ERROR, COPY_SHORT, COPY_LONG };
enum failure { NONE, SETGROUPS_ERROR, SETGID_ERROR, SETUID_ERROR };
enum regain { REFUSED, REGAINED, WRONG_ERRNO, NO_ERRNO };
enum idbit { RUID = 1, EUID = 2, RGID = 4, EGID = 8 };
typedef struct {
    enum groups before, after;
    unsigned bad_drop_ids, bad_after_ids;
    enum failure fail;
    enum regain regain;
} config_t;
typedef struct {
    const char *name;
    config_t config;
    int result, fs, queries, copies, regains;
} case_t;
static config_t cfg;
static uid_t ruid, euid;
static gid_t rgid, egid;
static unsigned id_reads[2];
static int groups_ok[2], queried[2], stage;
static int fs_calls, premature_fs, errors;
static int setgroups_calls, setgid_calls, drop_calls, count_calls, copy_calls, regain_calls;
static int refused_errno;
static int phase(void) { return regain_calls != 0; }
static uid_t mock_getuid(void) { if (stage == 3) id_reads[phase()] |= RUID; return ruid; }
static uid_t mock_geteuid(void) { if (stage == 3) id_reads[phase()] |= EUID; return euid; }
static gid_t mock_getgid(void) { if (stage == 3) id_reads[phase()] |= RGID; return rgid; }
static gid_t mock_getegid(void) { if (stage == 3) id_reads[phase()] |= EGID; return egid; }
static int mock_setgroups(size_t n, const gid_t *g) {
    ++setgroups_calls;
    if (stage != 0 || n != 1 || g == NULL || g[0] != MOBILE_GID) ++errors;
    if (cfg.fail == SETGROUPS_ERROR) { errno = EPERM; return -1; }
    stage = 1; return 0;
}
static int mock_setgid(gid_t g) {
    ++setgid_calls;
    if (stage != 1 || g != MOBILE_GID) ++errors;
    if (cfg.fail == SETGID_ERROR) { errno = EPERM; return -1; }
    rgid = (cfg.bad_drop_ids & RGID) ? (gid_t)99 : g;
    egid = (cfg.bad_drop_ids & EGID) ? (gid_t)99 : g;
    stage = 2; return 0;
}
static int mock_setuid(uid_t u) {
    if (u == MOBILE_UID) {
        ++drop_calls;
        if (stage != 2) ++errors;
        if (cfg.fail == SETUID_ERROR) { errno = EPERM; return -1; }
        ruid = (cfg.bad_drop_ids & RUID) ? (uid_t)99 : u;
        euid = (cfg.bad_drop_ids & EUID) ? (uid_t)99 : u;
        stage = 3; return 0;
    }
    if (u != 0) { ++errors; errno = EINVAL; return -1; }
    if (stage != 3 || id_reads[0] != 15u || !groups_ok[0]) ++errors;
    ++regain_calls;
    if (cfg.regain == REGAINED) { ruid = euid = 0; return 0; }
    if (cfg.bad_after_ids & RUID) ruid = 0;
    if (cfg.bad_after_ids & EUID) euid = 0;
    if (cfg.bad_after_ids & RGID) rgid = 0;
    if (cfg.bad_after_ids & EGID) egid = 0;
    refused_errno = cfg.regain == WRONG_ERRNO ? EIO : cfg.regain == NO_ERRNO ? 0 : EPERM;
    errno = refused_errno;
    return -1;
}
static int mock_getgroups(int n, gid_t *g) {
    int p = phase();
    enum groups kind = p ? cfg.after : cfg.before;
    if (stage != 3) ++errors;
    if (n == 0 && g == NULL) {
        ++count_calls; queried[p] = 1;
        if (kind == COUNT_ERROR) { errno = EIO; return -1; }
        if (kind == EXTRA) return 2;
        if (kind == EMPTY) { groups_ok[p] = 1; return 0; }
        return 1;
    }
    ++copy_calls;
    if (n != 1 || g == NULL || !queried[p]) { ++errors; errno = EINVAL; return -1; }
    if (kind == COPY_ERROR) { errno = EIO; return -1; }
    if (kind == COPY_SHORT) return 0;
    if (kind == COPY_LONG) return 2;
    g[0] = kind == WRONG ? (gid_t)88 : MOBILE_GID;
    groups_ok[p] = kind == MOBILE;
    return 1;
}
static void filesystem_entry(void) {
    ++fs_calls;
    if (stage != 3 || ruid != MOBILE_UID || euid != MOBILE_UID ||
        rgid != MOBILE_GID || egid != MOBILE_GID || regain_calls != 1 ||
        refused_errno != EPERM || id_reads[0] != 15u || id_reads[1] != 15u ||
        !groups_ok[0] || !groups_ok[1]) ++premature_fs;
}
static mode_t mock_umask(mode_t m) { filesystem_entry(); if (m != 077) ++errors; return 0; }
static int mock_mkdir(const char *p, mode_t m) {
    filesystem_entry(); if (strcmp(p, TEST_PATH) || m != 0700) ++errors; return 0;
}
static int mock_open(const char *p, int flags, ...) {
    filesystem_entry();
    if (strcmp(p, TEST_PATH) || flags != (O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC)) ++errors;
    return TEST_FD;
}
static int mock_fstat(int fd, struct stat *s) {
    filesystem_entry(); if (fd != TEST_FD) ++errors;
    memset(s, 0, sizeof(*s)); s->st_mode = S_IFDIR | 0700;
    s->st_uid = MOBILE_UID; s->st_gid = MOBILE_GID; return 0;
}
static int mock_fchmod(int fd, mode_t m) {
    filesystem_entry(); if (fd != TEST_FD || m != 0700) ++errors; return 0;
}
static int mock_close(int fd) { filesystem_entry(); if (fd != TEST_FD) ++errors; return 0; }
#define getuid mock_getuid
#define geteuid mock_geteuid
#define getgid mock_getgid
#define getegid mock_getegid
#define setgroups mock_setgroups
#define setgid mock_setgid
#define setuid mock_setuid
#define getgroups mock_getgroups
#define umask mock_umask
#define mkdir mock_mkdir
#define open mock_open
#define fstat mock_fstat
#define fchmod mock_fchmod
#define close mock_close
#include "../installer/MemTrimRuntime.c"
#undef getuid
#undef geteuid
#undef getgid
#undef getegid
#undef setgroups
#undef setgid
#undef setuid
#undef getgroups
#undef umask
#undef mkdir
#undef open
#undef fstat
#undef fchmod
#undef close

#define REQUIRE(expr) do { if (!(expr)) { \
    fprintf(stderr, "ASSERTION_FAILED %s: %s\n", t->name, #expr); return 1; \
} } while (0)
static int run_case(const case_t *t) {
    cfg = t->config; ruid = euid = 0; rgid = egid = 0;
    memset(id_reads, 0, sizeof(id_reads)); memset(groups_ok, 0, sizeof(groups_ok));
    memset(queried, 0, sizeof(queried)); stage = fs_calls = premature_fs = errors = 0;
    setgroups_calls = setgid_calls = drop_calls = count_calls = copy_calls = regain_calls = 0;
    refused_errno = 0; errno = 0;
    int result = RTPrepareMemTrimRuntime(TEST_PATH, MOBILE_UID, MOBILE_GID);
    REQUIRE(result == t->result);
    REQUIRE(fs_calls == t->fs);
    REQUIRE(premature_fs == 0);
    REQUIRE(errors == 0);
    REQUIRE(setgroups_calls == 1);
    REQUIRE(setgid_calls == (cfg.fail == SETGROUPS_ERROR ? 0 : 1));
    REQUIRE(drop_calls == (cfg.fail == SETGROUPS_ERROR || cfg.fail == SETGID_ERROR ? 0 : 1));
    REQUIRE(count_calls == t->queries);
    REQUIRE(copy_calls == t->copies);
    REQUIRE(regain_calls == t->regains);
    printf("PASS %s fs=%d queries=%d copies=%d\n", t->name, fs_calls, count_calls, copy_calls);
    return 0;
}
int main(void) {
    static const case_t cases[] = {
        {"linux-empty", {0}, 0, 6, 2, 0, 1},
        {"darwin-mobile", {.before=MOBILE, .after=MOBILE}, 0, 6, 2, 2, 1},
        {"wrong-single-group", {.before=WRONG}, 1, 0, 1, 1, 0},
        {"extra-groups", {.before=EXTRA}, 1, 0, 1, 0, 0},
        {"count-error", {.before=COUNT_ERROR}, 1, 0, 1, 0, 0},
        {"copy-error", {.before=COPY_ERROR}, 1, 0, 1, 1, 0},
        {"copy-short-mismatch", {.before=COPY_SHORT}, 1, 0, 1, 1, 0},
        {"copy-long-mismatch", {.before=COPY_LONG}, 1, 0, 1, 1, 0},
        {"setgroups-failure", {.fail=SETGROUPS_ERROR}, 1, 0, 0, 0, 0},
        {"setgid-failure", {.fail=SETGID_ERROR}, 1, 0, 0, 0, 0},
        {"setuid-failure", {.fail=SETUID_ERROR}, 1, 0, 0, 0, 0},
        {"drop-ruid-mismatch", {.bad_drop_ids=RUID}, 1, 0, 0, 0, 0},
        {"drop-euid-mismatch", {.bad_drop_ids=EUID}, 1, 0, 0, 0, 0},
        {"drop-rgid-mismatch", {.bad_drop_ids=RGID}, 1, 0, 0, 0, 0},
        {"drop-egid-mismatch", {.bad_drop_ids=EGID}, 1, 0, 0, 0, 0},
        {"root-regain-succeeded", {.regain=REGAINED}, 1, 0, 1, 0, 1},
        {"regain-wrong-errno", {.regain=WRONG_ERRNO}, 1, 0, 1, 0, 1},
        {"regain-no-errno", {.regain=NO_ERRNO}, 1, 0, 1, 0, 1},
        {"after-ruid-mismatch", {.bad_after_ids=RUID}, 1, 0, 1, 0, 1},
        {"after-euid-mismatch", {.bad_after_ids=EUID}, 1, 0, 1, 0, 1},
        {"after-rgid-mismatch", {.bad_after_ids=RGID}, 1, 0, 1, 0, 1},
        {"after-egid-mismatch", {.bad_after_ids=EGID}, 1, 0, 1, 0, 1},
        {"after-wrong-group", {.after=WRONG}, 1, 0, 2, 1, 1},
        {"after-extra-groups", {.after=EXTRA}, 1, 0, 2, 0, 1},
        {"after-count-error", {.after=COUNT_ERROR}, 1, 0, 2, 0, 1},
        {"after-copy-error", {.after=COPY_ERROR}, 1, 0, 2, 1, 1},
        {"after-copy-short-mismatch", {.after=COPY_SHORT}, 1, 0, 2, 1, 1},
        {"after-copy-long-mismatch", {.after=COPY_LONG}, 1, 0, 2, 1, 1},
    };
    size_t n = sizeof(cases) / sizeof(cases[0]);
    for (size_t i = 0; i < n; ++i) if (run_case(&cases[i])) return 1;
    printf("RESULT cases=%zu failed=0 zero_preverification_fs=1\n", n);
    return 0;
}
