# Animation speed GitHub review (2026-11-29)

## Baseline and decision

The restored 0.5.1 source already contains a per-call animation speed system: `Animation.h` maps level `L` to `1 + 0.9L`, UIKit and checked SpringBoard settings scale eligible 0.12–1.0 second durations, and separate wake/unlock paths use their own switches. Existing curves, spring parameters, folder exclusions, Reduce Motion behavior and app exclusions remain in force. The requested adjustment therefore changes the missing/invalid main-level preference fallback to level 3 (about 3.7x), while retaining any numeric preference already saved by the user. Wake/unlock remain disabled and at level 0 by default.

## Public implementations inspected

- [Speedster](https://github.com/Hoangdus/Speedster), pinned source [`Speedster.x` at `b1bbbf98ac5607ff3280e7568d892ac5b31bdd94`](https://github.com/Hoangdus/Speedster/blob/b1bbbf98ac5607ff3280e7568d892ac5b31bdd94/Speedster/Speedster.x), GPL-3.0. It demonstrates SpringBoard speed/wake hooks, but also changes shared `SBFAnimationSettings` spring properties such as mass/damping/tension for folder behavior. Those broad setter changes are not copied: they can affect unrelated SpringBoard transitions and do not provide the bounded per-call duration behavior used by this project.
- [AnimSpeed](https://github.com/pcpcbang035-cmd/AnimSpeed), MIT. Its source resolves `_SetUIAnimationDragCoefficient`, scans implementation instructions to locate a UIKitCore value, and writes a process-local global coefficient. The project documents iOS 17/18 paths; iOS 16.6.1 behavior is not established, and its README reports on-device effect verification pending. Not adopted for the iOS 16 target.
- [SBTweaker](https://github.com/kolbicz/SBTweaker), MIT. Its `CALayer -addAnimation:forKey:` hook illustrates copying and selectively adjusting eligible animations instead of mutating an animation already owned by a layer. This remains a possible future reference, not part of this focused change.

No third-party source code is copied by this change. The existing 0.5.1 hook coverage and 0–10 slider range are unchanged; this preference-default adjustment is not evidence of smoother rendering or measured FPS improvement. Device timing, interrupted transitions, and visual smoothness still require testing on the target iOS/jailbreak setup.
