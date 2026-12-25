import io,json,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import factory,heritage_baseline as b,heritage_recovery as r

APP=b'''import json,sys,zipfile
from pathlib import Path
try:
    p=Path(sys.argv[1]);out=Path(sys.argv[3]);data=json.loads(p.read_bytes())
    if data!={'correct':True} or out.exists():raise ValueError()
    with out.open('xb') as f:
        with zipfile.ZipFile(f,'w') as z:z.writestr('Proof.json',json.dumps({'exact':'ok'}))
except (OSError,ValueError,TypeError):sys.exit(2)
sys.exit(3)
'''
TEST=b'''import unittest,json
from pathlib import Path
class Tests(unittest.TestCase):
    def test_exact_input(self):self.assertEqual(json.loads(Path('exemple.json').read_text()),{'correct':True})
'''
def pack(items):
    o=io.BytesIO()
    with zipfile.ZipFile(o,'w') as z:
        for n,v in items.items():z.writestr(n,v)
    return o.getvalue()

def fixture():
    prefix='TEST/'
    ident='SYNTHETIC-V1';inner=pack({prefix+'app.py':APP,prefix+'test_app.py':TEST,prefix+'exemple.json':b'{"correct":true}',prefix+'README.txt':'Synthetic fixture'})
    prof={'app':'app.py','fixture':'exemple.json','report_members':['Proof.json'],'tests':1,'inner_sha256':r.sha(inner)}
    receipt={'produit':ident,'archive_sha256':r.sha(inner),'commande':['app.py','exemple.json','--sortie'],'sorties':['Proof.json'],'tests':1,'refuses_ecrasement':True}
    outer=pack({'synthetic.zip':inner,'RECETTE-LINUX.json':json.dumps(receipt)})
    return ident,outer,prof

class BaselineTests(unittest.TestCase):
    def test_dependency_wheels_fail_closed_and_never_execute_setup(self):
        import stat
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();dest=root/'deps';dest.mkdir()
            raw=pack({'pkg/__init__.py':b'READY=1','pkg-1.dist-info/METADATA':b'Name: pkg\nVersion: 1\n'})
            spec={'pkg.whl':('https://files.pythonhosted.org/packages/pkg.whl',len(raw),r.sha(raw))}
            with patch.object(b,'WHEEL_LOCK',spec):
                b.unpack_dependency('pkg.whl',raw,dest)
                self.assertEqual((dest/'pkg/__init__.py').read_bytes(),b'READY=1')
                with self.assertRaises((ValueError,FileExistsError)):b.unpack_dependency('pkg.whl',raw,dest)
                with self.assertRaises(ValueError):b.unpack_dependency('pkg.whl',raw[:-1]+b'x',dest)
            for i,bad in enumerate(('../escape.py','/absolute.py','other.pth','bad/CON.txt','bad/back\\slash.py')):
                # zipfile normalizes backslashes in ZipInfo on Windows.
                # Preserve the actual malformed member in both ZIP headers.
                if '\\' in bad:
                    safe=bad.replace('\\','/')
                    current=pack({safe:b'forbidden'}).replace(safe.encode(),bad.encode())
                else:current=pack({bad:b'forbidden'})
                invalid={'pkg.whl':('https://files.pythonhosted.org/packages/pkg.whl',len(current),r.sha(current))}
                with patch.object(b,'WHEEL_LOCK',invalid),self.assertRaises(ValueError):b.unpack_dependency('pkg.whl',current,dest)
            self.assertFalse((root/'escape.py').exists())
    def test_dependency_profiles_exact_requirements_no_arbitrary_install(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();work=root/'product';guard=root/'offline';work.mkdir();guard.mkdir();req=work/'requirements.txt';req.write_text('unknown==1',encoding='utf8')
            with patch.object(b,'verified_wheel') as fetch:
                with self.assertRaises(ValueError):b.prepare_dependencies('CADRES-TIRAGE-V1',work,root,guard,{},root/'cache')
                with self.assertRaises(ValueError):b.prepare_dependencies('OTHER-V1',work,root,guard,{},root/'cache')
                fetch.assert_not_called()
    @unittest.skipUnless(os.environ.get('GITHUB_ACTIONS')=='true','CI exact official wheel replay')
    def test_pypdf_exact_official_wheel_private_import(self):
        # Independent native runner receives one 410 kB pinned wheel. Never installs globally.
        from heritage_qualification import child_env
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();work=root/'product';work.mkdir();guard=root/'offline';guard.mkdir();(guard/'sitecustomize.py').write_bytes(b.GUARD)
            (work/'requirements.txt').write_text('pypdf==6.21.4',encoding='utf8');env=child_env(root);env['PYTHONPATH']=str(guard)
            b.prepare_dependencies('CADRES-TIRAGE-V1',work,root,guard,env,root/'wheel-cache')
            cache=root/'wheel-cache'/'pypdf-6.21.4-py3-none-any.whl';self.assertEqual(r.sha(cache.read_bytes()),b.WHEEL_LOCK[cache.name][2]);self.assertTrue((root/'verified-deps'/'pypdf').is_dir());self.assertNotIn(str(root/'verified-deps'),str(os.environ.get('PYTHONPATH','')))
            raw=cache.read_bytes();self.assertEqual(b.verified_wheel(cache.name,cache.parent),raw)
            cache.write_bytes(b'changed')
            with self.assertRaises(ValueError):b.verified_wheel(cache.name,cache.parent)
            self.assertEqual(cache.read_bytes(),b'changed')
    @unittest.skipUnless(os.environ.get('GITHUB_ACTIONS')=='true','CI exact official wheels')
    def test_native_and_transitive_dependencies_are_isolated(self):
        from heritage_qualification import child_env
        if os.name!='nt' or __import__('sys').version_info[:2]!=(3,12):self.skipTest('Windows CPython 3.12 factory runtime')
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();cache=root/'wheel-cache'
            for i,ident in enumerate(('FORMULES-PROTEGEES-V1','COUVERTURE-POLICES-V1','DIFF-VISUEL-V1')):
                case=root/str(i);work=case/'product';guard=case/'offline';work.mkdir(parents=True);guard.mkdir();(guard/'sitecustomize.py').write_bytes(b.GUARD)
                (work/'requirements.txt').write_text(b.DEPENDENCY_PROFILES[ident][0],encoding='utf8');env=child_env(case);env['PYTHONPATH']=str(guard)
                b.prepare_dependencies(ident,work,case,guard,env,cache)
                self.assertTrue((case/'verified-deps').is_dir())
            self.assertEqual(len(list(cache.glob('*.whl'))),4)
    def test_exact_origin_and_replay(self):
        ident,raw,prof=fixture()
        with patch.object(b,'PROFILES',{ident:prof}):
            candidate=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
            self.assertEqual(candidate,b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate))
            result=b.qualify(candidate,ident,factory.inspect_members,factory.privacy_gate)
            self.assertEqual(result['tests_run'],1);self.assertEqual(result['checks'],5)
            self.assertTrue(result['baseline_only']);self.assertFalse(result['payment_enabled'])
            self.assertEqual(result['windows'],os.name=='nt')
            with zipfile.ZipFile(io.BytesIO(candidate)) as z:
                self.assertEqual(z.read('app.py'),APP)
                self.assertEqual(json.loads(z.read('FLUX-FILIATION.json'))['original_sha256'],r.sha(raw))
            with self.assertRaises(ValueError):b.build(raw,ident,'0'*64,factory.inspect_members,factory.privacy_gate)
    def test_directory_archive_exact_replay_and_new_output_guard(self):
        import subprocess,sys
        app=b'''import argparse,json,sys,zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--dossier',type=Path,required=True);p.add_argument('--lot',action='append',required=True);p.add_argument('--sortie',type=Path,required=True);a=p.parse_args()
try:
    data=json.loads((a.dossier/'records.json').read_bytes())
    if data!={'correct':True} or not a.lot or a.sortie.exists():raise ValueError()
    with a.sortie.open('xb') as f:
        with zipfile.ZipFile(f,'w') as z:z.writestr('Proof.json',json.dumps({'lots':a.lot}))
except (OSError,ValueError,TypeError):sys.exit(2)
sys.exit(3)
'''
        test=TEST.replace(b"exemple.json",b"exemple/records.json")
        ident='SYNTHETIC-DIR';inner=pack({'fixture/app.py':app,'fixture/test_app.py':test,'fixture/exemple/records.json':b'{"correct":true}'})
        command=['app.py','--dossier','exemple','--lot','L1','--sortie'];prof={'app':'app.py','fixture':'exemple','report_members':['Proof.json'],'tests':1,'inner_sha256':r.sha(inner),'directory_args':[['--lot','L1']],'command':command};receipt={'produit':ident,'archive_sha256':r.sha(inner),'commande':command,'sorties':['Proof.json'],'tests':1,'refuses_ecrasement':True};raw=pack({'synthetic.zip':inner,'RECETTE-LINUX.json':json.dumps(receipt)})
        with patch.object(b,'PROFILES',{ident:prof}):
            candidate=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate);proof=b.qualify(candidate,ident,factory.inspect_members,factory.privacy_gate);self.assertEqual((proof['tests_run'],proof['checks']),(1,5));self.assertFalse(proof['payment_enabled'])
            with tempfile.TemporaryDirectory() as d:
                root=Path(d).resolve()
                with zipfile.ZipFile(io.BytesIO(candidate)) as z:z.extractall(root)
                fixture=root/'exemple';before=b.fixture_digest(fixture,prof);out=root/'new.zip';launcher=[sys.executable,str(root/'FLUX-LANCER.py')]
                proc=subprocess.run(launcher,input=str(fixture)+'\nL2,L3\n'+str(out)+'\n',text=True,capture_output=True,timeout=10);self.assertEqual(proc.returncode,3)
                with zipfile.ZipFile(out) as z:self.assertEqual(json.loads(z.read('Proof.json')),{'lots':['L2','L3']})
                inside=fixture/'forbidden.zip';proc=subprocess.run(launcher,input=str(fixture)+'\nL1\n'+str(inside)+'\n',text=True,capture_output=True,timeout=10);self.assertEqual(proc.returncode,2);self.assertFalse(inside.exists());self.assertEqual(b.fixture_digest(fixture,prof),before)
    def test_original_shell_replay_keeps_exact_script_and_native_launcher(self):
        shell=b'#!/bin/sh\nset -eu\nexec python3 -B "$(dirname "$0")/app.py" "$@"\n'
        test=b'''import subprocess,unittest,tempfile
from pathlib import Path
class Original(unittest.TestCase):
    def test_original_launcher(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'rapport avec espaces.zip';cmd=['sh','demarrer.sh','exemple.json','--sortie',str(out)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,3);self.assertTrue(out.is_file())
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
'''
        ident='SYNTHETIC-SHELL';inner=pack({'fixture/app.py':APP,'fixture/test_app.py':test,'fixture/exemple.json':b'{"correct":true}','fixture/demarrer.sh':shell})
        command=['app.py','exemple.json','--sortie'];prof={'app':'app.py','fixture':'exemple.json','report_members':['Proof.json'],'tests':1,'inner_sha256':r.sha(inner),'shell_replay_sha256':r.sha(shell)};receipt={'produit':ident,'archive_sha256':r.sha(inner),'commande':command,'sorties':['Proof.json'],'tests':1,'refuses_ecrasement':True};raw=pack({'synthetic.zip':inner,'RECETTE-LINUX.json':json.dumps(receipt)})
        path_before=os.environ.get('PATH');before=dict(os.environ)
        with patch.object(b,'PROFILES',{ident:prof}):
            candidate=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate);proof=b.qualify(candidate,ident,factory.inspect_members,factory.privacy_gate);self.assertEqual((proof['tests_run'],proof['checks']),(1,5));self.assertFalse(proof['payment_enabled'])
            with zipfile.ZipFile(io.BytesIO(candidate)) as z:self.assertEqual(z.read('demarrer.sh'),shell);self.assertEqual(z.read('test_app.py'),test)
            with tempfile.TemporaryDirectory() as d:
                root=Path(d);(root/'demarrer.sh').write_bytes(b'tamper')
                with self.assertRaises(ValueError):b.shell_replay_environment(prof,root,root,{})
        self.assertEqual(os.environ.get('PATH'),path_before);self.assertEqual(dict(os.environ),before)
    def test_exact_fsync_fix_keeps_original_and_version(self):
        ident,raw,prof=fixture()
        original=APP+b"\n# "+b.FSYNC_OLD+b"\n"
        revised=APP+b"\n# "+b.FSYNC_NEW+b"\n"
        prefix='TEST/'
        inner=pack({prefix+'app.py':original,prefix+'test_app.py':TEST,prefix+'exemple.json':b'{"correct":true}',prefix+'README.txt':'Synthetic fixture'})
        prof['inner_sha256']=r.sha(inner)
        receipt={'produit':ident,'archive_sha256':r.sha(inner),'commande':['app.py','exemple.json','--sortie'],'sorties':['Proof.json'],'tests':1,'refuses_ecrasement':True}
        raw=pack({'synthetic.zip':inner,'RECETTE-LINUX.json':json.dumps(receipt)})
        with patch.object(b,'PROFILES',{ident:prof}),patch.object(b,'FSYNC_REVISIONS',{ident:(r.sha(original),r.sha(revised))}):
            v1=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
            v2=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate,2)
            self.assertNotEqual(v1,v2)
            with zipfile.ZipFile(io.BytesIO(v1)) as z1,zipfile.ZipFile(io.BytesIO(v2)) as z2:
                self.assertEqual(z1.read('app.py'),original);self.assertEqual(z2.read('app.py'),revised)
                self.assertEqual(z1.read('test_app.py'),z2.read('test_app.py'))
                self.assertEqual(json.loads(z2.read('FLUX-REVISION.json'))['original_sha256'],r.sha(original))
                self.assertEqual(json.loads(z2.read('FLUX-FILIATION.json'))['revision'],'baseline-2')
            self.assertEqual(b.qualify(v2,ident,factory.inspect_members,factory.privacy_gate)['checks'],5)
            with self.assertRaises(ValueError):b.patch_fsync(ident,original+b'x')
    def test_deterministic_order_exact_revision(self):
        import subprocess,sys
        ident,raw,prof=fixture()
        original=APP.replace(b"json.dumps({'exact':'ok'})",b"json.dumps(exclusions)").replace(b"    with out.open",b"    ids={'R1','R2','R3','R4'}; "+b.ORDER_OLD+b"\n    with out.open")
        revised=original.replace(b.ORDER_OLD,b.ORDER_NEW)
        prefix='TEST/'
        inner=pack({prefix+'app.py':original,prefix+'test_app.py':TEST,prefix+'exemple.json':b'{"correct":true}',prefix+'README.txt':'Synthetic fixture'})
        prof['inner_sha256']=r.sha(inner)
        receipt={'produit':ident,'archive_sha256':r.sha(inner),'commande':['app.py','exemple.json','--sortie'],'sorties':['Proof.json'],'tests':1,'refuses_ecrasement':True}
        raw=pack({'synthetic.zip':inner,'RECETTE-LINUX.json':json.dumps(receipt)})
        with patch.object(b,'PROFILES',{ident:prof}),patch.object(b,'ORDER_BASELINE_ID',ident),patch.object(b,'ORDER_ORIGINAL_SHA',r.sha(original)),patch.object(b,'ORDER_CORRECTED_SHA',r.sha(revised)):
            self.assertEqual(b.expected_revision(ident),4)
            v1=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
            v4=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate,4)
            with zipfile.ZipFile(io.BytesIO(v1)) as z1,zipfile.ZipFile(io.BytesIO(v4)) as z4:
                self.assertEqual(z1.read('app.py'),original);self.assertEqual(z4.read('app.py'),revised)
                self.assertEqual(z1.read('test_app.py'),z4.read('test_app.py'));self.assertEqual(json.loads(z4.read('FLUX-FILIATION.json'))['revision'],'baseline-4')
            with self.assertRaises(ValueError):b.patch_order(ident,original+b'x')
            with tempfile.TemporaryDirectory() as td:
                root=Path(td);app=root/'app.py';inp=root/'input.json';inp.write_bytes(b'{"correct":true}');outputs=[]
                for src in (original,revised):
                    app.write_bytes(src);got=[]
                    for seed in range(8):
                        dest=root/f'report-{len(outputs)}-{seed}.zip';proc=subprocess.run([sys.executable,str(app),str(inp),'--sortie',str(dest)],env=dict(os.environ,PYTHONHASHSEED=str(seed)),capture_output=True,timeout=10)
                        self.assertEqual(proc.returncode,3,proc.stderr)
                        with zipfile.ZipFile(dest) as z:got.append(z.read('Proof.json'))
                    outputs.append(got)
                self.assertGreater(len(set(outputs[0])),1);self.assertEqual(len(set(outputs[1])),1)
                self.assertTrue(all(json.loads(v)==json.loads(outputs[1][0]) for v in outputs[0]))
            self.assertEqual(b.qualify(v4,ident,factory.inspect_members,factory.privacy_gate)['checks'],5)

    def test_timezone_revision_portable_no_host_iana(self):
        import struct,calendar
        # Synthetic TZif fixture with independent seasonal UTC offsets. No network.
        transitions=[calendar.timegm((2026,3,29,1,0,0)),calendar.timegm((2026,10,25,1,0,0))]
        tzif=b"TZif"+b"\0"*16+struct.pack(">6l",0,0,0,2,2,9)+struct.pack(">2l",*transitions)+b"\x01\x00"+struct.pack(">lBB",3600,0,0)+struct.pack(">lBB",7200,1,4)+b"CET\0CEST\0"
        dist='tzdata-2026.6.dist-info/'
        wheel_members={'tzdata/__init__.py':b'__version__="2026.6"','tzdata/zoneinfo/__init__.py':b'','tzdata/zoneinfo/Europe/__init__.py':b'','tzdata/zoneinfo/Europe/Paris':tzif,dist+'licenses/LICENSE':b'fixture licence',dist+'licenses/licenses/LICENSE_APACHE':b'fixture licence',dist+'METADATA':b'Name: tzdata\nVersion: 2026.6\n'}
        wheel=pack(wheel_members);ident,_,prof=fixture()
        original=APP;test=TEST+b'\n    def test_iana(self):\n        from datetime import datetime\n        from zoneinfo import ZoneInfo\n        self.assertEqual(datetime(2026,7,1,tzinfo=ZoneInfo("Europe/Paris")).utcoffset().total_seconds(),7200)\n'
        inner=pack({'TEST/app.py':original,'TEST/test_app.py':test,'TEST/exemple.json':b'{"correct":true}'})
        prof.update(inner_sha256=r.sha(inner),tests=2)
        receipt={'produit':ident,'archive_sha256':r.sha(inner),'commande':['app.py','exemple.json','--sortie'],'sorties':['Proof.json'],'tests':2,'refuses_ecrasement':True}
        raw=pack({'fixture.zip':inner,'RECETTE-LINUX.json':json.dumps(receipt)});expected=r.sha(raw)
        with tempfile.TemporaryDirectory() as td,patch.object(b,'PROFILES',{ident:prof}),patch.multiple(b,TZ_BASELINE_ID=ident,TZ_BASELINE_ORIGINAL=expected),patch.dict(b.WHEEL_LOCK,{b.TZ_BASELINE_WHEEL:('https://files.pythonhosted.org/fixture',len(wheel),r.sha(wheel))}),patch.object(b,'verified_wheel',return_value=wheel):
            v1=b.build(raw,ident,expected,factory.inspect_members,factory.privacy_gate,1)
            v3=b.build(raw,ident,expected,factory.inspect_members,factory.privacy_gate,3,Path(td))
            self.assertEqual(v3,b.build(raw,ident,expected,factory.inspect_members,factory.privacy_gate,3,Path(td)))
            self.assertEqual(b.expected_revision(ident),3)
            with zipfile.ZipFile(io.BytesIO(v1)) as a,zipfile.ZipFile(io.BytesIO(v3)) as c:
                for name in a.namelist():
                    if name!='FLUX-FILIATION.json':self.assertEqual(a.read(name),c.read(name))
                for name,value in wheel_members.items():self.assertEqual(c.read(name),value)
                self.assertEqual(json.loads(c.read('FLUX-REVISION.json'))['wheel_sha256'],r.sha(wheel))
            proof=b.qualify(v3,ident,factory.inspect_members,factory.privacy_gate)
            self.assertEqual(proof['tests_run'],2);self.assertEqual(proof['checks'],5);self.assertFalse(proof['payment_enabled'])
            with self.assertRaisesRegex(ValueError,'identity'):
                b.timezone_baseline_members(ident,'0'*64,{},Path(td),factory.inspect_members,factory.privacy_gate)
            with self.assertRaisesRegex(ValueError,'collision'):
                b.timezone_baseline_members(ident,expected,{'tzdata/__init__.py':b'existing'},Path(td),factory.inspect_members,factory.privacy_gate)
            with patch.object(b,'verified_wheel',return_value=wheel+b'bad'),self.assertRaisesRegex(ValueError,'checksum'):
                b.timezone_baseline_members(ident,expected,{},Path(td),factory.inspect_members,factory.privacy_gate)
        self.assertEqual(r.sha(raw),expected)

    @unittest.skipUnless(os.name=='nt','Windows file handle semantics')
    def test_windows_fsync_requires_writable_handle(self):
        with tempfile.TemporaryDirectory() as td:
            q=Path(td)/'report.zip';q.write_bytes(b'complete')
            with q.open('rb') as f:
                with self.assertRaises(OSError):os.fsync(f.fileno())
            with q.open('r+b') as f:os.fsync(f.fileno())
            self.assertEqual(q.read_bytes(),b'complete')
    def test_refuses_bad_receipt(self):
        ident,raw,prof=fixture()
        with patch.object(b,'PROFILES',{ident:{**prof,'tests':2}}):
            with self.assertRaises(ValueError):b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
    def test_refuses_missing_test(self):
        ident,raw,prof=fixture()
        with patch.object(b,'PROFILES',{ident:prof}):
            candidate=b.build(raw,ident,r.sha(raw),factory.inspect_members,factory.privacy_gate)
        with patch.object(b,'PROFILES',{ident:{**prof,'tests':2}}):
            with self.assertRaises(ValueError):b.qualify(candidate,ident,factory.inspect_members,factory.privacy_gate)
    def test_exact_repair_summary_excludes_unregistered_or_changed_candidates(self):
        import factory_control as control,archive_key_windows as keys,zlib
        fsync='CHUTES-V1';dependency='CADRES-TIRAGE-V1';other='SYNTHETIC-V1'
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();stage=root/'private'/'heritage-recovery';(stage/'originals').mkdir(parents=True);(stage/'baseline').mkdir()
            rows={};registered={};profiles={}
            for ident,rev in ((fsync,2),(dependency,1),(other,1)):
                original=('original'+ident).encode();candidate=('candidate'+ident).encode()
                (stage/'originals'/(ident+'.zip')).write_bytes(original);b.revision_path(stage,ident,rev).write_bytes(candidate)
                profiles[ident]={'tests':2};registered[ident]=r.sha(original)
                rows[ident]={'status':'baseline_passed','windows':True,'payment_enabled':False,'candidate_revision':rev,'dependency_rechecked':ident==dependency,'original_sha256':r.sha(original),'candidate_sha256':r.sha(candidate),'tests_run':2,'tests_ms':12,'launcher_ms':10,'checks':5}
            with patch.object(b,'PROFILES',profiles),patch.object(b,'read_status',return_value=rows),patch.object(r,'registry',return_value=registered),patch.object(control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(keys,'private_path',side_effect=lambda p:p),patch.object(keys,'bounded',side_effect=lambda p,size:p.read_bytes()):
                got=b.snapshot(root,1000);self.assertEqual(got['passed'],3);self.assertFalse(got['tz'])
                with patch.object(b,'TZ_BASELINE_ID',other):
                    rows[other]['candidate_revision']=3
                    b.revision_path(stage,other,3).write_bytes(('candidate'+other).encode())
                    self.assertTrue(b.snapshot(root,1000)['tz'])
                    rows[other]['candidate_revision']=1
                self.assertFalse(got['order'])
                with patch.object(b,'ORDER_BASELINE_ID',other):
                    rows[other]['candidate_revision']=4
                    b.revision_path(stage,other,4).write_bytes(('candidate'+other).encode())
                    self.assertTrue(b.snapshot(root,1000)['order'])
                    b.revision_path(stage,other,4).write_bytes(b'tampered')
                    self.assertFalse(b.snapshot(root,1000)['order'])
                rows[other]['candidate_revision']=1
                self.assertEqual(got['repairs'],[1<<sorted(b.FSYNC_REVISIONS).index(fsync),1<<sorted(b.DEPENDENCY_PROFILES).index(dependency)])
                self.assertLessEqual(len(zlib.compress(json.dumps(got,separators=(',',':')).encode(),9)),446)
                registered[fsync]='0'*64
                b.revision_path(stage,dependency,1).write_bytes(b'tampered')
                got=b.snapshot(root,1000);self.assertEqual(got['passed'],1);self.assertEqual(got['repairs'],[0,0])

    @unittest.skipUnless(os.name=='nt','Windows private verification')
    def test_previous_success_is_preserved_when_exact_repair_is_requalified(self):
        import factory_control as control
        ident,raw,prof=fixture()
        for repair in ('fsync','dependency','timezone'):
            with self.subTest(repair=repair),tempfile.TemporaryDirectory() as td:
                root=Path(td).resolve();state=root/'data';state.mkdir();stage=root/'private'/'heritage-recovery';orig=stage/'originals';orig.mkdir(parents=True);src=orig/(ident+'.zip');src.write_bytes(raw)
                candidate=b'unchanged private candidate';dest=b.revision_path(stage,ident,1);dest.parent.mkdir();dest.write_bytes(candidate)
                first={'status':'baseline_passed','windows':True,'payment_enabled':False,'candidate_revision':1,'original_sha256':r.sha(raw),'candidate_sha256':r.sha(candidate),'tests_run':1,'tests_ms':12,'launcher_ms':10,'checks':5,'updated_at':1}
                control.atomic_json(state/'heritage-baseline-status.json',{'revision':1,'products':{ident:first}})
                new=candidate if repair=='dependency' else b'corrected private candidate'
                proof={**first,'candidate_sha256':r.sha(new),'candidate_revision':1 if repair=='dependency' else 3 if repair=='timezone' else 2};proof.pop('status');proof.pop('updated_at')
                with patch.object(b,'PROFILES',{ident:prof}),patch.object(b,'DEPENDENCY_PROFILES',{ident:None} if repair=='dependency' else {}),patch.object(b,'FSYNC_REVISIONS',{ident:None} if repair=='fsync' else {}),patch.object(b,'TZ_BASELINE_ID',ident if repair=='timezone' else b.TZ_BASELINE_ID),patch.object(r,'registry',return_value={ident:r.sha(raw)}),patch.object(control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(control,'resource_snapshot',return_value={'available_memory_bytes':4*control.GIB,'disk_free_bytes':4*control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}),patch.object(b,'build',return_value=new) as build,patch.object(b,'qualify',return_value=proof) as qualify:
                    b.tick(state,root,control.defaults(),factory.inspect_members,factory.privacy_gate)
                    result=b.read_status(state)[ident];self.assertEqual(result['status'],'baseline_passed');self.assertEqual(result['previous_baseline'],first)
                    self.assertEqual(result['candidate_revision'],1 if repair=='dependency' else 3 if repair=='timezone' else 2)
                    self.assertEqual(dest.read_bytes(),candidate);self.assertEqual(src.read_bytes(),raw)
                    if repair=='dependency':self.assertTrue(result['dependency_rechecked'])
                    else:self.assertEqual(b.revision_path(stage,ident,3 if repair=='timezone' else 2).read_bytes(),new)
                    b.tick(state,root,control.defaults(),factory.inspect_members,factory.privacy_gate)
                    build.assert_called_once();qualify.assert_called_once()

    @unittest.skipUnless(os.name=='nt','Windows private verification')
    def test_private_stage_no_clobber(self):
        import factory_control as control
        ident,raw,prof=fixture()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();state=root/'data';state.mkdir();stage=root/'private'/'heritage-recovery';orig=stage/'originals';orig.mkdir(parents=True);src=orig/(ident+'.zip');src.write_bytes(raw)
            with patch.object(b,'PROFILES',{ident:prof}),patch.object(r,'registry',return_value={ident:r.sha(raw)}),patch.object(control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(control,'resource_snapshot',return_value={'available_memory_bytes':4*control.GIB,'disk_free_bytes':4*control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                b.tick(state,root,control.defaults(),factory.inspect_members,factory.privacy_gate)
                result=b.read_status(state)[ident];self.assertEqual(result['status'],'baseline_passed')
                dst=stage/'baseline'/(ident+'-baseline1.zip')
                self.assertEqual(r.sha(dst.read_bytes()),result['candidate_sha256']);self.assertEqual(src.read_bytes(),raw)
                self.assertEqual(b.snapshot(state,result['updated_at'])['passed'],1)
                dst.write_bytes(b'changed')
                self.assertEqual(b.snapshot(state,result['updated_at'])['passed'],0)
                b.tick(state,root,control.defaults(),factory.inspect_members,factory.privacy_gate)
                self.assertEqual(dst.read_bytes(),b'changed');self.assertEqual(b.read_status(state)[ident]['status'],'review_required')
