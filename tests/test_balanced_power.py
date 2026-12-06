#!/usr/bin/env python3
"""Production-source balanced-power tests. Native: macOS Foundation + real Logos.
Portable: --validate-only runs real C truth tables/mutants and Logos generation;
it NEVER labels Objective-C generation as compilation or native execution.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
SRC = ROOT / "src"
POLICY = SRC / "BalancedPowerPolicy.h"
REFRESH_BASELINE_SHA = "56f851a451b24ca68772561cdf5410fca5b2803a8f2c9815cc1c3f05e466cb24"
CASES = ("startup-app", "startup-desktop", "startup-widget", "startup-lpm", "startup-serious", "startup-fair",
         "matrix", "notifications", "preferences", "no-queries", "stale")
EXPECTED_CHECKS = {**{case: 26 for case in CASES[:6]}, "matrix": 10245,
                   "notifications": 187, "preferences": 146, "no-queries": 646, "stale": 65}
spec = importlib.util.spec_from_file_location("scroll_fixture", TESTS / "test_scroll_compatibility.py")
scroll = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scroll)
require, replace_once = scroll.require, scroll.replace_once

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def controls(source, header):
    """Every negative must compile and fail a named semantic runtime assertion."""
    out = []
    def add(name, old, new, case, assertion, in_header=False):
        out.append((name, source if in_header else replace_once(source, old, new),
                    replace_once(header, old, new) if in_header else header, case, assertion))
    add("ignore-balanced", "atomic_load(&RTFCUBalancedPower)", "false", "startup-app", "basic-duration-native")
    add("ignore-constrained", "atomic_load(&RTFCUPowerConstrained)", "false", "startup-lpm", "basic-duration-native")
    add("accelerate-apps", "return !balancedPower || (desktopProcess && !constrained);",
        "return !balancedPower || (!desktopProcess || (desktopProcess && !constrained));", "startup-app", "basic-duration-native", True)
    add("suppress-all-desktop", "return !balancedPower || (desktopProcess && !constrained);",
        "(void)desktopProcess; (void)constrained; return !balancedPower;", "startup-desktop", "basic-duration-scaled", True)
    add("missing-power-observation", "addObserverForName:NSProcessInfoPowerStateDidChangeNotification",
        'addObserverForName:@"RTMutantMissingPower"', "notifications", "power-notification-refreshes-cache")
    add("missing-thermal-observation", "addObserverForName:NSProcessInfoThermalStateDidChangeNotification",
        'addObserverForName:@"RTMutantMissingThermal"', "notifications", "thermal-notification-refreshes-cache")
    add("missing-initial-state", "    RTFCURefreshPowerState();\n}", "    (void)0;\n}",
        "startup-desktop", "thermal-read-before-registration-and-snapshot-after")
    add("missing-thermal-preread", "    (void)[NSProcessInfo processInfo].thermalState;\n", "",
        "startup-desktop", "thermal-read-before-registration-and-snapshot-after")
    add("missing-balanced-preference-observer", 'CFSTR("com.12233sjjs.relaxtune.changed")',
        'CFSTR("RTMutantMissingPreferences")', "preferences", "basic-duration-native")
    add("ignore-balanced-preference-provider", "[balanced isKindOfClass:NSNumber.class] ? [balanced boolValue] : YES",
        "YES", "preferences", "basic-duration-scaled")
    add("query-os-in-setters", "atomic_load(&RTFCUPowerConstrained)",
        "([NSProcessInfo processInfo].isLowPowerModeEnabled || [NSProcessInfo processInfo].thermalState >= NSProcessInfoThermalStateSerious)",
        "no-queries", "no-per-setter-os-queries")
    add("stale-old-precondition", "if (!isRestoring && (!isEnabled || !RTFCUEffectiveListedApps() ||\n        RTFCUShouldPreserveScrollTiming(animation)))",
        "if (!isRestoring && isEnabled && RTFCUEffectiveListedApps() &&\n        RTFCUShouldPreserveScrollTiming(animation))", "stale", "suppressed-repeat-keeps-new-native-duration")
    add("fair-wrongly-constrained", "thermal == NSProcessInfoThermalStateSerious ||",
        "thermal == NSProcessInfoThermalStateFair || thermal == NSProcessInfoThermalStateSerious ||",
        "startup-fair", "basic-duration-scaled")
    return out

def run_c(review, commands, report):
    compiler = shutil.which("cc") or shutil.which("clang")
    require(compiler, "a C11 compiler is required, even in --validate-only")
    header = POLICY.read_text()
    variants = [("current", header, None),
        ("timer-ignore-mode", replace_once(header, "enabled && zombieReap && !balancedPower", "enabled && zombieReap && (balancedPower || !balancedPower)"), "timer"),
        ("timer-ignore-optin", replace_once(header, "enabled && zombieReap && !balancedPower", "enabled && (zombieReap || !zombieReap) && !balancedPower"), "timer"),
        ("animation-ignore-state", replace_once(header, "desktopProcess && !constrained", "desktopProcess && (constrained || !constrained)"), "animation"),
        ("animation-allow-app", replace_once(header, "desktopProcess && !constrained", "(desktopProcess || !desktopProcess) && !constrained"), "animation")]
    report["c_results"] = []
    for name, text, assertion in variants:
        tree = review / "c" / name; tree.mkdir(parents=True, exist_ok=True)
        (tree / POLICY.name).write_text(text)
        exe = tree / "fixture"
        result = scroll.command([compiler, "-std=c11", "-Wall", "-Wextra", "-Werror", "-I", tree,
                                 TESTS / "test_balanced_power.c", "-o", exe], "c-compile-" + name, review, commands)
        require(result.returncode == 0, name + ": C COMPILE FAILED (not a kill)", result)
        result = scroll.command([exe], "c-run-" + name, review, commands)
        match = re.search(r"RT_BALANCED_C checks=(\d+) failures=(\d+)", result.stdout)
        require(match and int(match[1]) == 16, name + ": missing complete truth table", result)
        if assertion:
            require(result.returncode == 1 and int(match[2]) > 0 and "ASSERTION_FAILED " + assertion in result.stderr,
                    name + ": no targeted controlled C kill", result)
        else:
            require(result.returncode == 0 and int(match[2]) == 0, "production C truth table failed", result)
        report["c_results"].append({"name": name, "compiled": True, "executed": True,
                                    "checks": int(match[1]), "failures": int(match[2]), "negative": bool(assertion)})

def generate_fcu(review, name, source, header, logos, commands):
    old = scroll.FIXTURE
    try:
        scroll.FIXTURE = TESTS / "test_balanced_power.m"
        wrapper = scroll.generate_tree(review / "build", name, source,
            scroll.POLICY.read_text(), logos, review, commands)
    finally:
        scroll.FIXTURE = old
    (wrapper.parent / "src/BalancedPowerPolicy.h").write_text(header)
    return wrapper

def generate_timer(review, name, source, logos, commands, settings=None):
    tree = review / "build" / name
    tree.mkdir(parents=True, exist_ok=True)
    for filename in ("Settings.h", "BalancedPowerPolicy.h", "Animation.h"):
        shutil.copyfile(SRC / filename, tree / filename)
    (tree / "Settings.m").write_text((SRC / "Settings.m").read_text() if settings is None else settings)
    path = tree / "Tweak.x"; path.write_text(source)
    result = scroll.command(["perl", logos, "-c", "generator=internal", path], "logos-" + name, review, commands)
    require(result.returncode == 0 and "_logos_register_hook" in result.stdout,
            name + ": actual Logos generation failed", result)
    (tree / "Generated.m").write_text(result.stdout)
    wrapper = tree / "main.m"
    wrapper.write_text('#include "Settings.m"\n#include "Generated.m"\n#include ' + json.dumps(str(TESTS / "test_balanced_timer.m")) + '\n')
    return wrapper

def native_compile(wrapper, name, namespace, review, commands):
    xcrun = shutil.which("xcrun")
    require(xcrun, "native fixtures need Apple command line tools")
    compiler = subprocess.check_output([xcrun, "--find", "clang"], text=True).strip()
    sdk = subprocess.check_output([xcrun, "--sdk", "macosx", "--show-sdk-path"], text=True).strip()
    exe = wrapper.parent / "fixture"
    result = scroll.command([compiler, "-isysroot", sdk, "-fobjc-arc", "-fblocks", "-Wall", "-Wextra", "-Werror",
        "-Wno-unused-parameter", "-Wno-unused-function", "-Wno-unused-variable", "-Wno-deprecated-declarations",
        "-I", TESTS / "balanced_power_stubs", "-I", scroll.STUBS, "-include", namespace,
        "-framework", "Foundation", wrapper, "-o", exe], "compile-" + name, review, commands)
    require(result.returncode == 0, name + ": COMPILE FAILED (not a regression kill)", result)
    return exe

def execute(exe, name, case, assertion, timer, review, commands):
    result = scroll.command([exe] + ([] if timer else ["--case", case]), "run-" + name + "-" + case, review, commands)
    pattern = r"RT_BALANCED_TIMER checks=(\d+) failures=(\d+)" if timer else r"RT_BALANCED_RESULT cases=1 checks=(\d+) failures=(\d+)"
    match = re.search(pattern, result.stdout)
    require(match and "UNEXPECTED_EXCEPTION" not in result.stderr,
            name + ": no controlled result; crash/exception is not a kill", result)
    if assertion:
        marker = ("ASSERTION_FAILED timer=" if timer else f"ASSERTION_FAILED case={case} check=") + assertion + "\n"
        require(result.returncode == 1 and int(match[2]) > 0 and marker in result.stderr,
                name + ": missing targeted runtime kill " + assertion, result)
    else:
        expected = 95 if timer else EXPECTED_CHECKS[case]
        require(result.returncode == 0 and int(match[1]) == expected and int(match[2]) == 0,
                name + ": positive native assertions failed or count drifted", result)
    return {"name": name, "case": case, "checks": int(match[1]), "failures": int(match[2]),
            "compiled": True, "executed": True, "negative": bool(assertion)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--logos", type=Path)
    parser.add_argument("--review-dir", type=Path, default=Path(os.environ.get("RT_BALANCED_REVIEW_DIR", str(ROOT.parent / "test-review/balanced"))))
    args = parser.parse_args()
    review = args.review_dir.resolve(); review.mkdir(parents=True, exist_ok=True)
    report = {"passed": False, "native": False, "validation_only": args.validate_only,
              "positive_cases": len(CASES) + 1, "expected_positive_checks": sum(EXPECTED_CHECKS.values()) + 95,
              "expected_fcu_checks": EXPECTED_CHECKS, "expected_timer_checks": 95,
              "objc_compiled_variants": 0, "objc_executed_variants": 0, "commands": [],
              "limits": ["No real device, energy/FPS/thermal sensor or UIKit/CoreAnimation physics proof",
                         "Timer native fixture intercepts scheduling/reaping, never creates a real periodic task",
                         "Production FCU hooks are generated by actual Logos; no handwritten hook implementation"]}
    watched = [SRC / name for name in ("FakeClockUpCompatibility.x", "FakeClockUpScrollPolicy.h", "BalancedPowerPolicy.h", "Settings.h", "Settings.m", "Animation.h", "Tweak.x", "Refresh.x")]
    before = {p: p.read_bytes() for p in watched}
    try:
        require(args.validate_only or sys.platform == "darwin", "Native requires macOS Foundation; use --validate-only on Linux")
        # Preserve and validate EVERY old case/sentinel/mutant without pin changes.
        report["legacy_validation"] = scroll.validate()
        require(digest(SRC / "Refresh.x") == REFRESH_BASELINE_SHA,
                "Refresh.x must remain BYTE-IDENTICAL to f3f6eef: balanced mode must preserve forced high refresh")
        report["refresh_baseline_sha256"] = REFRESH_BASELINE_SHA
        source, header = (SRC / "FakeClockUpCompatibility.x").read_text(), POLICY.read_text()
        require("CFPreferencesSet" not in source and "writeToFile:" not in source, "FCU bridge must be read-only")
        fixture = (TESTS / "test_balanced_power.m").read_text()
        require("RTFCUShouldTimeScale(" not in fixture and "_logos_method" not in fixture,
                "fixture must invoke actual installed hooks, never copy them")
        variants = [("current", source, header, None, None), *controls(source, header)]
        for name, _, _, case, assertion in variants[1:]:
            require(case in CASES and assertion in fixture + (TESTS / "test_scroll_compatibility.m").read_text(), "invalid control " + name)
        run_c(review, report["commands"], report)
        logos = scroll.logos_path(args.logos)
        require(logos or (args.validate_only and args.logos is None), "actual Logos unavailable; set --logos or THEOS")
        report["logos"] = str(logos) if logos else None
        report["native_results"], report["generated_variants"] = [], []
        if logos:
            for name, text, policy, case, assertion in variants:
                wrapper = generate_fcu(review, name, text, policy, logos, report["commands"])
                report["generated_variants"].append(name)
                if args.validate_only: continue
                exe = native_compile(wrapper, name, TESTS / "balanced_power_stubs/namespace.h", review, report["commands"])
                report["objc_compiled_variants"] += 1
                for selected in ([case] if case else CASES):
                    report["native_results"].append(execute(exe, name, selected, assertion, False, review, report["commands"]))
                report["objc_executed_variants"] += 1
            timer = (SRC / "Tweak.x").read_text()
            expression = re.search(r"RTBalancedShouldRunZombieTimer\(.*?\)", timer, re.S)
            # Balanced helper arguments contain atomic_load parentheses: use full assignment boundary.
            assignment = re.search(r"BOOL enabled = (RTBalancedShouldRunZombieTimer\(.*?);", timer, re.S)
            require(assignment, "actual Tweak timer must call shared predicate")
            call = assignment.group(1)
            settings = (SRC / "Settings.m").read_text()
            timer_variants = [("timer-current", timer, settings, None),
                ("timer-ignore-balanced", replace_once(timer, call, "atomic_load(&RTEnabled) && atomic_load(&RTZombieReap)"), settings, "actual-source-admission"),
                ("timer-ignore-desktop", replace_once(timer, "if (!RTSpringBoard) return;", "if (NO) return;"), settings, "actual-source-admission"),
                ("timer-missing-cancel", replace_once(timer, "dispatch_source_cancel(RTZombieTimer);", "(void)RTZombieTimer;"), settings, "balanced-toggle-cancels-existing-timer"),
                ("timer-settings-default-off", timer, replace_once(settings, 'RTRead(@"BalancedPower", YES)', 'RTRead(@"BalancedPower", NO)'), "actual-settings-defaults-balanced-on"),
                ("timer-settings-ignore-provider", timer, replace_once(settings, 'RTRead(@"BalancedPower", YES)', 'YES'), "actual-settings-explicit-off-restores-legacy"),
                ("timer-settings-migrate-optin", timer, settings.replace('atomic_store(&RTBalancedPower, RTRead(@"BalancedPower", YES));', 'atomic_store(&RTBalancedPower, RTRead(@"BalancedPower", YES));\n    if (atomic_load(&RTBalancedPower)) CFPreferencesSetAppValue(CFSTR("ZombieReap"), kCFBooleanFalse, CFSTR("com.12233sjjs.relaxtune"));'), "preferences-never-written")]
            for name, text, settings_text, assertion in timer_variants:
                wrapper = generate_timer(review, name, text, logos, report["commands"], settings_text)
                report["generated_variants"].append(name)
                if args.validate_only: continue
                exe = native_compile(wrapper, name, TESTS / "balanced_power_stubs/timer_namespace.h", review, report["commands"])
                report["objc_compiled_variants"] += 1
                report["native_results"].append(execute(exe, name, "timer", assertion, True, review, report["commands"]))
                report["objc_executed_variants"] += 1
        if args.validate_only:
            report["portable_passed"] = True
            report["portable_generation_passed"] = bool(logos)
            print(f"PASS portable ONLY: C=16 checks + 4 compile-success kills; Logos={len(report['generated_variants'])}; Objective-C/native NOT run")
        else:
            report.update(passed=True, native=True)
            print(f"PASS native actual-source balanced FCU/timer: variants={report['objc_executed_variants']}; "
                  f"cases={len(CASES) + 1}; compile-success negatives={len(variants) - 1 + len(timer_variants) - 1}; "
                  f"positive assertions={sum(EXPECTED_CHECKS.values()) + 95}; C truth tables=16")
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError, AttributeError) as error:
        report["error"] = str(error)
        print("FAIL balanced fixture: " + str(error), file=sys.stderr)
        return 1
    finally:
        changed = [str(p.relative_to(ROOT)) for p, text in before.items() if p.read_bytes() != text]
        report["production_inputs_unchanged"] = not changed
        if changed: report.update(passed=False, changed_inputs=changed)
        report["source_sha256"] = {str(p.relative_to(ROOT)): digest(p) for p in watched}
        (review / ("local-validation.json" if args.validate_only else "native-results.json")).write_text(json.dumps(report, indent=2) + "\n")
        if changed:
            print("FAIL production inputs changed during verification: " + ", ".join(changed), file=sys.stderr)
            return 1

if __name__ == "__main__":
    raise SystemExit(main())
