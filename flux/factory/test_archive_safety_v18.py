import io, stat, unittest, zipfile
from factory import inspect_members

def archive(names, **kwargs):
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w',**kwargs) as z:
        for name in names:
            z.writestr(name,b'' if isinstance(name,str) and name.endswith('/') else b'x')
    return zipfile.ZipFile(data)
class ArchiveSafety(unittest.TestCase):
    def assert_rejected(self,names):
        with archive(names) as z, self.assertRaises(ValueError):
            inspect_members(z)
    def test_portable(self):
        names=['Dossier/','Dossier/été.txt','README.md','START.bat','app.py']
        with archive(names,compression=zipfile.ZIP_DEFLATED) as z:
            self.assertEqual(inspect_members(z), names)
    def test_traversal_and_devices(self):
        for name in ['../bad','/abs','a//b','a/./b','a/.. /b','C:/bad','a/CON.txt','a/lpt².txt','a/NUL .txt','b.','b ','a:stream','a/\x01bad','a/CONOUT$']:
            with self.subTest(name=name): self.assert_rejected([name])
    def test_raw_backslash_member(self):
        # ZipFile.writestr normalizes backslashes on Windows. Inject the raw
        # name into both ZIP directory records to test identical bytes on all OSes.
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as z:
            z.writestr('a/b', b'x')
        raw = data.getvalue().replace(b'a/b', b'a\\b')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertEqual(z.infolist()[0].orig_filename, 'a\\b')
            with self.assertRaises(ValueError):
                inspect_members(z)
    def test_duplicate_and_aliases(self):
        for names in [['a','A'],['x/a','X/b'],['é','e\u0301'],['x/é/a','x/e\u0301/b'],['a','a/b'],['a/b','a'],['a/','a']]:
            with self.subTest(names=names): self.assert_rejected(names)
    def test_links_and_special_files(self):
        for mode in [stat.S_IFLNK,stat.S_IFIFO,stat.S_IFBLK,stat.S_IFCHR,stat.S_IFSOCK]:
            i=zipfile.ZipInfo('unsafe');i.create_system=3;i.external_attr=(mode|0o644)<<16
            self.assert_rejected([i])
    def test_count_bytes_compression(self):
        with archive(['a','b']) as z:
            with self.assertRaises(ValueError):inspect_members(z,max_members=1)
            with self.assertRaises(ValueError):inspect_members(z,max_uncompressed=1)
        with archive(['a'],compression=zipfile.ZIP_BZIP2) as z:
            with self.assertRaises(ValueError):inspect_members(z)
        with archive([]) as z:
            with self.assertRaises(ValueError):inspect_members(z)

class Inspection(unittest.TestCase):
    def test_hash_and_crc(self):
        import factory, hashlib, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('app.py',b'unique-content')
            raw=p.read_bytes()
            self.assertEqual(factory.inspect(p)['sha256'],hashlib.sha256(raw).hexdigest())
            p.write_bytes(raw.replace(b'unique-content',b'broken-content'))
            with self.assertRaises((ValueError,zipfile.BadZipFile)):
                factory.inspect(p)
    def test_windows_stat_fstat_clock_difference(self):
        import factory, hashlib, tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'
            with zipfile.ZipFile(p,'w') as z:z.writestr('app.py',b'valid')
            expected=hashlib.sha256(p.read_bytes()).hexdigest()
            real_stat=Path.stat
            def divergent_stat(path,*args,**kwargs):
                st=real_stat(path,*args,**kwargs)
                if path!=p:return st
                return SimpleNamespace(st_dev=st.st_dev,st_ino=st.st_ino,
                    st_size=st.st_size,st_mtime_ns=st.st_mtime_ns,
                    st_ctime_ns=st.st_ctime_ns+10000000)
            with patch.object(Path,'stat',divergent_stat):
                self.assertEqual(factory.inspect(p)['sha256'],expected)
    def test_file_replaced_after_member_check(self):
        import factory, tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'
            q=Path(d)/'replacement.zip'
            for path,data in ((p,b'original'),(q,b'changed')):
                with zipfile.ZipFile(path,'w') as z:z.writestr('app.py',data)
            def change(z):
                names=inspect_members(z)
                q.replace(p)
                return names
            # POSIX allows replacing an open file; Windows may reject it earlier.
            with patch('factory.inspect_members',side_effect=change):
                with self.assertRaises((ValueError,PermissionError)):
                    factory.inspect(p)

    def test_quality_archive_change(self):
        import factory, tempfile
        from pathlib import Path
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'archive.zip'
            q=Path(d)/'replacement.zip'
            for path,data in ((p,b'original'),(q,b'changed')):
                with zipfile.ZipFile(path,'w') as z:z.writestr('README.md',data)
            def change(z):
                q.replace(p)
            with patch('factory.privacy_gate',side_effect=change):
                with self.assertRaises((ValueError,PermissionError)):
                    factory.quality(p)



class NestedPrivacy(unittest.TestCase):
    def nested(self,name,data):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr(name,data)
        return buf.getvalue()
    def test_nested_secret_and_path(self):
        import factory
        for name,data in [(".env",b"example"),("a.txt",b"sk_" + b"test_" + b"x"*20),("../bad",b"x")]:
            raw=self.nested("bundle.zip",self.nested(name,data))
            with zipfile.ZipFile(io.BytesIO(raw)) as z,self.assertRaises(ValueError):
                factory.privacy_gate(z)
    def test_renamed_zip_recognized(self):
        import factory
        raw=self.nested("image.bin",self.nested(".env",b"x"))
        with zipfile.ZipFile(io.BytesIO(raw)) as z,self.assertRaises(ValueError):
            factory.privacy_gate(z)
    def test_nested_safe_and_bounded(self):
        import factory
        raw=self.nested("bundle.zip",self.nested("folder/readme.txt",b"Guide"))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:factory.privacy_gate(z)
        raw=self.nested("bundle.zip",self.nested("bundle.zip",self.nested("bundle.zip",self.nested("readme.txt",b"Guide"))))
        with zipfile.ZipFile(io.BytesIO(raw)) as z,self.assertRaises(ValueError):
            factory.privacy_gate(z)

if __name__=='__main__':unittest.main()
