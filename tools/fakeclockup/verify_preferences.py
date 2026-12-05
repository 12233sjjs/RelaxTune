#!/usr/bin/env python3
"""Independent byte-boundary verifier; checks static data, NOT device trust."""
from pathlib import Path
import hashlib,struct,sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'promotion120'))
from macho_inspect import slices,Mach
from codesign_util import verify,directories,digest
sha=lambda b:hashlib.sha256(b).hexdigest()
def check_binary(original,new,pairs):
    assert len(original)==len(new)==237792
    original_parts=slices(original);assert slices(new)==original_parts
    verify(original);v=verify(new);assert v['code_pages']==52
    allowed=bytearray(len(original));strings=[];count=0
    for sub,base,size in original_parts:
        a=Mach(original,base);b=Mach(new,base)
        assert original[base:base+32+a.szcmd]==new[base:base+32+a.szcmd]
        assert a.sections==b.sections and a.segments==b.segments
        for section in a.sections:
            if section['name']=='__cfstring' or not section['off']:continue
            start=base+section['off'];end=start+section['size']
            assert original[start:end]==new[start:end],section['name']
        cf=next(s for s in a.sections if s['name']=='__cfstring')
        text=next(s for s in a.sections if s['name']=='__text')
        mask=(1<<36)-1 if sub==0 else (1<<43)-1
        translated={};intervals=[]
        for off in range(0,cf['size'],32):
            pos=base+cf['off']+off
            old=struct.unpack_from('<4Q',original,pos);current=struct.unpack_from('<4Q',new,pos)
            isa,flag,pointer,length=old;raw=base+a.off(pointer&mask)
            label=original[raw:raw+length].decode('ascii') if flag==0x7c8 else original[raw:raw+length*2].decode('utf-16-le')
            if label not in pairs:assert old==current,('non-UI CFString',label);continue
            assert flag==0x7c8 and current[0]==isa and current[1]==0x7d0
            assert current[2]&~mask==pointer&~mask
            assert pointer>>63==current[2]>>63==0
            dest=current[2]&mask;start=base+dest;end=start+current[3]*2+2
            assert (32+a.szcmd)<=dest and end-base<=text['off'] and not dest%2
            assert not any(original[start:end])
            value=new[start:end-2].decode('utf-16-le')
            assert value==pairs[label] and new[end-2:end]==b'\0\0'
            assert current[3]==len(value.encode('utf-16-le'))//2
            assert label not in translated
            intervals.append((start,end));translated[label]=value
            allowed[start:end]=b'\1'*(end-start);allowed[pos+8:pos+32]=b'\1'*24
        assert translated==pairs
        sorted_ranges=sorted(intervals)
        assert all(x[1]<=y[0] for x,y in zip(sorted_ranges,sorted_ranges[1:]))
        count+=len(translated);strings.append({'subcpu':sub,'translated':translated,'storage_ranges':intervals})
    assert count==94
    old_directories=directories(original);new_directories=directories(new)
    assert old_directories==new_directories
    for cd in new_directories:
        for page in range(cd['ncode']):
            off=cd['off']+cd['hashoff']+page*cd['hs']
            start=cd['base']+(page<<cd['ps']);end=cd['base']+min((page+1)<<cd['ps'],cd['limit'])
            assert new[off:off+cd['hs']]==digest(new[start:end],cd)
            allowed[off:off+cd['hs']]=b'\1'*cd['hs']
    assert all(x==y or allowed[i] for i,(x,y) in enumerate(zip(original,new)))
    return {'status':'PASS_STATIC_ONLY','translations_per_slice':47,'actual_constants':count,'code_pages':v['code_pages'],'embedded_special_slots':v['embedded_special_slots'],'no_instruction_changes':True,'no_non_ui_constants_changed':True,'no_chain_metadata_changed':True,'localized_sha256':sha(new),'strings':strings}

