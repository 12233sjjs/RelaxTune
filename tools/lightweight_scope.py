""".26 change limits and restoration of a disposable, SHA-pinned .24 history.
The archived .24 manifest is independent of this release. No Git history or
network is needed in CI. Never use the restored tree as a build input.
"""
from pathlib import Path
import hashlib, json, plistlib, re, shutil, stat

BASE = '386e803b915806da8085e232fdd06ac5e43ef5f6'
MANIFEST = 'bdff2214b9644517cfb454819ab172d3bf46bc627f916a0c8b9f4b3e090a9f13'
FIXTURE = 'tests/fixtures/retired_animation/'
ARCHIVED = ('Animation.x', 'AnimationSettings.h')
PINNED = {
    'src/Settings.h': 'e0f664535a770c6560ed8cc7e46872a1f5da7c97be8866187880ac41ff30302f',
    'src/Settings.m': 'f670a1b73c3e7e1980befb3ba802726a7181626dd18bcbf918903d2afd1f7430',
    'src/Tweak.x': 'f6129a5469e3debed7c925ae0512e516695ff97a84e3b8eb5b3170ff2cf29be0',
    'src/FakeClockUpCompatibility.x': '31df66885303e060b0b7aed352625c402ced19bcc2684d45bed17ceffc6d00b7',
    'control': 'd19f14b4678dd6b6952a4e796c2a625fa32eb9c08e738ef422ef93ebbbb3cdd9',
    'prefs/Resources/Root.plist': 'aae0fa60b09410f283fa5dc26bde9e6f3a70bd3bd5a544d72e88705b2d0a98b4',
    'third_party/fakeclockup/NOTICE': 'e171b2b14f5bd5a68dfd34068bf805a91d1848e3d8294ab891f6fb0be52d18e7',
    'layout/Library/ccSystem/FakeClockUp/NOTICE': '0df2c5995e87d422ee5c0445a650b15c914327c16c04cf31aeafebad6b4eadd4',
}
for folder in ('third_party/fakeclockup', 'layout/Library/ccSystem/FakeClockUp'):
    PINNED[folder+'/compatibility-source.json'] = '1d73034de43143e9e4bdbcf6a22d5d6249cf222ac79080fe013057e57a8c6fdc'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(root):
    root = Path(root)
    assert digest(root/'tests/audio_cleanup_baseline/BASELINE-MANIFEST.json') == MANIFEST
    assert digest(root/'tests/lightweight-baseline.json') == '0565b4b2b11380a280c9e2c378eb2b41a747550920532583058f0b4b104cb412'
    pins = json.loads((root/'tests/lightweight-baseline.json').read_text())
    assert pins['commit'] == BASE
    files = pins['runtime']
    actual = {p.relative_to(root).as_posix() for d in ('src', 'layout', 'prefs', 'third_party')
              for p in (root/d).rglob('*') if p.is_file() or p.is_symlink()}
    actual.update(p.name for p in root.glob('*.plist'))
    actual.update(('control', 'Makefile'))
    assert actual == set(files) - {'src/'+n for n in ARCHIVED}, actual ^ set(files)
    for path in actual:
        p = root/path
        assert not p.is_symlink() and p.is_file(), path
        assert stat.S_IMODE(p.stat().st_mode) == files[path]['mode'], path
        assert digest(p) == PINNED.get(path, files[path]['sha256']), 'Outside .26 scope: '+path
    for name in (*ARCHIVED, 'Settings.h', 'Settings.m'):
        assert digest(root/FIXTURE/name) == files['src/'+name]['sha256'], name
    assert (root/'control').read_text().count('Version: 0.5.26\n') == 1
    return True


def restore_history(root, dest, record):
    audit(root)
    # Restore only changed historical text. Every restored file (including
    # independent .25 audio fixtures) is checked against the original .24
    # manifest by audio_cleanup_scope.project_024 before any test runs.
    rows = {r['path']: r for r in record['files']}
    for name in ARCHIVED:
        shutil.copy2(root/FIXTURE/name, dest/'src'/name)
    for path, hunks in json.loads((root/'tests/lightweight-baseline.json').read_text())['reverse'].items():
        assert path in rows and path not in record['restored_paths']
        new = (root/path).read_text().splitlines(keepends=True)
        for start, stop, old in reversed(hunks):
            assert 0 <= start <= stop <= len(new)
            new[start:stop] = [old]
        restored = ''.join(new).encode()
        assert hashlib.sha256(restored).hexdigest() == rows[path]['sha256'], 'Historical input drift: '+path
        (dest/path).write_bytes(restored)
