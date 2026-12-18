#!/usr/bin/env python3
"""Bound .34 -> split-package delta: application processes stop loading the
desktop library. Historical validation does not test current runtime."""
import hashlib, plistlib, stat, subprocess
from pathlib import Path
import cpu_path_scope as previous

ROOT = Path(__file__).resolve().parents[1]
BASE = '7c5d09c7d55bb6b63eb98f318d123ddbf94d8449'
TREE = '37150099d6b4ca7539a6dd04ecfeb043068bccf0'
DELTA = {
    'control': '2cc5bd98f241ad21a85c4b5f8a3e726c8770ac6fc9303fe2cca1a6a9d526597f',
    'RELEASE_NOTES.md': '3fa887c4a25f6faed8a9f4363faee3be8bbee7dfa0d9a2dd8a674ddc1fb0861b',
    'Makefile': '0a03e6222cfc46885f02ac315f03257d37c13747c8fb021c844d6398bd69226a',
    'RelaxTune.plist': 'c710dc7b4ac5b8ecc52eec0f009c3d02cd399c15c61b4abd3f899d0414b6bb47',
    'src/Tweak.x': 'ba836b7c0ce8ab04bf3b7baa20ddcc61d06ecebc3dff7e8c48a305f927bb5a24',
    'third_party/fakeclockup/compatibility-source.json': '6f4994324e4bc6274befe9567a535a05c3c296d2475b4d2c603bef6bb9117d35',
    'layout/Library/ccSystem/FakeClockUp/compatibility-source.json': '6f4994324e4bc6274befe9567a535a05c3c296d2475b4d2c603bef6bb9117d35',
    'tools/audio_cleanup_scope.py': '0ea8a1d17273550fa2fa43089116f3994a1e352205117735dd68733a4d091662',
    'tools/remove_high_refresh_scope.py': '77ea6dacb2e9398f25343827ca34cfb0ffb1c121dc41c124fa5aad66b9159610',
    'tools/visual_dimming_scope.py': '8eb1b9570cd9a03819e7d1d9fe49bd5568259fce4d3e9eef8230c5e621de77fe',
    'tests/test_scroll_package.py': 'f6dbfe28125277cfd219b036d6ffffdd49b4652cb0742d09ff48fd8887919c45',
    'tests/test_promotion_adapter.py': '7c3b09c58fb909f9040f4f557173efcfec387bbca22b67ccad1a20c1733f68f7',
    'tests/test_lightweight.py': '3cd5930b6bec2c4e050e1eeae07048386f022474c6729572597dae45b25130f3',
    'tests/test_preferences.py': '96e2d6417ad0323d58bb7e1697e42ec7854688680e3633f9a49eb934a3a14290',
    'tests/test_lazy_network.py': 'ec5bf669bac036f7a621522598b8d0665a43bc1afc577eba6d876c05f227e5c7',
    'tests/test_fcu_process_lifecycle.py': 'dd456c21c5d6fe7255f824356b840c0e4a9eda5cef8661ba618f0898620321b5',
    'tests/test_balanced_power.py': 'd3e21edcdd8e89c380a4c30af791fa06e85639d56667e167163c89fe1bf5662c',
    '.github/workflows/build.yml': 'd131d4c8115f3b54f80d4fe831ffd3377ad70b85af4fa2250f7e1d1b39b90278',
    'tools/cpu_path_scope.py': '9bca1715f54fdb4e076c5cdee5610e19c9963a621ca19f0e27cd6bdb2a60345f',
    'tests/test_startup_reads.py': '999c06d8b7221022b70e4a6ad740a8386093957fea034ec6b6203f6015453416',
    'tests/test_fakeclockup_integration.py': 'adf65c1a1f9497e5aa89ee86a2c7b39f7eebb1f931fb2aa7c8273eaee9a38439',
}
ADDED = {
    'RelaxTuneNet.plist': 'e49a67582a6c2612aa6f6195f9c1213e34223ebfe59c626aefb755604a9a1919',
    'src/NetSettings.h': 'fa82a7d8da5fd266fdcc40a35dee6b05cc1f87918d599142eeb250eebaff47be',
    'src/NetSettings.m': '827aebbb057c93e1d7f07c80d9344324ef830082fbc5987c8495adae63f4f0c9',
    'src/NetTweak.x': '257e35f2fa2fca895846304b400c6649c30dccf4abe02c782d0421e33aa4f956',
}
SELF = 'tools/net_split_scope.py'
git, require = previous.git, previous.require


def audit(root=ROOT):
    root = Path(root).resolve()
    require(git(root, 'rev-parse', BASE+'^{tree}').decode().strip() == TREE, 'Wrong .34 tree')
    rows = git(root, 'ls-tree', '-rz', '--full-tree', BASE).split(b'\0')[:-1]
    inputs = {}
    for row in rows:
        meta, name = row.split(b'\t', 1)
        mode, kind, oid = meta.decode().split()
        require(kind == 'blob' and mode in ('100644','100755'), 'Unsupported baseline entry')
        inputs[name.decode()] = (int(mode, 8), oid)
    require(len(inputs) == 238 and DELTA.keys() <= inputs.keys(), 'Invalid .34 inventory')
    require(not (set(ADDED) & inputs.keys()), 'Split files must be new')
    require(previous.paths(root) == set(inputs) | set(ADDED) | {SELF}, 'Unexpected or missing files')
    for name, (mode, oid) in {**inputs, SELF: (0o100644, None)}.items():
        if name in ADDED or name == SELF:
            continue
        path = root / name
        require(path.lstat().st_mode == mode and stat.S_ISREG(mode), 'Mode drift: '+name)
        data = path.read_bytes()
        actual = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        if name in DELTA:
            require(actual != oid and hashlib.sha256(data).hexdigest() == DELTA[name], 'Delta drift: '+name)
        else:
            require(actual == oid, 'Unexpected edit: '+name)
    for name, digest in ADDED.items():
        path = root / name
        require(path.lstat().st_mode == 0o100644 and stat.S_ISREG(0o100644), 'Added mode: '+name)
        require(hashlib.sha256(path.read_bytes()).hexdigest() == digest, 'Added drift: '+name)

    # The split itself: applications must no longer link the desktop library,
    # and the desktop library must no longer carry network hook code.
    desktop = plistlib.loads((root/'RelaxTune.plist').read_bytes())['Filter']['Bundles']
    require(desktop == ['com.apple.springboard', 'com.apple.springboard.SpringBoardOutofCallUI'],
            'Desktop filter must not name UIKit')
    net = plistlib.loads((root/'RelaxTuneNet.plist').read_bytes())['Filter']['Bundles']
    require(net == ['com.apple.UIKit'], 'Network filter must be UIKit only')
    tweak = (root/'src/Tweak.x').read_text()
    for gone in ('%group RTApps', 'RTInstallAppNetworkHooksIfNeeded', 'RTInstallSocketHookIfNeeded',
                 'NSURLSessionConfiguration', 'RTAppNetworkHooksInstalled'):
        require(gone not in tweak, 'Desktop library still carries network code: '+gone)
    net_src = (root/'src/NetTweak.x').read_text()
    for needed in ('NSURLSessionConfiguration', 'RTInstallSocketHookIfNeeded', 'RTApps'):
        require(needed in net_src, 'Network library missing hook: '+needed)
    net_settings = (root/'src/NetSettings.m').read_text()
    for key in ('@"Enabled"', '@"Network"', '@"TCPNoDelay"'):
        require(key in net_settings, 'Network settings missing key: '+key)
    for forbidden in ('@"ReduceHomeScreenFade"', '@"AnimationExcludedApps"',
                      '@"ZombieReap"', '@"BalancedPower"'):
        require(forbidden not in net_settings, 'Network settings reads desktop key: '+forbidden)
    make = (root/'Makefile').read_text()
    require('TWEAK_NAME = RelaxTune RelaxTuneNet FakeClockUp' in make, 'Network library not declared')
    require('RelaxTuneNet_FILES = src/NetTweak.x src/NetSettings.m' in make, 'Network sources drift')
    require('src/Network.x' not in make.split('RelaxTuneNet_FILES')[0].split('RelaxTune_FILES')[1][:200],
            'Desktop library still compiles the socket module')
    return True


def project_034(root, dest):
    root, dest = Path(root).resolve(), Path(dest).resolve()
    require(not dest.exists() and not dest.is_relative_to(root), 'Expected new external destination')
    audit(root)
    subprocess.run(['git','clone','-q','--local','--shared','--no-checkout',str(root),str(dest)], check=True)
    git(dest,'checkout','-q','--detach',BASE)
    require(git(dest,'rev-parse','HEAD').decode().strip() == BASE, 'Bad projected HEAD')
    previous.audit(dest)
    return dest


def audited_original(root, name):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        return previous.audited_original(project_034(root, Path(tmp)/'prior'), name)


if __name__ == '__main__':
    audit()
    print('PASS exact .34 -> .36 package split; native/device proof not claimed')