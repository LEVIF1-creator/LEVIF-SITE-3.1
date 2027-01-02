"""Cold real-source recipe: no manually staged need, no assistant, no publication.
Linux CI only; local model off proves formal/registry lane separately. Model
planner's autonomous certified menu lifecycle is tested independently.
"""
import hashlib,json,os,sqlite3
from pathlib import Path
from contextlib import closing
import factory,factory_control as control,titan_typed_ratio as r,titan_local_design as design
import standalone_portfolio as portfolio,standalone_catalogue as catalogue

def main():
    root=factory.STATE.resolve()
    if os.environ.get('GITHUB_ACTIONS')!='true' or not os.environ.get('RUNNER_TEMP') or not root.is_relative_to(Path(os.environ['RUNNER_TEMP']).resolve()) or root.exists():raise RuntimeError('fresh disposable CI state required')
    root.mkdir(parents=True)
    settings=control.defaults();settings['ollama']='off';settings['modules']['publication']=False;control.save(root,settings)
    ratio='FLUX-PY-INNOV-'+hashlib.sha256(design.canonical_candidate({'kind':r.KIND,'program':r.synthesize()}).encode()).hexdigest().upper()
    expected=(ratio,portfolio.SKU,catalogue.SKU);prior={};done=False;last_import=0
    for n in range(1,13):
        factory.titan_plan(settings)
        report=json.loads((root/'titan-plan.json').read_text(encoding='utf8'))
        discovery=report.get('discovery',{})
        assert discovery.get('source_descriptions',0)>=10000 and discovery.get('processed',0)>=last_import,discovery
        last_import=discovery['processed'];archives={}
        for sku in expected:
            files=list((root/'output').rglob(sku+'.zip'))
            if files:
                assert len(files)==1;archives[sku]=hashlib.sha256(files[0].read_bytes()).hexdigest()
        for sku,digest in prior.items():assert archives.get(sku)==digest,('duplicate or rewrite',sku)
        with closing(sqlite3.connect(root/'titan-queue.db')) as db:
            assert db.execute('pragma quick_check').fetchone()==('ok',)
            roles=db.execute('SELECT count(*) FROM discovery_contract_links WHERE contract_id=?',(ratio.removeprefix('FLUX-PY-INNOV-').lower(),)).fetchone()[0]
            web_links=db.execute('SELECT count(*) FROM web_capability_links WHERE kind=?',(portfolio.KIND,)).fetchone()[0] if db.execute("SELECT 1 FROM sqlite_master WHERE name='web_capability_links'").fetchone() else 0
        print('AUTONOMOUS_CYCLE',n,'source imported',last_import,'newly certified source links',roles,web_links,'archive IDs',json.dumps(archives),flush=True)
        if len(archives)==3 and roles>=3 and web_links>=2:
            if done:break
            done=True
        prior=archives
    else:raise AssertionError('Autonomous evidence incomplete in 12 cycles')
    assert last_import>=3*250
    print('AUTONOMOUS_CHAIN_PASS: no seeded needs, one ratio and two distinct sites, proof links, stable ZIPs, database integrity; no external model or publication',flush=True)
if __name__=='__main__':main()
