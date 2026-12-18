#!/usr/bin/env python3
"""RelaxTune .17 manual normal/saving production-source regression.
Native: macOS Foundation + real Logos. Portable --validate-only executes the
actual C predicates and mutations plus Logos generation, NOT Objective-C/native.
BalancedPower is retained as storage: false=normal (default), true=saving.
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
REFRESH_REMOVAL_SYMBOLS = ("RTHighRefresh", "RTRefreshRateDidChange")
CASES = ("startup-app", "startup-desktop", "startup-widget", "startup-lpm", "startup-serious",
         "startup-critical", "startup-fair", "startup-saved-true", "startup-saved-false", "startup-invalid",
         "matrix", "notifications", "preferences", "no-queries", "stale", "snapshot", "smart-fair")
EXPECTED_CHECKS = {**{case: 29 for case in CASES[:10]}, "matrix": 15368, "smart-fair": 213,
                   "notifications": 254, "preferences": 504, "no-queries": 690, "stale": 108, "snapshot": 13}
TIMER_CHECKS = 138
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
    add("spring-tls-not-cleared", "\n    @finally { RTFCUSpringForward = previous; }", "\n    @finally { (void)previous; }", "snapshot", "exception-clears-spring-forward")
    add("spring-tls-any-object", "RTFCUSpringForward == (__bridge const void *)self", "RTFCUSpringForward != NULL", "snapshot", "reentrant-unrelated-animation")
    # A saving-policy mutant must ignore both early admission and the final check.
    mutant = replace_once(source, " && !config.saving;", ";")
    mutant = replace_once(mutant, "config.saving, isSpringBoard,", "false, isSpringBoard,")
    out.append(("ignore-saving", mutant, header, "startup-saved-true", "basic-duration-native"))
    add("ignore-thermal", "atomic_load(&RTFCUPowerConstrained)", "false", "startup-serious", "basic-duration-native")
    predicate = "return !balancedPower && desktopProcess && !constrained;"
    add("restore-16-policy", predicate, "return !balancedPower || (desktopProcess && !constrained);",
        "matrix", "basic-duration-native", True)
    add("accelerate-apps", predicate, "return !balancedPower && !constrained;",
        "matrix", "basic-duration-native", True)
    add("suppress-all-desktop", predicate, "return false;", "startup-desktop", "basic-duration-scaled", True)
    add("missing-thermal-observation", "addObserverForName:NSProcessInfoThermalStateDidChangeNotification",
        'addObserverForName:@"RTMutantMissingThermal"', "notifications", "thermal-notification-refreshes-cache")
    add("restore-power-observation", "    RTFCUThermalObserver = [center",
        "    [center addObserverForName:NSProcessInfoPowerStateDidChangeNotification object:nil queue:nil usingBlock:^(NSNotification *note) { RTFCURefreshPowerState(); }];\n    RTFCUThermalObserver = [center",
        "notifications", "never-observes-lpm")
    add("restore-lpm-read", "BOOL constrained = thermal == NSProcessInfoThermalStateSerious ||",
        "BOOL constrained = process.isLowPowerModeEnabled || thermal == NSProcessInfoThermalStateSerious ||",
        "startup-lpm", "no-startup-lpm-read")
    add("missing-initial-state", "    RTFCURefreshPowerState();\n}", "    (void)0;\n}",
        "startup-desktop", "thermal-read-before-registration-and-snapshot-after")
    add("missing-thermal-preread", "    (void)[NSProcessInfo processInfo].thermalState;\n", "",
        "startup-desktop", "thermal-read-before-registration-and-snapshot-after")
    add("missing-balanced-preference-observer", 'settingsChanged, CFSTR("com.12233sjjs.relaxtune.power")',
        'settingsChanged, CFSTR("RTMutantMissingMode")', "preferences", "saved-bool-or-segment-number-keeps-meaning")
    provider = "numeric && !next.smart && [balanced boolValue]"
    add("ignore-saved-true", provider, "NO", "startup-saved-true", "missing-invalid-default-normal-and-saved-bool-preserved")
    add("invert-old-bool", provider, "numeric && !next.smart && ![balanced boolValue]",
        "preferences", "saved-bool-or-segment-number-keeps-meaning")
    add("fcu-default-saving", provider, "!numeric || (!next.smart && [balanced boolValue])",
        "startup-desktop", "missing-invalid-default-normal-and-saved-bool-preserved")
    add("fcu-static-saving", "static _Atomic(RTFCUConfig) RTFCUSettings;",
        "static _Atomic(RTFCUConfig) RTFCUSettings = (RTFCUConfig){.saving = true};", "startup-desktop", "normal-static-default")
    add("query-os-in-setters", "atomic_load(&RTFCUPowerConstrained)",
        "([NSProcessInfo processInfo].thermalState >= NSProcessInfoThermalStateSerious)",
        "no-queries", "no-per-setter-os-queries")
    add("stale-old-precondition", "if (!isRestoring) {",
        "if (!isRestoring && RTFCUShouldPreserveScrollTiming(animation)) {", "stale", "suppressed-repeat-keeps-new-native-duration")
    add("fair-wrongly-constrained", "thermal == NSProcessInfoThermalStateSerious ||",
        "thermal == NSProcessInfoThermalStateFair || thermal == NSProcessInfoThermalStateSerious ||",
        "startup-fair", "basic-duration-scaled")
    add("smart-truncate-fraction", "[balanced isEqualToNumber:@2]", "[balanced integerValue] == 2",
        "preferences", "saved-bool-or-segment-number-keeps-meaning")
    add("smart-ignore-fair", "thermal != RTFCUNominal", "thermal == RTFCUConstrained",
        "smart-fair", "smart-fair-dormant")
    add("smart-never-recover", "thermal != RTFCUNominal", "true",
        "smart-fair", "smart-recovery-installs")
    add("ignore-critical", "thermal == NSProcessInfoThermalStateCritical", "NO",
        "startup-critical", "basic-duration-native")
    add("migrate-fcu-preferences", "    NSDictionary *dict = [NSDictionary dictionaryWithContentsOfFile:PREF_PATH];",
        '    CFPreferencesSetAppValue(CFSTR("duration"), (__bridge CFPropertyListRef)@1, CFSTR("jp.novi.fakeclockup"));\n    NSDictionary *dict = [NSDictionary dictionaryWithContentsOfFile:PREF_PATH];',
        "preferences", "fcu-never-writes-preferences")
    add("ignore-original-enabled", 'isEnabled = (BOOL)[dict[@"isEnabled"] ?: @YES boolValue];',
        "isEnabled = YES;", "matrix", "basic-duration-native")
    add("ignore-original-disableSB", 'disableSB = (BOOL)[dict[@"disableSB"] ?: @NO boolValue];',
        "disableSB = NO;", "matrix", "basic-duration-native")
    add("overwrite-original-duration", "durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;",
        "durationMulti = 0.4;", "preferences", "effective-duration-lower-bound")
    # This mutation bypasses the saved-duration validation AND the runtime
    # floor, so the native 0.25 preference must fail at effective duration.
    name, mutated, policy, case, assertion = out[-1]
    out[-1] = (name, replace_once(mutated, "durationMulti = RTFCUTransitionMultiplier(durationMulti);",
                                  "(void)durationMulti;"), policy, case, assertion)
    add("skip-transition-floor", "durationMulti = RTFCUTransitionMultiplier(durationMulti);",
        "durationMulti = MAX(durationMulti, 0.4f);", "preferences", "effective-duration-lower-bound")
    return out

def run_c(review, commands, report):
    compiler = shutil.which("cc") or shutil.which("clang")
    require(compiler, "a C11 compiler is required, even in --validate-only")
    header = POLICY.read_text()
    variants = [("current", header, None),
        ("timer-ignore-mode", replace_once(header, "enabled && zombieReap && !balancedPower", "enabled && zombieReap && (balancedPower || !balancedPower)"), "timer"),
        ("timer-ignore-optin", replace_once(header, "enabled && zombieReap && !balancedPower", "enabled && (zombieReap || !zombieReap) && !balancedPower"), "timer"),
        ("animation-ignore-state", replace_once(header, "desktopProcess && !constrained", "desktopProcess && (constrained || !constrained)"), "animation"),
        ("animation-allow-app", replace_once(header, "desktopProcess && !constrained", "(desktopProcess || !desktopProcess) && !constrained"), "animation"),
        ("timer-ignore-enabled", replace_once(header, "enabled && zombieReap && !balancedPower", "(enabled || !enabled) && zombieReap && !balancedPower"), "timer"),
        ("animation-ignore-saving", replace_once(header, "return !balancedPower && desktopProcess && !constrained;", "return (balancedPower || !balancedPower) && desktopProcess && !constrained;"), "animation"),
        ("animation-restore-16", replace_once(header, "return !balancedPower && desktopProcess && !constrained;", "return !balancedPower || (desktopProcess && !constrained);"), "animation")]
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
    # Controls use semantic names, not a mutation- prefix; follow the actual source.
    if re.search(r'^\s*#\s*(?:import|include)\s+"FCUTransitionPolicy\.h"', source, re.M):
        shutil.copyfile(SRC / "FCUTransitionPolicy.h", wrapper.parent / "src/FCUTransitionPolicy.h")
    return wrapper

def generate_timer(review, name, source, logos, commands, settings=None):
    tree = review / "build" / name
    tree.mkdir(parents=True, exist_ok=True)
    for filename in ("Settings.h", "BalancedPowerPolicy.h", "Animation.h"):
        shutil.copyfile(SRC / filename, tree / filename)
    (tree / "Settings.m").write_text((SRC / "Settings.m").read_text() if settings is None else settings)
    path = tree / "Tweak.x"; path.write_text(source)
    result = scroll.command(["perl", logos, "-c", "generator=internal", path], "logos-" + name, review, commands)
    # After the .36 split the desktop library has no %hook of its own, so a
    # hook-free source is a valid generation input; require the registration
    # symbol only when the source actually declares a hook.
    require(result.returncode == 0 and
            ("_logos_register_hook" in result.stdout or "%hook" not in source),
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
    expected = TIMER_CHECKS if timer else EXPECTED_CHECKS[case]
    require(match and int(match[1]) == expected and "UNEXPECTED_EXCEPTION" not in result.stderr,
            name + ": incomplete result; crash/exception/count drift is not a kill", result)
    if assertion:
        marker = ("ASSERTION_FAILED timer=" if timer else f"ASSERTION_FAILED case={case} check=") + assertion + "\n"
        require(result.returncode == 1 and int(match[2]) > 0 and marker in result.stderr,
                name + ": missing targeted runtime kill " + assertion, result)
    else:
        require(result.returncode == 0 and int(match[1]) == expected and int(match[2]) == 0,
                name + ": positive native assertions failed or count drifted", result)
    return {"name": name, "case": case, "checks": int(match[1]), "failures": int(match[2]),
            "compiled": True, "executed": True, "negative": bool(assertion), "expected_assertion": assertion}

def run_preferences_getter(review, report):
    """Compile verbatim current source slices, never a handwritten getter model."""
    path = ROOT / "prefs/RootController.m"
    source = path.read_text()
    patterns = (
        r"static CFStringRef const RTDomain = .*?;",
        r"static id RTReadPreference\(.*?\n}",
        r"static void RTWritePreference\(.*?\n}",
        r"- \(id\)readPreferenceValue:\(PSSpecifier \*\)specifier \{.*?\n}",
        r"- \(void\)setPreferenceValue:\(id\)value specifier:\(PSSpecifier \*\)specifier \{.*?\n}")
    blocks = []
    for pattern in patterns:
        found = re.findall(pattern, source, re.S)
        require(len(found) == 1, "production preference source extraction must match once: " + pattern)
        blocks.append(found[0])
    getter = blocks[3]
    require('isKindOfClass:NSNumber.class' in getter, "actual getter must normalize the retained mode key")
    variants = [("preferences-current", getter, None),
        ("preferences-skip-normalization", '- (id)readPreferenceValue:(PSSpecifier *)specifier {\n    return RTReadPreference([specifier propertyForKey:@"key"]) ?: [specifier propertyForKey:@"default"];\n}', "mode-getter-normalizes-to-bool"),
        ("preferences-invalid-default-saving", replace_once(getter, "[value boolValue] : NO", "[value boolValue] : YES"), "mode-getter-normalizes-to-bool"),
        ("preferences-getter-writes", replace_once(getter, 'id value = RTReadPreference(key);', 'id value = RTReadPreference(key);\n    RTWritePreference(@"UnexpectedMigration", @YES);'), "getter-never-writes-or-notifies")]
    report["preference_source_binding"] = {
        "source": str(path.relative_to(ROOT)), "source_sha256": digest(path),
        "extracted_sha256": hashlib.sha256("\n".join(blocks).encode()).hexdigest(),
        "scope": "verbatim RTDomain, RTReadPreference, RTWritePreference, getter and setter; Foundation + isolated PSSpecifier"}
    report["preference_variants"] = []
    for name, method, assertion in variants:
        tree = review / "build" / name; tree.mkdir(parents=True, exist_ok=True)
        wrapper = tree / "main.m"
        wrapper.write_text("\n".join(blocks[:3]) + "\n@implementation RTRootController\n" + method + "\n" + blocks[4] + "\n@end\n#include " + json.dumps(str(TESTS / "test_manual_modes_preferences.m")) + "\n")
        item = {"name": name, "expected_assertion": assertion, "compiled": False, "executed": False,
                "wrapper_sha256": digest(wrapper), "expected_checks": 95}
        report["preference_variants"].append(item)
        if report["validation_only"]: continue
        exe = native_compile(wrapper, name, TESTS / "manual_modes_preferences_namespace.h", review, report["commands"])
        report["objc_compiled_variants"] += 1; item["compiled"] = True
        result = scroll.command([exe], "run-" + name, review, report["commands"])
        match = re.search(r"RT_MODE_PREFERENCES checks=(\d+) failures=(\d+)", result.stdout)
        require(match and int(match[1]) == 95, name + ": missing complete native preference assertions", result)
        if assertion:
            require(result.returncode == 1 and int(match[2]) > 0 and "ASSERTION_FAILED preferences=" + assertion + "\n" in result.stderr,
                    name + ": missing targeted compile-success runtime kill", result)
        else:
            require(result.returncode == 0 and int(match[2]) == 0, name + ": native getter/setter regression", result)
        item.update(executed=True, checks=int(match[1]), failures=int(match[2]))
        report["objc_executed_variants"] += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--logos", type=Path)
    parser.add_argument("--review-dir", type=Path, default=Path(os.environ.get("RT_BALANCED_REVIEW_DIR", str(ROOT.parent / "test-review/balanced"))))
    args = parser.parse_args()
    review = args.review_dir.resolve(); review.mkdir(parents=True, exist_ok=True)
    report = {"suite": "RelaxTune .17 manual normal/saving", "storage": "BalancedPower false=normal (default), true=saving",
              "passed": False, "native": False, "validation_only": args.validate_only,
              "positive_cases": len(CASES) + 2, "expected_positive_checks": sum(EXPECTED_CHECKS.values()) + TIMER_CHECKS + 95,
              "expected_fcu_checks": EXPECTED_CHECKS, "expected_timer_checks": TIMER_CHECKS,
              "objc_compiled_variants": 0, "objc_executed_variants": 0, "commands": [],
              "limits": ["No real device, energy/FPS/thermal sensor or UIKit/CoreAnimation physics proof",
                         "Timer native fixture intercepts scheduling/reaping, never creates a real periodic task",
                         "Production FCU hooks are generated by actual Logos; no handwritten hook implementation",
                         "Preference native fixture compiles verbatim provider/getter/setter slices; not the entire Preferences UI"]}
    watched = [SRC / name for name in ("FakeClockUpCompatibility.x", "FakeClockUpScrollPolicy.h", "BalancedPowerPolicy.h", "Settings.h", "Settings.m", "Animation.h", "Tweak.x")]
    watched += [ROOT / "prefs/RootController.m", ROOT / "prefs/Resources/Root.plist"]
    before = {p: p.read_bytes() for p in watched}
    try:
        require(args.validate_only or sys.platform == "darwin", "Native requires macOS Foundation; use --validate-only on Linux")
        # Preserve and validate EVERY old case/sentinel/mutant without pin changes.
        report["legacy_validation"] = scroll.validate()
        high_refresh_inputs = {"Refresh.x": (SRC / "Refresh.x").exists()}
        for name in ("Settings.h", "Settings.m", "Tweak.x"):
            source_text = (SRC / name).read_text()
            high_refresh_inputs[name] = {symbol: symbol in source_text for symbol in REFRESH_REMOVAL_SYMBOLS}
        require(not high_refresh_inputs["Refresh.x"] and
                not any(any(present for present in symbols.values()) for name, symbols in high_refresh_inputs.items() if name != "Refresh.x"),
                "removed high-refresh runtime source or API reappeared")
        report["high_refresh_removal_source_assertions"] = high_refresh_inputs
        source, header = (SRC / "FakeClockUpCompatibility.x").read_text(), POLICY.read_text()
        require("CFPreferencesSet" not in source and "writeToFile:" not in source, "FCU bridge must be read-only")
        fixture = (TESTS / "test_balanced_power.m").read_text()
        require("RTFCUShouldTimeScale(" not in fixture and "_logos_method" not in fixture,
                "fixture must invoke actual installed hooks, never copy them")
        variants = [("current", source, header, None, None), *controls(source, header)]
        for name, _, _, case, assertion in variants[1:]:
            require(case in CASES and assertion in fixture + (TESTS / "test_scroll_compatibility.m").read_text(), "invalid control " + name)
        report["mutation_manifest"] = [{"name": name, "case": case, "expected_assertion": assertion}
            for name, _, _, case, assertion in variants[1:]]
        run_c(review, report["commands"], report)
        run_preferences_getter(review, report)
        logos = scroll.logos_path(args.logos)
        require(logos, "actual Logos unavailable; set --logos or THEOS (also required in --validate-only)")
        report["logos"] = str(logos) if logos else None
        report["native_results"], report["generated_variants"] = [], []
        if logos:
            for name, text, policy, case, assertion in variants:
                wrapper = generate_fcu(review, name, text, policy, logos, report["commands"])
                report["generated_variants"].append(name)
                if args.validate_only: continue
                exe = native_compile(wrapper, name, TESTS / "manual_modes_namespace.h", review, report["commands"])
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
                ("timer-ignore-balanced", replace_once(timer, call, "atomic_load(&RTEnabled) && atomic_load(&RTZombieReap)"), settings, "actual-timer-state"),
                ("timer-ignore-desktop", replace_once(timer, "if (!RTSpringBoard) return;", "if (NO) return;"), settings, "actual-source-admission"),
                ("timer-missing-cancel", replace_once(timer, "dispatch_source_cancel(RTZombieTimer);", "(void)RTZombieTimer;"), settings, "balanced-toggle-cancels-existing-timer"),
                ("timer-settings-default-saving", timer, replace_once(settings, 'RTRead(@"BalancedPower", NO)', 'RTRead(@"BalancedPower", YES)'), "actual-settings-defaults-normal"),
                ("timer-settings-static-saving", timer, replace_once(settings, 'atomic_bool RTBalancedPower = false;', 'atomic_bool RTBalancedPower = true;'), "actual-settings-static-normal-default"),
                ("timer-settings-ignore-provider", timer, replace_once(settings, 'RTRead(@"BalancedPower", NO)', 'NO'), "actual-settings-saved-values-and-fallback"),
                ("timer-settings-migrate-optin", timer, replace_once(settings, 'atomic_store(&RTBalancedPower, mode == 1);', 'atomic_store(&RTBalancedPower, mode == 1);\n    if (atomic_load(&RTBalancedPower)) CFPreferencesSetAppValue(CFSTR("ZombieReap"), kCFBooleanFalse, CFSTR("com.12233sjjs.relaxtune"));'), "preferences-never-written"),
                ("timer-settings-callback-missing-update", replace_once(timer, "if (RTSpringBoard && (flags & (RTReloadFull | RTReloadEnabled | RTReloadDesktop | RTReloadPower)))\n        RTUpdateZombieReaping();", "if (NO) (void)RTZombieTimer;"), settings, "actual-settings-callback-restores-timer"),
                ("timer-ignore-optin", replace_once(timer, call, "atomic_load(&RTEnabled) && !atomic_load(&RTBalancedPower)"), settings, "actual-source-admission"),
                ("timer-ignore-enabled", replace_once(timer, call, "atomic_load(&RTZombieReap) && !atomic_load(&RTBalancedPower)"), settings, "actual-source-admission")]
            report["timer_mutation_manifest"] = [{"name": name, "expected_assertion": assertion}
                for name, _, _, assertion in timer_variants[1:]]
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
            print(f"PASS .17 portable ONLY: C=16 checks + {len(report['c_results']) - 1} compile-success kills; "
                  f"Logos={len(report['generated_variants'])}; getter source variants={len(report['preference_variants'])}; Objective-C/native NOT run")
        else:
            report.update(passed=True, native=True)
            print(f"PASS native .17 actual-source manual modes FCU/timer/preferences: variants={report['objc_executed_variants']}; "
                  f"cases={report['positive_cases']}; compile-success negatives={len(variants) - 1 + len(timer_variants) - 1 + len(report['preference_variants']) - 1}; "
                  f"positive assertions={report['expected_positive_checks']}; C truth tables=16")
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
        fixture_names = ("test_balanced_power.py", "test_balanced_power.m", "test_balanced_power.c", "test_balanced_timer.m",
            "test_preferences.py", "test_app_policy.m", "test_manual_modes_preferences.m", "manual_modes_namespace.h",
            "manual_modes_preferences_namespace.h", "test_scroll_compatibility.py", "test_scroll_compatibility.m",
            "balanced_power_stubs/namespace.h", "balanced_power_stubs/timer_namespace.h", "scroll_compatibility_stubs/namespace.h")
        report["fixture_sha256"] = {"tests/" + name: digest(TESTS / name) for name in fixture_names}
        (review / ("local-validation.json" if args.validate_only else "native-results.json")).write_text(json.dumps(report, indent=2) + "\n")
        if changed:
            print("FAIL production inputs changed during verification: " + ", ".join(changed), file=sys.stderr)
            return 1

if __name__ == "__main__":
    raise SystemExit(main())
