# FakeClockUp 1.0.0, unmodified binary redistribution

Original developers: **novi, ichitaso**. Upstream: <https://github.com/ichitaso/FakeClockUp>. Homepage: <https://ichitaso.com>.

The user explicitly supplied `FakeClockUp-1.0.0-iphoneos-arm64e.deb` and requested that its animation module replace RelaxTune 0.5.8, with GitHub upload and a new package. The exact input DEB is pinned by SHA-256 in `manifest.json`. Its 9 Library files are copied unmodified to `layout/Library/`; both original executable files remain byte-for-byte identical, including their embedded signatures. No claim is made that an arbitrary upstream revision is byte-reproducible with the supplied prebuilt binary.

The original Apache License 2.0 is in `LICENSE`, also retained at the original `FakeClockUp.bundle/LICENSE` path. `NOTICE` credits the original developers and describes this separate-module redistribution. The GPL-3.0-only RelaxTune license does not replace the third-party license. No modified FakeClockUp code is included.

The donor has independent preferences and injection filtering. RelaxTune's former animation engine is excluded from the build; the renamed cc feature switch does not control FakeClockUp. See [replacement and installation boundaries](../../docs/FAKECLOCKUP-REPLACEMENT.md).

`manifest.json` also records the exact 0.5.8 baseline fingerprints for untouched non-animation modules. These are static provenance checks, not device runtime/performance acceptance.
