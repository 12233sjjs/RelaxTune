#ifndef RT_BALANCED_POWER_POLICY_H
#define RT_BALANCED_POWER_POLICY_H

#include <stdbool.h>

// High-refresh eligibility intentionally remains in the unchanged loader;
// neither manual mode suppresses the user's HighRefresh setting.
// BalancedPower is the retained storage key: false = normal, true = saving.

// Retain the user's opt-in setting but suppress its periodic work in this mode.
static inline bool RTBalancedShouldRunZombieTimer(bool enabled,
                                                  bool zombieReap,
                                                  bool balancedPower) {
    return enabled && zombieReap && !balancedPower;
}

// "constrained" is cached serious/critical thermal state, never system LPM.
// Apps keep native timing in both modes. Only normal-mode desktop animations
// may use the original FCU enable/list/multiplier gates applied by the caller.
static inline bool RTBalancedAllowsAnimation(bool balancedPower,
                                             bool desktopProcess,
                                             bool constrained) {
    return !balancedPower && desktopProcess && !constrained;
}

#endif
