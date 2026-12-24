#!/usr/bin/env python3
"""Bound .37 -> .38 desktop-fade removal; historical fixtures stay immutable."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = "c98cdd0"
CHANGED = {
    "Makefile", "RELEASE_NOTES.md", "control", ".github/workflows/build.yml", "docs/REDUCE-HOME-SCREEN-FADE.md",
    "docs/TRANSITION-HOTPATH.md", "prefs/Resources/Root.plist", "prefs/RootController.m",
    "src/Settings.h", "src/Settings.m", "src/Tweak.x", "src/VisualDimming.x",
    "tests/test_fakeclockup_integration.py", "tests/test_visual_dimming.py",
    "tests/test_app_policy.m", "tests/test_balanced_power.py", "tests/test_balanced_timer.m", "tests/test_fakeclockup_guards.py", "tests/test_fcu_process_lifecycle.py",
    "tests/test_lazy_network.py", "tests/test_lightweight.py", "tests/test_manual_modes_preferences.m",
    "tests/test_preferences.py", "tests/test_scroll_package.py",
    "tests/test_promotion_adapter.py",
    "third_party/fakeclockup/compatibility-source.json",
    "layout/Library/ccSystem/FakeClockUp/compatibility-source.json",
    "tools/audio_cleanup_scope.py",
    "tools/remove_desktop_fade_scope.py",
}

def audit(root=ROOT):
    root = Path(root).resolve()
    control = (root / "control").read_text()
    if any(line == "Version: 0.5.43" for line in control.splitlines()):
        import fcu_continuity_scope
        return fcu_continuity_scope.audit(root)
    if any(line == "Version: 0.5.42" for line in control.splitlines()):
        import fcu_continuity_scope
        return fcu_continuity_scope.audit(root)
    if any(line == "Version: 0.5.41" for line in control.splitlines()):
        import fcu_continuity_scope
        return fcu_continuity_scope.audit(root)
    if any(line == "Version: 0.5.40" for line in control.splitlines()):
        import fcu_continuity_scope
        return fcu_continuity_scope.audit(root)
    tracked = subprocess.run(["git", "diff", "--name-only", BASE], cwd=root,
                             check=True, capture_output=True, text=True).stdout.splitlines()
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=root,
                               check=True, capture_output=True, text=True).stdout.splitlines()
    names = set(tracked + untracked)
    assert names == CHANGED, f"scope mismatch: missing={CHANGED-names}, extra={names-CHANGED}"
    assert "Version: 0.5.38\n" in (root / "control").read_text()
    assert not (root / "src/VisualDimming.x").exists()
    production = [root / "src", root / "prefs", root / "Makefile"]
    for folder in production:
        for path in ([folder] if folder.is_file() else folder.rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text(errors="ignore")
            for token in ("VisualDimming", "ReduceHomeScreenFade", "AnimationExcludedApps",
                          "RTInstallVisualDimmingHooks", "RTReduceHomeScreenFade"):
                assert token not in text, f"retired feature remains: {path}: {token}"
    header = (root / "src/Settings.h").read_text()
    settings = (root / "src/Settings.m").read_text()
    tweak = (root / "src/Tweak.x").read_text()
    assert "RTLoadSpringBoardSettingsAfterSync" in settings
    assert "RTLoadDesktopSettings" not in header + settings
    assert "RTReloadDesktop" not in tweak
    make = (root / "Makefile").read_text()
    assert "RelaxTune_FILES = src/Tweak.x src/Settings.m" in make
    assert "src/FakeClockUpCompatibility.x" in make
    return True

if __name__ == "__main__":
    audit()
    print("PASS: bounded desktop fade removal; FCU build source retained")
