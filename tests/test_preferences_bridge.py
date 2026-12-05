#!/usr/bin/env python3
"""macOS Foundation regression fixture for the real preferences entry handler.

Default: compile/run current source, pinned pre-fix negative, and mutation controls.
--validate-only: portable source/manifest/anchor checks; NOT native test success.
No Theos, iOS SDK, installed donor bundle, preference writes, or git writes needed.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "prefs/RootController.m"
FIXTURE = ROOT / "tests/test_preferences_bridge.m"
STUBS = ROOT / "tests/preferences_bridge_stubs"
PLIST = ROOT / "prefs/Resources/Root.plist"
BASELINE = "0181386529cf3e19a4093ab0bd88ebfc10762113"
BASELINE_SOURCE = STUBS / "RootController-baseline-0181386.m"
BASELINE_SHA256 = "c338647806ec8f7cf23ccf7aa62b2ff8d421c8c61442e7c99b6916fc065f0849"
CASES = (
    "metadata", "missing-path", "nil-path", "empty-path", "not-directory",
    "nil-bundle", "load-error", "load-nil-error", "load-error-no-description",
    "absent-principal", "wrong-name", "wrong-principal", "init-nil", "fresh",
    "already-loaded", "nil-root-context",
)
# Each entry: name, exact source anchor, replacement, isolated case, required
# assertion. A compiler error, signal, exception, or unrelated assertion is NOT a kill.
MUTATIONS = (
    ("bypass-jbroot", 'jbroot(@"/Library/PreferenceBundles/FakeClockUp.bundle")',
     '@"/Library/PreferenceBundles/FakeClockUp.bundle"', "fresh", "root-resolution"),
    ("bypass-directory-guard", 'if (!path.length || ![[NSFileManager defaultManager] fileExistsAtPath:path isDirectory:&isDirectory] || !isDirectory)',
     'if (NO)', "missing-path", "bundle-check-count"),
    ("accept-file-as-directory", ' || !isDirectory)', ')',
     "not-directory", "bundle-check-count"),
    ("bypass-load-guard", 'else if (![bundle isLoaded] && ![bundle loadAndReturnError:&error])',
     'else if (NO)', "load-error", "no-error-push"),
    ("reload-already-loaded", '![bundle isLoaded] && ![bundle loadAndReturnError:&error]',
     '![bundle loadAndReturnError:&error]', "already-loaded", "load-count"),
    ("bypass-principal-name", '            ![NSStringFromClass(controllerClass) isEqualToString:@"FakeClockUpSettingsController"] ||\n',
     '', "wrong-name", "no-error-push"),
    ("bypass-subclass", ' ||\n            ![controllerClass isSubclassOfClass:PSListController.class]',
     '', "wrong-subclass", "no-error-push"),
    ("omit-specifier-context", '                controller.specifier = specifier;\n',
     '', "fresh", "specifier-context"),
    ("omit-parent-context", '                controller.parentController = self;\n',
     '', "fresh", "parent-context"),
    ("wrong-root-context", 'controller.rootController = self.rootController;',
     'controller.rootController = self;', "fresh", "root-context"),
    ("discard-nserror-details", 'NSString *details = error ? [NSString stringWithFormat:@"%@\\n%@ (%ld)\\n%@",\n        error.localizedDescription ?: failure, error.domain, (long)error.code, error.userInfo] : failure;',
     'NSString *details = failure;', "load-error", "error-domain"),
    ("nil-path-null-message", 'details, path.length ? path : @"<未解析>"];',
     'details, path];', "nil-path", "concrete-fallback"),
    ("empty-path-diagnostic", 'details, path.length ? path : @"<未解析>"];',
     'details, path ?: @"<未解析>"];', "empty-path", "error-path"),
    ("mutate-global-preferences", '- (void)rtOpenFakeClockUp:(PSSpecifier *)specifier {',
     '- (void)rtOpenFakeClockUp:(PSSpecifier *)specifier {\n    RTWritePreference(@"Enabled", @NO);',
     "fresh", "no-preference-access-or-mutation"),
)


def replace_once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise RuntimeError(f"mutation anchor must occur exactly once: {old!r}")
    return source.replace(old, new, 1)


def validate_sources() -> dict:
    ast.parse(Path(__file__).read_text(encoding="utf-8"))
    source = SOURCE.read_text(encoding="utf-8")
    fixture = FIXTURE.read_text(encoding="utf-8")
    match = re.search(r'normalCases = @\[(.*?)\];', fixture, re.S)
    if not match or tuple(re.findall(r'@"([^"]+)"', match.group(1))) != CASES:
        raise RuntimeError("native and runner case manifests differ")
    with PLIST.open("rb") as stream:
        items = plistlib.load(stream)["items"]
    buttons = [item for item in items if item.get("id") == "RTFakeClockUpSettings"]
    if len(buttons) != 1 or buttons[0].get("cell") != "PSButtonCell" or buttons[0].get("action") != "rtOpenFakeClockUp:":
        raise RuntimeError("Root.plist button/action mismatch")
    for name, old, new, case, assertion in MUTATIONS:
        mutated = replace_once(source, old, new)
        if mutated == source or case not in (*CASES, "wrong-subclass") or not assertion:
            raise RuntimeError(f"invalid mutation definition: {name}")
    headers = ("UIKit/UIKit.h", "Preferences/PSListController.h", "Preferences/PSSpecifier.h",
               "Preferences/PSTableCell.h", "notify.h", "roothide.h")
    for header in headers:
        if not (STUBS / header).is_file():
            raise RuntimeError(f"missing stub: {header}")
    if hashlib.sha256(BASELINE_SOURCE.read_bytes()).hexdigest() != BASELINE_SHA256:
        raise RuntimeError("embedded pinned pre-fix baseline SHA-256 mismatch")
    return {"native": False, "validation_only": True, "positive_cases": len(CASES) + 1,
            "baseline_controls": 1, "mutation_controls": len(MUTATIONS),
            "baseline": BASELINE, "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest()}


def command_run(command: list[str], label: str, review: Path, results: list[dict]) -> subprocess.CompletedProcess:
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
    (review / f"{label}.stdout.txt").write_text(result.stdout, encoding="utf-8")
    (review / f"{label}.stderr.txt").write_text(result.stderr, encoding="utf-8")
    results.append({"label": label, "argv": command, "returncode": result.returncode})
    return result


def require(condition: bool, message: str, result: subprocess.CompletedProcess | None = None) -> None:
    if condition:
        return
    if result:
        sys.stderr.write((result.stdout + result.stderr)[-6000:])
    raise RuntimeError(message)


def native_run(review: Path, summary: dict) -> None:
    results: list[dict] = []
    report = dict(summary, native=True, validation_only=False, passed=False, commands=results)
    source_bytes = SOURCE.read_bytes()
    plist_bytes = PLIST.read_bytes()
    try:
        xcrun = shutil.which("xcrun")
        require(xcrun is not None, "xcrun/Apple command line tools required")
        compiler = subprocess.check_output([xcrun, "--find", "clang"], text=True).strip()
        sdk = subprocess.check_output([xcrun, "--sdk", "macosx", "--show-sdk-path"], text=True).strip()
        # Exact bytes from the pinned git object, verified offline; fetch-depth=1 works.
        baseline_bytes = BASELINE_SOURCE.read_bytes()
        require(hashlib.sha256(baseline_bytes).hexdigest() == BASELINE_SHA256,
                "Pinned embedded baseline SHA-256 mismatch")
        report["baseline_source_sha256"] = BASELINE_SHA256
        with tempfile.TemporaryDirectory(prefix="native-", dir=review) as temporary:
            build = Path(temporary)

            def compile_native(source: Path, name: str, wrong_super: bool = False) -> Path:
                executable = build / name
                command = [compiler, "-isysroot", sdk, "-fobjc-arc", "-fblocks", "-Wall", "-Wextra",
                           "-Werror", "-Wno-unused-parameter", "-Wno-unused-variable",
                           "-I", str(STUBS), "-framework", "Foundation"]
                if wrong_super:
                    command += ["-DRT_BRIDGE_WRONG_SUPER=1"]
                command += [str(source), str(FIXTURE), "-o", str(executable)]
                result = command_run(command, f"compile-{name}", review, results)
                require(result.returncode == 0, f"{name}: COMPILE FAILED (never a caught regression)", result)
                return executable

            def run_native(executable: Path, name: str, arguments: list[str]) -> subprocess.CompletedProcess:
                return command_run([str(executable), "--plist", str(PLIST), *arguments],
                                   f"run-{name}", review, results)

            def require_pass(result: subprocess.CompletedProcess, count: int, name: str) -> None:
                match = re.search(r"RT_BRIDGE_RESULT cases=(\d+) checks=(\d+) failures=(\d+)", result.stdout)
                require(result.returncode == 0 and match is not None and
                        int(match[1]) == count and int(match[2]) > count and int(match[3]) == 0 and
                        "UNEXPECTED_EXCEPTION" not in result.stderr,
                        f"{name}: native assertions failed", result)
                report.setdefault("positive_results", []).append(
                    {"name": name, "cases": count, "checks": int(match[2])})

            current = compile_native(SOURCE, "current")
            require_pass(run_native(current, "current", []), len(CASES), "current")
            wrong = compile_native(SOURCE, "wrong-subclass", wrong_super=True)
            require_pass(run_native(wrong, "wrong-subclass", ["--case", "wrong-subclass"]), 1, "wrong-subclass")
            baseline_source = build / "RootController-baseline.m"
            baseline_source.write_bytes(baseline_bytes)
            old = compile_native(baseline_source, "baseline")
            negative = run_native(old, "baseline", ["--baseline-missing-handler"])
            require(negative.returncode == 86 and
                    "RT_BRIDGE_BASELINE_MISSING_HANDLER sentinel=86" in negative.stdout and
                    "BASELINE_UNEXPECTED" not in negative.stderr,
                    "Baseline must COMPILE, then dispatch missing handler and return exact sentinel 86", negative)
            report["baseline_reproduced"] = True
            source = source_bytes.decode("utf-8")
            killed = []
            for name, anchor, replacement, case, assertion in MUTATIONS:
                mutant_source = build / f"RootController-{name}.m"
                mutant_source.write_text(replace_once(source, anchor, replacement), encoding="utf-8")
                executable = compile_native(mutant_source, name, wrong_super=(case == "wrong-subclass"))
                result = run_native(executable, name, ["--case", case])
                marker = f"ASSERTION_FAILED case={case} check={assertion}"
                require(result.returncode == 1 and marker in result.stderr and
                        "RT_BRIDGE_RESULT cases=1 " in result.stdout and
                        "UNEXPECTED_EXCEPTION" not in result.stderr,
                        f"{name}: expected controlled assertion '{marker}' (not compile error/crash)", result)
                killed.append(name)
            report["mutations_killed"] = killed
            report["passed"] = True
            checks = sum(item["checks"] for item in report["positive_results"])
            print(f"PASS preferences bridge: native={len(CASES) + 1} cases/{checks} checks; "
                  f"baseline=1/1 sentinel86; mutations={len(killed)}/{len(MUTATIONS)}")
    finally:
        require(SOURCE.read_bytes() == source_bytes and PLIST.read_bytes() == plist_bytes,
                "Production inputs changed while runner executed")
        (review / "native-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--review-dir", type=Path,
                        default=Path(os.environ.get("RT_BRIDGE_REVIEW_DIR", str(ROOT.parent / "bridge-test-review"))))
    args = parser.parse_args()
    try:
        summary = validate_sources()
        review = args.review_dir.resolve()
        review.mkdir(parents=True, exist_ok=True)
        if args.validate_only:
            (review / "local-validation.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            print(f"PASS source validation ONLY: native not run; positive_cases={summary['positive_cases']}; "
                  f"baseline_controls=1; mutation_anchors={len(MUTATIONS)}")
            return 0
        if sys.platform != "darwin":
            print("Native preferences bridge requires macOS Foundation. No native result produced. "
                  "Use --validate-only for portable checks.", file=sys.stderr)
            return 2
        native_run(review, summary)
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"FAIL preferences bridge: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
