import io,json,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import factory,heritage_extended as ext,heritage_core as core,heritage_recovery as recovery,heritage_independent_workloads as workloads

def pack(items):
    o=io.BytesIO()
    with zipfile.ZipFile(o,'w') as z:
        for n,b in items.items():z.writestr(n,b)
    return o.getvalue()

def core_fixture():
    ident='CORE-SYNTHETIC';prof={'id':'synthetic','tests':1,'demo_commands':1,'suite':'produit','prototype':False}
    raw=pack({'PRODUIT.txt':'synthetic','COMMENCER-ICI.md':'Synthetic example only','DEMO-WINDOWS.bat':'@echo off\npython demo_pro.py\n',
              'demo_pro.py':'import json;print(json.dumps({"synthetic":[{"code":0}]}))',
              'produit/tests/test_demo.py':'import unittest\nclass Test(unittest.TestCase):\n def test_example(self): self.assertEqual(1+1,2)\n'})
    return ident,prof,raw

class ExtendedTests(unittest.TestCase):
    def test_exact_core_fixture(self):
        ident,prof,raw=core_fixture()
        with patch.object(core,'PROFILES',{ident:prof}):
            proof=core.qualify(raw,ident,recovery.sha(raw),factory.inspect_members,factory.privacy_gate)
            self.assertEqual((proof['tests_run'],proof['commands_run'],proof['checks']),(1,1,5));self.assertEqual(proof['windows'],os.name=='nt')
            self.assertFalse(proof['payment_enabled'])
            with self.assertRaises(ValueError):core.qualify(raw,ident,'0'*64,factory.inspect_members,factory.privacy_gate)
    def test_independent_workloads_distinct_business_oracles(self):
        totals=[]
        for ident in workloads.NAMES:
            source,expected,count,out,alerts,code=workloads.workload(ident)
            self.assertEqual(len(expected['lignes']),out)
            self.assertGreaterEqual(count,5000)
            self.assertEqual(sum(r.get('statut') in ('a_revoir','a_replacer') for r in expected['lignes']),alerts)
            totals.append(count)
        self.assertEqual(totals,[10001,5000,5000,5000])
    def test_fair_rotation_and_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with patch.object(ext,'tick',return_value=True) as e,patch.object(ext.baseline,'tick',return_value=True) as b:
                self.assertTrue(ext.run_fair(root,root,{},None,None));e.assert_called_once();b.assert_not_called()
                self.assertTrue(ext.run_fair(root,root,{},None,None));b.assert_called_once()
                self.assertTrue(ext.run_fair(root,root,{},None,None));self.assertEqual(e.call_count,2)
                b.return_value=False
                self.assertTrue(ext.run_fair(root,root,{},None,None));self.assertEqual(e.call_count,3)
    @unittest.skipUnless(os.name=='nt','Windows private verification')
    def test_core_receipt_and_tamper(self):
        ident,prof,raw=core_fixture();digest=recovery.sha(raw)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve();state=root/'data';state.mkdir();stage=root/'private'/'heritage-recovery';orig=stage/'originals';orig.mkdir(parents=True);source=orig/(ident+'.zip');source.write_bytes(raw)
            with patch.object(core,'PROFILES',{ident:prof}),patch.object(workloads,'NAMES',()),patch.object(recovery,'registry',return_value={ident:digest}),patch.object(ext.control,'private_staging_root',return_value=(root/'private'/'commerce-staging','test')),patch.object(ext.control,'resource_snapshot',return_value={'available_memory_bytes':4*ext.control.GIB,'disk_free_bytes':4*ext.control.GIB}),patch.dict(os.environ,{'GITHUB_ACTIONS':'false'}):
                self.assertTrue(ext.tick(state,root,ext.control.defaults(),factory.inspect_members,factory.privacy_gate))
                result=ext.read_status(state)[ident];self.assertEqual(result['status'],'core_baseline_passed');self.assertEqual(source.read_bytes(),raw)
                self.assertEqual(ext.snapshot(state,result['updated_at'])['core_passed'],1)
                self.assertFalse(ext.tick(state,root,ext.control.defaults(),factory.inspect_members,factory.privacy_gate))
                source.write_bytes(b'changed')
                self.assertEqual(ext.snapshot(state,result['updated_at'])['core_passed'],0)
                self.assertTrue(ext.tick(state,root,ext.control.defaults(),factory.inspect_members,factory.privacy_gate));self.assertEqual(source.read_bytes(),b'changed')
