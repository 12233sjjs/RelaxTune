#!/usr/bin/env python3
"""Deliberately tamper and rehash to test semantic boundaries, not stale signatures."""
from pathlib import Path
import json,struct
from localize_preferences import patch,translations,ORIGINAL_SHA
from verify_preferences import check_binary

from codesign_util import rehash,verify
from macho_inspect import slices,Mach
ROOT=Path(__file__).resolve().parent
original=(ROOT.parent.parent/'third_party/fakeclockup/original-preferences.bin').read_bytes()
localized,report=patch(original);pairs=translations();rows=report['strings']
sub,base,size=slices(original)[0];m=Mach(original,base)
first=rows[0];cf=first['cfstring_file_offset'];data=first['storage_file_offset']
section=lambda name:next(s for s in m.sections if s['name']==name)
results=[]
def reject(label,mutate):
    binary=bytearray(localized);mutate(binary);rehash(binary);verify(binary)
    try:check_binary(original,bytes(binary),pairs)
    except (AssertionError,UnicodeError,ValueError,KeyError,StopIteration):
        results.append({'control':label,'signature_pages_valid':True,'rejected':True});return
    raise AssertionError(('Mutation survived',label))
def byteflip(offset):return lambda b:b.__setitem__(offset,b[offset]^1)
def integer(offset,delta):return lambda b:struct.pack_into('<Q',b,offset,struct.unpack_from('<Q',b,offset)[0]+delta)
reject('executable instruction changed',byteflip(base+section('__text')['off']))
reject('selector name changed',byteflip(base+section('__objc_methname')['off']))
reject('original C string changed',byteflip(base+section('__cstring')['off']))
reject('translated UTF16 content changed',byteflip(data))
reject('Unicode terminator removed',byteflip(data+first['utf16_units']*2))
reject('Unicode length shortened',integer(cf+24,-1))
reject('CFString ISA binding changed',integer(cf,1))
reject('CFString data-pointer chain bit changed',integer(cf+16,1<<51))
reject('CFString target moved',integer(cf+16,2))
reject('CFString Unicode flag removed',lambda b:struct.pack_into('<Q',b,cf+8,0x7c8))
reject('unused header padding changed',byteflip(base+0x3000))
# Non-UI preference key duration must retain its original text and record.
non_ui=next(s for s,t in m.cs.items() if t=='@duration')
reject('non-UI preference key record changed',integer(base+m.off(non_ui)+24,1))
# Refuse a non-pinned donor even if its own hashes are valid.
wrong=bytearray(original);wrong[base+section('__text')['off']]^=1;rehash(wrong);verify(wrong)
try:patch(bytes(wrong))
except AssertionError:results.append({'control':'non-pinned donor rejected','signature_pages_valid':True,'rejected':True})
else:raise AssertionError('Unexpected donor accepted')
assert check_binary(original,localized,pairs)['actual_constants']==94
summary={'status':'PASS','positive_roundtrip':True,'negative_controls':len(results),'all_negative_controls_rejected':True,'controls':results}
# Results are printed for CI; no source tree writes.
print(json.dumps(summary,indent=2))
