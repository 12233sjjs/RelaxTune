"""Bound the 0.5.38 -> 0.5.40 FCU initial-velocity continuity patch."""
from pathlib import Path
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = "fbc8135a93df8130dc224fd2aa47aef92df85953"
CHANGED = {
    ".github/workflows/build.yml", "RELEASE_NOTES.md", "control",
    "src/FCUTransitionPolicy.h", "src/FakeClockUpCompatibility.x",
    "tests/scroll_compatibility_stubs/QuartzCore/QuartzCore.h",
    "tests/test_fcu_continuity.c", "tests/test_fcu_continuity.m", "tests/test_fcu_continuity.py",
    "tests/test_fakeclockup_integration.py", "tests/test_fcu_process_lifecycle.m", "tests/test_fcu_process_lifecycle.py",
    "tests/test_lightweight.py", "tests/test_promotion_adapter.py",
    "tests/test_scroll_compatibility.m",
    "third_party/fakeclockup/compatibility-source.json",
    "layout/Library/ccSystem/FakeClockUp/compatibility-source.json",
    "tools/audio_cleanup_scope.py", "tools/fcu_continuity_scope.py",
    "tools/remove_desktop_fade_scope.py",
}

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def audit(root=ROOT):
    root = Path(root).resolve()
    tracked = subprocess.run(["git", "diff", "--name-only", BASE], cwd=root,
                             check=True, capture_output=True, text=True).stdout.splitlines()
    untracked = subprocess.run(["git", "ls-files", "--others", "--exclude-standard"], cwd=root,
                               check=True, capture_output=True, text=True).stdout.splitlines()
    names = set(tracked + untracked)
    assert names == CHANGED, f"scope mismatch: missing={CHANGED-names}, extra={names-CHANGED}"
    control = (root / "control").read_text()
    assert sum(line == "Version: 0.5.40" for line in control.splitlines()) == 1
    source = (root / "src/FakeClockUpCompatibility.x").read_text()
    policy = (root / "src/FCUTransitionPolicy.h").read_text()
    assert source.count('if (velocity != 0.0) {') == 2
    for scalar in ('damping', 'stiffness'):
        assert 'if (' + scalar + ' == 0.0) { %orig; return; }' in source
    assert 'if (isRestoring) { %orig; return; }' in source
    assert "- (void)setInitialVelocity:(CGFloat)velocity" in source
    assert "- (void)setVelocity:(CGFloat)velocity" in source
    assert source.count("RTFCUVelocityForward == (__bridge const void *)self") == 2
    assert source.count("@finally { RTFCUVelocityForward = previous; }") == 2
    assert "RTFCUTimeScaledVelocity(velocity, config.multiplier)" in source
    assert "return nativeVelocity / multiplier;" in policy
    assert "RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)" in source
    for token in ("VisualDimming", "ReduceHomeScreenFade", "AnimationExcludedApps",
                  "RTInstallVisualDimmingHooks", "RTReduceHomeScreenFade"):
        for folder in ("src", "prefs", "Makefile"):
            path = root / folder
            files = [path] if path.is_file() else path.rglob("*")
            for item in files:
                if item.is_file():
                    assert token not in item.read_text(errors="ignore"), f"retired feature remains: {item}: {token}"
    for rel in ("third_party/fakeclockup/compatibility-source.json",
                "layout/Library/ccSystem/FakeClockUp/compatibility-source.json"):
        manifest = json.loads((root / rel).read_text())
        assert manifest["version"] == "0.5.40"
        assert manifest["sources"]["src/FakeClockUpCompatibility.x"] == sha(root / "src/FakeClockUpCompatibility.x")
        assert manifest["sources"]["src/FCUTransitionPolicy.h"] == sha(root / "src/FCUTransitionPolicy.h")
        assert manifest["device_tested"] is False
        assert manifest["spring_initial_velocity"]["duration_double_scale_risk_unresolved"] is True
        assert manifest["animation_acceleration_softening"]["device_effect_measured"] is False
    return True

if __name__ == "__main__":
    audit()
    print("PASS: bounded FCU initialVelocity continuity patch; no device claim")
