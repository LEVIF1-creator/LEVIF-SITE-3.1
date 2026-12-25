"""Independent, synthetic business-case qualification profiles for recovered FLUX software.
Temporary test fixtures only; no manufacture or commercial publication.
"""
import json,io,os,sys,subprocess,tempfile,time,zipfile
from pathlib import Path
import heritage_baseline as base
import heritage_recovery as r

NAMES=('CADRAN-REPARTI-V1','COUVERTURE-ARCHIVES-V1','ZONES-EXPEDITION-V1','ORDRE-RAYONNAGE-V1','CAPACITE-NETTE-V1','ACOMPTES-COMMANDES-V1','INVENTAIRE-DECALE-V1','REGLES-OPTIONS-V1','SORTIES-FIFO-V1','KITS-COMPLETS-V1')

EXPECTED_COUNTS={NAMES[0]:(10001,5000,0),NAMES[1]:(5000,1000,1000),NAMES[2]:(5000,3000,2000),NAMES[3]:(5000,5000,1000),NAMES[4]:(5000,1000,333),NAMES[5]:(5000,1000,500),NAMES[6]:(5000,2000,1500),NAMES[7]:(8,50,1),NAMES[8]:(5000,5000,500),NAMES[9]:(5000,1000,500)}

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
    if ident==NAMES[4]:
        machines=[];rows=[];alerts=0
        stamp=lambda hour:f'2026-12-24T{hour:02d}:00:00Z'
        # Independent minute-set coverage (fixed minute-aligned source intervals).
        opened=set(range(8*60,12*60))|set(range(11*60,17*60));maintenance=set(range(10*60,12*60));absence=set(range(11*60,13*60))
        gross=60*len(opened);lost=60*len(opened&(maintenance|absence));net=gross-lost
        for i in range(1000):
            m=f'M{i:04d}';demand=18000+i%3*3600;bad=demand>net;alerts+=bad
            machines.append({'machine':m,'charge':demand,'ouvertures':[{'debut':stamp(7),'fin':stamp(12)},{'debut':stamp(11),'fin':stamp(17)}],'arrets':[{'debut':stamp(10),'fin':stamp(12),'motif':'Entretien'},{'debut':stamp(11),'fin':stamp(13),'motif':'Absence'}]})
            rows.append({'machine':m,'ouvert':gross,'secondes_arret':lost,'net':net,'charge':demand,'marge':net-demand,'secondes_par_motif':{'Absence':60*len(opened&absence),'Entretien':60*len(opened&maintenance)},'statut':'surcharge' if bad else 'suffisant','anomalies':['charge_superieure_capacite'] if bad else []})
        return {'debut':stamp(8),'fin':stamp(18),'machines':list(reversed(machines))},{'lignes':rows,'unite':'secondes'},5000,1000,alerts,3
    if ident==NAMES[5]:
        advances=[];orders=[];moves=[];rows=[];stamp=lambda hour:f'2026-12-24T{hour:02d}:00:00Z'
        for i in range(1000):
            a=f'A{i:04d}';client=f'CL{i:04d}';c1=f'C{i:04d}-1';c2=f'C{i:04d}-2';m1=f'M{i:04d}-1';m2=f'M{i:04d}-2';bad=i%2==0
            advances.append({'acompte':a,'client':client,'montant':10000,'recu':stamp(8)})
            orders.extend([{'commande':c1,'client':client,'annule':stamp(10) if bad else None},{'commande':c2,'client':client,'annule':None}])
            moves.extend([{'id':m1,'acompte':a,'commande':c1,'date':stamp(9),'sequence':1,'montant':7000,'type':'affecter'},{'id':m2,'acompte':a,'commande':c2 if bad else c1,'date':stamp(12),'sequence':1,'montant':4000 if bad else 3000,'type':'affecter' if bad else 'liberer'}])
            rows.append({'acompte':a,'client':client,'montant':10000,'retenu':7000 if bad else 4000,'disponible':None if bad else 6000,'annule_non_libere':7000 if bad else 0,'statut':'a_verifier' if bad else 'courant','anomalies':[m2+':acompte_deja_affecte','annulation_non_liberee'] if bad else [],'affectations':{c1:7000 if bad else 4000}})
        return {'au':stamp(18),'acomptes':list(reversed(advances)),'commandes':list(reversed(orders)),'mouvements':list(reversed(moves))},{'lignes':rows,'au':stamp(18),'unite':'centimes'},5000,1000,500,3
    if ident==NAMES[6]:
        counts=[];moves=[];rows=[]
        stamp=lambda hour,minute=0:f'2026-12-24T{hour:02d}:{minute:02d}:00Z'
        for i in range(1000):
            a=f'P{i:04d}';m1=a+'-1';m2=a+'-2';m3=a+'-3';bad=i%2==0;proof=None if bad else 'BON2'
            counts.extend([{'article':a,'emplacement':'A','date':stamp(9),'sequence':1,'quantite':10,'theorique':5},{'article':a,'emplacement':'B','date':stamp(11),'sequence':1,'quantite':7,'theorique':7}])
            moves.extend([{'id':m1,'article':a,'date':stamp(10),'sequence':1,'origine':'A','destination':'B','quantite':3,'preuve':'BON1'},{'id':m2,'article':a,'date':stamp(11,30),'sequence':1,'origine':'A','destination':None,'quantite':2,'preuve':proof},{'id':m3,'article':a,'date':stamp(11,45),'sequence':1,'origine':None,'destination':'B','quantite':1,'preuve':'BON3'}])
            rows.extend([{'article':a,'emplacement':'A','comptage':10,'quantite_arretee':None if bad else 5,'theorique':5,'ecart':None if bad else 0,'statut':'bloque' if bad else 'rapproche','anomalies':['mouvement_sans_preuve'] if bad else [],'mouvements':[{'id':m1,'preuve':'BON1','delta':-3},{'id':m2,'preuve':proof,'delta':-2}]},{'article':a,'emplacement':'B','comptage':7,'quantite_arretee':8,'theorique':7,'ecart':1,'statut':'ecart_a_expliquer','anomalies':[],'mouvements':[{'id':m3,'preuve':'BON3','delta':1}]}])
        return {'arrete':stamp(12),'journal_depuis':stamp(8),'journal_complet':True,'comptages':list(reversed(counts)),'mouvements':list(reversed(moves))},{'arrete':stamp(12),'lignes':rows},5000,2000,1500,3
    if ident==NAMES[7]:
        # 5 groups of 10 options; closed-form counts from disjoint exclusions,
        # not a copy of the product's exhaustive traversal.
        groups='ABCDE';options=[f'V{k}' for k in range(10)]
        source={'groupes':[{'id':g,'options':list(reversed(options))} for g in reversed(groups)],'regles':[{'id':'R1','si':{'A':'V0'},'mode':'impose','alors':{'B':'V0'}},{'id':'R2','si':{'A':'V0'},'mode':'impose','alors':{'B':'V1'}},{'id':'R3','si':{'A':'V1'},'mode':'interdit','alors':{'C':'V0'}}]}
        rows=[]
        for g in groups:
            for k,option in enumerate(options):
                n=(0 if k==0 else 9000 if k==1 else 10000) if g=='A' else (8000 if k==0 else 9000) if g=='C' else 8900
                values=dict(zip(groups,('V1','V0','V1','V0','V0')));values[g]=option
                if g=='A' and k>=2:values['C']='V0'
                if g=='C' and k==0:values['A']='V2'
                rows.append(dict(groupe=g,option=option,statut='possible' if n else 'option_inaccessible',variantes_valides=n,anomalies=[f'{a}={values[a]}' for a in groups] if n else []))
        return source,dict(lignes=rows,a_revoir=1,combinaisons_valides=89000,combinaisons_testees=100000,exclusions_par_regle={'R1':9000,'R2':9000,'R3':1000}),8,50,1,3
    if ident==NAMES[8]:
        # Independent ledger: every SKU starts with 7 held units, then 5 free.
        # Release 3 of the old lot; the new lot is incorrectly drawn in half the cases.
        journal=[];rows=[];balances=[]
        for i in range(1000):
            sku=f'S{i:04d}';bad=i%2==0
            definitions=[('reception_bloquee','ancien',7,{}),('reception','recent',5,{}),('sortie',None,2,{'recent':2}),('liberer','ancien',3,{}),('sortie',None,1,{'recent' if bad else 'ancien':1})]
            for k,(action,lot,qty,declared) in enumerate(definitions,1):
                event=f'E{i:04d}-{k}';seq=i*5+k
                journal.append(dict(id=event,seq=seq,site='N',sku=sku,action=action,lot=lot,quantite=qty,preleves=[dict(lot=a,quantite=b) for a,b in declared.items()]))
                mismatch=bad and k==5
                rows.append(dict(evenement=event,ordre=seq,site='N',sku=sku,action=action,statut='ecart_fifo' if mismatch else 'conforme',motif='lot_plus_recent_ou_repartition_differente' if mismatch else None,attendu={'recent':2} if k==3 else {'ancien':1} if k==5 else {},declare=declared))
            balances.extend([dict(site='N',sku=sku,lot='ancien',disponible=3 if bad else 2,bloque=4,fiable=True),dict(site='N',sku=sku,lot='recent',disponible=2 if bad else 3,bloque=0,fiable=True)])
        return {'journal':list(reversed(journal))},{'journal':rows,'soldes_reconstitues':balances},5000,5000,500,3
    if ident==NAMES[9]:
        # Exactly one feasible assignment for each fully stocked kit. Independent
        # oracle uses the forced assignments, not the package's max-flow algorithm.
        stocks=[];kits=[];rows=[];rest={}
        for i in range(500):
            key=f'G{i:03d}';a,b,c,d=[key+x for x in 'ABCD'];k1=key+'-1';k2=key+'-2'
            stocks.extend([dict(sku=s,disponible=1,bloque=int(s==d)) for s in (a,b,c,d)])
            kits.extend([dict(id=k1,priorite=i*2,besoins=[dict(id='flex',quantite=1,autorises=[a,b]),dict(id='spec',quantite=1,autorises=[a]),dict(id='unique',quantite=1,autorises=[c])]),dict(id=k2,priorite=i*2+1,besoins=[dict(id='bloque',quantite=1,autorises=[d])])])
            rows.extend([dict(kit=k1,priorite=i*2,statut='preparable',prelevements=[dict(ligne='flex',sku=b,quantite=1),dict(ligne='spec',sku=a,quantite=1),dict(ligne='unique',sku=c,quantite=1)],manques=[]),dict(kit=k2,priorite=i*2+1,statut='incomplet',prelevements=[],manques=[dict(ligne='bloque',manque=1,stocks_autorises={d:0})])])
            rest.update({s:0 for s in (a,b,c,d)})
        return {'stock':list(reversed(stocks)),'kits':list(reversed(kits))},{'kits':rows,'reste_simule':rest},5000,1000,500,3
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
            # These two earlier authentic formats predate embedded source hashes.
            # The input itself is still hashed before and after the invocation.
            expected_report=expected if ident in ('SORTIES-FIFO-V1','KITS-COMPLETS-V1') else {**expected,'schema':1,'source_sha256':before}
            if z.testzip() or json.loads(z.read(report))!=expected_report:raise ValueError('independent business oracle mismatch')
        if r.sha(source.read_bytes())!=before:raise ValueError('input modified')
        h=r.sha(target.read_bytes())
        proc=subprocess.run(args,input=str(source)+'\n'+str(target)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if proc.returncode!=2 or r.sha(target.read_bytes())!=h:raise ValueError('overwrite guard')
        bad=root/'invalid.json';bad.write_text('{broken',encoding='utf8');dest=root/'bad.zip'
        proc=subprocess.run(args,input=str(bad)+'\n'+str(dest)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if proc.returncode!=2 or dest.exists():raise ValueError('invalid input')
        return {'input_rows':inputs,'output_rows':outputs,'alert_rows':alerts,'runtime_ms':ms,'checks':6,'windows':os.name=='nt','candidate_sha256':r.sha(data),'technical_only':True,'payment_enabled':False}
