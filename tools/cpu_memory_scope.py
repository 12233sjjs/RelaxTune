#!/usr/bin/env python3
"""Fail-closed .30 CPU/memory scope; historical projection is NOT candidate execution."""
from functools import lru_cache
from pathlib import Path
import hashlib
import os
import stat
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = "7722b77fb483b760f0e9800991bb69c999d6cf8b"
BASE_TREE = "2814bc99d383642864dd05fbe333c2793d1719b6"
BASE_FILES = 226
PRODUCTION_PATHS = {"src/VisualDimming.x", "src/FakeClockUpCompatibility.x"}
# Visual is the fixed successful-Class cache projection; signatures and live
# eligibility remain checked at the same call sites. FCU has exactly two queue
# edits. Never derive expected source from the candidate.
PRODUCTION_EDITS = {
    "src/VisualDimming.x": (
        (b'#include <string.h>\n\n// Never hook UIView.alpha, CALayer.opacity, snapshot crossfades or backlight.\n',
         b'#include <string.h>\n#include <stdint.h>\n\n'
         b'// Registered Objective-C classes live for this process. Publish only successful\n'
         b'// lookups: Nil is never a negative cache and can be retried after late loading.\n'
         b'// uintptr_t avoids ARC restrictions on atomic Objective-C object slots. No signatures, icons,\n'
         b'// managers or live eligibility state are retained here (three fixed slots only).\n'
         b'static atomic_uintptr_t RTVisualScaleClass = 0;\n'
         b'static atomic_uintptr_t RTVisualCrossfadeClass = 0;\n'
         b'static atomic_uintptr_t RTVisualAppIconClass = 0;\n\n'
         b'static Class RTVisualCachedClass(atomic_uintptr_t *slot, NSString *name) {\n'
         b'    uintptr_t value = atomic_load_explicit(slot, memory_order_acquire);\n'
         b'    if (value) return (__bridge Class)(void *)value;\n'
         b'    Class cls = NSClassFromString(name);\n'
         b'    if (!cls) return Nil;\n'
         b'    uintptr_t expected = 0;\n'
         b'    value = (uintptr_t)(__bridge void *)cls;\n'
         b'    if (!atomic_compare_exchange_strong_explicit(slot, &expected, value,\n'
         b'            memory_order_acq_rel, memory_order_acquire)) value = expected;\n'
         b'    return (__bridge Class)(void *)value;\n'
         b'}\n\n'
         b'// Never hook UIView.alpha, CALayer.opacity, snapshot crossfades or backlight.\n'),
        (b'if (cls != NSClassFromString(@"SBScaleIconZoomAnimator") &&\n'
         b'        cls != NSClassFromString(@"SBCrossfadeIconZoomAnimator")) return NO;',
         b'if (cls != RTVisualCachedClass(&RTVisualScaleClass, @"SBScaleIconZoomAnimator") &&\n'
         b'        cls != RTVisualCachedClass(&RTVisualCrossfadeClass, @"SBCrossfadeIconZoomAnimator")) return NO;'),
        (b'Class appIconClass = NSClassFromString(@"SBApplicationIcon");',
         b'Class appIconClass = RTVisualCachedClass(&RTVisualAppIconClass, @"SBApplicationIcon");'),
        (b'Class scale = NSClassFromString(@"SBScaleIconZoomAnimator");',
         b'Class scale = RTVisualCachedClass(&RTVisualScaleClass, @"SBScaleIconZoomAnimator");'),
        (b'Class crossfade = NSClassFromString(@"SBCrossfadeIconZoomAnimator");',
         b'Class crossfade = RTVisualCachedClass(&RTVisualCrossfadeClass, @"SBCrossfadeIconZoomAnimator");'),
    ),
    "src/FakeClockUpCompatibility.x": (
        (b"static atomic_bool RTFCUHooksInstalled = false;\n",
         b"static atomic_bool RTFCUHooksInstalled = false;\n"
         b"// At most one main-queue admission check is pending while hooks are dormant.\n"
         b"static atomic_bool RTFCUHookCheckQueued = false;\n"),
        (b"        dispatch_async(dispatch_get_main_queue(), ^{ RTFCUEnsureHooksForCurrentConfig(); });\n",
         b"        // Inactive notifications need no queued block. An active request is\n"
         b"        // only a hint: the main-thread path below still checks the latest state.\n"
         b"        RTFCUConfig pendingConfig = RTFCUReadConfig();\n"
         b"        if (!(RTFCUConfigWantsTiming(pendingConfig) &&\n"
         b"              RTFCUEffectiveListedApps(pendingConfig))) return;\n"
         b"        if (atomic_exchange(&RTFCUHookCheckQueued, true)) return;\n"
         b"        dispatch_async(dispatch_get_main_queue(), ^{\n"
         b"            // Clear before rechecking so a racing publication can request a\n"
         b"            // follow-up; clearing afterward could strand the final update.\n"
         b"            atomic_store(&RTFCUHookCheckQueued, false);\n"
         b"            RTFCUEnsureHooksForCurrentConfig();\n"
         b"        });\n"),
    ),
}
PROVENANCE_PATHS = {
    "third_party/fakeclockup/compatibility-source.json",
    "layout/Library/ccSystem/FakeClockUp/compatibility-source.json",
}
OLD_VERSION_GATE = b"    assert 'Version: 0.5.30\\n' in (pkg/'DEBIAN/control').read_text()"
NEW_VERSION_GATE = b"    assert 'Version: 0.5.31\\n' in (pkg/'DEBIAN/control').read_text()"
OLD_LIFECYCLE_PIN = b'        require(hashlib.sha256(source.encode()).hexdigest()=="b9e30aac0ec5f467183798cf8a191d310ba90bd7f552b67d8ddf2c97b1903ca2", "unexpected .29 FCU source drift")\n'
NEW_LIFECYCLE_PIN = b'        sys.path.insert(0, str(ROOT / "tools"))\n        from cpu_memory_scope import audited_original\n        require(hashlib.sha256(audited_original(ROOT, "src/FakeClockUpCompatibility.x")).hexdigest()=="b9e30aac0ec5f467183798cf8a191d310ba90bd7f552b67d8ddf2c97b1903ca2", "unexpected fixed .30 FCU source")\n'
HOTPATH_OLD = b'        source, baseline, fixture = (p.read_text() for p in watched[:3])\n        controls = mutations(source)'
HOTPATH_NEW = b'''        source, baseline, fixture = (p.read_text() for p in watched[:3])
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
        controls = mutations(source)'''
AUXILIARY = {
    "tools/cpu_memory_scope.py", "tools/run_cpu_memory_regression.py",
    "tests/test_cpu_memory_scope.py", "tests/test_visual_class_cache.py",
    "tests/test_visual_class_cache.m", "tests/test_visual_class_cache_namespace.h",
    "tests/test_visual_class_cache_baseline.x",
    "tests/test_fcu_install_queue.py", "tests/test_fcu_install_queue.c",
}
OUTPUT_DIRS = {".git", ".theos", "packages", "work", "outputs"}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def git(root, *args, **kwargs):
    return subprocess.check_output(["git", "-C", str(root), *args], **kwargs)


@lru_cache(maxsize=8)
def frozen_inputs(root):
    """Bytes/modes come ONLY from the literal .30 commit, not worktree/index."""
    require(git(root, "rev-parse", BASE + "^{tree}").decode().strip() == BASE_TREE,
            "Pinned .30 tree mismatch")
    rows = []
    for entry in git(root, "ls-tree", "-rz", "--full-tree", BASE).split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, kind, oid = meta.decode().split()
        name = path.decode("utf-8")
        require(kind == "blob" and mode in ("100644", "100755"), "Unexpected .30 type: " + name)
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "Unsafe .30 path")
        rows.append((name, int(mode, 8) & 0o777, oid))
    require(len(rows) == BASE_FILES and len({r[0] for r in rows}) == BASE_FILES,
            "Pinned .30 inventory mismatch")
    result = subprocess.run(["git", "-C", str(root), "cat-file", "--batch"],
                            input="".join(oid + "\n" for _, _, oid in rows).encode(),
                            capture_output=True, check=True).stdout
    files, offset = {}, 0
    for name, mode, oid in rows:
        end = result.index(b"\n", offset)
        actual_oid, kind, size = result[offset:end].decode().split()
        require(actual_oid == oid and kind == "blob", "Pinned blob mismatch: " + name)
        offset = end + 1
        data = result[offset:offset + int(size)]
        offset += int(size)
        require(result[offset:offset + 1] == b"\n", "Truncated pinned blob")
        offset += 1
        require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == oid,
                "Pinned blob contents mismatch: " + name)
        files[name] = (data, mode)
    require(offset == len(result), "Unexpected pinned blob output")
    return files


def expected_source(name, original):
    require(set(PRODUCTION_EDITS) <= PRODUCTION_PATHS, "Unauthorized transform path")
    result = original
    for old, new in PRODUCTION_EDITS.get(name, ()):
        require(old and old != new and result.count(old) == 1, "Non-unique fixed anchor: " + name)
        result = result.replace(old, new, 1)
    return result


def paths(root):
    """Include ignored production additions; exclude only root outputs and Python caches."""
    result = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        parent = Path(directory)
        relative = parent.relative_to(root)
        tooling = bool(relative.parts and relative.parts[0] in {"tests", "tools"})
        for name in list(dirs):
            child = parent / name
            if relative == Path(".") and name in OUTPUT_DIRS:
                dirs.remove(name)
            elif tooling and name == "__pycache__":
                require(not child.is_symlink(), "Symlink cache directory: " + str(child))
                dirs.remove(name)
            elif child.is_symlink():
                result.add(child.relative_to(root).as_posix())
                dirs.remove(name)
        for name in files:
            if relative == Path(".") and name == ".git":
                continue
            if tooling and name.endswith((".pyc", ".pyo")):
                require(not (parent / name).is_symlink(), "Symlink Python cache")
                continue
            result.add((parent / name).relative_to(root).as_posix())
    return result


def check_tree(root, expected, auxiliary=()):
    actual = paths(root)
    require(not (actual - set(expected) - set(auxiliary)),
            "Outside .30 CPU/memory input scope: " + ", ".join(sorted(actual - set(expected) - set(auxiliary))))
    require(set(expected) <= actual, "Missing .30 inputs: " + ", ".join(sorted(set(expected) - actual)))
    for name in sorted(actual):
        path = root / name
        info = path.lstat()
        require(stat.S_ISREG(info.st_mode) and not path.is_symlink(), "Non-regular input: " + name)
        data, mode = expected.get(name, (None, 0o644))
        require(stat.S_IMODE(info.st_mode) == mode, "Input mode changed: " + name)
        if data is not None:
            require(path.read_bytes() == data, "Unauthorized .30 bytes/transform: " + name)


def expected_inputs(original):
    expected = {name: (expected_source(name, data), mode)
                for name, (data, mode) in original.items()}
    source = "src/FakeClockUpCompatibility.x"
    old_hash = hashlib.sha256(original[source][0]).hexdigest()
    new_hash = hashlib.sha256(expected[source][0]).hexdigest()
    old = ('"' + source + '": "' + old_hash + '"').encode()
    new = ('"' + source + '": "' + new_hash + '"').encode()
    for name in PROVENANCE_PATHS:
        raw, mode = original[name]
        require(raw.count(old) == 1, "Fixed provenance anchor drift: " + name)
        expected[name] = (raw.replace(old, new, 1), mode)
    name = "tests/test_fcu_process_lifecycle.py"
    raw, mode = original[name]
    require(raw.count(OLD_LIFECYCLE_PIN) == 1, "Fixed lifecycle pin anchor drift")
    expected[name] = (raw.replace(OLD_LIFECYCLE_PIN, NEW_LIFECYCLE_PIN, 1), mode)
    name = "tests/test_lightweight.py"
    raw, mode = original[name]
    require(raw.count(OLD_VERSION_GATE) == 1, "Fixed lightweight version gate drift")
    expected[name] = (raw.replace(OLD_VERSION_GATE, NEW_VERSION_GATE, 1), mode)
    name = "tests/test_visual_dimming_hotpath.py"
    raw, mode = original[name]
    require(raw.count(HOTPATH_OLD) == 1, "Frozen visual safety projection anchor drift")
    expected[name] = (raw.replace(HOTPATH_OLD, HOTPATH_NEW, 1), mode)

    def derive(name, edits):
        raw, mode = original[name]
        for old_bytes, new_bytes, count in edits:
            require(raw.count(old_bytes) == count, "Fixed .31 derived anchor drift: " + name)
            raw = raw.replace(old_bytes, new_bytes, count)
        expected[name] = (raw, mode)

    derive("control", (
        (b"Version: 0.5.30\n", b"Version: 0.5.31\n", 1),
        (b"Description: TEST: Embedded 120 Hz provider removed; display refresh remains controlled by iOS or other installed modules. No MemTrim; device validation required.",
         b"Description: TEST: Reduced repeated VisualDimming class lookups and dormant FCU queue work; device CPU and memory benefits are not measured.", 1),
    ))
    derive("RELEASE_NOTES.md", ((
        "## 0.5.30 TEST：FCU 原速旁路与关闭状态轻量化\n".encode(),
        "## 0.5.31 TEST：视觉类解析与休眠安装队列减负\n\n"
        "- 桌面淡化路径缓存成功解析的三个固定 Class（Scale/Crossfade 动画器、应用图标）。未缓存解析失败、方法签名、图标/锁屏状态或资格结果；原安全检查与系统动画回退仍保留。优化只适用于启用桌面淡化的相关查询。\n"
        "- FakeClockUp Hook 尚未安装时，非主线程先按当前配置和已缓存温控状态筛除不适用请求；适用的待检查请求合并到主队列。主线程执行时再次读取最新状态，清理 queued 标志后才复查，保留最终状态变更不丢失。\n"
        "- 未改变动画倍率、时长恢复、滚动豁免、模式、温控观察者、ZombieReap、注入过滤范围或安装文件。新增固定 Class 缓存约 24 字节静态指针空间；队列计数/类查询计数仅证明机制，不是 RSS、堆分配、CPU 时间或续航实测。\n"
        "- 本版为 TEST 候选；无真机 CPU、内存、温度、电量或帧率测量，不自动安装。测试分支不发布 Release。见 `cpu_memory_scope.py` 与配套回归报告。\n\n"
        "## 0.5.30 TEST：FCU 原速旁路与关闭状态轻量化\n".encode(), 1),))

    for name in PROVENANCE_PATHS:
        raw, mode = expected[name]
        old_version = b'"version": "0.5.30"'
        require(raw.count(old_version) == 1, "Fixed provenance version anchor drift: " + name)
        expected[name] = (raw.replace(old_version, b'"version": "0.5.31"', 1), mode)

    derive("tests/test_lightweight.py", (
        (b".30 production", b".31 production", 2),
        (b"import deep_trim_scope as gate", b"import cpu_memory_scope as gate", 1),
        (b"Version: 0.5.30", b"Version: 0.5.31", 1),
    ))
    derive("tests/test_promotion_adapter.py", (
        (b"fields['Version']=='0.5.30'", b"fields['Version']=='0.5.31'", 1),
        (b"Version: 0.5.30\\n", b"Version: 0.5.31\\n", 1),
    ))
    derive("tests/test_fakeclockup_integration.py", ((
        b'fields.get("Version", "").strip() == "0.5.30"',
        b'fields.get("Version", "").strip() == "0.5.31"', 1),))

    derive("tools/audio_cleanup_scope.py", (
        (b" version = '0.5.30' if", b" version = '0.5.31' if 'Version: 0.5.31\\n' in (root/'control').read_text() else '0.5.30' if", 1),
        (b" if version in ('0.5.29', '0.5.30'):", b" if version=='0.5.31':\n  import cpu_memory_scope\n  cpu_memory_scope.audit(root)\n elif version in ('0.5.29', '0.5.30'):", 1),
        (b' root=Path(root);dest=Path(dest)\n', b" root=Path(root);dest=Path(dest)\n if 'Version: 0.5.31\\n' in (root/'control').read_text():\n  import cpu_memory_scope\n  with tempfile.TemporaryDirectory(prefix='cpu-memory-030-') as tmp:\n   previous=cpu_memory_scope.project_030(root,Path(tmp)/'repo')\n   return project_024(previous,dest)\n", 1),
    ))
    derive("tools/remove_high_refresh_scope.py", ((
        b"(25,26,27,28,29,30)", b"(25,26,27,28,29,30,31)", 3),))
    derive("tools/visual_dimming_scope.py", ((
        b"    version = (root/'control').read_text()\n", b"    version = (root/'control').read_text()\n    if 'Version: 0.5.31\\n' in version:\n        import tempfile\n        import cpu_memory_scope\n        with tempfile.TemporaryDirectory(prefix='visual-history-030-') as tmp:\n            prior = cpu_memory_scope.project_030(root, Path(tmp)/'repo')\n            return runtime_trim_original(prior, path)\n", 1),))

    derive(".github/workflows/build.yml", (
        (b"codex/relaxtune-runtime-trim-20261214]", b"codex/relaxtune-runtime-trim-20261214, codex/relaxtune-cpu-memory-20261214]", 1),
        (b"          python3 tests/test_fakeclockup_integration.py\n          python3 tests/test_fcu_transition_policy.py",
         b"          python3 tests/test_fakeclockup_integration.py\n          python3 tools/cpu_memory_scope.py\n          python3 tests/test_cpu_memory_scope.py\n          python3 tests/test_visual_class_cache.py --validate-only --logos \"${RT_CI_LOGOS:-$THEOS/bin/logos.pl}\"\n          python3 tests/test_fcu_transition_policy.py", 2),
        (b"      - name: Test actual lazy network hook lifecycle with compiled controls",
         b"      - name: Test successful-class cache with native runtime controls\n        run: python3 tests/test_visual_class_cache.py --logos \"$THEOS/bin/logos.pl\" --review-dir work/visual-class-cache-review\n      - uses: actions/upload-artifact@v4\n        if: always()\n        with:\n          name: RelaxTune-visual-class-cache-tests\n          path: work/visual-class-cache-review/\n          if-no-files-found: warn\n      - name: Test FCU dormant installation queue and state races\n        run: python3 tests/test_fcu_install_queue.py --review-dir work/fcu-install-queue-review\n      - uses: actions/upload-artifact@v4\n        if: always()\n        with:\n          name: RelaxTune-fcu-install-queue-tests\n          path: work/fcu-install-queue-review/\n          if-no-files-found: warn\n      - name: Test actual lazy network hook lifecycle with compiled controls", 1),
        (b"            echo \"Visual native: actual Logos current/pinned .17 behavior, query counts, targeted compiled controls; NOT FPS/Hz/CPU/energy/device proof; app scroll retained; high-refresh provider absent\"\n",
         b"            echo \"Visual native: actual Logos current/pinned .17 behavior, query counts, targeted compiled controls; NOT FPS/Hz/CPU/energy/device proof; app scroll retained; high-refresh provider absent\"\n            echo \"CPU/memory .31 TEST: successful Class identity caching and dormant FCU queue prefilter/coalescing; exact safety guards retained; no device CPU/RSS measurement\"\n", 1),
    ))
    return expected


def audit(root=ROOT):
    root = Path(root).resolve()
    original = frozen_inputs(root)
    check_tree(root, expected_inputs(original), AUXILIARY)
    return {"base_commit": BASE, "base_tree": BASE_TREE, "fixed_input_count": len(original),
            "bound_production_paths": sorted(PRODUCTION_EDITS), "runtime_validation": False}


def audited_original(root, name):
    require(name in PRODUCTION_PATHS, "Not an authorized production reverse transform")
    audit(root)
    return frozen_inputs(Path(root).resolve())[name][0]


def project_030(root, dest):
    """Only after exact transform verification, restore ALL .30 inputs for old gates."""
    root, dest = Path(root).resolve(), Path(dest).resolve()
    require(not dest.exists() and not dest.is_relative_to(root), "Projection must be a new external directory")
    audit(root)  # Never project an unverified candidate, even for a historical run.
    original = frozen_inputs(root)
    subprocess.run(["git", "clone", "--quiet", "--local", "--shared", "--no-checkout",
                    str(root), str(dest)], check=True)
    subprocess.run(["git", "-C", str(dest), "checkout", "--quiet", "--detach", BASE], check=True)
    for name, (data, mode) in original.items():
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
    require(git(dest, "rev-parse", "HEAD").decode().strip() == BASE, "Projection HEAD drift")
    check_tree(dest, original)
    git(dest, "diff", "--exit-code", "--")
    return dest


if __name__ == "__main__":
    import json
    print(json.dumps(audit(), indent=2))
    print("PASS exact .30 -> .31 CPU/memory scope; no runtime or device-performance claim")
