// Exhaustive executable truth tables of the PRODUCTION-used C predicates.
#include "BalancedPowerPolicy.h"
#include <stdio.h>
int main(void) {
    unsigned checks = 0, failures = 0;
    for (unsigned enabled = 0; enabled < 2; enabled++)
        for (unsigned optin = 0; optin < 2; optin++)
            for (unsigned balanced = 0; balanced < 2; balanced++) {
                bool expected = enabled == 1 && optin == 1 && balanced == 0;
                checks++;
                if (RTBalancedShouldRunZombieTimer(enabled, optin, balanced) != expected) {
                    fprintf(stderr, "ASSERTION_FAILED timer enabled=%u optin=%u balanced=%u\n", enabled, optin, balanced);
                    failures++;
                }
            }
    for (unsigned balanced = 0; balanced < 2; balanced++)
        for (unsigned desktop = 0; desktop < 2; desktop++)
            for (unsigned constrained = 0; constrained < 2; constrained++) {
                bool expected = balanced == 0 || (desktop == 1 && constrained == 0);
                checks++;
                if (RTBalancedAllowsAnimation(balanced, desktop, constrained) != expected) {
                    fprintf(stderr, "ASSERTION_FAILED animation balanced=%u desktop=%u constrained=%u\n", balanced, desktop, constrained);
                    failures++;
                }
            }
    printf("RT_BALANCED_C checks=%u failures=%u\n", checks, failures);
    return failures ? 1 : 0;
}
