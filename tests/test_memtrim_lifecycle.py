#!/usr/bin/env python3
"""HARMLESS isolated lifecycle tests, not device/launchd behavior evidence.

Only hash-verified copies of the REVIEWED ACTIVE scripts are interpreted, AFTER
exactly one mt_prefix='' substitution; immutable donor scripts stay archived.
PATH has only temp-root validating shims. The privilege-drop helper is a clearly
labelled mock-mobile prepare operation, NEVER the real compiled helper. Real
launchctl, memtrimd/Mach-O, chown, chmod, mkdir and rm commands are NEVER run.
Python performs mkdir/chmod only after resolving every operand below the temp
root; chown is a record-only mock. No production test hooks are necessary.
Linux/macOS: python3 tests/test_memtrim_lifecycle.py
"""
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import sys

if len(sys.argv) > 1 and sys.argv[1] == '--fixture-worker':
    class gate:
        LABEL = 'com.crctdd.memtrim.daemon'
        DAEMON = 'Library/LaunchDaemons/com.crctdd.memtrim.daemon.plist'
else:
    import test_memtrim_integration as gate

HERE = Path(__file__).resolve()

def below(root, value):
    path = Path(value)
    if not path.is_absolute():
        raise ValueError('absolute temp-root operand required')
    resolved = path.resolve()
    if resolved == root or root not in resolved.parents:
        raise ValueError('operand escapes temp root: ' + value)
    return resolved

def worker(command, args):
    """Only this Python mock, never the OS command with this name, is invoked."""
    root = Path(os.environ['MT_ROOT']).resolve()
    log = below(root, os.environ['MT_LOG'])
    def event(entry=None):
        with log.open('a') as f:
            f.write(json.dumps(entry if entry is not None else [command] + args) + '\n')
    fail = os.environ.get('MT_FAIL', '')
    if command == 'prepare':
        assert args == [], 'fixed-purpose helper accepts no arguments'
        runtime = below(root, str(root / 'var/mobile/Library/MemTrim'))
        event(['prepare', 'mock-mobile', str(runtime)])
        if fail == 'prepare':
            return 35
        # This simulates ONLY the successful mobile-runtime outcome. It does
        # not claim a real credential transition; native C tests audit that.
        runtime.mkdir(parents=True, exist_ok=True)
        runtime.chmod(0o700)
        return 0
    if command in ('mkdir', 'chown', 'chmod', 'rm'):
        if command == 'mkdir':
            assert args[:1] == ['-p'] and len(args) == 2
            paths = [below(root, args[1])]
        elif command == 'chown':
            assert args[:1] == ['501:501'] and len(args) == 2
            paths = [below(root, args[1])]
        elif command == 'chmod':
            assert len(args) == 2 and args[0] in ('700', '644')
            paths = [below(root, args[1])]
        else:
            operands = [a for a in args if not a.startswith('-')]
            assert operands and all(a in ('-f', '-r', '-rf', '-fr', '--') or not a.startswith('-') for a in args)
            paths = [below(root, a) for a in operands]
        event()  # No operation occurs before ALL path operands have been checked.
        if fail == command:
            return 31
        if command == 'mkdir':
            for p in paths: p.mkdir(parents=True, exist_ok=True)
        if command == 'chmod':
            for p in paths: p.chmod(int(args[0], 8))
        if command == 'rm':
            for p in paths:
                if p.is_dir(): shutil.rmtree(p)
                elif p.exists(): p.unlink()
        # chown is intentionally not os.chown: no real ownership change anywhere.
        return 0
    if command == 'memtrimd':
        assert args == ['--configure']
        event()
        return 32 if fail == 'configure' else 0
    assert command == 'launchctl' and args
    op = args[0]
    assert op in ('print', 'bootout', 'bootstrap', 'kickstart')
    foreground = os.environ['MT_FOREGROUND'] == '1'
    domain = 'user/foreground' if foreground else 'system'
    state = below(root, str(root / 'state.json'))
    if op == 'bootstrap':
        assert args[1] == domain and len(args) == 3
        assert below(root, args[2]) == root / gate.DAEMON
    else:
        assert len(args) == 2
        assert args[1] in ('user/foreground', 'system/' + gate.LABEL, 'user/foreground/' + gate.LABEL)
    event()
    if op == 'print' and args[1] == 'user/foreground':
        return 0 if foreground else 1
    if fail == op:
        return 33
    if op == 'bootout':
        state.write_text(json.dumps(False))
        return 0
    if op == 'bootstrap':
        state.write_text(json.dumps(True))
        return 0
    if op == 'print':
        return 0 if fail != 'registration' and state.exists() and json.loads(state.read_text()) else 34
    assert args[1] == domain + '/' + gate.LABEL
    return 0

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == '--fixture-worker':
    try:
        sys.exit(worker(sys.argv[2], sys.argv[3:]))
    except (ValueError, AssertionError, OSError) as error:
        print('fixture refused: ' + str(error), file=sys.stderr)
        sys.exit(90)

import plistlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

class Harness:
    def __init__(self):
        gate.check_original_scripts()
        self.mocks = {}
        self.temp = tempfile.TemporaryDirectory(prefix='rt-memtrim-lifecycle-')
        self.root = Path(self.temp.name).resolve()
        self.log = self.root / 'events.jsonl'
        self.scripts = {}
        self.bin = self.root / 'safe-path'
        self.bin.mkdir()
        self.expected = {}
        for name in ('var/mobile/Library/Preferences/com.crctdd.memtrim.plist',
                     'var/mobile/Library/Preferences/com.12233sjjs.relaxtune.plist',
                     'var/mobile/Library/MemTrim/existing-state.bin'):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            b = plistlib.dumps({'enabled': False, 'custom': [1, 7, '保留'], 'deep': True}, fmt=plistlib.FMT_BINARY)
            p.write_bytes(b); p.chmod(0o640)
            self.expected[p] = (b, 0o640)
        daemon = self.root / gate.DAEMON
        daemon.parent.mkdir(parents=True)
        shutil.copy2(gate.ROOT / 'layout' / gate.DAEMON, daemon)
        for name in ('mkdir', 'chown', 'chmod', 'rm'):
            self.shim(self.bin / name, name)
        # Both probes are executable regular files in the fixture, so the
        # original absolute fallback /bin/launchctl CANNOT be selected.
        for name in ('bin/launchctl', 'usr/bin/launchctl'):
            self.shim(self.root / name, 'launchctl')
        self.shim(self.root / 'usr/libexec/memtrimd', 'memtrimd')
        self.shim(self.root / gate.HELPER, 'prepare')
        for name, facts in gate.ACTIVE_SCRIPTS.items():
            original = gate.ROOT / 'layout/DEBIAN' / name
            gate.check_file(original, facts)  # Refuse ANY changed script before running it.
            data = original.read_text()
            assert data.count("mt_prefix=''") == 1
            transformed = data.replace("mt_prefix=''", 'mt_prefix=' + shlex.quote(str(self.root)), 1)
            assert transformed != data and transformed.count(str(self.root)) == 1
            script = self.root / ('fixture-' + name)
            script.write_text(transformed)
            self.scripts[name] = script
        self.preflight()

    def shim(self, path, command):
        path.parent.mkdir(parents=True, exist_ok=True)
        text = ('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' ' +
                shlex.quote(str(HERE)) + ' --fixture-worker ' + command + ' "$@"\n')
        path.write_text(text)
        path.chmod(0o700)
        self.mocks[path] = text

    def preflight(self):
        # Recheck before EVERY execution, not just after fixture construction.
        for p, expected in self.mocks.items():
            assert p.is_file() and not p.is_symlink() and os.access(p, os.X_OK)
            assert p.read_text() == expected, 'Safe fixture command was modified'
        for name, script in self.scripts.items():
            data = (gate.ROOT / 'layout/DEBIAN' / name).read_text()
            gate.check_file(gate.ROOT / 'layout/DEBIAN' / name, gate.ACTIVE_SCRIPTS[name])
            assert script.read_text() == data.replace("mt_prefix=''", 'mt_prefix=' + shlex.quote(str(self.root)), 1)
        assert self.bin.resolve().parent == self.root

    def run(self, script, action=None, foreground=True, fail=''):
        self.preflight()
        self.log.write_text('')
        env = dict(PATH=str(self.bin), MT_ROOT=str(self.root), MT_LOG=str(self.log),
                   MT_FOREGROUND='1' if foreground else '0', MT_FAIL=fail, PYTHONDONTWRITEBYTECODE='1')
        command = ['/bin/sh', str(self.scripts[script])]
        if action is not None: command.append(action)
        result = subprocess.run(command, cwd=self.root, env=env, capture_output=True, text=True, timeout=120)
        events = [json.loads(line) for line in self.log.read_text().splitlines()]
        for p, (data, mode) in self.expected.items():
            assert p.read_bytes() == data and stat.S_IMODE(p.stat().st_mode) == mode, 'Preferences/runtime state must be preserved'
        return result, events

    def close(self):
        self.temp.cleanup()

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.addCleanup(self.h.close)

    def configure(self, foreground=True, fail=''):
        return self.h.run('postinst', 'configure', foreground, fail)

    def test_configure_foreground(self):
        result, events = self.configure()
        self.assertEqual(result.returncode, 0, result.stderr)
        root = str(self.h.root)
        self.assertEqual(events, [
            ['launchctl', 'print', 'user/foreground'],
            ['prepare', 'mock-mobile', root + '/var/mobile/Library/MemTrim'],
            ['launchctl', 'bootout', 'user/foreground/' + gate.LABEL],
            ['launchctl', 'bootout', 'system/' + gate.LABEL],
            ['memtrimd', '--configure'], ['chmod', '644', root + '/' + gate.DAEMON],
            ['launchctl', 'bootstrap', 'user/foreground', root + '/' + gate.DAEMON],
            ['launchctl', 'print', 'user/foreground/' + gate.LABEL],
            ['launchctl', 'kickstart', 'user/foreground/' + gate.LABEL]])
        self.assertEqual(stat.S_IMODE((self.h.root / 'var/mobile/Library/MemTrim').stat().st_mode), 0o700)

    def test_configure_system_fallback(self):
        result, events = self.configure(False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(['launchctl', 'bootout', 'user/foreground/' + gate.LABEL], events)
        self.assertEqual(events[-1], ['launchctl', 'kickstart', 'system/' + gate.LABEL])
        self.assertEqual(events[-3][1:3], ['bootstrap', 'system'])

    def test_configure_repeated_is_idempotent(self):
        first, events = self.configure()
        second, again = self.configure()
        self.assertEqual((first.returncode, second.returncode), (0, 0))
        self.assertEqual(events, again)

    def test_upgrade_then_configure(self):
        self.assertEqual(self.configure()[0].returncode, 0)
        removed, events = self.h.run('prerm', 'upgrade')
        self.assertEqual(removed.returncode, 0)
        self.assertEqual(len(events), 3)
        self.assertEqual(self.configure()[0].returncode, 0)

    def test_bootout_failures_are_tolerated(self):
        result, events = self.configure(fail='bootout')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(events[-1][1], 'kickstart')

    def test_path_escape_rejected_before_mutation(self):
        for value in ('/tmp/not-the-fixture', str(self.h.root / '..' / 'outside'), '.', str(self.h.root)):
            with self.subTest(path=value), self.assertRaises(ValueError):
                below(self.h.root, value)

    def test_symlink_escape_rejected(self):
        target = self.h.root / 'outside-link'
        target.symlink_to(self.h.root.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            below(self.h.root, str(target / 'victim'))

    def test_original_script_is_never_the_executed_path(self):
        for name, path in self.h.scripts.items():
            self.assertIn(self.h.root, path.parents)
            self.assertNotEqual(path.read_bytes(), (gate.ROOT / 'layout/DEBIAN' / name).read_bytes())
        self.assertTrue((self.h.root / 'usr/libexec/memtrimd').read_bytes().startswith(b'#!/bin/sh'))

    def test_missing_mock_refused_before_shell(self):
        (self.h.root / 'usr/bin/launchctl').unlink()
        with self.assertRaises(AssertionError):
            self.configure()

    def test_modified_fixture_refused_before_shell(self):
        path = self.h.scripts['postinst']
        path.write_text(path.read_text() + '\nrm -rf /\n')
        with self.assertRaises(AssertionError):
            self.configure()


    def test_prepare_failure_keeps_existing_service(self):
        state = self.h.root / 'state.json'
        state.write_text('true')
        result, events = self.configure(fail='prepare')
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(json.loads(state.read_text()))
        self.assertEqual(events, [['launchctl', 'print', 'user/foreground'],
            ['prepare', 'mock-mobile', str(self.h.root / 'var/mobile/Library/MemTrim')]])

    def test_no_root_runtime_shell_mutators(self):
        result, events = self.configure()
        self.assertEqual(result.returncode, 0)
        runtime = str(self.h.root / 'var/mobile/Library/MemTrim')
        self.assertFalse(any(e[0] in ('mkdir', 'chown', 'rm') for e in events))
        self.assertFalse(any(e[0] == 'chmod' and e[-1] == runtime for e in events))
        self.assertEqual([e for e in events if e[0] == 'chmod'],
                         [['chmod', '644', str(self.h.root / gate.DAEMON)]])

    def test_missing_prepare_mock_refused_before_shell(self):
        (self.h.root / gate.HELPER).unlink()
        with self.assertRaises(AssertionError):
            self.configure()

    def test_all_mutator_shims_reject_external_paths(self):
        with patch.dict(os.environ, MT_ROOT=str(self.h.root), MT_LOG=str(self.h.log), MT_FAIL=''):
            for name, args in (('mkdir', ['-p', '/outside-fixture']),
                               ('chown', ['501:501', '/outside-fixture']),
                               ('chmod', ['700', '/outside-fixture']),
                               ('rm', ['-rf', '/outside-fixture'])):
                with self.subTest(command=name), self.assertRaises(ValueError):
                    worker(name, args)
        self.assertFalse(self.h.log.exists())

    def test_prepare_mock_rejects_arguments(self):
        with patch.dict(os.environ, MT_ROOT=str(self.h.root), MT_LOG=str(self.h.log), MT_FAIL=''):
            with self.assertRaises(AssertionError):
                worker('prepare', ['/arbitrary-path'])
        self.assertFalse(self.h.log.exists())


def add_test(name, body):
    body.__name__ = 'test_' + name
    setattr(LifecycleTests, body.__name__, body)

for action in ('remove', 'upgrade', 'deconfigure'):
    for foreground in (True, False):
        def removal(self, a=action, fg=foreground):
            result, events = self.h.run('prerm', a, fg)
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = [['launchctl', 'print', 'user/foreground']]
            if fg: expected.append(['launchctl', 'bootout', 'user/foreground/' + gate.LABEL])
            expected.append(['launchctl', 'bootout', 'system/' + gate.LABEL])
            self.assertEqual(events, expected)
        add_test(action + ('_foreground' if foreground else '_system'), removal)

for script, action in (('postinst', None), ('postinst', 'remove'), ('postinst', 'abort-upgrade'),
                       ('prerm', None), ('prerm', 'configure'), ('prerm', 'failed-upgrade')):
    def noop(self, s=script, a=action):
        result, events = self.h.run(s, a)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(events, [])
    add_test(script + '_noop_' + str(action).replace('-', '_'), noop)

for fail in ('prepare', 'chmod', 'configure', 'bootstrap', 'registration', 'kickstart'):
    def failure(self, f=fail):
        result, events = self.configure(fail=f)
        self.assertNotEqual(result.returncode, 0)
        if f != 'kickstart':
            self.assertFalse(any(e[:2] == ['launchctl', 'kickstart'] for e in events))
        if f in ('prepare', 'chmod', 'configure'):
            self.assertFalse(any(e[:2] == ['launchctl', 'bootstrap'] for e in events))
        if f == 'prepare':
            self.assertFalse(any(e[:2] == ['launchctl', 'bootout'] or e[0] == 'memtrimd' for e in events))
        if f == 'registration':
            self.assertIn('service was not registered', result.stderr)
    add_test('fail_' + fail, failure)

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--fixture-worker':
        try:
            sys.exit(worker(sys.argv[2], sys.argv[3:]))
        except (ValueError, AssertionError, OSError) as error:
            print('fixture refused: ' + str(error), file=sys.stderr)
            sys.exit(90)
    unittest.main(verbosity=2)
