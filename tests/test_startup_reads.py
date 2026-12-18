#!/usr/bin/env python3
"""Compare native startup behavior with pinned .20 and current .27 sources.

Native on macOS: Apple Foundation + actual pinned Logos hooks, simulated bundle,
preference, notification, timer, and socket boundaries. Portable validate-only
performs real Logos generation only; it does not execute Objective-C.
RT_STARTUP_REVIEW_DIR selects generated inputs and REPORT.json.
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

import test_lazy_network as L

ROOT, TESTS = L.ROOT, L.TESTS
BASE = TESTS / "remove_high_refresh_baseline"
BASELINE_COMMIT = "5b7f7bedad28578b087c9088dfe6ec6cce409712"
# Exact frozen .20 module/settings files, plus runtime support sources shared by
# the two versions and verified against that commit's blobs.
PINS = {
    "baseline/Tweak.x": "930b0d5518957b6ad3d6ebdffb46b810bd9bb1b0cd3bc459af5959914f7cc497",
    "baseline/Settings.h": "848a86e06d843716581aea92b5136ecb2d5fcc4107775d56fcc8a9b1dd88e330",
    "baseline/Settings.m": "dadbc803ff75d55abf7c12c4b7ac6ce60d6bf46fd60572db8d91b32b48440af2",
    "baseline/Refresh.x": "56f851a451b24ca68772561cdf5410fca5b2803a8f2c9815cc1c3f05e466cb24",
    "shared/Network.x": "44e3da7981632939f515b7667d253d5c5d3d1e9cd3561ff24d5398d57db28b95",
    "shared/Animation.h": "75b0a7dc976f1d8f7d75acd6d35fe0a456df8b211d5fd15ecd78d9dfc17d98b4",
    "shared/BalancedPowerPolicy.h": "752bc55490c776231f64f9861ef6fd312ca0b13c00b2f4159ca42a691a6b9932",
    "shared/NetworkPolicy.h": "3d5bbe34ebce8cc503de0178fe52f0270eacbe8718fea78d9d4a851125079715",
}
ORDERS = {"current": ("T",), "baseline": ("TR", "RT")}
LEGACY_VALUES = ("true", "false", "invalid")


def require(ok: bool, message: str):
    if not ok:
        raise RuntimeError(message)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(argv, label, review, report):
    return L.command(argv, label, review, report)


def baseline_inputs():
    manifest = json.loads((BASE / "BASELINE-MANIFEST.json").read_text())
    require(manifest.get("commit") == BASELINE_COMMIT, "pinned .20 baseline manifest commit drift")
    expected_paths = {
        "baseline/Tweak.x": BASE / "src/Tweak.x",
        "baseline/Settings.h": BASE / "src/Settings.h",
        "baseline/Settings.m": BASE / "src/Settings.m",
        "baseline/Refresh.x": BASE / "src/Refresh.x",
        "shared/Network.x": TESTS / "deep_baseline/Network.x",
        "shared/Animation.h": ROOT / "src/Animation.h",
        "shared/BalancedPowerPolicy.h": ROOT / "src/BalancedPowerPolicy.h",
        "shared/NetworkPolicy.h": ROOT / "src/NetworkPolicy.h",
    }
    hashes = {}
    for name, path in expected_paths.items():
        digest = sha(path)
        require(digest == PINS[name], "pinned .20 input hash mismatch: " + name)
        hashes[str(path.relative_to(ROOT))] = digest
    # Prove the retained baseline copy still agrees with the committed tree manifest.
    manifest_files = {entry["path"]: entry["sha256"] for entry in manifest.get("files", [])}
    for rel in ("src/Tweak.x", "src/Settings.h", "src/Settings.m", "src/Refresh.x"):
        require(manifest_files.get(rel) == PINS["baseline/" + rel.split("/", 1)[1]],
                "baseline manifest file hash mismatch: " + rel)
    return hashes


def current_sources():
    require(not (ROOT / "src/Refresh.x").exists(), "deleted Refresh.x unexpectedly exists")
    # After the .36 split the application start path lives in NetTweak.x and the
    # desktop library no longer defines the app installer this .20-comparison
    # fixture calls. Keep the pinned pre-split sources for the executable
    # comparison; the split itself is bounded by net_split_scope.audit.
    if 'Version: 0.5.34\n' not in (ROOT / "control").read_text():
        def prior(name):
            return subprocess.check_output(
                ["git", "-C", str(ROOT), "show", "7c5d09c7d55bb6b63eb98f318d123ddbf94d8449:" + name]).decode()
        src = {name: prior("src/" + name) for name in ("Tweak.x", "Network.x", "Settings.h", "Settings.m")}
    else:
        paths = {name: ROOT / "src" / name for name in ("Tweak.x", "Network.x", "Settings.h", "Settings.m")}
        src = {name: path.read_text() for name, path in paths.items()}
    for name in ("Settings.h", "Settings.m", "Tweak.x"):
        require("RTHighRefresh" not in src[name] and "RTRefreshRateDidChange" not in src[name],
                "removed high-refresh symbol reappeared in current " + name)
    require("HighRefresh" not in src["Settings.m"], "current Settings.m reads or writes legacy HighRefresh")
    return src


def controls(current):
    app = ("app", "T", (1, 1, 1), "true", 0, 0)
    board = ("springboard", "T", (1, 0, 1), "true", 0, 1)
    disabled = ("springboard", "T", (0, 0, 1), "true", 0, 1)
    tweak, settings = current["Tweak.x"], current["Settings.m"]
    ctor = L.region(tweak, "%ctor {")
    load = "RTLoadSettings(RTSpringBoard);"
    anchor = '    BOOL enabled = RTRead(@"Enabled", YES);'

    def constructor(replacement):
        return {**current, "Tweak.x": L.replace(tweak, ctor, L.replace(ctor, load, replacement))}

    def change(old, new):
        return {**current, "Settings.m": L.replace(settings, old, new)}

    def insert(statement):
        return change(anchor, anchor + "\n    " + statement)

    return [
        ("restored-audio-read", insert('(void)RTRead(@"Audio", NO);'), app, "startup-exact-preference-read-count"),
        ("duplicate-main-read", constructor(load + " " + load), app, "startup-exact-load-count"),
        ("missing-main-read", constructor("(void)0;"), app, "startup-exact-load-count"),
        ("wrong-main-process", constructor("RTLoadSettings(NO);"), board, "startup-exact-preference-keys"),
        # Same total, wrong multiset: counting calls alone must not suffice.
        ("app-wrong-key", change('@"Network"', '@"BalancedPower"'), app, "startup-exact-preference-keys"),
        ("springboard-wrong-key", change('@"ZombieReap"', '@"TCPNoDelay"'), board, "startup-exact-preference-keys"),
        ("disabled-blacklist-read", insert('if (springboard && !enabled) (void)RTRead(@"AnimationExcludedApps", NO);'),
         disabled, "startup-exact-preference-keys"),
        ("wrong-blacklist-key", change('"AnimationExcludedApps"', '"AnimationExcludedApp"'),
         board, "startup-blacklist-gated"),
        ("app-publishes-springboard", insert('if (!springboard) atomic_store(&RTBalancedPower, true);'),
         app, "startup-no-springboard-publication"),
        ("springboard-publishes-app", insert('if (springboard) atomic_store(&RTTCPNoDelay, true);'),
         board, "startup-no-app-publication"),
        ("springboard-no-coalescing", {**current, "Tweak.x": L.replace(tweak,
            "if (atomic_exchange(&RTSettingsReloadQueued, true)) return;", "(void)0;")},
         board, "springboard-burst-one-block"),
    ]


def generate(name, version, source, logos, review, report):
    tree = review / "build" / name
    srcdir = tree / "src"
    srcdir.mkdir(parents=True, exist_ok=True)
    if version == "baseline":
        settings_h, settings_m = BASE / "src/Settings.h", BASE / "src/Settings.m"
        modules = {"Tweak": source["Tweak.x"], "Network": source["Network.x"],
                   "Refresh": source["Refresh.x"]}
    else:
        settings_h, settings_m = ROOT / "src/Settings.h", ROOT / "src/Settings.m"
        modules = {"Tweak": source["Tweak.x"], "Network": source["Network.x"]}
    for filename, path in (("Settings.h", settings_h), ("Settings.m", settings_m),
            ("Animation.h", ROOT / "src/Animation.h"),
            ("BalancedPowerPolicy.h", ROOT / "src/BalancedPowerPolicy.h"),
            ("NetworkPolicy.h", ROOT / "src/NetworkPolicy.h")):
        if filename == "Settings.m" and version == "current":
            (srcdir / filename).write_text(source[filename])
        else:
            shutil.copyfile(path, srcdir / filename)
    constructors, rows = {}, {}
    for module, text in modules.items():
        path = srcdir / (module + ".x")
        path.write_text(text)
        result = command(["perl", str(logos), "-c", "generator=internal", str(path)],
                         "logos-" + name + "-" + module, review, report)
        require(result.returncode == 0, module + ": actual Logos generation failed")
        raw = result.stdout
        found = re.findall(r"static\s+__attribute__\(\(constructor\)\)\s+void\s+(\w+)\(", raw)
        expected = 1 if module == "Tweak" or module == "Refresh" else 0
        require(len(found) == expected and raw.count("__attribute__((constructor))") == expected,
                module + ": unexpected actual .20/.27 constructor count")
        constructors[module] = found
        raw_path, controlled_path = srcdir / (module + ".raw.m"), srcdir / (module + ".generated.m")
        raw_path.write_text(raw)
        controlled = raw.replace("__attribute__((constructor))", "")
        controlled_path.write_text(controlled)
        rows[module] = {"input_sha256": sha(path), "raw_sha256": sha(raw_path),
                        "controlled_sha256": sha(controlled_path), "constructors": found,
                        "transformation": "remove constructor attribute only; call actual ctor from fixture"}
    wrapper = tree / "main.m"
    pieces = [
        '#include ' + json.dumps(str(L.STUBS / "namespace.h")),
        "static unsigned RTStartupDlopenCalls;",
        'static void *RTStartupDlopen(const char *name, int flags) { if (strcmp(name, "@loader_path/RelaxTuneProMotion120.dylib") || flags != (RTLD_NOW | RTLD_LOCAL)) abort(); RTStartupDlopenCalls++; return (void *)1; }',
        '#include "src/Settings.m"',
    ]
    if version == "baseline":
        pieces += ["static unsigned RTStartupRefreshNotifications;",
                   "void RTStartupRefreshRateDidChange(void);",
                   "#define RTRefreshRateDidChange RTStartupRefreshRateDidChange",
                   '#include "src/Tweak.generated.m"', "#undef RTRefreshRateDidChange",
                   '#include "src/Network.generated.m"', "#define RT_STARTUP_HAS_REFRESH 1",
                   "#define dlopen RTStartupDlopen", '#include "src/Refresh.generated.m"', "#undef dlopen"]
    else:
        pieces += ['#include "src/Tweak.generated.m"', '#include "src/Network.generated.m"']
    pieces += ["#define RT_STARTUP_BASELINE " + ("1" if version == "baseline" else "0"),
               "#define RT_LAZY_TWEAK_CTOR() " + constructors["Tweak"][0] + "(0, NULL, NULL)"]
    if version == "baseline":
        pieces.append("#define RT_STARTUP_REFRESH_CTOR() " + constructors["Refresh"][0] + "(0, NULL, NULL)")
    pieces.append('#include ' + json.dumps(str(TESTS / "test_startup_reads.m")))
    wrapper.write_text("\n".join(pieces) + "\n")
    report["generated_variants"].append({"name": name, "version": version, "modules": rows,
        "wrapper_sha256": sha(wrapper), "constructors": constructors})
    return wrapper


def scenarios(version):
    cases = []
    for order in ORDERS[version]:
        for bits in itertools.product((0, 1), repeat=3):
            cases.append(("app", order, bits, "true", 0))
        for legacy in ("false", "invalid"):
            cases.append(("app", order, (1, 1, 1), legacy, 0))
        for kind, bits in (("springboard", (1, 1, 1)), ("springboard", (0, 1, 1)),
                           ("nonapp", (1, 1, 1))):
            for legacy in LEGACY_VALUES:
                cases.append((kind, order, bits, legacy, 0))
    if version == "baseline":
        for order in ORDERS[version]:
            cases.append(("app", order, (1, 1, 1), "true", 1))
            cases.append(("nonapp", order, (1, 1, 1), "true", 1))
    cases = [(*case, 0) for case in cases]  # Original cases have fade off.
    if version == "current":
        cases += [("springboard", "T", (enabled, 0, 1), "true", 0, 1) for enabled in (0, 1)]
        cases.append(("app", "T", (1, 1, 1), "true", 0, 1))
    return cases


def run_native(executable, variant, version, selected, expected_assertion, review, report, expected_checks=None):
    kind, order, bits, legacy, between, fade = selected
    label = "run-" + variant + "-" + kind + "-" + order + "-" + "".join(map(str, bits)) + "-" + legacy + "-" + str(between) + "-fade" + str(fade)
    expected_loads = (2 if kind in ("app", "springboard") else 1) if version == "baseline" else (1 if kind in ("app", "springboard") else 0)
    result = command([executable, kind, order, *map(str, bits), str(expected_loads), str(between), legacy, str(fade)],
                     label, review, report)
    matches = re.findall(r"RT_STARTUP_RESULT checks=(\d+) failures=(\d+)", result.stdout)
    require(len(matches) == 1 and "UNEXPECTED_EXCEPTION" not in result.stderr,
            label + ": incomplete runtime result/crash is not an accepted regression")
    checks, failures = map(int, matches[0])
    require(checks >= 12, label + ": insufficient runtime assertions")
    if expected_checks is not None:
        require(checks == expected_checks, label + ": assertion-count drift is not an accepted kill")
    samples = re.findall(r"RT_STARTUP_SAMPLE loads=(\d+) reads=(\d+) highrefresh=(\d+) dlopen=(\d+)", result.stdout)
    require(len(samples) == 1, label + ": missing exact startup counters")
    sample = list(map(int, samples[0]))
    if expected_assertion:
        marker = "ASSERTION_FAILED case=startup check=" + expected_assertion + "\n"
        require(result.returncode == 1 and failures > 0 and marker in result.stderr,
                label + ": missing targeted runtime assertion; compile failure/crash is not a kill")
    else:
        require(result.returncode == 0 and failures == 0 and "ASSERTION_FAILED" not in result.stderr,
                label + ": positive runtime assertion failed")
    row = {"variant": variant, "version": version, "scenario": [kind, order, *bits, legacy, between],
           "fade": fade, "checks": checks, "failures": failures, "sample": sample, "compiled": True,
           "executed": True, "negative": bool(expected_assertion), "expected_assertion": expected_assertion}
    report["native_results"].append(row)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logos")
    parser.add_argument("--validate-only", action="store_true", help="generate actual Logos only; no native execution")
    args = parser.parse_args()
    review = Path(os.environ.get("RT_STARTUP_REVIEW_DIR", str(ROOT / "work/startup-read-review"))).resolve()
    review.mkdir(parents=True, exist_ok=True)
    report = {"schema": 2, "suite": "RelaxTune .27 startup against fixed .20 high-refresh baseline",
        "passed": False, "native": False, "validation_only": args.validate_only,
        "baseline_commit": BASELINE_COMMIT, "commands": [], "generated_variants": [],
        "compiled_variants": [], "native_results": [], "mutations": [],
        "limits": ["Actual pinned Logos and Settings/Tweak/Refresh source with mocked Apple boundaries; no device proof.",
            ".20 has Tweak+Refresh constructors (2 app/SpringBoard loads); .27 has only the actual Tweak constructor (1).",
            "Non-app .20 still executes its Refresh constructor; .27 has no constructor or load there.",
            "Counts are preference reads, hook requests, notifications, timer schedule/cancel, and provider-load calls, not performance measurements.",
            "Portable validate-only runs Logos generation only; native Objective-C requires macOS Apple Foundation."]}
    watched = [ROOT / "src" / name for name in ("Tweak.x", "Network.x", "Settings.h", "Settings.m",
        "Animation.h", "BalancedPowerPolicy.h", "NetworkPolicy.h")]
    watched += [Path(__file__), TESTS / "test_startup_reads.m", TESTS / "test_lazy_network.m",
        TESTS / "test_lazy_network.py", L.STUBS / "namespace.h", BASE / "BASELINE-MANIFEST.json",
        BASE / "src/Tweak.x", BASE / "src/Settings.h", BASE / "src/Settings.m", BASE / "src/Refresh.x"]
    watched += sorted(p for p in L.STUBS.rglob("*") if p.is_file())
    originals = {}
    try:
        originals = {path: path.read_bytes() for path in watched}
        report["input_sha256"] = {str(p.relative_to(ROOT)): sha(p) for p in watched}
        report["pinned_baseline_sha256"] = baseline_inputs()
        current = current_sources()
        now = current
        old = {"Tweak.x": (BASE / "src/Tweak.x").read_text(),
               "Settings.h": (BASE / "src/Settings.h").read_text(),
               "Network.x": (TESTS / "deep_baseline/Network.x").read_text(), "Refresh.x": (BASE / "src/Refresh.x").read_text()}
        require("RTRefreshRateDidChange" in old["Tweak.x"] and "RTHighRefresh" in old["Settings.h"],
                "pinned .20 must include the real deleted callback and settings field")
        require("RTRefreshRateDidChange" not in now["Tweak.x"] and "RTRefreshRateDidChange" not in current["Settings.h"],
                "current main must not call or declare removed callback")
        # Every control is compiled and compared with its own positive process.
        variants = [("current", "current", now, None), ("baseline", "baseline", old, None)]
        for name, source, case, assertion in controls(now):
            variants.append((name, "current", source, (case, assertion)))
        logos = L.find_logos(args.logos, review, report)
        compiler = sdk = None
        if not args.validate_only:
            require(sys.platform == "darwin", "native Objective-C/Foundation execution requires macOS; use --validate-only")
            cc = command(["xcrun", "--find", "clang"], "find-clang", review, report)
            sd = command(["xcrun", "--sdk", "macosx", "--show-sdk-path"], "find-sdk", review, report)
            require(cc.returncode == sd.returncode == 0, "Apple clang or macOS SDK unavailable")
            compiler, sdk = cc.stdout.strip(), sd.stdout.strip()
        positive_checks = {}
        for name, version, source, mutation in variants:
            wrapper = generate(name, version, source, logos, review, report)
            if args.validate_only:
                continue
            executable = L.compile_native(wrapper, name, compiler, sdk, review, report)
            if mutation:
                selected, assertion = mutation
                run_native(executable, name, version, selected, assertion, review, report, positive_checks[selected])
                report["mutations"].append({"name": name, "compiled": True, "executed": True,
                    "expected_assertion": assertion, "scenario": list(selected)})
                continue
            for selected in scenarios(version):
                row = run_native(executable, name, version, selected, None, review, report)
                if name == "current":
                    positive_checks[selected] = row["checks"]
        if not args.validate_only:
            require(len(report["mutations"]) == len(variants) - 2, "not all exact startup mutants ran")
            report.update(passed=True, native=True, validation_passed=True)
            print("PASS native startup comparison: actual .20/.27, app/SpringBoard/non-app, reads, notifications, network, visual, timer")
        else:
            report.update(portable_passed=True, validation_passed=True)
            print("PASS portable Logos generation ONLY: pinned .20 versus current .27 plus compile-success mutant sources; Objective-C/native NOT run")
        return 0
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, L.subprocess.SubprocessError) as error:
        report["error"] = str(error)
        print("FAIL startup-read: " + str(error), file=sys.stderr)
        return 1
    finally:
        changed = [str(path.relative_to(ROOT)) for path, old_bytes in originals.items()
                   if not path.is_file() or path.read_bytes() != old_bytes]
        report["source_drift"] = changed
        if changed:
            report.update(passed=False, validation_passed=False)
        report["source_sha256"] = {str(p.relative_to(ROOT)): sha(p) for p in watched if p.exists()}
        (review / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")
        print("REPORT", review / "REPORT.json")
        if changed:
            raise RuntimeError("input source drift during startup fixture run")


if __name__ == "__main__":
    raise SystemExit(main())
