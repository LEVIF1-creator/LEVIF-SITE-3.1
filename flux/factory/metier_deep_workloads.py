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
