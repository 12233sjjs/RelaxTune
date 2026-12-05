#!/usr/bin/env python3
"""Compile/run the real helper with syscall mocks and a Linux-only mutation control."""
from pathlib import Path
import hashlib
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "installer" / "MemTrimRuntime.c"
HEADER = ROOT / "installer" / "MemTrimRuntime.h"
FIXTURE = ROOT / "tests" / "test_memtrim_runtime.c"
MUTATION_OLD = """    if (count > 1) {
        errno = EPERM;
        return rtFail(\"unexpected supplementary groups\");
    }
"""
MUTATION_NEW = """    if (count != 0) {
        errno = EPERM;
        return rtFail(\"verify supplementary groups\");
    }
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(argv):
    return subprocess.run(argv, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=False)


def compile_fixture(clang, work):
    binary = work / "test_memtrim_runtime"
    result = invoke([clang, "-std=c11", "-Wall", "-Wextra", "-Werror",
                     str(work / "tests" / "test_memtrim_runtime.c"),
                     "-o", str(binary)])
    if result.returncode:
        raise RuntimeError("fixture compile failed\n" + result.stdout + result.stderr)
    return binary


def make_tree(work, helper_text):
    (work / "installer").mkdir(parents=True)
    (work / "tests").mkdir()
    (work / "installer" / "MemTrimRuntime.c").write_text(helper_text)
    shutil.copy2(HEADER, work / "installer" / HEADER.name)
    shutil.copy2(FIXTURE, work / "tests" / FIXTURE.name)


def main():
    clang = shutil.which("clang")
    if not clang:
        raise SystemExit("clang not found")
    originals = {p: digest(p) for p in (HELPER, HEADER, FIXTURE)}
    with tempfile.TemporaryDirectory(prefix="memtrim-runtime-") as tmp:
        work = Path(tmp)
        make_tree(work, HELPER.read_text())
        binary = compile_fixture(clang, work)
        normal = invoke([str(binary)])
        print(normal.stdout, end="")
        if normal.returncode:
            raise SystemExit("native fixture failed\n" + normal.stderr)

        mutated = HELPER.read_text()
        if mutated.count(MUTATION_OLD) != 1:
            raise SystemExit("Linux-only mutation anchor not unique")
        mutated = mutated.replace(MUTATION_OLD, MUTATION_NEW)
        mutant_root = work / "mutant"
        make_tree(mutant_root, mutated)
        mutant_binary = compile_fixture(clang, mutant_root)
        control = invoke([str(mutant_binary)])
        expected = "ASSERTION_FAILED darwin-mobile: result == t->result"
        if control.returncode == 0 or expected not in control.stderr:
            raise SystemExit("mutation control did not fail for Darwin case\n" +
                             control.stdout + control.stderr)
        print("PASS mutation control: restored Linux-only check rejects Darwin [mobileGID]")

    if any(digest(path) != expected for path, expected in originals.items()):
        raise SystemExit("test execution modified a tracked source input")
    print("PASS source immutability")


if __name__ == "__main__":
    main()
