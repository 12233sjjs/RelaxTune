#!/usr/bin/env python3
"""0.5.15 rebuilt engine/main and selected retained-asset guards. No runtime claim.

The archived donor projection pins selected retained assets only; it is NOT a
complete baseline code/metadata diff. Delivery additionally requires independent
raw-DEB comparison to .14, allowing only declared main/engine/settings changes.
Both rebuilt modules must exactly match real compiled products, not a manifest.
"""
import argparse, hashlib, json, plistlib, re, shutil, stat, struct, sys, tempfile
from pathlib import Path
import test_fakeclockup_integration as base
R=Path(__file__).resolve().parents[1]
ENGINE='MobileSubstrate/DynamicLibraries/FakeClockUp.dylib'
UPSTREAM='753f09310664a55b018b44459f3ee56beacacd81'
UPSTREAM_SOURCE='ad2dcf0ee624b28769fb9f9b18f2ffd8dec5cbc23902139ca3899c238c79ff75'
SOURCES=('src/FakeClockUpCompatibility.x','src/FakeClockUpScrollPolicy.h',
         'src/BalancedPowerPolicy.h','src/Settings.m',
         'third_party/fakeclockup/upstream/Common.h','third_party/fakeclockup/upstream/Tweak.x')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def source():
 base.check_source()
 assert sha(R/SOURCES[-1])==UPSTREAM_SOURCE, 'Unpinned upstream reference source'
 record=json.loads((R/'third_party/fakeclockup/compatibility-source.json').read_text())
 assert record['upstream_revision']==UPSTREAM and record['device_tested'] is False
 assert record['sources']=={**{s:sha(R/s) for s in SOURCES},'src/FCUTransitionPolicy.h':sha(R/'src/FCUTransitionPolicy.h')}, 'Source manifest not exact'
 assert (R/'layout/Library/ccSystem/FakeClockUp/compatibility-source.json').read_bytes()==(R/'third_party/fakeclockup/compatibility-source.json').read_bytes()
 text=(R/'src/FakeClockUpCompatibility.x').read_text(); policy=(R/SOURCES[1]).read_text()
 for forbidden in ('%hook UIScrollView','setBounces:','setDecelerationRate:','setDelegate:','setContentOffset:','setSpeed:'):
  assert forbidden not in text+policy, ('Scroll-physics/global speed change forbidden',forbidden)
 make=(R/'Makefile').read_text()
 assert re.search(r'^TWEAK_NAME = RelaxTune RelaxTuneNet FakeClockUp$',make,re.M)
 assert re.search(r'^RelaxTune_FILES = src/Tweak.x src/VisualDimming.x src/Settings.m$',make,re.M)
 assert re.search(r'^RelaxTuneNet_FILES = src/NetTweak.x src/NetSettings.m$',make,re.M)
 assert re.search(r'^FakeClockUp_FILES = src/FakeClockUpCompatibility.x$',make,re.M)
 assert plistlib.loads((R/'FakeClockUp.plist').read_bytes())=={'Filter': {'Bundles': ['com.apple.springboard', 'com.apple.chrono.WidgetRenderer', 'com.apple.chrono.WidgetRenderer-Default', 'com.apple.chrono.WidgetRenderer-CarPlay', 'com.apple.chrono.WidgetRenderer-Activities']}}
 assert not (R/'layout/DEBIAN').exists(), 'No maintainer scripts for this .12-derived build'
 print('PASS: source-only derivative identity and .12 inputs preserved; no MemTrim or physics hooks')
def inspect_engine(path,built):
 assert path.read_bytes()==built.read_bytes(), 'Installed engine does not match actual compiled product'
 assert sha(path)!=base.ORIGINAL_DONOR[ENGINE][1], 'Original donor accidentally active instead of rebuild'
 assert stat.S_IMODE(path.stat().st_mode)==0o755, 'Rebuilt engine not executable'
 data=path.read_bytes(); slices=base.slices(data)
 assert [s[0] for s in slices]==[0,0x80000002], 'Rebuild needs arm64 and arm64e'
 for sub,offset,size in slices:
  m=base.Mach(data,offset);assert (m.cpu,m.sub,m.ft)==(0x100000c,sub,6)
  dependencies=[];install=[]
  for cmd,p,cs in m.commands:
   if cmd in (0xc,0xd,0x80000018,0x8000001f,0x80000023):
    at=struct.unpack_from('<I',data,offset+p+8)[0]
    name=data[offset+p+at:offset+p+cs].split(b'\0',1)[0].decode()
    (install if cmd==0xd else dependencies).append(name)
  assert set(dependencies)==set(base.DYLIB_DEPENDENCIES), (path,dependencies)
  assert install==['@loader_path/.jbroot/Library/MobileSubstrate/DynamicLibraries/FakeClockUp.dylib'],install
  segment=data[offset:offset+size]
  for marker in (b'bounds\0',b'bounds.origin\0',b'bounds.origin.x\0',b'bounds.origin.y\0',b'fcuOriginalDuration\0'):
   assert marker in segment, ('Missing compiled policy marker',sub,marker)
 result=base.verify(data)
 assert result['code_pages']>0 and len(result['directories'])==4
 assert {(d['sub'],d['ht']) for d in result['directories']}=={(0,1),(0,2),(0x80000002,1),(0x80000002,2)}, 'Expected signed Theos SHA1/SHA256 directories in each slice'
 return {'sha256':sha(path),'size':len(data),'signature':result}
def package(root,built,built_main,built_prefs):
 libraries=[p for p in (root/'Library',root/'var/jb/Library') if p.is_dir()]
 assert len(libraries)==1;library=libraries[0];actual=library/ENGINE
 base.check_removed_package(root)
 for p in root.rglob('*'):
  assert 'memtrim' not in str(p.relative_to(root)).lower(),('MemTrim must not be reintroduced',p)
 for name in ('postinst','preinst','prerm','postrm'):
  assert not (root/'DEBIAN'/name).exists(), 'Unexpected maintainer script'
 info=inspect_engine(actual,built)
 main=library/'MobileSubstrate/DynamicLibraries/RelaxTune.dylib'
 assert main.read_bytes()==built_main.read_bytes(), 'Installed main module does not match actual compiled product'
 prefs=library/'PreferenceBundles/RelaxTunePrefs.bundle/RelaxTunePrefs'
 assert prefs.read_bytes()==built_prefs.read_bytes(), 'Installed preferences do not match actual compiled product'
 info['prefs_product_sha256']=sha(prefs)
 info['main_product_sha256']=sha(main)
 for path in (actual,main):
  data=path.read_bytes()
  for sub,offset,size in base.slices(data):
   assert b'BalancedPower\0' in data[offset:offset+size], ('Missing compiled balanced-power preference',path,sub)
 # The full actual tree is copied, retaining extras and aliases for base rejection.
 # Guards on selected retained donor/filter/UI/provenance assets only. This
 # projection does NOT prove complete .12 instruction or archive metadata identity.
 with tempfile.TemporaryDirectory(prefix='fcu-nonengine-projection-') as t:
  historical=base.removed_refresh.project_020(R,Path(t)/'source')
  projected=Path(t)/'Library';shutil.copytree(library,projected,symlinks=True)
  shutil.copy2(R/'layout/Library'/ENGINE,projected/ENGINE)
  filter_path='MobileSubstrate/DynamicLibraries/FakeClockUp.plist'
  assert plistlib.loads((library/filter_path).read_bytes()) == plistlib.loads((R/'FakeClockUp.plist').read_bytes())
  shutil.copy2(historical/'layout/Library'/filter_path,projected/filter_path)
  frozen=R/'tests/remove_high_refresh_baseline'
  for name in ('RelaxTuneProMotion120.dylib','RelaxTuneProMotion120.plist'):
   shutil.copy2(frozen/'payload'/name,projected/'MobileSubstrate/DynamicLibraries'/name)
  shutil.copy2(frozen/'prefs/Resources/Root.plist',projected/'PreferenceBundles/RelaxTunePrefs.bundle/Root.plist')
  for name in ('manifest.json','NOTICE'):
   shutil.copy2(historical/'layout/Library/ccSystem/FakeClockUp'/name,projected/'ccSystem/FakeClockUp'/name)
  original=base.ROOT
  try:
   base.ROOT=historical; base.check_library(projected,packaged=True)
  finally:base.ROOT=original
 control=root/'DEBIAN/control';assert control.is_file()
 fields={k:v.strip() for k,v in (line.split(':',1) for line in control.read_text().splitlines() if ':' in line)}
 expected={k:v.strip() for k,v in (line.split(':',1) for line in (R/'control').read_text().splitlines() if ':' in line)}
 assert fields['Architecture']=='iphoneos-arm64e',fields
 for k,v in expected.items():
  if k!='Architecture':assert fields.get(k)==v,('Changed package control',k)
 assert plistlib.loads((library/'PreferenceBundles/RelaxTunePrefs.bundle/Root.plist').read_bytes())==plistlib.loads((R/'prefs/Resources/Root.plist').read_bytes()), 'Packaged Root settings differ from audited source'
 # These checks reject invalid signed instruction pages; complete normalized
 # baseline equivalence is separately required in final delivery verification.
 info['retained_compiled_signatures']={}
 for relative in ('MobileSubstrate/DynamicLibraries/RelaxTune.dylib','PreferenceBundles/RelaxTunePrefs.bundle/RelaxTunePrefs'):
  path=library/relative;info['retained_compiled_signatures'][relative]=base.verify(path.read_bytes())
 for s in SOURCES:
  assert json.loads((library/'ccSystem/FakeClockUp/compatibility-source.json').read_text())['sources'][s]==sha(R/s)
 # No hidden duplicate compiled engine or extensionless original donor.
 for p in library.rglob('*'):
  if p.is_file() and not p.is_symlink() and p!=actual:
   assert sha(p) not in (info['sha256'],base.ORIGINAL_DONOR[ENGINE][1]),('Duplicate engine',p)
 print('PASS: rebuilt engine exact-to-product; selected archived assets, source settings/control and signature pages verified. Full raw .12 baseline/metadata comparison still required for delivery.')
 print(json.dumps(info,indent=2));return info
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('package',nargs='?',type=Path);p.add_argument('--built-engine',type=Path);p.add_argument('--built-main',type=Path);p.add_argument('--built-prefs',type=Path);p.add_argument('--report',type=Path);a=p.parse_args()
 source()
 if a.package:
  assert a.built_engine and a.built_engine.is_file(),'Explicit compiled engine product required'
  assert a.built_main and a.built_main.is_file(),'Explicit compiled main module product required'
  assert a.built_prefs and a.built_prefs.is_file(),'Explicit compiled preferences product required'
  result=package(a.package.resolve(),a.built_engine.resolve(),a.built_main.resolve(),a.built_prefs.resolve())
  if a.report:a.report.write_text(json.dumps(result,indent=2)+'\n')
 print('STATIC/PACKAGE ONLY: no iOS Settings/dyld/PAC/AMFI/WeChat runtime acceptance')
