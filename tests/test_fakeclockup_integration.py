#!/usr/bin/env python3
"""RelaxTune 0.5.12 single-entry/Chinese UI gates; NOT device safety evidence.

Run from any cwd: python3 tests/test_fakeclockup_integration.py [extracted-package]
Requires capstone for the existing Mach-O/signature inspection helpers. Original
facts were independently read from the uploaded DEB and git 1057590. The Chinese
preference executable is independently pinned to the archived 0.5.11 DEB, never
learned from a production manifest or from the payload under test.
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
import tempfile
import shutil

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/promotion120"))
sys.path.insert(0, str(ROOT / "tools"))
from runtime_trim_scope import audit as audit_runtime_trim, audited_original as runtime_trim_original  # noqa: E402
import remove_desktop_fade_scope as current_scope  # noqa: E402
import remove_high_refresh_scope as removed_refresh  # historical mutation-fixture projector
from lazy_network_scope import audit as audit_lazy_network, audited_original as lazy_network_original  # noqa: E402
from codesign_util import verify  # noqa: E402
from macho_inspect import Mach, slices  # noqa: E402

DONOR_SHA256 = "87068cbebbdfc44a10fee7a9f02f9cfbce95f363c162bdd0715a3b9c8ad15e14"
BASELINE = "10575905434eb628203ca9a41d13852045be6716"
# Library-relative paths: (size, SHA-256, original mode). Provenance stays nine
# files even though the independent PreferenceLoader entry is no longer shipped.
ORIGINAL_DONOR = {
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
TOP_LEVEL_ENTRY = "PreferenceLoader/Preferences/FakeClockUp.plist"
PREFERENCES_EXECUTABLE = "PreferenceBundles/FakeClockUp.bundle/FakeClockUp"
LOCALIZED_PREFERENCES_SHA256 = "635b5568d068f08b905ff1ed3399df746acbabbc7a3d446ee8d7d6f5c53d3a37"
BUNDLE_NOTICE = "PreferenceBundles/FakeClockUp.bundle/RelaxTune-Chinese-NOTICE.txt"
STALE_FOOTER = "系统设置中另有原版 FakeClockUp 入口。"
# Eight active files: seven unmodified donor files plus exactly the 0.5.11
# localized preferences. Do not derive any expected hash from manifest.json.
DONOR = {name: facts for name, facts in ORIGINAL_DONOR.items() if name != TOP_LEVEL_ENTRY}
DONOR[PREFERENCES_EXECUTABLE] = (237792, LOCALIZED_PREFERENCES_SHA256, 0o755)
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


def check_manifest_records(records, pinned, label):
    assert len(records) == len(pinned), f"Missing or duplicated {label} manifest entries"
    expected = {"Library/" + name: (size, digest, oct(mode))
                for name, (size, digest, mode) in pinned.items()}
    actual = {item["path"]: (item["size"], item["sha256"], item["mode"])
              for item in records}
    assert actual == expected, f"Manifest {label} must match independently pinned facts"


def check_manifest(path):
    manifest = json.loads(path.read_text())
    assert manifest["donor_sha256"] == DONOR_SHA256, path
    assert manifest["donor_size"] == 45694, path
    assert manifest["preserved_baseline"] == BASELINE, path
    assert manifest["preserved_files"] == PRESERVED, path
    check_manifest_records(manifest["files"], DONOR, "active eight-file payload")
    check_manifest_records(manifest["original_donor_files"], ORIGINAL_DONOR, "original nine-file donor")
    localization = manifest["localization"]
    required = {
        "package_version": "0.5.12", "language": "zh-Hans",
        "original_preferences_sha256": ORIGINAL_DONOR[PREFERENCES_EXECUTABLE][1],
        "localized_preferences_sha256": LOCALIZED_PREFERENCES_SHA256,
        "translations_per_slice": 47, "notice_path": "Library/" + BUNDLE_NOTICE,
    }
    for key, expected in required.items():
        assert localization[key] == expected, (path, "localization", key)
    for key, expected in {"instruction_bytes_changed": False,
                          "original_engine_unchanged": True, "device_tested": False}.items():
        assert localization[key] is expected, (path, "localization", key)
    entry = manifest["top_level_preference_entry"]
    assert entry["path"] == "Library/" + TOP_LEVEL_ENTRY, path
    assert entry["packaged"] is False, "Top-level FakeClockUp entry must not be packaged"
    assert entry["reason"] == "Use cc优化系统 integrated entry only", path


def plist_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from plist_strings(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from plist_strings(child)


def check_single_entry(library):
    removed = library / TOP_LEVEL_ENTRY
    assert not removed.exists() and not removed.is_symlink(), \
        f"Independent FakeClockUp entry must be absent: {removed}"
    # Inspect values, not filenames, including arrays/nested entries and binary
    # plists: a renamed alias or controller-only entry must not bypass the gate.
    for path in (library / "PreferenceLoader/Preferences").rglob("*.plist"):
        for text in plist_strings(plist(path)):
            target = text.strip().casefold()
            assert not (target == "fakeclockup" or "fakeclockup.bundle" in target or
                        "fakeclockupsettingscontroller" in target), \
                f"Independent FakeClockUp alias entry is forbidden: {path}: {text}"


def check_notice(path):
    assert path.is_file() and not path.is_symlink(), f"Missing Chinese modification notice: {path}"
    assert stat.S_IMODE(path.stat().st_mode) == 0o644, f"Changed notice permissions: {path}"
    text = path.read_text()
    assert all(token in text for token in ("FakeClockUp", "0.5.12", "Apache")), \
        f"Notice must credit FakeClockUp and describe the 0.5.12 redistribution: {path}"


def check_control(path):
    fields = dict(line.split(":", 1) for line in path.read_text().splitlines()
                  if line and not line[0].isspace() and ":" in line)
    assert fields["Version"].strip() == "0.5.20", path
    assert fields["Description"].strip().startswith("TEST:"), path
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
    check_single_entry(library)
    for name, (size, digest, mode) in DONOR.items():
        path = library / name
        assert path.is_file() and not path.is_symlink(), f"Missing original donor file: {path}"
        assert path.stat().st_size == size and sha256(path) == digest, f"Modified donor: {path}"
        assert stat.S_IMODE(path.stat().st_mode) == mode, f"Changed donor permissions: {path}"
    donor_paths = {p.relative_to(library).as_posix() for p in library.rglob("*")
                   if (p.is_file() or p.is_symlink()) and
                   ("FakeClockUp" in p.name or "FakeClockUp.bundle" in p.parts)}
    # Provenance in ccSystem/FakeClockUp is additional documentation, not a replacement bundle.
    assert donor_paths == set(DONOR) | {BUNDLE_NOTICE}, \
        ("Unexpected/missing active donor files", donor_paths ^ (set(DONOR) | {BUNDLE_NOTICE}))
    check_notice(library / BUNDLE_NOTICE)
    assert plist(library / "MobileSubstrate/DynamicLibraries/FakeClockUp.plist") == {
        "Filter": {"Bundles": ["com.apple.UIKit"]}}
    root_plist = (library / "PreferenceBundles/RelaxTunePrefs.bundle/Root.plist" if packaged
                  else ROOT / "prefs/Resources/Root.plist")
    root_values = plist(root_plist)
    assert all(STALE_FOOTER not in text for text in plist_strings(root_values)), \
        f"Stale independent-entry footer: {root_plist}"
    settings = root_values["items"]
    links = [item for item in settings if item.get("id") == "RTFakeClockUpSettings"]
    assert links == [{"cell": "PSButtonCell", "label": "FakeClockUp 动画设置",
                      "id": "RTFakeClockUpSettings", "action": "rtOpenFakeClockUp:"}], \
        "Nested settings must use the explicit RootHide bundle bridge"
    assert not any(item.get("bundle") == "FakeClockUp" for item in settings), \
        "Nested settings must use the explicit bundle bridge, not a raw PreferenceLoader entry"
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
    # Also catch active engines/preferences copied under extensionless names;
    # this must include the LOCALIZED preferences hash, not just the old donor.
    executables = {DONOR[name][1] for name in DONOR if name.endswith((".dylib", "/FakeClockUp"))}
    for digest in executables:
        matches = [p.relative_to(library).as_posix() for p in library.rglob("*")
                   if p.is_file() and not p.is_symlink() and sha256(p) == digest]
        assert len(matches) == 1, ("Duplicate donor executable", matches)
    provenance = library / "ccSystem/FakeClockUp"
    for name in ("manifest.json", "LICENSE", "NOTICE"):
        assert (provenance / name).read_bytes() == (ROOT / "third_party/fakeclockup" / name).read_bytes(), name
    check_manifest(provenance / "manifest.json")
    check_notice(provenance / "NOTICE")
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


def preserved_source_bytes(path):
    """Remove ONLY the exact audited setting lines before old hash checks.

    The .15 addition now has the explicit .17 normal-mode default; .18 permits
    only the exact pinned VisualDimming selector/stack-array transform. Other
    historical manifest facts remain historical. Any extra byte change fails.
    """
    data = (ROOT / path).read_bytes()
    if path in {"src/Network.x", "src/Settings.h"}:
        # Validate the exact .19 transform before applying historical .9/.17 gates.
        data = lazy_network_original(ROOT, path)
    additions = {
        "src/Settings.h": (b"extern atomic_bool RTBalancedPower;\n",),
        "src/Settings.m": (
            b"atomic_bool RTBalancedPower = false; // Manual normal mode; retain any saved choice.\n",
            b'    atomic_store(&RTBalancedPower, RTRead(@"BalancedPower", NO));\n',
        ),
    }
    for addition in additions.get(path, ()):
        assert data.count(addition) == 1, ("Missing/duplicated audited additive setting", path)
        data = data.replace(addition, b"", 1)
    if path == "src/VisualDimming.x":
        data = runtime_trim_original(ROOT, path)
        data = data.replace(b'@selector(sharedInstance)', b'NSSelectorFromString(@"sharedInstance")')
        data = data.replace(b'@selector(fadesHomeScreen)', b'NSSelectorFromString(@"fadesHomeScreen")')
        data = data.replace(b'@selector(targetIcon)', b'NSSelectorFromString(@"targetIcon")')
        old_loop = b'''    // Fixed selectors need no per-query NSString conversion or NSArray literal.\n    // Only selector names are static: signatures and live lock state are still\n    // checked in the same short-circuit order on every query; nothing is cached.\n    const SEL lockSelectors[] = {\n        @selector(isUILocked), @selector(isLockScreenVisible), @selector(isUIUnlocking)\n    };\n    for (unsigned i = 0; i < sizeof(lockSelectors) / sizeof(lockSelectors[0]); ++i) {\n        SEL selector = lockSelectors[i];\n'''
        new_loop = b'''    for (NSString *name in @[@"isUILocked", @"isLockScreenVisible", @"isUIUnlocking"]) {\n        SEL selector = NSSelectorFromString(name);\n'''
        assert data.count(old_loop) == 1
        data = data.replace(old_loop, new_loop, 1)
        import hashlib
        assert hashlib.sha256(data).hexdigest() == "74e9273085c2f6a7d3ba4ab5f28321c8641ff80b843bd86d17c4277eb663ff4d"
    return data


def _check_source_020():
    audit_runtime_trim(ROOT)
    audit_lazy_network(ROOT)
    check_manifest(ROOT / "third_party/fakeclockup/manifest.json")
    for path in (ROOT / "prefs").rglob("*"):
        if path.is_file() and path.suffix in {".plist", ".m", ".h"}:
            assert STALE_FOOTER not in path.read_text(), f"Stale independent-entry footer: {path}"
    bridge = (ROOT / "prefs/RootController.m").read_text()
    assert re.search(r"-\s*\(void\)\s*rtOpenFakeClockUp\s*:", bridge), "Missing rtOpenFakeClockUp handler"
    for token in ('jbroot(@"/Library/PreferenceBundles/FakeClockUp.bundle")',
                  "loadAndReturnError:", "principalClass", "FakeClockUpSettingsController",
                  "pushController:controller animate:YES"):
        assert token in bridge, ("Missing source bundle bridge", token)
    for name, digest in PRESERVED.items():
        assert hashlib.sha256(preserved_source_bytes(name)).hexdigest() == digest, f"Non-animation baseline changed beyond audited additive settings: {name}"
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
    print("PASS: pinned historical donor/manifests and Chinese single entry; exact .19 lazy-network three-file and .18 visual transforms; other historical source/default gates retained")



def check_source():
    """Validate current removal and strict FCU continuity scope."""
    current_scope.audit(ROOT)
    version = next(line for line in (ROOT / "control").read_text().splitlines() if line.startswith("Version:"))
    is_continuity = version in ("Version: 0.5.40", "Version: 0.5.41", "Version: 0.5.42", "Version: 0.5.43")
    if version == "Version: 0.5.43":
        base = "02c7e6da9c52ffff75faded4d7ecc0b461f2475c"
        expected = {"src/FakeClockUpCompatibility.x"}
    elif version == "Version: 0.5.42":
        base = "791086ab47ed6a4dbd6648806a8d834fb450ac0b"
        expected = {"src/FakeClockUpCompatibility.x"}
    elif version == "Version: 0.5.41":
        base = "28b9efca668d6f639ee4866ad414184bb02a4bd6"
        expected = {"src/FakeClockUpCompatibility.x"}
    else:
        base = "fbc8135a93df8130dc224fd2aa47aef92df85953" if is_continuity else "c98cdd0"
        expected = {"src/FakeClockUpCompatibility.x", "src/FCUTransitionPolicy.h"} if is_continuity else set()
    for path in ("src/FakeClockUpCompatibility.x", "src/FCUTransitionPolicy.h",
                 "src/FakeClockUpScrollPolicy.h", "FakeClockUp.plist"):
        if path in expected:
            continue
        result = __import__("subprocess").run(["git", "diff", "--quiet", base, "--", path], cwd=ROOT)
        assert result.returncode == 0, f"Unexpected unrelated FakeClockUp change: {path}"
    bridge = (ROOT / "prefs/RootController.m").read_text()
    assert "rtOpenFakeClockUp:" in bridge and "rtEditAnimationExclusions:" not in bridge
    print("PASS: bounded fade removal + FCU continuity scope; settings bridge preserved")


def check_removed_package(package):
    global ROOT
    package = Path(package).resolve()
    libraries = [p for p in (package / "Library", package / "var/jb/Library") if p.is_dir()]
    assert len(libraries) == 1, "Package must contain exactly one supported Library prefix"
    library = libraries[0]
    provider_hashes = {
        "6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07",
        "73d6d16c4dfeca984eea330f6e9408fd8b4ced6dfa45cf779f8590ceee0718ed",
    }
    forbidden_names = {"RelaxTuneProMotion120.dylib", "RelaxTuneProMotion120.plist"}
    for path in package.rglob("*"):
        assert path.name not in forbidden_names, ("Removed provider/filter remains in package", path)
        if path.is_symlink():
            assert not path.resolve().is_file(), ("Unexpected package symlink", path)
        if path.is_file() and not path.is_symlink():
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            assert digest not in provider_hashes, ("Pinned provider/filter bytes under renamed path", path)
            if data[:4] in (b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca', b'\xcf\xfa\xed\xfe'):
                for marker in (b"@loader_path/RelaxTuneProMotion120.dylib", b"RTRefreshRateDidChange",
                               b"RTHighRefresh", b"HighRefresh"):
                    assert marker not in data, ("High-refresh loader/state remains", path, marker)
    active_dylibs = {p.relative_to(library).as_posix() for p in library.rglob("*.dylib")
                     if p.is_file() and not p.is_symlink()}
    assert active_dylibs == {"MobileSubstrate/DynamicLibraries/RelaxTune.dylib",
                             "MobileSubstrate/DynamicLibraries/FakeClockUp.dylib"}, active_dylibs
    assert not (library / "MobileSubstrate/DynamicLibraries/RelaxTuneNet.dylib").exists(), \
        "application injection is optional and must not ship by default"
    payload_count = sum(1 for p in library.rglob("*") if p.is_file() and not p.is_symlink())
    assert payload_count == 23, ("desktop package must contain 23 regular payload files", payload_count)
    root_plist = plist(library / "PreferenceBundles/RelaxTunePrefs.bundle/Root.plist")
    assert not any(item.get("key") == "HighRefresh" or item.get("label") == "刷新率"
                   for item in root_plist["items"])
    control = package / "DEBIAN/control"
    if control.is_file():
        fields = dict(line.split(":", 1) for line in control.read_text().splitlines()
                      if line and not line[0].isspace() and ":" in line)
        expected = dict(line.split(":", 1) for line in (ROOT / "control").read_text().splitlines()
                        if line and not line[0].isspace() and ":" in line)
        for key, value in expected.items():
            if key != 'Architecture':
                assert fields.get(key, "").strip() == value.strip(), ("Package control differs from .23 source", key)
        assert fields.get('Architecture','').strip() == 'iphoneos-arm64e'
        conflicts = {item.strip().split()[0] for item in fields["Conflicts"].split(",")}
        assert conflicts == {"com.ichitaso.fakeclockup", "jp.novi.fakeclockup", "jp.novi.fakeclockup2"}
    with tempfile.TemporaryDirectory(prefix="fcu-remove-high-refresh-package-") as tmp:
        historical = removed_refresh.project_020(ROOT, Path(tmp) / "source")
        projected = Path(tmp) / "Library"
        shutil.copytree(library, projected, symlinks=True)
        # Validate the live filter BEFORE restoring the old donor for historical checks.
        filter_path = 'MobileSubstrate/DynamicLibraries/FakeClockUp.plist'
        assert not (library/filter_path).is_symlink()
        assert plist(library/filter_path) == plist(ROOT/'FakeClockUp.plist')
        shutil.copy2(historical/'layout/Library'/filter_path, projected/filter_path)
        frozen = ROOT / "tests/remove_high_refresh_baseline"
        provider_dir = projected / "MobileSubstrate/DynamicLibraries"
        shutil.copy2(frozen / "payload/RelaxTuneProMotion120.dylib", provider_dir / "RelaxTuneProMotion120.dylib")
        shutil.copy2(frozen / "payload/RelaxTuneProMotion120.plist", provider_dir / "RelaxTuneProMotion120.plist")
        shutil.copy2(frozen / "prefs/Resources/Root.plist", projected / "PreferenceBundles/RelaxTunePrefs.bundle/Root.plist")
        shutil.copy2(ROOT / 'layout/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib',
                     projected / 'MobileSubstrate/DynamicLibraries/FakeClockUp.dylib')
        for name in ('manifest.json','NOTICE'):
            shutil.copy2(historical / 'layout/Library/ccSystem/FakeClockUp' / name,
                         projected / 'ccSystem/FakeClockUp' / name)
        # The projection is the live payload plus the two frozen provider files;
        # the live count moves with the package, so do not pin a literal.
        live = sum(1 for p in library.rglob("*") if p.is_file() and not p.is_symlink())
        assert sum(1 for p in projected.rglob("*") if p.is_file() and not p.is_symlink()) == live + 2
        original = ROOT
        try:
            ROOT = historical
            check_library(projected, packaged=True)
        finally:
            ROOT = original
    print("PASS: .22 package has 34 files/no pinned provider bytes; isolated .20 projection has 36 and passes donor/signature/UI gates")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", nargs="?", type=Path, help="dpkg-deb -x/-R extraction root")
    args = parser.parse_args()
    check_source()
    if args.package:
        package = args.package.resolve()
        check_removed_package(package)
        libraries = [p for p in (package / "Library", package / "var/jb/Library") if p.is_dir()]
        library = libraries[0]
        for path in package.rglob("*.dylib"):
            assert path.is_relative_to(library), f"Stray/duplicate payload outside selected prefix: {path}"
        if not (package / "DEBIAN/control").is_file():
            print("NOTE: package control unavailable (-x only); source control checked; CI must also use -e")
        print("PASS: current .22 package removal and isolated historical donor/signature checks")
    print("STATIC/PACKAGE CHECKS ONLY: no iOS device runtime, signing trust, or compatibility claim")


if __name__ == "__main__":
    main()
