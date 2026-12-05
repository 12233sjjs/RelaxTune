#!/usr/bin/env python3
"""UI-constant-only Chinese overlay for the exact supplied preference binary.
No instructions, methods, selectors, original strings, keys or layout move.
"""
from pathlib import Path
import hashlib,json,re,struct,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'promotion120'))
from macho_inspect import Mach,slices
from codesign_util import verify,rehash
ORIGINAL_SHA='1b5851edd3c934ef92da8def3470b513f7ee055c59e2811b4f132305d8ae18eb'
sha=lambda b:hashlib.sha256(b).hexdigest()
def translations():
    pairs=json.loads((ROOT/'translations.zh-Hans.json').read_text())
    assert len(pairs)==47
    for english,chinese in pairs.items():
        assert re.findall(r'%(?:@|[a-zA-Z])',english)==re.findall(r'%(?:@|[a-zA-Z])',chinese)
        assert '\x00' not in chinese and chinese
    return pairs

def string_records(data,m,mask):
    section=next(s for s in m.sections if s['name']=='__cfstring')
    rows=[]
    for relative in range(0,section['size'],32):
        pos=m.base+section['off']+relative
        isa,flags,pointer,length=struct.unpack_from('<4Q',data,pos)
        target=pointer&mask;off=m.base+m.off(target)
        if flags==0x7c8: text=data[off:off+length].decode('ascii')
        elif flags==0x7d0: text=data[off:off+length*2].decode('utf-16-le')
        else: raise AssertionError(('Unexpected CFString flags',hex(flags)))
        rows.append(dict(pos=pos,isa=isa,flags=flags,pointer=pointer,length=length,target=target,text=text))
    return rows

def pointer_format(data,m):
    cf=next(s for s in m.sections if s['name']=='__cfstring')
    segment_index=next(i for i,s in enumerate(m.segments) if s['vm']<=cf['addr']<s['vm']+s['vms'])
    cmd=next(c for c in m.commands if c[0]==0x80000034)
    off,size=struct.unpack_from('<II',data,m.base+cmd[1]+8)
    starts=struct.unpack_from('<7I',data,m.base+off)[1]
    image=m.base+off+starts
    count=struct.unpack_from('<I',data,image)[0];assert segment_index<count
    rel=struct.unpack_from('<I',data,image+4+segment_index*4)[0];assert rel
    page_size,fmt=struct.unpack_from('<HH',data,image+rel+4)
    assert (m.sub,fmt) in ((0,6),(0x80000002,12))
    return fmt,(1<<36)-1 if fmt==6 else (1<<43)-1

def patch(original):
    assert sha(original)==ORIGINAL_SHA,'Not the pinned, unmodified original preference binary'
    old_signature=verify(original);assert old_signature['code_pages']==52
    result=bytearray(original);pairs=translations();edits=[];reports=[]
    for sub,base,size in slices(original):
        m=Mach(original,base);fmt,mask=pointer_format(original,m)
        text=next(s for s in m.sections if s['name']=='__text')
        seg=next(s for s in m.segments if s['seg']=='__TEXT')
        start=(32+m.szcmd+15)&~15;cursor=start
        assert seg['off']==0 and seg['vm']==0 and seg['prot']&1
        assert text['off']==0x4000 and not any(original[base+start:base+text['off']])
        rows=string_records(original,m,mask)
        original_unicode=next(r for r in rows if r['flags']==0x7d0)
        assert original_unicode['text'].startswith('© '),'Known Unicode ABI reference missing'
        selected={r['text']:r for r in rows if r['text'] in pairs}
        assert selected.keys()==pairs.keys(),('Missing UI text',pairs.keys()-selected.keys())
        assert sum(r['text'] in pairs for r in rows)==len(pairs),'Duplicated UI CFString'
        for english,chinese in pairs.items():
            r=selected[english];encoded=chinese.encode('utf-16-le');units=len(encoded)//2
            assert units==len(chinese) # This mapping contains only BMP code points.
            storage=encoded+b'\0\0'
            assert cursor%2==0 and cursor+len(storage)<=text['off']
            result[base+cursor:base+cursor+len(storage)]=storage
            # The character pointer is an unauthenticated rebase in both formats.
            # ISA can be arm64e authenticated; it is never changed.
            assert r['pointer']>>63==0
            pointer=(r['pointer']&~mask)|cursor
            struct.pack_into('<QQQ',result,r['pos']+8,0x7d0,pointer,units)
            edits.extend([(base+cursor,base+cursor+len(storage)),(r['pos']+8,r['pos']+32)])
            assert (pointer&~mask)==(r['pointer']&~mask)
            assert struct.unpack_from('<Q',result,r['pos'])[0]==r['isa']
            reports.append({'subcpu':sub,'pointer_format':fmt,'english':english,'chinese':chinese,'cfstring_file_offset':r['pos'],'storage_file_offset':base+cursor,'utf16_units':units,'old_pointer':hex(r['pointer']),'new_pointer':hex(pointer)})
            cursor+=len(storage)
        assert cursor<=text['off']
        after=Mach(result,base)
        for a,b in zip(m.sections,after.sections):
            assert a==b,'Section geometry changed'
            if a['name']=='__cfstring' or not a['off']:continue
            assert original[base+a['off']:base+a['off']+a['size']]==result[base+b['off']:base+b['off']+b['size']],a['name']
        reread={r['pos']:r for r in string_records(result,after,mask)}
        for row in rows:
            updated=reread[row['pos']]
            if row['text'] in pairs:assert updated['text']==pairs[row['text']]
            else:assert updated==row,('Non-UI constant changed',row['text'])
    changed_pages=rehash(result)
    for r in changed_pages:edits.append((r['pos'],r['pos']+r['size']))
    after_signature=verify(result)
    assert len(original)==len(result)
    assert after_signature==old_signature,'Signature geometry or non-page metadata changed'
    allowed=bytearray(len(original))
    for start,end in edits:allowed[start:end]=b'\1'*(end-start)
    differences=[i for i,(a,b) in enumerate(zip(original,result)) if a!=b]
    assert all(allowed[i] for i in differences),'Unexpected byte changes'
    report={'status':'PASS_STATIC_UI_CONSTANTS_ONLY','original_sha256':sha(original),'localized_sha256':sha(result),'bytes':len(result),'translations':len(pairs),'slices':len(slices(original)),'translated_constants':len(reports),'changed_bytes':len(differences),'code_pages_verified':after_signature['code_pages'],'special_slots_verified':after_signature['embedded_special_slots'],'instruction_bytes_changed':False,'original_cstrings_changed':False,'dyld_chain_metadata_changed':False,'known_unicode_flags':hex(0x7d0),'allowed_byte_ranges':edits,'signature_page_updates':changed_pages,'strings':reports,'device_tested':False}
    return bytes(result),report

if __name__=='__main__':
    assert len(sys.argv)==4,'usage: localize_preferences.py ORIGINAL OUTPUT REPORT.json'
    data,report=patch(Path(sys.argv[1]).read_bytes())
    Path(sys.argv[2]).write_bytes(data)
    Path(sys.argv[3]).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('status','localized_sha256','translations','translated_constants','code_pages_verified')},ensure_ascii=False))
