#!/usr/bin/env python3
"""Local-only regression: candidate behavior + unchanged .30 historical projection."""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import cpu_memory_scope as scope

ROOT = scope.ROOT
# Exact command order/arguments from the .30 regression manifest.
# Only its hard-coded `cd` is replaced by subprocess cwd=<verified .30 projection>.
HISTORICAL = (
    ("tests/test_audio_cleanup.py",), ("tests/test_lightweight.py",),
    ("tests/test_preferences.py",), ("tests/test_preferences_bridge.py", "@logosless"),
    ("tests/test_promotion_adapter.py",), ("tests/test_fakeclockup_integration.py",),
    ("tests/test_fcu_transition_policy.py",), ("tests/test_fakeclockup_guards.py",),
    ("tests/test_scroll_package.py",), ("tests/test_scroll_compatibility.py", "@logos"),
    ("tests/test_balanced_power.py", "@logos"), ("tests/test_fcu_overhead.py", "@logos"),
    ("tools/fakeclockup/check_localization.py",), ("tools/fakeclockup/test_negative_controls.py",),
    ("tests/test_visual_dimming.py",), ("tools/visual_dimming_scope.py",),
    ("tests/test_visual_dimming_hotpath.py", "@logos"), ("tools/run_remove_legacy_scopes.py",),
    ("tests/test_startup_reads.py", "@logos"), ("tests/test_fcu_process_lifecycle.py", "@logos"),
    ("tests/test_lazy_visual.py", "@logos"), ("tests/test_lazy_network.py", "@logos"),
    ("tools/deep_trim_scope.py",), ("-m", "compileall", "-q", "src", "tools", "tests"),
)
CURRENT_BEHAVIOR = (
    "tests/test_visual_dimming_hotpath.py", "tests/test_lazy_visual.py",
    "tests/test_scroll_compatibility.py", "tests/test_balanced_power.py",
    "tests/test_fcu_overhead.py", "tests/test_startup_reads.py",
    "tests/test_fcu_process_lifecycle.py", "tests/test_lazy_network.py",
)


def historical_commands(logos):
    for row in HISTORICAL:
        arguments = []
        for value in row:
            if value == "@logos":
                arguments.extend(("--validate-only", "--logos", str(logos)))
            elif value == "@logosless":
                arguments.append("--validate-only")
            else:
                arguments.append(value)
        yield arguments


def fingerprints():
    return {name: (hashlib.sha256((ROOT / name).read_bytes()).hexdigest(),
                   (ROOT / name).stat().st_mode & 0o7777) for name in scope.paths(ROOT)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logos", type=Path, required=True)
    parser.add_argument("--native", action="store_true", help="macOS candidate Objective-C fixtures; never a device claim")
    parser.add_argument("--review-dir", type=Path, default=ROOT.parent / "cpu-memory-review" / "regression")
    args = parser.parse_args()
    scope.require(not args.native or sys.platform == "darwin", "--native requires macOS")
    scope.require(args.logos.is_file(), "Existing real Logos is required; no installation/fetch fallback")
    review = args.review_dir.resolve()
    scope.require(not review.is_relative_to(ROOT), "Keep aggregate evidence outside audited source tree")
    review.mkdir(parents=True, exist_ok=True)
    report = {"passed": False, "commands": [], "scope": scope.audit(),
              "candidate_objc_native_requested": args.native,
              "limits": ["Historical .30 projection is NOT execution of candidate functionality.",
                         "Default existing Objective-C suites use actual Logos generation ONLY, not compilation/runtime.",
                         "FCU queue C harness execution is not Objective-C/CoreAnimation/iOS validation.",
                         "No CPU, memory MB, battery or device-performance measurement is made."]}
    before = fingerprints()

    def run(layer, cwd, arguments):
        index = len(report["commands"])
        command = [sys.executable, *arguments]
        print(layer + ": " + " ".join(command), flush=True)
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
        (review / (str(index).zfill(2) + ".log")).write_text(result.stdout + result.stderr)
        print(result.stdout, end="", flush=True)
        print(result.stderr, end="", file=sys.stderr, flush=True)
        report["commands"].append({"layer": layer, "argv": command, "cwd": str(cwd),
                                   "returncode": result.returncode})
        scope.require(result.returncode == 0, "Regression command failed: " + " ".join(arguments))

    try:
        run("CURRENT_SCOPE_NEGATIVE_CONTROLS", ROOT, ["tests/test_cpu_memory_scope.py"])
        flags = [] if args.native else ["--validate-only"]
        run("CURRENT_NEW_C_QUEUE", ROOT, ["tests/test_fcu_install_queue.py"])
        run("CURRENT_NEW_VISUAL_CACHE", ROOT, ["tests/test_visual_class_cache.py", *flags, "--logos", str(args.logos)])
        for name in CURRENT_BEHAVIOR:
            run("CURRENT_ORIGINAL_BEHAVIOR", ROOT, [name, *flags, "--logos", str(args.logos)])
        run("CURRENT_ORIGINAL_BEHAVIOR", ROOT, ["tests/test_fcu_transition_policy.py"])
        scope.audit()
        with tempfile.TemporaryDirectory(prefix="relaxtune-verified-030-") as tmp:
            old = scope.project_030(ROOT, Path(tmp) / "repo")
            print("HISTORICAL PROJECTION ONLY: exact frozen .30; NOT candidate function validation", flush=True)
            for arguments in historical_commands(args.logos):
                run("HISTORICAL_FROZEN_030_ONLY", old, arguments)
        scope.audit()
        scope.require(before == fingerprints(), "Candidate inputs changed during regression")
        report["passed"] = True
        print("PASS layered local gates; historical projection distinct from candidate evidence; no device/performance claim")
    finally:
        (review / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
