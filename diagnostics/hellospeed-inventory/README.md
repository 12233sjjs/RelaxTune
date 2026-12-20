# Hello Speed runtime inventory (experimental)

**Read-only diagnostic prototype; not a port or compatibility shim.** It performs one delayed scan inside SpringBoard and reports class/selector/type only when an own method or class method's current IMP maps to an image path containing `0HelloSpeed`. It logs image-relative offsets, never raw addresses, arguments, user content, or image bytes. No hooks, swizzling, reload, decryption, or installation automation.

Coverage is deliberately incomplete: the one-shot scan can miss late-loaded images and any implementation replaced after the scan; inherited methods are not enumerated as own methods. Zero matches are inconclusive and do not prove absence. The image-path substring is a heuristic, not identity verification. Static checks and CI packaging are not runtime/device validation.

Use only on a device and software you own or are authorized to inspect. Review the bounded log locally; it may expose private class/selector names. Remove the package in your package manager and respring to unload it. It is not for a daily driver or public release.

No source-level Hello Speed port is included: a closed binary, without source, verified behavior, or a class/ABI map, cannot safely be converted into FCU. This artifact remains isolated from formal FCU/main.
