import hashlib,json,pathlib,shutil,sqlite3,sys,tempfile,unittest,subprocess
from contextlib import closing
from unittest.mock import patch
import titan_web_domain_index as index,standalone_catalogue as catalogue

class WebDomainIndexTests(unittest.TestCase):
    def test_exact_native_migration_and_compatibility(self):
        source,m=index.manifest()
        taxonomy=json.loads((source/'taxonomy.json').read_bytes())
        expected={d['id']:d for d in taxonomy['domains']}
        self.assertEqual(len(expected),15214)
        with tempfile.TemporaryDirectory() as name:
            db=pathlib.Path(name).resolve()/'domains.db'
            partial=index.ingest(index.ROOT,db,stop_after=3)
            self.assertEqual(partial,{'complete':False,'committed_parts':3})
            with self.assertRaises(ValueError):index.legacy_query(db)
            # Process dies during an uncommitted transaction, independent rollback.
            code="import sqlite3,os,sys;c=sqlite3.connect(sys.argv[1]);c.execute('begin immediate');c.execute('insert into domains values(?,?,?,?,?,?,?)',('CRASH','crash','crash','crash',None,None,'{}'));os._exit(77)"
            self.assertEqual(subprocess.run([sys.executable,'-c',code,str(db)],timeout=30).returncode,77)
            result=index.ingest(index.ROOT,db)
            self.assertEqual(result,{'complete':True,'rows':15214,'scope_counts':{'economic_activity':1233,'legacy_domain':696,'occupation_reference':2598,'web_use_case':10687},'collision_groups':562,'products_manufactured':0})
            self.assertEqual(index.ingest(index.ROOT,db),result)
            sys.path.insert(0,str(source))
            try:
                import catalog_api_v1
                with closing(sqlite3.connect(db)) as sql:
                    self.assertEqual({key:json.loads(payload) for key,payload in sql.execute('select id,payload from domains')},expected)
                    for q in ('','fleuriste','photographe','céramique'):
                        old=catalog_api_v1.query(sql,q,limit=15);new=index.legacy_query(db,q,limit=15)
                        self.assertEqual(old,new)
                        if old['next']:self.assertEqual(catalog_api_v1.query(sql,q,old['next'],15),index.legacy_query(db,q,new['next'],15))
            finally:sys.path.pop(0)
            print('Exact legacy migration ',result,flush=True)

    def test_source_lookup_no_monolith_and_tamper(self):
        source,m=index.manifest()
        with tempfile.TemporaryDirectory() as name:
            root=pathlib.Path(name).resolve();target=root/'flux/titan-next'
            target.mkdir(parents=True)
            for path in (index.MANIFEST,'partition-manifest.json',m['fleuriste_shard']):
                dest=target/path;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/path,dest)
            self.assertFalse((target/'taxonomy.json').exists())
            self.assertEqual(index.source_snapshot(root),index.TAXONOMY_SHA)
            self.assertEqual(catalogue.source_snapshot(root),index.TAXONOMY_SHA)
            with closing(sqlite3.connect(':memory:')) as db:
                self.assertEqual(catalogue.admit(db,root)['status'],'source_registered')
                self.assertTrue(catalogue.source_verified(db,root))
                shard=target/m['fleuriste_shard'];old=shard.read_bytes();shard.write_bytes(old+b' ')
                self.assertIsNone(catalogue.source_snapshot(root));self.assertFalse(catalogue.source_verified(db,root))
                shard.write_bytes(old)
                self.assertTrue(catalogue.source_verified(db,root))
                # Presence of a corrupt sidecar never silently trusts a legacy copy.
                shutil.copyfile(source/'taxonomy.json',target/'taxonomy.json')
                side=target/index.MANIFEST;raw=side.read_bytes();side.write_bytes(raw+b' ')
                self.assertIsNone(catalogue.source_snapshot(root))
                side.unlink()
                self.assertEqual(catalogue.source_snapshot(root),index.TAXONOMY_SHA)

    def test_refuse_foreign_database_without_mutation(self):
        with tempfile.TemporaryDirectory() as name:
            folder=pathlib.Path(name).resolve();db=folder/'unrelated.db'
            with closing(sqlite3.connect(db)) as sql:
                with sql:sql.execute('create table unrelated(value text)')
            before=db.read_bytes()
            with self.assertRaises(ValueError):index.ingest(index.ROOT,db)
            self.assertEqual(db.read_bytes(),before)
            alias=folder/'alias'
            alias.mkdir()
            with self.assertRaises(ValueError):index.ingest(index.ROOT,alias/'..'/'new.db')
            self.assertFalse((folder/'new.db').exists())

    def test_partition_corruption_never_commits_partial_rows(self):
        source,m=index.manifest()
        with tempfile.TemporaryDirectory() as name:
            root=pathlib.Path(name).resolve();target=root/'source/flux/titan-next';target.mkdir(parents=True)
            for path in (index.MANIFEST,'partition-manifest.json',m['parts'][0]['file'],m['parts'][1]['file']):
                dest=target/path;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source/path,dest)
            db=root/'domains.db'
            self.assertEqual(index.ingest(root/'source',db,stop_after=1)['committed_parts'],1)
            part=target/m['parts'][1]['file'];part.write_bytes(part.read_bytes()+b' ')
            with self.assertRaises(ValueError):index.ingest(root/'source',db)
            with closing(sqlite3.connect(db)) as sql:
                self.assertEqual(sql.execute('select count(*) from imported').fetchone()[0],1)
                self.assertEqual(sql.execute('select count(*) from domains').fetchone()[0],m['parts'][0]['rows'])
            with self.assertRaises(ValueError):index.legacy_query(db)

if __name__=='__main__':unittest.main()
