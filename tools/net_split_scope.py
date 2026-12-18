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
    'control': 'b2787f692e69460e2437b0ac2b4d86e59b9c0e0d38451474dac854740ecb4781',
    'RELEASE_NOTES.md': '096b7df37bc1a37c6a090eb4ad20d6007e03bf1bdab4985c704110064055dd85',
    'Makefile': 'fd2c53e156b7b6bdfc6b49e4701e3653ab66ae6d79e9f398bc17dff3b31e70f8',
    'RelaxTune.plist': 'c710dc7b4ac5b8ecc52eec0f009c3d02cd399c15c61b4abd3f899d0414b6bb47',
    'src/Tweak.x': 'ba836b7c0ce8ab04bf3b7baa20ddcc61d06ecebc3dff7e8c48a305f927bb5a24',
    'third_party/fakeclockup/compatibility-source.json': '2dd6ba7a0c18a5d8dcf22f044382d3989834ea4fd0783976db22d7a64e00e295',
    'layout/Library/ccSystem/FakeClockUp/compatibility-source.json': '2dd6ba7a0c18a5d8dcf22f044382d3989834ea4fd0783976db22d7a64e00e295',
    'tools/audio_cleanup_scope.py': '8a084208532a9e5af0672d815eec9c4381ba9e6d8110d18b6727d96bd7d83880',
    'tools/remove_high_refresh_scope.py': 'd580ab7114012eb13f26738b437627f4408ca51c56adba3016854de07f55b89e',
    'tools/visual_dimming_scope.py': '9d730f987de91cde55b621522aa023110e286afb96f64f9c92d2543cf08ae97c',
    'tests/test_scroll_package.py': 'f6dbfe28125277cfd219b036d6ffffdd49b4652cb0742d09ff48fd8887919c45',
    'tests/test_promotion_adapter.py': '9ca98fd7e573a7d33cf5b506f2905a11c4ce4549837760c2dad196519395824f',
    'tests/test_lightweight.py': 'f75cf1b8ea213fb2ed8dfa96177fcd9ef64644fad968559fa2929ea7887e0883',
    'tests/test_preferences.py': 'a9daabe28dcd781ab39c154e6f5dd1992af102b67eeab0511bc189e04681d20d',
    'tests/test_lazy_network.py': '41e045982e29c09011942c303c6f64a1b5f4d56e6a60dfb342a09ff18c4a2ed0',
    'tests/test_fcu_process_lifecycle.py': 'dd456c21c5d6fe7255f824356b840c0e4a9eda5cef8661ba618f0898620321b5',
    'tests/test_balanced_power.py': 'd3e21edcdd8e89c380a4c30af791fa06e85639d56667e167163c89fe1bf5662c',
    '.github/workflows/build.yml': 'c56dcd36f4fbbc3b674ba4c34932121540d03d11623051274509fcb28749767b',
    'tools/cpu_path_scope.py': '63641fdc900264816257948e4b56358a0cfe3858749a4d5e208beebdd68258cc',
    'tests/test_startup_reads.py': 'ec3e4df2a415b3b73a30f468e0e5b875bb00ffea1f272b45a5e232ce02da00d1',
    'tests/test_fakeclockup_integration.py': 'e8c6f027ed47d8aee45486ed982bf23de113e4bbb2fa7c1da8b16fd9a0773a7a',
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
    require('before-package::' in make and "name 'RelaxTuneNet.dylib' -delete" in make,
            'Optional module must be excluded from the desktop package')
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