#!/usr/bin/env python3
"""Actual RelaxTune lazy network lifecycle, Apple Foundation + pinned real Logos.

Native (macOS): python3 tests/test_lazy_network.py --logos /path/to/logos/bin/logos.pl
Portable: same command with --validate-only (generation ONLY, never native).
RT_LAZY_NETWORK_REVIEW_DIR selects generated sources, command logs and REPORT.json.
The only generated-code edit removes constructor ATTRIBUTES, not constructor
bodies: the fixture calls the actual sole main constructor. The separate
startup-read comparison checks all original/current constructor permutations.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
STUBS = TESTS / "lazy_network_stubs"
PIN = "365a4e7028234e90bc2cbc724e5c87607130d3b3"
ORDERS = ("single-main-startup",)
CASES = ("cold-default", "notify-network", "notify-tcp", "master-disabled", "springboard", "nonapp",
         "symbol-retry", "burst", "during-read")
LIMITS = [
    "Native means Apple macOS Foundation + real internal-Logos hooks on namespaced fixtures, NOT iOS/dyld/PAC/Substrate/device proof.",
    "MSHookFunction changes only the mock socket dispatch entry and forwards to the controlled original; it never patches host libc.",
    "Actual Settings.m and NetworkPolicy.h execute; preferences, Darwin bus, dispatch scheduling, respring and timer boundaries are isolated.",
    "Constructor attributes alone are removed from generated copies; actual ctor bodies are called once per process in each possible order.",
    "Fresh processes isolate process-lifetime CAS state; no production flags/once tokens are reset by the fixture.",
    "Counts are explicit hook installations/API calls/policy writes, not memory MB, allocation, CPU, latency, battery or performance measurements.",
    "Socket original returns and errno are controlled; real local TCP policy remains independently covered by tests/test_network.c.",
    "Darwin callbacks are captured and queued main work is drained deterministically, not a real OS notification/main-runloop concurrency test.",
]


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replace(text, old, new, count=1):
    require(text.count(old) == count, f"mutation anchor count {text.count(old)} != {count}: {old}")
    return text.replace(old, new)


def region(text, signature):
    start = text.index(signature)
    end = text.index("\n}", start) + 2
    return text[start:end]


def controls(tweak, network):
    """Variants change real copied production source; fixture never supplies its logic."""
    out = []
    def add(name, t, n, case, assertion, matrix=()):
        require(t != tweak or n != network, "unchanged control " + name)
        out.append(dict(name=name, tweak=t, network=n, case=case, assertion=assertion, matrix=list(matrix)))
    app = region(tweak, "void RTInstallAppNetworkHooksIfNeeded(void) {")
    tcp = region(network, "void RTInstallSocketHookIfNeeded(void) {")
    callback = region(tweak, "static void RTSettingsChanged(")
    apply = region(tweak, "static void RTApplySettingsFlags(")
    queue = region(tweak, "static void RTQueueSettingsReload(")
    add("url-ignore-master", replace(tweak, app, replace(app, "!atomic_load(&RTEnabled) || ", "")),
        network, "master-disabled", "master-disabled-startup-no-installs")
    add("socket-ignore-master", tweak,
        replace(network, tcp, replace(tcp, "!atomic_load(&RTEnabled) || ", "")),
        "master-disabled", "master-disabled-startup-no-installs")
    # Do not call factories AFTER the duplicate installation in this isolated
    # case: the semantic counter assertion, never recursion/crash, kills it.
    add("url-no-once", replace(tweak, app, replace(replace(app, "atomic_load(&RTAppNetworkHooksInstalled) || ", ""),
        "atomic_compare_exchange_strong(&RTAppNetworkHooksInstalled, &expected, true)", "YES")),
        network, "cold-default", "repeated-notifications-no-install")
    add("socket-no-once", tweak, replace(network, tcp, replace(replace(tcp, "atomic_load(&RTSocketHookInstalled) || ", ""),
        "if (!atomic_compare_exchange_strong(&RTSocketHookInstalled, &expected, true)) return;", "(void)expected;")),
        "matrix", "repeated-notifications-no-install", (1, 0, 1))
    add("missing-url-notification-install", replace(tweak, apply,
        replace(apply, "RTInstallAppNetworkHooksIfNeeded();", "(void)0;")), network,
        "notify-network", "first-notification-installs-only-own-feature")
    add("missing-socket-notification-install", replace(tweak, apply,
        replace(apply, "RTInstallSocketHookIfNeeded();", "(void)0;")), network,
        "notify-tcp", "first-notification-installs-only-own-feature")
    add("socket-wrong-feature", tweak, replace(network, tcp,
        replace(tcp, "atomic_load(&RTTCPNoDelay)", "atomic_load(&RTNetwork)")),
        "cold-default", "cold-admission-matrix")
    add("missing-symbol-sticky-once", tweak, replace(network,
        "atomic_store(&RTSocketHookInstalled, false);", "(void)0;"),
        "symbol-retry", "notification-retries-missing-symbol")
    add("url-double-original", replace(tweak, "NSURLSessionConfiguration *config = %orig;",
        "NSURLSessionConfiguration *config = %orig; (void)%orig;", 2), network,
        "cold-default", "url-original-exact-once")
    add("socket-double-original", tweak, replace(network,
        "int fd = RTOriginalSocket(domain, type, protocol);",
        "int fd = RTOriginalSocket(domain, type, protocol); (void)RTOriginalSocket(domain, type, protocol);"),
        "matrix", "socket-original-exact-once", (1, 0, 1))
    add("url-no-app-eligibility", replace(tweak, app,
        replace(app, "!RTShouldLoadAppHooks() ||", "")), network,
        "nonapp", "direct-installer-process-guard")
    add("socket-no-springboard-guard", tweak, replace(network, tcp, replace(tcp,
        '[NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.apple.springboard"] ||', "")),
        "springboard", "direct-installer-process-guard")
    add("socket-runtime-ignore-master", tweak, replace(network,
        "if (!atomic_load(&RTEnabled) || !atomic_load(&RTTCPNoDelay)) return fd;",
        "if (!atomic_load(&RTTCPNoDelay)) return fd;"),
        "notify-tcp", "socket-policy-write-count")
    ctor = tweak[tweak.index("%ctor {"):]
    add("missing-socket-startup-install", replace(tweak, ctor,
        replace(ctor, "RTInstallSocketHookIfNeeded();", "(void)0;")), network,
        "matrix", "cold-admission-matrix", (1, 0, 1))
    add("missing-startup-settings-load", replace(tweak, ctor,
        replace(ctor, "RTLoadSettings(RTSpringBoard);", "(void)0;")), network,
        "master-disabled", "master-disabled-startup-no-installs")
    load = "RTLoadSettings(RTSpringBoard);"
    claim = "if (atomic_exchange(&RTSettingsReloadQueued, true)) return;"
    clear = "atomic_store(&RTSettingsReloadQueued, false);"
    add("notification-no-coalescing", replace(tweak, callback,
        replace(callback, claim, "(void)0;")), network, "burst", "burst-queues-one-main-block")
    add("notification-sticky-queued", replace(tweak, queue,
        replace(queue, clear, "(void)0;")), network, "burst", "notification-queues-once")
    followup = "if (atomic_load(&RTSettingsPending) != 0 &&\n            !atomic_exchange(&RTSettingsReloadQueued, true)) RTQueueSettingsReload();"
    add("notification-lost-followup", replace(tweak, queue,
        replace(queue, followup, "(void)0;")), network,
        "during-read", "mid-read-notification-queues-followup")
    add("notification-wrong-process", replace(tweak, apply,
        replace(apply, load, "RTLoadSettings(NO);")), network,
        "springboard", "notification-exact-preference-keys")
    add("notification-missing-reload", replace(tweak, apply,
        replace(apply, load, "(void)0;")), network,
        "notify-tcp", "notification-reloads-real-settings")
    add("notification-missing-visual-request", replace(tweak, apply,
        replace(apply, "if (RTSpringBoard && (flags & (RTReloadFull | RTReloadEnabled | RTReloadDesktop)))\n        RTInstallVisualDimmingHooks(YES);", "(void)0;")), network,
        "springboard", "springboard-notification-requests-visual-install")
    add("url-redundant-lookup", replace(tweak, "atomic_load(&RTAppNetworkHooksInstalled) || ", ""), network,
        "cold-default", "no-repeat-identity-queries")
    add("socket-redundant-lookup", tweak, replace(network, "atomic_load(&RTSocketHookInstalled) || ", ""),
        "matrix", "no-repeat-identity-queries", (1, 0, 1))
    add("network-as-desktop", replace(tweak, 'CFSTR("com.12233sjjs.relaxtune.network"),\n            NULL, CFNotificationSuspensionBehaviorDeliverImmediately)', 'CFSTR("com.12233sjjs.relaxtune.desktop"),\n            NULL, CFNotificationSuspensionBehaviorDeliverImmediately)'), network,
        "cold-default", "app-ignores-desktop")
    return out


def command(argv, label, review, report):
    entry = dict(label=label, argv=[str(x) for x in argv], cwd=str(ROOT),
                 stdout=label + ".stdout.txt", stderr=label + ".stderr.txt")
    report["commands"].append(entry)
    try:
        result = subprocess.run(entry["argv"], cwd=ROOT, capture_output=True, text=True, timeout=120)
        entry["returncode"] = result.returncode
        stdout, stderr = result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        entry.update(timeout=True, returncode=None)
        stdout, stderr = error.stdout or "", error.stderr or ""
        if isinstance(stdout, bytes): stdout = stdout.decode(errors="replace")
        if isinstance(stderr, bytes): stderr = stderr.decode(errors="replace")
        (review / entry["stdout"]).write_text(stdout)
        (review / entry["stderr"]).write_text(stderr)
        raise RuntimeError(label + ": timed out, NOT a mutation kill") from error
    (review / entry["stdout"]).write_text(stdout)
    (review / entry["stderr"]).write_text(stderr)
    return result


def find_logos(requested, review, report):
    choices = [Path(requested)] if requested else []
    if os.environ.get("THEOS"): choices.append(Path(os.environ["THEOS"]) / "bin/logos.pl")
    if shutil.which("logos.pl"): choices.append(Path(shutil.which("logos.pl")))
    for path in choices:
        if not path.is_file(): continue
        raw = path.read_text().strip()
        if "\n" not in raw and raw.startswith("../"): path = path.parent / raw
        path = path.resolve()
        if not path.is_file(): continue
        rev = command(["git", "-C", path.parent, "rev-parse", "HEAD"], "logos-revision", review, report)
        require(rev.returncode == 0 and rev.stdout.strip() == PIN,
                "Use actual Logos checkout at " + PIN + "; wrong/unverifiable revision")
        report["logos"] = dict(path=str(path), commit=PIN, sha256=sha(path),
            modules={str(p.relative_to(path.parent)): sha(p) for p in sorted((path.parent / "lib").rglob("*.pm"))})
        require(report["logos"]["modules"], "Logos implementation modules missing")
        return path
    raise RuntimeError("Real pinned Logos required even for --validate-only; pass --logos or THEOS")


def generate(variant, logos, review, report):
    tree = review / "build" / variant["name"]
    src = tree / "src"
    src.mkdir(parents=True, exist_ok=True)
    for name in ("Settings.h", "Settings.m", "Animation.h", "BalancedPowerPolicy.h", "NetworkPolicy.h"):
        shutil.copyfile(ROOT / "src" / name, src / name)
    ctors = {}
    generated_manifest = dict(name=variant["name"], inputs={}, outputs={})
    for name, text in (("Tweak", variant["tweak"]), ("Network", variant["network"])):
        source = src / (name + ".x")
        source.write_text(text)
        generated_manifest["inputs"][source.name] = sha(source)
        result = command(["perl", logos, "-c", "generator=internal", source],
                         "logos-" + variant["name"] + "-" + name, review, report)
        require(result.returncode == 0, name + ": Logos generation failed, NOT a mutation kill")
        generated = result.stdout
        constructors = re.findall(r"static\s+__attribute__\(\(constructor\)\)\s+void\s+(\w+)\(", generated)
        attribute = "__attribute__((constructor))"
        expected_ctors = 1 if name == "Tweak" else 0
        require(len(constructors) == expected_ctors and generated.count(attribute) == expected_ctors,
                name + ": unexpected actual constructor count")
        ctors[name] = constructors[0] if constructors else None
        if name == "Tweak":
            require(generated.count("_logos_register_hook(") == 3 and "MSHookMessageEx" not in generated,
                    "actual internal Logos must register exactly the two URLSession methods")
            require('objc_getClass("NSURLSessionConfiguration")' in generated,
                    "actual URLSession class lookup missing")
        else:
            require("MSHookFunction(" in generated and "RTConfigureNewSocket(" in generated,
                    "actual socket replacement/installation missing")
        raw = src / (name + ".logos.m")
        raw.write_text(generated)
        controlled = src / (name + ".generated.m")
        # Deliberate, disclosed harness-only transformation. No source algorithm,
        # constructor body, hook body, CAS or notification logic is rewritten.
        controlled.write_text(generated.replace(attribute, ""))
        generated_manifest["outputs"][name] = dict(raw=str(raw), raw_sha256=sha(raw),
            controlled=str(controlled), controlled_sha256=sha(controlled), constructor=ctors[name],
            transformation="remove exactly one __attribute__((constructor)); all other bytes retained")
    wrapper = tree / "main.m"
    wrapper.write_text('#include ' + json.dumps(str(STUBS / "namespace.h")) + '\n' +
        '#include "src/Settings.m"\n#include "src/Tweak.generated.m"\n#include "src/Network.generated.m"\n' +
        '#define RT_LAZY_TWEAK_CTOR() ' + ctors["Tweak"] + '(0, NULL, NULL)\n' +
        '#define RT_LAZY_EXPECT_SOCKET_LOOKUPS 1\n' +
        '#include ' + json.dumps(str(TESTS / "test_lazy_network.m")) + '\n')
    generated_manifest["wrapper_sha256"] = sha(wrapper)
    report["generated_variants"].append(generated_manifest)
    return wrapper


def compile_native(wrapper, name, compiler, sdk, review, report):
    executable = wrapper.parent / "fixture"
    result = command([compiler, "-isysroot", sdk, "-std=gnu11", "-fobjc-arc", "-fblocks",
        "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter", "-Wno-unused-function",
        "-Wno-unused-variable", "-Wno-deprecated-declarations", "-I", STUBS,
        "-framework", "Foundation", wrapper, "-o", executable], "compile-" + name, review, report)
    require(result.returncode == 0, name + ": COMPILE FAILED (never a caught regression); see command stderr")
    report["compiled_variants"].append(name)
    return executable


def scenario(case, matrix=()):
    return (case, *[str(x) for x in matrix])


def execute(executable, variant, selected, order, assertion, expected_checks, review, report):
    case, *matrix = selected
    label = "run-" + variant + "-" + "-".join(selected) + "-" + order
    result = command([executable, case, order, *matrix], label, review, report)
    matches = re.findall(r"RT_LAZY_RESULT cases=(\d+) checks=(\d+) failures=(\d+)", result.stdout)
    require(len(matches) == 1 and "UNEXPECTED_EXCEPTION" not in result.stderr,
            label + ": no complete controlled result; crash/exception is NOT a kill")
    cases, checks, failures = map(int, matches[0])
    require(cases == 1 and checks > 20, label + ": incomplete fixture")
    if expected_checks is not None:
        require(checks == expected_checks, label + ": check-count drift, NOT an accepted kill")
    samples = [json.loads(line[len("RT_LAZY_SAMPLE "):]) for line in result.stdout.splitlines()
               if line.startswith("RT_LAZY_SAMPLE ")]
    require(len(samples) == 1 and samples[0]["case"] == case and samples[0]["order"] == order,
            label + ": missing/faulty counter sample")
    if assertion:
        marker = f"ASSERTION_FAILED case={case} check={assertion}\n"
        require(result.returncode == 1 and failures > 0 and marker in result.stderr,
                label + ": expected exact runtime assertion " + assertion + "; compile failure/crash/timeout/unrelated assertion is NOT a kill")
    else:
        require(result.returncode == 0 and failures == 0 and "ASSERTION_FAILED" not in result.stderr,
                label + ": positive native assertions failed")
    row = dict(variant=variant, scenario=list(selected), order=order, compiled=True, executed=True,
        checks=checks, failures=failures, negative=bool(assertion), expected_assertion=assertion,
        sample=samples[0], returncode=result.returncode)
    report["native_results"].append(row)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logos", type=Path)
    parser.add_argument("--validate-only", action="store_true", help="real Logos generation only, no native claims")
    args = parser.parse_args()
    review = Path(os.environ.get("RT_LAZY_NETWORK_REVIEW_DIR", ROOT / "work/lazy-network-review")).resolve()
    require(review != ROOT and ROOT not in review.parents or review == ROOT / "work/lazy-network-review" or
            (ROOT / "work") in review.parents, "review output must be outside source or under work/")
    review.mkdir(parents=True, exist_ok=True)
    report = dict(schema=1, passed=False, native=False, validation_only=args.validate_only,
        validation_passed=False, source_root=str(ROOT), review_dir=str(review), commands=[],
        generated_variants=[], compiled_variants=[], native_results=[], killed_mutations=[], limits=LIMITS)
    watched = [ROOT / "src" / name for name in ("Tweak.x", "Network.x", "Settings.h", "Settings.m",
               "Animation.h", "BalancedPowerPolicy.h", "NetworkPolicy.h")]
    watched += [Path(__file__), TESTS / "test_lazy_network.m", *sorted(p for p in STUBS.rglob("*") if p.is_file())]
    originals = {}
    try:
        originals = {p: p.read_bytes() for p in watched}
        report["input_sha256"] = {str(p.relative_to(ROOT)): sha(p) for p in watched}
        if not args.validate_only:
            require(sys.platform == "darwin", "Native requires macOS/Apple Foundation; use --validate-only on Linux")
        fixture = (TESTS / "test_lazy_network.m").read_text()
        require("_logos_method" not in fixture and "RTConfigureNewSocket(" not in fixture and
                "atomic_compare_exchange" not in fixture, "fixture must not implement/call a copied production algorithm")
        # .19 fixture targets the pre-split single-library layout. After the
        # .36 split the application entry lives in NetTweak.x, so the executable
        # behaviour fixture keeps using the pinned pre-split sources and the
        # current split structure is bounded by net_split_scope.audit instead.
        split = 'Version: 0.5.34\n' not in (ROOT / "control").read_text()
        def prior(name):
            return subprocess.check_output(
                ["git", "-C", str(ROOT), "show", "7c5d09c7d55bb6b63eb98f318d123ddbf94d8449:" + name]).decode()
        tweak = prior("src/Tweak.x") if split else (ROOT / "src/Tweak.x").read_text()
        network = prior("src/Network.x") if split else (ROOT / "src/Network.x").read_text()
        negatives = controls(tweak, network)
        require(len(negatives) >= 6, "at least six targeted controls required")
        for item in negatives:
            require(item["assertion"] in fixture, "missing named mutation assertion " + item["name"])
        report["mutations"] = [{k: v for k, v in item.items() if k not in ("tweak", "network")} for item in negatives]
        scenarios = [scenario(case) for case in CASES] + [scenario("matrix", bits) for bits in itertools.product((0, 1), repeat=3)]
        report["positive_scenarios"] = [list(item) for item in scenarios]
        report["constructor_orders"] = list(ORDERS)
        report["expected_positive_processes"] = len(scenarios) * len(ORDERS)
        logos = find_logos(args.logos, review, report)
        compiler = sdk = None
        if not args.validate_only:
            xcrun = shutil.which("xcrun")
            require(xcrun, "Apple xcrun/command line tools required")
            cc = command([xcrun, "--find", "clang"], "find-clang", review, report)
            sd = command([xcrun, "--sdk", "macosx", "--show-sdk-path"], "find-sdk", review, report)
            require(cc.returncode == sd.returncode == 0, "xcrun lookup failed")
            compiler, sdk = cc.stdout.strip(), sd.stdout.strip()
            command([compiler, "--version"], "compiler-version", review, report)
        expected = {}
        variants = [dict(name="current", tweak=tweak, network=network), *negatives]
        for variant in variants:
            wrapper = generate(variant, logos, review, report)
            if args.validate_only: continue
            executable = compile_native(wrapper, variant["name"], compiler, sdk, review, report)
            if variant["name"] == "current":
                for selected in scenarios:
                    for order in ORDERS:
                        expected[(selected, order)] = execute(executable, "current", selected, order, None, None, review, report)
            else:
                selected = scenario(variant["case"], variant["matrix"])
                for order in ORDERS:
                    execute(executable, variant["name"], selected, order, variant["assertion"],
                            expected[(selected, order)], review, report)
                report["killed_mutations"].append(variant["name"])
        report["validation_passed"] = True
        if args.validate_only:
            print(f"PASS portable generation ONLY: {len(variants)} variants; Objective-C compile/execution, counters and negative kills NOT run")
        else:
            require(len(report["killed_mutations"]) == len(negatives), "missing compiled runtime kills")
            report.update(passed=True, native=True)
            print(f"PASS native lazy network: {len(expected)} positive processes, {len(negatives)} compile-success targeted mutations; operation counts ONLY")
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report["error"] = str(error)
        print("FAIL lazy network: " + str(error), file=sys.stderr)
        return 1
    finally:
        changed = [str(p) for p, old in originals.items() if not p.is_file() or p.read_bytes() != old]
        if changed:
            report.update(passed=False, validation_passed=False, input_changes=changed)
        (review / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")
        print("REPORT: " + str(review / "REPORT.json"))
        if changed:
            raise RuntimeError("Input files changed during run (not reverted): " + ", ".join(changed))


if __name__ == "__main__":
    raise SystemExit(main())
