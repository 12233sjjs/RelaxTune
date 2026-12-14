#!/usr/bin/env python3
"""Actual Logos VisualDimming hooks: independent macOS native A/B + mutants.

THEOS=/path/to/theos python3 tests/test_visual_dimming_hotpath.py
Portable generation (NOT native): python3 tests/test_visual_dimming_hotpath.py --validate-only --logos /path/to/logos.pl
Artifacts: RT_VISUAL_REVIEW_DIR or <source-root>/work/visual-hotpath-review.
No GNUstep, subprocess forks of a GNUstep runtime, device hooks or CI edits.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

BASELINE_SHA = "74e9273085c2f6a7d3ba4ab5f28321c8641ff80b843bd86d17c4277eb663ff4d"
CASES = ("hot-unlocked", "disabled", "lock-state", "target-types", "runtime-signatures",
         "getter-exceptions", "native-false", "animation-independent", "dynamic-classes", "unknown-classes")
MODES = ("normal", "--bad-fade-abi", "--bad-target-abi", "--missing-manager", "--bad-lock-abi",
         "--missing-app-class", "--app-process", "--subclass-abi-drift", "--inherited-crossfade",
         "--partial-lock-state")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def replace(text, old, new, count=1):
    require(text.count(old) == count, f"mutation anchor count {text.count(old)} != {count}: {old}")
    return text.replace(old, new)


def mutations(source):
    result = []
    def add(name, old, new, case, assertion, count=1):
        result.append(dict(name=name, source=replace(source, old, new, count), case=case,
                           expected_assertion=assertion))
    animator = re.search(r"if \(!RTVisualBoolSignature\(\[animator methodSignatureForSelector:.*?return NO;", source, re.S)
    require(animator, "missing per-query animator signature check")
    add("skip-animator-signature", animator[0], "(void)animator;", "runtime-signatures", "animator-signature-native")
    add("skip-target-signature", "!RTVisualObjectSignature([animator methodSignatureForSelector:target])", "NO",
        "runtime-signatures", "target-signature-native")
    add("skip-manager-signature", "if (!RTVisualObjectSignature([managerClass methodSignatureForSelector:shared])) return NO;",
        "(void)managerClass;", "runtime-signatures", "manager-signature-native")
    add("skip-lock-signatures", "if (!RTVisualBoolSignature(signature)) return NO;", "(void)signature;",
        "runtime-signatures", "locked-signature-native")
    add("ignore-lock-results", "if (((BOOL (*)(id, SEL))objc_msgSend)(manager, selector)) return NO;",
        "(void)((BOOL (*)(id, SEL))objc_msgSend)(manager, selector);", "lock-state", "locked-native")
    add("reorder-lock-getters", "@selector(isUILocked), @selector(isLockScreenVisible), @selector(isUIUnlocking)",
        "@selector(isUIUnlocking), @selector(isLockScreenVisible), @selector(isUILocked)",
        "hot-unlocked", "short-circuit-order")
    add("double-original", "BOOL original = %orig;", "BOOL original = %orig; (void)%orig;",
        "hot-unlocked", "original-exact-once", 2)
    # Scope this control to the existing per-query guard, not the new installer
    # admission gate. The fixture explicitly enables both flags before install.
    add("ignore-enabled", "if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade) ||\n        atomic_load(&RTAnimationExcluded)",
        "if (NO || !atomic_load(&RTReduceHomeScreenFade) ||\n        atomic_load(&RTAnimationExcluded)",
        "disabled", "disabled-native")
    add("hook-app-process", "if (!springboard) return;", "(void)springboard;",
        "--app-process", "app-process-scale-unhooked")
    add("exception-allows-reduction", "@catch (__unused NSException *exception) {\n        return NO;",
        "@catch (__unused NSException *exception) {\n        return YES;", "getter-exceptions", "getter-exception-native")
    return result


def find_logos(requested):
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
            path = (path.parent / raw).resolve()
        if path.is_file() and ("use " in path.read_text() or path.read_text().startswith("#!")):
            return path.resolve()
    raise RuntimeError("Real Logos required, including --validate-only: pass --logos or set THEOS")


def run(argv, label, root, review, report):
    entry = dict(label=label, argv=[str(x) for x in argv], cwd=str(root),
                 stdout=label + ".stdout.txt", stderr=label + ".stderr.txt")
    report["commands"].append(entry)
    try:
        process = subprocess.run(entry["argv"], cwd=root, capture_output=True, text=True, timeout=120)
        entry["returncode"] = process.returncode
        stdout, stderr = process.stdout, process.stderr
    except subprocess.TimeoutExpired as error:
        entry.update(timeout=True, returncode=None)
        stdout = error.stdout or b""
        stderr = error.stderr or b""
        if isinstance(stdout, bytes): stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes): stderr = stderr.decode(errors="replace")
        (review / entry["stdout"]).write_text(stdout)
        (review / entry["stderr"]).write_text(stderr)
        raise RuntimeError(label + ": command timed out; not a mutation kill") from error
    (review / entry["stdout"]).write_text(stdout)
    (review / entry["stderr"]).write_text(stderr)
    return process


def generate(root, review, report, logos, variant):
    tree = review / "build" / variant["name"]
    tree.mkdir(parents=True, exist_ok=True)
    source = tree / "VisualDimming.x"
    source.write_text(variant["source"])
    output = run(["perl", logos, "-c", "generator=internal", source], "logos-" + variant["name"], root, review, report)
    require(output.returncode == 0, variant["name"] + ": actual Logos generation failed")
    generated = output.stdout
    require("_logos_register_hook" in generated and "MSHookMessageEx" not in generated,
            "must use actual Logos internal hook generator")
    require(generated.count("_logos_register_hook(") == 3, "expected exactly two hook registrations")
    require(all('objc_getClass("' + name + '")' in generated for name in
                ("SBScaleIconZoomAnimator", "SBCrossfadeIconZoomAnimator")), "hook manifest drift")
    output_path = tree / "Generated.m"
    output_path.write_text(generated)
    variant.update(source_sha256=sha(source), generated_sha256=sha(output_path), generated=str(output_path))
    # Production source remains untouched; compile the actual generated translation
    # unit and fixture separately, just as the existing ten-process fixture does.
    return output_path


def parse_result(process, label):
    match = re.search(r"RT_VISUAL_RESULT cases=(\d+) checks=(\d+) failures=(\d+)", process.stdout)
    require(match and "UNEXPECTED_EXCEPTION" not in process.stderr,
            label + ": no controlled result; crash or exception is NOT an accepted mutation kill")
    samples = [json.loads(line[len("RT_VISUAL_SAMPLE "):]) for line in process.stdout.splitlines()
               if line.startswith("RT_VISUAL_SAMPLE ")]
    return dict(cases=int(match[1]), checks=int(match[2]), failures=int(match[3]), samples=samples)


def compare(current, baseline):
    require(set(current) == set(baseline) == set(MODES), "missing independent process mode")
    totals = dict(current_selector_conversions=0, baseline_selector_conversions=0,
                  signature_queries=0, class_queries=0, windows=0)
    for mode in MODES:
        a, b = current[mode], baseline[mode]
        require((a["cases"], a["checks"]) == (b["cases"], b["checks"]), "A/B assertion count drift: " + mode)
        require(len(a["samples"]) == len(b["samples"]), "A/B sample count drift: " + mode)
        for now, old in zip(a["samples"], b["samples"]):
            require(now["selector_conversions"] == 0, "current still makes explicit NSSelectorFromString calls")
            # Ordered trace covers EVERY class lookup, method-signature query,
            # target/shared getter and three lock getters, including early exits.
            require({k: v for k, v in now.items() if k != "selector_conversions"} ==
                    {k: v for k, v in old.items() if k != "selector_conversions"},
                    "A/B behavior/query/short-circuit drift: " + mode + "/" + now["check"])
            if mode == "normal" and now["check"] in ("unlocked-reduced", "unlocked-rechecked"):
                require(old["selector_conversions"] == 6 and now["signature_queries"] == 6,
                        "unlocked hot query requires baseline 6 conversions and both versions 6 live signature queries")
            totals["current_selector_conversions"] += now["selector_conversions"]
            totals["baseline_selector_conversions"] += old["selector_conversions"]
            totals["signature_queries"] += now["signature_queries"]
            totals["class_queries"] += now["class_queries"]
            totals["windows"] += 1
    require(totals["baseline_selector_conversions"] > 0, "broken selector conversion instrumentation")
    totals["unlocked_query"] = dict(baseline_conversions=6, current_conversions=0,
                                     signature_queries_each=6, lock_order=["isUILocked", "isLockScreenVisible", "isUIUnlocking"])
    return totals


def validate(root, source, baseline, fixture, controls):
    ast.parse(Path(__file__).read_text())
    require(sha(root / "tests/visual_dimming_baseline.x") == BASELINE_SHA, "fixed .17 baseline SHA mismatch")
    manifest = re.search(r"normalCases = @\[(.*?)\];", fixture, re.S)
    require(manifest and tuple(re.findall(r'@"([^"]+)"', manifest[1])) == CASES, "fixture case manifest drift")
    require(len(controls) >= 6, "at least six independently compiled negative controls required")
    require("RTVisualShouldReduceFade(" not in fixture and "_logos_method" not in fixture,
            "fixture must invoke actual hooks, not a duplicate handwritten implementation")
    namespace = (root / "tests/visual_dimming_fixture_namespace.h").read_text()
    require("return NSSelectorFromString(name);" in namespace and
            namespace.index("return NSSelectorFromString(name);") < namespace.index("#define NSSelectorFromString"),
            "selector wrapper must forward to the real function, not itself")
    require("atomic_store(&RTVisualFixtureMode" not in fixture, "meaningless non-atomic mode toggle remains")
    require('@[@"isUILocked", @"isLockScreenVisible", @"isUIUnlocking"]' in baseline,
            "baseline must retain the actual old NSArray literal")
    require("NSSelectorFromString" not in source and not re.search(r'@\[\s*@"isUILocked"', source),
            "only the optimized current source is supported")
    for control in controls:
        require(control["expected_assertion"] in fixture, "unknown mutation assertion: " + control["name"])
    for relative in ("src/Settings.m", "src/Settings.h", "tests/stubs/UIKit/UIKit.h"):
        require((root / relative).is_file(), "missing compile input: " + relative)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logos", help="actual Logos bin/logos.pl")
    parser.add_argument("--validate-only", action="store_true", help="actual Logos generation only; never labeled native")
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1],
                        help="independent source tree; no parent workspace assumptions")
    args = parser.parse_args()
    root = args.source_root.resolve()
    review = Path(os.environ.get("RT_VISUAL_REVIEW_DIR", str(root / "work/visual-hotpath-review"))).resolve()
    require(review != root, "review directory must not be the source root")
    review.mkdir(parents=True, exist_ok=True)
    source_path = root / "src/VisualDimming.x"
    baseline_path = root / "tests/visual_dimming_baseline.x"
    fixture_path = root / "tests/test_visual_dimming.m"
    namespace_path = root / "tests/visual_dimming_fixture_namespace.h"
    report = dict(schema=1, passed=False, native=False, validation_only=args.validate_only,
                  validation_passed=False, source_root=str(root), review_dir=str(review), commands=[],
                  generated_variants=0, compiled_variants=0, executed_processes=0, killed_mutations=[],
                  process_modes=list(MODES), normal_cases=list(CASES), expected_normal_checks=931,
                  expected_normal_samples=170, baseline_commit="a26cbeb", mutations=[] ,
                  limits=["Native means macOS Foundation + actual Logos internal hooks on namespaced fixtures, not SpringBoard/UIKit/device proof",
                          "Counts are explicit NSSelectorFromString source conversions only; wrapper forwards to Apple's real function",
                          "Counter/trace window freezes before JSON formatting; installation and fixture setup excluded",
                          "NSArray literal removal is SOURCE evidence only; no factory interception, allocation, frame-rate or timing claim"])
    watched = [source_path, baseline_path, fixture_path, namespace_path]
    originals = {}
    try:
        originals = {p: p.read_bytes() for p in watched}
        source, baseline, fixture = (p.read_text() for p in watched[:3])
        # The old dynamic-classes case intentionally hides already registered
        # classes, unlike real late loading. Keep ALL old assertions on an exact
        # .30 projection; the independent cache suite tests current semantics.
        if "static Class RTVisualCachedClass(" in source:
            from test_visual_class_cache import legacy_projection, BASE_SHA
            source = legacy_projection(source)
            report["class_cache_legacy_projection"] = dict(
                enabled=True, projected_sha256=hashlib.sha256(source.encode()).hexdigest(),
                fixed_30_sha256=BASE_SHA,
                limits="Old complete safety fixture uses exact .30, NOT current cached runtime behavior; see test_visual_class_cache.py")
        controls = mutations(source)
        validate(root, source, baseline, fixture, controls)
        logos = find_logos(args.logos)
        report.update(source_sha256=sha(source_path), baseline_sha256=sha(baseline_path),
                      fixture_sha256=sha(fixture_path), namespace_sha256=sha(namespace_path),
                      logos=str(logos), logos_sha256=sha(logos), mutation_count=len(controls))
        # Hash the implementation modules too: bin/logos.pl alone is not its generator.
        report["logos_module_sha256"] = {str(p.relative_to(logos.parent)): sha(p)
            for p in sorted((logos.parent / "lib").rglob("*.pm"))}
        variants = [dict(name="current", source=source), dict(name="baseline", source=baseline), *controls]
        compiler = sdk = None
        if not args.validate_only:
            require(sys.platform == "darwin", "Native execution requires macOS; use --validate-only on Linux (no GNUstep fallback)")
            xcrun = shutil.which("xcrun")
            require(xcrun, "Apple xcrun/command line tools required")
            cc = run([xcrun, "--find", "clang"], "find-clang", root, review, report)
            sd = run([xcrun, "--sdk", "macosx", "--show-sdk-path"], "find-sdk", root, review, report)
            require(cc.returncode == sd.returncode == 0, "xcrun failed")
            compiler, sdk = cc.stdout.strip(), sd.stdout.strip()
            report["native"] = True
            info = run([compiler, "--version"], "clang-version", root, review, report)
            require(info.returncode == 0, "clang version failed")
        results = {}
        for variant in variants:
            name = variant["name"]
            generated = generate(root, review, report, logos, variant)
            report["generated_variants"] += 1
            detail = {k: v for k, v in variant.items() if k != "source"}
            report["mutations" if name not in ("current", "baseline") else "positive_variants"] = (
                report.get("mutations" if name not in ("current", "baseline") else "positive_variants", []) + [detail])
            if args.validate_only:
                continue
            executable = generated.parent / "fixture"
            compiled = run([compiler, "-isysroot", sdk, "-fobjc-arc", "-fblocks", "-Wall", "-Wextra", "-Werror",
                            "-Wno-unused-parameter", "-Wno-unused-function", "-Wno-unused-variable",
                            "-include", namespace_path, "-framework", "Foundation", "-I", root / "tests/stubs",
                            "-I", root / "src", generated, fixture_path, root / "src/Settings.m", "-o", executable],
                           "compile-" + name, root, review, report)
            require(compiled.returncode == 0, name + ": COMPILE FAILED, not a caught runtime regression")
            report["compiled_variants"] += 1
            detail["compiled"] = True
            if name in ("current", "baseline"):
                results[name] = {}
                for mode in MODES:
                    args_mode = [] if mode == "normal" else [mode]
                    label = "run-" + name + "-" + mode.lstrip("-")
                    process = run([executable, *args_mode], label, root, review, report)
                    report["executed_processes"] += 1
                    result = parse_result(process, label)
                    require(process.returncode == 0 and result["failures"] == 0, label + ": positive assertions failed")
                    require(result["cases"] == (len(CASES) if mode == "normal" else 1), label + ": case count drift")
                    if mode == "normal":
                        require(result["checks"] == 931 and len(result["samples"]) == 170, label + ": assertion/sample count drift")
                    results[name][mode] = result
            else:
                case = variant["case"]
                arguments = [case] if case.startswith("--") else ["--case", case]
                process = run([executable, *arguments], "run-" + name, root, review, report)
                report["executed_processes"] += 1
                result = parse_result(process, name)
                marker = f"ASSERTION_FAILED case={case} check={variant['expected_assertion']}\n"
                require(process.returncode == 1 and result["cases"] == 1 and result["failures"] > 0 and marker in process.stderr,
                        name + ": expected precise runtime assertion missing: " + marker.strip())
                detail.update(killed=True, result={k: v for k, v in result.items() if k != "samples"})
                report["killed_mutations"].append(name)
        report["validation_passed"] = True
        if not args.validate_only:
            report["positive_results"] = results
            report["hotpath_comparison"] = compare(results["current"], results["baseline"])
            require(len(report["killed_mutations"]) == len(controls), "not every compiled mutant was killed")
            report["passed"] = True
        report["array_literal"] = dict(baseline_present=True, current_removed=True,
                                       evidence="source-only", factory_interception=False, allocation_claim=False)
    except Exception as error:
        report["error"] = str(error)
    finally:
        unchanged = all(p.read_bytes() == contents for p, contents in originals.items())
        report["source_files_unchanged"] = unchanged
        if not unchanged:
            report.update(passed=False, validation_passed=False, error="watched input changed during run")
        (review / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")
    okay = report["validation_passed"] if args.validate_only else report["passed"]
    print(("PASS" if okay else "FAIL") + ": " +
          ("portable actual-Logos generation only (NOT native)" if args.validate_only else "macOS native actual-Logos hotpath comparison"))
    if "error" in report:
        print(report["error"], file=sys.stderr)
    print("REPORT: " + str(review / "REPORT.json"))
    return 0 if okay else 1


if __name__ == "__main__":
    sys.exit(main())
