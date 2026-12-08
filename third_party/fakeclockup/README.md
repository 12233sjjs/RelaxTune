# FakeClockUp provenance: active 0.5.15 derivative versus archived donor

> Current RelaxTune 0.5.22 TEST removes the ProMotion120 provider/loader from the active package; no HighRefresh runtime control remains. The 0.5.15 and older notes below are historical version-specific facts only. The old provider remains in the frozen removal-test input, not production payload.

**0.5.15 TEST:** retain the .14 scroll policy and finally-safe loop restoration;
add notification-cached balanced-power eligibility. App acceleration is bypassed
while BalancedPower is ON; desktop/WidgetRenderer acceleration is additionally
suspended for LPM or serious/critical thermal state. Saved FCU preferences are
read-only and OFF restores prior FCU selection. ProMotion120 is not gated.
See [balanced-power boundaries](../../docs/BALANCED-POWER.md).

**0.5.14 TEST correction (still applicable):** the installed engine is rebuilt from pinned upstream
`753f09310664a55b018b44459f3ee56beacacd81` using the modified files recorded in
`compatibility-source.json`. It is NOT the unmodified donor binary. The original
engine retained in `layout` is only an input and is overwritten by the single
compiled engine during staging; CI compares the package to that product.
The Chinese panel remains pinned separately. Original authors and Apache-2.0
license are retained. See [current policy and limitations](../../docs/SCROLL-STOP-COMPATIBILITY.md).
The following historical text, and older unmodified-module comments in archived
RelaxTune source, describe the original donor import only, not the active engine.

## Historical FakeClockUp 1.0.0 unmodified donor import

Original developers: **novi, ichitaso**. Upstream: <https://github.com/ichitaso/FakeClockUp>. Homepage: <https://ichitaso.com>.

The user explicitly supplied `FakeClockUp-1.0.0-iphoneos-arm64e.deb` and requested that its animation module replace RelaxTune 0.5.8, with GitHub upload and a new package. The exact input DEB is pinned by SHA-256 in `manifest.json`. Its 9 Library files are copied unmodified to `layout/Library/`; both original executable files remain byte-for-byte identical, including their embedded signatures. No claim is made that an arbitrary upstream revision is byte-reproducible with the supplied prebuilt binary.

The original Apache License 2.0 is in `LICENSE`, also retained at the original `FakeClockUp.bundle/LICENSE` path. `NOTICE` credits the original developers and describes this separate-module redistribution. The GPL-3.0-only RelaxTune license does not replace the third-party license. No modified FakeClockUp code is included.

The donor has independent preferences and injection filtering. RelaxTune's former animation engine is excluded from the build; the renamed cc feature switch does not control FakeClockUp. See [replacement and installation boundaries](../../docs/FAKECLOCKUP-REPLACEMENT.md).

`manifest.json` also records the exact 0.5.8 baseline fingerprints for untouched non-animation modules. These are static provenance checks, not device runtime/performance acceptance.
