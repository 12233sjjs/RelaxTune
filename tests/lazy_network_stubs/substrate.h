#pragma once
// This adapter installs only into RTLazySocketEntry, NOT the host libc.
static inline void MSHookFunction(void *symbol, void *replacement, void **original) {
    RTLazyFunctionInstalls++;
    if (symbol != (void *)&RTLazyOriginalSocket || !original || !replacement) abort();
    *original = symbol;
    RTLazyReplacement = replacement;
    RTLazySocketEntry = (int (*)(int, int, int))replacement;
}
