#ifndef RT_BALANCED_POWER_POLICY_H
#define RT_BALANCED_POWER_POLICY_H

#include <stdbool.h>

// High-refresh eligibility intentionally remains in the unchanged loader;
// balanced mode does not suppress the user's HighRefresh setting.

// Retain the user's opt-in setting but suppress its periodic work in this mode.
static inline bool RTBalancedShouldRunZombieTimer(bool enabled,
                                                  bool zombieReap,
                                                  bool balancedPower) {
    return enabled && zombieReap && !balancedPower;
}

// "constrained" is a cached Low Power Mode or serious/critical thermal state.
// Turning this mode off restores the existing FCU enable/list policy, not a new
// global enable. The caller must still apply those original eligibility gates.
static inline bool RTBalancedAllowsAnimation(bool balancedPower,
                                             bool desktopProcess,
                                             bool constrained) {
    return !balancedPower || (desktopProcess && !constrained);
}

#endif
