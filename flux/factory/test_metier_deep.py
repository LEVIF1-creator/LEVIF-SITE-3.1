import io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import metier_deep as md
import heritage_extended as ext
import heritage_recovery as recovery
import factory

class TestQualification(unittest.TestCase):
    def test_exact_profiles_and_register(self):
        registered=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'))
        self.assertEqual(len(md.PROFILES),15)
        for key,p in md.PROFILES.items():
            self.assertEqual(registered[p['id']],p['sha'])
            with self.assertRaisesRegex(ValueError,'original SHA mismatch'):md.build(b'tampered',key,factory.inspect_members,factory.privacy_gate)

    def test_immutable_candidate_and_member_check(self):
        out=io.BytesIO()
        source=b'print("temporary CI fixture")\n'
        with zipfile.ZipFile(out,'w') as z:z.writestr('folder/f.py',source)
        raw=out.getvalue();digest=recovery.sha(raw)
        profile={**md.PROFILES['location'],'id':'CI-ONLY','sha':digest,'members':{'folder/f.py':recovery.sha(source)}}
        with patch.dict(md.PROFILES,{'location':profile}),patch.object(recovery,'registry',return_value={'CI-ONLY':digest}):
            candidate=md.build(raw,'location',factory.inspect_members,factory.privacy_gate)
            self.assertEqual(candidate,md.build(raw,'location',factory.inspect_members,factory.privacy_gate))
            with zipfile.ZipFile(io.BytesIO(candidate)) as z:
                self.assertEqual(z.read('f.py'),source)
                self.assertEqual(json.loads(z.read('FLUX-FILIATION.json'))['original_sha256'],digest)
                self.assertIn('FLUX-START-WINDOWS.bat',z.namelist())
            profile['members']['folder/f.py']='0'*64
            with self.assertRaisesRegex(ValueError,'member SHA mismatch'):md.build(raw,'location',factory.inspect_members,factory.privacy_gate)

    def test_explicit_newline_preserves_csv_and_exact_lineage(self):
        import csv,os
        source=b'def write_new(path,text):\n    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,encoding="utf-8",delete=False) as f:\n        tmp=Path(f.name);f.write(text);f.flush();os.fsync(f.fileno())\n    os.link(tmp,path);tmp.unlink()\n'
        corrected=source.replace(md.OLD_NEWLINE,md.NEW_NEWLINE)
        with patch.dict(md.NEWLINE_FIXES,{'accueil':('loisirs.py',recovery.sha(corrected))}):
            self.assertEqual(md.fix_member('accueil','loisirs.py',source),corrected)
            with self.assertRaisesRegex(ValueError,'newline patch integrity'):
                md.fix_member('accueil','loisirs.py',source+b'# changed')
            with self.assertRaisesRegex(ValueError,'unexpected newline patch source'):
                md.fix_member('accueil','loisirs.py',corrected)
        def writer(data):
            namespace={'Path':Path,'tempfile':tempfile,'os':os};exec(data,namespace);return namespace['write_new']
        actual=tempfile.NamedTemporaryFile
        def windows_default(*args,**kwargs):
            kwargs.setdefault('newline','\r\n')
            return actual(*args,**kwargs)
        with tempfile.TemporaryDirectory() as d:
            before=Path(d)/'before.csv';after=Path(d)/'after.csv'
            with patch.object(tempfile,'NamedTemporaryFile',side_effect=windows_default):
                writer(source)(before,'id;value\r\nA;1\r\n')
                writer(corrected)(after,'id;value\r\nA;1\r\n')
            self.assertEqual(before.read_bytes(),b'id;value\r\r\nA;1\r\r\n')
            self.assertEqual(after.read_bytes(),b'id;value\r\nA;1\r\n')
            with after.open(newline='') as f:self.assertEqual(list(csv.reader(f,delimiter=';')),[['id','value'],['A','1']])
        self.assertEqual(md.revision('fonds'),'metier-deep1')
        for name,(filename,digest) in md.NEWLINE_FIXES.items():
            self.assertEqual(md.revision(name),'metier-deep2')
            self.assertEqual(md.candidate_members(name)[filename],digest)

    def test_fair_queue_one_attempt(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);calls=[]
            def run(label):
                def action(*a):calls.append(label);return True
                return action
            with patch.object(ext,'tick',side_effect=run('extended')),patch.object(ext.baseline,'tick',side_effect=run('baseline')),patch.object(md,'tick',side_effect=run('metier_deep')):
                for _ in range(6):self.assertTrue(ext.run_fair(root,root,{},None,None))
            self.assertEqual(calls,['extended','baseline','metier_deep']*2)

    def test_empty_queue_does_not_block_existing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'heritage-quality-turn.json').write_text('{"last":"baseline"}')
            calls=[]
            def action(label,result):
                def f(*a):calls.append(label);return result
                return f
            with patch.object(ext,'tick',side_effect=action('extended',True)),patch.object(ext.baseline,'tick',side_effect=action('baseline',True)),patch.object(md,'tick',side_effect=action('metier',False)):
                self.assertTrue(ext.run_fair(root,root,{},None,None))
            self.assertEqual(calls,['metier','extended'])

    def test_exact_metadata_only(self):
        import catalog_partition as partition
        import heritage_publication as pub
        name='fonds';p=md.PROFILES[name]
        with patch.object(md,'verified',return_value=[[name,p['sha'],'1'*64,12000,8000,130,6]]):
            row=md.public_metadata(Path('.'),Path('.'))[0]
        self.assertIn(p['id'],pub.PROFILES)
        with patch.object(partition,'__file__',str(Path(recovery.__file__).with_name('catalog_partition.py'))):
            self.assertTrue(partition.valid_historical_evidence(row))
            self.assertFalse(partition.valid_historical_evidence({**row,'occupation_codes':['D1234']}))
            self.assertFalse(partition.valid_historical_evidence({**row,'technical_evidence':{**row['technical_evidence'],'output_rows':1}}))
            self.assertFalse(partition.valid_historical_evidence({**row,'technical_evidence':{**row['technical_evidence'],'historical_revision':'baseline1'}}))
        self.assertFalse(row['payment_enabled'])
        row2={**row,'sha256':'2'*64}
        self.assertEqual(pub.attach([row2],[row]),[row2])
        self.assertEqual(pub.attach([], [row]),[row])

    def test_new_fixture_counts_and_directory_launcher(self):
        for name,(expected,alerts) in {'remises':((5200,3200),3200),'photo':((5160,1320),1080),'bat':((2533,1332),1092),'architecte':((3280,2080),2080),'service':((3330,2580),2130),'projection':((3300,2400),2100)}.items():
            self.assertEqual(md.SPECS[name],expected)
            self.assertEqual(md.ALERT_COUNTS[name],alerts)
            with tempfile.TemporaryDirectory() as d:
                a,b,bad,_,_,n,m=md.workloads.WORKLOADS[name](Path(d))
                self.assertEqual((n,m),expected)
                self.assertEqual(b.is_dir(),name=='bat')
        self.assertIn('Path(values[1]).is_dir()',md.DIRECTORY_LAUNCHER)
        self.assertIn('Path(values[1]).is_file()',md.LAUNCHER)

    def test_json_registry_profiles_and_bounded_launcher(self):
        for name in md.JSON_REPORTS:
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);a,b,bad,_,_,n,m=md.workloads.WORKLOADS[name](root)
                self.assertEqual((n,m),md.SPECS[name])
                source=root/'launcher.py'
                source.write_text(md.JSON_LAUNCHER.format(labels=['a','b','result'],args=['{0}','{1}','{2}'],entry='fixture.py'),encoding='utf8')
                (root/'fixture.py').write_text('from pathlib import Path; import sys; Path(sys.argv[3]).write_text("ok")',encoding='utf8')
                import subprocess,sys
                dst=root/'new.json'
                def run():return subprocess.run([sys.executable,'-X','utf8',str(source)],input=f'{a}\n{b}\n{dst}\n',text=True,capture_output=True,timeout=10)
                self.assertEqual(run().returncode,0);self.assertEqual(dst.read_text(),'ok')
                self.assertEqual(run().returncode,2);self.assertEqual(dst.read_text(),'ok')
                dst.unlink()
                with a.open('wb') as f:f.truncate(8*1024*1024+1)
                self.assertEqual(run().returncode,2);self.assertFalse(dst.exists())

if __name__=='__main__':unittest.main()
