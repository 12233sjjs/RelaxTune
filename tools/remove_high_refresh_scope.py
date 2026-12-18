#!/usr/bin/env python3
"""Exact .20 -> .22 full provider removal; never learn output hashes from candidate."""
import hashlib,json,shutil,tempfile,stat
from pathlib import Path
BASE='5b7f7bedad28578b087c9088dfe6ec6cce409712'
MANIFEST='tests/remove_high_refresh_baseline/BASELINE-MANIFEST.json'
BASELINE_MANIFEST_SHA256='27f4654d6fab7011f80524d65b221f1a7ed94134acb0fa51a9a3fa6169c18baa'
FIXTURE_PATHS={
 'Makefile':'Makefile','RelaxTune.plist':'RelaxTune.plist','control':'control',
 'layout/Library/ccSystem/FakeClockUp/manifest.json':'layout/Library/ccSystem/FakeClockUp/manifest.json',
 'layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib':'payload/RelaxTuneProMotion120.dylib',
 'layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist':'payload/RelaxTuneProMotion120.plist',
 'prefs/Resources/Root.plist':'prefs/Resources/Root.plist',
 'src/BalancedPowerPolicy.h':'src/BalancedPowerPolicy.h','src/Refresh.x':'src/Refresh.x',
 'src/Settings.h':'src/Settings.h','src/Settings.m':'src/Settings.m','src/Tweak.x':'src/Tweak.x',
 'third_party/fakeclockup/manifest.json':'third_party/fakeclockup/manifest.json'}
BASELINE_FIXTURES=set(FIXTURE_PATHS.values()) | {'BASELINE-MANIFEST.json'}
REMOVED=['src/Refresh.x','layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib','layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist']
EXISTING=['Makefile','control','src/Settings.h','src/Settings.m','src/Tweak.x','prefs/Resources/Root.plist','third_party/fakeclockup/manifest.json','layout/Library/ccSystem/FakeClockUp/manifest.json']
ALLOWED_AUX={'build.yml','README.md','RELEASE_NOTES.md','docs/REMOVE-120HZ.md','docs/POWER-MODES.md','docs/FCU-LOW-OVERHEAD.md','docs/BALANCED-POWER.md','third_party/fakeclockup/README.md','layout/Library/ccSystem/FakeClockUp/NOTICE','.github/workflows/build.yml','tests/test_fakeclockup_integration.py','tests/test_fakeclockup_guards.py','tests/test_preferences.py','tests/test_promotion_adapter.py','tests/test_scroll_package.py','tests/test_balanced_power.py','tests/test_balanced_power.m','tests/test_balanced_timer.m','tests/lazy_network_stubs/namespace.h','tests/test_lazy_network.py','tests/test_lazy_network.m','tests/test_app_policy.m','tests/test_startup_reads.py','tests/test_startup_reads.m','tests/test_fcu_process_lifecycle.py','tests/test_fcu_overhead.py','src/FCUTransitionPolicy.h','tests/fcu_transition_baseline_023.x','tests/fcu_notice_baseline_023.txt','tests/fcu_package_notice_baseline_023.txt','tools/runtime_trim_scope.py'}
ALLOWED_ADDS={'tools/run_remove_legacy_scopes.py','docs/REMOVE-120HZ.md','tools/remove_high_refresh_scope.py','tests/test_remove_high_refresh.py','tests/test_remove_high_refresh.m','tests/remove_high_refresh_baseline/BASELINE-MANIFEST.json','src/FCUTransitionPolicy.h','docs/ANIMATION-TRANSITION.md','tests/fcu_notice_baseline_023.txt','tests/fcu_package_notice_baseline_023.txt','tests/test_scroll_compatibility.baseline.py','tests/fcu_transition_baseline_023.x','tests/test_fcu_transition_policy.py'}
# The baseline folder also holds pinned contents, but only listed binaries/docs count as additions.
BASE_SHA={
'Makefile':'a629a1578f623dff8df1f3accc615386e9f989c993a2049e1e62b7bbdf79a32b',
'control':'d5fb968021841bf42769ce7b29f26b2e0a4042a9c5152a6064624cd602c9f247',
'src/Settings.h':'848a86e06d843716581aea92b5136ecb2d5fcc4107775d56fcc8a9b1dd88e330',
'src/Settings.m':'dadbc803ff75d55abf7c12c4b7ac6ce60d6bf46fd60572db8d91b32b48440af2',
'src/Tweak.x':'930b0d5518957b6ad3d6ebdffb46b810bd9bb1b0cd3bc459af5959914f7cc497',
'prefs/Resources/Root.plist':'b55b445a50a97e48c08e20a6cd848c16a8d4659abe19be8554fa3f918db4ef52',
'third_party/fakeclockup/manifest.json':'3c92019c5a36105e1fea35698b29c0bb369a6b55bdf3b66853829757cb74d66b',
'layout/Library/ccSystem/FakeClockUp/manifest.json':'3c92019c5a36105e1fea35698b29c0bb369a6b55bdf3b66853829757cb74d66b'}
PROV=b'Version: 0.5.20\n';NEWPROV=b'Version: 0.5.23\n'
OLD_DESC=b'Description: TEST: Manual normal/power-saving modes independent of system Low Power Mode. Forced high refresh retained; no MemTrim; device energy validation required.'
NEW_DESC=b'Description: TEST: Embedded 120 Hz provider removed; display refresh remains controlled by iOS or other installed modules. No MemTrim; device validation required.'
OLD_CONFLICT=b'Conflicts: com.doimty.promotion, cn.zqbb.fix120hz, cn.zqbb.fix120hz15, com.zqbb.fix120hz, com.zqbb.dynamic120hz, com.ichitaso.fakeclockup, jp.novi.fakeclockup, jp.novi.fakeclockup2'
NEW_CONFLICT=b'Conflicts: com.ichitaso.fakeclockup, jp.novi.fakeclockup, jp.novi.fakeclockup2'
OLD_MAKE='''# The imported provider is the supplied arm64e RootHide binary, not a rebuilt
# rootless module. Do not silently package it as a standard rootless build.
ifneq ($(THEOS_PACKAGE_SCHEME),roothide)
$(error This ProMotion120 integration requires THEOS_PACKAGE_SCHEME=roothide)
endif
'''
NEW_MAKE='''# This is a RootHide-only package because the build links libroothide; the
# provider binary is retained only in history/test fixtures, not production.
ifneq ($(THEOS_PACKAGE_SCHEME),roothide)
$(error This RelaxTune package requires THEOS_PACKAGE_SCHEME=roothide)
endif
'''
OLD_ROOT='''    <dict><key>cell</key><string>PSGroupCell</string><key>label</key><string>刷新率</string>
        <key>footerText</key><string>120Hz仍使用ProMotion 1.0.15-1原始模块；更改功能开关或120Hz开关后，须重载SpringBoard并重开App。</string></dict>
    <dict><key>cell</key><string>PSSwitchCell</string><key>label</key><string>ProMotion 120Hz（重启生效）</string>
        <key>defaults</key><string>com.12233sjjs.relaxtune</string>
        <key>key</key><string>HighRefresh</string><key>default</key><true/></dict>
'''
OLD_MODE_FOOTER='''<key>footerText</key><string>手动选择，不需要开启系统低电量模式，也不随它自动切换。正常模式：应用内原速，保留桌面动画加速；省电模式：桌面也恢复原速，暂停可选的五秒僵尸回收轮询，原设置值保留。两档保留高刷控制与滚动保护；严重发热时暂停桌面调速，不关闭系统温控。未保存选择时默认正常；旧平衡省电的开启/关闭值分别对应省电/正常。选择后对新动画生效，不追改正在播放的动画。省电效果未做真机测量。</string>'''
NEW_MODE_FOOTER='''<key>footerText</key><string>手动选择，不需要开启系统低电量模式，也不随它自动切换。正常模式：应用内原速，保留桌面动画加速；省电模式：桌面也恢复原速，暂停可选的五秒僵尸回收轮询，原设置值保留。保留滚动保护；严重发热时暂停桌面调速，不关闭系统温控。本版本不内置120Hz模块，刷新率由iOS和设备硬件自行控制。未保存选择时默认正常；旧平衡省电的开启/关闭值分别对应省电/正常。选择后对新动画生效，不追改正在播放的动画。省电效果未做真机测量。</string>'''

def sha(b):return hashlib.sha256(b).hexdigest()
def verify_baseline(root):
 root=Path(root);p=root/MANIFEST;raw=p.read_bytes()
 assert sha(raw)==BASELINE_MANIFEST_SHA256,'Frozen .20 manifest was altered'
 record=json.loads(raw);assert record.get('commit')==BASE and len(record.get('files',[]))==173,'Unexpected .20 baseline inventory'
 rows={x['path']:x for x in record['files']};assert len(rows)==173,'Duplicate baseline path'
 assert set(FIXTURE_PATHS)<=rows.keys(),'Pinned fixture source absent from .20 inventory'
 actual={x.relative_to(root/'tests/remove_high_refresh_baseline').as_posix() for x in (root/'tests/remove_high_refresh_baseline').rglob('*') if x.is_file()}
 assert actual==BASELINE_FIXTURES,('Unexpected or missing frozen fixture',actual^BASELINE_FIXTURES)
 for baseline_path,fixture in FIXTURE_PATHS.items():
  item=rows[baseline_path];f=root/'tests/remove_high_refresh_baseline'/fixture
  assert sha(f.read_bytes())==item['sha256'],'Frozen source fixture hash mismatch: '+baseline_path
  assert stat.S_IMODE(f.stat().st_mode)==int(item['mode'][-3:],8),'Frozen fixture mode mismatch: '+baseline_path
 return record
def rep(raw,old,new,label):
 assert raw.count(old)==1,(label,'anchor count',raw.count(old));return raw.replace(old,new,1)
def expected(path,raw,root=None):
 base=Path(root or Path(__file__).resolve().parents[1])/MANIFEST
 rec=json.loads(base.read_text());row=next((x for x in rec['files'] if x['path']==path),None)
 assert row and sha(raw)==row['sha256'],'Fixed .20 input mismatch: '+path
 if path in ('third_party/fakeclockup/manifest.json','layout/Library/ccSystem/FakeClockUp/manifest.json'):
  assert sha(raw)==BASE_SHA[path],'Pinned .20 provenance manifest mismatch: '+path
  s=raw
  for line in (
   b'    "src/Refresh.x": "56f851a451b24ca68772561cdf5410fca5b2803a8f2c9815cc1c3f05e466cb24",\n',
   b'    "layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib": "6bbf167b03ff3f89643475bb44449ac03b5a8a6498dba852cf7aa04914d1be07",\n',
   b'    "layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist": "73d6d16c4dfeca984eea330f6e9408fd8b4ced6dfa45cf779f8590ceee0718ed",\n'):
   s=rep(s.encode() if isinstance(s,str) else s,line,b'',path)
  return s
 if path=='Makefile':
  s=raw.decode();s=rep(s,OLD_MAKE,NEW_MAKE,path);s=rep(s,'src/Tweak.x src/VisualDimming.x src/Refresh.x src/Network.x src/Settings.m','src/Tweak.x src/VisualDimming.x src/Network.x src/Settings.m',path);return s.encode()
 if path=='control':
  s=rep(rep(rep(raw,PROV,NEWPROV,path),OLD_DESC,NEW_DESC,path),OLD_CONFLICT,NEW_CONFLICT,path)
  if root is not None:
   actual=(Path(root)/'control').read_bytes()
   candidate=s.replace(b'Version: 0.5.23\n',b'Version: 0.5.24\n',1)
   if actual==candidate: return candidate
  return s
 if path=='src/Settings.h':return rep(rep(raw,b'extern atomic_bool RTHighRefresh;\n',b'',path),b'void RTRefreshRateDidChange(void);\n',b'',path)
 if path=='src/Settings.m':return rep(rep(raw,b'atomic_bool RTHighRefresh = true;\n',b'',path),b'    atomic_store(&RTHighRefresh, RTRead(@"HighRefresh", YES));\n',b'',path)
 if path=='src/Tweak.x':return rep(raw,b'        if (RTSpringBoard) RTRefreshRateDidChange();\n',b'',path)
 if path=='prefs/Resources/Root.plist':
  s=rep(raw,OLD_ROOT.encode(),b'',path)
  s=rep(s,'运行模式（保留高刷）'.encode(),'运行模式'.encode(),path)
  s=rep(s,OLD_MODE_FOOTER.encode(),NEW_MODE_FOOTER.encode(),path)
  return s
 raise AssertionError('No source transform for '+path)
def audit(root):
 root=Path(root)
 if (root/'tests/audio_cleanup_baseline/BASELINE-MANIFEST.json').is_file() and any(f'Version: 0.5.{v}\n' in (root/'control').read_text() for v in (25,26,27,28,29,30,31,32,33,34,36,37)):
  import audio_cleanup_scope as audio
  audio.audit(root)
  with tempfile.TemporaryDirectory(prefix='audio-exact-024-') as tmp:
   return audit(audio.project_024(root,Path(tmp)/'repo'))
 root=Path(root);record=verify_baseline(root);files={x['path']:x for x in record['files']}
 # .24 notice projection is a single pinned banner over immutable .23 notices.
 package_notice=(root/'tests/fcu_package_notice_baseline_023.txt').read_bytes()
 assert sha(package_notice)=='9e3ce16728c309c0685056aae0e327cecc6058efa1b3fc8581eef98b55618e2b'
 package_banner="""0.5.24 TEST additional modification notice (2026-12-08):
The active FCU runtime keeps the validated, persisted user multiplier intact but
applies a runtime floor of 0.65 to reduce the strongest animation speed-up. It
never rewrites the preference or retimes animations already in flight. The
setting UI continues to display the saved choice; values below 0.65 are softened
at runtime. SpringBoard-only scope, app-native policy, scroll exemptions,
repeat-duration restoration and immediate serious/critical thermal gates remain.
This reduces speed contrast; it is not frame-by-frame easing or device validation.
See docs/ANIMATION-TRANSITION.md.

""".encode()
 assert (root/'third_party/fakeclockup/NOTICE').read_bytes()==package_banner+package_notice, 'Third-party notice must be exact .23 text plus .24 banner'
 assert sha((root/'layout/Library/ccSystem/FakeClockUp/NOTICE').read_bytes())=='56f8d239ccced241c7ef8f7b0096a88708cf5a2b447215730348a43c597099b9', 'Package integration notice is not the exact .24 text'
 # Exact .24 projection: fixed .23 FCU source plus one helper call only.
 fcu=(root/'src/FakeClockUpCompatibility.x').read_bytes(); base=(root/'tests/fcu_transition_baseline_023.x').read_bytes()
 notice_base=(root/'tests/fcu_notice_baseline_023.txt').read_bytes(); assert sha(notice_base)=='5559a95623046e2375c78bf6073065f62024338ef180d1a6e21ab79587bece47'; notice=(root/'layout/Library/PreferenceBundles/FakeClockUp.bundle/RelaxTune-Chinese-NOTICE.txt').read_bytes()
 banner="""0.5.24 TEST 本地倍率软化提示 (2026-12-08):
Runtime only: saved duration multipliers below 0.65 are applied as 0.65, limiting
the strongest acceleration to about 1.54x. The saved preference and settings UI
value are not rewritten; the displayed value may therefore be faster than the
actual runtime. Values >=0.65 remain unchanged. This reduces speed contrast but
does not gradually retime animations already in flight. Severe/critical thermal
protection still immediately restores native timing. No device validation claim.
0.5.24 TEST：保存的加速值若小于 0.65，运行时会按 0.65 软化（最快约 1.54 倍）；偏好值和设置界面显示不变，当前实际速度可能比显示更温和。已开始的动画不作渐变修改，严重/临界温控仍立即恢复原速。

""".encode()
 assert notice==banner+notice_base, 'Preference notice must be exact fixed .23 text plus .24 banner'
 addition=b'    durationMulti = RTFCUTransitionMultiplier(durationMulti);\n'
 projected=base.replace(b'#import \"BalancedPowerPolicy.h\"\n', b'#import \"BalancedPowerPolicy.h\"\n#import \"FCUTransitionPolicy.h\"\n', 1).replace(b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n', b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n'+addition, 1)
 assert fcu==projected, 'FCU .24 source is not exact .23 + helper include/call'
 changed=[];removed=[];added=[];aux_changed=[]
 for p,row in files.items():
  f=root/p;mode=int(row['mode'][-3:],8)
  if p in ('third_party/fakeclockup/NOTICE','layout/Library/ccSystem/FakeClockUp/NOTICE'):
   assert stat.S_IMODE(f.stat().st_mode)==mode,'Package notice mode changed'
   continue
  if p=='src/FakeClockUpCompatibility.x':
   assert stat.S_IMODE(f.stat().st_mode)==mode,'FCU source mode changed'
   continue
  if p=='layout/Library/PreferenceBundles/FakeClockUp.bundle/RelaxTune-Chinese-NOTICE.txt':
   assert stat.S_IMODE(f.stat().st_mode)==mode,'Preference notice mode changed'
   continue
  if p in ('layout/Library/ccSystem/FakeClockUp/compatibility-source.json','third_party/fakeclockup/compatibility-source.json'):
   import json
   data=json.loads(f.read_text())
   assert data.get('version')=='0.5.24' and data.get('sources',{}).get('src/FakeClockUpCompatibility.x')==sha((root/'src/FakeClockUpCompatibility.x').read_bytes()) and data.get('sources',{}).get('src/FCUTransitionPolicy.h')==sha((root/'src/FCUTransitionPolicy.h').read_bytes()), 'Compatibility metadata must exactly identify .24 FCU sources'
   assert stat.S_IMODE(f.stat().st_mode)==mode,'Compatibility metadata mode changed'
   continue
  if p in REMOVED:
   assert not f.exists() and not f.is_symlink(),'High-refresh module still present: '+p;removed.append(p);continue
  if p in EXISTING:
   actual=f.read_bytes();want=expected(p,(root/'tests/remove_high_refresh_baseline'/p).read_bytes(),root);assert actual==want,'Unauthorized removal transform: '+p
   assert stat.S_IMODE(f.stat().st_mode)==mode,'File mode changed: '+p;changed.append(p);continue
  elif p in ALLOWED_AUX:
   assert f.is_file() and not f.is_symlink(),('Missing allowed auxiliary file',p)
   assert stat.S_IMODE(f.stat().st_mode)==mode,'Auxiliary mode changed: '+p;aux_changed.append(p)
  elif p=='tests/test_scroll_compatibility.py':
   baseline=(root/'tests/test_scroll_compatibility.baseline.py').read_bytes()
   assert sha(baseline)==row['sha256'],'Pinned scroll fixture source hash mismatch'
   old=b'    (src / "FakeClockUpScrollPolicy.h").write_text(policy)\n    (src / "BalancedPowerPolicy.h").write_text(\n'
   new=b'    (src / "FakeClockUpScrollPolicy.h").write_text(policy)\n    if not baseline and \'#import "FCUTransitionPolicy.h"\' in source:\n        transition_policy = ROOT / "src/FCUTransitionPolicy.h"\n        require(transition_policy.is_file(), "missing actual FCUTransitionPolicy.h")\n        shutil.copyfile(transition_policy, src / "FCUTransitionPolicy.h")\n        require((src / "FCUTransitionPolicy.h").read_bytes() == transition_policy.read_bytes(),\n                name + ": FCUTransitionPolicy.h copy mismatch")\n    (src / "BalancedPowerPolicy.h").write_text(\n'
   assert baseline.count(old)==1,'Pinned scroll fixture insertion anchor mismatch'
   projected_bytes=baseline.replace(old,new,1)
   assert f.is_file() and f.read_bytes()==projected_bytes,'Unexpected scroll fixture change outside exact transition-header copy'
   assert stat.S_IMODE(f.stat().st_mode)==mode,'File mode changed: '+p
  else:
   assert f.is_file() and sha(f.read_bytes())==row['sha256'],'Unexpected change: '+p
   assert stat.S_IMODE(f.stat().st_mode)==mode,'File mode changed: '+p
 names={p.relative_to(root).as_posix() for p in root.rglob('*') if (p.is_file() or p.is_symlink()) and not any(x in {'.git','work','validation','__pycache__','.theos','.pytest_cache','packages'} for x in p.relative_to(root).parts) and p.suffix!='.pyc'}
 base=set(files);added=sorted(names-base);assert all(x in ALLOWED_ADDS or x.startswith('tests/remove_high_refresh_baseline/') for x in added),added
 assert 'HighRefresh' not in (root/'src/Settings.h').read_text()+'\n'+(root/'src/Settings.m').read_text()
 assert 'RTRefreshRateDidChange' not in '\n'.join((root/'src'/n).read_text() for n in ['Tweak.x','Settings.h','Settings.m'])
 assert not list((root/'layout/Library/MobileSubstrate/DynamicLibraries').glob('RelaxTuneProMotion120*'))
 assert ('Version: 0.5.23\n' in (root/'control').read_text() or ((root/'control').read_text().count('Version: 0.5.24\n')==1 and (root/'control').read_text().replace('Version: 0.5.24\n','Version: 0.5.23\n',1).count('Version: 0.5.23\n')==1))
 for n in files:
  if n in REMOVED or n=='layout/Library/ccSystem/FakeClockUp/NOTICE' or not (n.startswith(('src/','prefs/','layout/')) or n in ('Makefile','control')): continue
  f=root/n
  if f.is_file():
   data=f.read_bytes()
   assert not any(token in data for token in (b'RelaxTuneProMotion120',b'RTRefreshRateDidChange',b'RTHighRefresh')),'High-refresh module or loader remains in current production file: '+n
 return {'status':'PASS_EXACT_HIGH_REFRESH_REMOVAL','base':BASE,'baseline_manifest_sha256':BASELINE_MANIFEST_SHA256,'changed':changed,'auxiliary_changes':aux_changed,'removed':removed,'added':added,'saved_preference_key':'HighRefresh is not read/written/migrated; existing value stays dormant','device_tested':False}
def project_020(root,dest):
 root=Path(root)
 if (root/'tests/audio_cleanup_baseline/BASELINE-MANIFEST.json').is_file() and any(f'Version: 0.5.{v}\n' in (root/'control').read_text() for v in (25,26,27,28,29,30,31,32,33,34,36,37)):
  import audio_cleanup_scope as audio
  with tempfile.TemporaryDirectory(prefix='audio-exact-020-') as tmp:
   return project_020(audio.project_024(root,Path(tmp)/'repo'),dest)
 root=Path(root);dest=Path(dest);record=verify_baseline(root);rows={x['path']:x for x in record['files']}
 shutil_ignore=lambda d,n:[x for x in n if x in {'.git','.theos','work','validation','__pycache__'}]
 import shutil
 shutil.copytree(root,dest,ignore=shutil_ignore,dirs_exist_ok=True)
 for p in EXISTING:
  out=dest/p;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes((root/'tests/remove_high_refresh_baseline'/p).read_bytes());out.chmod(int(rows[p]['mode'][-3:],8))
 for p in REMOVED:
  rel={'src/Refresh.x':'src/Refresh.x','layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.dylib':'payload/RelaxTuneProMotion120.dylib','layout/Library/MobileSubstrate/DynamicLibraries/RelaxTuneProMotion120.plist':'payload/RelaxTuneProMotion120.plist'}[p]
  out=dest/p;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes((root/'tests/remove_high_refresh_baseline'/rel).read_bytes());out.chmod(int(rows[p]['mode'][-3:],8))
 # Restore the fixed .23 package notices in this disposable historical tree.
 for p,fixture in (('third_party/fakeclockup/NOTICE','fcu_package_notice_baseline_023.txt'),('layout/Library/ccSystem/FakeClockUp/NOTICE','fcu_notice_baseline_023.txt')):
  out=dest/p;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes((root/'tests'/fixture).read_bytes());out.chmod(int(rows[p]['mode'][-3:],8))
 # The current package NOTICE is supersession text plus unchanged historical body;
 # restore the untouched .20 copy in the disposable legacy projection.
 notice=dest/'layout/Library/ccSystem/FakeClockUp/NOTICE'
 if notice.is_file():
  raw=(dest/'third_party/fakeclockup/NOTICE').read_bytes()
  assert sha(raw)==rows['layout/Library/ccSystem/FakeClockUp/NOTICE']['sha256']
  notice.write_bytes(raw);notice.chmod(int(rows['layout/Library/ccSystem/FakeClockUp/NOTICE']['mode'][-3:],8))
 return dest
if __name__=='__main__':
 import sys
 print(json.dumps(audit(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]),indent=2,ensure_ascii=False))

def audit_core(root):
 root=Path(root)
 if (root/'tests/audio_cleanup_baseline/BASELINE-MANIFEST.json').is_file() and any(f'Version: 0.5.{v}\n' in (root/'control').read_text() for v in (25,26,27,28,29,30,31,32,33,34,36,37)):
  import audio_cleanup_scope as audio
  audio.audit(root)
  with tempfile.TemporaryDirectory(prefix='audio-exact-core-') as tmp:
   return audit_core(audio.project_024(root,Path(tmp)/'repo'))
 root=Path(root);record=verify_baseline(root);rows={x['path']:x for x in record['files']}
 for p in EXISTING:
  raw=(root/'tests/remove_high_refresh_baseline'/p).read_bytes()
  assert (root/p).read_bytes()==expected(p,raw,root),'Unauthorized removal transform: '+p
  assert stat.S_IMODE((root/p).stat().st_mode)==int(rows[p]['mode'][-3:],8),'File mode changed: '+p
 for p in REMOVED:
  assert not (root/p).exists() and not (root/p).is_symlink(),'Provider/loader remains: '+p
 assert 'HighRefresh' not in (root/'src/Settings.h').read_text()+'\n'+(root/'src/Settings.m').read_text()
 assert 'RTRefreshRateDidChange' not in '\n'.join((root/'src'/n).read_text() for n in ['Tweak.x','Settings.h','Settings.m'])
 assert ('Version: 0.5.23\n' in (root/'control').read_text() or ((root/'control').read_text().count('Version: 0.5.24\n')==1 and (root/'control').read_text().replace('Version: 0.5.24\n','Version: 0.5.23\n',1).count('Version: 0.5.23\n')==1))
 return True
