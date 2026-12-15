#!/usr/bin/env python3
"""Actual FCU admission code in a deterministic C/Clang Blocks boundary harness.
Not Objective-C/CoreAnimation/iOS execution or CPU/MB measurement. Only the
NSThread expression and Logos %init boundary are substituted in copied code.
"""
from pathlib import Path
import argparse, hashlib, json, os, re, shutil, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = '7722b77fb483b760f0e9800991bb69c999d6cf8b'
PIN = 'b9e30aac0ec5f467183798cf8a191d310ba90bd7f552b67d8ddf2c97b1903ca2'
CASES = ('disabled', 'saving', 'unlisted', 'unity', 'thermal', 'not-desktop',
         'burst', 'concurrent-burst', 'recheck-disabled', 'recheck-thermal',
         'reenable', 'installed', 'main-first', 'main-recheck-race', 'after-snapshot')

SMART_CASES = ('smart-fair', 'smart-recheck-recover', 'performance-fair')

def require(ok, message):
    if not ok: raise RuntimeError(message)

def region(text, signature):
    start = text.index(signature)
    end = text.index('\n}', start) + 2
    return text[start:end]

def extracted(text):
    config = text[text.index('typedef struct {'):text.index('static NSLock *RTFCUWriterLock;')]
    declarations = '\n'.join(re.findall(r'^static (?:atomic_(?:bool|uint) RTFCU(?:PowerConstrained|HooksInstalled|HookCheckQueued)[^\n]*|BOOL isSpringBoard;)', text, re.M))
    chunks = [config, declarations]
    for sig in ('static RTFCUConfig RTFCUReadConfig(void)',
                'static BOOL RTFCUConfigWantsTiming(RTFCUConfig config)',
                'static BOOL RTFCUEffectiveListedApps(RTFCUConfig config)',
                'static void RTFCUEnsureHooksForCurrentConfig(void) {'):
        if sig.endswith('{'):
            part = region(text, sig)
        elif sig.endswith('ReadConfig(void)'):
            part = re.search(r'static RTFCUConfig RTFCUReadConfig\(void\) \{[^\n]+\}', text)[0]
        else:
            part = region(text, sig)
        chunks.append(part)
    code = '\n\n'.join(chunks)
    require(code.count('NSThread.isMainThread') == 1 and code.count('%init;') == 1,
            'Only fixed scheduler/install boundaries may be substituted')
    return code.replace('NSThread.isMainThread', 'RTTestMainThread').replace('%init;', 'RTTestInstall();')

def variants(source):
    def change(old, new):
        require(source.count(old) == 1, 'mutation anchor drift: ' + old)
        return source.replace(old, new, 1)
    return [
      ('smart-ignore-fair', change('config.smart ? thermal != RTFCUNominal : thermal == RTFCUConstrained',
                                   'thermal == RTFCUConstrained'), 'smart-fair', 'inactive-zero-queued'),
      ('no-coalescing', change('if (atomic_exchange(&RTFCUHookCheckQueued, true)) return;',
                              'atomic_store(&RTFCUHookCheckQueued, true);'), 'burst', 'bounded-one-pending'),
      ('sticky-pending', change('atomic_store(&RTFCUHookCheckQueued, false);', '(void)0;'),
                              'reenable', 'reenable-queues-later'),
      ('omit-background-admission', change('if (!(RTFCUConfigWantsTiming(pendingConfig) &&\n              RTFCUEffectiveListedApps(pendingConfig))) return;', '(void)pendingConfig;'),
                              'saving', 'inactive-zero-queued'),
      ('omit-final-admission', change('if (!RTFCUConfigWantsTiming(config) || !RTFCUEffectiveListedApps(config)) return;', '(void)config;'),
                              'recheck-thermal', 'latest-state-no-install'),
      ('clear-after-check', change('atomic_store(&RTFCUHookCheckQueued, false);\n            RTFCUEnsureHooksForCurrentConfig();',
                                  'RTFCUEnsureHooksForCurrentConfig();\n            atomic_store(&RTFCUHookCheckQueued, false);'),
                              'after-snapshot', 'racing-publication-followup'),
      ('omit-installed-fast-return', change('if (atomic_load(&RTFCUHooksInstalled)) return;\n    if (!NSThread.isMainThread)',
                                'if (!NSThread.isMainThread)'), 'installed', 'installed-zero-queued'),
    ]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-dir', type=Path, default=ROOT.parent / 'cpu-memory-review' / 'fcu-queue')
    args = parser.parse_args(); review = args.review_dir.resolve(); review.mkdir(parents=True, exist_ok=True)
    path = ROOT / 'src/FakeClockUpCompatibility.x'; source = path.read_text()
    baseline = subprocess.check_output(['git', '-C', str(ROOT), 'show', BASE + ':src/FakeClockUpCompatibility.x'], text=True)
    require(hashlib.sha256(baseline.encode()).hexdigest() == PIN, 'fixed .30 FCU baseline mismatch')
    cc = shutil.which('clang'); require(cc, 'clang with C Blocks required')
    fixture = (ROOT / 'tests/test_fcu_install_queue.c').read_text()
    prelude, harness = fixture.split('/* ACTUAL_SOURCE */', 1)
    report = dict(passed=False, native_objc=False, portable_c=True, baseline_commit=BASE,
                  source_sha256=hashlib.sha256(source.encode()).hexdigest(), commands=[], results=[],
                  limits=['Actual C-compatible production admission logic; scheduler/thread identity/Logos registration are isolated boundaries.',
                          'Deterministic interleavings and pthread bursts are not an iOS notification/main-runloop race proof.',
                          'Queue counts are not allocation, CPU, memory MB, latency, power or device measurements.'])
    try:
        rows = [('current', source, None, None), ('baseline', baseline, None, None), *variants(source)]
        for name, text, selected, assertion in rows:
            generated = prelude + '\n#define RT_QUEUE_BASELINE ' + str(int(name == 'baseline')) + '\n' + extracted(text) + '\n' + harness
            dest = review / (name + '.c'); dest.write_text(generated)
            exe = review / name
            cmd = [cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-fblocks', '-pthread', '-I', str(ROOT/'src'), str(dest), '-o', str(exe)]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            (review/(name+'.compile.log')).write_text(result.stdout+result.stderr)
            report['commands'].append(dict(argv=cmd, returncode=result.returncode))
            require(result.returncode == 0, name + ': compile failure is NOT a mutation kill')
            for case in (selected,) if selected else (CASES + SMART_CASES if name == 'current' else CASES):
                result = subprocess.run([str(exe), case], capture_output=True, text=True, timeout=60)
                (review/(name+'-'+case+'.log')).write_text(result.stdout+result.stderr)
                require('RT_QUEUE_RESULT' in result.stdout, name + ': missing completion; crash/timeout not a kill')
                if assertion:
                    require(result.returncode == 1 and 'ASSERTION_FAILED '+assertion+'\n' in result.stderr,
                            name+': must fail designated assertion '+assertion)
                else:
                    require(result.returncode == 0, name+'/'+case+': '+result.stderr)
                report['results'].append(dict(variant=name, case=case, returncode=result.returncode,
                                             compiled=True, expected_assertion=assertion, output=result.stdout.strip()))
        require(path.read_text() == source, 'production source changed during suite')
        report['passed'] = True
        print('PASS actual-source FCU queue C harness: 18 current + 15 baseline cases; 7 compiled targeted mutation kills. NOT native Objective-C/device evidence.')
    finally:
        (review/'REPORT.json').write_text(json.dumps(report, indent=2)+'\n')

if __name__ == '__main__': main()
