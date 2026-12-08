#!/usr/bin/env python3
"""Negative controls for the static import gate, always in isolated temp copies."""
import base64
import contextlib
import io
import json
from pathlib import Path
import plistlib
import shutil
import tempfile
import unittest
from unittest.mock import patch

import test_fakeclockup_integration as gate

# Exact 185-byte donor entry, independently recovered from the archived 0.5.11
# DEB. Tests remain self-contained if the removed production file no longer exists.
ORIGINAL_ENTRY = base64.b64decode(
    "YnBsaXN0MDDRAQJVZW50cnnWAwQFBgcICQoLDAoNVGNlbGxWYnVuZGxlVmRldGFpbFRpY29u"
    "VWxhYmVsXGlzQ29udHJvbGxlclpQU0xpbmtDZWxsW0Zha2VDbG9ja1VwXxAdRmFrZUNsb2Nr"
    "VXBTZXR0aW5nc0NvbnRyb2xsZXJYaWNvbi5wbmdRMQgLER4jKjE2PElUYICJAAAAAAAAAQEA"
    "AAAAAAAADgAAAAAAAAAAAAAAAAAAAIs="
)


class ImportGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="relaxtune-fcu-gate-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        paths = {name for name in gate.PRESERVED if not name.startswith("layout/Library/")}
        paths.update({"Makefile", "control", "src/Tweak.x", "src/Animation.x", "src/FakeClockUpCompatibility.x"})
        shutil.copytree(gate.ROOT / "tests/runtime_trim_baseline",
                        self.root / "tests/runtime_trim_baseline")
        # Copy the whole actual Library and prefs trees, not just expected donor
        # paths: unexpected alias entries must not vanish from the positive fixture.
        shutil.copytree(gate.ROOT / "layout/Library", self.root / "layout/Library")
        shutil.copytree(gate.ROOT / "prefs", self.root / "prefs")
        # The exact .18 source blobs are inputs to the .19 transform gate.
        # Preserve them in isolated fixtures instead of requiring a Git checkout.
        shutil.copytree(gate.ROOT / "tests/lazy_network_baseline",
                        self.root / "tests/lazy_network_baseline")
        for name in ("manifest.json", "LICENSE", "NOTICE"):
            paths.add("third_party/fakeclockup/" + name)
        for name in paths:
            destination = self.root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(gate.ROOT / name, destination)
        self.override = patch.object(gate, "ROOT", self.root)
        self.override.start()
        self.addCleanup(self.override.stop)

    def validate(self):
        with contextlib.redirect_stdout(io.StringIO()):
            gate.check_source()

    def test_unchanged_isolated_copy_passes(self):
        self.validate()

    def test_recompiled_old_animation_is_rejected(self):
        path = self.root / "Makefile"
        text = path.read_text()
        self.assertIn("RelaxTune_FILES =", text)
        path.write_text(text.replace("RelaxTune_FILES =", "RelaxTune_FILES = src/Animation.x", 1))
        with self.assertRaises(AssertionError):
            self.validate()

    def test_reintroduced_installer_is_rejected(self):
        path = self.root / "src/Tweak.x"
        path.write_text(path.read_text() + "\nvoid regression(void) { RTInstallAnimationHooks(YES); }\n")
        with self.assertRaises(AssertionError):
            self.validate()

    def test_modified_donor_byte_is_rejected(self):
        path = self.root / "layout/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib"
        data = bytearray(path.read_bytes())
        data[-1] ^= 1
        path.write_bytes(data)
        with self.assertRaisesRegex(AssertionError, "Modified donor"):
            self.validate()

    def test_removed_donor_conflict_is_rejected(self):
        path = self.root / "control"
        text = path.read_text()
        self.assertIn(", jp.novi.fakeclockup2", text)
        path.write_text(text.replace(", jp.novi.fakeclockup2", "", 1))
        with self.assertRaises(AssertionError):
            self.validate()

    def test_original_independent_entry_is_rejected(self):
        path = self.root / "layout/Library" / gate.TOP_LEVEL_ENTRY
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(ORIGINAL_ENTRY)
        path.chmod(0o644)
        size, digest, _ = gate.ORIGINAL_DONOR[gate.TOP_LEVEL_ENTRY]
        self.assertEqual(path.stat().st_size, size)
        self.assertEqual(gate.sha256(path), digest)
        with self.assertRaisesRegex(AssertionError, "Independent FakeClockUp entry"):
            self.validate()

    def test_renamed_original_alias_is_rejected(self):
        path = self.root / "layout/Library/PreferenceLoader/Preferences/AnimationSpeed.plist"
        path.write_bytes(ORIGINAL_ENTRY)
        with self.assertRaisesRegex(AssertionError, "alias entry is forbidden"):
            self.validate()

    def test_bundle_only_alias_is_rejected_in_xml_and_binary(self):
        path = self.root / "layout/Library/PreferenceLoader/Preferences/UnrelatedName.plist"
        for fmt in (plistlib.FMT_XML, plistlib.FMT_BINARY):
            with self.subTest(format=fmt):
                path.write_bytes(plistlib.dumps({"entries": [{"entry": {
                    "cell": "PSLinkCell", "bundle": "FakeClockUp", "label": "动画"}}]}, fmt=fmt))
                with self.assertRaisesRegex(AssertionError, "alias entry is forbidden"):
                    self.validate()

    def test_controller_only_alias_is_rejected_in_xml_and_binary(self):
        path = self.root / "layout/Library/PreferenceLoader/Preferences/UnrelatedName.plist"
        for fmt in (plistlib.FMT_XML, plistlib.FMT_BINARY):
            with self.subTest(format=fmt):
                path.write_bytes(plistlib.dumps({"entries": [{"entry": {
                    "cell": "PSLinkCell", "detail": "FakeClockUpSettingsController"}}]}, fmt=fmt))
                with self.assertRaisesRegex(AssertionError, "alias entry is forbidden"):
                    self.validate()

    def test_bundle_path_alias_is_rejected(self):
        path = self.root / "layout/Library/PreferenceLoader/Preferences/UnrelatedName.plist"
        path.write_bytes(plistlib.dumps({"entry": {
            "bundle": "/Library/PreferenceBundles/FakeClockUp.bundle"}}))
        with self.assertRaisesRegex(AssertionError, "alias entry is forbidden"):
            self.validate()

    def test_missing_localized_preferences_is_rejected(self):
        (self.root / "layout/Library" / gate.PREFERENCES_EXECUTABLE).unlink()
        with self.assertRaisesRegex(AssertionError, "Missing original donor file"):
            self.validate()

    def test_missing_localized_bundle_is_rejected(self):
        shutil.rmtree(self.root / "layout/Library/PreferenceBundles/FakeClockUp.bundle")
        with self.assertRaisesRegex(AssertionError, "Missing original donor file"):
            self.validate()

    def test_missing_original_engine_is_rejected(self):
        (self.root / "layout/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib").unlink()
        with self.assertRaisesRegex(AssertionError, "Missing original donor file"):
            self.validate()

    def test_modified_localized_byte_is_rejected(self):
        path = self.root / "layout/Library" / gate.PREFERENCES_EXECUTABLE
        data = bytearray(path.read_bytes())
        data[-1] ^= 1
        path.write_bytes(data)
        with self.assertRaisesRegex(AssertionError, "Modified donor"):
            self.validate()

    def test_manifest_cannot_authorize_modified_localized_byte(self):
        path = self.root / "layout/Library" / gate.PREFERENCES_EXECUTABLE
        data = bytearray(path.read_bytes())
        data[-1] ^= 1
        path.write_bytes(data)
        digest = gate.sha256(path)
        for name in ("third_party/fakeclockup/manifest.json",
                     "layout/Library/ccSystem/FakeClockUp/manifest.json"):
            manifest_path = self.root / name
            value = json.loads(manifest_path.read_text())
            for record in value["files"]:
                if record["path"] == "Library/" + gate.PREFERENCES_EXECUTABLE:
                    record["sha256"] = digest
            value["localization"]["localized_preferences_sha256"] = digest
            manifest_path.write_text(json.dumps(value))
        with self.assertRaisesRegex(AssertionError, "independently pinned"):
            self.validate()

    def test_changed_localized_mode_is_rejected(self):
        (self.root / "layout/Library" / gate.PREFERENCES_EXECUTABLE).chmod(0o644)
        with self.assertRaisesRegex(AssertionError, "Changed donor permissions"):
            self.validate()

    def test_missing_chinese_modification_notice_is_rejected(self):
        (self.root / "layout/Library" / gate.BUNDLE_NOTICE).unlink()
        with self.assertRaisesRegex(AssertionError, "Unexpected/missing active donor files"):
            self.validate()

    def test_wrong_chinese_notice_mode_is_rejected(self):
        (self.root / "layout/Library" / gate.BUNDLE_NOTICE).chmod(0o755)
        with self.assertRaisesRegex(AssertionError, "Changed notice permissions"):
            self.validate()

    def test_stale_bundle_notice_version_is_rejected(self):
        path = self.root / "layout/Library" / gate.BUNDLE_NOTICE
        self.assertIn("0.5.12", path.read_text())
        path.write_text(path.read_text().replace("0.5.12", "0.5.11"))
        with self.assertRaisesRegex(AssertionError, "0.5.12 redistribution"):
            self.validate()

    def test_duplicate_localized_executable_is_rejected(self):
        library = self.root / "layout/Library"
        shutil.copy2(library / gate.PREFERENCES_EXECUTABLE, library / "hidden-preferences-copy")
        with self.assertRaisesRegex(AssertionError, "Duplicate donor executable"):
            self.validate()

    def test_duplicate_original_engine_is_rejected(self):
        library = self.root / "layout/Library"
        shutil.copy2(library / "MobileSubstrate/DynamicLibraries/FakeClockUp.dylib",
                     library / "hidden-engine-copy")
        with self.assertRaisesRegex(AssertionError, "Duplicate donor executable"):
            self.validate()

    def test_stale_independent_entry_footer_is_rejected(self):
        path = self.root / "prefs/Resources/Root.plist"
        value = plistlib.loads(path.read_bytes())
        value["items"][0]["footerText"] = gate.STALE_FOOTER
        path.write_bytes(plistlib.dumps(value))
        with self.assertRaisesRegex(AssertionError, "Stale independent-entry footer"):
            self.validate()

    def test_removed_integrated_action_is_rejected(self):
        path = self.root / "prefs/Resources/Root.plist"
        value = plistlib.loads(path.read_bytes())
        next(item for item in value["items"] if item.get("id") == "RTFakeClockUpSettings")["action"] = "missing:"
        path.write_bytes(plistlib.dumps(value))
        with self.assertRaisesRegex(AssertionError, "explicit RootHide bundle bridge"):
            self.validate()

    def test_removed_source_bridge_handler_is_rejected(self):
        path = self.root / "prefs/RootController.m"
        self.assertIn("rtOpenFakeClockUp:", path.read_text())
        path.write_text(path.read_text().replace("rtOpenFakeClockUp:", "removedHandler:"))
        with self.assertRaisesRegex(AssertionError, "Missing rtOpenFakeClockUp handler"):
            self.validate()


if __name__ == "__main__":
    unittest.main()
