"""Reviewed concrete workflows tied to existing D1401 and D1225 needs."""
PORTFOLIO = """import heapq,re
from collections import defaultdict
from datetime import date
seen=set();staff=defaultdict(list);requests=[];sectors=set()
for r in rows:
    kind,key,sector=r['kind'],r['entity_id'],r['sector']
    if kind not in ('agent','request') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (key,sector)) or (kind,key) in seen:raise ValueError('invalid or duplicate identity')
    seen.add((kind,key));cap=integer(r['capacity'])
    if kind=='agent':
        if r['received_date'] or cap>100000:raise ValueError('invalid agent capacity')
        sectors.add(sector)
        if cap:heapq.heappush(staff[sector],(0,key,cap))
    else:
        if cap:raise ValueError('request capacity must be zero')
        day=date.fromisoformat(r['received_date'])
        if day.isoformat()!=r['received_date']:raise ValueError('invalid date format')
        requests.append((day,key,sector))
for day,key,sector in sorted(requests):
    q=staff[sector]
    if not q:out.append([key,sector,'','', 'capacity_exhausted' if sector in sectors else 'unknown_sector']);continue
    load,agent,capacity=heapq.heappop(q);load+=1;remaining=capacity-load
    out.append([key,sector,agent,remaining,'proposed'])
    if remaining:heapq.heappush(q,(load,agent,capacity))"""
BUFFER = """import re
from collections import defaultdict
groups=defaultdict(list);seen=set()
for r in rows:
    key,cabin=r['appointment_id'],r['cabin_id']
    if key in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (key,cabin)):raise ValueError('invalid or duplicate appointment')
    seen.add(key);start,end,required=(integer(r[k]) for k in ('start_minute','end_minute','required_buffer_minutes'))
    if end<=start or required>1440:raise ValueError('invalid interval or buffer')
    groups[cabin].append((start,key,end,required))
for cabin,slots in sorted(groups.items()):
    latest=None
    for start,key,end,required in sorted(slots):
        if latest is not None:
            prior_end,prior=latest;gap=start-prior_end
            if gap<required:out.append([cabin,prior,key,gap,required,required-gap,'overlap' if gap<0 else 'buffer_short'])
        if latest is None or end>latest[0] or end==latest[0] and key<latest[1]:latest=(end,key)"""
FOLLOWUP = """import re
from datetime import date,timedelta
seen=set()
for r in rows:
    key=r['quote_id']
    if key in seen or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',key):raise ValueError('invalid or duplicate quote')
    seen.add(key)
    dates={}
    for col in ('sent_date','review_date','last_followup_date'):
        raw=r[col]
        if col=='last_followup_date' and not raw:dates[col]=None;continue
        parsed=date.fromisoformat(raw)
        if parsed.isoformat()!=raw:raise ValueError('invalid date format')
        dates[col]=parsed
    sent,review,last=(dates[k] for k in ('sent_date','review_date','last_followup_date'))
    count,cap,grace=(integer(r[k]) for k in ('attempts','max_attempts','grace_days'))
    if cap>100 or count>100 or grace>365 or sent>review or (last is None)!=(count==0) or last and not sent<=last<=review:raise ValueError('inconsistent follow-up history')
    if r['answered'] not in ('yes','no') or r['closed'] not in ('yes','no'):raise ValueError('invalid state')
    due=(last or sent)+timedelta(days=grace)
    status='closed' if r['closed']=='yes' else 'answered' if r['answered']=='yes' else 'limit_reached' if count>=cap else 'waiting' if review<due else 'draft_ready'
    draft='Bonjour, je reviens vers vous au sujet du devis '+key+'. Souhaitez-vous un complément d’information ?' if status=='draft_ready' else ''
    out.append([key,due.isoformat(),max(0,(review-due).days) if status=='draft_ready' else 0,status,draft])"""
WORKFLOWS={
 'SALES-SECTOR-PORTFOLIO-ALLOCATION':(
  'kind,entity_id,sector,capacity,received_date','request_id,sector,agent_id,remaining_capacity,status',
  'agent,A,North,2,\nagent,B,North,1,\nrequest,R2,North,0,2026-01-02\nrequest,R1,North,0,2026-01-01\nrequest,R3,North,0,2026-01-03\nrequest,R4,North,0,2026-01-04\nrequest,R5,South,0,2026-01-04\n',
  [['R1','North','A','1','proposed'],['R2','North','B','0','proposed'],['R3','North','A','0','proposed'],['R4','North','','','capacity_exhausted'],['R5','South','','','unknown_sector']],PORTFOLIO),
 'SERVICE-CABIN-BUFFER-AUDIT':(
  'appointment_id,cabin_id,start_minute,end_minute,required_buffer_minutes','cabin_id,prior_id,appointment_id,gap_minutes,required_minutes,missing_minutes,status',
  'A,C,10,40,0\nB,C,30,35,5\nD,C,42,60,5\nE,C,65,75,5\nF,X,10,20,5\n',
  [['C','A','B','-10','5','15','overlap'],['C','A','D','2','5','3','buffer_short']],BUFFER),
 'SALES-FOLLOWUP-DRAFT-SCHEDULE':(
  'quote_id,sent_date,review_date,last_followup_date,attempts,max_attempts,grace_days,answered,closed','quote_id,eligible_date,days_late,status,draft',
  'Q1,2026-01-01,2026-01-05,,0,3,3,no,no\nQ2,2026-01-01,2026-01-05,2026-01-04,1,3,3,no,no\nQ3,2026-01-01,2026-01-05,2026-01-04,1,1,3,no,no\nQ4,2026-01-01,2026-01-05,,0,3,3,yes,no\n',
  [['Q1','2026-01-04','1','draft_ready','Bonjour, je reviens vers vous au sujet du devis Q1. Souhaitez-vous un complément d’information ?'],['Q2','2026-01-07','0','waiting',''],['Q3','2026-01-07','0','limit_reached',''],['Q4','2026-01-04','0','answered','']],FOLLOWUP)
}
GUIDES={
 'SALES-SECTOR-PORTFOLIO-ALLOCATION':('Proposition d’affectation des demandes par secteur et capacité','Entrer les agents avec capacité restante explicite en dossiers et les demandes datées. Trie les demandes les plus anciennes, choisit dans le même secteur l’agent le moins chargé depuis le début du lot puis par identifiant. Refuse les doublons, distingue capacité épuisée et secteur inconnu. Ne modifie pas le CRM.'),
 'SERVICE-CABIN-BUFFER-AUDIT':('Audit des temps tampons entre prestations en cabine','Entrer l’identifiant unique, la cabine, les bornes en minutes sur un même repère continu et le tampon requis avant chaque prestation. Repère le précédent intervalle se terminant le plus tard, y compris les chevauchements imbriqués. Les bornes jointives sont compatibles si tampon zéro. Aucun changement de planning.'),
 'SALES-FOLLOWUP-DRAFT-SCHEDULE':('Préparation locale des relances de devis','Entrer les dates ISO, historique déclaré, maximum et délai de grâce, réponse et clôture. Calcule l’échéance depuis le dernier rappel ou l’envoi, produit une proposition de brouillon générique uniquement quand dû. Aucun envoi, aucun contact, valider destinataire et pertinence manuellement.')
}

# Three further exact catalogue needs. No external actions or variant counting.
CARTON = """import re,math
from collections import defaultdict
boxes=defaultdict(list);items=[];seen=set()
for r in rows:
    kind,key,category=(r[k] for k in ('kind','id','category'))
    if kind not in ('item','carton') or (kind,key) in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (key,category)):raise ValueError('invalid identity')
    seen.add((kind,key))
    dims=sorted(integer(r[k]) for k in ('length_mm','width_mm','height_mm'))
    mass=integer(r['mass_g'])
    if not all(0<d<=100000 for d in dims) or not 0<mass<=10**9:raise ValueError('invalid dimensions or mass')
    if kind=='carton':
        if len(boxes[category])>=500:raise ValueError('carton category limit')
        boxes[category].append((math.prod(dims),key,dims,mass))
    else:items.append((key,category,dims,mass))
for candidates in boxes.values():candidates.sort(key=lambda c:(c[0],c[1]))
for key,category,dims,mass in sorted(items):
    chosen=next((c for c in boxes[category] if mass<=c[3] and all(x<=y for x,y in zip(dims,c[2]))),None)
    if chosen:out.append([key,chosen[1],chosen[0],chosen[0]-math.prod(dims),'fits'])
    else:out.append([key,'','','','no_fit' if boxes[category] else 'unknown_category'])"""

TAG_SEQUENCE = """import re
simple=re.compile(r'<(/?)([A-Za-z][A-Za-z0-9_.:-]{0,39})(/?)>')
seen=set()
def shape(text):
    stack=[];tokens=[];offset=0
    for token in simple.finditer(text):
        if any(c in text[offset:token.start()] for c in '<>'):return None,'unsupported_syntax'
        offset=token.end();opening,name,closing=token.groups()
        if opening and closing:return None,'unsupported_syntax'
        if opening:
            if not stack or stack.pop()!=name:return None,'unbalanced'
            tokens.append(('end',name))
        elif closing:tokens.append(('single',name))
        else:stack.append(name);tokens.append(('start',name))
    if any(c in text[offset:] for c in '<>'):return None,'unsupported_syntax'
    if stack:return None,'unbalanced'
    return tokens,'valid'
for r in rows:
    key=r['segment_id']
    if key in seen or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',key):raise ValueError('invalid segment identifier')
    seen.add(key)
    a,ast=shape(r['source']);b,bst=shape(r['target'])
    status='source_'+ast if ast!='valid' else 'target_'+bst if bst!='valid' else 'match' if a==b else 'sequence_mismatch'
    out.append([key,len(a) if a is not None else '',len(b) if b is not None else '',status])"""

CYCLE_COUNT = """import re
from datetime import date
seen=set();schedule=[];freq={};shared=None
for r in rows:
    key=(r['position_id'],r['sku']);abc=r['abc']
    if key in seen or abc not in ('A','B','C') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in key):raise ValueError('invalid position')
    seen.add(key)
    review=date.fromisoformat(r['review_date']);last=date.fromisoformat(r['last_count_date']) if r['last_count_date'] else None
    if review.isoformat()!=r['review_date'] or last and (last.isoformat()!=r['last_count_date'] or last>review):raise ValueError('invalid count chronology')
    days,minutes,capacity=(integer(r[k]) for k in ('frequency_days','estimated_minutes','capacity_minutes'))
    if not 1<=days<=3660 or not 1<=minutes<=1440 or capacity>1000000:raise ValueError('invalid frequency or capacity')
    if freq.setdefault(abc,days)!=days:raise ValueError('inconsistent class frequency')
    if shared is None:shared=(review,capacity)
    if shared!=(review,capacity):raise ValueError('one round and capacity required')
    elapsed=(review-last).days if last else None
    rank=-1 if elapsed is None else 0 if elapsed>=days else 1
    overdue=None if elapsed is None else max(0,elapsed-days)
    schedule.append((rank,-(overdue or 0),abc,*key,minutes,overdue))
remaining=shared[1] if shared else 0
for rank,neg,abc,pos,sku,minutes,overdue in sorted(schedule):
    status='not_due' if rank==1 else 'deferred' if minutes>remaining else 'scheduled'
    if status=='scheduled':remaining-=minutes
    out.append([pos,sku,abc,'' if overdue is None else overdue,minutes if status=='scheduled' else 0,remaining,status])"""

WORKFLOWS.update({
 'LOGISTICS-CARTON-DIMENSION-MATCH':(
  'kind,id,category,length_mm,width_mm,height_mm,mass_g','item_id,carton_id,volume_mm3,unused_volume_mm3,status',
  'carton,C1,fragile,100,80,40,500\ncarton,C2,fragile,80,70,30,300\nitem,A,fragile,60,25,70,200\nitem,B,fragile,50,35,90,400\nitem,C,fragile,100,100,40,200\nitem,D,other,1,1,1,1\n',
  [['A','C2','168000','63000','fits'],['B','C1','320000','162500','fits'],['C','','','','no_fit'],['D','','','','unknown_category']],CARTON),
 'TRANSLATION-SIMPLE-TAG-STRUCTURE':(
  'segment_id,source,target','segment_id,source_tokens,target_tokens,status',
  'A,<b>Bonjour</b>,<b>Hello</b>\nB,<b><i>x</i></b>,<i><b>y</b></i>\nC,<b>x</b>,<b>y\nD,<x/>,<x/>\nE,<a href=x>test</a>,test\n',
  [['A','2','2','match'],['B','4','4','sequence_mismatch'],['C','2','','target_unbalanced'],['D','1','1','match'],['E','','0','source_unsupported_syntax']],TAG_SEQUENCE),
 'LOGISTICS-CYCLE-COUNT-ROUND':(
  'position_id,sku,abc,last_count_date,review_date,frequency_days,estimated_minutes,capacity_minutes','position_id,sku,abc,days_overdue,allocated_minutes,remaining_minutes,status',
  'P2,S,A,2026-01-01,2026-01-20,7,5,8\nP1,S,B,,2026-01-20,30,4,8\nP3,S,A,2026-01-13,2026-01-20,7,3,8\nP4,S,C,2026-01-19,2026-01-20,30,2,8\n',
  [['P1','S','B','','4','4','scheduled'],['P2','S','A','12','0','4','deferred'],['P3','S','A','0','3','1','scheduled'],['P4','S','C','0','0','1','not_due']],CYCLE_COUNT),
})
GUIDES.update({
 'LOGISTICS-CARTON-DIMENSION-MATCH':('Présélection du carton adapté aux dimensions et à la masse','Saisir articles et types de cartons disponibles par catégorie exacte. Dimensions intérieures du carton, dimensions de l’article déjà emballé, masse et charge maximale déclarées ; dimensions en mm et masses en g. Présélection d’un seul article par carton, toutes rotations à angle droit permises ; plus petit volume puis identifiant. Ne calcule ni calage, ni empilage, ni stock, ni expédition.'),
 'TRANSLATION-SIMPLE-TAG-STRUCTURE':('Contrôle de la structure des balises de traduction','Une ligne par segment. Vérifie ordre et imbrication des balises simples sans attributs, sensibles à la casse, par exemple <b>, </b> ou <br/>. Signale la source ou la cible mal fermée, les séquences différentes ou les syntaxes non prises en charge ; ne transforme pas le texte et ne prétend pas valider HTML/XML avec attributs.'),
 'LOGISTICS-CYCLE-COUNT-ROUND':('Planification de la ronde des comptages tournants','Une ligne par position et référence avec classe A/B/C, fréquence en jours identique pour la classe, dernier comptage (vide si jamais), date et capacité totale en minutes identiques sur la ronde, durée estimée. Priorité aux positions jamais comptées, puis retard décroissant et classe ; une tâche trop longue est reportée et les suivantes restent admissibles. Proposition seulement, aucun mouvement de stock.')
})
