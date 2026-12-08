#!/usr/bin/env python3
"""Exact .18 -> .19 lazy-network transforms, never learn expected source hashes."""
from pathlib import Path
import hashlib
from runtime_trim_scope import audited_original as runtime_trim_original

BASELINE_COMMIT = '15d7d06b7dd8d81da7a9b57d738def72c7d60c5d'
PINS = {
    'Tweak.x': '4315db4720affb603b4cab0cd00ed6609994864f8d1ef8de61e61ac37832bd9c',
    'Network.x': 'd4c9889108d4d2e4a4f35572473a6b49566b9847f8e3d54be09252b76b527ce4',
    'Settings.h': 'a7d42cdeb7dd24328ff369fbb29e4d8a907ae646790030c8f985aa7e7043a855',
}

def replace_once(text, old, new):
    assert text.count(old) == 1, ('Missing/duplicated exact transform anchor', old)
    return text.replace(old, new, 1)

APP_INSTALLER = '''// Installation is process-lifetime only: turning a feature off leaves an
// existing hook in place, whose replacement still checks the current settings.
void RTInstallAppNetworkHooksIfNeeded(void) {
    if (RTSpringBoard || !RTShouldLoadAppHooks() ||
        [NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.apple.springboard"] ||
        !atomic_load(&RTEnabled) || !atomic_load(&RTNetwork)) return;
    bool expected = false;
    if (atomic_compare_exchange_strong(&RTAppNetworkHooksInstalled, &expected, true)) {
        %init(RTApps);
    }
}
'''
SOCKET_INSTALLER = '''void RTInstallSocketHookIfNeeded(void) {
    if (!RTShouldLoadAppHooks() ||
        [NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.apple.springboard"] ||
        !atomic_load(&RTEnabled) || !atomic_load(&RTTCPNoDelay)) return;
    bool expected = false;
    if (!atomic_compare_exchange_strong(&RTSocketHookInstalled, &expected, true)) return;
    void *symbol = dlsym(RTLD_DEFAULT, "socket");
    if (!symbol) {
        atomic_store(&RTSocketHookInstalled, false);
        return;
    }
    MSHookFunction(symbol, (void *)&RTSocket, (void **)&RTOriginalSocket);
}
'''

def transform(name, data):
    assert hashlib.sha256(data).hexdigest() == PINS[name], 'Pinned .18 source drift: ' + name
    text = data.decode()
    if name == 'Settings.h':
        text = replace_once(text, 'void RTRefreshRateDidChange(void);\n',
            'void RTRefreshRateDidChange(void);\nvoid RTInstallAppNetworkHooksIfNeeded(void);\nvoid RTInstallSocketHookIfNeeded(void);\n')
    elif name == 'Tweak.x':
        text = replace_once(text, 'static int RTRespringToken = -1;\n',
            'static int RTRespringToken = -1;\nstatic atomic_bool RTAppNetworkHooksInstalled = false;\n')
        text = replace_once(text, '        RTLoadSettings();\n        if (RTSpringBoard) RTRefreshRateDidChange();',
            '        RTLoadSettings();\n        if (!RTSpringBoard && RTShouldLoadAppHooks()) {\n            RTInstallAppNetworkHooksIfNeeded();\n            RTInstallSocketHookIfNeeded();\n        }\n        if (RTSpringBoard) RTRefreshRateDidChange();')
        text = replace_once(text, '%end\n%end\n\n\n%ctor {', '%end\n%end\n\n' + APP_INSTALLER + '\n%ctor {')
        text = replace_once(text, '        } else {\n            %init(RTApps);\n        }',
            '        } else {\n            RTInstallAppNetworkHooksIfNeeded();\n            RTInstallSocketHookIfNeeded();\n        }')
    elif name == 'Network.x':
        text = replace_once(text, 'static int (*RTOriginalSocket)(int, int, int);\n',
            'static int (*RTOriginalSocket)(int, int, int);\nstatic atomic_bool RTSocketHookInstalled = false;\n')
        text = replace_once(text, '%ctor {', SOCKET_INSTALLER + '\n%ctor {')
        text = replace_once(text, '        void *symbol = dlsym(RTLD_DEFAULT, "socket");\n        if (symbol) MSHookFunction(symbol, (void *)&RTSocket, (void **)&RTOriginalSocket);',
            '        RTInstallSocketHookIfNeeded();')
    return text.encode()

def audited_original(root, path):
    root = Path(root)
    name = Path(path).name
    assert path == 'src/' + name and name in PINS
    baseline = original_baseline(root, name)
    actual = runtime_trim_original(root, path)
    assert actual == transform(name, baseline), 'Outside exact .19 lazy-install transform: ' + path
    return baseline

def original_baseline(root, name):
    # Every supported isolated fixture carries the exact pinned baseline files;
    # never depend on a Git worktree or silently borrow another root's inputs.
    data = (Path(root) / 'tests/lazy_network_baseline' / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == PINS[name], 'Pinned baseline blob mismatch: ' + name
    return data

def audit(root):
    for name in PINS:
        audited_original(root, 'src/' + name)

if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    audit(root)
    controls = [('Tweak.x', b'!atomic_load(&RTNetwork)', b'false'),
                ('Tweak.x', b'if (atomic_compare_exchange_strong', b'if (true || atomic_compare_exchange_strong'),
                ('Network.x', b'!atomic_load(&RTTCPNoDelay)', b'false'),
                ('Network.x', b'atomic_store(&RTSocketHookInstalled, false);', b'(void)0;'),
                ('Network.x', b'&RTOriginalSocket', b'NULL'),
                ('Settings.h', b'void RTInstallSocketHookIfNeeded(void);', b'void RTInstallSocketHookIfNeeded(int);')]
    for name, old, new in controls:
        actual = runtime_trim_original(root, 'src/' + name)
        assert actual.count(old) == 1
        assert actual.replace(old, new, 1) != transform(name, (root / 'tests/lazy_network_baseline' / name).read_bytes())
    print('PASS: pinned .18 input, exact .19 three-file transform; 6 semantic near-miss controls rejected')
