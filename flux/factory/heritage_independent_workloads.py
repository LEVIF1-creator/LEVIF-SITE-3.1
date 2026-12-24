"""Independent, synthetic business-case qualification profiles for recovered FLUX software.
Temporary test fixtures only; no manufacture or commercial publication.
"""
import json,io,os,sys,subprocess,tempfile,time,zipfile
from pathlib import Path
import heritage_baseline as base
import heritage_recovery as r

NAMES=('CADRAN-REPARTI-V1','COUVERTURE-ARCHIVES-V1','ZONES-EXPEDITION-V1','ORDRE-RAYONNAGE-V1')

def workload(ident):
    if ident==NAMES[0]:
        n=5000;mod=100
        readings=[{'id':f'R{i:05d}','lecture':(95+7*i)%mod} for i in range(n+1)]
        periods=[{'de':a['id'],'vers':b['id'],'min':0,'max':207} for a,b in zip(readings,readings[1:])]
        # Each possible period is 7, 107, or 207. With total=7*n, all must be 7.
        rows=[{'de':a['id'],'vers':b['id'],'pas':mod,'reste':7,'minimum':7,'maximum':7,'exact':7,'statut':'exact'} for a,b in zip(readings,readings[1:])]
        return {'modulo':mod,'releves':readings,'intervalles':periods,'total':7*n},{'lignes':rows,'conclusion':'unique','total_declare':7*n,'etat':'complet'},10001,n,0,0
    if ident==NAMES[1]:
        requests=[];inventory=[];rows=[]
        for i in range(1000):
            fund=f'F{i:04d}';d=f'D{i:04d}'
            requests.append({'id':d,'fonds':fund,'annee':1990,'de':1,'a':12})
            inventory.extend([{'fonds':fund,'annee':1990,'de':a,'a':b,'verifie':ok} for a,b,ok in [(2,5,True),(4,8,True),(6,10,False),(11,11,True)]])
            # Explicit discrete oracle: enumerate individual requested integer record numbers.
            classifications=['verifie' if any(a<=j<=b for a,b in [(2,5),(4,8),(11,11)]) else 'annonce' if 6<=j<=10 else 'absent' for j in range(1,13)]
            spans=[]
            for j,c in enumerate(classifications,1):
                if spans and spans[-1]['classe']==c:spans[-1]['a']=j
                else:spans.append({'de':j,'a':j,'classe':c})
            rows.append({'demande':d,'fonds':fund,'annee':1990,'de':1,'a':12,'cotes_verifiees':classifications.count('verifie'),'cotes_annoncees':classifications.count('annonce'),'cotes_absentes':classifications.count('absent'),'statut':'a_revoir','anomalies':['plages_sans_trace','plages_non_verifiees'],'plages':spans})
        return {'demandes':requests,'inventaire':inventory},{'lignes':rows},5000,1000,1000,3
    if ident==NAMES[2]:
        zones=[];requests=[];rows=[];summary={'exclusion':0,'delai_promis_trop_court':0,'frais_differents':0}
        for i in range(1000):
            start=10000+i*10;zone=f'Z{i:04d}';ban=f'X{i:04d}'
            code=lambda v:f'{v:05d}'
            zones.extend([{'zone':zone,'de':code(start),'a':code(start+9),'livrable':True,'jours':3,'centimes':1200},{'zone':ban,'de':code(start+1),'a':code(start+1),'livrable':False}])
            for j in range(3):
                ident2=f'D{i:04d}-{j}';postal=code(start+j)
                req={'demande':ident2,'postal':postal};selected=[zone];days=3;price=1200;alerts=[]
                if j==1:selected=[ban];days=price=None;alerts=['exclusion']
                if j==2:req.update(jours_promis=2,centimes_promis=1000);alerts=['delai_promis_trop_court','frais_differents']
                for a in alerts:summary[a]+=1
                requests.append(req);rows.append({'demande':ident2,'postal':postal,'jours':days,'centimes':price,'statut':'a_revoir' if alerts else 'courant','anomalies':alerts,'zones_applicables':selected})
        return {'zones':zones,'demandes':requests},{'lignes':rows,'synthese':summary},5000,3000,2000,3
    if ident==NAMES[3]:
        segments=[];rows=[]
        for i in range(1000):
            segment=f'S{i:04d}';books=[]
            # Unique longest sorted subsequence [1,2,3,5]; book 4 must be moved.
            for j,value in enumerate((1,4,2,3,5),1):
                ref=f'E{i:04d}-{j}'
                books.append({'id':ref,'cote':{'classe':'R','indice':str(value),'auteur':'AMI','volume':1}})
                rows.append({'segment':segment,'exemplaire':ref,'position_relevee':j,'statut':'a_replacer' if j==2 else 'a_garder','anomalies':['hors_sous_sequence_ordonnee'] if j==2 else []})
            segments.append({'id':segment,'exemplaires':books})
        return {'segments':segments},{'lignes':rows,'segments':1000,'connus':5000,'a_replacer':1000,'illisibles':0},5000,5000,1000,3
    raise ValueError('unknown profile')

def qualify(data,ident,inspect,privacy):
    profile=base.PROFILES[ident];fixture,expected,inputs,outputs,alerts,code=workload(ident)
    report=next(n for n in profile['report_members'] if n.endswith('.json'))
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve();work=root/'product';guard=root/'offline';work.mkdir();guard.mkdir();(guard/'sitecustomize.py').write_bytes(base.GUARD)
        env=base.deep.child_env(root);env['PYTHONPATH']=str(guard)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inspect(z);privacy(z)
            for n in z.namelist():
                if n.endswith('/'):continue
                dst=work/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(z.read(n))
        source=root/'metier.json';source.write_text(json.dumps(fixture,ensure_ascii=False),encoding='utf8')
        before=r.sha(source.read_bytes());target=root/'rapport professionnel.zip'
        args=[sys.executable,'-X','utf8','-B',str(work/'FLUX-LANCER.py')]
        start=time.perf_counter();proc=subprocess.run(args,input=str(source)+'\n'+str(target)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=60);ms=round((time.perf_counter()-start)*1000)
        if proc.returncode!=code or not target.is_file():raise ValueError('workload launcher failed')
        with zipfile.ZipFile(target) as z:
            inspect(z)
            if z.testzip() or json.loads(z.read(report))!={**expected,'schema':1,'source_sha256':before}:raise ValueError('independent business oracle mismatch')
        if r.sha(source.read_bytes())!=before:raise ValueError('input modified')
        h=r.sha(target.read_bytes())
        proc=subprocess.run(args,input=str(source)+'\n'+str(target)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if proc.returncode!=2 or r.sha(target.read_bytes())!=h:raise ValueError('overwrite guard')
        bad=root/'invalid.json';bad.write_text('{broken',encoding='utf8');dest=root/'bad.zip'
        proc=subprocess.run(args,input=str(bad)+'\n'+str(dest)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if proc.returncode!=2 or dest.exists():raise ValueError('invalid input')
        return {'input_rows':inputs,'output_rows':outputs,'alert_rows':alerts,'runtime_ms':ms,'checks':6,'windows':os.name=='nt','candidate_sha256':r.sha(data),'technical_only':True,'payment_enabled':False}
