#!/bin/sh
# macOS only: compile the ACTUAL Logos output plus the isolated native fixture.
# Invoke after RootHide Theos installation; does not edit source or workflow.
set -eu
cd "$(dirname "$0")/.."
if [ "$(uname -s)" != Darwin ]; then
    echo 'Native completion-handoff tests require macOS; no runtime result produced.' >&2
    exit 2
fi
: "${THEOS:?Set THEOS to the installed RootHide Theos directory}"
test -f "$THEOS/bin/logos.pl"
work="${RT_HANDOFF_WORKDIR:-work/completion-handoff}"
mkdir -p "$work"
baseline=ae4a67e71efa68d1d51c8b42c81d6364f0bd7913
if ! git cat-file -e "$baseline^{commit}" 2>/dev/null; then
    git fetch --no-tags --depth=1 origin "$baseline"
fi
git show "$baseline:src/Animation.x" > "$work/Animation-baseline.x"
# Both sides are historical tests only: the removed settings live in the fixture.
fixture=tests/fixtures/retired_animation
perl "$THEOS/bin/logos.pl" -c generator=internal "$fixture/Animation.x" > "$work/Animation-current.m"
perl "$THEOS/bin/logos.pl" -c generator=internal "$work/Animation-baseline.x" > "$work/Animation-baseline.m"
python3 tests/test_animation_fixture_namespace.py "$work/Animation-current.m" "$work/Animation-baseline.m"
for source in current baseline; do
    clang -Wall -Wextra -Werror -Wno-unused-parameter -Wno-unused-function -fobjc-arc \
        -include tests/animation_fixture_namespace.h \
        -framework Foundation -framework QuartzCore -Itests/stubs -I"$fixture" -Isrc \
        "$work/Animation-$source.m" tests/test_animation_hooks.m "$fixture/Settings.m" \
        -o "$work/test_animation_$source"
done
python3 - "$work" "$baseline" <<'PY'
import json, pathlib, subprocess, sys
work = pathlib.Path(sys.argv[1]).resolve()
results = []
def run(source, arguments, expected):
    command = [str(work / ('test_animation_' + source)), *arguments]
    result = subprocess.run(command, capture_output=True, text=True)
    label = source + '-' + ('default' if not arguments else arguments[0].removeprefix('--'))
    (work / (label + '.stdout.txt')).write_text(result.stdout)
    (work / (label + '.stderr.txt')).write_text(result.stderr)
    print(result.stdout, end='')
    print(result.stderr, end='', file=sys.stderr)
    results.append(dict(source=source, argv=command, expected=expected, returncode=result.returncode))
    (work / 'results.json').write_text(json.dumps(dict(baseline=sys.argv[2], native=True,
        checks=results), indent=2) + '\n')
    if result.returncode != expected:
        raise SystemExit(f'FAIL {label}: expected {expected}, got {result.returncode}; signals/aborts do not reproduce the bug')
    if arguments == ['--probe-completion-handoff']:
        marker = 'REPRODUCED_MISMATCH' if expected == 42 else 'PASS'
        if marker not in result.stdout or 'UNEXPECTED_FAILURE' in result.stdout:
            raise SystemExit(f'FAIL {label}: missing controlled probe signature')
for mode in ([], ['--wake-fallback'], ['--spring-direct'], ['--app-process'],
             ['--probe-spring-direct'], ['--probe-completion-handoff']):
    run('current', mode, 0)
# Never run the full new assertions against old source (which could abort).
# Only this precisely pinned source and known 0.3/0.1 timing mismatch earn 42.
run('baseline', ['--probe-completion-handoff'], 42)
print('PASS: native Logos completion stages; current=0, ae4a67e controlled mismatch=42')
PY
