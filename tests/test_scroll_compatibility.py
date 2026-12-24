#!/usr/bin/env python3
"""ACTUAL FCU Logos hooks, macOS Foundation native regression + negative controls.

THEOS=/path/to/theos python3 tests/test_scroll_compatibility.py
Portable: python3 tests/test_scroll_compatibility.py --validate-only
RT_SCROLL_REVIEW_DIR selects JSON/log/generated-source artifacts (no device writes).
Only public CA setters are required, not missing/private UIKit setters. The CA
stubs are not UIKit physics, rendering, copying or real CoreAnimation validation.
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

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src/FakeClockUpCompatibility.x"
POLICY = ROOT / "src/FakeClockUpScrollPolicy.h"
FIXTURE = ROOT / "tests/test_scroll_compatibility.m"
STUBS = ROOT / "tests/scroll_compatibility_stubs"
UPSTREAM = ROOT / "third_party/fakeclockup/upstream"
PIN = "753f09310664a55b018b44459f3ee56beacacd81"
UPSTREAM_SHA = "ad2dcf0ee624b28769fb9f9b18f2ffd8dec5cbc23902139ca3899c238c79ff75"
COMMON_SHA = "701411e743a3b59119af8472411923991b743c2b0c45b93c0f3dfde471bcbf33"
CASES = ("protected-bounds", "protected-origin", "protected-x", "protected-y",
         "unrelated", "conservative", "disabled", "unlisted", "blacklisted",
         "springboard-disabled", "blacklist-allowed", "repeating", "restore-exception",
         "nested-restore", "tls-isolation", "late-keypath", "spring-settling")
EXPECTED_CHECKS = 504  # strict successful path including pthread_create/join
CALL = "RTFCUShouldTimeScale(self, YES, RTFCUEffectiveListedApps(config), isRestoring)"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"anchor must occur once: {old!r} (got {text.count(old)})")
    return text.replace(old, new, 1)


def mutations(source, policy):
    """name, source, policy, isolated case, required semantic assertion."""
    result = []
    # Independently bypass each spring setter's classifier, never the whole source.
    for selector, assertion in (("Damping", "damping"), ("Stiffness", "stiffness"),
                                ("Velocity", "velocity"), ("Duration", "duration")):
        spring = re.search(r"%hook CASpringAnimation(.*?)%end", source, re.S).group(1)
        method = re.search(r"- \(void\)set" + selector + r":.*?(?=\n- \(void\)|\Z)", spring, re.S).group(0)
        changed = replace_once(method, CALL, "(config.enabled && config.listed && !isRestoring)")
        result.append(("spring-" + selector.lower() + "-guard", replace_once(source, method, changed),
                       policy, "protected-bounds", "spring-" + assertion + "-native"))
    ca = re.search(r"%hook CAAnimation\n(.*?)%end", source, re.S).group(1)
    changed = replace_once(ca, CALL, "(config.enabled && config.listed && !isRestoring)")
    result.append(("ca-duration-guard", replace_once(source, ca, changed), policy,
                   "protected-bounds", "basic-duration-native"))
    for path, case in (("bounds", "protected-bounds"), ("bounds.origin", "protected-origin"),
                       ("bounds.origin.x", "protected-x"), ("bounds.origin.y", "protected-y")):
        result.append(("omit-" + case, source,
                       replace_once(policy, '@"' + path + '"', '@"MUTANT.' + path + '"'),
                       case, "basic-duration-native"))
    # Master-switch admission is checked before any setter chooses passthrough.
    changed = replace_once(source,
        "return config.enabled && config.listed && config.multiplier != 1.0f && !config.saving;",
        "return config.listed && config.multiplier != 1.0f && !config.saving;")
    result.append(("ignore-enabled", changed, policy, "disabled", "bypass-basic-native"))
    changed = replace_once(source, "config.enabled && config.listed &&", "config.enabled &&")
    changed = replace_once(changed, "return config.listed && RTBalancedAllowsAnimation(",
                           "return RTBalancedAllowsAnimation(")
    result.append(("ignore-listed", changed, policy, "unlisted", "bypass-basic-native"))
    for name, old, new, case, assertion in (
        ("classifier-bypassed", "!RTFCUShouldPreserveScrollTiming(animation)", "(animation != nil)", "protected-bounds", "basic-duration-native"),
        ("global-scaling-disabled", "return enabled && listed && !restoring &&", "return NO && enabled && listed && !restoring &&", "unrelated", "basic-duration-scaled"),
        ("nonproperty-exempt", "class]]) return NO;", "class]]) return YES;", "conservative", "nonproperty-duration-scaled"),
    ):
        result.append((name, source, replace_once(policy, old, new), case, assertion))
    for name, old, new, case, assertion in (
        ("double-spring-duration", "duration *= config.multiplier;", "duration *= config.multiplier * config.multiplier;", "unrelated", "spring-duration-scaled-once"),
        ("spring-settling-double-scaled", "BOOL durationAlreadyScaled = self.fcuSpringScaled != nil &&\n            duration == self.settlingDuration;", "BOOL durationAlreadyScaled = NO;", "spring-settling", "settling-derived-not-double-scaled"),
        ("spring-settling-original-scaled", "RTFCUOriginalDurationNumber(duration / config.multiplier);", "RTFCUOriginalDurationNumber(duration);", "spring-settling", "settling-derived-native-original"),
        ("spring-settling-unmarked", "        self.fcuSpringScaled = @YES;\n        stiffness /=", "        stiffness /=", "spring-settling", "settling-derived-not-double-scaled"),
        ("lost-finally", "@finally { isRestoring = previous; }", "@finally { (void)previous; }", "restore-exception", "after-exception-duration-scaled"),
        ("lost-nested-state", "@finally { isRestoring = previous; }", "@finally { isRestoring = NO; }", "nested-restore", "nested-previous-tls-preserved"),
        ("skip-repeat-restore", "if (original)", "if (NO)", "repeating", "repeat-native-duration"),
        ("stale-protected-record", "anim.fcuOriginalDuration = nil;", "(void)anim;", "late-keypath", "protected-new-write-no-stale-restore"),
        ("global-restore-state", "static __thread BOOL isRestoring;", "static BOOL isRestoring;", "tls-isolation", "other-thread-duration-scaled"),
    ):
        result.append((name, replace_once(source, old, new), policy, case, assertion))
    return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def logos_path(requested):
    if requested:
        paths = [Path(requested)]
    else:
        paths = [Path(os.environ.get("THEOS", "/nonexistent")) / "bin/logos.pl",
                 Path("/var/minis/workspace/logos/bin/logos.pl"),
                 Path("/var/minis/workspace/official-research/theos/bin/logos.pl")]
        if shutil.which("logos.pl"):
            paths.append(Path(shutil.which("logos.pl")))
    for path in paths:
        if not path.is_file():
            continue
        # Some research checkouts store a symlink as its literal target text.
        raw = path.read_text().strip()
        if "\n" not in raw and raw.startswith("../"):
            path = (path.parent / raw).resolve()
        if path.is_file() and ("use " in path.read_text() or path.read_text().startswith("#!")):
            return path.resolve()
    return None


def command(argv, label, review, commands):
    entry = {"label": label, "argv": [str(x) for x in argv]}
    commands.append(entry)
    try:
        result = subprocess.run(entry["argv"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        entry["returncode"] = result.returncode
        (review / (label + ".stdout.txt")).write_text(result.stdout)
        (review / (label + ".stderr.txt")).write_text(result.stderr)
        return result
    except subprocess.TimeoutExpired:
        entry["timeout"] = True
        raise


def require(okay, message, result=None):
    if not okay:
        if result:
            sys.stderr.write((result.stdout + result.stderr)[-5000:])
        raise RuntimeError(message)


def validate():
    ast.parse(Path(__file__).read_text())
    source, policy, fixture = SOURCE.read_text(), POLICY.read_text(), FIXTURE.read_text()
    manifest = re.search(r"normalCases = @\[(.*?)\];", fixture, re.S)
    require(manifest and tuple(re.findall(r'@"([^"]+)"', manifest.group(1))) == CASES, "case manifest drift")
    require(digest(UPSTREAM / "Tweak.x") == UPSTREAM_SHA, "pinned upstream sentinel SHA mismatch")
    require(digest(UPSTREAM / "Common.h") == COMMON_SHA, "pinned Common.h SHA mismatch")
    for relative in ("UIKit/UIKit.h", "QuartzCore/QuartzCore.h", "roothide.h", "namespace.h"):
        require((STUBS / relative).is_file(), "missing stub " + relative)
    controls = mutations(source, policy)
    require(len(controls) >= 8 and len({x[0] for x in controls}) == len(controls), "mutation manifest invalid")
    for name, changed, header, case, assertion in controls:
        require(case in CASES and assertion in fixture and (changed != source or header != policy),
                "invalid mutation " + name)
    # Do not accept a handwritten simulation as the native implementation.
    require("RTFCUShouldTimeScale(" not in fixture and "_logos_method" not in fixture,
            "fixture must invoke hooks, not duplicate/call handwritten hook bodies")
    return {"native": False, "validation_only": True, "passed": False,
            "positive_cases": len(CASES), "expected_positive_checks": EXPECTED_CHECKS,
            "baseline_controls": 1, "mutation_controls": len(controls),
            "upstream_commit": PIN, "upstream_sha256": UPSTREAM_SHA,
            "source_sha256": digest(SOURCE), "policy_sha256": digest(POLICY),
            "common_sha256": digest(UPSTREAM / "Common.h"),
            "limits": ["macOS Foundation + public CA stubs only; no UIKit/private setter requirement",
                       "No device/render/scroll-physics proof; no real CoreAnimation class ABI proof",
                       "No animation-copy coverage; addAnimation commit-boundary keyPath repair is covered."]}


def generate_tree(build, name, source, policy, logos, review, commands, baseline=False,
                  balanced_policy=None):
    tree = build / name
    src = tree / "src"
    src.mkdir(parents=True, exist_ok=True)
    third = tree / "third_party/fakeclockup/upstream"
    third.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(UPSTREAM / "Common.h", third / "Common.h")
    shutil.copyfile(UPSTREAM / "Common.h", src / "Common.h")  # pinned upstream relative include
    (src / "FakeClockUpScrollPolicy.h").write_text(policy)
    if not baseline and '#import "FCUTransitionPolicy.h"' in source:
        transition_policy = ROOT / "src/FCUTransitionPolicy.h"
        require(transition_policy.is_file(), "missing actual FCUTransitionPolicy.h")
        shutil.copyfile(transition_policy, src / "FCUTransitionPolicy.h")
        require((src / "FCUTransitionPolicy.h").read_bytes() == transition_policy.read_bytes(),
                name + ": FCUTransitionPolicy.h copy mismatch")
    (src / "BalancedPowerPolicy.h").write_text(
        (ROOT / "src/BalancedPowerPolicy.h").read_text() if balanced_policy is None else balanced_policy)
    input_path = src / ("Tweak.x" if baseline else "FakeClockUpCompatibility.x")
    input_path.write_text(source)
    result = command(["perl", logos, "-c", "generator=internal", input_path], "logos-" + name, review, commands)
    require(result.returncode == 0, name + ": Logos generation failed", result)
    generated = result.stdout
    require("_logos_register_hook" in generated and "MSHookMessageEx" not in generated, "internal Logos generator required")
    require(generated.count("_logos_register_hook(") >= 7, "missing hook installations")
    constructors = re.findall(r"constructor\)\)\s+void\s+(\w+)\(", generated)
    require(len(constructors) == 1, "expected exactly one actual Logos constructor")
    require(all(f'objc_getClass("{cls}")' in generated for cls in ("CAAnimation", "CASpringAnimation", "CALayer")), "hook class manifest drift")
    output = src / "Generated.m"
    output.write_text(generated)
    wrapper = tree / "main.m"
    wrapper.write_text('#include "src/Generated.m"\n' +
                       ('#define RT_TEST_CURRENT_SNAPSHOT 1\n' if 'RTFCUConfig' in source else '') +
                       '#define RT_SCROLL_INSTALL() ' + constructors[0] + '(0, NULL, NULL)\n' +
                       '#define RT_SCROLL_REFRESH_STATE() ' +
                       ('((void)0)' if baseline else 'RTFCURefreshPowerState()') + '\n' +
                       '#include ' + json.dumps(str(FIXTURE)) + '\n')
    return wrapper

def run_all(review, summary, logos, portable):
    commands = []
    report = dict(summary, commands=commands, logos=str(logos), passed=False,
                  compiled_variants=0, executed_variants=0)
    watched = [SOURCE, POLICY, UPSTREAM / "Tweak.x", UPSTREAM / "Common.h"]
    originals = {p: p.read_bytes() for p in watched}
    try:
        build = review / "build"
        build.mkdir(exist_ok=True)
        source, policy = SOURCE.read_text(), POLICY.read_text()
        variants = [("current", source, policy, None, None),
                    ("upstream-sentinel", (UPSTREAM / "Tweak.x").read_text(), policy,
                     "protected-bounds", "basic-duration-native"), *mutations(source, policy)]
        compiler = sdk = None
        if not portable:
            require(sys.platform == "darwin", "Native requires macOS Foundation; use --validate-only on Linux")
            xcrun = shutil.which("xcrun")
            require(xcrun, "xcrun/Apple command line tools required")
            compiler = subprocess.check_output([xcrun, "--find", "clang"], text=True).strip()
            sdk = subprocess.check_output([xcrun, "--sdk", "macosx", "--show-sdk-path"], text=True).strip()
            report.update(native=True, validation_only=False)
        generated_names, killed = [], []
        for name, text, header, case, assertion in variants:
            wrapper = generate_tree(build, name, text, header, logos, review, commands,
                                    baseline=(name == "upstream-sentinel"))
            generated_names.append(name)
            if portable:
                continue
            executable = wrapper.parent / "fixture"
            compile_result = command([compiler, "-isysroot", sdk, "-fobjc-arc", "-fblocks",
                                      "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
                                      "-Wno-unused-function", "-Wno-unused-variable",
                                      "-Wno-deprecated-declarations", "-I", STUBS,
                                      "-include", STUBS / "namespace.h", "-framework", "Foundation",
                                      wrapper, "-o", executable], "compile-" + name, review, commands)
            require(compile_result.returncode == 0, name + ": COMPILE FAILED (not a caught regression)", compile_result)
            report["compiled_variants"] += 1
            argv = [executable] + (["--case", case] if case else [])
            result = command(argv, "run-" + name, review, commands)
            report["executed_variants"] += 1
            match = re.search(r"RT_SCROLL_RESULT cases=(\d+) checks=(\d+) failures=(\d+)", result.stdout)
            require(match is not None and "UNEXPECTED_EXCEPTION" not in result.stderr,
                    name + ": no controlled result; crash/exception is not a kill", result)
            if case:
                marker = f"ASSERTION_FAILED case={case} check={assertion}\n"
                require(result.returncode == 1 and int(match[1]) == 1 and int(match[3]) > 0 and marker in result.stderr,
                        name + ": expected targeted runtime assertion " + marker.strip(), result)
                item = {"name": name, "case": case, "expected_assertion": assertion,
                        "checks": int(match[2]), "failures": int(match[3]), "compiled": True}
                if name == "upstream-sentinel":
                    report["upstream_sentinel"] = item
                else:
                    killed.append(item)
            else:
                require(result.returncode == 0 and int(match[1]) == len(CASES) and int(match[2]) == EXPECTED_CHECKS and int(match[3]) == 0,
                        "current: positive assertions failed", result)
                report["positive_result"] = {"cases": int(match[1]), "checks": int(match[2]), "failures": 0}
        report["generated_variants"] = generated_names
        report["mutations_killed"] = killed
        if portable:
            report.update(portable_generation_passed=True, passed=False)
            print(f"PASS portable source/Logos validation ONLY: cases={len(CASES)}; "
                  f"generated_variants={len(generated_names)}; native NOT run")
        else:
            report["passed"] = True
            print(f"PASS native ACTUAL FCU: cases={len(CASES)} checks={report['positive_result']['checks']}; "
                  f"upstream-sentinel=1/1; mutations={len(killed)}/{len(variants) - 2}")
    except Exception as error:
        report["error"] = str(error)
        raise
    finally:
        changed = [str(p) for p, value in originals.items() if p.read_bytes() != value]
        report["production_inputs_unchanged"] = not changed
        if changed:
            report["passed"] = False
            report["changed_inputs"] = changed
        (review / ("local-validation.json" if portable else "native-results.json")).write_text(
            json.dumps(report, indent=2) + "\n")
        require(not changed, "production inputs changed concurrently or during runner: " + str(changed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--logos", type=Path, help="Explicit real logos.pl (else $THEOS/bin/logos.pl)")
    parser.add_argument("--review-dir", type=Path,
                        default=Path(os.environ.get("RT_SCROLL_REVIEW_DIR", str(ROOT.parent / "scroll-test-review"))))
    args = parser.parse_args()
    review = args.review_dir.resolve()
    review.mkdir(parents=True, exist_ok=True)
    summary = {"native": False, "validation_only": args.validate_only, "passed": False}
    try:
        if not args.validate_only and sys.platform != "darwin":
            raise RuntimeError("Native requires macOS Foundation; use --validate-only on Linux")
        summary = validate()
        logos = logos_path(args.logos)
        if logos is None:
            if not args.validate_only or args.logos is not None:
                raise RuntimeError("Actual Logos Perl missing: set THEOS or --logos; "
                                   "explicit --logos never silently degrades")
            summary.update(portable_source_passed=True, portable_generation_passed=False,
                           logos_unavailable=True, compiled_variants=0, executed_variants=0)
            (review / "local-validation.json").write_text(json.dumps(summary, indent=2) + "\n")
            print(f"PASS portable source validation ONLY: cases={len(CASES)} mutations={summary['mutation_controls']}; "
                  "Logos unavailable; generation and native NOT run")
        else:
            run_all(review, summary, logos, args.validate_only)
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError, AttributeError) as error:
        failure = dict(summary, error=str(error), native=False, passed=False)
        (review / "invocation-failure.json").write_text(json.dumps(failure, indent=2) + "\n")
        print(f"FAIL FCU scroll fixture: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
