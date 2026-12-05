#!/usr/bin/env python3
"""MemTrim 0.1.2 / RelaxTune 0.5.13 immutable import gates (stdlib only).

Usage: python3 tests/test_memtrim_integration.py [payload-root [control-root]]
       python3 tests/test_memtrim_integration.py payload-root --control-root dir
Payload root is dpkg-deb -x/-R output; control-root is dpkg-deb -e output
(or its DEBIAN directory). Missing extracted control is explicitly reported.
Facts below were independently pinned from the supplied SHA-256-verified DEB,
NOT learned from the production manifests. No executable/script is run here.
Numeric donor tar UID/GID are 501/20 (uname/gname root/wheel); final package
payload ownership must be normalized to 0/0 by the archive verifier in CI.
Source checkout UID is deliberately not tested. These are not device tests.
"""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import re
import stat
import struct

ROOT = Path(__file__).resolve().parents[1]
DONOR_SHA256 = 'a1cce038aaebd34dbc511046c87a4fc02e682de63edcda665adedb50b7bff8fc'
BASELINE = '02c13f9f3b192a9b8618d1b765f83f654ac76874'
ENTRY = 'Library/PreferenceLoader/Preferences/MemTrim.plist'
DAEMON = 'Library/LaunchDaemons/com.crctdd.memtrim.daemon.plist'
PREFS = 'Library/PreferenceBundles/MemTrimPrefs.bundle/MemTrimPrefs'
LABEL = 'com.crctdd.memtrim.daemon'

# path: (size, SHA-256, mode); original tar numeric owners are 501/20.
ORIGINAL = {
    'Library/LaunchDaemons/com.crctdd.memtrim.daemon.plist': (275, '7bb6087cd2b2c07ebaa10cff435b20e6aa922e752a714fd9e24d7411c5b05eff', 0o644),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimClient.dylib': (169616, '2c94df80eb8583c17618acbe7d54c62fc5c6c701618b8923eea336b0bb2e0522', 0o755),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimClient.plist': (87, '023eb9e22181a840bc7ead9806b70b33e6ebb5822adb1ffe5afda3873459c35b', 0o644),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimSquidFix.dylib': (172448, '97837629420bbd7e1d025da443dcd538f891ba7975c42f36715177e898b6d9f8', 0o755),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimSquidFix.plist': (85, 'ddbd214bba764e1b46163e14acd84c1e90e9e32835e34fed493388391a021863', 0o644),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimToast.dylib': (171232, '6c20e57ce245341fbfe16607b1bfcb6103a7cb933b0aa710ea3023cbf36a8f75', 0o755),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimToast.plist': (85, 'ddbd214bba764e1b46163e14acd84c1e90e9e32835e34fed493388391a021863', 0o644),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimURL.dylib': (169600, '5adfcbe6c3ff4d4ae66d3ade41dd9e35f1c17bf43f0026980314c62239e787a0', 0o755),
    'Library/MobileSubstrate/DynamicLibraries/MemTrimURL.plist': (91, 'c74e08d720077df4ece127b30dc22426d3c524d4718dee5d4d18976cad1f18c4', 0o644),
    'Library/PreferenceBundles/MemTrimPrefs.bundle/Info.plist': (387, '4d22b51d329f0a851b562e4525f30b268a20c6bed78a4b1d7cc560c9eb1a6234', 0o644),
    'Library/PreferenceBundles/MemTrimPrefs.bundle/MemTrimPrefs': (278208, 'b1ab474c56977b8df0de19dd746968fe231f3d4fcd80d32ddeb2f0e3b98b5243', 0o755),
    'Library/PreferenceBundles/MemTrimPrefs.bundle/icon.png': (2458, '6d49d10cfde869c96dbabba7e9b3e6a68b1ca64ba351d021eb3b24c2c536dbf8', 0o644),
    'Library/PreferenceBundles/MemTrimPrefs.bundle/icon@2x.png': (5394, '8edf704401f43a669722439505ed54a811eb52369633b9748c64ae3d84942dce', 0o644),
    'Library/PreferenceBundles/MemTrimPrefs.bundle/icon@3x.png': (9618, '3ca440735d7813e5ca99be5250d536ff53a22a9baa943bfcd0670ec6c4c88c82', 0o644),
    'Library/PreferenceLoader/Preferences/MemTrim.plist': (188, '74cd7623667c4669f272aaa51f9961e561f10710483169b08cc3513811227f14', 0o644),
    'usr/libexec/memtrimd': (190080, '2799d3afd19249f6135ea7fb28cae819cc6d27a7c3e318a90f528cc1ce309b8d', 0o755),
}
# Immutable donor provenance: never replace these with the hardened active bytes.
SCRIPTS = {
    'postinst': (1939, '14f04c322b6817f20ea4b911471b5934052fe87712c60af4b5d4c4123f981046', 0o755),
    'prerm': (1936, '47ace03795d48b304b77391d6bf76ecd6c7c8b54d58d19295544efba236bd639', 0o755),
}
ACTIVE_SCRIPTS = dict(SCRIPTS, postinst=(2018,
    '8b1b66de491bb2ffbebec805d1c7c90892d0ebd557fc2f457b6a9886965a15b2', 0o755))
HELPER = 'usr/libexec/RelaxTuneMemTrimPrepare'
HELPER_SOURCES = {
    'installer/MemTrimRuntime.c': '7a3a8c8e7777c97593e87f34ff5e68877c6e2573dc20e713a938eb03c9b70520',
    'installer/MemTrimRuntime.h': 'cf22b41beafa7bdb42fadda2b9a7216385cf027eda9cfbcef65ef1f0e7cda7d2',
    'installer/MemTrimRuntimePrepare.m': '3d9eb74d8d7e8f75eb9a78ae787ea3c1921858e9026bbc638de8562c0bc04249',
}
PRESERVED = {
    'RelaxTune.plist': 'bc95028ca3d1895ba75d82005412e954d6ae24fec966ac87e23b9cbea2c424e1',
    'RelaxTuneAudio.plist': 'ca8feac6b273a617c1c41043ee5511b7b2ace0592de7ee2a3fb1e06a88dcdbb0',
    'layout/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib': 'd98db5e9d9f25160b9dea9cb555804d2d0bc89660072eac203139aac3130029f',
    'layout/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.plist': '023eb9e22181a840bc7ead9806b70b33e6ebb5822adb1ffe5afda3873459c35b',
    'layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib': '6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07',
    'layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist': '73d6d16c4dfeca984eea330f6e9408fd8b4ced6dfa45cf779f8590ceee0718ed',
    'layout/Library/PreferenceBundles/FakeClockUp.bundle/FakeClockUp': '635b5568d068f08b905ff1ed3399df746acbabbc7a3d446ee8d7d6f5c53d3a37',
    'layout/Library/PreferenceBundles/FakeClockUp.bundle/Info.plist': 'e55cc446b0194db89db9791fa568f82ea23b22f533142d214134ae8bb45bb629',
    'layout/Library/PreferenceBundles/FakeClockUp.bundle/LICENSE': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    'layout/Library/PreferenceBundles/FakeClockUp.bundle/RelaxTune-Chinese-NOTICE.txt': 'aa6e3abb23246b6f752acb71e0f1f09696744ea523e6f8560f5c2f059a52bce6',
    'layout/Library/PreferenceBundles/FakeClockUp.bundle/icon.png': 'ec442bda5d851aa1f9aad9529bb9aba7db682f776dfadb38baac7724c834aa16',
    'layout/Library/PreferenceBundles/FakeClockUp.bundle/icon@2x.png': '7f60841847d8ca01dc4432e550c8e6288583ea829adba234a82c6ebd86e2373f',
    'layout/Library/PreferenceBundles/FakeClockUp.bundle/icon@3x.png': 'a5071e82772480933ca84be29c5784418069a1aecd884771e40c482bc45803d2',
    'layout/Library/PreferenceLoader/Preferences/RelaxTune.plist': '91dc06a838a97f960e9fead71f2e1656a97a002c4b19af4fede5ce41574317f4',
    'layout/Library/ccSystem/FakeClockUp/LICENSE': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    'layout/Library/ccSystem/FakeClockUp/NOTICE': 'aa6e3abb23246b6f752acb71e0f1f09696744ea523e6f8560f5c2f059a52bce6',
    'layout/Library/ccSystem/FakeClockUp/manifest.json': '874352ff229a6ac27fcc7fbf7f0c1307e390bd19e6f4b9c7f17025f1764b4c35',
    'layout/Library/ccSystem/system_tweaks.sh': '855a2a956ffc68d434f50f25c9299e840eeda478a37dc1960fef49b6438c60b7',
    'prefs/Resources/Info.plist': '1acfb8e64c601440cbfa95c83a6734ca6a278b9daccb9bac1281c41386b60756',
    'prefs/Resources/icon.png': '7cd0d67098887d63f29749371e691bb4055d2ebd550fd260c8f68104f50804d2',
    'prefs/Resources/icon@2x.png': '70b3aa60a1279c1ec60fb4a3744370dac31640011805ce4e0bc8ee8831c20255',
    'prefs/Resources/icon@3x.png': 'fdc5e5a4809bcbc8dee1d07624e1f7da2ee8eb67312230b9828338c3ca0dae51',
    'prefs/RootController.m': 'f106123b691981c34c24ecbe7a82727b9cab5cd7d23b7465b500742678539d74',
    'src/Animation.h': '75b0a7dc976f1d8f7d75acd6d35fe0a456df8b211d5fd15ecd78d9dfc17d98b4',
    'src/Animation.x': 'c882c5c2ed0b15d6004646d281f2ba48871e44db8c65f099263faf2fef9e9b06',
    'src/AnimationSettings.h': 'b7655eda1d2a593c359c29709eb163626e7713156623a6c8c1111b4a68632d8e',
    'src/Audio.x': 'b32f6a2b028c9e87aadcc3700a1c659599aa43b98e220a9f27f16a9d148cc36c',
    'src/DSP.c': 'd20a4b2dcfeb0198df18b9163259029ca16cbc65828fac9733d8ce8a91349619',
    'src/DSP.h': '56b966e466a0bb2262c12f39739d525e93a661c09d89e58b87e130710d081861',
    'src/Network.x': 'd4c9889108d4d2e4a4f35572473a6b49566b9847f8e3d54be09252b76b527ce4',
    'src/NetworkPolicy.h': '3d5bbe34ebce8cc503de0178fe52f0270eacbe8718fea78d9d4a851125079715',
    'src/Refresh.x': '56f851a451b24ca68772561cdf5410fca5b2803a8f2c9815cc1c3f05e466cb24',
    'src/Settings.h': 'bc4ac4a8152d02e45f36dcfa1667988ece7793d5a73e6f8de87d09a28f20f68e',
    'src/Settings.m': 'aa1e272c22e20ba8fd45a898bd686aebadf8558e65b6afad1e441f2876333955',
    'src/Tweak.x': '921a25d5706d3c19a0ef63c2ab00a7d25ba7b7907406624b9b599aca81df9b96',
    'src/VisualDimming.x': '74e9273085c2f6a7d3ba4ab5f28321c8641ff80b843bd86d17c4277eb663ff4d',
    'third_party/fakeclockup/LICENSE': 'cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30',
    'third_party/fakeclockup/NOTICE': 'aa6e3abb23246b6f752acb71e0f1f09696744ea523e6f8560f5c2f059a52bce6',
    'third_party/fakeclockup/README.md': 'e9d6896e9694a5f715378f9f4f82710a8b1fbd7bf0ce7271751e76c4283ee690',
    'third_party/fakeclockup/manifest.json': '874352ff229a6ac27fcc7fbf7f0c1307e390bd19e6f4b9c7f17025f1764b4c35',
    'third_party/fakeclockup/original-preferences.bin': '1b5851edd3c934ef92da8def3470b513f7ee055c59e2811b4f132305d8ae18eb',
}
BASELINE_ROOT = '71a55dcfe9a8d85732fc496a11da71c5b2240a1e00bfd8090b678a421b2da358'

ACTIVE = {p: f for p, f in ORIGINAL.items() if p != ENTRY}
MODULES = ('MemTrimClient', 'MemTrimSquidFix', 'MemTrimToast', 'MemTrimURL')

def digest(data):
    return hashlib.sha256(data).hexdigest()

def sha256(path):
    return digest(path.read_bytes())

def plist(path):
    return plistlib.loads(path.read_bytes())

def canonical(value):
    return digest(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':')).encode())

def check_file(path, facts):
    assert path.is_file() and not path.is_symlink(), f'Missing original file: {path}'
    size, sha, mode = facts
    assert path.stat().st_size == size and sha256(path) == sha, f'Modified original bytes: {path}'
    assert stat.S_IMODE(path.stat().st_mode) == mode, f'Changed original mode: {path}'

def records(pinned):
    return [dict(path=p, size=f[0], sha256=f[1], mode=oct(f[2]),
                 uid=501, gid=20, type='file') for p, f in sorted(pinned.items())]

def check_manifest(path):
    m = json.loads(path.read_text())
    expected_active = [dict(path=p, size=f[0], sha256=f[1], mode=oct(f[2]),
        type='file', expected_final_uid=0, expected_final_gid=0) for p, f in sorted(ACTIVE_SCRIPTS.items())]
    assert canonical(sorted(m['active_installer_scripts'], key=lambda r: r['path'])) == canonical(expected_active), 'Active installer records differ from reviewed hardening facts'
    hardening = dict(original_scripts_archived=True, active_prerm_unmodified=True,
        active_postinst_modified=True, helper_path=HELPER, runtime_creation_identity='mobile',
        no_root_runtime_path_mutation=True, permanent_privilege_drop_before_filesystem=True,
        no_root_fallback=True, helper_failure_before_service_bootout=True)
    assert canonical(m['installer_hardening']) == canonical(hardening), 'Installer hardening contract changed'
    required = dict(integration_version='0.5.13', donor_package='com.crctdd.memtrim',
        donor_version='0.1.2', donor_architecture='iphoneos-arm64e', author='crctdd',
        homepage='https://crctdd.github.io/repo/', donor_size=176808,
        donor_sha256=DONOR_SHA256, preserved_baseline=BASELINE,
        installed_payload_uid=0, installed_payload_gid=0,
        removed_paths=[ENTRY], binary_modifications=False,
        source_to_binary_reproducibility_proven=False, device_tested=False,
        license_in_donor=False, own_preferences_domain='com.crctdd.memtrim',
        service_label=LABEL, no_extra_automatic_cleaning=True,
        entry=dict(path=ENTRY, packaged=False, internal_action='rtOpenMemTrim:',
                   bundle='MemTrimPrefs', principal_class='MTPreferencesController'))
    for key, value in required.items():
        assert m[key] == value and type(m[key]) is type(value), ('Provenance changed', path, key)
    for key, pinned in (('original_donor_files', ORIGINAL), ('files', ACTIVE), ('installer_scripts', SCRIPTS)):
        actual = m[key]
        assert len(actual) == len(pinned), ('Missing/duplicate manifest records', key)
        assert sorted(actual, key=lambda x: x['path']) == records(pinned), \
            ('Manifest differs from independently pinned donor facts', path, key)

def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from strings(k)
            yield from strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from strings(v)

def check_entry(root):
    path = root / ENTRY
    assert not path.exists() and not path.is_symlink(), 'Standalone MemTrim entry forbidden'
    for path in (root / 'Library/PreferenceLoader/Preferences').rglob('*'):
        if path.is_dir():
            continue
        assert not path.is_symlink(), ('PreferenceLoader symlink forbidden', path)
        for text in strings(plist(path)):
            assert not any(t in text.casefold() for t in ('memtrim', 'mtpreferencescontroller')), \
                ('Standalone MemTrim alias forbidden', path, text)

def check_root(path):
    value = plist(path)
    items = value['items']
    links = [i for i in items if i.get('id') == 'RTMemTrimSettings']
    assert links == [dict(cell='PSButtonCell', label='MemTrim 内存优化',
                          id='RTMemTrimSettings', action='rtOpenMemTrim:')], 'Missing internal MemTrim bridge entry'
    groups = [i for i in items if i.get('id') == 'RTMemTrimGroup']
    assert len(groups) == 1 and groups[0]['cell'] == 'PSGroupCell', 'Missing MemTrim group'
    assert all(t in groups[0]['footerText'] for t in ('MemTrim', '自己的开关', '后台服务', '上方功能开关不控制', '不要另装')), 'MemTrim independence notice changed'
    actions = [s for s in strings(value) if s == 'rtOpenMemTrim:']
    assert len(actions) == 1, 'Duplicate internal MemTrim entry'
    old = dict(value, items=[i for i in items if i.get('id') not in ('RTMemTrimGroup', 'RTMemTrimSettings')])
    assert canonical(old) == BASELINE_ROOT, 'Existing feature items/defaults/domains changed'

def macho_slices(data):
    assert data[:4] == b'\xca\xfe\xba\xbe', 'Expected original fat Mach-O'
    count = struct.unpack_from('>I', data, 4)[0]
    assert count == 2, 'Expected arm64 + arm64e'
    out = []
    for i in range(count):
        cpu, sub, base, size, align = struct.unpack_from('>IIIII', data, 8 + i * 20)
        assert (cpu, sub) == (0x100000c, (0, 0x80000002)[i]), 'Changed Mach-O architecture'
        assert base + size <= len(data) and data[base:base + 4] == b'\xcf\xfa\xed\xfe'
        out.append((base, size))
    return out

def check_macho(path):
    data = path.read_bytes()
    for base, size in macho_slices(data):
        filetype, ncmds = struct.unpack_from('<II', data, base + 12)
        assert filetype == (2 if path.name == 'memtrimd' else 6), path
        pos = base + 32
        deps = []
        for _ in range(ncmds):
            cmd, length = struct.unpack_from('<II', data, pos)
            assert length >= 8 and pos + length <= base + size, path
            if cmd in (12, 13, 0x80000018, 0x8000001f, 0x80000023):
                offset = struct.unpack_from('<I', data, pos + 8)[0]
                deps.append(data[pos + offset:pos + length].split(b'\0')[0].decode())
            pos += length
        assert '/usr/lib/libobjc.A.dylib' in deps and '/usr/lib/libSystem.B.dylib' in deps
        if path.suffix == '.dylib':
            assert '@loader_path/.jbroot/usr/lib/libsubstrate.dylib' in deps
            assert '@loader_path/.jbroot/Library/MobileSubstrate/DynamicLibraries/' + path.name in deps
        if path.name in ('memtrimd', 'MemTrimPrefs', 'MemTrimSquidFix.dylib'):
            assert '@loader_path/.jbroot/usr/lib/libroothide.dylib' in deps
    # Exact file hash checks pin ALL load commands/dependencies, code, defaults,
    # URL handlers and embedded author/contact strings, not merely this subset.


def check_helper(path):
    assert path.is_file() and not path.is_symlink(), 'Missing hardened runtime helper'
    assert stat.S_IMODE(path.stat().st_mode) == 0o755, 'Wrong runtime helper mode'
    data = path.read_bytes()
    for base, size in macho_slices(data):
        assert struct.unpack_from('<I', data, base + 12)[0] == 2, 'Runtime helper must be MH_EXECUTE'
        part = data[base:base + size]
        for symbol in (b'_setgroups', b'_setgid', b'_setuid', b'_getuid', b'_geteuid',
                       b'_getgid', b'_getegid', b'_getgroups', b'_mkdir', b'_open',
                       b'_fstat', b'_fchmod'):
            assert symbol + b'\0' in part, ('Missing helper privilege/path contract import', symbol)
        for symbol in (b'_chown', b'_chmod', b'_seteuid', b'_system', b'_posix_spawn'):
            assert symbol + b'\0' not in part, ('Forbidden helper root/path mutation import', symbol)
        assert b'@loader_path/.jbroot/usr/lib/libroothide.dylib\0' in part, 'Missing helper RootHide dependency'
    # Import markers are static smoke checks, NOT proof of ordering or permanent
    # credential drop. The independent native runtime tests/source audit own that.


def check_payload(root, packaged=False):
    check_entry(root)
    for name, facts in ACTIVE.items():
        check_file(root / name, facts)
    expected = set(ACTIVE) | ({HELPER} if packaged else set())
    if packaged:
        check_helper(root / HELPER)
    active = {p.relative_to(root).as_posix() for p in root.rglob('*')
              if (p.is_file() or p.is_symlink()) and
              ('memtrim' in p.name.casefold() or 'MemTrimPrefs.bundle' in p.parts)
              and 'ccSystem' not in p.parts}
    assert active == expected, ('Unexpected/missing MemTrim payload', active ^ expected)
    hashes = {f[1] for p, f in ACTIVE.items() if p.endswith(('.dylib', '/MemTrimPrefs', '/memtrimd'))}
    if packaged:
        hashes.add(sha256(root / HELPER))
    by_hash = {h: [] for h in hashes}
    for p in root.rglob('*'):
        if p.is_file() and not p.is_symlink():
            h = sha256(p)
            if h in by_hash:
                by_hash[h].append(p)
    for matches in by_hash.values():
        assert len(matches) == 1, ('Duplicate original executable', matches)
    daemon = plist(root / DAEMON)
    assert daemon == dict(GroupName='mobile', LegacyTimers=True, ThrottleInterval=10,
        ProcessType='Interactive', UserName='mobile', ProgramArguments=['/usr/libexec/memtrimd', '--daemon'],
        RunAtLoad=True, KeepAlive=True, Label=LABEL), 'Changed original launchd contract'
    filters = ({'Bundles': ['com.apple.UIKit']}, {'Executables': ['SpringBoard']},
               {'Executables': ['SpringBoard']}, {'Executables': ['lsd', 'SpringBoard']})
    for module, value in zip(MODULES, filters):
        stem = root / 'Library/MobileSubstrate/DynamicLibraries' / module
        assert plist(stem.with_suffix('.plist')) == {'Filter': value}, ('Changed original filter', module)
        check_macho(stem.with_suffix('.dylib'))
    info = plist(root / 'Library/PreferenceBundles/MemTrimPrefs.bundle/Info.plist')
    assert info['NSPrincipalClass'] == 'MTPreferencesController'
    assert info['CFBundleIdentifier'] == 'com.crctdd.memtrim'
    assert info['CFBundleExecutable'] == 'MemTrimPrefs'
    check_macho(root / PREFS)
    check_macho(root / 'usr/libexec/memtrimd')
    provenance = root / 'Library/ccSystem/MemTrim'
    check_manifest(provenance / 'manifest.json')
    for name in ('manifest.json', 'NOTICE'):
        assert (provenance / name).read_bytes() == (ROOT / 'third_party/memtrim' / name).read_bytes(), ('Vendor provenance mismatch', name)
    if packaged:
        check_root(root / 'Library/PreferenceBundles/RelaxTunePrefs.bundle/Root.plist')
        b = (root / 'Library/PreferenceBundles/RelaxTunePrefs.bundle/RelaxTunePrefs').read_bytes()
        for base, size in macho_slices(b):
            for marker in (b'rtOpenMemTrim:', b'MTPreferencesController', b'loadAndReturnError:', b'principalClass', b'pushController:animate:'):
                assert marker + b'\0' in b[base:base + size], ('Missing compiled MemTrim bridge', marker)


def check_control(path, packaged=False):
    fields = dict(line.split(':', 1) for line in path.read_text().splitlines()
                  if line and not line[0].isspace() and ':' in line)
    fields = {k: v.strip() for k, v in fields.items()}
    assert fields['Package'] == 'com.12233sjjs.relaxtune'
    assert fields['Version'] == '0.5.13'
    assert fields['Architecture'] == ('iphoneos-arm64e' if packaged else 'iphoneos-arm64'), 'Wrong control architecture for scope'
    assert fields['Depends'] == 'firmware (>= 16.0), firmware (<< 17.0), mobilesubstrate, preferenceloader', 'Changed dependencies/firmware boundary'
    conflicts = {s.strip() for s in fields['Conflicts'].split(',')}
    assert conflicts == {'com.doimty.promotion', 'cn.zqbb.fix120hz', 'cn.zqbb.fix120hz15',
        'com.zqbb.fix120hz', 'com.zqbb.dynamic120hz', 'com.ichitaso.fakeclockup',
        'jp.novi.fakeclockup', 'jp.novi.fakeclockup2', 'com.crctdd.memtrim'}, 'Changed donor conflicts'

def check_scripts(control):
    for name, facts in ACTIVE_SCRIPTS.items():
        check_file(control / name, facts)

def check_original_scripts():
    for name, facts in SCRIPTS.items():
        check_file(ROOT / 'third_party/memtrim/original-files' / name, facts)

def check_source():
    check_original_scripts()
    for name, h in HELPER_SOURCES.items():
        path = ROOT / name
        assert path.is_file() and not path.is_symlink() and sha256(path) == h, ('Reviewed runtime helper source changed', name)
    for name, h in PRESERVED.items():
        assert (ROOT / name).is_file() and not (ROOT / name).is_symlink() and sha256(ROOT / name) == h, ('Existing production baseline changed', name)
    assert sha256(ROOT / 'Makefile') == '3b127a3698dce94c535ead588a4787820ffad2a9735bd723998e52aa0ee7e62a', 'Changed build inputs/RootHide guard'
    check_manifest(ROOT / 'third_party/memtrim/manifest.json')
    check_file(ROOT / 'third_party/memtrim/original-files/MemTrim.plist', ORIGINAL[ENTRY])
    check_file(ROOT / 'third_party/memtrim/original-files/control', (349, '16259d691f99a64c3360c88fdcc0bea31920f5f8b9cddc3c5790f80fb7c1f86f', 0o644))
    notice = (ROOT / 'third_party/memtrim/NOTICE').read_text()
    assert all(t in notice for t in ('crctdd', 'https://crctdd.github.io/repo/', DONOR_SHA256,
        '0.1.2', '0.5.13', 'no LICENSE', 'No binary patching', 'Static checks and mock tests')), 'Incomplete original vendor provenance/boundary'
    bridge = (ROOT / 'prefs/MemTrimBridge.m').read_text()
    assert re.search(r'-\s*\(void\)\s*rtOpenMemTrim\s*:\s*\(PSSpecifier\s*\*\)\s*\w+\s*\{', bridge), 'Missing source bridge method'
    for token in ('jbroot(@"/Library/PreferenceBundles/MemTrimPrefs.bundle")', 'loadAndReturnError:',
        'principalClass', 'MTPreferencesController', 'PSViewController.class', 'pushController:controller animate:YES',
        'controller.specifier = specifier', 'controller.parentController = self', 'controller.rootController = self.rootController'):
        assert token in bridge, ('Missing original-bundle bridge contract', token)
    assert not re.search(r'CFPreferences|setPreferenceValue|writeToFile:|system\s*\(|posix_spawn|NSTask|TEST_ROOT|TEST_MODE', bridge), 'Bridge must not write preferences or add test-only/runtime hooks'
    check_root(ROOT / 'prefs/Resources/Root.plist')
    check_control(ROOT / 'control')
    check_scripts(ROOT / 'layout/DEBIAN')
    check_payload(ROOT / 'layout')
    print('PASS: MemTrim source: 15 exact donor files, 16 original records, 2 archived originals, 2 reviewed active scripts, privilege-drop helper, 41 preserved baseline files, one internal entry')

def check_package(package, control=None):
    package = Path(package).resolve()
    assert (package / 'Library').is_dir() and not (package / 'var/jb/Library').exists(), 'Expected one RootHide package prefix'
    check_payload(package, packaged=True)
    selected = Path(control).resolve() if control else package / 'DEBIAN'
    if (selected / 'DEBIAN').is_dir():
        selected /= 'DEBIAN'
    if control or selected.exists():
        check_control(selected / 'control', packaged=True)
        check_scripts(selected)
        print('PASS: extracted control/scripts; original donor owners 501/20; Theos control owner normalization allowed')
    else:
        print('NOTE: -x payload only: package scripts/control NOT inspected; CI must also use -e + --control-root or -R')
    # Filesystem extraction cannot establish tar ownership. Do not confuse the
    # extraction user's UID with archive metadata; CI must inspect data.tar.
    print('PASS: extracted MemTrim payload/compiled entry; archive payload UID/GID 0/0 remains a separate required CI gate')

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('package', nargs='?', type=Path)
    p.add_argument('control', nargs='?', type=Path)
    p.add_argument('--control-root', type=Path)
    args = p.parse_args()
    assert not (args.control and args.control_root), 'Choose one control-root argument'
    assert args.package or not (args.control or args.control_root), 'Control root requires payload root'
    check_source()
    if args.package:
        check_package(args.package, args.control_root or args.control)
    print('STATIC ONLY: no iOS/device, AMFI/PAC, memory cleaning, app survival or real launchd validation')

if __name__ == '__main__':
    main()
