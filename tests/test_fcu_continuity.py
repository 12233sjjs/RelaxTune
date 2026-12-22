#!/usr/bin/env python3
"""Actual FCU velocity hook regression; --validate-only does not execute ObjC.

Portable: C trajectory tests + mutation, real Logos generation, optional iOS
SDK syntax checks. Native macOS: executes the generated hooks and targeted
negative controls against Foundation mocks (not UIKit rendering/device proof).
"""
from pathlib import Path
import argparse, json, os, re, shutil, subprocess, sys, tempfile
import test_scroll_compatibility as scroll

ROOT = Path(__file__).resolve().parents[1]
CASES = ('public', 'bypass', 'public-to-private', 'private-to-public', 'nested', 'exception', 'tls')

def edit_method(source, selector, old, new):
    match = re.search(r'- \(void\)' + re.escape(selector) + r':.*?(?=\n- \(void\)|\n%end)', source, re.S)
    scroll.require(match, 'missing method ' + selector)
    return scroll.replace_once(source, match[0], scroll.replace_once(match[0], old, new))

def variants(source):
    guard = 'RTFCUVelocityForward == (__bridge const void *)self'
    out = [('current', source, None, None)]
    out.append(('omit-public-scale', edit_method(source, 'setInitialVelocity',
        'RTFCUTimeScaledVelocity(velocity, config.multiplier)', '(velocity + 0.0)'),
        'public', 'public-initial-velocity-scaled'))
    for method, case, check in (
        ('setVelocity', 'public-to-private', 'public-to-private-scaled-once'),
        ('setInitialVelocity', 'private-to-public', 'private-to-public-scaled-once')):
        out.append(('double-' + case, edit_method(source, method, guard, 'NO'), case, check))
    out.append(('cross-object-bypass', edit_method(source, 'setInitialVelocity', guard,
        'RTFCUVelocityForward != NULL'), 'nested', 'nested-other-object-scaled'))
    out.append(('lost-finally', edit_method(source, 'setInitialVelocity',
        '@finally { RTFCUVelocityForward = previous; }', '@finally { (void)previous; }'),
        'exception', 'initial-exception-clears-forward'))
    out.append(('global-forward', scroll.replace_once(source,
        'static __thread const void *RTFCUVelocityForward;',
        'static const void *RTFCUVelocityForward;'), 'tls', 'velocity-other-thread-fresh'))
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validate-only', action='store_true')
    parser.add_argument('--logos')
    parser.add_argument('--ios-sdk')
    parser.add_argument('--report-dir')
    args = parser.parse_args()
    review = Path(args.report_dir or tempfile.mkdtemp(prefix='fcu-continuity-')).resolve()
    review.mkdir(parents=True, exist_ok=True)
    commands = []
    source = (ROOT / 'src/FakeClockUpCompatibility.x').read_text()
    header = (ROOT / 'src/FCUTransitionPolicy.h').read_text()
    logos = scroll.logos_path(args.logos)
    scroll.require(logos, 'real Logos is required')
    report = dict(device_tested=False, objc_executed=False, c_executed=False,
                  generated_variants=[], commands=commands, passed=False)
    def run(argv, label):
        result = scroll.command(argv, label, review, commands)
        return result
    try:
        cc = shutil.which('cc') or shutil.which('clang')
        scroll.require(cc, 'C compiler required')
        for name, policy, negative in (
            ('current', header, False),
            ('omit-velocity', scroll.replace_once(header,
                'return nativeVelocity / multiplier;', 'return nativeVelocity + multiplier * 0.0;'), True)):
            tree = review / ('c-' + name); tree.mkdir(exist_ok=True)
            (tree / 'FCUTransitionPolicy.h').write_text(policy)
            exe = tree / 'fixture'
            result = run([cc, '-std=c11', '-Wall', '-Wextra', '-Werror', '-I', tree,
                          ROOT / 'tests/test_fcu_continuity.c', '-lm', '-o', exe], 'c-compile-' + name)
            scroll.require(result.returncode == 0, 'C compile failure: ' + name, result)
            result = run([exe], 'c-run-' + name)
            if negative:
                scroll.require(result.returncode != 0 and 'Assertion' in result.stderr,
                               'C omission mutant survived', result)
            else:
                scroll.require(result.returncode == 0 and 'RT_CONTINUITY_C checks=' in result.stdout,
                               'C trajectory regression failed', result)
                report['c_result'] = result.stdout.strip(); report['c_executed'] = True
        old_fixture = scroll.FIXTURE
        try:
            scroll.FIXTURE = ROOT / 'tests/test_fcu_continuity.m'
            for name, text, case, assertion in variants(source):
                wrapper = scroll.generate_tree(review / 'build', name, text, scroll.POLICY.read_text(),
                                               logos, review, commands)
                report['generated_variants'].append(name)
                if args.ios_sdk:
                    result = run(['clang', '-target', 'arm64e-apple-ios15.0', '-isysroot', args.ios_sdk,
                        '-fobjc-arc', '-fblocks', '-fsyntax-only', '-Wall', '-Wextra', '-Werror',
                        '-Wno-unused-parameter', '-Wno-unused-function', '-Wno-unused-variable',
                        '-Wno-deprecated-declarations', '-I', scroll.STUBS, '-include',
                        scroll.STUBS / 'namespace.h', wrapper], 'ios-syntax-' + name)
                    scroll.require(result.returncode == 0, name + ': syntax failure, not a regression kill', result)
                if args.validate_only:
                    continue
                scroll.require(sys.platform == 'darwin', 'ObjC execution requires macOS Foundation; use --validate-only')
                compiler = subprocess.check_output(['xcrun', '--find', 'clang'], text=True).strip()
                sdk = subprocess.check_output(['xcrun', '--sdk', 'macosx', '--show-sdk-path'], text=True).strip()
                exe = wrapper.parent / 'fixture'
                result = run([compiler, '-isysroot', sdk, '-fobjc-arc', '-fblocks', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-parameter', '-Wno-unused-function', '-Wno-unused-variable',
                    '-Wno-deprecated-declarations', '-I', scroll.STUBS, '-include', scroll.STUBS / 'namespace.h',
                    '-framework', 'Foundation', wrapper, '-o', exe], 'native-compile-' + name)
                scroll.require(result.returncode == 0, name + ': native compile failure, not a kill', result)
                result = run([exe] + (['--case', case] if case else []), 'native-run-' + name)
                if assertion:
                    scroll.require(result.returncode == 1 and 'check=' + assertion in result.stderr,
                                   name + ': mutant was not killed by its target assertion', result)
                else:
                    match = re.search(r'RT_CONTINUITY_RESULT cases=(\d+) checks=(\d+) failures=0', result.stdout)
                    scroll.require(result.returncode == 0 and match and int(match[1]) == len(CASES)
                                   and int(match[2]) >= 55, 'incomplete native regression', result)
                    report['objc_executed'] = True; report['native_result'] = match[0]
        finally:
            scroll.FIXTURE = old_fixture
        report['passed'] = True
        print('PASS FCU continuity: ' + report['c_result'] + '; ObjC executed=' + str(report['objc_executed']))
    finally:
        (review / 'RESULT.json').write_text(json.dumps(report, indent=2) + '\n')
        print('Report: ' + str(review / 'RESULT.json'))
if __name__ == '__main__':
    main()
