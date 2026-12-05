# Core Animation reference and 0.5.8 implementation boundary

> Historical 0.5.8 document. Version 0.5.9 actually replaces this engine with the uploaded original FakeClockUp module; see [replacement details](FAKECLOCKUP-REPLACEMENT.md). The scope and tests below do not describe 0.5.9.

## Reference examined

- User-supplied input: `FakeClockUp-1.0.0-iphoneos-arm64e.deb`, SHA-256 `87068cbebbdfc44a10fee7a9f02f9cfbce95f363c162bdd0715a3b9c8ad15e14` (hash transcription corrected against the re-uploaded original for 0.5.9).
- Package metadata: `com.ichitaso.fakeclockup` 1.0.0, `iphoneos-arm64e`; its dynamic library is universal arm64/arm64e. The MobileSubstrate filter names `com.apple.UIKit`.
- Static inspection found Core Animation duration hooks for `CAAnimation` / `CASpringAnimation`, spring parameter adjustments, and a `CALayer -addAnimation:forKey:` hook that treats repeating animations specially. This is package-specific binary analysis, not evidence of runtime behavior on the user's device.
- Public upstream source: [ichitaso/FakeClockUp](https://github.com/ichitaso/FakeClockUp), inspected at commit `1b4985b0598f4bc1a5276e8bcd39a7fbe150b872`; its repository states Apache License 2.0. The source scales generic duration and spring parameters and restores repeating animations. The exact uploaded DEB is the input reference; the repository is cited as a readable public implementation.

## RelaxTune 0.5.8 change

`src/Animation.x` adds a `CALayer -addAnimation:forKey:` path. It only attempts to scale `CABasicAnimation`, `CAKeyframeAnimation`, and `CATransition` when the original duration is finite and within the existing 0.12–1.0 second window, both repeat settings are exactly zero, and the existing animation policy returns a positive acceleration. It scales a copy and leaves the caller's object unchanged.

The path deliberately leaves `CAAnimationGroup`, `CASpringAnimation`, repeating animations, SpringBoard-owned layer animations, and calls occurring in UIKit / PropertyAnimator / folder / wake / unlock timing scopes untouched. This avoids overlapping existing timing owners and does not alter the established spring policy. It uses existing master/animation switches, Reduce Motion and process-exclusion gates; there is no new preference or reset/migration.

The public upstream is a design reference only. No third-party executable, preference bundle, UI, or source code was added to the RelaxTune package. The uploaded reference DEB is not repackaged or redistributed.

## Verification boundary

The macOS CI fixture exercises the Logos-generated hook and checks supported classes, the duration boundaries, loops, groups/springs, caller-object immutability, disabled/excluded/Reduce Motion/zero-level gates, UIKit/property scopes, and SpringBoard passthrough. CI also compiles the same probe against the fixed 0.5.7 source as a negative control: the old source must preserve native direct CA duration (exit 42), while the new source must produce the existing 1.9x timing. The fixture is not Core Animation rendering on an iPhone.

No jailbreak-device installation, frame-time trace, visual A/B, panel refresh measurement, power/thermal test, or long-run stability test is implied. Do not claim this resolves every reported hitch. RootHide/arm64e package lineage and the ProMotion120 provider must remain unchanged in the build audit.
