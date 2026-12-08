#!/usr/bin/env python3
"""Real constructor/read-count comparison; not CPU, memory, energy or iOS proof."""
import argparse,hashlib,itertools,json,os,pathlib,re,shutil,sys
import test_lazy_network as L
R=L.ROOT; T=R/'tests'; PIN='8e1c6f05d108497f946fa7aff0090c9fbc613116'
PINS={'Tweak.x':'f9e3ccbd29cba237ba518a2c3cd491155293225d8593812ba66cf350b1a1f274','Network.x':'e9dca6a0fea671024c141e9ac77d5ff6142cb7ae5dbfc3f06a851476e6761925','Refresh.x':'56f851a451b24ca68772561cdf5410fca5b2803a8f2c9815cc1c3f05e466cb24','Settings.m':'dadbc803ff75d55abf7c12c4b7ac6ce60d6bf46fd60572db8d91b32b48440af2'}
def build(name,inputs,logos,d,report):
 tree=d/'build'/name; src=tree/'src';src.mkdir(parents=True,exist_ok=True)
 for f in ('Settings.h','Settings.m','Animation.h','BalancedPowerPolicy.h','NetworkPolicy.h'):
  shutil.copy2(R/'src'/f,src/f)
 ctors={};rows={}
 for module in ('Tweak','Network','Refresh'):
  path=src/(module+'.x');path.write_text(inputs[module+'.x'])
  p=L.command(['perl',logos,'-c','generator=internal',path],name+'-logos-'+module,d,report);L.require(p.returncode==0,'Logos generation failed')
  raw=p.stdout;matches=re.findall(r'static\s+__attribute__\(\(constructor\)\)\s+void\s+(\w+)\(',raw)
  L.require(len(matches)==(0 if module=='Network' and name!='baseline' else 1),'wrong actual ctor count')
  ctors[module]=(matches[0]+'(0,NULL,NULL)') if matches else '(void)0'
  (src/(module+'.raw.m')).write_text(raw);out=src/(module+'.generated.m');out.write_text(raw.replace('__attribute__((constructor))',''))
  rows[module]={'input_sha256':L.sha(path),'raw_sha256':L.sha(src/(module+'.raw.m')),'generated_sha256':L.sha(out),'constructors':matches}
 wrapper=tree/'main.m'
 body='#include '+json.dumps(str(L.STUBS/'namespace.h'))+'\nstatic unsigned RTStartupDlopenCalls;\nstatic void *RTStartupDlopen(const char *name,int flags) { if(strcmp(name,"@loader_path/RelaxTuneProMotion120.dylib") || flags!=(RTLD_NOW|RTLD_LOCAL)) abort(); RTStartupDlopenCalls++; return (void *)1; }\n#define dlopen RTStartupDlopen\n'
 body+='#include "src/Settings.m"\n#include "src/Tweak.generated.m"\n#include "src/Network.generated.m"\n#include "src/Refresh.generated.m"\n'
 body+='#define RT_LAZY_TWEAK_CTOR() '+ctors['Tweak']+'\n#define RT_STARTUP_NETWORK_CTOR() '+ctors['Network']+'\n#define RT_STARTUP_REFRESH_CTOR() '+ctors['Refresh']+'\n'
 body+='#include '+json.dumps(str(T/'test_startup_reads.m'))+'\n';wrapper.write_text(body)
 report['generated_variants'].append({'name':name,'modules':rows,'wrapper_sha256':L.sha(wrapper)})
 return wrapper

def main():
 p=argparse.ArgumentParser();p.add_argument('--logos');p.add_argument('--validate-only',action='store_true');a=p.parse_args()
 d=pathlib.Path(os.getenv('RT_STARTUP_REVIEW_DIR',str(R/'work/startup-read-review'))).resolve();d.mkdir(parents=True,exist_ok=True)
 report={'passed':False,'native':False,'validation_only':a.validate_only,'baseline_commit':PIN,'commands':[],'generated_variants':[],'compiled_variants':[],'native_results':[],'limits':['Actual Logos/Settings with mocked platform boundaries, not device or performance proof.','Current has TWO distinct ctor orders, .19 baseline SIX; removed Network ctor is not fabricated.','Tweak and Refresh retain their full loads; no settings caching or notification merging.']}
 watched=[R/'src'/n for n in ('Tweak.x','Network.x','Refresh.x','Settings.m','Settings.h','Animation.h','BalancedPowerPolicy.h','NetworkPolicy.h')]+[pathlib.Path(__file__),T/'test_startup_reads.m',T/'test_lazy_network.m',T/'test_lazy_network.py',L.STUBS/'namespace.h']
 initial={str(f):L.sha(f) for f in watched};report['input_sha256']={str(pathlib.Path(n).relative_to(R)):h for n,h in initial.items()}
 try:
  base={n:(T/'runtime_trim_baseline'/n).read_text() for n in PINS}
  for n,h in PINS.items():L.require(hashlib.sha256(base[n].encode()).hexdigest()==h,'baseline drift '+n)
  L.require(L.sha(R/'src/Settings.m')==PINS['Settings.m'] and L.sha(R/'src/Refresh.x')==PINS['Refresh.x'],'Settings/Refresh must be exact .19')
  now={n:(R/'src'/n).read_text() for n in ('Tweak.x','Network.x','Refresh.x')}
  variants=[('current',now,None),('baseline',base,None)]
  ctor=L.region(now['Tweak.x'],'%ctor {')
  for name,mod,old,new in [('duplicate-main-read','Tweak.x',ctor,L.replace(ctor,'RTLoadSettings();','RTLoadSettings(); RTLoadSettings();')),('missing-main-read','Tweak.x',ctor,L.replace(ctor,'RTLoadSettings();','(void)0;')),('missing-refresh-read','Refresh.x','RTLoadSettings();','(void)0;')]:
   inputs=dict(now);inputs[mod]=L.replace(inputs[mod],old,new);variants.append((name,inputs,'startup-exact-load-count'))
  logos=L.find_logos(a.logos,d,report);cc=sdk=None
  if not a.validate_only:
   L.require(sys.platform=='darwin','Native execution requires macOS')
   cc=L.command(['xcrun','--find','clang'],'find-clang',d,report).stdout.strip();sdk=L.command(['xcrun','--sdk','macosx','--show-sdk-path'],'find-sdk',d,report).stdout.strip()
  expected_checks={}
  for name,inputs,negative in variants:
   wrapper=build(name,inputs,logos,d,report)
   if a.validate_only:continue
   exe=L.compile_native(wrapper,name,cc,sdk,d,report)
   orders=[''.join(x) for x in itertools.permutations('TNR')] if name=='baseline' else ['TR','RT']
   cases=[('app',bits,False) for bits in itertools.product((0,1),repeat=3)]+[(k,(1,1,1),False) for k in ('springboard','extension')]+[('app',(0,0,0),True),('springboard',(0,0,0),True)]
   if negative:cases=[('app',(1,1,1),False)]
   for kind,bits,between in cases:
    for order in orders:
     count=(3 if name=='baseline' else 2) if kind=='app' else (2 if kind=='springboard' else 1)
     args=[exe,kind,order,*map(str,bits),str(count),str(int(between))]
     label=name+'-'+kind+'-'+order+'-'+''.join(map(str,bits))+'-'+str(int(between));out=L.command(args,label,d,report)
     found=re.findall(r'RT_STARTUP_RESULT checks=(\d+) failures=(\d+)',out.stdout);L.require(len(found)==1 and 'UNEXPECTED_EXCEPTION' not in out.stderr,'incomplete result/crash '+label)
     checks,failures=map(int,found[0]);L.require(checks>=6,'insufficient checks')
     key=(kind,order,bits,between)
     if name=='current':expected_checks[key]=checks
     if negative:L.require(checks==expected_checks[key],'negative assertion count drift '+label)
     if negative:L.require(out.returncode==1 and failures and ('check='+negative+'\n') in out.stderr,'no exact runtime kill '+label)
     else:L.require(out.returncode==0 and failures==0,'positive failed '+label)
     sample=re.findall(r'RT_STARTUP_SAMPLE loads=(\d+) reads=(\d+) dlopen=(\d+)',out.stdout);L.require(len(sample)==1,'missing counter sample')
     report['native_results'].append({'variant':name,'scenario':[kind,order,*bits,between],'checks':checks,'failures':failures,'negative':bool(negative),'expected_assertion':negative,'sample':list(map(int,sample[0])),'returncode':out.returncode})
  report.update(passed=not a.validate_only,native=not a.validate_only,validation_passed=True)
  print('PASS startup-read '+('generation ONLY' if a.validate_only else 'native actual .19/current comparison'));return 0
 except Exception as e:
  report['error']=str(e);print('FAIL startup-read',str(e),file=sys.stderr);return 1
 finally:
  changed=[n for n,h in initial.items() if L.sha(n)!=h];report['source_drift']=changed
  if changed:report.update(passed=False,validation_passed=False)
  (d/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print('REPORT',d/'REPORT.json')
  if changed:raise RuntimeError('Source drift')
if __name__=='__main__':sys.exit(main())
