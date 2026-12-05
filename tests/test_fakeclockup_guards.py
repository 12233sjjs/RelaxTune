#!/usr/bin/env python3
"""Negative controls for the static import gate, always in isolated temp copies."""
import contextlib
import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import test_fakeclockup_integration as gate


class ImportGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="relaxtune-fcu-gate-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        paths = set(gate.PRESERVED) | {
            "Makefile", "control", "src/Tweak.x", "src/Animation.x",
            "prefs/Resources/Root.plist",
        }
        paths.update("layout/Library/" + name for name in gate.DONOR)
        for name in ("manifest.json", "LICENSE", "NOTICE"):
            paths.add("third_party/fakeclockup/" + name)
            paths.add("layout/Library/ccSystem/FakeClockUp/" + name)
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


if __name__ == "__main__":
    unittest.main()
