"""Current runtime is separately pinned. Restore .26 only for historical checks."""
import json, hashlib, stat
from pathlib import Path
import lightweight_scope as prev


def baseline(root):
    path = root/'tests/deep_baseline/changes.json'
    assert prev.digest(path) == '0672f71a40e0cee3ef6a195a4540024ebffbc489559d55ed0f46f98e57f6abc7'
    data = json.loads(path.read_text())
    assert data['base'] == 'c2a967cbfa864b3489d5e55b06d73b6af704800a'
    return data


def old_bytes(root, name, data=None):
    digest, changes = (data or baseline(root))['patch'][name]
    lines = (root/name).read_text().splitlines(keepends=True)
    for i, j, old in reversed(changes):
        assert 0 <= i <= j <= len(lines)
        lines[i:j] = [old]
    raw = ''.join(lines).encode()
    assert hashlib.sha256(raw).hexdigest() == digest, 'Historical input drift: '+name
    return raw


def audit(root):
    root = Path(root)
    expected = baseline(root)['production']
    assert prev.digest(root/'tests/lightweight-baseline.json') == '0565b4b2b11380a280c9e2c378eb2b41a747550920532583058f0b4b104cb412'
    files = json.loads((root/'tests/lightweight-baseline.json').read_text())['runtime']
    actual = {p.relative_to(root).as_posix() for d in ('src', 'layout', 'prefs', 'third_party')
              for p in (root/d).rglob('*') if p.is_file() or p.is_symlink()}
    actual.update(p.name for p in root.glob('*.plist'))
    actual.update(('control','Makefile'))
    assert actual == set(files) - {'src/'+n for n in prev.ARCHIVED}
    for name in actual:
        p = root/name
        assert not p.is_symlink() and p.is_file()
        assert stat.S_IMODE(p.stat().st_mode) == files[name]['mode']
        digest = expected.get(name,prev.PINNED.get(name,files[name]['sha256']))
        assert prev.digest(p) == digest, 'Outside .28 scope: '+name
    for name in ('FakeClockUpCompatibility.x','Network.x'):
        assert (root/'tests/deep_baseline'/name).read_bytes() == old_bytes(root,'src/'+name)
    return True


def project(root, dest):
    assert root.resolve() != dest.resolve()
    audit(root)
    data = baseline(root)
    for name in data['patch']:
        (dest/name).write_bytes(old_bytes(root, name, data))
    prev.audit(dest)
