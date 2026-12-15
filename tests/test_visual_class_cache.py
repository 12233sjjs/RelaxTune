#!/usr/bin/env python3
"""Actual Logos class-cache A/B and compile-success negative controls.

macOS: --logos PATH (compile/link/run Foundation fixtures in fresh processes).
Linux: --logos PATH --sdk PATH (Apple SDK ARC syntax-check every real Logos
variant, including the fixture; NOT native execution). --validate-only only
proves Logos generation. No device, CPU-time, allocation or RSS claim.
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
BASE_SHA = "5d55128af0ac8c9aa52304431e87a5a5a68073be8b272e862c90c6c311469da4"
BASE_COMMIT = "7722b77fb483b760f0e9800991bb69c999d6cf8b"
SLOTS = (("RTVisualScaleClass", "SBScaleIconZoomAnimator"),
         ("RTVisualCrossfadeClass", "SBCrossfadeIconZoomAnimator"),
         ("RTVisualAppIconClass", "SBApplicationIcon"))


def require(value, message):
    if not value:
        raise RuntimeError(message)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def replace(text, old, new, count=1):
    require(text.count(old) == count, "mutation/projection anchor drift: " + old)
    return text.replace(old, new)


def legacy_projection(source):
    """Preserve the entire frozen old safety fixture, including fake class unload.

    Undo the exact .34 identifier read and the three successful-Class caches. Exact .30 hash then proves no
    ABI/live-state/exception/exact-class/original-call assertion was bypassed.
    The independent new fixture tests actual registered-class/cache semantics.
    """
    if "static Class RTVisualCachedClass(" not in source:
        return source
    source = replace(source, '    if (![identifier isKindOfClass:NSString.class]) return NO;\n    NSUInteger length = identifier.length;\n    if (!length || length > 255 ||\n        [identifier caseInsensitiveCompare:@"com.apple.springboard"] == NSOrderedSame) return NO;\n    // Bounded stack copy, never persisted. Keep the original ASCII grammar\n    // and the per-query exclusion check on the original NSString.\n    unichar units[255];\n    [identifier getCharacters:units range:NSMakeRange(0, length)];\n    BOOL component = NO, dotted = NO;\n    for (NSUInteger i = 0; i < length; i++) {\n        unichar ch = units[i];\n',
                     '    if (![identifier isKindOfClass:NSString.class] || !identifier.length ||\n        identifier.length > 255 || [identifier caseInsensitiveCompare:@"com.apple.springboard"] == NSOrderedSame) return NO;\n    BOOL component = NO, dotted = NO;\n    for (NSUInteger i = 0; i < identifier.length; i++) {\n        unichar ch = [identifier characterAtIndex:i];\n', 1)
    start = source.index("#include <stdint.h>\n")
    end = source.index("// Never hook UIView.alpha", start)
    source = source[:start] + "\n" + source[end:]
    for slot, name in SLOTS:
        source = replace(source, f'RTVisualCachedClass(&{slot}, @"{name}")',
                         f'NSClassFromString(@"{name}")', 1 if name == "SBApplicationIcon" else 2)
    require(digest(source) == BASE_SHA, "legacy safety projection must exactly equal frozen .30")
    return source


def mutations(source):
    result = []
    def add(name, text, assertion):
        require(text != source, "unchanged mutation: " + name)
        result.append(dict(name=name, source=text, expected_assertion=assertion))
    for (slot, name), assertion in zip(SLOTS, ("warm-scale-cache", "warm-cross-cache", "warm-app-cache")):
        add("uncache-" + name, replace(source, f'RTVisualCachedClass(&{slot}, @"{name}")',
            f'NSClassFromString(@"{name}")', 1 if name == "SBApplicationIcon" else 2), assertion)
    add("negative-cache", replace(source, "    if (!cls) return Nil;", """    static atomic_bool absent[3];
    unsigned index = slot == &RTVisualScaleClass ? 0 : slot == &RTVisualCrossfadeClass ? 1 : 2;
    if (atomic_load(&absent[index])) return Nil;
    if (!cls) { atomic_store(&absent[index], true); return Nil; }"""), "abi-restored-installs")
    add("cache-manager", replace(source, 'Class managerClass = NSClassFromString(@"SBLockScreenManager");',
        'static atomic_uintptr_t managerSlot = 0;\n    Class managerClass = RTVisualCachedClass(&managerSlot, @"SBLockScreenManager");'), "manager-live-resolution")
    add("skip-install-abi", replace(source, "RTVisualCanHook(scale) &&", "scale &&"), "class-exists-not-install-admission")
    fade = re.search(r"if \(!RTVisualBoolSignature\(\[animator methodSignatureForSelector:.*?return NO;", source, re.S)
    require(fade, "per-query signature guard missing")
    add("skip-live-fade-abi", replace(source, fade[0], "(void)animator;"), "live-abi-fail-closed")
    add("skip-live-target-abi", replace(source, "!RTVisualObjectSignature([animator methodSignatureForSelector:target])", "NO"), "live-abi-fail-closed")
    add("ignore-motion", replace(source, "UIAccessibilityIsReduceMotionEnabled()", "NO"), "live-motion-native")
    add("ignore-target-exclusion", replace(source, "!RTIsTargetExcluded(identifier)", "YES"), "live-exclusion-native")
    add("exception-allows", replace(source, "@catch (__unused NSException *exception) {\n        return NO;", "@catch (__unused NSException *exception) {\n        return YES;"), "getter-exception-fail-closed")
    add("double-original", replace(source, "BOOL original = %orig;", "BOOL original = %orig; (void)%orig;", 2), "original-exact-once")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logos", required=True, type=Path)
    parser.add_argument("--sdk", type=Path, help="Apple SDK for Linux syntax-only compilation")
    parser.add_argument("--target", default="arm64-apple-macos11")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--review-dir", type=Path, default=ROOT / "work/visual-class-cache-review")
    args = parser.parse_args()
    review = args.review_dir.resolve()
    require(review != ROOT, "review directory must not be source root")
    review.mkdir(parents=True, exist_ok=True)
    report = dict(schema=1, passed=False, generation_passed=False, syntax_passed=False,
                  native=False, native_executed=False, baseline_commit=BASE_COMMIT,
                  commands=[], variants=[], killed_mutations=[], limits=[
                      "Actual Logos internal hooks on namespaced fixtures; not SpringBoard or device proof.",
                      "Linux SDK compilation is ARC Objective-C syntax-only, never macOS native execution.",
                      "Only explicit NSClassFromString calls counted; no CPU/RSS/allocation measurement.",
                      "Objective-C process-lifetime registered classes; no unloading/reset of cached classes.",
                      "Concurrent first lookups may duplicate resolution; publication uses C11 acquire/acq_rel."])
    watched = [ROOT / "src/VisualDimming.x", Path(__file__),
        *(ROOT / "tests" / name for name in ("test_visual_class_cache.m", "test_visual_class_cache_namespace.h", "test_visual_class_cache_baseline.x"))]
    originals = {p: p.read_bytes() for p in watched}
    def run(argv, label):
        entry = dict(label=label, argv=[str(x) for x in argv])
        report["commands"].append(entry)
        process = subprocess.run(entry["argv"], cwd=ROOT, capture_output=True, text=True, timeout=180)
        entry["returncode"] = process.returncode
        for suffix, text in (("stdout", process.stdout), ("stderr", process.stderr)):
            (review / (label + "." + suffix + ".txt")).write_text(text)
        return process
    try:
        source = watched[0].read_text()
        baseline = watched[-1].read_text()
        require(digest(baseline) == BASE_SHA, "fixed .30 SHA mismatch")
        require(legacy_projection(source) == baseline, "unrelated production changes")
        controls = mutations(source)
        variants = [dict(name="current", source=source), dict(name="fixed-30", source=baseline), *controls]
        report.update(source_sha256=digest(source), baseline_sha256=digest(baseline),
                      input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(v).hexdigest() for p, v in originals.items()})
        logos = args.logos.resolve()
        require(logos.is_file(), "real Logos required")
        modules = {str(p.relative_to(logos.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted((logos.parent / "lib").rglob("*.pm"))}
        require(modules, "real Logos modules required")
        report["logos"] = dict(path=str(logos), sha256=hashlib.sha256(logos.read_bytes()).hexdigest(), modules=modules)
        native = sys.platform == "darwin" and not args.validate_only
        sdk = args.sdk
        compiler = shutil.which("clang")
        if native:
            compiler = run(["xcrun", "--find", "clang"], "find-clang").stdout.strip()
            sdk = Path(run(["xcrun", "--sdk", "macosx", "--show-sdk-path"], "find-sdk").stdout.strip())
        require(args.validate_only or sdk, "Linux requires --sdk or --validate-only; no native fallback")
        results = {}
        for variant in variants:
            name = variant["name"]
            tree = review / "build" / name
            tree.mkdir(parents=True, exist_ok=True)
            xfile, generated, wrapper = (tree / n for n in ("VisualDimming.x", "Generated.m", "main.m"))
            xfile.write_text(variant["source"])
            output = run(["perl", logos, "-c", "generator=internal", xfile], "logos-" + name)
            require(output.returncode == 0, name + ": real Logos generation failed")
            require(output.stdout.count("_logos_register_hook(") == 3 and "MSHookMessageEx" not in output.stdout,
                    name + ": expected exactly two actual internal hook registrations")
            generated.write_text(output.stdout)
            includes = [ROOT / "tests/test_visual_class_cache_namespace.h", generated]
            wrapper.write_text("".join('#include ' + json.dumps(str(p)) + '\n' for p in includes) +
                "#undef NSClassFromString\n#undef objc_getClass\n#undef method_setImplementation\n#undef class_addMethod\n" +
                '#include ' + json.dumps(str(ROOT / "tests/test_visual_class_cache.m")) + '\n')
            detail = dict(name=name, source_sha256=digest(variant["source"]),
                          generated_sha256=digest(output.stdout), generated=True, syntax_checked=False, compiled=False)
            report["variants"].append(detail)
            if args.validate_only:
                continue
            common = [compiler, "-isysroot", sdk, "-std=gnu11", "-fobjc-arc", "-fblocks",
                      "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-Wno-unused-parameter",
                      "-Wno-unused-variable", "-Wno-deprecated-declarations", "-I", ROOT / "src",
                      "-I", ROOT / "tests/stubs", "-DRTVCC_CACHED=" + ("0" if name == "fixed-30" else "1")]
            executable = tree / "fixture"
            argv = common + (["-framework", "Foundation", wrapper, "-o", executable] if native else
                             ["-target", args.target, "-fsyntax-only", wrapper])
            compiled = run(argv, "compile-" + name)
            require(compiled.returncode == 0, name + ": COMPILE FAILED; not a mutation kill")
            detail["syntax_checked"] = True
            if not native:
                continue
            detail["compiled"] = True
            process = run([executable], "run-" + name)
            match = re.search(r"RTVCC_RESULT checks=(\d+) failures=(\d+)", process.stdout)
            require(match and "UNEXPECTED_EXCEPTION" not in process.stderr, name + ": uncontrolled crash/exception is not a kill")
            result = dict(checks=int(match[1]), failures=int(match[2]), samples=[json.loads(line[13:])
                for line in process.stdout.splitlines() if line.startswith("RTVCC_SAMPLE ")])
            require(result["checks"] == 327 and len(result["samples"]) == 120, name + ": exact assertion/sample manifest drift")
            if "expected_assertion" in variant:
                marker = "ASSERTION_FAILED check=" + variant["expected_assertion"] + "\n"
                require(process.returncode == 1 and result["failures"] > 0 and marker in process.stderr,
                        name + ": missing exact controlled assertion; no kill credit")
                require(result["checks"] == results["current"]["checks"], name + ": assertion count drift")
                report["killed_mutations"].append(name)
            else:
                require(process.returncode == 0 and result["failures"] == 0, name + ": positive fixture failed")
            results[name] = result
        report["generation_passed"] = True
        report["syntax_passed"] = not args.validate_only
        if native:
            require(results["current"] == results["fixed-30"], "A/B safety/ABI/live-query trace drift")
            require(len(report["killed_mutations"]) == len(controls), "not all compiled mutants killed")
            report.update(native=True, native_executed=True, native_results=results)
        report["passed"] = True
    except Exception as error:
        report["error"] = str(error)
        print("FAIL: " + str(error), file=sys.stderr)
    finally:
        require(all(p.read_bytes() == text for p, text in originals.items()), "test changed watched inputs")
        (review / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    if report["passed"]:
        print("PASS: class-cache " + ("native A/B + runtime mutants" if report["native"] else
              "actual Logos + Apple SDK ARC syntax only" if report["syntax_passed"] else "actual Logos generation only"))
        print("variants=" + str(len(report["variants"])) + "; native_executed=" + str(report["native_executed"]))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
