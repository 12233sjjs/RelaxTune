#!/usr/bin/env python3
"""Exact, pinned .17 -> .18 VisualDimming transform; no learned production hash."""
from pathlib import Path
import hashlib
from runtime_trim_scope import audited_original as legacy_original

def runtime_trim_original(root, path):
    version = (root/'control').read_text()
    if any(f'Version: 0.5.{n}\n' in version for n in (36, 37)):
        import tempfile, net_split_scope
        with tempfile.TemporaryDirectory(prefix='visual-034-') as tmp:
            return runtime_trim_original(net_split_scope.project_034(root, Path(tmp)/'repo'), path)
    if 'Version: 0.5.34\n' in version:
        import tempfile, cpu_path_scope
        with tempfile.TemporaryDirectory(prefix='visual-033-') as tmp:
            return runtime_trim_original(cpu_path_scope.project_033(root, Path(tmp)/'repo'), path)
    if 'Version: 0.5.33\n' in version:
        import tempfile, smart_load_scope
        with tempfile.TemporaryDirectory(prefix='visual-032-') as tmp:
            return runtime_trim_original(smart_load_scope.project_032(root, Path(tmp)/'repo'), path)
    if 'Version: 0.5.32\n' in version:
        import tempfile, low_load_scope
        with tempfile.TemporaryDirectory(prefix='visual-031-') as tmp:
            return runtime_trim_original(low_load_scope.project_031(root, Path(tmp)/'repo'), path)
    if 'Version: 0.5.31\n' in version:
        import tempfile
        import cpu_memory_scope
        with tempfile.TemporaryDirectory(prefix='visual-history-030-') as tmp:
            prior = cpu_memory_scope.project_030(root, Path(tmp)/'repo')
            return runtime_trim_original(prior, path)
    if 'Version: 0.5.28\n' in version or 'Version: 0.5.29\n' in version or 'Version: 0.5.30\n' in version:
        import deep_scope
        if 'Version: 0.5.29\n' in version or 'Version: 0.5.30\n' in version:
            import deep_trim_scope
            deep_trim_scope.audit(root)
        else:
            deep_scope.audit(root)
        actual = deep_scope.old_bytes(root, path)
        import runtime_trim_scope as trim
        baseline = (root/'tests/runtime_trim_baseline/VisualDimming.x').read_bytes()
        assert actual == trim.transform('VisualDimming.x', baseline)
        return baseline
    return legacy_original(root, path)

BASE_SHA256 = '74e9273085c2f6a7d3ba4ab5f28321c8641ff80b843bd86d17c4277eb663ff4d'
OLD_LOOP = '''    for (NSString *name in @[@"isUILocked", @"isLockScreenVisible", @"isUIUnlocking"]) {
        SEL selector = NSSelectorFromString(name);
'''
NEW_LOOP = '''    // Fixed selectors need no per-query NSString conversion or NSArray literal.
    // Only selector names are static: signatures and live lock state are still
    // checked in the same short-circuit order on every query; nothing is cached.
    const SEL lockSelectors[] = {
        @selector(isUILocked), @selector(isLockScreenVisible), @selector(isUIUnlocking)
    };
    for (unsigned i = 0; i < sizeof(lockSelectors) / sizeof(lockSelectors[0]); ++i) {
        SEL selector = lockSelectors[i];
'''


def transform(data):
    assert hashlib.sha256(data).hexdigest() == BASE_SHA256, 'Pinned .17 source drift'
    text = data.decode('utf-8')
    for name, count in [('sharedInstance', 1), ('fadesHomeScreen', 2), ('targetIcon', 2)]:
        old = f'NSSelectorFromString(@"{name}")'
        assert text.count(old) == count
        text = text.replace(old, f'@selector({name})')
    assert text.count(OLD_LOOP) == 1
    return text.replace(OLD_LOOP, NEW_LOOP, 1).encode('utf-8')


def audited_original(root):
    root = Path(root)
    baseline = (root / 'tests/visual_dimming_baseline.x').read_bytes()
    actual = runtime_trim_original(root, 'src/VisualDimming.x')
    assert actual == transform(baseline), 'Only the exact selector/stack-array transform is authorized'
    return baseline


if __name__ == '__main__':
    import sys
    root = Path(__file__).resolve().parents[1]
    audited_original(root)
    # Semantic near-misses must not acquire authorization via a new hash.
    actual = runtime_trim_original(root, 'src/VisualDimming.x')
    for old, new in [(b'if (!RTVisualBoolSignature(signature)) return NO;', b'if (NO) return NO;'),
                     (b'if (!atomic_load(&RTEnabled)', b'if (false'),
                     (b'@selector(isUIUnlocking)', b'@selector(isUILocked)'),
                     (b'isKindOfClass:appIconClass', b'isKindOfClass:NSObject.class')]:
        assert actual.count(old) == 1
        assert actual.replace(old, new) != transform((root / 'tests/visual_dimming_baseline.x').read_bytes())
    print('PASS: exact .17 baseline, .18 audited transform; 4 semantic near-miss controls rejected')
