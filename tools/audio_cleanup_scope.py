from pathlib import Path
import hashlib,json,shutil,tempfile

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def baseline(root):
 root=Path(root); return json.loads((root/'tests/audio_cleanup_baseline/BASELINE-MANIFEST.json').read_text())
def audit(root):
 root=Path(root); rec=baseline(root); paths={x['path']:x for x in rec['files']}
 version = '0.5.43' if 'Version: 0.5.43\n' in (root/'control').read_text() else '0.5.42' if 'Version: 0.5.42\n' in (root/'control').read_text() else '0.5.41' if 'Version: 0.5.41\n' in (root/'control').read_text() else '0.5.40' if 'Version: 0.5.40\n' in (root/'control').read_text() else '0.5.38' if 'Version: 0.5.38\n' in (root/'control').read_text() else '0.5.37' if 'Version: 0.5.37\n' in (root/'control').read_text() else '0.5.36' if 'Version: 0.5.36\n' in (root/'control').read_text() else '0.5.34' if 'Version: 0.5.34\n' in (root/'control').read_text() else '0.5.33' if 'Version: 0.5.33\n' in (root/'control').read_text() else '0.5.32' if 'Version: 0.5.32\n' in (root/'control').read_text() else '0.5.31' if 'Version: 0.5.31\n' in (root/'control').read_text() else '0.5.30' if 'Version: 0.5.30\n' in (root/'control').read_text() else '0.5.29' if 'Version: 0.5.29\n' in (root/'control').read_text() else '0.5.28' if 'Version: 0.5.28\n' in (root/'control').read_text() else '0.5.26' if 'Version: 0.5.26\n' in (root/'control').read_text() else '0.5.25'
 assert (root/'control').read_text().count('Version: '+version+'\n')==1
 if version in ('0.5.38', '0.5.40', '0.5.41', '0.5.42', '0.5.43'):
  import remove_desktop_fade_scope
  remove_desktop_fade_scope.audit(root)
 elif version in ('0.5.36', '0.5.37', '0.5.38'):
  import net_split_scope
  net_split_scope.audit(root)
 elif version=='0.5.34':
  import cpu_path_scope
  cpu_path_scope.audit(root)
 elif version=='0.5.33':
  import smart_load_scope
  smart_load_scope.audit(root)
 elif version=='0.5.32':
  import low_load_scope
  low_load_scope.audit(root)
 elif version=='0.5.31':
  import cpu_memory_scope
  cpu_memory_scope.audit(root)
 elif version in ('0.5.29', '0.5.30'):
  import deep_trim_scope
  deep_trim_scope.audit(root)
 if version=='0.5.28':
  import deep_scope
  deep_scope.audit(root)
 if version=='0.5.26':
  import lightweight_scope
  lightweight_scope.audit(root)
 assert not any((root/p).exists() for p in ('src/Audio.x','src/DSP.c','src/DSP.h','RelaxTuneAudio.plist'))
 h=(root/'src/Settings.h').read_text();m=(root/'src/Settings.m').read_text()
 assert 'RTAudio' not in h+m and 'RTRead(@"Audio"' not in m
 assert 'tests/fixtures/retired_audio/DSP.c' in (root/'.github/workflows/build.yml').read_text()
 assert (root/'tests/fixtures/retired_audio/DSP.c').is_file() and (root/'tests/fixtures/retired_audio/DSP.h').is_file()
 for p in ('third_party/fakeclockup/manifest.json','layout/Library/ccSystem/FakeClockUp/manifest.json'):
  d=json.loads((root/p).read_text()); x=d['retired_audio_test_fixture']; assert x['scope'].startswith('Historical test inputs')
  assert x['files']['tests/fixtures/retired_audio/DSP.c']==sha(root/'tests/fixtures/retired_audio/DSP.c')
  assert x['files']['tests/fixtures/retired_audio/DSP.h']==sha(root/'tests/fixtures/retired_audio/DSP.h')
 for p in ('third_party/fakeclockup/compatibility-source.json','layout/Library/ccSystem/FakeClockUp/compatibility-source.json'):
  d=json.loads((root/p).read_text()); assert d['version']==version; assert d['audio_cleanup']['production_sources_removed'] and not d['audio_cleanup']['memory_measured']
 return True
def project_024(root,dest):
 root=Path(root);dest=Path(dest)
 if any(f'Version: 0.5.{v}\n' in (root/'control').read_text() for v in (36, 37)):
  import net_split_scope
  with tempfile.TemporaryDirectory(prefix='net-split-034-') as tmp:
   previous=net_split_scope.project_034(root,Path(tmp)/'repo')
   return project_024(previous,dest)
 if 'Version: 0.5.34\n' in (root/'control').read_text():
  import cpu_path_scope
  with tempfile.TemporaryDirectory(prefix='low-load-033-') as tmp:
   previous=cpu_path_scope.project_033(root,Path(tmp)/'repo')
   return project_024(previous,dest)
 if 'Version: 0.5.33\n' in (root/'control').read_text():
  import smart_load_scope
  with tempfile.TemporaryDirectory(prefix='low-load-032-') as tmp:
   previous=smart_load_scope.project_032(root,Path(tmp)/'repo')
   return project_024(previous,dest)
 if 'Version: 0.5.32\n' in (root/'control').read_text():
  import low_load_scope
  with tempfile.TemporaryDirectory(prefix='low-load-031-') as tmp:
   previous=low_load_scope.project_031(root,Path(tmp)/'repo')
   return project_024(previous,dest)
 if 'Version: 0.5.31\n' in (root/'control').read_text():
  import cpu_memory_scope
  with tempfile.TemporaryDirectory(prefix='cpu-memory-030-') as tmp:
   previous=cpu_memory_scope.project_030(root,Path(tmp)/'repo')
   return project_024(previous,dest)
 ignore=shutil.ignore_patterns('.git','work','validation','__pycache__','.theos','packages')
 if 'Version: 0.5.30\n' in (root/'control').read_text() or 'Version: 0.5.29\n' in (root/'control').read_text():
  import deep_trim_scope
  with tempfile.TemporaryDirectory(prefix='prior-runtime-') as tmp:
   previous=Path(tmp)/'repo'
   shutil.copytree(root,previous,ignore=ignore)
   deep_trim_scope.project_028(root,previous)
   return project_024(previous,dest)
 shutil.copytree(root,dest,ignore=ignore,dirs_exist_ok=True)
 rec=baseline(root)
 if 'Version: 0.5.28\n' in (root/'control').read_text():
  import deep_scope
  deep_scope.project(root,dest)
  root=dest
 if 'Version: 0.5.26\n' in (root/'control').read_text():
  import lightweight_scope
  lightweight_scope.restore_history(root, dest, rec)
 for p in rec['restored_paths']:
  src=root/'tests/audio_cleanup_baseline'/p; out=dest/p; out.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,out)
 for p in ('tests/fixtures/retired_audio/DSP.c','tests/fixtures/retired_audio/DSP.h'):
  q=dest/p
  if q.exists():q.unlink()
 for p in ('tests/fixtures/retired_audio',):
  q=dest/p
  if q.exists(): shutil.rmtree(q)
 f=dest/'control'; s=f.read_text().replace('Version: 0.5.25\n','Version: 0.5.24\n',1); f.write_text(s)
 # Keep only files present in the frozen .24 source tree.
 expected={x['path'] for x in rec['files']}
 for q in sorted((x for x in dest.rglob('*') if x.is_file()),reverse=True):
  if q.relative_to(dest).as_posix() not in expected:q.unlink()
 for item in rec['files']:
  q=dest/item['path']
  assert q.is_file() and sha(q)==item['sha256'], 'Frozen projection drift: '+item['path']
 return dest
