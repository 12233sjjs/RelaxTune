#!/usr/bin/env python3
"""Bound .33 -> .34 file delta; historical validation does not test current runtime."""
import hashlib, plistlib, stat, sys, subprocess, tempfile
from pathlib import Path
import smart_load_scope as previous
from cpu_memory_scope import paths

ROOT = Path(__file__).resolve().parents[1]
BASE = '04c072bf891476e0beb39389862d175d35b4df54'
TREE = '79df48f8cef438cafa12d9139c04b665eaf5fd9f'
DELTA = {
    '.github/workflows/build.yml': 'a1449b68c46ef75446df9a8d7a8c3ec726ffaad05124d73c32574ea8997cdc34',
    'RELEASE_NOTES.md': 'd4692c58cd4d33cece9608b4c69acbed534a0f8854b4c225490bcc2d91aedfe2',
    'control': '12ab563a0ea00b18d49ca28bb44bad0ec53863b1eccf867560244384a01f899e',
    'layout/Library/ccSystem/FakeClockUp/compatibility-source.json': '89364074906b6d4ecc88198453b21506e3b23fb1f3f57897ca8af7be39bf0104',
    'src/FakeClockUpCompatibility.x': '28fb4810d105208518fbe7ded9f82f3fb01f82bfb523d3f15d60b89b9f51a137',
    'src/FakeClockUpScrollPolicy.h': 'b260e5114b0d1b58ee54f1a9c46cfb63f388d4a51edaf92828600f050f9d1707',
    'src/VisualDimming.x': '82b6aebf1400eb948a65e1ccc49412f35a90323991ef4f2afa06cb5d62b7ce1b',
    'tests/test_fakeclockup_integration.py': 'bea79be28f06fe07c78d19541572cc591d3ad5626b85b7d85e393d612df521fb',
    'tests/test_fcu_process_lifecycle.py': '2c3a03cb3a89b8cba7420162b90469dccbc08183d2421aaf8f1da8661572da14',
    'tests/test_lightweight.py': 'dbd4ba13740aae3fe52d1fe894a362dc91c118136fde1fc4175d613306a2788d',
    'tests/test_promotion_adapter.py': 'e5328d79776a4b18b6d7b4f295c30b10a7ddac2473efc52e17da9ba403452c3b',
    'tests/test_visual_class_cache.py': '5d345d756c496c18ff779340a58585477383696098e8173e4a5aa475b5d21015',
    'third_party/fakeclockup/compatibility-source.json': '89364074906b6d4ecc88198453b21506e3b23fb1f3f57897ca8af7be39bf0104',
    'tools/audio_cleanup_scope.py': 'e2d91be56c548a2ff64a2d77d064449424c96c58ccf72e95f7705eb59ee63037',
    'tools/remove_high_refresh_scope.py': '26f54681fc2f1b872472d28ac2c1d8a11dcba116b3f8daf59f96b07d8a0f195b',
    'tools/visual_dimming_scope.py': '0d0e3d12e5809e72483ae854fc47938e6de8d592ee2bdd2c4325eeeefda2b2d8',
}
SELF = 'tools/cpu_path_scope.py'
git, require = previous.git, previous.require


def audit(root=ROOT):
    root = Path(root).resolve()
    require(git(root, 'rev-parse', BASE+'^{tree}').decode().strip() == TREE, 'Wrong .33 tree')
    rows = git(root, 'ls-tree', '-rz', '--full-tree', BASE).split(b'\0')[:-1]
    inputs = {}
    for row in rows:
        meta, name = row.split(b'\t', 1)
        mode, kind, oid = meta.decode().split()
        require(kind == 'blob' and mode in ('100644','100755'), 'Unsupported baseline entry')
        inputs[name.decode()] = (int(mode, 8), oid)
    require(len(inputs) == 237 and DELTA.keys() <= inputs.keys(), 'Invalid .33 inventory')
    require(paths(root) == set(inputs) | {SELF}, 'Unexpected or missing files')
    for name, (mode, oid) in {**inputs, SELF: (0o100644, None)}.items():
        path = root / name
        require(path.lstat().st_mode == mode and stat.S_ISREG(mode), 'Mode drift: '+name)
        if name == SELF:
            continue
        data = path.read_bytes()
        actual = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        if name in DELTA:
            require(actual != oid and hashlib.sha256(data).hexdigest() == DELTA[name], 'Delta drift: '+name)
        else:
            require(actual == oid, 'Unexpected edit: '+name)
    bundles = ['com.apple.springboard'] + ['com.apple.chrono.WidgetRenderer'+s for s in ('','-Default','-CarPlay','-Activities')]
    require(plistlib.loads((root/'FakeClockUp.plist').read_bytes()) == {'Filter':{'Bundles':bundles}}, 'Bad FCU targets')
    return True


def audit_current(root):
    # .36 moved the tree past this scope; the split itself is bounded by
    # net_split_scope, so a current tree is admitted only through that scope.
    if 'Version: 0.5.34\n' not in (Path(root)/'control').read_text():
        import net_split_scope
        return net_split_scope.audit(root)
    return audit(root)


def project_033(root, dest):
    root, dest = Path(root).resolve(), Path(dest).resolve()
    require(not dest.exists() and not dest.is_relative_to(root), 'Expected new external destination')
    audit_current(root)
    subprocess.run(['git','clone','-q','--local','--shared','--no-checkout',str(root),str(dest)], check=True)
    git(dest,'checkout','-q','--detach',BASE)
    require(git(dest,'rev-parse','HEAD').decode().strip() == BASE, 'Bad projected HEAD')
    previous.audit(dest)
    return dest


def audited_original(root, name):
    with tempfile.TemporaryDirectory() as tmp:
        return previous.audited_original(project_033(root, Path(tmp)/'prior'), name)


if __name__ == '__main__':
    audit_current(ROOT)
    if '--history' in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            prior = project_033(ROOT, Path(tmp)/'prior')
            subprocess.run([sys.executable,'tools/smart_load_scope.py','--history'],cwd=prior,check=True)
    print('PASS .34 exact delta; unchanged filters. No device validation.')
