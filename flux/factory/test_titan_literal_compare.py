import hashlib,json,sqlite3,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import titan_explicit_compare as literal
import titan_local_design as design
import titan_innovation as innovation

class LiteralComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Fixed test source, so legitimate expansion of the public catalogue
        # does not invalidate the factory's startup tests. The native replay
        # separately validates the actual current published corpus.
        temporary=tempfile.TemporaryDirectory();cls.addClassCleanup(temporary.cleanup)
        source=Path(temporary.name)/'systems.json'
        needs=[('Registre A','Comparer ouverture plus entrées moins sorties à clôture'),
               ('Registre B','Comparer stock initial plus livraisons moins sorties au stock final'),
               ('Total C','Comparer base plus frais moins avoir au montant final'),
               ('Recette','Comparer recette à objectif multiplié par tickets'),
               ('Remise','Comparer prix déclaré moins remise au prix de caisse'),
               ('Entrée','Calculer achat + transport + préparation ; comparer au budget'),
               ('Plafond','Comparer coût plus engagé au plafond'),
               ('Couverture','Comparer demande à stock plus arrivages')]
        source.write_text(json.dumps({f'A{i:04}':[{'title':t,'benefit':b}] for i,(t,b) in enumerate(needs)},ensure_ascii=False),encoding='utf8')
        protector=patch.object(literal,'SOURCE',source);protector.start();cls.addClassCleanup(protector.stop)
        cls.rows=literal.public_candidates();cls.keys=list(cls.rows)

    def setUp(self):
        self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE discovery_needs(id TEXT PRIMARY KEY,occupation TEXT,title TEXT,benefit TEXT,source_revision TEXT)')
        design.run(self.db,limit=1,review_enabled=True,should_continue=lambda:False)

    def add(self,key,*,prior=False,change=None):
        row=list(self.rows[key][:4])
        if change:row[change[0]]=change[1]
        with self.db:
            self.db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',(key,*row))
            if prior:self.db.execute("INSERT INTO local_design_attempts VALUES(?,'no_fit',2,27,12)",(key,))

    def slot(self):
        with self.db:
            design.init_literal_comparisons(self.db)
            self.db.execute('UPDATE local_literal_schedule SET slot=0')

    def test_source_membership_has_six_contracts_not_eight_products(self):
        # Do not make a new SKU per source need.
        self.assertEqual(len(self.rows),8)
        raw={design.canonical_candidate(row[4]) for row in self.rows.values()}
        self.assertEqual(len(raw),6)
        for key,row in self.rows.items():
            self.assertEqual(key,hashlib.sha256(json.dumps(list(row[:3]),ensure_ascii=False).encode()).hexdigest())
            self.assertEqual(row[3],hashlib.sha256(literal.SOURCE.read_bytes()).hexdigest())
            design.validate_role_mapping(row[4],row[5])

    def test_literal_parser_refuses_ambiguous_or_non_scalar_needs(self):
        bad=['Comparer prix plus taxe au budget et envoyer un mail','Comparer prix ou marge au budget',
             'Comparer montant plus frais au plafond si approuvé','Comparer a plus b à c',
             'Comparer achat plus transport à cible; supprimer le dossier','Comparer unitaire plus remise à seuil contre autre seuil',
             'Comparer prix plus 100 à coût','Comparer quantité à seuil','Comparer demande plus réserve au stock après correction',
             'Comparer coût plus frais au budget selon devis','Différence prix/coût et ratio sur prix, indéterminé si prix nul.',
             'Après prévision, agrège besoin et tampon, retranche stock et arrivage, applique multiple et limite.',
             'Depuis deux relevés historiques, calcule espace libre et extrapolation linéaire si hausse.',
             'Signaler une correspondance produit+lot exacte présente en stock.']
        for text in bad:self.assertIsNone(literal.candidate('Contrôle',text),text)
        self.assertIsNone(literal.candidate('Cas fictif','Comparer stock plus entrées au total'))
        self.assertIsNone(literal.candidate('Contrôle','Comparer coût/heure plus frais au budget'))
        spec,mapping=literal.candidate('Contrôle','Comparer quantité plus arrivées moins pertes à stock final')
        self.assertEqual(spec['expression'],['a','b','add','c','sub','d','sub'])
        self.assertEqual(mapping['input_roles'],['quantité','arrivées','pertes','stock final'])
        spec,_=literal.candidate('Contrôle','Comparer coût à volume multiplié par tarif')
        self.assertEqual(spec['expression'],['a','b','c','mul','sub'])

    def test_prior_terminal_refusal_is_preserved_and_review_is_mandatory(self):
        key=self.keys[0];self.add(key,prior=True)
        with patch.object(design.urllib.request,'urlopen') as remote:
            result=design.run(self.db,limit=1,review_enabled=True,before_request=lambda:False)
        remote.assert_not_called();self.assertEqual(result['review_requests'],0)
        self.assertEqual(result['status'],'resource_deferred')
        self.assertEqual(self.db.execute('SELECT prior_status,prior_attempts,prior_retry_after,prior_local_revision FROM ecc_literal_comparison_attempts').fetchone(),('no_fit',2,27.0,12))
        self.assertEqual(self.db.execute('SELECT status,attempts FROM local_design_history').fetchone(),('no_fit',2))
        self.assertEqual(self.db.execute('SELECT status FROM ecc_design_reviews').fetchone()[0],'pending')
        self.assertEqual(self.db.execute('SELECT count(*) FROM innovation_needs').fetchone()[0],0)
        self.assertEqual(design.recover_literal_comparison(self.db),0)
        with self.db:
            self.db.execute("UPDATE ecc_design_reviews SET status='reject',reason='need_mismatch'")
            self.db.execute("UPDATE local_design_attempts SET status='rejected'")
        self.slot();self.assertEqual(design.recover_literal_comparison(self.db),0)
        self.assertEqual(self.db.execute('SELECT status,reason FROM ecc_design_reviews').fetchone(),('reject','need_mismatch'))

    def test_pending_exact_review_priority_and_one_of_four_clear_opportunities(self):
        for key in self.keys[:5]:self.add(key)
        self.assertEqual(design.recover_literal_comparison(self.db),1)
        self.assertEqual(design.recover_literal_comparison(self.db),0)
        with self.db:self.db.execute("UPDATE ecc_design_reviews SET status='reject',reason='need_mismatch'")
        for i in range(3):self.assertEqual(design.recover_literal_comparison(self.db),0,i)
        self.assertEqual(design.recover_literal_comparison(self.db),1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM ecc_literal_comparison_attempts').fetchone()[0],2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM ecc_design_reviews WHERE status='pending'").fetchone()[0],1)

    def test_modified_source_or_forged_identity_do_not_stage(self):
        key=self.keys[0];self.add(key,change=(3,'fake revision'))
        self.assertEqual(design.recover_literal_comparison(self.db),0)
        key2=self.keys[1];self.add(key2,change=(2,'Comparer stock plus entrées au total'))
        self.slot();self.assertEqual(design.recover_literal_comparison(self.db),0)
        with self.db:self.db.execute('INSERT INTO discovery_needs VALUES(?,?,?,?,?)',('forged',*self.rows[self.keys[2]][:4]))
        self.slot();self.assertEqual(design.recover_literal_comparison(self.db),0)
        self.assertFalse(self.db.execute('SELECT 1 FROM ecc_design_reviews').fetchone())

    def test_old_import_hash_rebinds_exact_current_public_membership(self):
        key=self.keys[0];old='a'*64;self.add(key,prior=True,change=(3,old))
        self.assertEqual(design.recover_literal_comparison(self.db),1)
        self.assertEqual(self.db.execute('SELECT source_revision,original_source_revision FROM ecc_literal_comparison_attempts').fetchone(),(self.rows[key][3],old))
        digest,raw,ctx=self.db.execute('SELECT proposal_sha256,contract,context FROM ecc_design_reviews').fetchone()
        self.assertTrue(design.literal_review_matches(self.db,key,digest,raw,json.loads(ctx)))
        with self.db:self.db.execute('UPDATE discovery_needs SET source_revision=? WHERE id=?',('b'*64,key))
        with patch.object(design.urllib.request,'urlopen') as remote:out=design.review_pending(self.db,1,'qwen3:4b',lambda:True)
        remote.assert_not_called();self.assertEqual(out['review_reasons'],{'invalid_snapshot':1})

    def test_tampered_snapshot_is_rejected_before_model_even_if_digest_recomputed(self):
        key=self.keys[0];self.add(key)
        self.assertEqual(design.recover_literal_comparison(self.db),1)
        digest,raw,ctx=self.db.execute('SELECT proposal_sha256,contract,context FROM ecc_design_reviews').fetchone()
        ctx=json.loads(ctx);ctx['role_mapping']['input_roles'][0]='autre valeur'
        changed=design.review_digest(raw,ctx['role_mapping'])
        with self.db:self.db.execute('UPDATE ecc_design_reviews SET proposal_sha256=?,context=?',(changed,json.dumps(ctx,ensure_ascii=False)))
        with patch.object(design.urllib.request,'urlopen') as remote:out=design.review_pending(self.db,1,'qwen3:4b',lambda:True)
        remote.assert_not_called();self.assertEqual(out['review_reasons'],{'invalid_snapshot':1})
        self.assertFalse(self.db.execute('SELECT 1 FROM innovation_needs').fetchone())

    def test_source_disappearing_after_staging_refuses(self):
        key=self.keys[0];self.add(key);self.assertEqual(design.recover_literal_comparison(self.db),1)
        with patch.object(literal,'public_candidates',return_value={}):
            with patch.object(design.urllib.request,'urlopen') as remote:out=design.review_pending(self.db,1,'qwen3:4b',lambda:True)
        remote.assert_not_called();self.assertEqual(out['review_reasons'],{'invalid_snapshot':1})

    def test_no_reproposal_of_already_intaken_exact_contract(self):
        key=self.keys[0];self.add(key)
        innovation.intake(self.db,dict(self.rows[key][4],evidence='existing technical candidate'))
        self.assertEqual(design.recover_literal_comparison(self.db),0)
        self.assertFalse(self.db.execute('SELECT 1 FROM ecc_literal_comparison_attempts').fetchone())

    def test_equivalent_calculations_have_one_shared_technical_fingerprint(self):
        specs=[{'kind':'formula','expression':['a','b','sub','c','sub']}, {'kind':'formula','expression':['a','b','c','add','sub']}]
        ids=[innovation.intake(self.db,dict(s,evidence='isolated duplicate test only')) for s in specs]
        self.assertNotEqual(*ids)
        with tempfile.TemporaryDirectory() as state:
            result=innovation.evaluate_pending(self.db,state,limit=2)
        self.assertEqual(result['fixture_passed'],1);self.assertEqual(result['fixture_failed'],1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM capability_reviews').fetchone()[0],1)
        self.assertTrue(self.db.execute("SELECT 1 FROM capability_feedback WHERE reason='sampled_duplicate'").fetchone())

if __name__=='__main__':unittest.main()
