#!/usr/bin/env python3
"""Validate current full removal, then execute historical gates only on exact .20 projection."""
from pathlib import Path
import subprocess,sys,tempfile
import remove_high_refresh_scope as removal
R=Path(__file__).resolve().parents[1]
removal.audit(R)
with tempfile.TemporaryDirectory(prefix='relaxtune-legacy-removal-') as tmp:
    old=removal.project_020(R,Path(tmp)/'repo')
    for gate in ('runtime_trim_scope.py','lazy_network_scope.py'):
        subprocess.run([sys.executable,str(old/'tools'/gate)],cwd=old,check=True)
print('PASS: current removal scope and fixed .19/.20 historical scopes in isolated projection; no runtime claim')
