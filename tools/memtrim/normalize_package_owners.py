#!/usr/bin/env python3
"""Canonicalize Debian tar numeric owners without changing package semantics.
No extraction or executable invocation. Unknown compression/sparse data fail closed.
Only non-root UID/GID members get uid=gid=0 and uname/gname=root/wheel;
existing 0:0 names are retained. All other decoded metadata and file bytes are
verified before an atomic destination replacement. Ar headers/order are retained
except size fields; an existing odd padding byte is reused where applicable.
"""
from __future__ import annotations
import argparse, bz2, copy, gzip, hashlib, io, json, lzma, os
from pathlib import Path
import stat, tarfile, tempfile

class InvalidPackage(ValueError): pass

def require(ok, message):
    if not ok: raise InvalidPackage(message)

def digest(data): return hashlib.sha256(data).hexdigest()

def read_ar(data):
    require(data.startswith(b'!<arch>\n'), 'Not a Debian ar archive')
    out=[]; pos=8; names=set()
    while pos<len(data):
        h=data[pos:pos+60]
        require(len(h)==60 and h[58:60]==b'`\n', 'Invalid ar header')
        try:
            field=h[48:58].decode('ascii').strip()
            require(field.isdigit(), 'Invalid ar member size')
            size=int(field); name=h[:16].decode('ascii').strip().removesuffix('/')
        except (UnicodeError, ValueError) as e: raise InvalidPackage('Invalid ar metadata') from e
        require(name and name not in names and '/' not in name and name not in ('.','..') and '\x00' not in name,
                'Duplicate or unsupported ar name')
        names.add(name); start=pos+60; end=start+size; nextpos=end+(size%2)
        require(nextpos<=len(data), 'Truncated ar member or padding')
        out.append((name,h,data[start:end],data[end:nextpos]));pos=nextpos
    return out

def write_ar(entries):
    out=bytearray(b'!<arch>\n')
    for name,h,data,pad in entries:
        require(len(str(len(data)))<=10, 'Ar member too large')
        out.extend(h[:48]+str(len(data)).ljust(10).encode()+h[58:])
        out.extend(data)
        if len(data)%2: out.extend(pad or b'\n')
    return bytes(out)

def codec(name):
    for suffix,kind in (('.tar.gz','gz'),('.tar.xz','xz'),('.tar.bz2','bz2'),('.tar.lzma','lzma'),('.tar','tar')):
        if name.endswith(suffix): return kind
    raise InvalidPackage('Unsupported tar compression: '+name)

def unpack(data,kind):
    if kind=='gz': return gzip.decompress(data)
    if kind=='xz': return lzma.decompress(data,format=lzma.FORMAT_XZ)
    if kind=='lzma': return lzma.decompress(data,format=lzma.FORMAT_ALONE)
    if kind=='bz2': return bz2.decompress(data)
    return data

def pack(data,kind):
    if kind=='gz':
        out=io.BytesIO()
        with gzip.GzipFile(filename='',mode='wb',fileobj=out,mtime=0,compresslevel=9) as f:f.write(data)
        return out.getvalue()
    if kind=='xz':return lzma.compress(data,format=lzma.FORMAT_XZ)
    if kind=='lzma':return lzma.compress(data,format=lzma.FORMAT_ALONE)
    if kind=='bz2':return bz2.compress(data)
    return data

def safe_name(name):
    require(name and not name.startswith('/') and '\x00' not in name, 'Unsafe tar pathname')
    parts=name.split('/')
    require('..' not in parts, 'Tar traversal forbidden')
    return '/'.join(p for p in parts if p not in ('','.')) or '.'

FIELDS=('name','mode','uid','gid','size','mtime','type','linkname','uname','gname','devmajor','devminor','pax_headers')
OWNER=('uid','gid','uname','gname')
def metadata(m): return {k:copy.deepcopy(getattr(m,k)) for k in FIELDS}

def tar_members(raw):
    require(len(raw)>=1024 and len(raw)%512==0 and raw[-1024:]==b'\0'*1024, 'Invalid tar termination')
    out=[]; seen=set()
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
        for m in archive:
            name=safe_name(m.name)
            require(name not in seen, 'Duplicate tar pathname: '+name);seen.add(name)
            require(m.sparse is None and m.type!=tarfile.GNUTYPE_SPARSE, 'Unsupported sparse tar member')
            content=archive.extractfile(m).read() if m.isfile() else None
            if content is not None:require(len(content)==m.size, 'Truncated regular member')
            out.append((copy.deepcopy(m),content))
    return out

def rewrite_tar(data,kind):
    original=tar_members(unpack(data,kind)); expected=[]; changes=[]
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode='w:',format=tarfile.PAX_FORMAT) as archive:
        for old,content in original:
            m=copy.deepcopy(old)
            if (m.uid,m.gid)!=(0,0):
                changes.append(dict(path=m.name,before={k:getattr(m,k) for k in OWNER}))
                m.uid=m.gid=0;m.uname='root';m.gname='wheel'
                # PAX overrides the legacy owner fields and must agree with them.
                for key in OWNER:
                    if key in m.pax_headers:m.pax_headers[key]=str(getattr(m,key))
            expected.append((metadata(m),content))
            archive.addfile(m,io.BytesIO(content) if content is not None else None)
    encoded=pack(out.getvalue(),kind)
    actual=tar_members(unpack(encoded,kind))
    require(len(actual)==len(expected), 'Tar member count changed')
    for (m,content),(wanted,wanted_content) in zip(actual,expected):
        # tarfile may add mandatory PAX representations of existing long/high
        # precision metadata; preserve all original non-owner PAX values.
        got=metadata(m); gp=got.pop('pax_headers'); wp=wanted.pop('pax_headers')
        require(got==wanted and content==wanted_content, 'Tar bytes or metadata changed: '+m.name)
        require(all(gp.get(k)==v for k,v in wp.items()), 'Original PAX metadata changed: '+m.name)
        allowed={'path','linkpath','size','mtime','uid','gid','uname','gname'}
        require(set(gp)-set(wp)<=allowed, 'Unexpected PAX metadata added')
    return encoded,dict(members=len(actual),regular_files=sum(m.isfile() for m,_ in actual),changed=changes)

def normalize_bytes(raw):
    entries=read_ar(raw); names=[x[0] for x in entries]
    require(names.count('debian-binary')==1, 'Missing Debian version member')
    require(next(x[2] for x in entries if x[0]=='debian-binary')==b'2.0\n', 'Unsupported Debian version')
    for prefix in ('control.tar','data.tar'):
        require(sum(n==prefix or n.startswith(prefix+'.') for n in names)==1, 'Missing/duplicate '+prefix)
    result=[]; report={}
    for name,h,data,pad in entries:
        if name.startswith(('control.tar','data.tar')):
            data,report[name]=rewrite_tar(data,codec(name))
        result.append((name,h,data,pad))
    output=write_ar(result); checked=read_ar(output)
    require([e[0] for e in checked]==names, 'Ar ordering changed')
    for old,new in zip(entries,checked):
        require(old[1][:48]+old[1][58:]==new[1][:48]+new[1][58:], 'Ar metadata changed')
        if old[0] not in report:require(old[2:]==new[2:], 'Opaque ar member changed')
    return output,dict(input_sha256=digest(raw),output_sha256=digest(output),archives=report,
                       verified='all regular bytes and decoded metadata except canonical owners')

def atomic_write(path,data,mode=0o644):
    path=Path(path); fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'.',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.chmod(tmp,mode);os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path)
    p.add_argument('-o','--output',type=Path);p.add_argument('--report',type=Path)
    a=p.parse_args(argv);out=a.output or a.input;report=a.report or Path(str(out)+'.owners.json')
    try:
        require(not a.input.is_symlink() and not out.is_symlink(), 'Symlink package path forbidden')
        require(report.resolve() not in (a.input.resolve(),out.resolve()), 'Report cannot replace package')
        raw=a.input.read_bytes();normalized,details=normalize_bytes(raw)
        atomic_write(out,normalized,stat.S_IMODE(a.input.stat().st_mode))
        atomic_write(report,(json.dumps(details,sort_keys=True,indent=2)+'\n').encode())
        print('PASS owner normalization:',out,'report:',report)
        return 0
    except (InvalidPackage,OSError,tarfile.TarError,lzma.LZMAError,EOFError) as e:
        p.exit(1,'Owner normalization refused: '+str(e)+'\n')
if __name__=='__main__':main()
