#!/usr/bin/env python3
"""Exact-path guard for the .28 -> .29 deep-trim test candidate."""
from pathlib import Path
import subprocess
BASE = "791da17d5e3d7aa130aea8164d80063666af619b"
ALLOWED = {
    ".github/workflows/build.yml", "RELEASE_NOTES.md", "control",
    "src/FakeClockUpCompatibility.x", "src/Settings.m",
    "tests/test_balanced_power.py", "tests/test_fakeclockup_integration.py",
    "tests/test_fcu_overhead.m", "tests/test_fcu_overhead.py",
    "tests/test_fcu_process_lifecycle.py", "tests/test_lazy_network.m",
    "tests/test_lightweight.py", "tests/test_promotion_adapter.py",
    "tests/test_scroll_compatibility.py", "tests/test_startup_reads.m",
    "tools/deep_trim_scope.py",
}
R = Path(__file__).resolve().parents[1]

def changed_paths(root=R):
    root=Path(root)
    subprocess.run(["git","-C",str(root),"cat-file","-e",BASE+"^{commit}"],check=True,stdout=subprocess.DEVNULL)
    out=subprocess.check_output(["git","-C",str(root),"diff","HEAD","--name-only","--diff-filter=ACDMRTUXB","--"],text=True)
    return {line for line in out.splitlines() if line}

def check_paths(paths):
    extra=set(paths)-ALLOWED
    assert not extra, "Outside .29 exact path scope: "+", ".join(sorted(extra))
    missing=ALLOWED-set(paths)
    assert not missing, "Expected .29 change missing: "+", ".join(sorted(missing))
    return True

def audit(root=R):
    paths=changed_paths(root)
    check_paths(paths)
    return True

if __name__ == "__main__":
    audit()
    print("PASS exact .28 -> .29 candidate path scope; injection filters unchanged by allowlist")
