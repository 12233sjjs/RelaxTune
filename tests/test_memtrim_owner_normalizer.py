#!/usr/bin/env python3
"""Portable owner canonicalizer tests; no iOS code, extraction or launchctl."""
from pathlib import Path
import copy, hashlib, importlib.util, io, subprocess, sys, tarfile, tempfile, unittest
ROOT=Path(__file__).resolve().parents[1]
TOOL=ROOT/'tools/memtrim/normalize_package_owners.py'
spec=importlib.util.spec_from_file_location('normalizer',TOOL)
n=importlib.util.module_from_spec(spec);spec.loader.exec_module(n)

def archive(items):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode='w:',format=tarfile.PAX_FORMAT) as t:
        for name,kind,uid,gid,mode,data,link in items:
            m=tarfile.TarInfo(name);m.type=kind;m.uid=uid;m.gid=gid
            m.uname='root' if uid else 'keep-root';m.gname='wheel' if gid else 'keep-group'
            m.mode=mode;m.mtime=1700000123.125;m.linkname=link
            m.devmajor=7 if kind==tarfile.CHRTYPE else 0;m.devminor=9 if kind==tarfile.CHRTYPE else 0
            m.pax_headers={'atime':'123.500','comment':'unchanged metadata'}
            m.size=len(data)
            t.addfile(m,io.BytesIO(data) if data else None)
    return out.getvalue()

def ar(entries):
    out=bytearray(b'!<arch>\n')
    for name,data in entries:
        member_name=name+'/' if len(name)<16 else name
        h=member_name.ljust(16)+'1700000000'.ljust(12)+'501'.ljust(6)+'20'.ljust(6)+'100644'.ljust(8)+str(len(data)).ljust(10)+'`\n'
        out+=h.encode()+data
        if len(data)%2:out+=b'\n'
    return bytes(out)

ITEMS=[('.',tarfile.DIRTYPE,501,20,0o755,b'',''),
       ('./donor',tarfile.REGTYPE,501,20,0o755,b'\x00original\xffbytes',''),
       ('./root',tarfile.REGTYPE,0,0,0o640,b'baseline',''),
       ('./long/'+('x'*120),tarfile.REGTYPE,501,20,0o600,b'long filename',''),
       ('./symbolic',tarfile.SYMTYPE,501,20,0o777,b'','donor'),
       ('./hard',tarfile.LNKTYPE,501,20,0o644,b'','./donor'),
       ('./device',tarfile.CHRTYPE,501,20,0o600,b'',''),
       ('./pipe',tarfile.FIFOTYPE,501,20,0o620,b'','')]
CONTROL=[('.',tarfile.DIRTYPE,501,20,0o755,b'',''),
         ('control',tarfile.REGTYPE,501,20,0o644,b'Package: fixture\n',''),
         ('postinst',tarfile.REGTYPE,501,20,0o755,b'#!/bin/sh\nexit 0\n','')]

def package(kind='gz',items=ITEMS,version=b'2.0\n'):
    ext={'gz':'.gz','xz':'.xz','bz2':'.bz2','lzma':'.lzma','tar':''}[kind]
    return ar([('debian-binary',version),('control.tar'+ext,n.pack(archive(CONTROL),kind)),
               ('data.tar'+ext,n.pack(archive(items),kind)),('opaque',b'KEEP!')])

class Tests(unittest.TestCase):
    def verify(self,kind):
        raw=package(kind);result,report=n.normalize_bytes(raw)
        before,after=n.read_ar(raw),n.read_ar(result)
        self.assertEqual([e[0] for e in before],[e[0] for e in after])
        for old,new in zip(before,after):
            self.assertEqual(old[1][:48]+old[1][58:],new[1][:48]+new[1][58:])
            if old[0].startswith(('data.tar','control.tar')):
                a=n.tar_members(n.unpack(old[2],kind));b=n.tar_members(n.unpack(new[2],kind))
                self.assertEqual(len(a),len(b))
                for (x,xd),(y,yd) in zip(a,b):
                    self.assertEqual(xd,yd);self.assertEqual((y.uid,y.gid),(0,0))
                    self.assertEqual((y.uname,y.gname),('keep-root','keep-group') if (x.uid,x.gid)==(0,0) else ('root','wheel'))
                    for key in ('name','mode','size','mtime','type','linkname','devmajor','devminor'):
                        self.assertEqual(getattr(x,key),getattr(y,key),key)
                    for key,value in x.pax_headers.items():
                        if key not in n.OWNER:self.assertEqual(y.pax_headers[key],value)
            else:self.assertEqual(old,new)
        twice,_=n.normalize_bytes(result);self.assertEqual(twice,result)
        self.assertEqual(report['input_sha256'],hashlib.sha256(raw).hexdigest())
    def test_gzip(self):self.verify('gz')
    def test_xz(self):self.verify('xz')
    def test_bzip2(self):self.verify('bz2')
    def test_lzma(self):self.verify('lzma')
    def test_uncompressed(self):self.verify('tar')
    def test_traversal(self):
        for name in ('../escape','./a/../../b','/absolute'):
            with self.subTest(name=name),self.assertRaises(n.InvalidPackage):n.normalize_bytes(package(items=[(name,*ITEMS[1][1:])]))
    def test_duplicate_canonical_path(self):
        with self.assertRaises(n.InvalidPackage):n.normalize_bytes(package(items=[ITEMS[1],('donor',*ITEMS[1][1:])]))
    def test_duplicate_root(self):
        with self.assertRaises(n.InvalidPackage):n.normalize_bytes(package(items=[ITEMS[0],('./',*ITEMS[0][1:])]))
    def test_invalid_ar(self):
        for raw in (b'not ar',package()[:-1],package().replace(b'`\n',b'xx',1)):
            with self.subTest(raw=raw[:8]),self.assertRaises(n.InvalidPackage):n.normalize_bytes(raw)
    def test_bad_version_and_missing_tar(self):
        for raw in (package(version=b'1.0\n'),ar([('debian-binary',b'2.0\n')])):
            with self.assertRaises(n.InvalidPackage):n.normalize_bytes(raw)
    def test_unsupported_compression(self):
        raw=ar([('debian-binary',b'2.0\n'),('control.tar',archive(CONTROL)),('data.tar.zst',b'bad')])
        with self.assertRaises(n.InvalidPackage):n.normalize_bytes(raw)
    def test_invalid_tar(self):
        raw=ar([('debian-binary',b'2.0\n'),('control.tar',archive(CONTROL)),('data.tar',b'bad')])
        with self.assertRaises(n.InvalidPackage):n.normalize_bytes(raw)
    def test_atomic_cli_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'in.deb';dest=Path(tmp)/'out.deb';raw=package();p.write_bytes(raw);p.chmod(0o640)
            r=subprocess.run([sys.executable,str(TOOL),str(p),'-o',str(dest)],capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(p.read_bytes(),raw)
            self.assertTrue(Path(str(dest)+'.owners.json').is_file());self.assertEqual(dest.stat().st_mode&0o777,0o640)
            r=subprocess.run([sys.executable,str(TOOL),str(dest)],capture_output=True);self.assertEqual(r.returncode,0,r.stderr)
            saved=dest.read_bytes();p.write_bytes(b'invalid')
            r=subprocess.run([sys.executable,str(TOOL),str(p),'-o',str(dest)],capture_output=True)
            self.assertNotEqual(r.returncode,0);self.assertEqual(dest.read_bytes(),saved)

if __name__=='__main__':unittest.main(verbosity=2)
