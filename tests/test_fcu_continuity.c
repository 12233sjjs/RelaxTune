// Pure C math regression for the production policy, not a rendering benchmark.
#include "FCUTransitionPolicy.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

static double position(double t, double mass, double stiffness, double damping, double velocity) {
    const double alpha = damping / (2 * mass);
    const double omega = sqrt(stiffness / mass - alpha * alpha);
    return exp(-alpha * t) * (cos(omega * t) + (velocity + alpha) / omega * sin(omega * t));
}
int main(void) {
    const float factors[] = {0.65f, 0.8f, 1.0f, 2.0f, 20.0f};
    const double velocities[] = {-9.0, -1.0, -0.0, 0.0, 1.0, 9.0};
    unsigned checks = 0, oldMismatches = 0;
    for (unsigned f = 0; f < sizeof factors / sizeof *factors; f++) {
        for (unsigned v = 0; v < sizeof velocities / sizeof *velocities; v++) {
            const float factor = factors[f]; const double native = velocities[v];
            const double scaled = RTFCUTimeScaledVelocity(native, factor);
            assert(scaled == native / factor); checks++;
            if (native == 0) { assert(!!signbit(scaled) == !!signbit(native)); checks++; }
            // All three derivatives use one time transformation. The existing
            // stiffness expression deliberately uses a float product, so allow
            // its rounding in this trajectory comparison.
            const double mass = 1.25, stiffness = 121.5, damping = 8.75;
            for (unsigned sample = 0; sample <= 200; sample++) {
                double t = sample * 0.005;
                double reference = position(t, mass, stiffness, damping, native);
                double actual = position(t * factor, mass, stiffness / (factor * factor),
                                         damping / factor, scaled);
                assert(fabs(reference - actual) < 3e-6); checks++;
                double oldPublic = position(t * factor, mass, stiffness / (factor * factor),
                                             damping / factor, native);
                if (factor != 1 && native != 0 && fabs(reference - oldPublic) > 1e-4) oldMismatches++;
            }
        }
    }
    assert(oldMismatches > 100);
    printf("RT_CONTINUITY_C checks=%u old_public_mismatches=%u\n", checks, oldMismatches);
    return 0;
}
