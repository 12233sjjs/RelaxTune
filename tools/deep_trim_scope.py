#!/usr/bin/env python3
"""Exact-path guard for the .29 -> .30 deep-trim test candidate."""
from pathlib import Path
import subprocess
BASE = "791da17d5e3d7aa130aea8164d80063666af619b"
ALLOWED = {
    ".github/workflows/build.yml", "RELEASE_NOTES.md", "control",
    "src/FakeClockUpCompatibility.x", "src/Settings.m", "src/Network.x",
    "third_party/fakeclockup/NOTICE", "third_party/fakeclockup/compatibility-source.json",
    "layout/Library/ccSystem/FakeClockUp/NOTICE", "layout/Library/ccSystem/FakeClockUp/compatibility-source.json",
    "tests/test_scroll_package.py", "tools/visual_dimming_scope.py",
    "tests/test_app_policy.m", "tests/test_balanced_power.py", "tests/test_fakeclockup_integration.py",
    "tests/test_fcu_overhead.m", "tests/test_fcu_overhead.py",
    "tests/test_fcu_process_lifecycle.py", "tests/test_fcu_process_lifecycle.m", "tests/test_lazy_network.m", "tests/test_lazy_network.py",
    "tests/test_balanced_power.m",
    "tests/test_lightweight.py", "tests/test_promotion_adapter.py",
    "tests/test_scroll_compatibility.m", "tests/test_scroll_compatibility.py", "tests/test_startup_reads.m",
    "tools/audio_cleanup_scope.py", "tools/deep_trim_scope.py", "tools/remove_high_refresh_scope.py",
}
R = Path(__file__).resolve().parents[1]

def changed_paths(root=R):
    root=Path(root)
    subprocess.run(["git","-C",str(root),"cat-file","-e",BASE+"^{commit}"],check=True,stdout=subprocess.DEVNULL)
    out=subprocess.check_output(["git","-C",str(root),"diff",BASE,"--name-only","--diff-filter=ACDMRTUXB","--"],text=True)
    return {line for line in out.splitlines() if line}

def check_paths(paths):
    extra=set(paths)-ALLOWED
    assert not extra, "Outside .30 exact path scope: "+", ".join(sorted(extra))
    missing=ALLOWED-set(paths)
    assert not missing, "Expected .30 change missing: "+", ".join(sorted(missing))
    return True

def audit(root=R):
    paths=changed_paths(root)
    check_paths(paths)
    return True

def project_028(root, dest):
    # Restore the pinned inputs for the .28 reverse patches in a disposable copy.
    assert root.resolve() != dest.resolve()
    audit(root)
    for name in sorted(ALLOWED - {'tools/deep_trim_scope.py'}):
        data = subprocess.check_output(['git', '-C', str(root), 'show', BASE+':'+name])
        (dest/name).write_bytes(data)

if __name__ == "__main__":
    audit()
    print("PASS exact .29 -> .30 candidate path scope; injection filters unchanged by allowlist")
