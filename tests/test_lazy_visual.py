#!/usr/bin/env python3
"""Actual Logos VisualDimming lazy-install lifecycle tests.

Native (macOS): python3 tests/test_lazy_visual.py --logos /path/to/logos/bin/logos.pl
Portable Linux validation: add --validate-only. This generates every actual
Logos variant but deliberately does not claim Objective-C compilation/device
or SpringBoard behavior.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
STUBS = TESTS / "lazy_visual_stubs"
LOGOS_PIN = "365a4e7028234e90bc2cbc724e5c87607130d3b3"
CASES = [
    ("initial-disabled",), ("master-off",), ("non-springboard",),
    ("missing-retry", "scale"), ("missing-retry", "crossfade"),
    *(("invalid-retry", detail, str(fault))
      for detail in ("scale-fade", "scale-target", "cross-fade", "cross-target")
      for fault in (1, 2, 3)),
    ("repeated",), ("off-on",),
    ("eligibility", "locked"), ("eligibility", "motion"), ("eligibility", "excluded"),
    ("original-false",),
]


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replace(text, old, new, count=1):
    require(text.count(old) == count,
            f"mutation anchor count {text.count(old)} != {count}: {old}")
    return text.replace(old, new, count)


def find_logos(requested, report, review):
    choices = [Path(requested)] if requested else []
    if os.environ.get("THEOS"):
        choices.append(Path(os.environ["THEOS"]) / "bin/logos.pl")
    if shutil.which("logos.pl"):
        choices.append(Path(shutil.which("logos.pl")))
    for path in choices:
        if not path.is_file():
            continue
        raw = path.read_text().strip()
        if "\n" not in raw and raw.startswith("../"):
            path = path.parent / raw
        path = path.resolve()
        if not path.is_file():
            continue
        revision = command(["git", "-C", str(path.parent), "rev-parse", "HEAD"],
                           "logos-revision", review, report)
        require(revision.returncode == 0 and revision.stdout.strip() == LOGOS_PIN,
                f"actual Logos checkout must be pinned to {LOGOS_PIN}")
        modules = {str(p.relative_to(path.parent)): sha(p)
                   for p in sorted((path.parent / "lib").rglob("*.pm"))}
        require(modules, "Logos implementation modules missing")
        report["logos"] = {"path": str(path), "commit": LOGOS_PIN,
                            "sha256": sha(path), "modules": modules}
        return path
    raise RuntimeError("real pinned Logos required; pass --logos or set THEOS")


def command(argv, label, review, report):
    entry = {"label": label, "argv": [str(x) for x in argv], "cwd": str(ROOT),
             "stdout": label + ".stdout.txt", "stderr": label + ".stderr.txt"}
    report["commands"].append(entry)
    try:
        process = subprocess.run(entry["argv"], cwd=ROOT, capture_output=True,
                                 text=True, timeout=180)
    except subprocess.TimeoutExpired as error:
        entry.update(timeout=True, returncode=None)
        stdout = error.stdout or ""
        stderr = error.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode(errors="replace")
        (review / entry["stdout"]).write_text(stdout)
        (review / entry["stderr"]).write_text(stderr)
        raise RuntimeError(label + ": timed out; not an accepted mutation kill") from error
    entry["returncode"] = process.returncode
    (review / entry["stdout"]).write_text(process.stdout)
    (review / entry["stderr"]).write_text(process.stderr)
    return process


def mutations(source):
    result = []
    gate = "    if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade)) return;"
    def add(name, text, selected, assertion, extra=()):
        require(text != source, "unchanged mutation " + name)
        result.append(dict(name=name, source=text,
                           targets=[dict(scenario=list(selected), expected_assertion=assertion), *extra]))

    add("ignore-feature-admission", replace(source, gate, "    if (!atomic_load(&RTEnabled)) return;"),
        ("initial-disabled",), "initial-disabled-no-hooks")
    add("ignore-master-admission", replace(source, gate, "    if (!atomic_load(&RTReduceHomeScreenFade)) return;"),
        ("master-off",), "master-off-no-hooks")
    add("ignore-process-guard", replace(source, "    if (!springboard) return;", "    (void)springboard;"),
        ("non-springboard",), "non-springboard-no-hooks")
    for cls, label in (("scale", "scale"), ("crossfade", "cross")):
        flag = cls + "Installed"
        cas = f"atomic_compare_exchange_strong(&{flag}, &expected, true)"
        condition = f"        if (RTVisualCanHook({cls}) &&\n            {cas}) {{"
        add(cls + "-no-cas", replace(source, cas, "true"),
            ("repeated",), "repeated-notification-idempotence")
        extra = [dict(scenario=["invalid-retry", label + "-" + method, "1"],
                      expected_assertion=f"invalid-{cls}-{method}-retry") for method in ("fade", "target")]
        add(cls + "-consumes-unavailable", replace(source, condition,
            f"        if ({cas} &&\n            RTVisualCanHook({cls})) {{"),
            ("missing-retry", cls), f"missing-{cls}-retry", extra)
        add(cls + "-skips-install-signature", replace(source, "RTVisualCanHook(" + cls + ") &&", "true &&"),
            ("invalid-retry", label + "-fade", "1"), "first-attempt-only-available-class")
    shared = replace(source, "if (!atomic_load(&crossfadeInstalled))", "if (!atomic_load(&scaleInstalled))")
    shared = replace(shared, "atomic_compare_exchange_strong(&crossfadeInstalled, &expected, true)",
                     "atomic_compare_exchange_strong(&scaleInstalled, &expected, true)")
    add("shared-class-once-flag", shared, ("missing-retry", "crossfade"), "missing-crossfade-retry")
    for detail, check in (("locked", "!RTVisualDeviceUnlocked()"),
                          ("motion", "UIAccessibilityIsReduceMotionEnabled()"),
                          ("excluded", 'RTIsTargetExcluded(@"com.example.blocked")')):
        add("install-gated-by-" + detail, replace(source, gate, gate + "\n    if (" + check + ") return;"),
            ("eligibility", detail), "ineligible-runtime-still-installs")
    add("wrong-target", replace(source, "!RTIsTargetExcluded(identifier)", '!RTIsTargetExcluded(@"com.apple.springboard")'),
        ("eligibility", "excluded"), "runtime-ineligible-native")
    add("skip-id-signature", replace(source, "!RTVisualObjectSignature([icon methodSignatureForSelector:getter])", "NO"),
        ("eligibility", "excluded"), "unavailable-identity-native")
    runtime = "if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade) ||\n        atomic_load(&RTAnimationExcluded)"
    add("runtime-ignores-master", replace(source, runtime, runtime.replace("!atomic_load(&RTEnabled)", "false")),
        ("off-on",), "master-off-native")
    add("runtime-ignores-feature", replace(source, runtime, runtime.replace("!atomic_load(&RTReduceHomeScreenFade)", "false")),
        ("off-on",), "feature-off-native")
    add("double-original", replace(source, "BOOL original = %orig;", "BOOL original = %orig; (void)%orig;", 2),
        ("original-false",), "original-exact-once")
    return result


def generate(variant, logos, review, report):
    tree = review / "build" / variant["name"]
    tree.mkdir(parents=True, exist_ok=True)
    source = tree / "VisualDimming.x"
    source.write_text(variant["source"])
    generated_path = tree / "VisualDimming.logos.m"
    generated = command(["perl", str(logos), "-c", "generator=internal", str(source)],
                        "logos-" + variant["name"], review, report)
    require(generated.returncode == 0,
            variant["name"] + ": actual Logos generation failed (not a runtime kill)")
    generated_path.write_text(generated.stdout)
    require(generated.stdout.count("_logos_register_hook(") == 3 and
            "MSHookMessageEx" not in generated.stdout,
            variant["name"] + ": expected two real Logos hook registrations")
    require('objc_getClass("SBScaleIconZoomAnimator")' in generated.stdout and
            'objc_getClass("SBCrossfadeIconZoomAnimator")' in generated.stdout,
            variant["name"] + ": class manifest drift")
    wrapper = tree / "main.m"
    wrapper.write_text(
        '#include ' + json.dumps(str(STUBS / "namespace.h")) + "\n" +
        '#include ' + json.dumps(str(ROOT / "src/Settings.m")) + "\n" +
        '#include ' + json.dumps(str(generated_path)) + "\n" +
        '#include ' + json.dumps(str(TESTS / "test_lazy_visual.m")) + "\n")
    variant["generated"] = str(generated_path)
    variant["generated_sha256"] = sha(generated_path)
    variant["wrapper"] = str(wrapper)
    variant["wrapper_sha256"] = sha(wrapper)
    return wrapper


def parse_result(process, label):
    matches = re.findall(r"RT_LAZY_VISUAL_RESULT cases=(\d+) checks=(\d+) failures=(\d+)",
                         process.stdout)
    require(len(matches) == 1 and "UNEXPECTED_EXCEPTION" not in process.stderr,
            label + ": no controlled result; crash/exception is not a mutation kill")
    match = matches[0]
    samples = [json.loads(line[len("RT_LAZY_VISUAL_SAMPLE "):])
               for line in process.stdout.splitlines()
               if line.startswith("RT_LAZY_VISUAL_SAMPLE ")]
    require(len(samples) == 1, label + ": missing lifecycle sample")
    return {"cases": int(match[0]), "checks": int(match[1]),
            "failures": int(match[2]), "sample": samples[0]}


def compile_native(wrapper, name, compiler, sdk, review, report):
    executable = wrapper.parent / "fixture"
    result = command([compiler, "-isysroot", sdk, "-std=gnu11", "-fobjc-arc", "-fblocks",
                      "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
                      "-Wno-unused-function", "-Wno-unused-variable",
                      "-Wno-deprecated-declarations", "-I", STUBS, "-I", ROOT / "src",
                      "-I", TESTS / "stubs", "-framework", "Foundation", wrapper,
                      "-o", executable], "compile-" + name, review, report)
    require(result.returncode == 0,
            name + ": COMPILE FAILED (never a caught regression); inspect compiler stderr")
    report["compiled_variants"].append(name)
    return executable


def run_case(executable, name, selected, review, report, expected_assertion=None, expected_checks=None):
    label = "run-" + name + "-" + "-".join(selected)
    process = command([executable, *selected], label, review, report)
    result = parse_result(process, label)
    require(result["cases"] == 1 and result["checks"] >= 4, label + ": incomplete fixture")
    if expected_checks is not None:
        require(result["checks"] == expected_checks, label + ": assertion-count drift, not a mutation kill")
    require(result["sample"]["case"] == selected[0] and
            result["sample"]["detail"] == (selected[1] if len(selected) > 1 else "") and
            result["sample"]["signature_fault"] == (int(selected[2]) if len(selected) > 2 else 0),
            label + ": incorrect lifecycle sample")
    if expected_assertion:
        marker = f"ASSERTION_FAILED case={selected[0]} check={expected_assertion}\n"
        require(process.returncode == 1 and result["failures"] > 0 and marker in process.stderr,
                label + ": expected exact runtime assertion missing; crash/compile failure is not a kill")
    else:
        require(process.returncode == 0 and result["failures"] == 0 and
                "ASSERTION_FAILED" not in process.stderr,
                label + ": positive native lifecycle assertions failed")
    report["native_results"].append({"variant": name, "scenario": list(selected),
        "checks": result["checks"], "failures": result["failures"],
        "expected_assertion": expected_assertion, "sample": result["sample"],
        "returncode": process.returncode})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logos", type=Path)
    parser.add_argument("--validate-only", action="store_true",
                        help="actual Logos generation only; no native claim")
    parser.add_argument("--review-dir", type=Path,
                        default=Path(os.environ.get("RT_LAZY_VISUAL_REVIEW_DIR",
                                                   ROOT / "work/lazy-visual-review")))
    args = parser.parse_args()
    review = args.review_dir.resolve()
    require(review != ROOT, "review output must not be the source root")
    review.mkdir(parents=True, exist_ok=True)
    watched = [ROOT / "src/VisualDimming.x", ROOT / "src/Settings.m",
               ROOT / "src/Settings.h", ROOT / "src/Animation.h", Path(__file__),
               TESTS / "test_lazy_visual.m", STUBS / "namespace.h"]
    originals = {path: path.read_bytes() for path in watched}
    report = {"schema": 1, "passed": False, "native": False,
              "validation_only": args.validate_only, "validation_passed": False,
              "source_root": str(ROOT), "review_dir": str(review), "commands": [],
              "cases": [list(case) for case in CASES], "native_results": [],
              "compiled_variants": [], "positive_checks": {},
              "mutations": [], "killed_mutations": [], "limits": [
                  "Native means macOS Foundation plus actual pinned internal Logos hooks on namespaced fixtures, not SpringBoard/iOS/dyld/PAC/Substrate/device proof.",
                  "Linux --validate-only proves actual Logos generation only; it makes no Objective-C compile or native claim.",
                  "Install counters observe fixture method_setImplementation calls; they are not FPS, CPU, memory, energy or timing measurements.",
                  "Settings.m is real; preference and bundle boundaries are namespaced deterministic stubs, and request() models the main-queue callback's reload-then-install order.",
                  "Per-process static installation flags are intentionally not reset; each scenario runs in a fresh executable process."
              ]}
    try:
        source = watched[0].read_text()
        require("static atomic_bool scaleInstalled = false;" in source and
                "static atomic_bool crossfadeInstalled = false;" in source,
                "independent per-class atomic install flags missing")
        require("if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade)) return;" in source,
                "master/feature admission gate missing")
        require("if (!springboard) return;" in source,
                "non-SpringBoard process guard missing")
        negatives = mutations(source)
        require(len(negatives) >= 5, "at least five directional compile-success controls required")
        report["mutations"] = [{k: v for k, v in item.items() if k != "source"}
                                for item in negatives]
        report["input_sha256"] = {str(path.relative_to(ROOT)): sha(path) for path in watched}
        logos = find_logos(args.logos, report, review)
        variants = [{"name": "current", "source": source},
                    *[{**item, "name": item["name"]} for item in negatives]]
        compiler = sdk = None
        if not args.validate_only:
            require(sys.platform == "darwin",
                    "native execution requires macOS; use --validate-only on Linux")
            xcrun = shutil.which("xcrun")
            require(xcrun, "Apple xcrun/command line tools required")
            cc = command([xcrun, "--find", "clang"], "find-clang", review, report)
            sd = command([xcrun, "--sdk", "macosx", "--show-sdk-path"],
                         "find-sdk", review, report)
            require(cc.returncode == 0 and sd.returncode == 0, "xcrun lookup failed")
            compiler, sdk = cc.stdout.strip(), sd.stdout.strip()
            command([compiler, "--version"], "compiler-version", review, report)
        for variant in variants:
            wrapper = generate(variant, logos, review, report)
            report.setdefault("generated_variants", []).append({k: v for k, v in variant.items()
                if k not in ("source",)})
            if args.validate_only:
                continue
            executable = compile_native(wrapper, variant["name"], compiler, sdk, review, report)
            if variant["name"] == "current":
                for selected in CASES:
                    result = run_case(executable, "current", selected, review, report)
                    report.setdefault("positive_checks", {})[" ".join(selected)] = result["checks"]
            else:
                targets = variant["targets"]
                counts = report.get("positive_checks", {})
                for target in targets:
                    selected = target["scenario"]
                    key = " ".join(selected)
                    require(key in counts, "negative scenario has no passing positive counterpart: " + key)
                    run_case(executable, variant["name"], selected, review, report,
                             target["expected_assertion"], counts[key])
                report["killed_mutations"].append(variant["name"])
        report["validation_passed"] = True
        if args.validate_only:
            report["portable_note"] = "Generation only; no native execution or compile claim."
            print(f"PASS portable actual-Logos generation only: {len(variants)} variants")
        else:
            require(len(report["killed_mutations"]) == len(negatives),
                    "not every directional mutation was killed by its exact assertion")
            report.update(passed=True, native=True)
            print(f"PASS native lazy visual lifecycle: {len(CASES)} positive cases and "
                  f"{len(negatives)} compile-success targeted mutations")
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
        print("FAIL lazy visual: " + str(error), file=sys.stderr)
        return 1
    finally:
        changed = [str(path) for path, old in originals.items()
                   if not path.is_file() or path.read_bytes() != old]
        if changed:
            report.update(passed=False, validation_passed=False, input_changes=changed)
        (review / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")
        print("REPORT: " + str(review / "REPORT.json"))


if __name__ == "__main__":
    raise SystemExit(main())
