#!/usr/bin/env python3
"""Mutation controls for MemTrim gates; only temporary fixture copies are edited.
No executable or installer is executed. Existing FakeClockUp gates are retained.
"""
import contextlib
import io
import json
from pathlib import Path
import plistlib
import shutil
import struct
import tempfile
import unittest
from unittest.mock import patch
import test_memtrim_integration as gate

class MemTrimGuards(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='rt-memtrim-guard-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ('src', 'prefs', 'layout', 'third_party', 'installer'):
            shutil.copytree(gate.ROOT / name, self.root / name, symlinks=True)
        for name in ('Makefile', 'control', 'RelaxTune.plist', 'RelaxTuneAudio.plist'):
            shutil.copy2(gate.ROOT / name, self.root / name)
        override = patch.object(gate, 'ROOT', self.root)
        override.start()
        self.addCleanup(override.stop)

    def validate(self):
        with contextlib.redirect_stdout(io.StringIO()):
            gate.check_source()

    def reject(self, mutation):
        self.validate()  # Every negative control has an independently passing fixture.
        mutation(self)
        with self.assertRaises(AssertionError):
            self.validate()

    def text(self, name, old, new):
        path = self.root / name
        value = path.read_text()
        self.assertIn(old, value)
        path.write_text(value.replace(old, new, 1))

    def mutate_plist(self, name, mutate):
        path = self.root / name
        value = plistlib.loads(path.read_bytes())
        mutate(value)
        path.write_bytes(plistlib.dumps(value, fmt=plistlib.FMT_BINARY))

    def mutate_manifest(self, mutate):
        for name in ('third_party/memtrim/manifest.json', 'layout/Library/ccSystem/MemTrim/manifest.json'):
            path = self.root / name
            value = json.loads(path.read_text())
            mutate(value)
            path.write_text(json.dumps(value))

    def flip(self, name):
        path = self.root / name
        data = bytearray(path.read_bytes()); data[-1] ^= 1
        path.write_bytes(data)

    def alias(self, value, fmt=plistlib.FMT_BINARY):
        path = self.root / 'layout/Library/PreferenceLoader/Preferences/HarmlessName.plist'
        path.write_bytes(plistlib.dumps({'entries': [{'nested': value}]}, fmt=fmt))

    def package_fixture(self):
        root = self.root / 'layout'
        bundle = root / 'Library/PreferenceBundles/RelaxTunePrefs.bundle'
        bundle.mkdir()
        shutil.copy2(self.root / 'prefs/Resources/Root.plist', bundle / 'Root.plist')
        # Structurally minimal, inert byte fixture for selector inspection ONLY;
        # not compiled app/device evidence and never executed.
        markers = b'rtOpenMemTrim:\0MTPreferencesController\0loadAndReturnError:\0principalClass\0pushController:animate:\0'
        part = b'\xcf\xfa\xed\xfe' + b'\0' * 28 + markers
        data = bytearray(1024 + len(part))
        struct.pack_into('>II', data, 0, 0xcafebabe, 2)
        for i, (sub, off) in enumerate(((0, 512), (0x80000002, 1024))):
            struct.pack_into('>IIIII', data, 8 + i * 20, 0x100000c, sub, off, len(part), 0)
            data[off:off + len(part)] = part
        (bundle / 'RelaxTunePrefs').write_bytes(data)
        imports = b'\0'.join([b'_setgroups', b'_setgid', b'_setuid', b'_getuid', b'_geteuid',
            b'_getgid', b'_getegid', b'_getgroups', b'_mkdir', b'_open', b'_fstat', b'_fchmod',
            b'@loader_path/.jbroot/usr/lib/libroothide.dylib', b''])
        part = struct.pack('<8I', 0xfeedfacf, 0x100000c, 0, 2, 0, 0, 0, 0) + imports
        data = bytearray(1024 + len(part))
        struct.pack_into('>II', data, 0, 0xcafebabe, 2)
        for i, (sub, off) in enumerate(((0, 512), (0x80000002, 1024))):
            struct.pack_into('>IIIII', data, 8 + i * 20, 0x100000c, sub, off, len(part), 0)
            data[off:off + len(part)] = part
        helper = root / gate.HELPER
        helper.write_bytes(data)
        helper.chmod(0o755)
        shutil.copy2(self.root / 'control', root / 'DEBIAN/control')
        self.text('layout/DEBIAN/control', 'Architecture: iphoneos-arm64', 'Architecture: iphoneos-arm64e')
        return root

    def test_unchanged_source(self):
        self.validate()

    def test_packaged_fixture_with_control(self):
        root = self.package_fixture()
        with contextlib.redirect_stdout(io.StringIO()):
            gate.check_package(root, root / 'DEBIAN')

    def test_packaged_missing_bridge_selector(self):
        root = self.package_fixture()
        path = root / 'Library/PreferenceBundles/RelaxTunePrefs.bundle/RelaxTunePrefs'
        path.write_bytes(path.read_bytes().replace(b'rtOpenMemTrim:', b'xxOpenMemTrim:'))
        with self.assertRaisesRegex(AssertionError, 'compiled MemTrim bridge'):
            gate.check_package(root)

    def test_packaged_wrong_control_script(self):
        root = self.package_fixture()
        self.flip('layout/DEBIAN/prerm')
        with self.assertRaisesRegex(AssertionError, 'Modified original bytes'):
            gate.check_package(root)

    def test_packaged_wrong_control_dependency(self):
        root = self.package_fixture()
        self.text('layout/DEBIAN/control', ', preferenceloader', '')
        with self.assertRaisesRegex(AssertionError, 'dependencies'):
            gate.check_package(root)

    def test_packaged_wrong_architecture(self):
        root = self.package_fixture()
        self.text('layout/DEBIAN/control', 'iphoneos-arm64e', 'iphoneos-arm64')
        with self.assertRaisesRegex(AssertionError, 'architecture'):
            gate.check_package(root)

    def test_packaged_missing_helper(self):
        root = self.package_fixture()
        (root / gate.HELPER).unlink()
        with self.assertRaisesRegex(AssertionError, 'Missing hardened runtime helper'):
            gate.check_package(root)

    def test_packaged_helper_wrong_mode(self):
        root = self.package_fixture()
        (root / gate.HELPER).chmod(0o4755)
        with self.assertRaisesRegex(AssertionError, 'helper mode'):
            gate.check_package(root)

    def test_packaged_helper_missing_permanent_drop_import(self):
        root = self.package_fixture()
        path = root / gate.HELPER
        path.write_bytes(path.read_bytes().replace(b'_setuid\0', b'_setuxd\0'))
        with self.assertRaisesRegex(AssertionError, 'helper privilege/path contract'):
            gate.check_package(root)

    def test_packaged_helper_wrong_filetype(self):
        root = self.package_fixture()
        path = root / gate.HELPER
        data = bytearray(path.read_bytes())
        struct.pack_into('<I', data, 512 + 12, 6)
        path.write_bytes(data)
        with self.assertRaisesRegex(AssertionError, 'MH_EXECUTE'):
            gate.check_package(root)

    def test_packaged_helper_root_path_mutation_import(self):
        root = self.package_fixture()
        path = root / gate.HELPER
        data = bytearray(path.read_bytes())
        data.extend(b'_chown\0')
        size = struct.unpack_from('>I', data, 40)[0]  # Second fat slice size.
        struct.pack_into('>I', data, 40, size + len(b'_chown\0'))
        path.write_bytes(data)
        with self.assertRaisesRegex(AssertionError, 'Forbidden helper root/path mutation'):
            gate.check_package(root)

    def test_packaged_helper_alias_path(self):
        root = self.package_fixture()
        shutil.copy2(root / gate.HELPER, root / 'usr/libexec/ExtraMemTrimPrepare')
        with self.assertRaisesRegex(AssertionError, 'Unexpected/missing MemTrim payload'):
            gate.check_package(root)

    def test_packaged_helper_extensionless_duplicate(self):
        root = self.package_fixture()
        shutil.copy2(root / gate.HELPER, root / 'usr/libexec/hidden-prepare-copy')
        with self.assertRaisesRegex(AssertionError, 'Duplicate original executable'):
            gate.check_package(root)

    def test_packaged_renamed_alias(self):
        root = self.package_fixture()
        self.alias({'detail': 'MTPreferencesController'})
        with self.assertRaisesRegex(AssertionError, 'alias forbidden'):
            gate.check_package(root)


def define(name, mutation):
    def test(self):
        self.reject(mutation)
    test.__name__ = 'test_' + name
    setattr(MemTrimGuards, test.__name__, test)

for i, name in enumerate(gate.ACTIVE):
    define('payload_byte_%02d' % i, lambda s, n=name: s.flip('layout/' + n))
    define('payload_mode_%02d' % i, lambda s, n=name: (s.root / 'layout' / n).chmod(0o600))
for name in gate.SCRIPTS:
    define(name + '_bytes', lambda s, n=name: s.flip('layout/DEBIAN/' + n))
    define(name + '_mode', lambda s, n=name: (s.root / 'layout/DEBIAN' / n).chmod(0o644))
for name in gate.SCRIPTS:
    define('archived_' + name + '_bytes', lambda s, n=name: s.flip('third_party/memtrim/original-files/' + n))
    define('archived_' + name + '_mode', lambda s, n=name: (s.root / 'third_party/memtrim/original-files' / n).chmod(0o644))
for name in gate.HELPER_SOURCES:
    define('helper_source_' + Path(name).name.replace('.', '_'), lambda s, n=name: s.flip(n))
for name, value in (
    ('bundle_alias', {'bundle': 'MemTrimPrefs'}),
    ('controller_alias', {'detail': 'MTPreferencesController'}),
    ('bundle_path_alias', {'bundle': '/Library/PreferenceBundles/MemTrimPrefs.bundle'}),
    ('case_alias', {'label': 'mEmTrIm'}),
    ('key_alias', {'MemTrimPrefs': 'controller'})):
    for fmt, suffix in ((plistlib.FMT_XML, 'xml'), (plistlib.FMT_BINARY, 'binary')):
        define(name + '_' + suffix, lambda s, v=value, f=fmt: s.alias(v, f))

def modify_default(s):
    def change(v):
        next(i for i in v['items'] if 'default' in i)['default'] = 'REGRESSION'
    s.mutate_plist('prefs/Resources/Root.plist', change)

def modified_binary_and_manifest(s):
    name = 'Library/MobileSubstrate/DynamicLibraries/MemTrimClient.dylib'
    s.flip('layout/' + name)
    def change(m):
        for group in ('files', 'original_donor_files'):
            next(r for r in m[group] if r['path'] == name)['sha256'] = gate.sha256(s.root / 'layout' / name)
    s.mutate_manifest(change)

def extra_binary(s):
    shutil.copy2(s.root / 'layout' / gate.PREFS, s.root / 'layout/Library/hidden-original')

def standalone(s):
    shutil.copy2(s.root / 'third_party/memtrim/original-files/MemTrim.plist', s.root / 'layout' / gate.ENTRY)

for name, mutate in {
    'missing_conflict': lambda s: s.text('control', ', com.crctdd.memtrim', ''),
    'missing_dependency': lambda s: s.text('control', ', preferenceloader', ''),
    'wrong_firmware': lambda s: s.text('control', '(<< 17.0)', '(<< 18.0)'),
    'wrong_version': lambda s: s.text('control', '0.5.13', '0.5.12'),
    'changed_defaults': modify_default,
    'manifest_cannot_authorize_bytes': modified_binary_and_manifest,
    'duplicate_executable_extensionless': extra_binary,
    'standalone_entry': standalone,
    'removed_action': lambda s: s.text('prefs/Resources/Root.plist', 'rtOpenMemTrim:', 'removed:'),
    'removed_source_bridge': lambda s: s.text('prefs/MemTrimBridge.m', 'rtOpenMemTrim:(PSSpecifier *)specifier {', 'removed:(PSSpecifier *)specifier {'),
    'source_bridge_wrong_base_class': lambda s: s.text('prefs/MemTrimBridge.m', 'isSubclassOfClass:PSViewController.class', 'isSubclassOfClass:PSListController.class'),
    'source_bridge_preference_write': lambda s: s.text('prefs/MemTrimBridge.m', '@end', 'void CFPreferencesSetAppValue(void);\n@end'),
    'build_source_addition': lambda s: s.text('Makefile', 'prefs/MemTrimBridge.m', 'prefs/MemTrimBridge.m src/Animation.x'),
    'changed_existing_network': lambda s: s.flip('src/Network.x'),
    'changed_existing_root_controller': lambda s: s.flip('prefs/RootController.m'),
    'changed_existing_fcu': lambda s: s.flip('layout/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib'),
    'missing_notice_credit': lambda s: s.text('third_party/memtrim/NOTICE', 'crctdd', 'other'),
    'mismatched_vendor_notice': lambda s: s.text('layout/Library/ccSystem/MemTrim/NOTICE', 'crctdd', 'other'),
    'changed_manifest_donor': lambda s: s.mutate_manifest(lambda m: m.update(donor_sha256='0' * 64)),
    'manifest_missing_original': lambda s: s.mutate_manifest(lambda m: m['original_donor_files'].pop()),
    'manifest_duplicate_active': lambda s: s.mutate_manifest(lambda m: m['files'].append(m['files'][0])),
    'manifest_script_mode': lambda s: s.mutate_manifest(lambda m: m['installer_scripts'][0].update(mode='0o644')),
    'manifest_original_owner': lambda s: s.mutate_manifest(lambda m: m['original_donor_files'][0].update(uid=0, gid=0)),
    'manifest_false_device_claim': lambda s: s.mutate_manifest(lambda m: m.update(device_tested=True)),
    'manifest_active_script_unreviewed': lambda s: s.mutate_manifest(lambda m: m['active_installer_scripts'][0].update(sha256=gate.SCRIPTS['postinst'][1])),
    'manifest_cannot_overwrite_original_script': lambda s: s.mutate_manifest(lambda m: m['installer_scripts'][0].update(sha256=gate.ACTIVE_SCRIPTS['postinst'][1])),
    'manifest_root_fallback': lambda s: s.mutate_manifest(lambda m: m['installer_hardening'].update(no_root_fallback=False)),
    'manifest_helper_after_bootout': lambda s: s.mutate_manifest(lambda m: m['installer_hardening'].update(helper_failure_before_service_bootout=False)),
    'manifest_final_owner': lambda s: s.mutate_manifest(lambda m: m.update(installed_payload_uid=501)),
    'rollback_unsafe_active_postinst': lambda s: shutil.copy2(s.root / 'third_party/memtrim/original-files/postinst', s.root / 'layout/DEBIAN/postinst'),
    'helper_build_unwired': lambda s: s.text('Makefile', 'RelaxTuneMemTrimPrepare_INSTALL_PATH = /usr/libexec', 'RelaxTuneMemTrimPrepare_INSTALL_PATH = /tmp'),
    'symlink_original': lambda s: ((s.root / 'layout' / gate.PREFS).unlink(), (s.root / 'layout' / gate.PREFS).symlink_to(s.root / 'third_party/memtrim/original-files/control')),
}.items():
    define(name, mutate)

if __name__ == '__main__':
    unittest.main(verbosity=2)
