#!/usr/bin/env python3
"""Actual-source MemTrim bridge fixture; default runs macOS Foundation controls.

--validate-only checks manifests/pins/anchors portably, never claims native success.
Compiles unchanged .12 RootController plus new category for positives/mutants;
baseline compiles the exact same pinned .12 RootController WITHOUT the category.
No donor binaries, iOS runtime, donor scripts, or persistent preferences are used.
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
ORIGINAL = ROOT / "prefs/RootController.m"
CATEGORY = ROOT / "prefs/MemTrimBridge.m"
FIXTURE = ROOT / "tests/test_memtrim_bridge.m"
STUBS = ROOT / "tests/preferences_bridge_stubs"
OVERLAY = ROOT / "tests/memtrim_bridge_stubs"
PLIST = ROOT / "prefs/Resources/Root.plist"
BUNDLE_INFO = ROOT / "layout/Library/PreferenceBundles/MemTrimPrefs.bundle/Info.plist"
BASELINE = "02c13f9f3b192a9b8618d1b765f83f654ac76874"
ROOT_SHA256 = "f106123b691981c34c24ecbe7a82727b9cab5cd7d23b7465b500742678539d74"
FCU_INFRA_SHA256 = "29816a84e2cc2f6530ae74378162d6fae64377600b285426846c27dade2f58df"
CASES = (
    "metadata", "missing-path", "nil-path", "empty-path", "not-directory", "nil-bundle",
    "load-error", "load-nil-error", "load-error-no-description", "absent-principal",
    "wrong-name", "wrong-principal", "init-nil", "fresh", "already-loaded",
    "nil-root-context", "nil-specifier", "repeated-open",
)
# Exact anchors apply ONLY to MemTrimBridge.m, never the original FCU translation
# unit. Each control must COMPILE then fail its exact case/assertion with exit 1.
MUTATIONS = (
    ("bypass-jbroot", 'jbroot(@"/Library/PreferenceBundles/MemTrimPrefs.bundle")',
     '@"/Library/PreferenceBundles/MemTrimPrefs.bundle"', "fresh", "root-resolution"),
    ("wrong-bundle-name", '@"/Library/PreferenceBundles/MemTrimPrefs.bundle"',
     '@"/Library/PreferenceBundles/FakeClockUp.bundle"', "fresh", "root-resolution"),
    ("wrong-principal-expectation", 'isEqualToString:@"MTPreferencesController"',
     'isEqualToString:@"FakeClockUpSettingsController"', "fresh", "native-push"),
    ("bypass-directory-guard", 'if (!path.length || ![[NSFileManager defaultManager] fileExistsAtPath:path isDirectory:&isDirectory] || !isDirectory)',
     'if (NO)', "missing-path", "bundle-check-count"),
    ("accept-file-as-directory", ' || !isDirectory)', ')', "not-directory", "bundle-check-count"),
    ("unrooted-file-check", 'fileExistsAtPath:path isDirectory:&isDirectory',
     'fileExistsAtPath:@"/Library/PreferenceBundles/MemTrimPrefs.bundle" isDirectory:&isDirectory',
     "fresh", "rooted-file-path"),
    ("unrooted-bundle-load", '[NSBundle bundleWithPath:path]',
     '[NSBundle bundleWithPath:@"/Library/PreferenceBundles/MemTrimPrefs.bundle"]',
     "fresh", "rooted-bundle-path"),
    ("bypass-load-guard", 'else if (![bundle isLoaded] && ![bundle loadAndReturnError:&error])',
     'else if (NO)', "load-error", "no-error-push"),
    ("reload-already-loaded", '![bundle isLoaded] && ![bundle loadAndReturnError:&error]',
     '![bundle loadAndReturnError:&error]', "already-loaded", "load-count"),
    ("bypass-principal-name", '            ![NSStringFromClass(controllerClass) isEqualToString:@"MTPreferencesController"] ||\n',
     '', "wrong-name", "no-error-push"),
    ("bypass-subclass", ' ||\n            ![controllerClass isSubclassOfClass:PSViewController.class]',
     '', "wrong-subclass", "no-error-push"),
    ("old-pslist-principal-guard", '![controllerClass isSubclassOfClass:PSViewController.class]',
     '![controllerClass isSubclassOfClass:PSListController.class]', "fresh", "native-push"),
    ("omit-specifier-context", '                controller.specifier = specifier;\n',
     '', "fresh", "specifier-context"),
    ("skip-nil-specifier", 'controller.specifier = specifier;',
     'if (specifier) controller.specifier = specifier;', "nil-specifier", "specifier-context"),
    ("invent-nil-specifier", 'controller.specifier = specifier;',
     'controller.specifier = specifier ?: self.specifier;', "nil-specifier", "specifier-context"),
    ("omit-parent-context", '                controller.parentController = self;\n',
     '', "fresh", "parent-context"),
    ("wrong-root-context", 'controller.rootController = self.rootController;',
     'controller.rootController = self;', "fresh", "root-context"),
    ("invent-nil-root-context", 'controller.rootController = self.rootController;',
     'controller.rootController = self.rootController ?: self;', "nil-root-context", "root-context"),
    ("skip-nil-root-context", 'controller.rootController = self.rootController;',
     'if (self.rootController) controller.rootController = self.rootController;',
     "nil-root-context", "root-context"),
    ("discard-nserror-details", 'NSString *details = error ? [NSString stringWithFormat:@"%@\\n%@ (%ld)\\n%@",\n        error.localizedDescription ?: failure, error.domain, (long)error.code, error.userInfo] : failure;',
     'NSString *details = failure;', "load-error", "error-domain"),
    ("nil-error-description", 'error.localizedDescription ?: failure, error.domain',
     'error.localizedDescription, error.domain', "load-error-no-description", "concrete-fallback"),
    ("nil-path-null-message", 'details, path.length ? path : @"<未解析>"];',
     'details, path];', "nil-path", "concrete-fallback"),
    ("empty-path-diagnostic", 'details, path.length ? path : @"<未解析>"];',
     'details, path ?: @"<未解析>"];', "empty-path", "error-path"),
    ("nonanimated-push", '[self pushController:controller animate:YES];',
     '[self pushController:controller animate:NO];', "fresh", "native-push"),
    ("global-preference-write", '- (void)rtOpenMemTrim:(PSSpecifier *)specifier {',
     '- (void)rtOpenMemTrim:(PSSpecifier *)specifier {\n    CFPreferencesSetAppValue(CFSTR("Enabled"), (__bridge CFPropertyListRef)@NO, CFSTR("com.12233sjjs.relaxtune"));',
     "fresh", "no-preference-access-or-mutation"),
    ("global-notification", '- (void)rtOpenMemTrim:(PSSpecifier *)specifier {',
     '- (void)rtOpenMemTrim:(PSSpecifier *)specifier {\n    CFNotificationCenterPostNotification(CFNotificationCenterGetDarwinNotifyCenter(), CFSTR("com.12233sjjs.relaxtune.changed"), NULL, NULL, YES);',
     "fresh", "no-global-notification"),
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def replace_once(source: str, old: str, new: str) -> str:
    require(source.count(old) == 1, f"mutation anchor must occur exactly once: {old!r}")
    return source.replace(old, new, 1)


def infrastructure_files() -> list[Path]:
    return [ROOT / "tests/test_preferences_bridge.m", ROOT / "tests/test_preferences_bridge.py",
            *(p for p in sorted(STUBS.rglob("*")) if p.is_file())]


def overlay_files() -> list[Path]:
    return [OVERLAY / "Preferences/PSViewController.h", OVERLAY / "Preferences/PSListController.h"]


def infrastructure_hash() -> str:
    digest = hashlib.sha256()
    for path in infrastructure_files():
        digest.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def validate_sources() -> dict:
    ast.parse(Path(__file__).read_text(encoding="utf-8"))
    original = ORIGINAL.read_bytes()
    category = CATEGORY.read_text(encoding="utf-8")
    fixture = FIXTURE.read_text(encoding="utf-8")
    require(hashlib.sha256(original).hexdigest() == ROOT_SHA256,
            "RootController.m must remain byte-identical to .12 commit 02c13f9")
    require(infrastructure_hash() == FCU_INFRA_SHA256, "Existing FCU tests/stubs changed")
    view_header, list_header = (path.read_text(encoding="utf-8") for path in overlay_files())
    require('@interface PSViewController : UIViewController' in view_header and
            '@interface PSListController : PSViewController' in list_header and
            'PSViewController *parentController' in view_header and
            'PSViewController *rootController' in view_header and
            'PSViewController *rtPushed' in view_header and
            'pushController:(PSViewController *)controller' in view_header,
            "MemTrim overlay must model the real Preferences hierarchy/context/push types")
    require('#import <Preferences/PSViewController.h>' in category and
            'isSubclassOfClass:PSViewController.class' in category and
            'PSViewController *controller = ' in category and
            '@interface MTPreferencesController : PSViewController' in fixture and
            '!\u005bMTPreferencesController isSubclassOfClass:PSListController.class]' in fixture and
            '"donor-view-not-list"' in fixture,
            "MemTrim production and donor fixture must support PSViewController, not require PSListController")
    require('#define pushController mt_legacy_fcu_pushController' in fixture and
            '@implementation PSViewController' in fixture and
            'pushController:(PSViewController *)controller' in fixture,
            "Legacy narrow push must not override the real PSViewController capture")
    require(b"rtOpenMemTrim:" not in original, "Baseline unexpectedly contains MemTrim handler")
    require('@implementation RTRootController (RTMemTrim)' in category,
            "Expected MemTrim category on actual RTRootController")
    require('#include "test_preferences_bridge.m"' in fixture and
            '- (void)rtOpenMemTrim:' not in fixture,
            "Fixture must reuse read-only mocks, not duplicate the production handler")
    manifest = re.search(r'normalCases = @\[(.*?)\];', fixture, re.S)
    require(manifest is not None and tuple(re.findall(r'@"([^"]+)"', manifest[1])) == CASES,
            "Native and runner case manifests differ")
    with PLIST.open("rb") as stream:
        items = plistlib.load(stream)["items"]
    buttons = [item for item in items if item.get("id") == "RTMemTrimSettings"]
    require(len(buttons) == 1 and buttons[0].get("cell") == "PSButtonCell" and
            buttons[0].get("action") == "rtOpenMemTrim:" and
            buttons[0].get("label") == "MemTrim 内存优化" and
            "bundle" not in buttons[0] and "detail" not in buttons[0],
            "Root.plist MemTrim button metadata mismatch")
    with BUNDLE_INFO.open("rb") as stream:
        bundle_info = plistlib.load(stream)
    expected_mapping = {"CFBundleName": "MemTrimPrefs", "CFBundleExecutable": "MemTrimPrefs",
                        "CFBundleIdentifier": "com.crctdd.memtrim", "CFBundlePackageType": "BNDL",
                        "NSPrincipalClass": "MTPreferencesController"}
    require(all(bundle_info.get(key) == value for key, value in expected_mapping.items()),
            "MemTrimPrefs.bundle Info.plist mapping mismatch")
    require(BUNDLE_INFO.parent.name == "MemTrimPrefs.bundle" and
            (BUNDLE_INFO.parent / bundle_info["CFBundleExecutable"]).is_file(),
            "MemTrimPrefs bundle directory/executable mapping mismatch")
    require('--bundle-info' in fixture and 'NSClassFromString(MTBundleInfo[@"NSPrincipalClass"])' in fixture,
            "Native fixture must consume actual bundle Info.plist principal mapping")
    for name, anchor, replacement, case, assertion in MUTATIONS:
        mutated = replace_once(category, anchor, replacement)
        require(mutated != category and case in (*CASES, "wrong-subclass"), f"Invalid mutation: {name}")
        require(f'"{assertion}"' in fixture, f"Missing expected assertion: {name}/{assertion}")
    return {"baseline_commit": BASELINE, "baseline_source_sha256": ROOT_SHA256,
            "original_source_sha256": hashlib.sha256(original).hexdigest(),
            "category_source_sha256": hashlib.sha256(CATEGORY.read_bytes()).hexdigest(),
            "bundle_info_sha256": hashlib.sha256(BUNDLE_INFO.read_bytes()).hexdigest(),
            "bundle_mapping": expected_mapping,
            "fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
            "preferences_hierarchy": {"PSViewController": "UIViewController",
                                      "PSListController": "PSViewController",
                                      "MTPreferencesController": "PSViewController",
                                      "donor_is_pslist_subclass": False},
            "overlay_headers_sha256": {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                                       for path in overlay_files()},
            "header_search_order": [str(OVERLAY), str(STUBS)],
            "fcu_infrastructure_sha256": FCU_INFRA_SHA256,
            "positive_cases_planned": len(CASES) + 1, "baseline_controls_planned": 1,
            "mutation_controls_planned": len(MUTATIONS),
            "compile_strategy": {"positive_and_mutation": [str(ORIGINAL), "MemTrimBridge.m (current/mutated)", str(FIXTURE)],
                                 "baseline": [str(ORIGINAL), str(FIXTURE)],
                                 "baseline_excludes_category": True},
            "mutation_expectations": [{"name": n, "case": c, "assertion": a}
                                      for n, _, _, c, a in MUTATIONS]}


def write_report(review: Path, report: dict) -> None:
    (review / "native-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def command_run(command: list[str], label: str, phase: str, review: Path,
                report: dict) -> subprocess.CompletedProcess:
    entry = {"label": label, "phase": phase, "argv": command, "cwd": str(ROOT)}
    report["commands"].append(entry)
    try:
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        entry["execution_error"] = str(error)
        write_report(review, report)
        raise
    entry.update(returncode=result.returncode, stdout=f"{label}.stdout.txt", stderr=f"{label}.stderr.txt")
    (review / entry["stdout"]).write_text(result.stdout, encoding="utf-8")
    (review / entry["stderr"]).write_text(result.stderr, encoding="utf-8")
    write_report(review, report)
    return result


def native_run(review: Path, report: dict) -> None:
    report.update(native_attempted=True, native_status="running", passed=False)
    inputs = {path: path.read_bytes() for path in
              (ORIGINAL, CATEGORY, FIXTURE, PLIST, BUNDLE_INFO, *overlay_files(), *infrastructure_files())}
    try:
        xcrun = shutil.which("xcrun")
        require(xcrun is not None, "xcrun/Apple command line tools required")
        cc = command_run([xcrun, "--find", "clang"], "toolchain-clang", "toolchain", review, report)
        sdk_result = command_run([xcrun, "--sdk", "macosx", "--show-sdk-path"],
                                 "toolchain-sdk", "toolchain", review, report)
        require(cc.returncode == 0 and sdk_result.returncode == 0, "Cannot locate macOS clang/SDK")
        compiler, sdk = cc.stdout.strip(), sdk_result.stdout.strip()
        with tempfile.TemporaryDirectory(prefix="memtrim-native-", dir=review) as temporary:
            build = Path(temporary)

            def compile_native(category: Path | None, name: str, phase: str, wrong_super: bool = False) -> Path:
                executable = build / name
                command = [compiler, "-isysroot", sdk, "-fobjc-arc", "-fblocks", "-Wall", "-Wextra",
                           "-Werror", "-Wno-unused-parameter", "-Wno-unused-variable",
                           "-I", str(OVERLAY), "-I", str(STUBS), "-framework", "Foundation"]
                if wrong_super:
                    command += ["-DRT_MEMTRIM_WRONG_SUPER=1"]
                # Baseline passes None: do not link the new category, even accidentally.
                command += [str(ORIGINAL)]
                if category is not None:
                    command += [str(category)]
                command += [str(FIXTURE), "-o", str(executable)]
                result = command_run(command, f"compile-{name}", phase, review, report)
                require(result.returncode == 0, f"{name}: COMPILE FAILED; never a valid regression kill")
                return executable

            def run_native(executable: Path, name: str, phase: str, arguments: list[str]) -> subprocess.CompletedProcess:
                report.update(native_executed=True, native=True)
                return command_run([str(executable), "--plist", str(PLIST),
                                    "--bundle-info", str(BUNDLE_INFO), *arguments],
                                   f"run-{name}", phase, review, report)

            def require_pass(result: subprocess.CompletedProcess, count: int, name: str) -> None:
                match = re.search(r"RT_MEMTRIM_RESULT cases=(\d+) checks=(\d+) failures=(\d+)", result.stdout)
                require(result.returncode == 0 and match is not None and int(match[1]) == count and
                        int(match[2]) > count and int(match[3]) == 0 and
                        "UNEXPECTED_EXCEPTION" not in result.stderr and "ASSERTION_FAILED" not in result.stderr,
                        f"{name}: native positive assertions failed")
                report["positive_results"].append({"name": name, "cases": count, "checks": int(match[2]),
                    "compile_command": f"compile-{name}", "run_command": f"run-{name}"})

            current = compile_native(CATEGORY, "current", "positive")
            require_pass(run_native(current, "current", "positive", []), len(CASES), "current")
            wrong = compile_native(CATEGORY, "wrong-subclass", "positive", wrong_super=True)
            require_pass(run_native(wrong, "wrong-subclass", "positive", ["--case", "wrong-subclass"]), 1,
                         "wrong-subclass")
            baseline = compile_native(None, "baseline", "baseline")
            negative = run_native(baseline, "baseline", "baseline", ["--baseline-missing-handler"])
            require(negative.returncode == 86 and
                    negative.stdout.strip() == "RT_MEMTRIM_BASELINE_MISSING_HANDLER sentinel=86" and
                    "UNEXPECTED" not in negative.stderr,
                    "Baseline must compile WITHOUT category, then dispatch missing method and return sentinel 86")
            report["baseline_result"] = {"reproduced": True, "sentinel": 86, "category_linked": False,
                "source_sha256": ROOT_SHA256, "compile_command": "compile-baseline", "run_command": "run-baseline"}
            category_text = inputs[CATEGORY].decode("utf-8")
            mutant_dir = review / "mutants"
            mutant_dir.mkdir(exist_ok=True)
            for name, anchor, replacement, case, assertion in MUTATIONS:
                mutant = mutant_dir / f"MemTrimBridge-{name}.m"
                mutant.write_text(replace_once(category_text, anchor, replacement), encoding="utf-8")
                report.setdefault("mutation_sources", []).append({
                    "name": name, "path": str(mutant.relative_to(review)),
                    "sha256": hashlib.sha256(mutant.read_bytes()).hexdigest()})
                executable = compile_native(mutant, name, "mutation", wrong_super=(case == "wrong-subclass"))
                result = run_native(executable, name, "mutation", ["--case", case])
                marker = f"ASSERTION_FAILED case={case} check={assertion}"
                lines = result.stderr.splitlines()
                match = re.search(r"RT_MEMTRIM_RESULT cases=1 checks=(\d+) failures=(\d+)", result.stdout)
                require(result.returncode == 1 and marker in lines and match is not None and
                        int(match[1]) > 1 and int(match[2]) > 0 and "UNEXPECTED_EXCEPTION" not in result.stderr,
                        f"{name}: expected exact assertion '{marker}', not compiler failure/crash/unrelated failure")
                report["mutation_results"].append({"name": name, "case": case, "expected_assertion": marker,
                    "killed": True, "returncode": result.returncode, "compile_command": f"compile-{name}",
                    "run_command": f"run-{name}"})
            report.update(passed=True, native_status="passed", baseline_reproduced=True,
                          mutations_killed=len(report["mutation_results"]))
            print(f"PASS MemTrim native: {len(CASES) + 1} positive cases; baseline=sentinel86; "
                  f"mutations={len(MUTATIONS)}/{len(MUTATIONS)} exact-assertion kills")
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        report.update(native_status="failed", passed=False, error=str(error))
        raise
    finally:
        unchanged = all(path.read_bytes() == data for path, data in inputs.items())
        report["production_and_fcu_inputs_unchanged"] = unchanged
        if not unchanged:
            report.update(native_status="failed", passed=False, error="Production/FCU inputs changed during run")
        write_report(review, report)
        require(unchanged, "Production/FCU inputs changed during run")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--review-dir", type=Path, default=Path(os.environ.get(
        "RT_MEMTRIM_BRIDGE_REVIEW_DIR", str(ROOT.parent / "bridge-review" / "memtrim-bridge"))))
    args = parser.parse_args()
    review = args.review_dir.resolve()
    report = {"schema_version": 1, "fixture": "MemTrim actual-source bridge", "host_platform": sys.platform,
              "invocation": [sys.executable, *sys.argv], "validation_only": args.validate_only,
              "portable_passed": False, "native": False, "native_attempted": False, "native_executed": False,
              "native_status": "not-run", "passed": None, "commands": [], "positive_results": [],
              "baseline_result": None, "mutation_results": [],
              "scope": "Native macOS Foundation with UIKit/Preferences mocks, NOT iOS navigation/dyld/device proof"}
    try:
        review.mkdir(parents=True, exist_ok=True)
        report.update(validate_sources(), portable_passed=True)
        if args.validate_only:
            report["native_status"] = "not-run: portable validation only"
            (review / "local-validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"PASS MemTrim portable validation ONLY: native NOT RUN; {len(CASES) + 1} cases planned; "
                  f"baseline .12 source hash pinned; {len(MUTATIONS)} mutation anchors valid")
            return 0
        if sys.platform != "darwin":
            report["native_status"] = "not-run: macOS Foundation unavailable on this platform"
            print("MemTrim native fixture requires macOS Foundation/xcrun. Native tests NOT RUN. "
                  "Use --validate-only for portable validation.", file=sys.stderr)
            return 2
        native_run(review, report)
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError, SyntaxError) as error:
        report.update(error=str(error), passed=False)
        if not report["portable_passed"]:
            report["native_status"] = "not-run: portable validation failed"
        print(f"FAIL MemTrim bridge: {error}", file=sys.stderr)
        return 1
    finally:
        if review.is_dir():
            write_report(review, report)


if __name__ == "__main__":
    raise SystemExit(main())
