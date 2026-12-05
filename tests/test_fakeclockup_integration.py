#!/usr/bin/env python3
"""Original FakeClockUp import gates; static/package evidence, NOT device safety.

Run from any cwd: python3 tests/test_fakeclockup_integration.py [extracted-package]
Requires capstone for the existing Mach-O/signature inspection helpers. Expected
facts below were independently read from the uploaded DEB and git 1057590, not
learned from the production manifest or from the payload under test.
"""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import stat
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/promotion120"))
from codesign_util import verify  # noqa: E402
from macho_inspect import Mach, slices  # noqa: E402

DONOR_SHA256 = "87068cbebbdfc44a10fee7a9f02f9cfbce95f363c162bdd0715a3b9c8ad15e14"
BASELINE = "10575905434eb628203ca9a41d13852045be6716"
# Library-relative paths: (size, SHA-256, original mode).
DONOR = {
    "MobileSubstrate/DynamicLibraries/FakeClockUp.dylib":
        (167008, "d98db5e9d9f25160b9dea9cb555804d2d0bc89660072eac203139aac3130029f", 0o755),
    "MobileSubstrate/DynamicLibraries/FakeClockUp.plist":
        (87, "023eb9e22181a840bc7ead9806b70b33e6ebb5822adb1ffe5afda3873459c35b", 0o644),
    "PreferenceBundles/FakeClockUp.bundle/FakeClockUp":
        (237792, "1b5851edd3c934ef92da8def3470b513f7ee055c59e2811b4f132305d8ae18eb", 0o755),
    "PreferenceBundles/FakeClockUp.bundle/Info.plist":
        (470, "e55cc446b0194db89db9791fa568f82ea23b22f533142d214134ae8bb45bb629", 0o644),
    "PreferenceBundles/FakeClockUp.bundle/LICENSE":
        (11358, "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30", 0o644),
    "PreferenceBundles/FakeClockUp.bundle/icon.png":
        (1016, "ec442bda5d851aa1f9aad9529bb9aba7db682f776dfadb38baac7724c834aa16", 0o644),
    "PreferenceBundles/FakeClockUp.bundle/icon@2x.png":
        (2077, "7f60841847d8ca01dc4432e550c8e6288583ea829adba234a82c6ebd86e2373f", 0o644),
    "PreferenceBundles/FakeClockUp.bundle/icon@3x.png":
        (3094, "a5071e82772480933ca84be29c5784418069a1aecd884771e40c482bc45803d2", 0o644),
    "PreferenceLoader/Preferences/FakeClockUp.plist":
        (185, "1ddc5b17aec59d5c743292438bcc2ac7765cca15eb676acac9cec28de8cfaa6c", 0o644),
}
PRESERVED = {
    "src/VisualDimming.x": "74e9273085c2f6a7d3ba4ab5f28321c8641ff80b843bd86d17c4277eb663ff4d",
    "src/Refresh.x": "56f851a451b24ca68772561cdf5410fca5b2803a8f2c9815cc1c3f05e466cb24",
    "src/Network.x": "d4c9889108d4d2e4a4f35572473a6b49566b9847f8e3d54be09252b76b527ce4",
    "src/Settings.m": "aa1e272c22e20ba8fd45a898bd686aebadf8558e65b6afad1e441f2876333955",
    "src/Settings.h": "bc4ac4a8152d02e45f36dcfa1667988ece7793d5a73e6f8de87d09a28f20f68e",
    "src/NetworkPolicy.h": "3d5bbe34ebce8cc503de0178fe52f0270eacbe8718fea78d9d4a851125079715",
    "src/DSP.c": "d20a4b2dcfeb0198df18b9163259029ca16cbc65828fac9733d8ce8a91349619",
    "src/DSP.h": "56b966e466a0bb2262c12f39739d525e93a661c09d89e58b87e130710d081861",
    "RelaxTune.plist": "bc95028ca3d1895ba75d82005412e954d6ae24fec966ac87e23b9cbea2c424e1",
    "RelaxTuneAudio.plist": "ca8feac6b273a617c1c41043ee5511b7b2ace0592de7ee2a3fb1e06a88dcdbb0",
    "layout/Library/ccSystem/system_tweaks.sh": "855a2a956ffc68d434f50f25c9299e840eeda478a37dc1960fef49b6438c60b7",
    "layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib": "6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07",
    "layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist": "73d6d16c4dfeca984eea330f6e9408fd8b4ced6dfa45cf779f8590ceee0718ed",
    "layout/Library/PreferenceLoader/Preferences/RelaxTune.plist": "91dc06a838a97f960e9fead71f2e1656a97a002c4b19af4fede5ce41574317f4",
}
ENGINE_MARKERS = (
    b"RTInstallAnimationHooks", b"RTCoreAnimation", b"RTUIKitAnimations",
    b"RTPropertyAnimations", b"RTUnlockSpringHooks", b"RTFolderCentralSettingsHooks",
    b"RTWakeSpeedHooks", b"SBFWakeAnimationSettings", b"SBScreenWakeAnimationController",
    b"SBCoverSheetSlidingViewController", b"SBHFolderZoomSettings",
)
DYLIB_DEPENDENCIES = [
    "/usr/lib/libobjc.A.dylib",
    "/System/Library/Frameworks/Foundation.framework/Foundation",
    "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation",
    "/System/Library/Frameworks/UIKit.framework/UIKit",
    "/System/Library/Frameworks/QuartzCore.framework/QuartzCore",
    "/usr/lib/libSystem.B.dylib",
    "@loader_path/.jbroot/usr/lib/libroothide.dylib",
    "@loader_path/.jbroot/usr/lib/libsubstrate.dylib",
]
PREFS_DEPENDENCIES = DYLIB_DEPENDENCIES[:4] + [
    "/System/Library/Frameworks/SafariServices.framework/SafariServices",
    "/System/Library/PrivateFrameworks/Preferences.framework/Preferences",
    "/System/Library/PrivateFrameworks/SpringBoardServices.framework/SpringBoardServices",
    "/usr/lib/libSystem.B.dylib",
    "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics",
    "@loader_path/.jbroot/usr/lib/libroothide.dylib",
]


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plist(path):
    return plistlib.loads(path.read_bytes())


def check_manifest(path):
    manifest = json.loads(path.read_text())
    assert manifest["donor_sha256"] == DONOR_SHA256, path
    assert manifest["donor_size"] == 45694, path
    assert manifest["preserved_baseline"] == BASELINE, path
    assert manifest["preserved_files"] == PRESERVED, path
    records = manifest["files"]
    assert len(records) == len(DONOR), "Missing or duplicated manifest entries"
    expected = {"Library/" + name: (size, digest, oct(mode))
                for name, (size, digest, mode) in DONOR.items()}
    actual = {item["path"]: (item["size"], item["sha256"], item["mode"])
              for item in records}
    assert actual == expected, "Manifest must match independently pinned donor facts"


def check_control(path):
    fields = dict(line.split(":", 1) for line in path.read_text().splitlines()
                  if line and not line[0].isspace() and ":" in line)
    assert fields["Version"].strip() == "0.5.10", path
    conflicts = {item.strip().split()[0] for item in fields["Conflicts"].split(",")}
    assert {"com.ichitaso.fakeclockup", "jp.novi.fakeclockup", "jp.novi.fakeclockup2",
            "com.doimty.promotion", "cn.zqbb.fix120hz", "cn.zqbb.fix120hz15",
            "com.zqbb.fix120hz", "com.zqbb.dynamic120hz"} <= conflicts, path


def check_macho(path, dependencies, install_name, ncode, limit, offsets):
    data = path.read_bytes()
    parts = slices(data)
    assert [(sub, base) for sub, base, _ in parts] == [(0, offsets[0]), (0x80000002, offsets[1])]
    for sub, base, _ in parts:
        mach = Mach(data, base)
        assert (mach.cpu, mach.sub, mach.ft) == (0x100000c, sub, 6), path
        names = {}
        for cmd, pos, size in mach.commands:
            if cmd in (0xc, 0xd, 0x80000018, 0x8000001f, 0x80000023):
                offset = struct.unpack_from("<I", data, base + pos + 8)[0]
                name = data[base + pos + offset:base + pos + size].split(b"\0", 1)[0].decode()
                names.setdefault(cmd, []).append(name)
        assert names == {0xc: dependencies, 0xd: [install_name]}, (path, names)
    signature = verify(data)
    assert signature["code_pages"] == ncode * 2, path
    assert signature["embedded_special_slots"] == 2, path
    assert len(signature["directories"]) == 2, path
    for cd in signature["directories"]:
        assert (cd["ht"], cd["hs"], cd["ps"], cd["ncode"], cd["limit"], cd["nsp"]) == (
            2, 32, 12, ncode, limit, 2), (path, cd)
    print(f"PASS: {path.name}: arm64 + arm64e, original dyld paths, {ncode * 2} signature code pages")


def check_library(library, packaged=False):
    for name, (size, digest, mode) in DONOR.items():
        path = library / name
        assert path.is_file() and not path.is_symlink(), f"Missing original donor file: {path}"
        assert path.stat().st_size == size and sha256(path) == digest, f"Modified donor: {path}"
        assert stat.S_IMODE(path.stat().st_mode) == mode, f"Changed donor permissions: {path}"
    donor_paths = {p.relative_to(library).as_posix() for p in library.rglob("*")
                   if (p.is_file() or p.is_symlink()) and
                   ("FakeClockUp" in p.name or "FakeClockUp.bundle" in p.parts)}
    # Provenance in ccSystem/FakeClockUp is additional documentation, not a replacement bundle.
    assert donor_paths == set(DONOR), ("Unexpected/missing donor files", donor_paths ^ set(DONOR))
    assert plist(library / "MobileSubstrate/DynamicLibraries/FakeClockUp.plist") == {
        "Filter": {"Bundles": ["com.apple.UIKit"]}}
    entry = plist(library / "PreferenceLoader/Preferences/FakeClockUp.plist")["entry"]
    assert entry == {"cell": "PSLinkCell", "bundle": "FakeClockUp",
                     "detail": "FakeClockUpSettingsController", "icon": "icon.png",
                     "label": "FakeClockUp", "isController": "1"}
    root_plist = (library / "PreferenceBundles/RelaxTunePrefs.bundle/Root.plist" if packaged
                  else ROOT / "prefs/Resources/Root.plist")
    settings = plist(root_plist)["items"]
    links = [item for item in settings if item.get("id") == "RTFakeClockUpSettings"]
    assert links == [{"cell": "PSButtonCell", "label": "FakeClockUp 动画设置",
                      "id": "RTFakeClockUpSettings", "action": "rtOpenFakeClockUp:"}], \
        "Nested settings must use the explicit RootHide bundle bridge"
    assert not any(item.get("bundle") == "FakeClockUp" for item in settings), \
        "Raw donor entry is only valid through the top-level loader conversion"
    if packaged:
        prefs_binary = (library / "PreferenceBundles/RelaxTunePrefs.bundle/RelaxTunePrefs").read_bytes()
        for selector in (b"rtOpenFakeClockUp:", b"pushController:animate:",
                         b"loadAndReturnError:", b"principalClass"):
            assert selector + bytes([0]) in prefs_binary, ("Missing compiled bridge selector", selector)
    check_macho(library / "MobileSubstrate/DynamicLibraries/FakeClockUp.dylib",
                DYLIB_DEPENDENCIES,
                "@loader_path/.jbroot/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib",
                17, 67792, (16384, 98304))
    check_macho(library / "PreferenceBundles/FakeClockUp.bundle/FakeClockUp",
                PREFS_DEPENDENCIES, "/Library/PreferenceBundles/FakeClockUp.bundle/FakeClockUp",
                26, 105520, (16384, 131072))
    allowed = {"MobileSubstrate/DynamicLibraries/FakeClockUp.dylib",
               "MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib"}
    if packaged:
        allowed.add("MobileSubstrate/DynamicLibraries/RelaxTune.dylib")
    dylibs = {p.relative_to(library).as_posix() for p in library.rglob("*.dylib") if p.is_file()}
    assert dylibs == allowed, ("Unexpected/duplicate engine dylibs", dylibs ^ allowed)
    # Also catch an original engine copied under a different, extensionless name.
    executables = {DONOR[name][1] for name in DONOR if name.endswith((".dylib", "/FakeClockUp"))}
    for digest in executables:
        matches = [p.relative_to(library).as_posix() for p in library.rglob("*")
                   if p.is_file() and not p.is_symlink() and sha256(p) == digest]
        assert len(matches) == 1, ("Duplicate donor executable", matches)
    provenance = library / "ccSystem/FakeClockUp"
    for name in ("manifest.json", "LICENSE", "NOTICE"):
        assert (provenance / name).read_bytes() == (ROOT / "third_party/fakeclockup" / name).read_bytes(), name
    check_manifest(provenance / "manifest.json")
    assert sha256(provenance / "LICENSE") == DONOR["PreferenceBundles/FakeClockUp.bundle/LICENSE"][1]
    for name, digest in PRESERVED.items():
        if name.startswith("layout/Library/"):
            target = library / name.removeprefix("layout/Library/")
            if packaged and target.suffix == ".plist":
                # Theos serializes non-donor XML plists as binary; source remains
                # strictly baseline-pinned and the complete plist value must match.
                assert plist(target) == plist(ROOT / name), name
            else:
                assert sha256(target) == digest, name
    if packaged:
        binary = library / "MobileSubstrate/DynamicLibraries/RelaxTune.dylib"
        data = binary.read_bytes()
        assert slices(data), "Missing RelaxTune architecture"
        for _, base, _ in slices(data):
            mach = Mach(data, base)
            assert mach.cpu == 0x100000c and mach.ft == 6, binary
        for marker in ENGINE_MARKERS:
            assert marker not in data, f"Retired engine marker in RelaxTune.dylib: {marker!r}"
        print("PASS: packaged RelaxTune binary has no retired hook symbols/class markers (inert Settings retained)")


def check_source():
    check_manifest(ROOT / "third_party/fakeclockup/manifest.json")
    for name, digest in PRESERVED.items():
        assert sha256(ROOT / name) == digest, f"Non-animation baseline changed: {name}"
    makefile = (ROOT / "Makefile").read_text().replace("\\\n", " ")
    compiled = re.findall(r"^RelaxTune_FILES\s*(?:\+|:|\?)?=\s*(.*)$", makefile, re.M)
    assert len(compiled) == 1
    sources = compiled[0].split()
    assert len(sources) == 5 and set(sources) == {
        "src/Tweak.x", "src/VisualDimming.x", "src/Refresh.x", "src/Network.x", "src/Settings.m"}
    assert (ROOT / "src/Animation.x").is_file(), "Keep the retired source archived, not compiled"
    for source in sources:
        text = (ROOT / source).read_text()
        assert not re.search(r"\bRTInstallAnimationHooks\s*\(", text), source
        assert not re.search(r'#\s*(?:include|import)\s*[<\"][^>\"]*Animation\.(?:x|m|mm)[>\"]', text)
    tweak = (ROOT / "src/Tweak.x").read_text()
    assert "RTInstallVisualDimmingHooks(RTSpringBoard);" in tweak
    check_control(ROOT / "control")
    check_library(ROOT / "layout/Library")
    print("PASS: independent nine-file donor pins, provenance, conflicts, five compiled sources, 14 preserved baseline files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", nargs="?", type=Path, help="dpkg-deb -x/-R extraction root")
    args = parser.parse_args()
    check_source()
    if args.package:
        package = args.package.resolve()
        libraries = [p for p in (package / "Library", package / "var/jb/Library") if p.is_dir()]
        assert len(libraries) == 1, "Package must have exactly one supported Library prefix"
        library = libraries[0]
        check_library(library, packaged=True)
        for path in package.rglob("*.dylib"):
            assert path.is_relative_to(library), f"Stray/duplicate payload outside selected prefix: {path}"
        control = package / "DEBIAN/control"
        if control.is_file():
            check_control(control)
        else:
            print("NOTE: package control unavailable (-x only); source control checked; CI also uses -e")
        print("PASS: extracted-package donor identity, original entry, no duplicate or retired engine")
    print("STATIC/PACKAGE CHECKS ONLY: no iOS device runtime, signing trust, or compatibility claim")


if __name__ == "__main__":
    main()
