#!/usr/bin/env python3
""".38 desktop-fade removal and installed-payload checks."""
from pathlib import Path
import json, plistlib, re, sys
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R/'tools'))
import remove_desktop_fade_scope as gate

assert gate.audit(R)
retired = ('Animations', 'WakeAnimations', 'UnlockAnimations', 'AnimationAcceleration',
           'WakeAcceleration', 'UnlockAcceleration', 'AnimationFactor', 'HighRefresh', 'Audio')
loader = (R/'src/Settings.m').read_text()
header = (R/'src/Settings.h').read_text()
main = (R/'src/Tweak.x').read_text()
assert not any(('RT'+key) in loader+header+main or ('"'+key+'"') in loader for key in retired)
assert 'RTReadAcceleration' not in loader and 'RTInstallAnimationHooks' not in header
assert 'CFPreferencesSet' not in loader
assert main.count('RTLoadSettings(RTSpringBoard);') == 2
callback = main.split('static void RTSettingsChanged(',1)[1].split('\n}',1)[0]
assert callback.index('RTSettingsFlags(name)') < callback.index('atomic_fetch_or(&RTSettingsPending, flags)') < \
       callback.index('atomic_exchange(&RTSettingsReloadQueued, true)') < callback.index('RTQueueSettingsReload();')
queue = main.split('static void RTQueueSettingsReload(void) {', 1)[1].split('\n}', 1)[0]
assert queue.index('dispatch_async(') < queue.index('atomic_exchange(&RTSettingsPending, 0)') < \
       queue.index('RTApplySettingsFlags(pending)') < queue.index('atomic_store(&RTSettingsReloadQueued, false)') < \
       queue.index('RTSettingsPending) != 0') < queue.index('RTQueueSettingsReload();')
keys = re.findall(r'RTRead\(@"([a-zA-Z]+)"', loader)
assert sorted(keys) == sorted('Enabled Network TCPNoDelay BalancedPower ZombieReap'.split())
make = (R/'Makefile').read_text()
assert 'tests/' not in make and 'src/Animation.x' not in make
assert 'RelaxTune_FILES = src/Tweak.x src/Settings.m\n' in make
assert 'RelaxTuneNet_FILES = src/NetTweak.x src/NetSettings.m\n' in make
settings = plistlib.loads((R/'prefs/Resources/Root.plist').read_bytes())
fc, = [i for i in settings['items'] if i.get('label') == 'FakeClockUp 动画']
assert all(x in fc['footerText'] for x in ('0.65', '1.54', '不控制动画', '独立开关'))
assert '2.5' not in fc['footerText']
if len(sys.argv) == 2:
    pkg = Path(sys.argv[1]); lib, = [p for p in (pkg/'Library', pkg/'var/jb/Library') if p.is_dir()]
    expected_version = next(line.split(':', 1)[1].strip() for line in (R/'control').read_text().splitlines() if line.startswith('Version:'))
    assert any(line == f'Version: {expected_version}' for line in (pkg/'DEBIAN/control').read_text().splitlines())
    assert len([f for f in lib.rglob('*') if f.is_file()]) == 23
    installed = (lib/'PreferenceBundles/RelaxTunePrefs.bundle/Root.plist').read_bytes()
    assert plistlib.dumps(plistlib.loads(installed)) == plistlib.dumps(settings)
    dylibs = lib/'MobileSubstrate/DynamicLibraries'
    for name in ('RelaxTune.plist','FakeClockUp.plist'):
        assert plistlib.loads((dylibs/name).read_bytes()) == plistlib.loads((R/name).read_bytes())
    data = (dylibs/'RelaxTune.dylib').read_bytes()
    for key in retired:
        assert key.encode()+b'\0' not in data, key
    for key in keys:
        assert key.encode()+b'\0' in data, key
    for key in ('ReduceHomeScreenFade', 'AnimationExcludedApps', 'RTInstallVisualDimmingHooks'):
        assert key.encode()+b'\0' not in data, key
    for name in ('compatibility-source.json','NOTICE','manifest.json'):
        p = Path('ccSystem/FakeClockUp')/name
        assert (lib/p).read_bytes() == (R/'layout/Library'/p).read_bytes()
else:
    assert gate.audit(R)
print('PASS .34 production scope, removed state, defaults and controls; no device measurement')
