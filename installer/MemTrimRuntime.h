#ifndef RT_MEMTRIM_RUNTIME_H
#define RT_MEMTRIM_RUNTIME_H
#include <sys/types.h>

/* Call only with real/effective root, resolved non-root mobile IDs and path.
 * No filesystem mutation is allowed before permanent privilege drop. */
int RTPrepareMemTrimRuntime(const char *path, uid_t mobileUID, gid_t mobileGID);
#endif
