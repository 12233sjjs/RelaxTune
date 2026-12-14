#!/usr/bin/env python3
"""Scope mutation controls on a synthetic .30-derived tree; NOT feature runtime tests."""
from pathlib import Path
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import cpu_memory_scope as scope
import run_cpu_memory_regression as runner


class ScopeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="cpu-memory-scope-controls-")
        cls.root = Path(cls.temp.name) / "candidate"
        subprocess.run(["git", "clone", "--quiet", "--local", "--shared", "--no-checkout",
                        str(ROOT), str(cls.root)], check=True)
        subprocess.run(["git", "-C", str(cls.root), "read-tree", scope.BASE], check=True)
        cls.original = scope.frozen_inputs(cls.root)
        cls.expected = scope.expected_inputs(cls.original)
        for name, (data, mode) in cls.expected.items():
            path = cls.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(mode)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def reject_bytes(self, name, data):
        path = self.root / name
        before = path.read_bytes()
        self.assertNotEqual(before, data)
        try:
            path.write_bytes(data)
            with self.assertRaisesRegex(AssertionError, re.escape(name)):
                scope.audit(self.root)
        finally:
            path.write_bytes(before)

    def change(self, name, old, new):
        raw = (self.root / name).read_bytes()
        self.assertIn(old, raw, "test anchor drift: " + name)
        self.reject_bytes(name, raw.replace(old, new, 1))

    def test_authorized_tree_and_literal_base(self):
        report = scope.audit(self.root)
        self.assertEqual(report["base_commit"], "7722b77fb483b760f0e9800991bb69c999d6cf8b")
        self.assertEqual(report["fixed_input_count"], 226)
        self.assertFalse(report["runtime_validation"])
        self.assertEqual(hashlib.sha256(self.original["src/FakeClockUpCompatibility.x"][0]).hexdigest(),
                         "b9e30aac0ec5f467183798cf8a191d310ba90bd7f552b67d8ddf2c97b1903ca2")

    def test_semantic_near_misses(self):
        visual = "src/VisualDimming.x"
        fcu = "src/FakeClockUpCompatibility.x"
        controls = [
            (visual, b"if (!RTVisualBoolSignature(signature)) return NO;", b"if (NO) return NO;"),
            (visual, b"RTVisualTargetAllowed(icon) && RTVisualDeviceUnlocked()", b"RTVisualTargetAllowed(icon)"),
            (visual, b"UIAccessibilityIsReduceMotionEnabled()", b"NO"),
            (visual, b"@selector(isUIUnlocking)", b"@selector(isUILocked)"),
            (visual, b"isKindOfClass:appIconClass", b"isKindOfClass:NSObject.class"),
            (fcu, b"thermal == NSProcessInfoThermalStateSerious", b"NO"),
            (fcu, b"if (!RTFCUConfigWantsTiming(config) || !RTFCUEffectiveListedApps(config)) return;", b"(void)config;"),
            (fcu, b"if (atomic_exchange(&RTFCUHookCheckQueued, true)) return;", b"atomic_store(&RTFCUHookCheckQueued, true);"),
            (fcu, b"atomic_store(&RTFCUHookCheckQueued, false);", b"(void)0;"),
            (fcu, b"RTFCUEffectiveListedApps(pendingConfig)", b"YES"),
            (fcu, b"duration *= config.multiplier;", b"duration *= 0.1;"),
            ("src/FakeClockUpScrollPolicy.h", b"!RTFCUShouldPreserveScrollTiming(animation)", b"YES"),
            ("src/FCUTransitionPolicy.h", b"0.65f", b"0.1f"),
            ("RelaxTune.plist", b"com.apple.springboard", b"com.example.otherapp"),
            ("prefs/Resources/Root.plist", b"BalancedPower", b"BalancedPoweX"),
            ("control", b"Version: 0.5.31", b"Version: 0.5.32"),
        ]
        for name, old, new in controls:
            with self.subTest(path=name, old=old):
                self.change(name, old, new)

    def test_other_production_baselines_and_old_suites_frozen(self):
        for name in (
            "FakeClockUp.plist", "Makefile", ".github/workflows/build.yml", "build.yml",
            "src/Settings.h", "src/Settings.m", "src/Tweak.x", "src/Network.x",
            "layout/Library/ccSystem/system_tweaks.sh", "tests/visual_dimming_baseline.x",
            "tests/fcu_process_baseline.x", "tests/deep_baseline/changes.json",
            "tests/runtime_trim_baseline/VisualDimming.x",
            "tests/audio_cleanup_baseline/BASELINE-MANIFEST.json",
            "tests/remove_high_refresh_baseline/BASELINE-MANIFEST.json",
            "tests/test_visual_dimming.m", "tests/test_visual_dimming_hotpath.py",
            "tests/test_lazy_visual.py", "tests/test_fcu_process_lifecycle.py",
            "tools/deep_trim_scope.py", "tools/visual_dimming_scope.py",
            "tools/audio_cleanup_scope.py", "tools/remove_high_refresh_scope.py",
        ):
            with self.subTest(path=name):
                self.reject_bytes(name, (self.root / name).read_bytes() + b"\n")

    def test_provenance_only_accepts_derived_source_hash(self):
        for name in scope.PROVENANCE_PATHS:
            raw = (self.root / name).read_bytes()
            self.reject_bytes(name, raw.replace(b'"0.5.31"', b'"0.5.32"', 1))
            self.reject_bytes(name, raw.replace(b'"0.5.31"', b'"0.5.30"', 1))
            self.reject_bytes(name, raw.replace(b'"device_tested": false', b'"device_tested": true', 1))
            self.reject_bytes(name, self.original[name][0])

    def test_extra_paths_including_git_ignored_production(self):
        for name in ("src/extra.x", "src/extra.pyc", "src/.hidden", "tests/extra_baseline.x",
                     "tests/test_visual_class_cache_extra.py", "tools/extra_scope.py"):
            path = self.root / name
            try:
                path.write_bytes(b"unauthorized\n")
                with self.assertRaisesRegex(AssertionError, re.escape(name)):
                    scope.audit(self.root)
            finally:
                path.unlink()

    def test_file_modes_and_symlinks(self):
        for name in ("src/VisualDimming.x", "tests/visual_dimming_baseline.x",
                     "layout/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib"):
            path = self.root / name
            mode = path.stat().st_mode & 0o7777
            try:
                path.chmod(mode ^ 0o111)
                with self.assertRaisesRegex(AssertionError, "Input mode changed"):
                    scope.audit(self.root)
            finally:
                path.chmod(mode)
        path = self.root / "tests/test_visual_class_cache.py"
        try:
            path.write_text("# auxiliary\n")
            path.chmod(0o644)
            scope.audit(self.root)
            path.chmod(0o755)
            with self.assertRaisesRegex(AssertionError, "Input mode changed"):
                scope.audit(self.root)
            path.unlink()
            path.symlink_to(self.root / "src/VisualDimming.x")
            with self.assertRaisesRegex(AssertionError, "Non-regular input"):
                scope.audit(self.root)
        finally:
            path.unlink(missing_ok=True)

    def test_fixed_inputs_never_learn_and_bad_candidate_never_projects(self):
        name = "src/FakeClockUpCompatibility.x"
        path = self.root / name
        before = path.read_bytes()
        dest = Path(self.temp.name) / "must-not-exist"
        try:
            path.write_bytes(before.replace(b"duration *= config.multiplier;", b"duration *= 0.1;", 1))
            scope.frozen_inputs.cache_clear()
            self.assertEqual(scope.frozen_inputs(self.root)[name], self.original[name])
            with self.assertRaisesRegex(AssertionError, re.escape(name)):
                scope.project_030(self.root, dest)
            self.assertFalse(dest.exists(), "Projection materialized before candidate was verified")
        finally:
            path.write_bytes(before)

    def test_full_projection_restores_original_tests_bytes_and_modes(self):
        old = scope.project_030(self.root, Path(self.temp.name) / "history")
        scope.check_tree(old, self.original)
        self.assertEqual(scope.paths(old), set(self.original))
        self.assertNotIn(b"from cpu_memory_scope", (old / "tests/test_fcu_process_lifecycle.py").read_bytes())
        for gate in ("tools/deep_trim_scope.py", "tools/visual_dimming_scope.py"):
            subprocess.run([sys.executable, gate], cwd=old, check=True)

    def test_original_runner_command_manifest_is_not_shortened(self):
        # Independent digest of the complete 24-command .30 run manifest.
        # CI checkouts do not have the developer's external shell runner.
        import json
        rows = list(runner.historical_commands(Path("logos.pl")))
        self.assertEqual(len(rows), 24)
        self.assertEqual(hashlib.sha256(json.dumps(rows).encode()).hexdigest(),
                         "85d56970c8c7bced4956663f7e243d33a39943b19169d85bae2109850c1a0be2")


if __name__ == "__main__":
    unittest.main(verbosity=2)
