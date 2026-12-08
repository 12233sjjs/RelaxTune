#!/usr/bin/env python3
"""Focused .24 FCU transition multiplier contract and mutation regression."""
from pathlib import Path
import re, shutil, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
HEADER = SRC / "FCUTransitionPolicy.h"
SOURCE = SRC / "FakeClockUpCompatibility.x"
BASE = ROOT / "tests/fcu_transition_baseline_023.x"

def require(ok, message):
    if not ok: raise AssertionError(message)

def compile_run(header_text, expect_pass, label):
    cc = shutil.which("cc") or shutil.which("clang")
    require(cc, "C11 compiler required")
    with tempfile.TemporaryDirectory(prefix="fcu-transition-") as td:
        d = Path(td); (d / "FCUTransitionPolicy.h").write_text(header_text)
        c = d / "fixture.c"
        c.write_text('''#include <stdio.h>\n#include <math.h>\n#include "FCUTransitionPolicy.h"\nint main(void) {\n float in[]={0.4f,0.65f,1.0f,20.0f};\n float want[]={0.65f,0.65f,1.0f,20.0f};\n for(int i=0;i<4;i++) if(fabsf(RTFCUTransitionMultiplier(in[i])-want[i])>0.00001f) {\n  fprintf(stderr,"ASSERTION_FAILED transition-floor index=%d got=%g want=%g\\n",i,RTFCUTransitionMultiplier(in[i]),want[i]); return 1; }\n return 0; }\n''')
        exe=d/'fixture'; build=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror',c,'-o',exe],capture_output=True,text=True)
        require(build.returncode == 0, label+": compile failure is not a valid mutation kill: "+build.stderr)
        run=subprocess.run([exe],capture_output=True,text=True)
        if expect_pass: require(run.returncode==0,label+": actual helper assertions failed: "+run.stderr)
        else: require(run.returncode==1 and "ASSERTION_FAILED transition-floor" in run.stderr,
                      label+": mutation did not hit targeted runtime assertion")
        return {"name":label,"compiled":True,"executed":True,"passed":expect_pass,"stderr":run.stderr}

def main():
    source=SOURCE.read_text(); header=HEADER.read_text(); base=BASE.read_bytes()
    require(hashlib_sha(BASE)=="68b2c40424725f10c7a5d8e74ab306bb51986732b19d32750c4aa3ff0cab02d6", "fixed .23 source fixture drift")
    expected='''    float duration = (float)[dict[@"duration"] ?: @0.4 floatValue];\n    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n    durationMulti = RTFCUTransitionMultiplier(durationMulti);'''
    require(source.count(expected)==1,"duration validation/fallback must precede one exact lower-bound application")
    require('#import "FCUTransitionPolicy.h"' in source,"actual Logos source must import tested pure helper")
    require("return validatedMultiplier < 0.65f ? 0.65f : validatedMultiplier;" in header,
            "actual helper must implement the .65 lower bound")
    projected=base.replace(b'#import "BalancedPowerPolicy.h"\n',b'#import "BalancedPowerPolicy.h"\n#import "FCUTransitionPolicy.h"\n',1).replace(
      b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n',
      b'    durationMulti = (duration >= 0.001 && duration <= 20) ? duration : 0.4;\n    durationMulti = RTFCUTransitionMultiplier(durationMulti);\n',1)
    require(source.encode()==projected,"current FCU source must be exact fixed .23 + header include + one policy call")
    rows=[compile_run(header,True,"current-native-helper"),
          compile_run(header.replace("validatedMultiplier < 0.65f ? 0.65f : validatedMultiplier", "validatedMultiplier"),False,"identity-helper-mutation"),
          compile_run(header.replace("0.65f ? 0.65f", "0.60f ? 0.60f"),False,"lower-floor-mutation")]
    print("PASS .24 FCU policy: helper boundary 0.4/.65/1/20; exact .23 projection; 2 compile-success targeted kills")
    return rows

def hashlib_sha(path):
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()

if __name__ == "__main__": main()
