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
