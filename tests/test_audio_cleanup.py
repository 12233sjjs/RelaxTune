#!/usr/bin/env python3
"""Fixed-scope checks for the .25 audio cleanup; no device claims."""
from pathlib import Path
import hashlib, json, sys
R=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(R/'tools'))
import audio_cleanup_scope as scope
assert scope.audit(R)
record=scope.baseline(R)
assert record['commit']=='cbc9609625e4841f88ab902c67a314352f1c249d'
manifest=R/'tests/audio_cleanup_baseline/BASELINE-MANIFEST.json'
assert hashlib.sha256(manifest.read_bytes()).hexdigest()=='bdff2214b9644517cfb454819ab172d3bf46bc627f916a0c8b9f4b3e090a9f13'
# Explicitly reject production build/source references while permitting the
# test-only DSP fixture consumed by the existing sanitizer test.
for p in ('Makefile','build.yml','.github/workflows/build.yml'):
    text=(R/p).read_text()
    assert 'src/Audio.x' not in text and 'src/DSP.c' not in text and 'src/DSP.h' not in text, p
assert 'tests/fixtures/retired_audio/DSP.c' in (R/'.github/workflows/build.yml').read_text()
assert 'Audio' not in (R/'src/Settings.m').read_text()
assert 'RTAudio' not in (R/'src/Settings.h').read_text()
if len(sys.argv)>1:
    pkg=Path(sys.argv[1])
    forbidden={'RelaxTuneAudio.dylib','Audio.x','DSP.c','DSP.h','RelaxTuneAudio.plist'}
    found=[p.relative_to(pkg).as_posix() for p in pkg.rglob('*') if p.is_file() and p.name in forbidden]
    assert not found, ('retired audio files entered package',found)
    assert 'Audio' not in (pkg/'DEBIAN/control').read_text()
print('PASS audio source removal, pinned .24 baseline, unchanged injection; no memory measurement')
