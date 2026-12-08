#ifndef RT_FCU_TRANSITION_POLICY_H
#define RT_FCU_TRANSITION_POLICY_H
// Input is the existing validated duration multiplier (.001..20, fallback .4).
// A 0.65 duration floor limits acceleration to about 1.54x, reducing the
// difference to native timing without retiming animations already in flight.
// Never write the effective value back to the user's stored preference.
static inline float RTFCUTransitionMultiplier(float validatedMultiplier) {
    return validatedMultiplier < 0.65f ? 0.65f : validatedMultiplier;
}
#endif
