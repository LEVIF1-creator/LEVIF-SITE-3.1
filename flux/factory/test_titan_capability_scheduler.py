"""Autonomous menu traversal and genuine newly certified capability replay.
Mocks emulate only the model's JSON reply, never a successful native build.
"""
import hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch,MagicMock
import titan_capability_scheduler as scheduler
import titan_innovation as i,titan_local_design as design

class CapabilityScheduler(unittest.TestCase):
 def test_dynamic_menu_reaches_beyond_original_first_24(self):
  with closing(sqlite3.connect(':memory:')) as db:
   i.init(db);db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT)')
   # Isolated scheduler fixture only; no product admission or manufacturing.
   keys=[]
   for n in range(40):
    key=hashlib.sha256(str(n).encode()).hexdigest();keys.append(key)
    contract=json.dumps({'kind':'formula','expression':['a','b','add','1','add']},sort_keys=True,separators=(',',':'))
    db.execute("INSERT INTO innovation_needs VALUES(?,?,?,'design_approved')",(key,contract,'scheduler fixture'))
    db.execute('INSERT INTO capability_reviews VALUES(?,?,?,?,?,?)',(key,'test',key,key,128,128))
   db.commit();seen=set()
   for _ in range(14):
    a,b=scheduler.menu(db,'need','Z',True,lambda db,key,spec:True)
    self.assertFalse(a);self.assertLessEqual(len(b),3)
    seen|={x['contract_id'] for x in b}
    with db:scheduler.record(db,'need',{'certified_transferable_arithmetic':b})
   self.assertEqual(seen,set(keys));self.assertEqual(db.execute('SELECT count(*) FROM capability_menu_offers').fetchone()[0],40)
   self.assertEqual(db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],40)
 def test_numeric_no_fit_recovers_with_new_certificate_without_revision(self):
  with closing(sqlite3.connect(':memory:')) as db,tempfile.TemporaryDirectory() as d:
   db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,title TEXT,benefit TEXT,occupation TEXT)')
   db.executemany('INSERT INTO discovery_needs VALUES(?,?,?,?)',[
    ('a','Stock disponible','Stock moins réservations','A'),
    ('c','Calcul du coût de pièces restantes','Calcul du maximum de zéro et quantité disponible moins utilisée, multiplié par prix, puis ajouter une unité.','C')])
   first=i.intake(db,dict(kind='formula',expression=['a','b','sub','0','max'],evidence='scheduler oracle fixture'))
   with db:db.execute('INSERT INTO discovery_contract_links VALUES(?,?)',('a',first))
   self.assertEqual(i.evaluate_pending(db,d)['fixture_passed'],1);self.assertEqual(i.auto_review(db,{},{})['approved'],1)
   def reply(value):
    r=MagicMock();r.__enter__.return_value.read.return_value=json.dumps({'done':True,'response':json.dumps(value)}).encode();return r
   with patch.object(design.urllib.request,'urlopen',return_value=reply({'kind':'no_fit','gap':'numeric_operation'})):
    self.assertEqual(design.run(db,limit=1,review_enabled=True)['proposal_no_fit'],1)
   self.assertEqual(db.execute("SELECT status,attempts,design_revision FROM local_design_attempts WHERE need_id='c'").fetchone(),('no_fit',1,design.DESIGN_REVISION))
   self.assertTrue(scheduler.offered_before(db,'c',first))
   # Before any new certificate, no retry is warranted even at the reserved slot.
   with db:
    db.execute("UPDATE local_design_attempts SET retry_after=0 WHERE need_id='c'");db.execute('UPDATE local_transfer_schedule SET slot=0')
   with patch.object(design.urllib.request,'urlopen') as remote:
    self.assertEqual(design.run(db,limit=1,review_enabled=True)['proposal_requests'],0);remote.assert_not_called()
   # Real independent qualification of one more reusable arithmetic capability.
   with db:db.execute("INSERT INTO discovery_needs VALUES('b','Indice majoré','Calcul avec supplément fixe','B')")
   second=i.intake(db,dict(kind='formula',expression=['a','b','mul','1','add'],evidence='scheduler oracle fixture'))
   with db:db.execute('INSERT INTO discovery_contract_links VALUES(?,?)',('b',second))
   self.assertEqual(i.evaluate_pending(db,d)['fixture_passed'],1);self.assertEqual(i.auto_review(db,{},{})['approved'],1)
   # Resource deferral cannot consume the slot or mark the newly available handle.
   with patch.object(design.urllib.request,'urlopen') as remote:
    self.assertEqual(design.run(db,limit=1,review_enabled=True,before_request=lambda:False)['proposal_requests'],0);remote.assert_not_called()
   self.assertFalse(scheduler.offered_before(db,'c',second))
   self.assertEqual(db.execute('SELECT slot FROM local_transfer_schedule').fetchone()[0],0)
   m=i.capability_memory(db,'c','C',allow_transfer=True);handles={x['contract_id']:x['handle'] for x in i.offered_calculations(m)}
   proposal={'kind':'compose','composition':[{'capability':handles[first],'arguments':['a','b']},{'capability':handles[second],'arguments':['s1','c']}], 'role_mapping':{'input_roles':['quantité disponible','quantité utilisée','prix unitaire'],'result_role':'coût majoré'}}
   with patch.object(design.urllib.request,'urlopen',return_value=reply(proposal)) as remote:
    result=design.run(db,limit=1,review_enabled=True);self.assertEqual(result['review_pending'],1);self.assertEqual(result['proposal_requests'],1)
   self.assertEqual(db.execute("SELECT status,attempts,design_revision FROM local_design_attempts WHERE need_id='c'").fetchone(),('review_pending',2,design.DESIGN_REVISION))
   self.assertTrue(scheduler.offered_before(db,'c',second))
   with patch.object(design.urllib.request,'urlopen',return_value=reply({'decision':'accept','reason':'fit'})):
    self.assertEqual(design.run(db,limit=1,review_enabled=True)['accepted'],1)
   key=db.execute("SELECT contract_id FROM discovery_contract_links WHERE need_id='c'").fetchone()[0];self.assertNotIn(key,(first,second))
   self.assertEqual(i.evaluate_pending(db,d)['fixture_passed'],1);self.assertEqual(i.auto_review(db,{},{})['approved'],1)
   from titan_unique import oracle
   spec=json.loads(db.execute('SELECT contract FROM innovation_needs WHERE id=?',(key,)).fetchone()[0]);self.assertEqual(oracle(spec['expression'],{'a':10,'b':3,'c':5}),36)
   import titan_design,titan_build,build_utilities,factory
   with patch.dict(build_utilities.PROGRAMS,{},clear=True):
    titan_design.seed(db);results=titan_build.run(db,Path(d).resolve(),factory.inspect,factory.privacy_gate,limit=3)
   self.assertEqual(len(results),3);self.assertTrue(all(x['built'] for x in results));self.assertTrue((Path(d)/'output'/'utilities'/('FLUX-PY-INNOV-'+key.upper()+'.zip')).is_file())
   # An accepted link is not reopened and an existing no-fit cannot be reset manually.
   with db:db.execute('UPDATE local_transfer_schedule SET slot=0')
   with patch.object(design.urllib.request,'urlopen') as remote:
    self.assertEqual(design.run(db,limit=1,review_enabled=True)['proposal_requests'],0);remote.assert_not_called()
   self.assertEqual(db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],3)
if __name__=='__main__':unittest.main()
