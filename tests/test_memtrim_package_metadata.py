#!/usr/bin/env python3
"""Inspect actual DEB tar headers (never infer installed owners from git/-x).
All new MemTrim payload uses root:wheel 0:0; original donor 501:20 is provenance.
"""
from pathlib import Path
import argparse, copy, io, subprocess, tarfile
import test_memtrim_integration as fixed

HELPER='usr/libexec/RelaxTuneMemTrimPrepare'

def records(deb, control=False):
    raw=subprocess.check_output(['dpkg-deb','--ctrl-tarfile' if control else '--fsys-tarfile',str(deb)])
    out={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:*') as t:
        for m in t:
            p=m.name.removeprefix('./').rstrip('/')
            assert p not in out and not Path(p).is_absolute() and '..' not in Path(p).parts, ('Unsafe or duplicate archive path',p)
            assert m.isfile() or m.isdir(), ('Links/devices forbidden',p)
            out[p]=dict(uid=m.uid,gid=m.gid,mode=m.mode,type='file' if m.isfile() else 'dir',data=t.extractfile(m).read() if m.isfile() else None)
    return out

def check(payload,control):
    assert fixed.ENTRY not in payload, 'Standalone MemTrim entry forbidden'
    for p,m in payload.items():
        assert m['type'] in ('file','dir'), ('Bad payload type',p)
        assert (m['uid'],m['gid'])==(0,0), ('Installed numeric ownership must be root0:0',p)
        assert not m['mode'] & 0o6022, ('setuid/setgid or group/world writable payload',p)
    expected=dict(fixed.ACTIVE);expected[HELPER]=None
    for p,facts in expected.items():
        m=payload[p];assert m['type']=='file', ('Missing required regular file',p)
        if facts:
            size,digest,mode=facts
            assert (len(m['data']),fixed.digest(m['data']),m['mode'])==(size,digest,mode), ('Donor bytes/mode changed',p)
        else:
            assert m['mode']==0o755 and m['data'][:4] in (b'\xca\xfe\xba\xbe',b'\xcf\xfa\xed\xfe'), 'Invalid non-setuid helper'
    assert {p for p,m in control.items() if m['type']=='file'}=={'control','postinst','prerm'}, 'Unexpected maintainer files'
    for p,m in control.items():
        assert (m['uid'],m['gid'])==(0,0), ('Maintainer numeric owner must be0:0',p)
        assert not m['mode'] & 0o6022, ('Unsafe maintainer mode',p)
    for p,facts in fixed.ACTIVE_SCRIPTS.items():
        m=control[p];size,digest,mode=facts
        assert (len(m['data']),fixed.digest(m['data']),m['mode'])==(size,digest,mode), ('Unreviewed active script',p)

def controls(payload,control):
    variants=[]
    def add(name,mutation):
        a,b=copy.deepcopy(payload),copy.deepcopy(control);mutation(a,b);variants.append((name,a,b))
    donor=next(iter(fixed.ACTIVE))
    add('donor-mobile-owner',lambda a,b:a[donor].update(uid=501,gid=20))
    add('helper-setuid',lambda a,b:a[HELPER].update(mode=0o4755))
    add('helper-group-writable',lambda a,b:a[HELPER].update(mode=0o775))
    add('donor-symlink-type',lambda a,b:a[donor].update(type='symlink'))
    add('missing-helper',lambda a,b:a.pop(HELPER))
    add('standalone-entry',lambda a,b:a.update({fixed.ENTRY:dict(uid=0,gid=0,mode=0o644,type='file',data=b'bad')}))
    add('postinst-mobile-owner',lambda a,b:b['postinst'].update(uid=501,gid=20))
    add('unreviewed-postinst',lambda a,b:b['postinst'].update(data=b'#!/bin/sh\nexit 0\n'))
    add('unexpected-maintainer',lambda a,b:b.update({'postrm':dict(uid=0,gid=0,mode=0o755,type='file',data=b'bad')}))
    for name,a,b in variants:
        try:check(a,b)
        except (AssertionError,KeyError):print('PASS metadata negative control:',name)
        else:raise AssertionError(('Metadata mutation escaped',name))
    return len(variants)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('deb',type=Path);args=parser.parse_args()
    payload,control=records(args.deb),records(args.deb,True);check(payload,control)
    n=controls(payload,control)
    print(f'PASS actual DEB numeric owners/types/modes/scripts and {n} metadata negative controls; static only')
if __name__=='__main__':main()
