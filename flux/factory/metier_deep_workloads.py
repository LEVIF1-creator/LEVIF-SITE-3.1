"""Independent deterministic fixtures for three restored métier workflows."""
import csv
from datetime import datetime,timedelta

def write(path, fields, rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f,delimiter=';').writerows([fields,*rows])
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f,delimiter=';'))
def location(root):
    fields1=('materiel','disponibilite');fields2=('dossier','materiel','debut','fin','etat','kit_pret')
    parc=[];reserv=[];expected=[]
    start=datetime(2026,1,1,8);now=datetime(2026,1,1,12)
    iso=lambda dt:dt.isoformat(timespec='minutes')
    for g in range(1000):
        c=f'M{g:04}';status='indisponible' if g%3==0 else 'disponible'
        if g%5:parc.append((c,status))
        slots=[(0,120,'reserve','non'),(60,90,'reserve','oui'),(90,180,'sorti','oui'),(180,240,'rendu','oui'),(240,300,'annule','non')]
        for i,(s,e,st,k) in enumerate(slots):
            d=f'D{g:04}-{i}';reserv.append((d,c,iso(start+timedelta(minutes=s)),iso(start+timedelta(minutes=e)),st,k))
            if st not in ('reserve','sorti'):continue
            cnt=sum(i!=j and st2 in ('reserve','sorti') and s<e2 and s2<e for j,(s2,e2,st2,k2) in enumerate(slots))
            for flag,n in [('MATERIEL_ABSENT',int(g%5==0)),('INDISPONIBILITE_DECLAREE',int(g%5!=0 and status=='indisponible' and st=='reserve')),('CHEVAUCHEMENT',cnt),('RETOUR_NON_POINTE',int(st=='sorti' and start+timedelta(minutes=e)<now)),('KIT_NON_PRET',int(st=='reserve' and k=='non'))]:
                if n:expected.append((d,c,flag,str(n)))
    a=root/'parc.csv';b=root/'reserv.csv';bad=root/'bad.csv'
    write(a,fields1,parc);write(b,fields2,reserv);write(bad,fields2,[reserv[0],reserv[0]])
    args=lambda bb,out:['--parc',str(a),'--reservations',str(bb),'--le',iso(now),'--rapport',str(out)]
    order=['MATERIEL_ABSENT','INDISPONIBILITE_DECLAREE','CHEVAUCHEMENT','RETOUR_NON_POINTE','KIT_NON_PRET']
    expected.sort(key=lambda r:(order.index(r[2]),-int(r[3]),r[0]))
    def validate(out):
        rows=read(out)
        if not rows or rows[0]!=["dossier","materiel","signal","nombre","action"]:raise ValueError("header mismatch")
        if not all(len(r)==5 and r[4] for r in rows[1:]):raise ValueError("action missing")
        if [tuple(r[:4]) for r in rows[1:]]!=expected:raise ValueError("location oracle mismatch")
    return a,b,bad,args,validate,len(parc)+len(reserv),len(expected)
def fonds(root):
    notices=[];liens=[];expected=[]
    for g in range(1000):
        a,b,c,d,x=[f'{p}{g:04}' for p in 'ABCDX']
        notices.extend([(a,),(b,),(c,),(d,)])
        liens.extend([(a,b,'remplace'),(b,a,'remplace'),(c,d,'remplace'),(c,a,'remplace'),(d,d,'cite'),(a,x,'annexe'),(x,b,'cite'),(x,b,'cite')])
        expected.extend([('CYCLE_REMPLACEMENT',a,b,'remplace'),('CYCLE_REMPLACEMENT',b,a,'remplace'),('REMPLACEMENT_AMBIGU',c,d,'remplace'),('REMPLACEMENT_AMBIGU',c,a,'remplace'),('AUTO_REFERENCE',d,d,'cite'),('CIBLE_ABSENTE',a,x,'annexe'),('SOURCE_ABSENTE',x,b,'cite'),('LIEN_DUPLIQUE',x,b,'cite')])
    a=root/'notices.csv';b=root/'liens.csv';bad=root/'bad.csv'
    write(a,['notice'],notices);write(b,['source','cible','relation'],liens);write(bad,['source','cible','relation'],[(notices[0][0],notices[1][0],'invalid')])
    args=lambda bb,out:[str(a),str(bb),'--rapport',str(out)]
    expected.sort()
    def validate(out):
        rows=read(out)
        if not rows or rows[0]!=["ecart","source","cible","relation"] or [tuple(r) for r in rows[1:]]!=expected:raise ValueError("document oracle mismatch")
    return a,b,bad,args,validate,len(notices)+len(liens),len(expected)
def accueil(root):
    targets=[];agents=[];expected=[]
    for g in range(1000):
        day='2026-01-01';guichet=f'G{g:04}';q=1+g%3
        targets.append((day,guichet,'08:00','12:00',str(q)))
        agents.extend([(day,guichet,'08:00','10:00',f'A{g:04}'),(day,guichet,'09:00','11:00',f'B{g:04}'),(day,guichet,'10:00','12:00',f'C{g:04}')])
        if q>1:
            expected.append((day,guichet,'08:00','09:00',str(q),'1',str(q-1)))
            if q>2:expected.append((day,guichet,'09:00','11:00',str(q),'2',str(q-2)))
            expected.append((day,guichet,'11:00','12:00',str(q),'1',str(q-1)))
    a=root/'objectifs.csv';b=root/'affectations.csv';bad=root/'bad.csv'
    write(a,['jour','guichet','debut','fin','objectif'],targets)
    headers=['jour','guichet','debut','fin','equipe_id']
    write(b,headers,agents);write(bad,headers,[agents[0],agents[0]])
    args=lambda bb,out:[str(a),str(bb),'--rapport',str(out)]
    def validate(out):
        rows=read(out)
        if not rows or rows[0]!=["jour","guichet","debut","fin","objectif","effectif_declare","manque"] or [tuple(r) for r in rows[1:]]!=expected:raise ValueError("coverage oracle mismatch")
    return a,b,bad,args,validate,len(targets)+len(agents),len(expected)


WORKLOADS={"location":location,"fonds":fonds,"accueil":accueil}

def remises(root):
    depots=[];mouvements=[];expected=[]
    for g in range(1600):
        k=f'D{g:04}';p=g%4
        depots.append((k,'2026-01-01','2026-01-10','' if p==1 else f'R{g:04}'))
        if p in (0,3):
            for i,stage in enumerate(('vers_atelier','retour_atelier','remis')):
                ref=f'M{g:04}-{i}'
                mouvements.append((ref,k,stage,f'2026-01-0{i+2}',f'B{g:04}' if i==2 and p==0 else ''))
            if p==3:
                expected.extend([(k,'REMISE_SANS_BORDEREAU',f'M{g:04}-2'),(k,'ECHEANCE_DEPASSEE_SANS_REMISE_VERIFIABLE','')])
        elif p==1:
            expected.extend([(k,'RECEPISSE_ABSENT',''),(k,'ECHEANCE_DEPASSEE_SANS_REMISE_VERIFIABLE','')])
        else:
            mouvements.append((f'M{g:04}-1',k,'retour_atelier','2026-01-03',''))
            expected.extend([(k,'ETAPE_INATTENDUE',f'M{g:04}-1'),(k,'ECHEANCE_DEPASSEE_SANS_REMISE_VERIFIABLE','')])
        if g%2==0:
            x=f'X{g:04}';ref=f'Z{g:04}';mouvements.append((ref,x,'vers_atelier','2026-01-02',''))
            expected.append((x,'MOUVEMENT_SANS_DEPOT',ref))
    a=root/'depots.csv';b=root/'mouvements.csv';bad=root/'bad.csv'
    h1=['dossier','depot','echeance','recepisse'];h2=['mouvement','dossier','etape','date','bordereau']
    write(a,h1,depots);write(b,h2,mouvements);write(bad,h2,[mouvements[0],mouvements[0]])
    expected.sort()
    args=lambda bb,out:[str(a),str(bb),'--date','2026-01-15','--rapport',str(out)]
    def validate(out):
        rows=read(out)
        if not rows or rows[0]!=['dossier','ecart','mouvement'] or [tuple(r) for r in rows[1:]]!=expected:raise ValueError('jewelry workflow oracle mismatch')
    return a,b,bad,args,validate,len(depots)+len(mouvements),len(expected)

def photo(root):
    plan=[];shots=[];expected=[]
    for g in range(1200):
        seance=f'S{g:04}';serie=f'A{g:04}';p=g%5;plan.append((seance,serie,2))
        states=[('livree','livree'),('retenue','retenue'),('a_revoir','a_revoir'),('livree','ecartee'),()]
        vals=states[p]
        for j,status in enumerate(vals):
            shot=f'P{g:04}-{j}'
            # Reverse chronology: the most recent revision is authoritative.
            shots.extend([(seance,serie,shot,2,status),(seance,serie,shot,1,'ecartee' if status!='ecartee' else 'livree')])
        counters=[vals.count(x) for x in ('livree','retenue','a_revoir','ecartee')]
        status=('MINIMUM_DEJA_LIVRE','SELECTION_A_LIVRER','RELECTURE_NECESSAIRE','MINIMUM_NON_COUVERT','PAS_DE_DONNEES')[p]
        expected.append((seance,serie,'2',*[str(x) for x in counters],str(2-counters[0]),status))
        if g%10==0:
            other=f'Z{g:04}';shots.append((seance,other,f'O{g:04}',1,'a_revoir'))
            expected.append((seance,other,'','0','0','1','0','','SERIE_HORS_PLAN'))
    a=root/'plan.csv';b=root/'prises.csv';bad=root/'bad.csv'
    h1=['seance','serie','minimum'];h2=['seance','serie','prise','revision','etat']
    write(a,h1,plan);write(b,h2,shots);write(bad,h2,[shots[0],shots[0]])
    args=lambda bb,out:[str(a),str(bb),'--rapport',str(out)]
    def validate(out):
        rows=read(out)
        if not rows or rows[0]!=['seance','serie','minimum','livrees','retenues','a_revoir','ecartees','reste_a_livrer','etat'] or [tuple(r) for r in rows[1:]]!=expected:raise ValueError('photo delivery oracle mismatch')
    return a,b,bad,args,validate,len(plan)+len(shots),len(expected)

def bat(root):
    import hashlib
    reg=[];expected=[];directory=root/'PDF source';directory.mkdir()
    for g in range(1200):
        k=f'D{g:04}';p='PIECE';idx='V1'
        raw=f'%PDF-1.4\n% TEST FIXTURE {g}\n%%EOF\n'.encode()
        digest=hashlib.sha256(raw).hexdigest();reg.append((k,p,idx,digest))
        case=g%5
        if case in (0,1):
            (directory/f'{k}--{p}--{idx}.pdf').write_bytes(raw if case==0 else raw+b'changed')
        elif case==2:
            (directory/f'{k}--{p}--V2.pdf').write_bytes(raw)
        elif case==4:
            (directory/f'{k}--{p}--V1.pdf').write_bytes(raw)
            (directory/f'{k}--{p}--V2.pdf').write_bytes(raw)
        result=('OCTETS_IDENTIQUES','EMPREINTE_DIVERGENTE','INDICE_DIVERGENT','PDF_ABSENT','PLUSIEURS_PDF_POUR_LA_PIECE')[case]
        expected.append((k,p,idx,result,''))
        if g%10==0:
            x=f'X{g:04}';(directory/f'{x}--{p}--{idx}.pdf').write_bytes(raw);expected.append((x,p,idx,'PIECE_NON_APPROUVEE',''))
        if g%100==0:(directory/f'!nom-{g:04}.pdf').write_bytes(raw)
    (directory/'README.txt').write_text('Synthetic fingerprint input, not a document to publish.')
    wrong=[('','','','NOM_PDF_NON_CONFORME',str(i)) for i,x in enumerate(sorted(directory.iterdir(),key=lambda z:z.name),1) if x.name.startswith('!nom-')]
    expected=wrong+sorted(expected,key=lambda row:(row[0].casefold(),row[1].casefold()))
    a=root/'registre.csv';bad=root/'bad.csv';header=['dossier','piece','indice','sha256']
    write(a,header,reg);write(bad,header,[reg[0],reg[0]])
    args=lambda aa,out:[str(aa),str(directory),'--rapport',str(out)]
    def validate(out):
        rows=read(out)
        if not rows or rows[0]!=['dossier','piece','indice','statut','position_nom_non_conforme'] or [tuple(r) for r in rows[1:]]!=expected:raise ValueError('PDF fingerprint oracle mismatch')
    return a,directory,bad,args,validate,len(reg)+len(list(directory.iterdir())),len(expected)

WORKLOADS.update({'remises':remises,'photo':photo,'bat':bat})

def architecte(root):
    reg=[];rem=[];first=[];second=[]
    for g in range(1600):
        k=f'P{g:04}';p=g%5;reg.append((k,'V2','oui' if p in (1,2,3) else 'non'))
        if p==0: first.append((k,'PIECE_ABSENTE','V2',''))
        else:
            proposed='V1' if p==1 else 'V2'
            review='' if p==2 else proposed
            bord='' if p==3 else 'B1'
            rem.append((k,proposed,review,bord))
            if p==1:first.append((k,'INDICE_DIVERGENT','V2','V1'))
            if p==2:first.append((k,'RELECTURE_A_CONFIRMER','V2','V2'))
            if p==3:second.append((k,'BORDEREAU_NON_REFERENCE','','V2'))
        if g%4==0:
            orphan=f'X{g:04}';rem.append((orphan,'V1','',''))
            second.extend([(orphan,'HORS_REGISTRE','','V1'),(orphan,'BORDEREAU_NON_REFERENCE','','V1')])
    a=root/'registre.csv';b=root/'remise.csv';bad=root/'bad.csv'
    h1=['reference','indice_attendu','relecture_exigee'];h2=['reference','indice_propose','indice_relu','bordereau']
    write(a,h1,reg);write(b,h2,rem);write(bad,h2,[rem[0],rem[0]])
    expected=sorted(first,key=lambda x:x[0])+sorted(second,key=lambda x:x[0])
    args=lambda bb,out:[str(a),str(bb),str(out)]
    def validate(out):
        rows=read(out)
        if rows[0]!=['reference','signal','attendu','propose','action'] or any(len(r)!=5 or not r[4] for r in rows[1:]) or [tuple(r[:4]) for r in rows[1:]]!=expected:raise ValueError('architecture metadata oracle mismatch')
    return a,b,bad,args,validate,len(reg)+len(rem),len(expected)

def service(root):
    prog=[];accord=[];expected=[]
    for g in range(1800):
        k=f'E{g:04}';p=g%6;d='2026-01-15'
        prog.append((k,d,'V2',0 if p==4 else 100,'annule' if p==0 else 'prevu'))
        def emit(s,c,x=''):expected.append((k,d,s,c,str(x)))
        if p==0:
            if g%4==0:
                accord.append((k,d,'V2',100,'confirme'));emit('a_verifier','ACCORD_SUR_EVENEMENT_ANNULE')
            else:emit('hors_service','ANNULE')
        elif p==1:
            emit('a_confirmer','ACCORD_ABSENT')
        elif p==2:
            accord.append((k,'2026-01-16','V1',100,'provisoire'))
            emit('a_confirmer','ACCORD_PROVISOIRE');emit('a_verifier','DATE_DIVERGENTE','2026-01-16');emit('a_verifier','BRIEF_DIVERGENT','V1')
        elif p==3:
            accord.append((k,d,'V2',95,'confirme'));emit('a_verifier','PORTIONS_DECLAREES_INSUFFISANTES','5')
        elif p==4:
            accord.append((k,d,'V2',100,'confirme'));emit('a_confirmer','EFFECTIF_NON_RENSEIGNE')
        else:
            accord.append((k,d,'V2',100,'confirme'));emit('rapproche','CHAMPS_CONCORDANTS')
        if g%10==0:
            outside=f'X{g:04}';accord.append((outside,d,'V1',10,'confirme'));expected.append((outside,'','a_verifier','CONFIRMATION_HORS_REGISTRE',''))
    a=root/'programme.csv';b=root/'accords.csv';bad=root/'bad.csv'
    h1=['evenement','date','indice','convives','programme'];h2=['evenement','date','indice','portions','accord']
    write(a,h1,prog);write(b,h2,accord);write(bad,h2,[accord[0],accord[0]])
    expected.sort(key=lambda x:x[0])
    args=lambda bb,out:[str(a),str(bb),'--debut','2026-01-01','--fin','2026-01-31','--rapport',str(out)]
    def validate(out):
        rows=read(out)
        if rows[0]!=['evenement','date','etat','ecart','detail'] or [tuple(r) for r in rows[1:]]!=expected:raise ValueError('event confirmation oracle mismatch')
    return a,b,bad,args,validate,len(prog)+len(accord),len(expected)

def projection(root):
    plan=[];cat=[];expected=[]
    for g in range(1800):
        k=f'S{g:04}';p=g%6;support=f'D{g:04}';film=f'F{g:04}'
        plan.append((k,film,support,'V2','fr-FR','en'))
        def emit(state,code,a='',b=''):expected.append((k,support,state,code,a,b))
        if p==0:emit('A_VERIFIER','SUPPORT_ABSENT_DU_CATALOGUE');continue
        row=[support,film,'V2','fr-fr','en','declare_disponible']
        if p==1:row[1]='AUTRE';row[2]='V1';emit('A_VERIFIER','FILM_DIVERGENT',film,'AUTRE');emit('A_VERIFIER','INDICE_DIVERGENT','V2','V1')
        elif p==2:row[3]='inconnu';row[4]='aucun';emit('A_CONFIRMER','AUDIO_NON_RENSEIGNE','fr-FR','inconnu');emit('A_VERIFIER','SOUS_TITRES_DIVERGENT','en','aucun')
        elif p==3:row[5]='indisponible';emit('A_VERIFIER','DISPONIBILITE_INDISPONIBLE','declare_disponible','indisponible')
        elif p==4:row[5]='inconnue';emit('A_CONFIRMER','DISPONIBILITE_INCONNUE','declare_disponible','inconnue')
        else:emit('CONCORDANCE_DECLAREE','DONNEES_CONCORDANTES')
        cat.append(row)
    a=root/'planning.csv';b=root/'supports.csv';bad=root/'bad.csv'
    h1=['seance','film','support','indice','audio','sous_titres'];h2=['support','film','indice','audio','sous_titres','disponibilite']
    write(a,h1,plan);write(b,h2,cat);write(bad,h2,[cat[0],cat[0]])
    args=lambda bb,out:[str(a),str(bb),'--rapport',str(out)]
    def validate(out):
        rows=read(out)
        if rows[0]!=['seance','support','etat','ecart','attendu','declare'] or [tuple(r) for r in rows[1:]]!=expected:raise ValueError('projection version oracle mismatch')
    return a,b,bad,args,validate,len(plan)+len(cat),len(expected)

WORKLOADS.update({'architecte':architecte,'service':service,'projection':projection})

# These three historical modules accept comma-separated registries and produce
# structured JSON. The independent oracles below construct the expected result
# directly from explicit, deliberately distinct case classes.
def comma_pair(root, h1,h2, first,second,expected):
    import json
    a=root/'registre.csv';b=root/'constats.csv';bad=root/'doublon.csv'
    def save(path,header,rows):
        with path.open('w',encoding='utf-8-sig',newline='') as f:
            csv.writer(f).writerows([header,*rows])
    save(a,h1,first);save(b,h2,second);save(bad,h2,[second[0],second[0]])
    def validate(out):
        actual=json.loads(out.read_bytes())
        if actual!=expected:raise ValueError('independent JSON oracle mismatch')
    return a,b,bad,lambda bb,out:[str(a),str(bb),'--sortie',str(out)],validate,len(first)+len(second),len(expected['ecarts'])

def sav_accessoires(root):
    d=[];r=[];errors=[]
    for g in range(600):
        k=f'T{g:04}';shared=f'R{k}'
        for suffix,quantity,actual,receipt,flags in (
            ('A',3,3,shared,['RECU_PARTAGE_ENTRE_TICKETS']),
            ('B',3,1,f'R{k}B',['MANQUANT']),
            ('C',3,4,shared,['EN_TROP','RECU_PARTAGE_ENTRE_TICKETS']),
            ('D',3,3,'',['RECU_ABSENT']),
            ('E',0,1,f'R{k}E',['TICKET_NON_REFERENCE','EN_TROP'])):
            ticket=k+suffix
            if quantity:d.append((ticket,'KIT',quantity))
            r.append((ticket,'KIT',actual,receipt))
            errors.append(dict(ticket=ticket,code='KIT',depose=quantity,restitue=actual,ecarts=flags))
    expected=dict(tickets_depot=2400,lignes_comparees=3000,ecarts=errors)
    return comma_pair(root,['ticket','code','quantite'],['ticket','code','quantite','recu'],d,r,expected)

def transmissions(root):
    a=[];b=[];errors=[]
    for g in range(600):
        k=f'D{g:04}'
        for suffix in 'ABCD':a.append((k,suffix,'BUREAU','R2'))
        b.extend([(k,'A','BUREAU','R2',2,'ACCUSE'),(k,'A','BUREAU','R1',1,'ACCUSE'),
                  (k,'C','BUREAU','R2',2,'RETIRE'),(k,'C','BUREAU','R2',1,'ACCUSE'),
                  (k,'D','BUREAU','R1',1,'ACCUSE'),(k,'E','ARCHIVES','R1',1,'ACCUSE')])
        for doc,service,wanted,actual,state in (
            ('B','BUREAU','R2',None,'SANS_ACCUSE'),('C','BUREAU','R2','R2','ACCUSE_RETIRE'),
            ('D','BUREAU','R2','R1','REVISION_DIFFERENTE'),('E','ARCHIVES',None,'R1','NON_ATTENDU')):
            errors.append(dict(dossier=k,document=doc,service=service,revision_attendue=wanted,revision_journal=actual,etat=state))
    expected=dict(remises_attendues=2400,journal_evenements=3600,conformes=600,ecarts=errors)
    return comma_pair(root,['dossier','document','service','revision'],['dossier','document','service','revision','sequence','statut'],a,b,expected)

def catalogue_canaux(root):
    a=[];b=[];errors=[]
    for g in range(600):
        k=f'C{g:04}'
        a.extend([(k,'A','WEB','ACTIF','R2'),(k,'B','MAGASIN','ACTIF','R2'),
                  (k,'C','WEB','RETIRE','R2'),(k,'D','WEB','ACTIF','R2'),(k,'E','MAGASIN','RETIRE','R2')])
        b.extend([(k,'A','WEB','R2'),(k,'C','WEB','R2'),(k,'D','WEB','R1'),(k,'F','MAGASIN','R1')])
        for variant,channel,target,current,reason in (
            ('B','MAGASIN','R2',None,'VARIANTE_NON_DIFFUSEE'),('C','WEB','R2','R2','RETRAIT_MANQUANT'),
            ('D','WEB','R2','R1','REVISION_DIFFERENTE'),('F','MAGASIN',None,'R1','VARIANTE_HORS_PLAN')):
            errors.append(dict(collection=k,variante=variant,canal=channel,revision_plan=target,revision_export=current,motif=reason))
    expected=dict(plan=3000,export=2400,canaux={'WEB':{'verifiees':1800,'a_corriger':1200},'MAGASIN':{'verifiees':1800,'a_corriger':1200}},ecarts=errors)
    return comma_pair(root,['collection','variante','canal','etat','revision'],['collection','variante','canal','revision'],a,b,expected)

WORKLOADS.update({'sav_accessoires':sav_accessoires,'transmissions':transmissions,'catalogue_canaux':catalogue_canaux})

def portfolio_motion(root):
    import json
    from collections import Counter
    before=[];after=[];moves=[]
    templates=[
      (None,('OUVERT','DECOUVERTE'),'NOUVEAU_DANS_EXPORT'),
      (('OUVERT','NEGOCIATION'),None,'ABSENT_DU_SECOND_EXPORT'),
      (('OUVERT','NEGOCIATION'),('GAGNE',''),'CLOTURE_GAGNE'),
      (('PERDU',''),('OUVERT','PROPOSITION'),'REOUVERT'),
      (('GAGNE',''),('PERDU',''),'CLOTURE_REQUALIFIEE'),
      (('OUVERT','DECOUVERTE'),('OUVERT','NEGOCIATION'),'ETAPE_AVANCEE'),
      (('OUVERT','PROPOSITION'),('OUVERT','DECOUVERTE'),'ETAPE_RECULEE'),
      (('OUVERT','PROPOSITION'),('OUVERT','PROPOSITION'),None),
    ]
    for g in range(500):
        for j,(a,b,kind) in enumerate(templates):
            k=f'D{g:04}-{j}'
            if a:before.append(dict(id=k,etat=a[0],etape=a[1]))
            if b:after.append(dict(id=k,etat=b[0],etape=b[1]))
            if kind:moves.append(dict(id=k,mouvement=kind,etat_avant=a[0] if a else None,etat_apres=b[0] if b else None,etape_avant=a[1] if a else None,etape_apres=b[1] if b else None))
    a=root/'avant.json';b=root/'apres.json';bad=root/'doublon.json'
    for path,day,lines in [(a,'2026-12-24',before),(b,'2026-12-25',after),(bad,'2026-12-25',[after[0],after[0]])]:
        path.write_text(json.dumps(dict(perimetre='P',jour=day,lignes=lines)),encoding='utf8')
    expected=dict(perimetre='P',jour_avant='2026-12-24',jour_apres='2026-12-25',dossiers_avant=len(before),dossiers_apres=len(after),mouvements=moves,compteurs=dict(Counter(x['mouvement'] for x in moves)))
    def validate(out):
        if json.loads(out.read_bytes())!=expected:raise ValueError('portfolio independent oracle mismatch')
    return a,b,bad,lambda bb,out:[str(a),str(bb),'--sortie',str(out)],validate,len(before)+len(after),len(moves)

def correction_history(root):
    import json
    base=[];journal=[];expected=[]
    for g in range(500):
        k=f'C{g:04}';lot=f'L{g:04}'
        for suffix,due in [('A','2026-12-20'),('B','2026-12-20'),('C','2026-12-20'),('D','2026-12-25'),('E','2026-12-27')]:base.append((k+suffix,lot,due))
        journal.extend([(k+'B','2026-12-21',1,'close'),(k+'C','2026-12-22',1,'close'),
                        (k+'C','2026-12-23',2,'rouverte'),(k+'D','2026-12-24',1,'ouverte'),
                        (k+'E','2026-12-24',1,'ouverte'),(k+'E','2026-12-26',2,'close'),
                        (k+'X','2026-12-24',1,'ouverte')])
        for suffix,l,due,last,state,status in [
            ('A',lot,'2026-12-20',None,None,'sans_historique'),
            ('B',lot,'2026-12-20','2026-12-21','close','close_hors_delai'),
            ('C',lot,'2026-12-20','2026-12-23','rouverte','rouverte_en_retard'),
            ('D',lot,'2026-12-25','2026-12-24','ouverte','a_traiter_aujourdhui'),
            ('E',lot,'2026-12-27','2026-12-24','ouverte','a_venir'),
            ('X',None,None,'2026-12-24','ouverte','journal_sans_correction')]:
            expected.append(dict(correction=k+suffix,lot=l,echeance=due,dernier_evenement=last,etat=state,statut=status))
    a=root/'corrections.csv';b=root/'journal.csv';bad=root/'doublon.csv'
    write(a,['correction','lot','echeance'],base);write(b,['correction','date','sequence','etat'],list(reversed(journal)));write(bad,['correction','date','sequence','etat'],[journal[0],journal[0]])
    def validate(out):
        if json.loads(out.read_bytes())!=dict(au='2026-12-25',corrections=expected):raise ValueError('correction independent oracle mismatch')
    return a,b,bad,lambda bb,out:['--corrections',str(a),'--journal',str(bb),'--au','2026-12-25','--rapport',str(out)],validate,len(base)+len(journal),len(expected)

def campaign_visas(root):
    import json
    plan=[];visas=[];expected=[]
    for g in range(1000):
        k=f'P{g:04}';channel=f'WEB{g:04}';start='2026-12-25T10:00Z';end='2026-12-25T12:00Z'
        for suffix,version,t,approved,flags in [('A','V2',start,'V2',[]),('B','V1',end,'V2',['version_non_visee','visa_expire','creneau_partage']),('C','V1',end,None,['visa_absent','creneau_partage'])]:
            support=k+suffix;plan.append((support,support,channel,version,t))
            if approved:visas.append((support,channel,approved,start,end))
            expected.append(dict(publication=support,support=support,canal=channel,creneau=t,version=version,version_visee=approved,ecarts=flags))
    a=root/'planning.csv';b=root/'visas.csv';bad=root/'doublon.csv'
    write(a,['publication','support','canal','version','creneau'],plan);write(b,['support','canal','version','debut','fin'],visas);write(bad,['support','canal','version','debut','fin'],[visas[0],visas[0]])
    def validate(out):
        if json.loads(out.read_bytes())!=dict(pretes=1000,total=3000,revue=expected):raise ValueError('campaign independent oracle mismatch')
    return a,b,bad,lambda bb,out:['--planning',str(a),'--visas',str(bb),'--rapport',str(out)],validate,len(plan)+len(visas),len(expected)

WORKLOADS.update({'portfolio_motion':portfolio_motion,'correction_history':correction_history,'campaign_visas':campaign_visas})

def metier_plan_report(root,h1,h2,plan,releve,expected,nrows):
    import json
    a=root/'plan.csv';b=root/'releve.csv';bad=root/'doublon.csv'
    write(a,h1,plan);write(b,h2,releve);write(bad,h2,[releve[0],releve[0]])
    def validate(out):
        if json.loads(out.read_bytes())!=expected:raise ValueError('independent planning JSON oracle mismatch')
    return a,b,bad,lambda bb,out:['--plan',str(a),'--releve',str(bb),'--rapport',str(out)],validate,len(plan)+len(releve),nrows

def campaign_metrics(root):
    from fractions import Fraction
    plan=[];actual=[];rows=[]
    for g in range(500):
        k=f'C{g:04}';d='2026-12-01';f='2026-12-07'
        for suffix in 'ABCDE':plan.append((k,suffix,d,f))
        impressions=100+g%19;clicks=1+g%9
        actual.extend([(k,'A',d,f,impressions,clicks),(k,'B',d,f,0,0),(k,'C',d,f,10,11),
                       (k,'D',d,'2026-12-08',100,10),(k,'F',d,f,20,1)])
        for channel,status,rate in [('A','mesure_comparable',int(Fraction(10000*clicks,impressions))),('B','pas_exposition',None),
                                    ('C','compteurs_incoherents',None),('D','periode_divergente',None),
                                    ('E','mesure_absente',None),('F','hors_perimetre',None)]:
            rows.append(dict(campagne=k,canal=channel,statut=status,taux_clics_points_base=rate))
    return metier_plan_report(root,['campagne','canal','date_debut','date_fin'],['campagne','canal','date_debut','date_fin','expositions','clics'],plan,actual,dict(revue=rows),len(rows))

def acceptance_coverage(root):
    p=[];a=[];rows=[]
    for g in range(500):
        k=f'E{g:04}'
        for suffix in 'ABCDE':p.append((k,suffix,'V2'))
        a.extend([(k,'A','V2','reussi'),(k,'B','V2','echoue'),(k,'C','V2','bloque'),(k,'D','V1','reussi'),(k,'F','V2','reussi')])
        for case,wanted,got,status in [('A','V2','V2','reussi'),('B','V2','V2','echoue'),('C','V2','V2','bloque'),('D','V2','V1','version_obsolete'),('E','V2',None,'non_execute'),('F',None,'V2','hors_perimetre')]:
            rows.append(dict(exigence=k,cas=case,revision_voulue=wanted,revision_testee=got,statut=status))
    return metier_plan_report(root,['exigence','cas','revision'],['exigence','cas','revision','resultat'],p,a,dict(pretes=500,revue=rows),len(rows))

def timing_sequences(root):
    p=[];a=[];rows=[]
    for g in range(500):
        k=f'S{g:04}';start=100+g;end=start+20
        for suff,actual,flags in [('A',(start,end),[]),('B',(start-1,end),['debut_trop_tot']),
                ('C',(start-1,end+1),['debut_trop_tot','fin_trop_tard']),('D',None,['sequence_non_relevee']),
                ('E',(start,end),['sequence_hors_feuille'])]:
            key=k+suff
            plan=None if suff=='E' else dict(sequence=key,debut_min_s=start,fin_max_s=end)
            releve=dict(sequence=key,debut_releve_s=actual[0],fin_releve_s=actual[1]) if actual else None
            if plan:p.append(tuple(plan.values()))
            if releve:a.append(tuple(releve.values()))
            rows.append(dict(sequence=key,attendu=plan,releve=releve,statut=flags[0] if flags else 'concordant',ecarts=flags))
    return metier_plan_report(root,['sequence','debut_min_s','fin_max_s'],['sequence','debut_releve_s','fin_releve_s'],p,a,dict(revue=rows),len(rows))

WORKLOADS.update({'campaign_metrics':campaign_metrics,'acceptance_coverage':acceptance_coverage,'timing_sequences':timing_sequences})

def document_reviews(root):
    p=[];a=[];rows=[];coverage={}
    for g in range(500):
        k=f'D{g:04}'
        p.extend((k,s,'V2') for s in 'ABCDE')
        a.extend([(k,'A','V2','lu'),(k,'B','V2','reserve'),(k,'C','V2','relecture'),(k,'D','V1','lu'),(k,'F','V2','lu')])
        for reader,wanted,got,status in [('A','V2','V2','lu'),('B','V2','V2','reserve'),('C','V2','V2','relecture'),('D','V2','V1','avis_version_obsolete'),('E','V2',None,'avis_manquant'),('F',None,'V2','lecteur_non_prevu')]:
            rows.append(dict(document=k,lecteur=reader,revision_voulue=wanted,revision_lue=got,statut=status))
        coverage[k]={'attendus':5,'lus':1}
    return metier_plan_report(root,['document','lecteur','revision'],['document','lecteur','revision','avis'],p,a,dict(revue=rows,couverture=coverage),len(rows))

def transfer_receipts(root):
    p=[];a=[];rows=[]
    for g in range(500):
        k=f'T{g:04}';depart='2026-12-10';recu='2026-12-11';early='2026-12-09'
        p.extend((k+s,'SOURCE','DEST',depart) for s in 'ABCDE')
        a.extend([(k+'A','DEST',recu),(k+'B','DEST',early),(k+'C','OTHER',recu),(k+'D','OTHER',early),(k+'F','DEST',recu)])
        for suffix,wanted,got,flags in [('A','DEST','DEST',[]),('B','DEST','DEST',['reception_avant_depart']),('C','DEST','OTHER',['site_divergent']),('D','DEST','OTHER',['reception_avant_depart','site_divergent']),('E','DEST',None,['reception_non_renseignee']),('F',None,'DEST',['transfert_non_reference'])]:
            rows.append(dict(transfert=k+suffix,site_attendu=wanted,site_recepteur=got,statut=flags[0] if flags else 'concordant',ecarts=flags))
    return metier_plan_report(root,['transfert','source','site_attendu','date_depart'],['transfert','site_recepteur','date_recue'],p,a,dict(revue=rows),len(rows))

def return_appointments(root):
    p=[];a=[];rows=[]
    for g in range(400):
        k=f'R{g:04}';d='2026-12-20';early='2026-12-19';late='2026-12-21'
        p.extend((k+s,d,'V2') for s in 'ABCDEFG')
        a.extend([(k+'A',d,'V2','confirmee'),(k+'B',early,'V2','confirmee'),(k+'C',late,'V2','confirmee'),(k+'D',d,'V1','confirmee'),(k+'E',d,'V2','annulee'),(k+'F',d,'V2','proposee'),(k+'H',d,'V2','confirmee')])
        for suf,wanted,got,status in [('A',d,d,'date_confirmee'),('B',d,early,'date_avancee'),('C',d,late,'date_repoussee'),('D',d,d,'revision_obsolete'),('E',d,d,'annulation_a_verifier'),('F',d,d,'proposition_non_confirmee'),('G',d,None,'sans_confirmation'),('H',None,d,'hors_dossier')]:
            rows.append(dict(dossier=k+suf,date_annoncee=wanted,date_relevee=got,statut=status))
    return metier_plan_report(root,['dossier','date_annoncee','revision_engagement'],['dossier','date_confirmee','revision_engagement','confirmation'],p,a,dict(revue=rows),len(rows))

WORKLOADS.update({'document_reviews':document_reviews,'transfer_receipts':transfer_receipts,'return_appointments':return_appointments})
