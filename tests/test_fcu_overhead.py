#!/usr/bin/env python3
"""Count actual Logos-property operations, NOT CPU/energy/FPS benchmarks.

Native (macOS Foundation): THEOS=/path/to/theos python3 tests/test_fcu_overhead.py
Portable: python3 tests/test_fcu_overhead.py --validate-only --logos /path/to/logos.pl
Each baseline/current case has its own process and the SAME Objective-C fixture.
RT_FCU_OVERHEAD_REVIEW_DIR overrides ../overhead-test-review (logs + REPORT.md).
"""
from __future__ import annotations
import argparse
import ast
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
SRC = ROOT / "src"
TESTS = ROOT / "tests"
SOURCE = ROOT / "src/FakeClockUpCompatibility.x"
FIXTURE = TESTS / "test_fcu_overhead.m"
BASELINE = TESTS / "fcu_overhead_baseline.x"
BASELINE_COMMIT = "4f99b706a8db34cdcffdbc8f8eb32784d24adf03"
BASELINE_POLICY = TESTS / "fcu_overhead_baseline_policy.h"
BASELINE_POLICY_SHA = "41b2d5790d4fffb3879e29bc668f11af387a2a8a23a97e5e1285dabddc0ad8e8"
BASELINE_SHA = "e6fd0af5361b1c6bf0d88e906bb16f4a447ec1f5aa9073c428b89c58b578ad1c"
CASES = ("app-basic", "app-spring", "scroll-basic", "scroll-spring", "eligible-basic", "eligible-spring",
         "repeat-zero", "repeat-negative", "repeat-nan", "repeat-infinite", "repeat-negative-infinite",
         "repeat-positive", "zero-original", "external-first", "stale-balanced", "stale-desktop-saving", "stale-scroll",
         "stale-disabled", "stale-unlisted", "stale-thermal", "nonrepeat-to-repeat", "nil-animation",
         "legacy-restore-exception", "legacy-nested-restore", "legacy-tls-isolation",
         "duration-cache-basic", "duration-cache-spring", "duration-fallback-basic",
         "duration-fallback-spring", "duration-exactness", "duration-cache-deferred-repeat",
         "duration-cache-concurrent")
EXPECTED_CHECKS = {case: (133 if i < 6 else 24 if i < 13 else 14 if i == 13 else 18)
                   for i, case in enumerate(CASES[:20])}
EXPECTED_CHECKS.update({"nonrepeat-to-repeat": 26, "nil-animation": 5,
                        "legacy-restore-exception": 4, "legacy-nested-restore": 5,
                        "legacy-tls-isolation": 5,
                        "duration-cache-basic": 20, "duration-cache-spring": 26,
                        "duration-fallback-basic": 14, "duration-fallback-spring": 18,
                        "duration-exactness": 79, "duration-cache-deferred-repeat": 28,
                        "duration-cache-concurrent": 46})
BOX_CASES = {"duration-cache-basic", "duration-cache-spring", "duration-fallback-basic",
             "duration-fallback-spring", "duration-exactness",
             "duration-cache-deferred-repeat", "duration-cache-concurrent"}
spec = importlib.util.spec_from_file_location("overhead_balanced", TESTS / "test_balanced_power.py")
balanced = importlib.util.module_from_spec(spec)
spec.loader.exec_module(balanced)
scroll = balanced.scroll
require, replace_once = scroll.require, scroll.replace_once
CLEAR_WRITE = "if (animation.fcuOriginalDuration != nil) animation.fcuOriginalDuration = nil;"
LAZY_READ = "NSNumber *original = (preserveScroll || repeatCount > 0.0f)\n        ? anim.fcuOriginalDuration : nil;"
GUARD = "if (original)"
LIMITS = [
    "Only actual generated-property get/set/nil-set operations are counted; not CPU, energy, battery or FPS measurements.",
    "Foundation + public CA stubs, not device/CoreAnimation rendering, copies, commit validation or scroll physics.",
    "Standard Logos getter semantics only: eliding/moving getters changes observable getter side effects; no promise for all third-party overrides.",
    "No timer creation, preference writes, build/package/install/push or device measurements.",
    "Nested/exception/TLS assertions are reused verbatim from the existing scroll fixture, with counters OFF (not counter evidence).",
    "Compared paths use explicit version-specific eligibility setup; .27 is NOT policy-equivalent to .15 and this is NOT an identical-policy-input benchmark.",
    "stale-desktop-saving uses old .15 desktop LPM suppression versus .27 manual saving with LPM OFF; independent manual-mode tests establish .27 LPM independence.",
    "numberWithDouble factory requests are counted for targeted calls only; they do not establish heap allocations, retained-allocation totals or speed.",
]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def controls(source):
    out = []
    def add(name, old, new, case, assertion):
        out.append((name, replace_once(source, old, new), case, assertion))
    add("restore-empty-clear", CLEAR_WRITE, "animation.fcuOriginalDuration = nil;",
        "scroll-basic", "exact-nil-set-count")
    add("restore-eager-layer-read", LAZY_READ, "NSNumber *original = anim.fcuOriginalDuration;",
        "eligible-basic", "exact-get-count")
    add("omit-stale-clear", CLEAR_WRITE, "(void)animation;",
        "stale-balanced", "suppressed-repeat-keeps-new-native-duration")
    add("omit-repeat-restore", GUARD, "if (NO)", "repeat-positive", "repeat-duration-semantics")
    add("number-zero-as-false", GUARD, "if (original.boolValue && anim.repeatCount > 0)",
        "zero-original", "zero-original-restored")
    # A compile-success negative for the forbidden process-ever-record shortcut.
    flag = replace_once(source, "static __thread BOOL isRestoring;",
                        "static __thread BOOL isRestoring;\nstatic BOOL RTFCUEverRecorded;")
    record = "self.fcuOriginalDuration = RTFCUOriginalDurationNumber(duration);"
    require(flag.count(record) == 2, "duration record sites drift")
    flag = flag.replace(record, "RTFCUEverRecorded = YES; " + record)
    flag = replace_once(flag, LAZY_READ,
        "NSNumber *original = RTFCUEverRecorded && anim.repeatCount > 0 ? anim.fcuOriginalDuration : nil;")
    out.append(("process-ever-record-shortcut", flag, "external-first", "external-record-restored"))
    out.append(("common-duration-boxing",
        replace_once(source, "if (duration == 0.25) return RTFCUCommonOriginalDurations[0];",
                     "if (duration == 0.25) return @(duration);"),
        "duration-cache-basic", "exact-box-request-count"))
    return out


def validate():
    ast.parse(Path(__file__).read_text())
    require(digest(BASELINE) == BASELINE_SHA, "0.5.15 complete-source baseline SHA mismatch")
    require(digest(BASELINE_POLICY) == BASELINE_POLICY_SHA, "0.5.15 policy header SHA mismatch")
    source, fixture = SOURCE.read_text(), FIXTURE.read_text()
    baseline = BASELINE.read_text()
    require("Apache-2.0" in baseline and "novi / ichitaso" in baseline, "baseline attribution missing")
    require(source.count(CLEAR_WRITE) == 1 and source.count(LAZY_READ) == 1,
            "candidate missing exact conditional clear/lazy layer read")
    predicate = "if (!isRestoring && (!isEnabled || !RTFCUEffectiveListedApps() ||\n        RTFCUShouldPreserveScrollTiming(animation)))"
    require("RTFCUConfigWantsTiming" in source and
            "return config.enabled && config.listed && config.multiplier != 1.0f && !config.saving;" in source and
            source.count("RTFCUClearStaleDuration(self);") == 4 and
            source.count("if (!isRestoring) {") == 1 and source.count('anim.repeatCount') == 1,
            "original-speed fast path, stale clearing or single repeat lookup changed")
    require(GUARD in source and "@finally { isRestoring = previous; }" in source,
            "repeat guard/finally changed")
    require("%property (nonatomic, strong) NSNumber *fcuOriginalDuration;" in source,
            "actual Logos property required")
    ensure = source.split("static void RTFCUEnsureHooksForCurrentConfig(void) {", 1)[1].split("\n}", 1)[0]
    require("RTFCUConfigWantsTiming(config)" in ensure and
            source.count("self.fcuOriginalDuration = RTFCUOriginalDurationNumber(duration);") == 2 and
            source.count("return @(duration);") == 1 and
            "RTFCUInitializeCommonOriginalDurations();" in ensure and
            ensure.index("RTFCUInitializeCommonOriginalDurations();") < ensure.index("%init;"),
            "both setters must use one bounded helper initialized before lazy hooks")
    require("#define main RTOverheadLegacyMain" in fixture and '#include "test_scroll_compatibility.m"' in fixture,
            "fixture must reuse legacy CA stubs and configuration")
    for token in ("RTFCUShouldTimeScale(", "_logos_method", "objc_getAssociatedObject(", "objc_setAssociatedObject("):
        require(token not in fixture, "fixture must not implement production/property logic: " + token)
    require("method_setImplementation(getter, (IMP)RTOverheadGetter)" in fixture and
            "method_setImplementation(setter, (IMP)RTOverheadSetter)" in fixture and
            "method_setImplementation(factory, (IMP)RTOverheadNumberWithDouble)" in fixture,
            "count actual property IMPs and numberWithDouble factory requests")
    require("RTOverheadBoxFinish" in fixture and "exact-box-request-count" in fixture,
            "boxing request window and targeted assertion missing")
    require("RTOverheadCounting = NO;\n    const NSUInteger getsSnapshot" in fixture and
            "check(getsSnapshot == gets" in fixture,
            "freeze count snapshots before assertion getters")
    for case in CASES:
        require('@"' + case + '"' in fixture, "missing case " + case)
    variants = controls(source)
    for name, changed, case, assertion in variants:
        require(changed != source and case in CASES and assertion in fixture, "invalid control " + name)
    require(len({item[0] for item in variants}) == 7, "negative manifest drift")
    return {"baseline_commit": BASELINE_COMMIT, "baseline_sha256": digest(BASELINE),
            "baseline_policy_sha256": digest(BASELINE_POLICY),
            "source_sha256": digest(SOURCE), "fixture_sha256": digest(FIXTURE),
            "positive_cases_per_variant": len(CASES), "positive_checks_per_variant": sum(EXPECTED_CHECKS.values()),
            "expected_case_checks": EXPECTED_CHECKS, "mutation_controls": len(variants),
            "negative_controls": [{"name": name, "case": case, "expected_assertion": assertion}
                                  for name, _, case, assertion in variants]}


def generate(review, name, source, logos, commands, baseline=False):
    old = scroll.FIXTURE
    try:
        scroll.FIXTURE = FIXTURE
        wrapper = scroll.generate_tree(review / "build", name, source, scroll.POLICY.read_text(),
                                       logos, review, commands,
                                       balanced_policy=BASELINE_POLICY.read_text() if baseline else balanced.POLICY.read_text())
    finally:
        scroll.FIXTURE = old
    wrapper.write_text("#define RT_OVERHEAD_BASELINE " + str(int(baseline)) + "\n" + wrapper.read_text())
    expected_policy = BASELINE_POLICY_SHA if baseline else digest(balanced.POLICY)
    if not baseline:
        shutil.copyfile(SRC / "FCUTransitionPolicy.h", wrapper.parent / "src/FCUTransitionPolicy.h")
    require(digest(wrapper.parent / "src/BalancedPowerPolicy.h") == expected_policy,
            name + ": generated tree uses the wrong version's power policy")
    generated = (wrapper.parent / "src/Generated.m").read_text()
    associated = 1 if baseline else 2
    require(generated.count("objc_getAssociatedObject(") == associated and
            generated.count("objc_setAssociatedObject(") == associated,
            name + ": one actual associated operation per generated getter/setter required")
    require("@selector(fcuOriginalDuration)" in generated and "@selector(setFcuOriginalDuration:)" in generated,
            name + ": real Logos property installation missing")
    if not baseline:
        require("@selector(fcuSpringScaled)" in generated and "@selector(setFcuSpringScaled:)" in generated,
                name + ": real Logos spring marker property installation missing")
    return wrapper


def expected_operations(case, baseline):
    """Independent exact manifest: segment -> iterations/get/non-nil-set/nil-set."""
    if case in CASES[:6]:
        spring = case.endswith("spring"); eligible = case.startswith("eligible")
        iterations = 128
        current_gets = 0 if eligible or case.startswith("app-") else iterations
        if not baseline and case.startswith("scroll-"):
            current_gets += iterations
        return {"spring" if spring else "basic": (
            iterations, iterations if baseline else current_gets,
            iterations if eligible else 0, iterations * (2 if spring else 1) if baseline and not eligible else 0)}
    if case.startswith("repeat-") or case == "zero-original":
        restore = case in ("repeat-positive", "repeat-infinite", "zero-original")
        gets = int(baseline or restore)
        return {cls + suffix: (1, gets, int(not suffix), int(restore and not suffix))
                for cls in ("basic", "spring") for suffix in ("", "-again")}
    if case == "external-first":
        return {cls: (1, 1, 0, 1) for cls in ("basic", "spring")}
    if case in ("nonrepeat-to-repeat", "duration-cache-deferred-repeat"):
        return {cls + suffix: (1, 1 if suffix or baseline else 0, int(not suffix), int(bool(suffix)))
                for cls in ("basic", "spring") for suffix in ("", "-later")}
    if case == "nil-animation":
        return {"nil": (1, 0, 0, 0)}
    if case in BOX_CASES:
        return {}
    if case.startswith("legacy-"):
        return {}  # semantic assertions only; counters deliberately OFF
    require(case.startswith("stale-"), "unknown operation case " + case)
    return {cls: (1, 1 if baseline else 2, 0,
                  2 if baseline and cls == "spring" else 1) for cls in ("basic", "spring")}


def expected_box_operations(case, baseline):
    if case not in BOX_CASES:
        return {}
    if case in ("duration-cache-basic", "duration-cache-spring"):
        return {"basic" if case.endswith("basic") else "spring": (6, 6 if baseline else 0)}
    if case in ("duration-fallback-basic", "duration-fallback-spring"):
        return {"basic" if case.endswith("basic") else "spring": (4, 4)}
    if case == "duration-exactness":
        return {"edges": (14, 14)}
    if case == "duration-cache-deferred-repeat":
        return {cls: (1, int(baseline)) for cls in ("basic", "spring")}
    if case == "duration-cache-concurrent":
        return {"mixed": (128, 128 if baseline else 64)}
    raise AssertionError("unknown boxing case " + case)


def execute(exe, name, case, assertion, baseline, review, commands):
    result = scroll.command([exe, "--case", case], "run-" + name + "-" + case, review, commands)
    match = re.search(r"RT_FCU_OVERHEAD_RESULT variant=(baseline|current) cases=(\d+) checks=(\d+) failures=(\d+)", result.stdout)
    require(match and "UNEXPECTED_EXCEPTION" not in result.stderr,
            name + ": missing controlled result; crash/exception is NOT a kill", result)
    require(int(match[2]) == 1 and int(match[3]) == EXPECTED_CHECKS[case],
            name + ": incomplete assertion manifest", result)
    require(match[1] == ("baseline" if baseline else "current"), name + ": variant identity mismatch")
    if assertion:
        marker = f"ASSERTION_FAILED case={case} check={assertion}\n"
        require(result.returncode == 1 and int(match[4]) > 0 and marker in result.stderr,
                name + ": must compile, return exit 1 and fail EXACT targeted assertion " + assertion, result)
    else:
        require(result.returncode == 0 and int(match[4]) == 0,
                name + ": positive native assertions/counts failed", result)
    rows = re.findall(r"^RT_FCU_OPS variant=(\S+) case=(\S+) segment=(\S+) iterations=(\d+) gets=(\d+) sets=(\d+) nilsets=(\d+)$",
                      result.stdout, re.M)
    expected = expected_operations(case, baseline)
    require(len(rows) == len(expected) and len({row[2] for row in rows}) == len(expected),
            name + ": incomplete operation segments", result)
    if not assertion:
        require({row[2]: tuple(map(int, row[3:])) for row in rows} == expected,
                name + ": measured property operations differ from exact manifest", result)
        require(all(row[0] == match[1] and row[1] == case for row in rows), "operation identity drift", result)
    box_rows = re.findall(r"^RT_FCU_BOXES variant=(\S+) case=(\S+) segment=(\S+) calls=(\d+) boxes=(\d+)$",
                          result.stdout, re.M)
    expected_boxes = expected_box_operations(case, baseline)
    require(len(box_rows) == len(expected_boxes) and len({row[2] for row in box_rows}) == len(expected_boxes),
            name + ": incomplete NSNumber factory-request segments", result)
    require(all(row[0] == match[1] and row[1] == case for row in box_rows), "boxing identity drift", result)
    if not assertion:
        require({row[2]: tuple(map(int, row[3:])) for row in box_rows} == expected_boxes,
                name + ": numberWithDouble request counts differ from exact manifest", result)
    return {"name": name, "case": case, "compiled": True, "executed": True,
            "checks": int(match[3]), "failures": int(match[4]), "negative": bool(assertion),
            "expected_assertion": assertion, "returncode": result.returncode,
            "operations": [{"segment": row[2], "iterations": int(row[3]), "gets": int(row[4]),
                            "sets": int(row[5]), "nilsets": int(row[6])} for row in rows],
            "box_requests": [{"segment": row[2], "calls": int(row[3]), "requests": int(row[4])}
                             for row in box_rows]}


def compare(results):
    out = []
    by_key = {(item["name"], item["case"]): item for item in results if not item["negative"]}
    for case in CASES:
        base, current = by_key[("baseline", case)], by_key[("current", case)]
        for b, c in zip(base["operations"], current["operations"]):
            require(b["segment"] == c["segment"] and b["iterations"] == c["iterations"], "comparison manifest drift")
            out.append({"case": case, "segment": b["segment"], "iterations": b["iterations"],
                        "baseline": {key: b[key] for key in ("gets", "sets", "nilsets")},
                        "current": {key: c[key] for key in ("gets", "sets", "nilsets")},
                        "delta": {key: c[key] - b[key] for key in ("gets", "sets", "nilsets")}})
    require(len(out) == 57, "baseline/current property-operation comparison must cover all 57 measured segments")
    return out


def compare_box_requests(results):
    by_key = {(item["name"], item["case"]): item for item in results if not item["negative"]}
    out = []
    for case in CASES:
        if case not in BOX_CASES:
            continue
        base, current = by_key[("baseline", case)], by_key[("current", case)]
        for b, c in zip(base["box_requests"], current["box_requests"]):
            require(b["segment"] == c["segment"] and b["calls"] == c["calls"],
                    "boxing comparison manifest drift")
            out.append({"case": case, "segment": b["segment"], "calls": b["calls"],
                        "baseline_requests": b["requests"], "current_requests": c["requests"],
                        "delta": c["requests"] - b["requests"]})
    require(len(out) == 8, "boxing comparison must cover all eight targeted segments")
    return out


def write_report(review, report):
    portable = report.get("validation_only", True)
    lines = ["# FCU 0.5.15 / 0.5.29 path-matched operation-counter review", "",
             "## Verdict", "",
             ("PASS native property-operation and numberWithDouble-request comparisons with compile-success negatives."
              if report.get("passed") else
              "PORTABLE VALIDATION ONLY; native counts/negative kills NOT established on this host."
              if report.get("portable_passed") else "FAILED / incomplete; see error and command logs."), "",
             "- Native execution: " + str(report.get("native", False)),
             "- Validation-only: " + str(portable),
             "- Baseline commit: `" + BASELINE_COMMIT + "`",
             "- Baseline full-source SHA-256: `" + BASELINE_SHA + "`",
             "- Baseline policy-header SHA-256: `" + BASELINE_POLICY_SHA + "` (pinned old policy, never current header)",
             "- Current SHA-256: `" + report.get("source_sha256", "not validated") + "`",
             "- Generated variants: " + str(len(report.get("generated_variants", []))),
             "- Objective-C compiled/executed variants: " + str(report.get("objc_compiled_variants", 0)) + "/" + str(report.get("objc_executed_variants", 0)),
             "- Native positive cases: " + str(len(CASES)) + " per source; exact checks: " + str(sum(EXPECTED_CHECKS.values())) + " per source (" + str(2 * sum(EXPECTED_CHECKS.values())) + " total).",
             "- C policy variants compiled/executed: " + str(len(report.get("c_results", []))),
             "- Production/test inputs unchanged during invocation: " + str(report.get("inputs_unchanged", False)), "",
             "## Method and scope", "",
             "The same fixture includes the legacy CA stubs after actual internal-Logos output. It swizzles CAAnimation fcuOriginalDuration getter/setter using method_setImplementation, saves real IMPs and forwards every call. Logos-generated accessors each contain exactly one associated-object access. Setup and assertion getters are excluded by a frozen counter window. Every case starts a separate process, including external-first with no prior eligible FCU write.", "",
             "32 fresh animations x 4 setDuration + nonrepeat add calls produce 128 iterations per hot case. The spring stub calls the real superclass setter hook. Saving ordinary apps, protected scroll on eligible desktop, normal eligible desktop animation, zero NSNumber, repeatCount 0/negative/NaN/+infinity/-infinity/positive, external records, nonrepeat-to-repeat, nil animation, and stale records after disable/desktop-disable/manual-mode/thermal/scroll suppression are covered. Targeted boxing cases count actual NSNumber +numberWithDouble: requests for the six bounded common values, an unusual fallback, adjacent doubles, signed zero, NaN, deferred repeat restoration, and concurrent basic/spring setters. This factory-call counter is not an allocation or speed measurement. The original nested/exception/TLS assertions also run on both sources with counters OFF.", "",
             "The source variants do NOT have equal power-policy semantics. Both use normal desktop for ordinary eligible/repeat/scroll paths. stale-balanced uses .15 App mode-off->balanced-on versus .27 desktop normal->saving. stale-desktop-saving uses .15 balanced desktop cool->LPM versus .27 desktop normal->saving with LPM OFF. stale-thermal holds .15 balanced-on / .27 normal while changing only thermal state. stale-unlisted uses desktop disableSB (otherwise eligible), not the always-native .27 App path. These are explicit path-matched property-operation comparisons, not identical-policy-input performance results. The independent manual-mode suite verifies App/LPM semantics.", "",
             "Every generation rewrites the wrapper and generated source before compiling. baseline/current and each mutation have distinct build/<name> trees. The saved baseline is a complete copyright-preserving source snapshot authenticated by SHA-256, so running does not fetch history or require any Git ref (including shallow/source-archive checkouts).", "",
             "## Independent review corrections", "",
             "- Freeze local G/S/N snapshots before any assertion getter; forward the exact saved Logos IMPs.",
             "- Wire stale-disabled, stale-unlisted and stale-thermal into both fixture and strict 18-check manifests; do not mistake implemented-but-unreachable helpers for coverage.",
             "- Add nonrepeat-to-repeat (26 checks), nil animation (5 checks), and reuse the original exception/nested/TLS assertions (4/5/5 checks with counters OFF).",
             "- Expose balanced-runner-compatible passed/native/validation_only/positive_cases/expected_positive_checks/native_results/commands fields. Positive counts cover BOTH source variants; per-source counts are explicit too.",
             "- Report errors without regenerating mutations from a failed/drifted source, so the original failure is not masked while writing REPORT.md.", "",
             "## Exact expected operations (G=get, S=non-nil set, N=nil set)", "",
             "These are enforced expectations; they become measured evidence ONLY after native execution.", "",
             "| Path (per iteration) | 0.5.15 G/S/N | Candidate G/S/N |",
             "|---|---:|---:|",
             "| Balanced app / protected scroll basic | 1/0/1 | 2/0/0 |",
             "| Balanced app / protected scroll spring superclass chain | 1/0/2 | 2/0/0 |",
             "| Eligible duration + nonrepeat add (basic/spring) | 1/1/0 | 0/1/0 |",
             "| Eligible duration + positive repeat add (including +infinity and NSNumber zero) | 1/1/1 | 1/1/1 |",
             "| External manual record + positive repeat add | 1/0/1 | 1/0/1 |",
             "| Existing record + suppressed new 5.5 + positive repeat basic | 1/0/1 | 2/0/1 |",
             "| Same stale scenario, spring | 1/0/2 | 2/0/1 |", "",
             "A second repeat add only reads an eligible repeat record (1/0/0), never restores a consumed record again. Nonrepeat/negative/NaN/-infinity repeatCount skips the candidate layer read, while preserving its pending original record.", "",
             "## Native negative controls", "",
             "All require successful Foundation compilation, normal result output, exit 1 (not a signal/exit 2), exact check count and the named semantic assertion. Generation/compile failure or crash is never a kill.", ""]
    for control in report.get("negative_controls", []):
        lines.append("- `{name}`: `{case}` / `{expected_assertion}`".format(**control))
    if "error" in report:
        lines += ["", "## Error", "", str(report["error"])]
    if report.get("comparison"):
        lines += ["", "## Measured native property-operation rows", "", "| Case / segment | N | Baseline G/S/N | Current G/S/N |", "|---|---:|---:|---:|"]
        for row in report["comparison"]:
            fmt = lambda x: "/".join(str(x[k]) for k in ("gets", "sets", "nilsets"))
            lines.append(f"| {row['case']} / {row['segment']} | {row['iterations']} | {fmt(row['baseline'])} | {fmt(row['current'])} |")
    if report.get("box_comparison"):
        lines += ["", "## Measured numberWithDouble factory requests", "",
                  "These are factory-call request counts, not heap-allocation or speed measurements.", "",
                  "| Case / segment | Calls | Baseline requests | Current requests | Delta |",
                  "|---|---:|---:|---:|---:|"]
        for row in report["box_comparison"]:
            lines.append(f"| {row['case']} / {row['segment']} | {row['calls']} | {row['baseline_requests']} | {row['current_requests']} | {row['delta']} |")
    lines += ["", "## Limitations", "", *["- " + item for item in LIMITS], "",
              "## Reproduce", "", "```sh", "python3 tests/test_fcu_overhead.py --validate-only --logos /path/to/theos/bin/logos.pl",
              "# macOS CI: native compilation, baseline/current processes and all seven kills are mandatory",
              "THEOS=/path/to/theos python3 tests/test_fcu_overhead.py", "```", "",
              "Command stdout/stderr logs, generated sources and local-validation.json/native-results.json accompany this report."]
    (review / "REPORT.md").write_text("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--logos", type=Path)
    parser.add_argument("--review-dir", type=Path, default=Path(os.environ.get(
        "RT_FCU_OVERHEAD_REVIEW_DIR", str(ROOT.parent / "overhead-test-review"))))
    args = parser.parse_args()
    review = args.review_dir.resolve(); review.mkdir(parents=True, exist_ok=True)
    report = {"passed": False, "native": False, "validation_only": args.validate_only,
              "objc_compiled_variants": 0, "objc_executed_variants": 0,
              "positive_cases": 2 * len(CASES), "expected_positive_checks": 2 * sum(EXPECTED_CHECKS.values()),
              "expected_case_checks": EXPECTED_CHECKS, "expected_comparison_rows": 57,
              "expected_box_comparison_rows": 8,
              "native_processes": 0, "commands": [], "generated_variants": [],
              "native_results": [], "limits": LIMITS}
    watched = [SOURCE, BASELINE, BASELINE_POLICY, FIXTURE, Path(__file__), scroll.POLICY, balanced.POLICY,
               TESTS / "test_scroll_compatibility.m", TESTS / "test_scroll_compatibility.py",
               TESTS / "test_balanced_power.py", TESTS / "test_balanced_power.c", SRC / "FCUTransitionPolicy.h",
               scroll.UPSTREAM / "Common.h"]
    before = {path: path.read_bytes() for path in watched}
    code = 1
    try:
        require(args.validate_only or sys.platform == "darwin",
                "Native requires macOS Foundation; use --validate-only on Linux (not native evidence)")
        report.update(validate())
        balanced.run_c(review, report["commands"], report)
        logos = scroll.logos_path(args.logos)
        require(logos, "Actual Logos required for generation: set THEOS or --logos; no simulated fallback")
        report["logos"] = str(logos)
        variants = [("baseline", BASELINE.read_text(), None, None),
                    ("current", SOURCE.read_text(), None, None), *controls(SOURCE.read_text())]
        for name, text, case, assertion in variants:
            is_baseline = name == "baseline"
            wrapper = generate(review, name, text, logos, report["commands"], is_baseline)
            report["generated_variants"].append(name)
            if args.validate_only:
                continue
            exe = balanced.native_compile(wrapper, name, scroll.STUBS / "namespace.h", review, report["commands"])
            report["objc_compiled_variants"] += 1
            for selected in ([case] if case else CASES):
                report["native_results"].append(execute(exe, name, selected, assertion, is_baseline,
                                                        review, report["commands"]))
                report["native_processes"] += 1
            report["objc_executed_variants"] += 1
        if args.validate_only:
            report.update(portable_passed=True, portable_generation_passed=True)
            print(f"PASS portable ONLY: C={len(report['c_results'])} compiled/executed variants; "
                  f"actual Logos={len(report['generated_variants'])} variants; "
                  "Objective-C compile/native counts/negative kills NOT run")
        else:
            report["comparison"] = compare(report["native_results"])
            report["box_comparison"] = compare_box_requests(report["native_results"])
            report.update(native=True, passed=True)
            print(f"PASS native: baseline/current {2 * len(CASES)} positive processes, "
                  f"{2 * sum(EXPECTED_CHECKS.values())} exact checks, "
                  "57 comparison rows, 8 numberWithDouble request rows, 7 compile-success runtime assertion kills; operations and factory requests ONLY")
        code = 0
    except (OSError, RuntimeError, subprocess.SubprocessError, AttributeError, KeyError) as error:
        report.update(error=str(error), passed=False)
        print("FAIL FCU operation-counter: " + str(error), file=sys.stderr)
    finally:
        changed = [str(path) for path, value in before.items() if path.read_bytes() != value]
        report["inputs_unchanged"] = not changed
        if changed:
            report.update(passed=False, portable_passed=False, changed_inputs=changed,
                          error="Inputs changed during invocation: " + ", ".join(changed))
            code = 1
        output = "local-validation.json" if args.validate_only else "native-results.json"
        (review / output).write_text(json.dumps(report, indent=2) + "\n")
        write_report(review, report)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
