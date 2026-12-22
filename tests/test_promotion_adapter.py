#!/usr/bin/env python3
"""Negative/static gate: current .22 excludes provider; .20 inputs stay frozen."""
import hashlib, json, pathlib, plistlib, sys
R=pathlib.Path(__file__).resolve().parents[1]
FIX=R/'tests/remove_high_refresh_baseline'
PROVIDER='RelaxTuneProMotion120.dylib'; FILTER='RelaxTuneProMotion120.plist'
def read(p): return json.loads(pathlib.Path(p).read_text())
def verify_package(package):
    package=pathlib.Path(package).resolve()
    assert not list(package.rglob(PROVIDER)) and not list(package.rglob(FILTER)), 'provider/filter remains somewhere in payload'
    libs=[p for p in (package/'Library',package/'var/jb/Library') if p.is_dir()]; assert len(libs)==1
    lib=libs[0]; names={p.name for p in lib.rglob('*') if p.is_file()}
    assert PROVIDER not in names and FILTER not in names
    dyn={p.name for p in (lib/'MobileSubstrate/DynamicLibraries').glob('*.dylib') if p.is_file()}
    assert dyn=={'RelaxTune.dylib','FakeClockUp.dylib'},dyn
    assert not (lib/'MobileSubstrate/DynamicLibraries/RelaxTuneNet.dylib').exists(), 'network module must be optional'
    binary=(lib/'MobileSubstrate/DynamicLibraries/RelaxTune.dylib').read_bytes()
    for token in (b'@loader_path/RelaxTuneProMotion120.dylib',b'RTRefreshRateDidChange',b'RTHighRefresh',b'HighRefresh'):
        assert token not in binary,('high-refresh runtime residue',token)
    root=plistlib.loads((lib/'PreferenceBundles/RelaxTunePrefs.bundle/Root.plist').read_bytes())
    assert not any(x.get('key')=='HighRefresh' or x.get('label')=='刷新率' for x in root['items'])
    fields={k:v.strip() for k,v in (line.split(':',1) for line in (package/'DEBIAN/control').read_text().splitlines() if ':' in line)}
    source_version = [l.split(':',1)[1].strip() for l in (R/'control').read_text().splitlines() if l.startswith('Version:')][0]
    assert fields['Version']==source_version and 'high refresh retained' not in fields['Description'].lower()
    conflicts={x.strip().split()[0] for x in fields['Conflicts'].split(',')}
    assert {'com.ichitaso.fakeclockup','jp.novi.fakeclockup','jp.novi.fakeclockup2'}<=conflicts
    assert not conflicts.intersection({'com.doimty.promotion','cn.zqbb.fix120hz','cn.zqbb.fix120hz15','com.zqbb.fix120hz','com.zqbb.dynamic120hz'})

manifest=read(FIX/'BASELINE-MANIFEST.json'); rows={x['path']:x for x in manifest['files']}
assert manifest['commit']=='5b7f7bedad28578b087c9088dfe6ec6cce409712'
for path in ('layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib','layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist'):
    fixture=FIX/'payload'/pathlib.Path(path).name
    assert fixture.is_file() and hashlib.sha256(fixture.read_bytes()).hexdigest()==rows[path]['sha256']
for path in ('third_party/fakeclockup/manifest.json','layout/Library/ccSystem/FakeClockUp/manifest.json'):
    old=(FIX/path).read_bytes(); new=(R/path).read_bytes()
    for token in (b'"src/Refresh.x"',b'"layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib"',b'"layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist"'):
        assert token in old and token not in new,(path,token)
assert not (R/'src/Refresh.x').exists()
for path in (R/'src/Settings.h',R/'src/Settings.m'):
    text=path.read_text(); assert 'RTHighRefresh' not in text and 'HighRefresh' not in text
assert 'RTRefreshRateDidChange' not in (R/'src/Tweak.x').read_text()
make=(R/'Makefile').read_text().split('RelaxTune_FILES =',1)[1].split('\n',1)[0]
assert 'src/Refresh.x' not in make and 'src/AdaptiveRefresh.x' not in make
assert hashlib.sha256((FIX/'src/Refresh.x').read_bytes()).hexdigest()==rows['src/Refresh.x']['sha256'], 'Pinned historical loader source unavailable'
assert plistlib.loads((R/'RelaxTune.plist').read_bytes())['Filter']['Bundles']==['com.apple.springboard','com.apple.springboard.SpringBoardOutofCallUI'], 'Desktop library must not be injected into applications'
assert plistlib.loads((R/'RelaxTuneNet.plist').read_bytes())['Filter']['Bundles']==['com.apple.UIKit'], 'Network library filter drift'
version = next(line.split(':', 1)[1].strip() for line in (R/'control').read_text().splitlines() if line.startswith('Version:'))
assert any(line == f'Version: {version}' for line in (R/'control').read_text().splitlines())
if len(sys.argv)>1: verify_package(sys.argv[1])
print('PASS: current source/package excludes 120Hz module; fixed .20 provider/filter remain test inputs only')
