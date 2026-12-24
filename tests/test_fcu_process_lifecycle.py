#!/usr/bin/env python3
"""Actual FCU process lifecycle: Logos + Foundation (macOS only).
Linux --validate-only validates sources/manifests and generates ALL real Logos
variants; it does not compile Objective-C or claim native runtime mutant kills.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
SOURCE = ROOT / "src/FakeClockUpCompatibility.x"
FIXTURE = TESTS / "test_fcu_process_lifecycle.m"
BASELINE = TESTS / "fcu_process_baseline.x"
BASELINE_COMMIT = "8e1c6f05d108497f946fa7aff0090c9fbc613116"
BASELINE_SHA = "141b431aedbbdae208a27a9c8b970eef90ac42bf7d50923646067df28311e212"
CHECKS = 529  # 6 startup + 13 states * 40 + 2 immutability + 1 saved duration
MALFORMED_EXTRA_CHECKS = 6
spec = importlib.util.spec_from_file_location("lifecycle_balanced", TESTS / "test_balanced_power.py")
balanced = importlib.util.module_from_spec(spec)
spec.loader.exec_module(balanced)
scroll = balanced.scroll
require, replace_once = scroll.require, scroll.replace_once


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identities():
    # Independent expected input/output table. Never call/reimplement the policy.
    sb, widget, app = "com.apple.springboard", "com.apple.chrono.WidgetRenderer", "org.fixture"
    def row(name, bundle, admitted=False, *, path="/Fixture.app", executable="/Fixture.app/fixture",
            host=None, resolved="DEFAULT", host_path=None):
        return dict(identity=name, bundle=bundle, admitted=admitted, path=path, executable=executable,
                    host=host, resolved=bundle if resolved == "DEFAULT" else resolved,
                    resolvedHostPath=host_path)
    ext = dict(path="/Host.app/PlugIns/Fixture.appex", executable="/Host.app/PlugIns/Fixture.appex/fixture",
               host_path="/Host.app")
    return [row("app", app), row("springboard", sb, True), row("widget", widget, True),
            row("widget-suffix", widget + ".extension", True),
            row("widget-prefix-without-dot", widget + "Other", True),
            row("springboard-suffix", sb + ".helper"), row("springboard-case", "com.apple.SpringBoard"),
            row("widget-misleading-prefix", "org." + widget), row("widget-near-prefix", widget[:-1]),
            row("nil-id", None), row("empty-id", ""),
            row("app-misleading-executable", app, executable="/SpringBoard.app/com.apple.springboard"),
            row("extension", "org.fixture.ext", host=app, resolved=app, **ext),
            row("extension-sb-host", "org.fixture.ext", True, host=sb, resolved=sb, **ext),
            row("extension-widget-host", "org.fixture.ext", True, host=widget + ".host", resolved=widget + ".host", **ext),
            row("extension-misleading-sb-id", sb, host=app, resolved=app, **ext),
            row("extension-misleading-widget-id", widget, host=app, resolved=app, **ext),
            row("extension-widget-fallback", widget, True, resolved=widget, **ext),
            row("extension-app-fallback", "org.fixture.ext", resolved="org.fixture.ext", **ext),
            row("extension-empty-host", widget, host="", resolved="", **ext),
            row("standalone-appex", "org.fixture.ext", path="/Fixture.appex", executable="/Fixture.appex/fixture",
                resolved="org.fixture.ext", host_path="/"),
            row("standalone-widget-appex", widget, True, path="/Fixture.appex", executable="/Fixture.appex/fixture",
                resolved=widget, host_path="/"),
            row("non-ui-desktop-id", sb, executable="/usr/libexec/WidgetWorker", resolved=None),
            row("non-ui-widget-id", widget, executable="/usr/libexec/WidgetWorker", resolved=None),
            row("path-app-without-slash", sb, executable="/Fixture.app", resolved=None),
            row("path-upper-case", sb, executable="/Fixture.APP/fixture", resolved=None)]


def cases():
    output = []
    for identity in identities():
        selections = ((True, True), (True, False), (False, True), (False, False)) if identity["identity"] in ("app", "extension") else ((True, True),)
        for saving in (False, True):
            for whitelist, member in selections:
                name = f"{identity['identity']}-{'saving' if saving else 'normal'}-w{int(whitelist)}m{int(member)}"
                output.append(dict(identity, name=name, saving=saving, whitelist=whitelist, member=member))
    disabled = dict(identities()[1])
    disabled.update(identity="springboard-disabled-startup", name="springboard-disabled-startup",
                    saving=False, whitelist=True, member=True, enabled=False)
    output.append(disabled)
    malformed = dict(identities()[1])
    malformed.update(identity="malformed-preferences", name="malformed-preferences",
                     saving=False, whitelist=True, member=True, enabled=True, malformed=True)
    output.append(malformed)
    return output


def controls(source):
    app = "app-normal-w1m1"
    out = []
    def add(name, old, new, case, assertion):
        out.append((name, replace_once(source, old, new), case, assertion))
    add("omit-admission", "        if (!isSpringBoard) return;\n", "", app, "exact-darwin-observer-count")
    add("disabled-startup-unconditional-hooks", "if (!RTFCUConfigWantsTiming(config) || !RTFCUEffectiveListedApps(config)) return;", "if (false) return;",
        "springboard-disabled-startup", "exact-installed-hook-count")
    add("skip-all-desktop", "        if (!isSpringBoard) return;", "        return;",
        "springboard-normal-w1m1", "exact-installed-hook-count")
    add("reject-widget", '[bundleID hasPrefix:@"com.apple.chrono.WidgetRenderer"]', 'NO',
        "widget-suffix-normal-w1m1", "exact-existing-process-classification")
    add("widget-exact-instead-of-prefix", '[bundleID hasPrefix:@"com.apple.chrono.WidgetRenderer"]',
        '[bundleID isEqualToString:@"com.apple.chrono.WidgetRenderer"]',
        "widget-prefix-without-dot-normal-w1m1", "exact-existing-process-classification")
    add("springboard-prefix", '[bundleID isEqualToString:@"com.apple.springboard"]',
        '[bundleID hasPrefix:@"com.apple.springboard"]',
        "springboard-suffix-normal-w1m1", "exact-installed-hook-count")
    add("ignore-host-bundle", "bundleID = hostBundleID();", "bundleID = [NSBundle mainBundle].bundleIdentifier;",
        "extension-misleading-widget-id-normal-w1m1", "host-bundle-resolution-preserved")
    add("remove-extension-fallback", "[NSBundle bundleWithPath:appPath].bundleIdentifier ?: bundle.bundleIdentifier",
        "[NSBundle bundleWithPath:appPath].bundleIdentifier", "extension-widget-fallback-normal-w1m1",
        "host-bundle-resolution-preserved")
    # Preserve the fixture's automatic /fixture skip: the targeted non-UI case
    # still weakens real production admission and is killed at runtime, not load.
    add("admit-non-ui-worker", "if (!isUIAppProcess()) return;",
        'if (!isUIAppProcess() && ![[NSProcessInfo processInfo].arguments.firstObject isEqualToString:@"/usr/libexec/WidgetWorker"]) return;',
        "non-ui-desktop-id-normal-w1m1", "exact-installed-hook-count")
    add("drop-appex-path", '[path containsString:@".app/"] || [path containsString:@".appex/"]',
        '[path containsString:@".app/"]', "standalone-widget-appex-normal-w1m1", "exact-installed-hook-count")
    add("thermal-before-admission", "        if (!isSpringBoard) return;",
        "        if (!isSpringBoard) { RTFCUStartPowerObservation(); return; }", app, "exact-thermal-read-count")
    add("preferences-before-admission", "        if (!isSpringBoard) return;",
        "        if (!isSpringBoard) { settingsChanged(NULL, NULL, NULL, NULL, NULL); return; }", app,
        "exact-preferences-value-read-count")
    add("omit-fcu-observer", "settingsChanged, CFSTR(Notify_Preferences)", 'settingsChanged, CFSTR("RTMutantMissingFCUNotification")',
        "springboard-saving-w1m1", "original-darwin-notification-names")
    add("omit-thermal-observer", "addObserverForName:NSProcessInfoThermalStateDidChangeNotification",
        'addObserverForName:@"RTMutantMissingThermal"', "widget-normal-w1m1", "only-admitted-observes-thermal")
    add("read-lpm", "BOOL constrained = thermal == NSProcessInfoThermalStateSerious ||",
        "BOOL constrained = process.isLowPowerModeEnabled || thermal == NSProcessInfoThermalStateSerious ||",
        "springboard-normal-w1m1", "no-lpm-reads-or-observers")
    # A saving-policy mutant must ignore both early admission and the final check.
    mutant = replace_once(source, " && !config.saving;", ";")
    mutant = replace_once(mutant, "config.saving, isSpringBoard,", "false, isSpringBoard,")
    out.append(("ignore-saving", mutant, "springboard-saving-w1m1", "basic-duration-native"))
    add("read-file-on-mode", "if (!modeOnly) RTFCULoadEngine", "if (modeOnly || !modeOnly) RTFCULoadEngine",
        "springboard-normal-w1m1", "exact-fcu-plist-read-count")
    add("read-mode-on-file", "if (!engineOnly) {", "if (engineOnly || !engineOnly) {",
        "springboard-normal-w1m1", "exact-preferences-value-read-count")
    return out


def generate(review, name, source, logos, commands):
    old = scroll.FIXTURE
    try:
        scroll.FIXTURE = FIXTURE
        return scroll.generate_tree(review / "build", name, source, scroll.POLICY.read_text(), logos, review, commands)
    finally:
        scroll.FIXTURE = old


def execute(exe, name, case, assertion, review, commands):
    result = scroll.command([exe, "--case", json.dumps(case, separators=(",", ":"))],
                            "run-" + name + "-" + case["name"], review, commands)
    match = re.search(r"RT_FCU_LIFECYCLE cases=1 checks=(\d+) failures=(\d+)", result.stdout)
    expected_checks = CHECKS + (MALFORMED_EXTRA_CHECKS if case.get("malformed") else 0)
    require(match and int(match[1]) == expected_checks and "UNEXPECTED_EXCEPTION" not in result.stderr,
            name + ": incomplete assertion manifest; crash/exception is NOT a kill", result)
    if assertion:
        marker = f"ASSERTION_FAILED case={case['name']} check={assertion}\n"
        require(result.returncode == 1 and int(match[2]) > 0 and marker in result.stderr,
                name + ": must compile then fail EXACT runtime assertion " + assertion, result)
    else:
        require(result.returncode == 0 and int(match[2]) == 0, name + ": native assertions failed", result)
    return dict(name=name, case=case["name"], compiled=True, executed=True, checks=int(match[1]),
                failures=int(match[2]), negative=bool(assertion), expected_assertion=assertion,
                returncode=result.returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--logos", type=Path)
    parser.add_argument("--review-dir", type=Path, default=Path(os.environ.get(
        "RT_FCU_PROCESS_REVIEW_DIR", str(ROOT.parent / "fcu-process-review"))))
    args = parser.parse_args()
    review = args.review_dir.resolve(); review.mkdir(parents=True, exist_ok=True)
    matrix = cases()
    by_name = {item["name"]: item for item in matrix}
    report = dict(native=False, validation_only=args.validate_only, passed=False, commands=[],
                  positive_cases=len(matrix), expected_case_checks=CHECKS, expected_positive_checks=CHECKS * len(matrix) + MALFORMED_EXTRA_CHECKS,
                  baseline_commit=BASELINE_COMMIT, baseline_sha256=BASELINE_SHA,
                  generated_variants=[], compiled_variants=0, native_results=[], case_manifest=matrix,
                  limits=["Foundation + isolated public CA stubs, not device/CoreAnimation physics or ABI",
                          "Actual unmodified production constructor enters once explicitly after automatic non-UI skip",
                          "No dynamic unhook/property removal, no filter or mode/default changes",
                          "Linux generation is NOT Objective-C compilation/runtime or mutant-kill evidence"])
    watched = [SOURCE, scroll.POLICY, balanced.POLICY, BASELINE,
               TESTS / "fcu_overhead_baseline.x", TESTS / "fcu_overhead_baseline_policy.h"]
    before = {p: p.read_bytes() for p in watched}
    try:
        require(args.validate_only or sys.platform == "darwin", "Native requires macOS Foundation; use --validate-only")
        require(digest(BASELINE) == BASELINE_SHA, "raw pinned .19 baseline source changed")
        source = SOURCE.read_text()
        # Exact preexisting classifiers must be retained byte-for-byte.
        classifiers = r"static BOOL isUIAppProcess\(void\).*?\nstatic NSString \*bundleID;"
        current_classifier = re.search(classifiers, source, re.S)
        baseline_classifier = re.search(classifiers, BASELINE.read_text(), re.S)
        require(current_classifier and baseline_classifier and current_classifier[0] == baseline_classifier[0],
                "isUIAppProcess/hostBundleID semantics changed")
        fixed_023 = BASELINE.parent / "fcu_transition_baseline_023.x"
        require(digest(fixed_023) == "68b2c40424725f10c7a5d8e74ab306bb51986732b19d32750c4aa3ff0cab02d6",
                "fixed .23 FCU source projection changed")
        projected = fixed_023.read_bytes().replace(
            b'#import "BalancedPowerPolicy.h"\n',
            b'#import "BalancedPowerPolicy.h"\n#import "FCUTransitionPolicy.h"\n', 1).replace(
            b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n',
            b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n'
            b'    durationMulti = RTFCUTransitionMultiplier(durationMulti);\n', 1)
        require(hashlib.sha256(projected).hexdigest() ==
                "9eb0c4815dd6b430da4bd92785ed9e09e9ace8ef55f338dc12dd731f1b38c803",
                "unexpected pinned .26 bounded-duration projection")
        require(hashlib.sha256((ROOT / "src/FakeClockUpCompatibility.x").read_bytes()).hexdigest() ==
                "3a1af440550d7e96735d460ad50e1f42768ecfd1b89aa12d7c26ecef17d61a9f",
                "unexpected FCU source; current continuity branch must match its strict source pin")
        fixture = FIXTURE.read_text()
        for forbidden in ("RTFCUShouldTimeScale(", "_logos_method", "objc_getAssociatedObject("):
            require(forbidden not in fixture, "handwritten hook logic forbidden: " + forbidden)
        variants = [("current", source, None, None),
                    ("baseline-019-sentinel", BASELINE.read_text(), "app-normal-w1m1", "exact-installed-hook-count"),
                    *controls(source)]
        for name, _, selected, assertion in variants[1:]:
            require(selected in by_name and assertion in fixture + scroll.FIXTURE.read_text(),
                    "invalid negative control " + name)
        report["mutation_manifest"] = [dict(name=name, case=selected, expected_assertion=assertion)
                                        for name, _, selected, assertion in variants[1:]]
        logos = scroll.logos_path(args.logos)
        require(logos, "real Logos required, also in --validate-only")
        report["logos"] = str(logos)
        for name, text, selected, assertion in variants:
            wrapper = generate(review, name, text, logos, report["commands"])
            report["generated_variants"].append(name)
            if args.validate_only:
                continue
            exe = balanced.native_compile(wrapper, "lifecycle-" + name,
                                          scroll.STUBS / "namespace.h", review, report["commands"])
            report["compiled_variants"] += 1
            for case in ([by_name[selected]] if selected else matrix):
                report["native_results"].append(execute(exe, name, case, assertion, review, report["commands"]))
        if args.validate_only:
            report["portable_passed"] = True
            print(f"PASS portable FCU lifecycle ONLY: cases={len(matrix)} Logos variants={len(variants)}; native NOT run")
        else:
            report.update(native=True, passed=True)
            print(f"PASS native FCU lifecycle: {len(matrix)} cases/{CHECKS * len(matrix) + MALFORMED_EXTRA_CHECKS} checks; "
                  f"compiled runtime negatives={len(variants) - 1}")
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError, AttributeError) as error:
        report["error"] = str(error)
        print("FAIL FCU lifecycle: " + str(error), file=sys.stderr)
        return 1
    finally:
        changed = [str(p.relative_to(ROOT)) for p, content in before.items() if p.read_bytes() != content]
        report["production_inputs_unchanged"] = not changed
        report["source_sha256"] = {str(p.relative_to(ROOT)): digest(p) for p in watched}
        report["fixture_sha256"] = {str(p.relative_to(ROOT)): digest(p) for p in
                                   (Path(__file__), FIXTURE, scroll.STUBS / "namespace.h", scroll.FIXTURE)}
        if changed: report.update(passed=False, portable_passed=False, changed_inputs=changed)
        (review / ("local-validation.json" if args.validate_only else "native-results.json")).write_text(
            json.dumps(report, indent=2) + "\n")
        if changed:
            print("FAIL production inputs changed during validation: " + ", ".join(changed), file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
