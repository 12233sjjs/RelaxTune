#!/usr/bin/env python3
"""Bound .32 -> .33 file delta; historical validation does not test current runtime."""
import hashlib, plistlib, stat, sys, subprocess, tempfile
from pathlib import Path
import low_load_scope as previous
from cpu_memory_scope import paths

ROOT = Path(__file__).resolve().parents[1]
BASE = '3ac0ee0fd93d6e1f9bf83dfa92bc30e0fec2b72c'
TREE = 'bf4524fcf6e08dfc9290b843b00d487a09980f51'
DELTA = {
    '.github/workflows/build.yml': '165c20471f94f618c5284bbca45c1931b1c16e55e2fba75a084193d6177971ea',
    'RELEASE_NOTES.md': 'f63f7d8464d03427691a583e3d0fcd43355659f66dd2cebc521b4361a00b72da',
    'control': '2c516ada6933b7a238a84a5457259e7f59fb421a06f13ebc19140a512d79fe82',
    'layout/Library/ccSystem/FakeClockUp/compatibility-source.json': 'de1e5fad68f6488bc0bd12029dea1f774da73e3bb9631cc0a7011b73dbf095a3',
    'prefs/Resources/Root.plist': '9e69268d40a6270ca9d94a6654a95e2c831473ab2dc60f55097adfb34e8949a2',
    'prefs/RootController.m': '4ab2597aa76b71cefb1a5961564ad29fe81af8725a2a5bb8a06f655aebd17cc1',
    'src/FakeClockUpCompatibility.x': 'd5141ecb93ab091f953a9383113e0a61f55b05b3112e072d2af950877ebdf9c1',
    'src/Settings.h': '5e0871eb6c86857d6ec4483439f37ae5debeb94be10ae1af28b507d9d35b594f',
    'src/Settings.m': '5f30fd47340da7747523bebf9004bf630a801ba110e7cb41b0f5e704c28775f0',
    'src/Tweak.x': 'fc37f3454427631241cf7cb4e2c2c63a2576be527d047fe01df1afa703e92443',
    'tests/balanced_power_stubs/notify.h': '5db74f52dc4116221a50b38ec7514ae218cb1b8d3ed15410de3563b7b9c5e953',
    'tests/lazy_network_stubs/notify.h': 'b93e69266013598a6294b271a9595cb24fd07b1264384822da3f865573edf3b1',
    'tests/test_app_policy.m': '4308da81ad197e738d2182d51fa77e4bb1ee6251b155f1888c986298efc81454',
    'tests/test_balanced_power.m': '3c189d23ee755723398647761a36b0f71831267c624f655a3377b35b70240b25',
    'tests/test_balanced_power.py': '5b1d3c7e074865bb509e799d44bbbc26b6d296482490de088eba526e23068770',
    'tests/test_balanced_timer.m': '6c2ecd1e47bc871aeb9d6364b0373a120981271acdcbcab65fc9c5a738dc09d4',
    'tests/test_fakeclockup_integration.py': 'b5062f1adfaaa6127cc53f1add7e0a3a47ce14da4db7e4a9100f9a9a2a1080b8',
    'tests/test_fcu_install_queue.c': '93a903d6d0036f530eca820057da513b23e7a544e6cacbb21cb9f9e95d74885f',
    'tests/test_fcu_install_queue.py': 'a2284f7865e0e640de777c36cad640c5441708648cf9cb1fcf94fdf0e7699bfc',
    'tests/test_fcu_process_lifecycle.py': 'f256989c1fde35b7f18944dc36391ce0d347f0a8f4963dbdf2419bd181b3f941',
    'tests/test_lightweight.py': '3ba83d8a199706b64def2e1480b56983d552cafd8c6ccfa0e83ecb430bdeddb8',
    'tests/test_manual_modes_preferences.m': '39f7be9879f661446d9a3e1aef8b9945a983af5652782945ab0f8826425a9a7d',
    'tests/test_preferences.py': '4b6a6617cf3b1abed316af7ef640ea7c6ed7ba6def4e7d36a6aefcc06ee60192',
    'tests/test_promotion_adapter.py': '8285e1087297fdcae51fcd9559f3b62d436f084e13e0b578286bba5e4cf316a3',
    'third_party/fakeclockup/compatibility-source.json': 'de1e5fad68f6488bc0bd12029dea1f774da73e3bb9631cc0a7011b73dbf095a3',
    'tools/audio_cleanup_scope.py': '8f4b3792da564b97190c2033e8a5299fc3cd248a4cb9612bb0c95e32f980636e',
    'tools/remove_high_refresh_scope.py': 'dc8a6472c2c688969f1c13dfc1b1595f5a91f782eb1c0a637a82aaa9468eae32',
    'tools/visual_dimming_scope.py': '53c6252a81ac6b777e241d044d2cd3cfe7c27125ef2b448b55659fad0b7a62dd',
}
SELF = 'tools/smart_load_scope.py'
git, require = previous.git, previous.require


def audit(root=ROOT):
    root = Path(root).resolve()
    require(git(root, 'rev-parse', BASE+'^{tree}').decode().strip() == TREE, 'Wrong .32 tree')
    rows = git(root, 'ls-tree', '-rz', '--full-tree', BASE).split(b'\0')[:-1]
    inputs = {}
    for row in rows:
        meta, name = row.split(b'\t', 1)
        mode, kind, oid = meta.decode().split()
        require(kind == 'blob' and mode in ('100644','100755'), 'Unsupported baseline entry')
        inputs[name.decode()] = (int(mode, 8), oid)
    require(len(inputs) == 236 and DELTA.keys() <= inputs.keys(), 'Invalid .32 inventory')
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


def project_032(root, dest):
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
        return previous.audited_original(project_032(root, Path(tmp)/'prior'), name)


if __name__ == '__main__':
    audit()
    if '--history' in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            prior = project_032(ROOT, Path(tmp)/'prior')
            subprocess.run([sys.executable,'tools/low_load_scope.py','--history'],cwd=prior,check=True)
    print('PASS .33 exact delta; unchanged filters. No device validation.')
