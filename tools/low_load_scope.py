#!/usr/bin/env python3
"""Bound .31 -> .32 file delta; historical validation does not test current runtime."""
import hashlib, plistlib, stat, sys, subprocess, tempfile
from pathlib import Path
import cpu_memory_scope as previous

ROOT = Path(__file__).resolve().parents[1]
BASE = '408a37325b5bf0a026deaef3452b92d0d937a7ca'
TREE = 'f6606995bc41ac796dd6ada328a51ac8a48d1142'
DELTA = {
    'tests/test_fcu_transition_policy.py': 'b8f6cd43b7c9ffbaebbc54656cb63a1c037c80beeaa84c09cb03ab53d81d3a81',
    '.github/workflows/build.yml': '7f0458143d5499723e7c023675f8b8350c894b603f451f91355ebd02932dc095',
    'FakeClockUp.plist': '20a52201561a0b880e33fcd0df93a2cdeee5e0556c6bb5ac29876ad8896ae75f',
    'RELEASE_NOTES.md': 'dbc9598ab0e46e9596c56b174b9158b73cb6bfff48313b266dfc637355b22848',
    'control': 'ca67125b70a27497985cf0235d9d333a8415cd21331441f263460b73c1aec101',
    'layout/Library/ccSystem/FakeClockUp/compatibility-source.json': '60a18069780a5cc50bc85d375ec83e79a61ac7a7ce49f995d89e96664d739830',
    'prefs/Resources/Root.plist': '3f9615182a78da94ed0e2a61205454b6f22e6ad038aa8f554ea0e56078e0b18f',
    'src/FakeClockUpCompatibility.x': '4ce048a817698a459a1a6f8b085e6c23dca927645514ef492e88b4c706741573',
    'src/Tweak.x': '8184794f0f57ad54a1cc638ea31cb63862dd9590fb73c53bac216bbcba850718',
    'tests/test_balanced_timer.m': '19ac434210e29053a703898ae17abd585f4a32f36d9bbf39631f3dab5ffdc1e6',
    'tests/test_fakeclockup_integration.py': 'd4d7e64583b99c5e0feda8a5ef8c600b319461ffe37a6ebc591d47ea80eee60f',
    'tests/test_fcu_overhead.m': 'b7fd60337b62a156d4ef026d259c3e7a0c4dbaa97d26e2d4df08fdd6af0727ea',
    'tests/test_fcu_overhead.py': '0cb39b1af5ebeb87076e02721b0714bf00dd3b2360b8ff74c9bd9fa7518d1374',
    'tests/test_fcu_process_lifecycle.py': '8f1c3d957a6e77fb4ad051227c22d0ae61c20d8ed7bcb4b24f3490668cbae543',
    'tests/test_lazy_network.m': '1dbf72058d2f95c2481dc42564ad4c1beb84a507ba71998537262985cc61b6de',
    'tests/test_lightweight.py': '6060c9ece66852452de6fe0088fcaf85ab455ef1bacd93a2dabdf55321a3ea07',
    'tests/test_promotion_adapter.py': '689871b8aac029901a86bc46545a9b28b4eb3a034d9bf181c580e534a486227e',
    'tests/test_scroll_package.py': '4e60acc1734ed0596d1026d7b36c1224de86754f760220a6410dac165e5dd4af',
    'third_party/fakeclockup/compatibility-source.json': '60a18069780a5cc50bc85d375ec83e79a61ac7a7ce49f995d89e96664d739830',
    'tools/audio_cleanup_scope.py': '1c587361516e9d593fdaea40084f5149521f1fecb9b683234d2f3457df7e00f1',
    'tools/remove_high_refresh_scope.py': 'd2a0166c2d0fadee3e71366a4402278bb37c70013611c2b5f76c6e73ec058160',
    'tools/visual_dimming_scope.py': 'fe1330e51db06159ed07cd13a5d795289ef0a6eca953df493f1fd3ed93cb2cc3',
}
SELF = 'tools/low_load_scope.py'
git, require = previous.git, previous.require


def audit(root=ROOT):
    root = Path(root).resolve()
    require(git(root, 'rev-parse', BASE+'^{tree}').decode().strip() == TREE, 'Wrong .31 tree')
    rows = git(root, 'ls-tree', '-rz', '--full-tree', BASE).split(b'\0')[:-1]
    inputs = {}
    for row in rows:
        meta, name = row.split(b'\t', 1)
        mode, kind, oid = meta.decode().split()
        require(kind == 'blob' and mode in ('100644','100755'), 'Unsupported baseline entry')
        inputs[name.decode()] = (int(mode, 8), oid)
    require(len(inputs) == 235 and DELTA.keys() <= inputs.keys(), 'Invalid .31 inventory')
    require(previous.paths(root) == set(inputs) | {SELF}, 'Unexpected or missing files')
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


def project_031(root, dest):
    root, dest = Path(root).resolve(), Path(dest).resolve()
    require(not dest.exists() and not dest.is_relative_to(root), 'Expected new external destination')
    audit(root)
    subprocess.run(['git','clone','-q','--local','--shared','--no-checkout',str(root),str(dest)], check=True)
    git(dest,'checkout','-q','--detach',BASE)
    require(git(dest,'rev-parse','HEAD').decode().strip() == BASE, 'Bad projected HEAD')
    previous.audit(dest)
    return dest


def audited_original(root, name):
    with tempfile.TemporaryDirectory() as tmp:
        return previous.audited_original(project_031(root, Path(tmp)/'prior'), name)


if __name__ == '__main__':
    audit()
    if '--history' in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            prior = project_031(ROOT, Path(tmp)/'prior')
            for script in ('tools/cpu_memory_scope.py','tests/test_cpu_memory_scope.py'):
                subprocess.run([sys.executable,script],cwd=prior,check=True)
    print('PASS .32 exact delta + desktop/widget filter. NOT dyld or device evidence.')
