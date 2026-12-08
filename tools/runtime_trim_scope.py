#!/usr/bin/env python3
"""Exact fixed .19 -> .20 production transform, never learn candidate hashes."""
from pathlib import Path
import hashlib,json,shutil,tempfile
BASELINE='8e1c6f05d108497f946fa7aff0090c9fbc613116'
PINS={'FakeClockUpCompatibility.x':'141b431aedbbdae208a27a9c8b970eef90ac42bf7d50923646067df28311e212','VisualDimming.x':'2c40e362f44b34ebc537cbbab7407aa120a64d7afd8144e9a91430759fd17ac8','Settings.m':'dadbc803ff75d55abf7c12c4b7ac6ce60d6bf46fd60572db8d91b32b48440af2','Settings.h':'848a86e06d843716581aea92b5136ecb2d5fcc4107775d56fcc8a9b1dd88e330','Tweak.x':'f9e3ccbd29cba237ba518a2c3cd491155293225d8593812ba66cf350b1a1f274','Network.x':'e9dca6a0fea671024c141e9ac77d5ff6142cb7ae5dbfc3f06a851476e6761925','Refresh.x':'56f851a451b24ca68772561cdf5410fca5b2803a8f2c9815cc1c3f05e466cb24'}
FCU_GATE='''        // Ordinary apps/extensions are native in both modes: do not install
        // hooks or subscribe/read settings for a process that cannot use FCU.
        if (!isSpringBoard) return;
'''
NETWORK_CTOR='''%ctor {
    @autoreleasepool {
        NSBundle *bundle = NSBundle.mainBundle;
        if (!RTShouldLoadAppHooks() ||
            [bundle.bundleIdentifier isEqualToString:@"com.apple.springboard"]) return;
        RTLoadSettings();
        RTInstallSocketHookIfNeeded();
    }
}
'''
NETWORK_OWNER='''// Tweak.x loads current settings and then calls this installer at startup.
// Keep one owner for startup and settings notifications: no redundant network
// constructor/preference read, no cached settings and no additional observer.
'''
OLD_VISUAL='''void RTInstallVisualDimmingHooks(BOOL springboard) {
    if (!springboard) return;
    Class scale = NSClassFromString(@"SBScaleIconZoomAnimator");
    Class crossfade = NSClassFromString(@"SBCrossfadeIconZoomAnimator");
    if (RTVisualCanHook(scale)) {
        %init(RTScaleHomeScreenFadeHooks);
    }
    if (RTVisualCanHook(crossfade)) {
        %init(RTCrossfadeHomeScreenFadeHooks);
    }
}
'''
NEW_VISUAL='''void RTInstallVisualDimmingHooks(BOOL springboard) {
    if (!springboard) return;
    if (!atomic_load(&RTEnabled) || !atomic_load(&RTReduceHomeScreenFade)) return;
    // Process-lifetime hooks; live guards below the replacements handle disable.
    // A missing class/signature must not consume that class's installation chance.
    static atomic_bool scaleInstalled = false;
    static atomic_bool crossfadeInstalled = false;
    if (!atomic_load(&scaleInstalled)) {
        Class scale = NSClassFromString(@"SBScaleIconZoomAnimator");
        bool expected = false;
        if (RTVisualCanHook(scale) &&
            atomic_compare_exchange_strong(&scaleInstalled, &expected, true)) {
            %init(RTScaleHomeScreenFadeHooks);
        }
    }
    if (!atomic_load(&crossfadeInstalled)) {
        Class crossfade = NSClassFromString(@"SBCrossfadeIconZoomAnimator");
        bool expected = false;
        if (RTVisualCanHook(crossfade) &&
            atomic_compare_exchange_strong(&crossfadeInstalled, &expected, true)) {
            %init(RTCrossfadeHomeScreenFadeHooks);
        }
    }
}
'''
def once(text,old,new):
 assert text.count(old)==1,('Missing/duplicate exact transform anchor',old)
 return text.replace(old,new,1)
def transform(name,data):
 assert hashlib.sha256(data).hexdigest()==PINS[name],'Fixed .19 baseline drift: '+name
 text=data.decode()
 if name=='FakeClockUpCompatibility.x':
  text=once(text,'        // App timing is native in both manual modes.',FCU_GATE+'        // App timing is native in both manual modes.')
 elif name=='VisualDimming.x':text=once(text,OLD_VISUAL,NEW_VISUAL)
 elif name=='Network.x':text=once(text,NETWORK_CTOR,NETWORK_OWNER)
 elif name=='Tweak.x':text=once(text,'        if (RTSpringBoard) RTRefreshRateDidChange();','        if (RTSpringBoard) RTInstallVisualDimmingHooks(YES);\n        if (RTSpringBoard) RTRefreshRateDidChange();')
 return text.encode()
def audited_original(root,path):
 root=Path(root);name=Path(path).name
 assert path=='src/'+name and name in PINS
 baseline=(root/'tests/runtime_trim_baseline'/name).read_bytes()
 actual=(root/path).read_bytes()
 # .24's one authorized, reversible runtime multiplier insertion is projected
 # away before the frozen .20 audit. No fuzzy/semantic normalization.
 if name=='FakeClockUpCompatibility.x':
  addition=b'        durationMulti = RTFCUTransitionMultiplier(durationMulti);\n'
  if actual.count(addition)==1: actual=actual.replace(addition,b'',1)
 if name=='FakeClockUpCompatibility.x':
  fixed=(root/'tests/fcu_transition_baseline_023.x').read_bytes()
  projected=fixed.replace(b'#import \"BalancedPowerPolicy.h\"\n',b'#import \"BalancedPowerPolicy.h\"\n#import \"FCUTransitionPolicy.h\"\n',1).replace(b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n',b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n    durationMulti = RTFCUTransitionMultiplier(durationMulti);\n',1)
  assert actual==projected,'Outside exact .20 runtime-trim transform: '+path
  return fixed
 assert actual==transform(name,baseline),'Outside exact .20 runtime-trim transform: '+path
 return baseline
def audit(root):
 for name in PINS:audited_original(root,'src/'+name)

def controls(root):
 changes=[('FakeClockUpCompatibility.x',b'        if (!isSpringBoard) return;',b'        if (NO) return;'),('VisualDimming.x',b'!atomic_load(&RTReduceHomeScreenFade)) return;',b'false) return;'),('VisualDimming.x',b'atomic_compare_exchange_strong(&scaleInstalled, &expected, true)',b'true'),('Tweak.x',b'if (RTSpringBoard) RTInstallVisualDimmingHooks(YES);',b'(void)0;'),('Network.x',b'if (!RTShouldLoadAppHooks() ||',b'if (false ||'),('Settings.m',b'atomic_bool RTHighRefresh = true;',b'atomic_bool RTHighRefresh = false;'),('Refresh.x',b'RTLoadSettings();',b'(void)0;')]
 for name,old,new in changes:
  with tempfile.TemporaryDirectory(prefix='runtime-trim-gate-') as td:
   t=Path(td);shutil.copytree(Path(root)/'tests/runtime_trim_baseline',t/'tests/runtime_trim_baseline');(t/'tests').mkdir(exist_ok=True);shutil.copy2(Path(root)/'tests/fcu_transition_baseline_023.x',t/'tests/fcu_transition_baseline_023.x');(t/'src').mkdir()
   for n in PINS:shutil.copy2(Path(root)/'src'/n,t/'src'/n)
   f=t/'src'/name;b=f.read_bytes();assert b.count(old)==1;f.write_bytes(b.replace(old,new,1))
   try:audit(t)
   except AssertionError as e:assert str(e)=='Outside exact .20 runtime-trim transform: src/'+name
   else:raise AssertionError('Gate accepted mutant '+name)
 return len(changes)
if __name__=='__main__':
 root=Path(__file__).resolve().parents[1];audit(root)
 print('PASS fixed .19 -> .20 exact production scope;',controls(root),'actual isolated rejection controls (not native)')
