"""Source/metadata guardrails only; not a UIKit/SpringBoard behavior test."""
from pathlib import Path
import plistlib
import re

root = Path(__file__).resolve().parents[1]
source = (root / 'src/VisualDimming.x').read_text()
settings = (root / 'src/Settings.m').read_text()
namespace = (root / 'tests/visual_dimming_fixture_namespace.h').read_text()
fixture = (root / 'tests/test_visual_dimming.m').read_text()
makefile = (root / 'Makefile').read_text()
items = plistlib.loads((root / 'prefs/Resources/Root.plist').read_bytes())['items']
option = [x for x in items if x.get('key') == 'ReduceHomeScreenFade']
assert len(option) == 1 and option[0]['default'] is False
assert option[0]['defaults'] == 'com.12233sjjs.relaxtune'
assert '实验' in option[0]['label']
assert 'atomic_bool RTReduceHomeScreenFade = false;' in settings
assert 'RTRead(@"ReduceHomeScreenFade", NO)' in settings
assert re.findall(r'%hook\s+(\w+)', source) == [
    'SBScaleIconZoomAnimator', 'SBCrossfadeIconZoomAnimator']
assert re.findall(r'^- \([^\n]+', source, flags=re.M) == [
    '- (BOOL)fadesHomeScreen {', '- (BOOL)fadesHomeScreen {']
assert source.count('BOOL original = %orig;') == 2
assert source.count('@selector(fadesHomeScreen)') == 2
assert '@selector(isUIUnlocking)' in source
assert 'RTVisualBoolSignature([animator methodSignatureForSelector:' in source
assert 'RTVisualObjectSignature([animator methodSignatureForSelector:target])' in source
assert 'RTVisualBoolSignature([cls instanceMethodSignatureForSelector:' in source
assert 'NSSelectorFromString' not in source
assert 'const SEL lockSelectors[]' in source
assert 'for (NSString *name in @[' not in source
import sys
sys.path.insert(0, str(root / 'tools'))
from visual_dimming_scope import audited_original
audited_original(root)
assert 'if (!springboard) return;' in source
assert source.index('if (!springboard) return;') < source.index('%init(')
for required in ('RTEnabled', 'RTReduceHomeScreenFade', 'RTAnimationExcluded', 'RTIsTargetExcluded(identifier)', '@selector(applicationBundleID)',
                 'UIAccessibilityIsReduceMotionEnabled', 'object_getClass(animator)',
                 '@"SBApplicationIcon"', 'isKindOfClass:appIconClass',
                 'RTVisualDeviceUnlocked()',
                 'if (!RTVisualBoolSignature(signature)) return NO;',
                 'RTVisualBoolSignature', 'RTVisualObjectSignature', '@catch'):
    assert required in source, required
for forbidden in ('setAlpha:', 'setOpacity:', 'setHidden:', 'setValue:',
                  '_applyIconGridFadeFraction:', 'setBacklight', 'setBrightness:',
                  'setCrossfadeWithZoom:', 'RTAnimationFactor', '%ctor'):
    assert forbidden not in source, forbidden
assert 'src/VisualDimming.x' in makefile
assert 'RTInstallVisualDimmingHooks(RTSpringBoard);' in (root / 'src/Tweak.x').read_text()
# Every non-prefixed fake private runtime class in the fixture is an alias.
classes = re.findall(r'@interface\s+([A-Za-z_]\w*)', fixture)
for name in classes:
    if not name.startswith('RTVisualFixture_'):
        assert f'#define {name} RTVisualFixture_{name}' in namespace, name
for name in ('SBScaleIconZoomAnimator', 'SBCrossfadeIconZoomAnimator',
             'SBApplicationIcon', 'SBLockScreenManager'):
    assert f'RT_VISUAL_MAP_CLASS({name})' in namespace
for mode in ('--bad-fade-abi', '--bad-target-abi', '--missing-manager',
             '--bad-lock-abi', '--missing-app-class', '--app-process',
             '--subclass-abi-drift', '--inherited-crossfade', '--partial-lock-state'):
    assert mode in fixture
print('PASS: experimental desktop fade source/metadata guardrails (not device/runtime proof)')
