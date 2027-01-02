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

# Three exact professional needs, with bounded local processing and no external action.
FEFO = '''import re,heapq
from collections import defaultdict
from datetime import date
lots=defaultdict(list);requests=[];seen=set()
for r in rows:
    kind,key,sku,unit=(r[k] for k in ('kind','id','sku','unit'))
    if kind not in ('lot','request') or (kind,key) in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in (key,sku,unit)):raise ValueError('invalid or duplicate identity')
    seen.add((kind,key));day=date.fromisoformat(r['date']);qty=integer(r['quantity'])
    if day.isoformat()!=r['date'] or not qty:raise ValueError('invalid date or quantity')
    if kind=='lot':
        if r['released'] not in ('yes','no'):raise ValueError('invalid release status')
        if r['released']=='yes':heapq.heappush(lots[sku,unit],(day,key,qty))
    else:
        if r['released']:raise ValueError('request release must be empty')
        requests.append((day,key,sku,unit,qty))
for day,key,sku,unit,remaining in sorted(requests):
    q=lots[sku,unit]
    while q and q[0][0]<=day:heapq.heappop(q)
    while remaining and q:
        expiration,lot,qty=heapq.heappop(q);used=min(remaining,qty);remaining-=used
        out.append([key,sku,unit,lot,used,remaining,'allocated'])
        if qty>used:heapq.heappush(q,(expiration,lot,qty-used))
    if remaining:out.append([key,sku,unit,'',0,remaining,'shortage'])'''
MEMORY = '''import re,unicodedata
from collections import defaultdict
seen=set();memory=defaultdict(dict);requests=[]
def normalized(value):return ' '.join(unicodedata.normalize('NFC',value).split())
for r in rows:
    kind,key,src_lang,dst_lang=(r[k] for k in ('kind','id','source_lang','target_lang'))
    if kind not in ('memory','request') or (kind,key) in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in (key,src_lang,dst_lang)) or src_lang==dst_lang:raise ValueError('invalid identity or language pair')
    seen.add((kind,key));source=normalized(r['source']);target=r['target'];status=r['approved'];pair=(src_lang,dst_lang,source)
    if not source:raise ValueError('empty source')
    if kind=='memory':
        if status not in ('yes','no') or not target.strip() or target.lstrip().startswith(('=','+','-','@')):raise ValueError('invalid or unsafe memory target')
        if status=='yes':
            previous=memory[pair].get(target);memory[pair][target]=min(previous,key) if previous is not None else key
    else:
        if status or target:raise ValueError('request must have no target or approval')
        requests.append((key,pair))
for key,pair in sorted(requests):
    matches=memory[pair]
    if len(matches)==1:
        target,mid=next(iter(matches.items()));out.append([key,mid,target,1,'suggestion'])
    else:out.append([key,'','',len(matches),'ambiguous' if matches else 'no_match'])'''
ORDER_MATCH = '''import re
from collections import defaultdict
sides=defaultdict(dict)
for r in rows:
    side,doc,line,sku,currency=(r[k] for k in ('side','pair_id','line_id','sku','currency'))
    if side not in ('quote','order') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in (doc,line,sku)) or not re.fullmatch(r'[A-Z]{3}',currency):raise ValueError('invalid document line')
    pair=(doc,line);qty=integer(r['quantity']);price=integer(r['unit_price_cents'])
    if not qty or side in sides[pair]:raise ValueError('invalid quantity or duplicate line')
    sides[pair][side]=(sku,currency,qty,price)
for (doc,line),group in sorted(sides.items()):
    a,b=group.get('quote'),group.get('order')
    if a is None:out.append([doc,line,'',b[0],'',b[1],'',b[2],'','unexpected_order_line']);continue
    if b is None:out.append([doc,line,a[0],'',a[1],'',a[2],'','','missing_order_line']);continue
    differences=[label for i,label in enumerate(('sku','currency','quantity','unit_price')) if a[i]!=b[i]]
    delta=b[2]*b[3]-a[2]*a[3] if a[0]==b[0] and a[1]==b[1] else ''
    out.append([doc,line,a[0],b[0],a[1],b[1],a[2],b[2],delta,'+'.join(differences) or 'match'])'''
WORKFLOWS.update({
 'LOGISTICS-FEFO-LOT-ALLOCATION':('kind,id,sku,unit,date,quantity,released','request_id,sku,unit,lot_id,allocated,remaining,status',
  'lot,L1,S,unit,2027-01-03,3,yes\nlot,L2,S,unit,2027-01-05,4,yes\nlot,L3,S,unit,2027-01-08,10,no\nrequest,R1,S,unit,2027-01-02,5,\nrequest,R2,S,unit,2027-01-05,3,\n',
  [['R1','S','unit','L1','3','2','allocated'],['R1','S','unit','L2','2','0','allocated'],['R2','S','unit','','0','3','shortage']],FEFO),
 'TRANSLATION-APPROVED-MEMORY':('kind,id,source_lang,target_lang,source,target,approved','request_id,memory_id,suggested_target,distinct_targets,status',
  'memory,M1,fr,en,bonjour,hello,yes\nmemory,M2,fr,en,bonjour,hello,yes\nmemory,M3,fr,en,salut,hi,yes\nmemory,M4,fr,en,salut,hey,yes\nrequest,R1,fr,en,bonjour,,\nrequest,R2,fr,en,salut,,\nrequest,R3,fr,de,bonjour,,\n',
  [['R1','M1','hello','1','suggestion'],['R2','','','2','ambiguous'],['R3','','','0','no_match']],MEMORY),
 'SALES-QUOTE-ORDER-RECONCILIATION':('side,pair_id,line_id,sku,currency,quantity,unit_price_cents','pair_id,line_id,quote_sku,order_sku,quote_currency,order_currency,quote_qty,order_qty,delta_cents,status',
  'quote,P,L1,S,EUR,2,100\norder,P,L1,S,EUR,3,90\nquote,P,L2,S,USD,1,100\norder,P,L2,S,EUR,1,100\nquote,P,L3,S,EUR,1,100\norder,P,L4,T,EUR,1,200\n',
  [['P','L1','S','S','EUR','EUR','2','3','70','quantity+unit_price'],['P','L2','S','S','USD','EUR','1','1','','currency'],['P','L3','S','','EUR','','1','','','missing_order_line'],['P','L4','','T','','EUR','','1','','unexpected_order_line']],ORDER_MATCH)
})
GUIDES.update({
 'LOGISTICS-FEFO-LOT-ALLOCATION':('Proposition de prélèvement par échéance de lot','Lots et demandes sur mêmes références et unités, dates ISO, quantités entières positives. Une demande consomme virtuellement les lots libérés dont la date limite est strictement après la date d’utilisation, du plus proche au plus éloigné. Les stocks sont partagés entre demandes par date puis identifiant. Signale les manques. Ne remplace pas un contrôle qualité ni ne modifie les stocks.'),
 'TRANSLATION-APPROVED-MEMORY':('Recherche de segments validés dans une mémoire de traduction','Mémoire et demandes, paire de langues exacte ; normalisation Unicode NFC et espaces de la source, sensible à la casse. Ne suggère une cible que si tous les segments approuvés concordent. Les divergences et absences ne sont pas traduites. Cibles commençant par caractères de formule refusées pour sécurité CSV. Aucune transmission externe.'),
 'SALES-QUOTE-ORDER-RECONCILIATION':('Rapprochement détaillé du devis et de la commande','Une ligne par document et identifiant de ligne de rapprochement explicite, référence, devise, quantité et prix unitaire entier en centimes. Signale lignes manquantes, supplémentaires, références, devises, quantités et prix divergents. Variation totale de la ligne calculée seulement à référence et devise identiques. Aucun paiement, aucun changement de commande.')
})

# Independently model three distinct needs from the existing profession catalogue.
SUPPORT_LEDGER = """import re
from collections import defaultdict
from datetime import date
seen=set();starts={};moves=defaultdict(list)
for r in rows:
    kind,key,partner,support=(r[k] for k in ('kind','id','partner','support'))
    if kind not in ('opening','received','issued') or key in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in (key,partner,support)):raise ValueError('invalid or duplicate identity')
    seen.add(key);raw=r['date'];day=date.fromisoformat(raw);qty=integer(r['quantity']);pair=(partner,support)
    if day.isoformat()!=raw or kind!='opening' and not qty:raise ValueError('invalid date or quantity')
    if kind=='opening':
        if pair in starts:raise ValueError('duplicate opening balance')
        starts[pair]=(day,qty)
    else:moves[pair].append((day,key,kind,qty))
for pair in sorted(starts.keys()|moves.keys()):
    if pair not in starts:
        out.append([*pair,'','','','','',len(moves[pair]),'missing_opening']);continue
    day,opening=starts[pair];received=issued=old=0
    for event,key,kind,qty in moves[pair]:
        if event<=day:old+=1;continue
        if kind=='received':received+=qty
        else:issued+=qty
    balance=opening+received-issued
    out.append([*pair,day.isoformat(),opening,received,issued,balance,old,'negative_balance' if balance<0 else 'review_prior_events' if old else 'reconciled'])"""
LANGUAGE_COVERAGE = """import re
from collections import defaultdict
expected=set();delivered=defaultdict(set);seen=set()
for r in rows:
    kind,key,segment,locale=(r[k] for k in ('kind','id','segment','locale'))
    if kind not in ('expected','delivered') or key in seen or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',key) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',segment) or not re.fullmatch(r'[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,3}',locale):raise ValueError('invalid or duplicate identity')
    seen.add(key);pair=(segment,locale.lower())
    if kind=='expected':
        if pair in expected:raise ValueError('duplicate expected pair')
        expected.add(pair)
    else:delivered[pair].add(key)
for segment,locale in sorted(expected|delivered.keys()):
    pair=(segment,locale);count=len(delivered[pair]);wanted=pair in expected
    status=('missing' if not count else 'duplicate_delivery' if count>1 else 'covered') if wanted else ('unexpected_duplicate' if count>1 else 'unexpected')
    out.append([segment,locale,'yes' if wanted else 'no',count,status])"""
PRINT_RESERVE = """import heapq,re
from collections import defaultdict
from datetime import date
seen=set();available=defaultdict(list);requests=[]
for r in rows:
    kind,key,stock,unit=(r[k] for k in ('kind','id','material','unit'))
    if kind not in ('stock','job') or (kind,key) in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in (key,stock,unit)):raise ValueError('invalid or duplicate identity')
    seen.add((kind,key));raw=r['date'];day=date.fromisoformat(raw);qty=integer(r['sheets']);reserve=integer(r['setup_sheets'])
    if day.isoformat()!=raw or not qty or kind=='stock' and reserve:raise ValueError('invalid quantity, date or stock setup')
    pair=(stock,unit)
    if kind=='stock':heapq.heappush(available[pair],(day,key,qty))
    else:requests.append((day,key,pair,qty+reserve))
for day,key,pair,requested in sorted(requests):
    q=available[pair];remaining=requested
    while remaining and q and q[0][0]<=day:
        arrival,lot,qty=heapq.heappop(q);used=min(remaining,qty);remaining-=used
        out.append([key,*pair,lot,requested,used,remaining,'allocated'])
        if qty>used:heapq.heappush(q,(arrival,lot,qty-used))
    if remaining:out.append([key,*pair,'',requested,0,remaining,'shortage'])"""
WORKFLOWS.update({
 'LOGISTICS-RETURNABLE-SUPPORT-LEDGER':('kind,id,partner,support,date,quantity','partner,support,opening_date,opening,received,issued,balance,excluded_events,status',
  'opening,A,P,PAL,2026-01-03,10\nreceived,X,P,PAL,2026-01-03,3\nreceived,Y,P,PAL,2026-01-04,5\nissued,Z,P,PAL,2026-01-05,4\nissued,W,Q,PAL,2026-01-05,2\n',
  [['P','PAL','2026-01-03','10','5','4','11','1','review_prior_events'],['Q','PAL','','','','','','1','missing_opening']],SUPPORT_LEDGER),
 'TRANSLATION-LINGUISTIC-COVERAGE':('kind,id,segment,locale','segment,locale,expected,deliveries,status',
  'expected,A,S1,en-US\nexpected,B,S2,de\ndelivered,C,S1,en-us\ndelivered,D,S1,EN-us\ndelivered,E,S3,fr\n',
  [['S1','en-us','yes','2','duplicate_delivery'],['S2','de','yes','0','missing'],['S3','fr','no','1','unexpected']],LANGUAGE_COVERAGE),
 'PRINT-SHEET-RESERVE-ALLOCATION':('kind,id,material,unit,date,sheets,setup_sheets','job_id,material,unit,lot_id,required,allocated,remaining,status',
  'stock,L1,P,SHEET,2026-01-01,10,0\nstock,L2,P,SHEET,2026-01-03,5,0\njob,J1,P,SHEET,2026-01-02,8,1\njob,J2,P,SHEET,2026-01-02,2,1\njob,J3,P,SHEET,2026-01-03,4,0\n',
  [['J1','P','SHEET','L1','9','9','0','allocated'],['J2','P','SHEET','L1','3','1','2','allocated'],['J2','P','SHEET','','3','0','2','shortage'],['J3','P','SHEET','L2','4','4','0','allocated']],PRINT_RESERVE)
})
GUIDES.update({
 'LOGISTICS-RETURNABLE-SUPPORT-LEDGER':('Rapprochement des soldes de palettes et supports','Par partenaire et type de support, renseigner un solde non négatif à date de clôture et les mouvements uniques reçus ou émis. Seuls les mouvements strictement postérieurs à cette date sont appliqués. Signale les événements antérieurs, soldes négatifs et partenaires sans solde initial. Ne modifie pas le registre.'),
 'TRANSLATION-LINGUISTIC-COVERAGE':('Contrôle de couverture des livrables par langue','Importer les paires segment et locale attendues puis les occurrences livrées avec identifiants distincts. Ignore la casse de la locale uniquement ; distingue absence, doublon de livraison et cible non prévue. Ne traduit ni ne déplace de fichiers.'),
 'PRINT-SHEET-RESERVE-ALLOCATION':('Prévision des besoins en feuilles et lots de support','Entrer les lots, dates de disponibilité, références matière et unités, ainsi que les dossiers, dates souhaitées, feuilles nécessaires et marge de calage en feuilles. Affectation virtuelle des lots disponibles par date et identifiant, partagée entre travaux. Les matériaux et unités ne sont jamais convertis. Aucun ordre ni stock modifié.')
})

RENTAL_GROUP = """import re
from collections import defaultdict
from datetime import datetime
stock={};crew={};requests=[];seen=set()
for r in rows:
    kind,key,slot,model=(r[k] for k in ('kind','id','slot','model'))
    if kind not in ('stock','crew','request') or (kind,key) in seen or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',key):raise ValueError('invalid identity')
    seen.add((kind,key))
    dt=datetime.strptime(slot,'%Y-%m-%dT%H:%MZ')
    if dt.strftime('%Y-%m-%dT%H:%MZ')!=slot:raise ValueError('invalid slot')
    qty=integer(r['units']);minutes=integer(r['handover_minutes']);priority=integer(r['priority'])
    if kind=='crew':
        if model or qty or priority or slot in crew:raise ValueError('invalid crew capacity')
        crew[slot]=minutes
    else:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',model):raise ValueError('invalid model')
        pair=(slot,model)
        if kind=='stock':
            if minutes or priority or pair in stock:raise ValueError('invalid stock capacity')
            stock[pair]=qty
        else:
            if not qty or not minutes:raise ValueError('invalid group demand')
            requests.append((slot,priority,key,model,qty,minutes))
for slot,priority,key,model,qty,minutes in sorted(requests):
    pair=(slot,model);available=stock.get(pair);staff=crew.get(slot)
    if available is None or staff is None:status='missing_capacity'
    elif qty>available and minutes>staff:status='both_short'
    elif qty>available:status='equipment_short'
    elif minutes>staff:status='crew_short'
    else:
        stock[pair]-=qty;crew[slot]-=minutes;status='proposed'
    out.append([key,slot,model,qty,minutes,stock.get(pair,''),crew.get(slot,''),status])"""
BUDGET_LOT = """import re
from collections import defaultdict
budgets={};costs=defaultdict(lambda:[0,0,0]);seen=set()
for r in rows:
    kind,key,lot,currency=(r[k] for k in ('kind','id','lot','currency'))
    if kind not in ('budget','paid','committed','uncommitted') or key in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in (key,lot)) or not re.fullmatch(r'[A-Z]{3}',currency):raise ValueError('invalid budget record')
    seen.add(key);amount=integer(r['amount_cents']);pair=(lot,currency)
    if kind=='budget':
        if pair in budgets:raise ValueError('duplicate budget')
        budgets[pair]=amount
    else:costs[pair][('paid','committed','uncommitted').index(kind)]+=amount
for lot,currency in sorted(set(budgets)|set(costs)):
    pair=(lot,currency);paid,committed,uncommitted=costs[pair];projection=paid+committed+uncommitted;budget=budgets.get(pair)
    out.append([lot,currency,'' if budget is None else budget,paid,committed,uncommitted,projection,'' if budget is None else budget-projection,'missing_budget' if budget is None else 'over_budget' if projection>budget else 'within_budget'])"""
BID_COMPARISON = """import re
from collections import defaultdict
required=defaultdict(dict);bids=defaultdict(dict)
for r in rows:
    kind,package,supplier,line,unit,currency=(r[k] for k in ('kind','package','supplier','line','unit','currency'))
    if kind not in ('required','bid') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (package,line,unit)) or not re.fullmatch(r'[A-Z]{3}',currency):raise ValueError('invalid bid identity')
    qty=integer(r['quantity']);price=integer(r['unit_price_cents'])
    if not qty:raise ValueError('quantity required')
    if kind=='required':
        if supplier or price or line in required[package]:raise ValueError('invalid required line')
        required[package][line]=(unit,currency,qty)
    else:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',supplier) or line in bids[(package,supplier)]:raise ValueError('duplicate or invalid bid line')
        bids[(package,supplier)][line]=(unit,currency,qty,price)
currency_sets={package:{v[1] for v in lines.values()} for package,lines in required.items()}
for package,supplier in sorted(bids):
    expected=required.get(package,{});offered=bids[(package,supplier)]
    # Visit only the offered lines: sparse bids must not rescan the whole lot.
    covered=0;mismatch=0
    for key,value in offered.items():
        if key in expected:
            covered+=1
            if expected[key]!=value[:3]:mismatch+=1
    missing=len(expected)-covered;extra=len(offered)-covered
    currencies=currency_sets.get(package,set())
    comparable=bool(expected) and not (missing or extra or mismatch) and len(currencies)==1
    total=sum(v[2]*v[3] for v in offered.values()) if comparable else ''
    out.append([package,supplier,len(expected),len(offered),missing,extra,mismatch,next(iter(currencies)) if len(currencies)==1 else '',total,'comparable' if comparable else 'review_scope'])
for package in sorted(set(required)-{p for p,s in bids}):
    out.append([package,'',len(required[package]),0,len(required[package]),0,0,'','','no_bid'])"""
WORKFLOWS.update({
 'RENTAL-GROUP-DUAL-CAPACITY':('kind,id,slot,model,units,handover_minutes,priority','request_id,slot,model,requested_units,requested_minutes,remaining_units,remaining_minutes,status',
 'stock,S,2026-04-01T10:00Z,CAM,5,0,0\ncrew,C,2026-04-01T10:00Z,,0,20,0\nrequest,A,2026-04-01T10:00Z,CAM,3,10,1\nrequest,B,2026-04-01T10:00Z,CAM,3,2,2\nrequest,D,2026-04-01T10:00Z,CAM,1,11,3\n',
 [['A','2026-04-01T10:00Z','CAM','3','10','2','10','proposed'],['B','2026-04-01T10:00Z','CAM','3','2','2','10','equipment_short'],['D','2026-04-01T10:00Z','CAM','1','11','2','10','crew_short']],RENTAL_GROUP),
 'CONSTRUCTION-LOT-COST-PROJECTION':('kind,id,lot,currency,amount_cents','lot,currency,budget_cents,paid_cents,committed_unpaid_cents,uncommitted_cents,projection_cents,remaining_cents,status',
 'budget,B,L,EUR,1000\npaid,P,L,EUR,400\ncommitted,C,L,EUR,500\nuncommitted,U,L,EUR,200\npaid,Q,M,EUR,50\n',
 [['L','EUR','1000','400','500','200','1100','-100','over_budget'],['M','EUR','','50','0','0','50','','missing_budget']],BUDGET_LOT),
 'ARCHITECTURE-OFFER-SCOPE-COMPARABILITY':('kind,package,supplier,line,unit,currency,quantity,unit_price_cents','package,supplier,required_lines,offered_lines,missing_lines,extra_lines,mismatched_lines,currency,comparable_total_cents,status',
 'required,P,,A,M2,EUR,2,0\nrequired,P,,B,EA,EUR,1,0\nbid,P,S1,A,M2,EUR,2,100\nbid,P,S1,B,EA,EUR,1,30\nbid,P,S2,A,M2,USD,2,80\n',
 [['P','S1','2','2','0','0','0','EUR','230','comparable'],['P','S2','2','1','1','0','1','EUR','','review_scope']],BID_COMPARISON)
})
GUIDES.update({
 'RENTAL-GROUP-DUAL-CAPACITY':('Allocation des locations de groupe selon matériel et équipe','Un export par créneaux UTC explicites non chevauchants. Saisir le matériel réellement disponible par modèle et créneau, ainsi que les minutes de remise disponibles toutes catégories confondues. Traite les demandes par créneau, priorité croissante et identifiant ; accepte virtuellement l’ensemble de la demande uniquement si les deux ressources suffisent. Ne réserve rien.'),
 'CONSTRUCTION-LOT-COST-PROJECTION':('Projection des coûts engagés et restant à engager par lot','Budget par lot et devise, montants en centimes et catégories exclusives : payé, engagé non payé, reste non engagé. Un identifiant de ligne unique dans tout le fichier, aucune dépense dans plusieurs catégories ; les données doivent être rapprochées avant import afin de ne pas compter deux fois une dépense. Signale la réserve ou le dépassement; les devises ne sont jamais additionnées. Aucune dépense ni transaction.'),
 'ARCHITECTURE-OFFER-SCOPE-COMPARABILITY':('Comparateur de périmètre des offres par lot','Lister les lignes attendues du lot, unités, devise et quantités. Saisir les lignes de chaque offre avec prix unitaires en centimes sur une même base fiscale. Comptabilise les manques, ajouts et incompatibilités exactes ; total seulement pour les offres de périmètre identique et monodevise. Pas de choix ni d’attribution automatique.')
})

# Customer-facing copy for exact approved profession contracts, not qualification evidence.
import hashlib,json

DESCRIPTIONS={
 'RENTAL-GROUP-DUAL-CAPACITY':'Propose des locations de groupe selon le matériel disponible et le temps de remise de l’équipe, partagés entre les demandes du même créneau. Aucun matériel réservé.',
 'CONSTRUCTION-LOT-COST-PROJECTION':'Additionne les coûts payés, engagés impayés et restant à engager par lot et devise, puis compare la projection au budget. Indique les dépassements et budgets manquants.',
 'ARCHITECTURE-OFFER-SCOPE-COMPARABILITY':'Compare le périmètre des offres sur les références, unités, quantités et devises attendues. Chiffre uniquement les offres entièrement comparables, sans choisir de fournisseur.',
 'ECOM-PAID-ORDER-PREPARATION':'Identifie les commandes payées dont la préparation reste incomplète après le délai prévu et classe les quantités à traiter. Fonctionne localement à partir d’un export CSV.',
 'ECOM-BASKET-LINE-RECONCILIATION':'Recalcule les totaux de panier à partir des articles, frais, taxes et remises, puis repère les écarts avec le montant enregistré. Aucun paiement modifié.',
 'ECOM-SELLABLE-STOCK-RECONCILIATION':'Rapproche le stock physique, les réservations et les allocations de plusieurs entrepôts avec les quantités affichées à la vente. Signale les incohérences sans changer le stock.',
 'LOGISTICS-NET-REPLENISHMENT':'Calcule le besoin de réapprovisionnement à partir de la consommation, du délai, du stock de sécurité et des arrivages confirmés. Arrondit au multiple de lot prévu sans passer de commande.',
 'LOGISTICS-DOCK-OVERLAP':'Détecte les rendez-vous de quai qui se chevauchent et indique le créneau témoin et la durée du conflit. Aucune réservation modifiée.',
 'LOGISTICS-OTIF-BY-CARRIER':'Compare les expéditions échues par transporteur suivant leur ponctualité et leur complétude, sur les quantités et dates déclarées. Présente les effectifs et les ratios du périmètre analysé.',
 'ECOM-REFUND-REVIEW':'Contrôle la cohérence du remboursement envisagé avec le montant payé, les remboursements précédents et la confirmation du retour. Aucun remboursement effectué.',
 'LOGISTICS-ASN-SCAN-RECONCILIATION':'Rapproche les quantités annoncées et réceptionnées par ligne, référence, unité et lot. Sépare les écarts des scans inconnus sans modifier les mouvements de stock.',
 'ECOM-CONVERSION-DROP':'Repère les reculs de conversion par canal entre deux périodes comparables, en tenant compte du volume minimal et du seuil de variation choisi. N’intervient pas sur les campagnes.',
 'LOGISTICS-DORMANT-STOCK':'Liste les positions de stock positives sans mouvement récent ou sans date fiable selon le seuil d’inactivité choisi. Le stock reste inchangé.',
 'ECOM-DELIVERY-PROMISE-RISK':'Signale les colis non livrés dont la promesse est échue ou dont la nouvelle estimation dépasse la date annoncée. Aucun message ni changement de commande automatique.',
 'ECOM-RETURN-REASON-RATE':'Repère les motifs de retour dont la fréquence dépasse le seuil défini sur un volume suffisant. Aide à prioriser les analyses sans déduire une causalité.',
 'ECOM-PROMOTION-MARGIN':'Recalcule la contribution après remise, frais et coûts directs pour comparer une promotion au seuil de marge défini. Ne modifie ni les prix ni les promotions.',
 'TRANSLATION-PLACEHOLDER-PARITY':'Compare les occurrences de variables simples entre les segments source et cible et indique les références manquantes ou supplémentaires. Les textes restent inchangés.',
 'TRANSLATION-NUMBER-PARITY':'Repère les différences de chaînes numériques ASCII et leur multiplicité entre source et traduction, notamment les zéros initiaux. N’interprète pas les valeurs ni les unités.',
 'TRANSLATION-REPETITION-CONSISTENCY':'Détecte les traductions divergentes de segments source identiques au sein d’une même langue et d’un même domaine. Aucune correction ni transmission automatique.',
 'RETAIL-COMPARABLE-WEEKDAY-MEDIAN':'Calcule une référence de volume à partir des jours comparables sur seize semaines, en excluant les ruptures et événements atypiques déclarés. Ce repère n’est pas une prévision garantie.',
 'TRANSLATION-REVERSE-WORKDAY-SCHEDULE':'Remonte depuis la date de livraison pour proposer les dates des phases successives en jours ouvrés, hors fermetures explicitement déclarées. Aucun planning d’équipe modifié.',
 'RETAIL-SHELF-FACING-CAPACITY':'Calcule la largeur utilisée et restante par étagère ainsi que les dépassements des emplacements produits à partir des facings et dimensions saisis. Ne déplace pas les produits.',
 'LOGISTICS-PICK-WAVE-CAPACITY':'Répartit les ordres dans des vagues de préparation par secteur et date, selon un plafond de lignes. Identifie les ordres dépassant seuls la capacité sans lancer la préparation.',
 'PRINT-EFFECTIVE-IMAGE-DENSITY':'Compare les dimensions en pixels et la taille d’impression à la densité minimale du dossier. Repère les images à contrôler sans modifier les fichiers.',
 'SALES-QUOTE-LINE-VERSION-DIFF':'Compare deux versions d’un devis ligne par ligne et distingue ajouts, suppressions, changements de quantité, prix, remise ou devise. Calcule les écarts sur une base comparable.',
 'SERVICE-WAITLIST-SLOT-MATCH':'Identifie les demandes de liste d’attente compatibles avec un créneau, suivant leur durée et l’autorisation déclarée. Propose un ordre de traitement sans contacter les clients.',
 'SALES-SECTOR-PORTFOLIO-ALLOCATION':'Propose une répartition des demandes par secteur et par capacité disponible, en priorisant les plus anciennes. Le CRM n’est pas modifié.',
 'SERVICE-CABIN-BUFFER-AUDIT':'Repère les conflits et les temps de transition insuffisants entre prestations en cabine, selon les tampons déclarés. Ne change pas le planning.',
 'SALES-FOLLOWUP-DRAFT-SCHEDULE':'Calcule les échéances de relance en fonction de l’historique, du délai de grâce et du nombre de tentatives autorisé. Prépare un brouillon local, sans envoi.',
 'LOGISTICS-CARTON-DIMENSION-MATCH':'Présélectionne le plus petit carton compatible avec les dimensions, la masse et la catégorie d’un article, rotations à angle droit comprises. Ne calcule pas l’empilage ni le calage.',
 'TRANSLATION-SIMPLE-TAG-STRUCTURE':'Compare l’ordre et l’imbrication des balises simples dans les segments source et cible, sans modifier le texte. Les syntaxes avec attributs non prises en charge sont signalées.',
 'LOGISTICS-CYCLE-COUNT-ROUND':'Propose une ronde d’inventaire par priorité, fréquence ABC, historique de comptage et minutes disponibles. Reporte les tâches trop longues sans modifier le stock.',
 'LOGISTICS-FEFO-LOT-ALLOCATION':'Propose les prélèvements de lots libérés en privilégiant la date limite la plus proche après utilisation. Déduit virtuellement les quantités affectées et indique les manques.',
 'TRANSLATION-APPROVED-MEMORY':'Retrouve les segments déjà approuvés dans la paire de langues exacte et suggère une traduction uniquement lorsque les références concordent. Les divergences restent à vérifier.',
 'SALES-QUOTE-ORDER-RECONCILIATION':'Rapproche lignes de devis et de commande : références, quantités, prix et devises. Signale les lignes absentes ou supplémentaires et chiffre les écarts comparables, sans modifier les dossiers.',
 'LOGISTICS-RETURNABLE-SUPPORT-LEDGER':'Recalcule les soldes de palettes et supports par partenaire à partir du solde initial et des mouvements postérieurs. Repère les soldes négatifs et registres incomplets.',
 'TRANSLATION-LINGUISTIC-COVERAGE':'Compare les segments et locales prévus aux livraisons reçues. Signale les traductions manquantes, livrées en double ou hors périmètre, sans modifier les fichiers.',
 'PRINT-SHEET-RESERVE-ALLOCATION':'Simule la répartition des lots de papier ou autres supports entre dossiers d’impression, marge de calage comprise, selon les dates et quantités disponibles. Indique les manques sans commander.'
}

# Copy describes existing archive behaviour only. New optional capabilities
# are not advertised until the physical revision has been independently proven.
# Match the exact approved SKU and original archive hash in the legacy register.
LEGACY_CUSTOMER_COPY={
 'PURCHASE-THREE-WAY-MATCH':('Rapprochement commandes, réceptions et factures','Rapproche les quantités et prix unitaires commandés, réceptionnés et facturés par commande et ligne. Identifie les écarts à examiner sans modifier la comptabilité.'),
 'FIFO-STOCK-ISSUE-COST':('Valorisation FIFO des sorties de stock','Valorise les sorties en consommant d’abord les lots entrés en premier. Signale les quantités non couvertes ; aucun mouvement de stock réel.'),
 'DYNAMIC-AUDIT-DATE-REFERENCE':('Contrôle des dates et références CSV','Vérifie l’ordre des dates ISO et la concordance des références source et cible. Produit une liste des anomalies par identifiant, sans modifier le fichier.'),
 'RECURRING-SERVICE-CALENDAR':('Calendrier des interventions récurrentes','Calcule les prochaines dates d’intervention à intervalle fixe, en jours, jusqu’à la date de fin déclarée. Ne crée aucun rendez-vous.'),
 'PROJECT-DEPENDENCY-SCHEDULE':('Planification des tâches dépendantes','Calcule les dates relatives minimales de début et de fin de tâches reliées par des dépendances. Les durées sont en jours ; aucun calendrier de ressources ou de jours ouvrés.'),
 'INVOICE-INSTALLMENT-SCHEDULE':('Répartition des échéances de facture','Répartit un montant en centimes sur les échéances indiquées, avec distribution exacte des centimes restants. Ne crée ni facture ni prélèvement.'),
 'CONDITIONAL-TRACE-CHECK':('Contrôle conditionnel des justificatifs','Repère les enregistrements à l’état déclaré qui exige une référence justificative, lorsque cette référence manque. Ne valide aucun dossier à la place de l’utilisateur.'),
 'OPEN-REVIEW-DEADLINE':('Suivi des revues en retard','Compare les dates limites des revues ouvertes à la date de référence saisie. Identifie les échéances dépassées sans envoyer de relance.'),
 'DYNAMIC-PIPELINE-DEDUP-ALERT':('Analyse des seuils par groupe CSV','Élimine les lignes identiques, refuse les doublons contradictoires, agrège les valeurs par groupe et indique les dépassements des seuils déclarés.'),
 'MACHINE-DOWNTIME-UNION':('Calcul des durées cumulées d’arrêt','Fusionne les plages d’arrêt qui se chevauchent ou se touchent. Mesure la durée totale en minutes sans compter deux fois une même période.'),
 'PACKING-CARTON-ALLOCATION':('Calcul des cartons par ligne de commande','Calcule les cartons complets, le reliquat et le total de cartons nécessaires à chaque ligne selon sa capacité déclarée. Ne combine pas les articles entre lignes.'),
 'REGISTER-MEMBERSHIP-RECONCILIATION':('Rapprochement des références de deux registres','Compare les références de deux registres, dénombre leurs occurrences et signale les références absentes de l’un des deux. Ne fusionne ni ne supprime les dossiers.'),
 'AMOUNT-TOLERANCE-RECONCILIATION':('Rapprochement de montants avec tolérance','Compare des montants en centimes et indique les écarts dépassant la tolérance fixée pour chaque référence. Aucun paiement ni changement de facture.'),
 'DYNAMIC-AUDIT-REQUIRED-REFERENCE':('Contrôle des champs et références CSV','Signale les champs obligatoires vides et les références absentes ou divergentes. Produit un rapport par identifiant à partir du CSV fourni.'),
 'REGISTER-VERSION-CHECK':('Contrôle des versions de registres','Repère les versions absentes ou divergentes associées à un identifiant. Les registres sources restent inchangés.'),
 'DYNAMIC-AUDIT-REQUIRED-REFERENCE-UNIQUE':('Contrôle des champs, références et identifiants CSV','Repère les champs obligatoires vides, les références absentes ou divergentes et les identifiants répétés. Ne supprime aucune ligne.'),
 'DYNAMIC-PIPELINE-DEDUP-RANK':('Classement des dépassements par groupe CSV','Déduplique les lignes identiques, refuse les doublons contradictoires, agrège par groupe et classe les dépassements par total décroissant.'),
 'CUSTOMER-REPEAT-ORDER-COHORT':('Analyse des commandes répétées par cohorte','Regroupe les clients par mois de première commande et mesure les commandes répétées et le montant net déclaré pendant les 30 premiers jours.'),
 'SHIPMENT-WEIGHT-BINNING':('Répartition des colis par poids','Répartit les colis d’une destination selon leur poids et la capacité déclarée. Les plus lourds sont traités en premier ; ne contrôle pas les dimensions ni ne garantit un minimum global.'),
 'LOT-TRACEABILITY-IMPACT':('Analyse des lots descendants concernés','Suit les liens orientés de traçabilité depuis les lots désignés, identifie leurs descendants et indique le nombre de liens nécessaires. Ne déclenche aucun rappel.'),
 'SERVICE-APPOINTMENT-CONFLICTS':('Détection des conflits de rendez-vous','Repère les chevauchements de rendez-vous d’une même ressource à partir des intervalles horaires saisis. Ne change pas le calendrier.'),
 'MULTILEVEL-BOM-EXPLOSION':('Calcul des besoins de nomenclature multiniveau','Décompose les nomenclatures pour calculer les quantités totales de composants terminaux selon les quantités planifiées. Les cycles sont refusés ; aucun ordre de fabrication lancé.'),
 'STOCK-MOVEMENT-LEDGER':('Contrôle des mouvements et soldes de stock','Reconstitue les soldes de stock par référence à partir des mouvements et de leur ordre. Signale les sorties non couvertes, sans écrire dans le stock réel.'),
 'FEFO-LOT-PICKING':('Proposition de prélèvement par date de péremption','Répartit les demandes par référence en consommant d’abord les lots aux dates de péremption les plus proches. L’utilisateur doit exclure les lots non éligibles avant import.'),
 'SUPPLIER-BID-LANDED-COST':('Comparaison des offres fournisseurs par coût complet','Compare quantités, prix, transport, remise et délai entre offres d’une même demande. Écarte les délais incompatibles et classe par coût puis délai, sans passer de commande.'),
 'DYNAMIC-ALLOCATION':('Répartition des ressources selon les priorités','Propose une répartition des ressources limitées entre demandes, par priorité numérique puis ordre de saisie. Affiche quantités attribuées, manquantes et restantes, sans réservation réelle.'),
 'PAYMENT-RECONCILIATION':('Rapprochement des paiements par facture','Additionne les paiements déclarés pour chaque facture et indique le solde restant ou le trop-perçu. Les lignes doivent être dédupliquées avant import ; aucun paiement exécuté.'),
 'DECLARED-REFERENCE-CONFLICT':('Détection des déclarations contradictoires','Repère les valeurs contradictoires ou manquantes lors du rapprochement des déclarations portant sur le même identifiant et attribut. Les sources restent inchangées.'),
}

def exact_metadata():
    from build_utilities import PROFESSION_WORKFLOW_GUIDES
    result={}
    for workflow,desc in DESCRIPTIONS.items():
        if workflow not in PROFESSION_WORKFLOW_GUIDES:continue
        raw=json.dumps({'kind':'curated','workflow':workflow},sort_keys=True,separators=(',',':'))
        sku='FLUX-PY-INNOV-'+hashlib.sha256(raw.encode()).hexdigest().upper()
        result[sku]=(PROFESSION_WORKFLOW_GUIDES[workflow][0],desc,workflow.replace('-',' ').capitalize())
    from titan_intelligence import SEQUENCE_TITLE,SEQUENCE_DESCRIPTION
    raw=json.dumps({"kind":"sequence_gap"},sort_keys=True,separators=(",",":"))
    sku="FLUX-PY-INNOV-"+hashlib.sha256(raw.encode()).hexdigest().upper()
    result[sku]=(SEQUENCE_TITLE,SEQUENCE_DESCRIPTION,SEQUENCE_TITLE)
    from titan_intelligence import TERMINOLOGY_TITLE,TERMINOLOGY_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"terminology"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(TERMINOLOGY_TITLE,TERMINOLOGY_DESCRIPTION,TERMINOLOGY_TITLE)
    from titan_intelligence import CAPACITY_ASSIGNMENT_TITLE,CAPACITY_ASSIGNMENT_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"capacity_assignment"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(CAPACITY_ASSIGNMENT_TITLE,CAPACITY_ASSIGNMENT_DESCRIPTION,CAPACITY_ASSIGNMENT_TITLE)
    from titan_intelligence import ERROR_BUDGET_TITLE,ERROR_BUDGET_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"error_budget"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(ERROR_BUDGET_TITLE,ERROR_BUDGET_DESCRIPTION,ERROR_BUDGET_TITLE)
    from titan_intelligence import RESTORE_EVIDENCE_TITLE,RESTORE_EVIDENCE_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"restore_evidence"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(RESTORE_EVIDENCE_TITLE,RESTORE_EVIDENCE_DESCRIPTION,RESTORE_EVIDENCE_TITLE)
    from titan_intelligence import TICKET_CLASSIFIER_TITLE,TICKET_CLASSIFIER_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"ticket_classifier"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(TICKET_CLASSIFIER_TITLE,TICKET_CLASSIFIER_DESCRIPTION,TICKET_CLASSIFIER_TITLE)
    from titan_intelligence import PRICE_GRID_TITLE,PRICE_GRID_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"price_grid"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(PRICE_GRID_TITLE,PRICE_GRID_DESCRIPTION,PRICE_GRID_TITLE)
    from titan_intelligence import COMPLAINT_QUEUE_TITLE,COMPLAINT_QUEUE_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"complaint_queue"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(COMPLAINT_QUEUE_TITLE,COMPLAINT_QUEUE_DESCRIPTION,COMPLAINT_QUEUE_TITLE)
    from titan_intelligence import RECIPE_COST_TITLE,RECIPE_COST_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"recipe_cost"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(RECIPE_COST_TITLE,RECIPE_COST_DESCRIPTION,RECIPE_COST_TITLE)
    from titan_intelligence import RENTAL_ROTATION_TITLE,RENTAL_ROTATION_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"rental_rotation"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(RENTAL_ROTATION_TITLE,RENTAL_ROTATION_DESCRIPTION,RENTAL_ROTATION_TITLE)
    from titan_intelligence import CHANNEL_CONTRIBUTION_TITLE,CHANNEL_CONTRIBUTION_DESCRIPTION
    key=hashlib.sha256(b'{"kind":"channel_contribution"}').hexdigest().upper()
    result["FLUX-PY-INNOV-"+key]=(CHANNEL_CONTRIBUTION_TITLE,CHANNEL_CONTRIBUTION_DESCRIPTION,CHANNEL_CONTRIBUTION_TITLE)
    from pathlib import Path
    profiles=json.loads(Path(__file__).with_name('legacy-titan-profiles.json').read_text(encoding='utf8'))
    for workflow,(title,desc) in LEGACY_CUSTOMER_COPY.items():
        profile=profiles[workflow]
        # Preserve a previously reviewed description if the workflow is already present.
        default='Allocation de ressources — request id' if workflow=='DYNAMIC-ALLOCATION' else workflow.replace('-',' ').capitalize()
        result.setdefault(profile['sku'],(title,desc,default,profile['archive_sha256']))
    from titan_innovation import exact_compiler_metadata
    for sku,copy in exact_compiler_metadata().items():
        if sku in result and result[sku]!=copy:raise ValueError('conflicting exact compiler metadata')
        result[sku]=copy
    return result

MAKE_LEGACY_COPY='Édition Make du calcul métier FLUX. Le moteur et ses exemples sont vérifiés hors ligne ; import et exécution dans Make restent à valider. Aucun envoi ni connexion externe préconfigurés.'
MAKE_COPY_SUFFIX=' Édition Make : le moteur et ses exemples sont vérifiés hors ligne ; import et exécution dans Make restent à valider. Le module Make Code est soumis aux conditions et crédits du compte utilisateur. Aucun envoi ni connexion externe préconfigurés.'
MAKE_EXACT_DESCRIPTIONS={
    'DELIVERY-EXACT-TIME-WINDOW-ROUTE':'À partir de durées de trajet déclarées, maximise le nombre de livraisons réalisables dans de petites tournées à créneaux, puis minimise l’heure de retour.',
    'WOOD-LINEAR-CUT-PLAN-EXACT':'Calcule le nombre minimal de barres identiques nécessaire à de petits lots, avec traits de coupe et marges aux extrémités. Ne pilote aucune machine.',
    'LOGISTICS-EXACT-LOT-COST-PLAN':'Calcule les approvisionnements à coût minimal pour une demande connue et des coûts constants de commande et de stockage, sans passer de commande.',
    'WORKSHOP-EXACT-WEIGHTED-TARDINESS':'Calcule un ordre optimal de petits lots de commandes sur une ressource unique, selon durées, délais et pénalités de retard déclarés.'
}

def exact_make_metadata(metadata):
    """Only the registered pure Make Code editions of exact curated engines."""
    from build_make_code import WORKFLOWS
    result={}
    for workflow in WORKFLOWS:
        raw=json.dumps({'kind':'curated','workflow':workflow},sort_keys=True,separators=(',',':'))
        base='FLUX-PY-INNOV-'+hashlib.sha256(raw.encode()).hexdigest().upper()
        if base not in metadata or workflow not in MAKE_EXACT_DESCRIPTIONS:continue
        title,_,default=metadata[base][:3]
        result[base+'-MAKE-V1']=(title+' — Make',MAKE_EXACT_DESCRIPTIONS[workflow]+MAKE_COPY_SUFFIX,default+' — Make')
    return result

def enrich(row,metadata):
    """Only exact known, unpurchased candidates; preserve operator-edited copy."""
    if row.get('family')=='Make':
        if row.get('status')!='technical_candidate' or row.get('payment_enabled') is not False:return row
        copy=exact_make_metadata(metadata).get(row.get('sku'))
        if not copy:return row
        title,description,default=copy
        result=dict(row)
        previous=row.get('title')
        if not previous or previous in (default,row['sku'].removeprefix('FLUX-PY-').replace('-',' ').title()):result['title']=title
        if not row.get('description') or row.get('description')==MAKE_LEGACY_COPY:result['description']=description
        return result
    copy=metadata.get(row.get('sku'))
    if not copy or row.get('family')!='Python' or row.get('status')!='fixture_tested' or row.get('payment_enabled') is not False:return row
    title,description,default=copy[:3]
    if len(copy)==4 and row.get('sha256')!=copy[3]:return row
    result=dict(row)
    previous=row.get('title')
    if not previous or previous in (default,row['sku'].removeprefix('FLUX-PY-').replace('-',' ').title()):result['title']=title
    if not row.get('description'):result['description']=description
    return result

# Three independently useful operational systems for hospitality, communication
# and retail. Each consumes its own exact data contract and produces no side effects.
HOTEL_PICKUP="""import re
from datetime import date
from collections import defaultdict
groups=defaultdict(dict)
for r in rows:
    kind,arrival,category,stamp=(r[k] for k in ('kind','arrival_date','category','snapshot_date'))
    if kind not in ('previous','current','target') or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',category):raise ValueError('invalid identity')
    if date.fromisoformat(arrival).isoformat()!=arrival:raise ValueError('invalid arrival date')
    bookings=integer(r['net_reservations']);target=integer(r['target_pickup']);pair=(arrival,category)
    if kind in groups[pair]:raise ValueError('duplicate snapshot or target')
    if kind=='target':
        if stamp or bookings:raise ValueError('invalid target')
        groups[pair][kind]=target
    else:
        if date.fromisoformat(stamp).isoformat()!=stamp or stamp>arrival or target:raise ValueError('invalid snapshot')
        groups[pair][kind]=(stamp,bookings)
for (arrival,category),g in sorted(groups.items()):
    prior=g.get('previous');current=g.get('current');target=g.get('target')
    if prior and current and prior[0]>=current[0]:raise ValueError('snapshots not chronological')
    delta=current[1]-prior[1] if prior and current else ''
    gap=delta-target if delta!='' and target is not None else ''
    status='missing_snapshot' if delta=='' else 'missing_target' if target is None else 'below_target' if gap<0 else 'meets_target'
    out.append([arrival,category,prior[0] if prior else '',current[0] if current else '',prior[1] if prior else '',current[1] if current else '',delta,'' if target is None else target,gap,status])"""
REVIEW_CIRCUIT="""import re
from collections import defaultdict
expected=defaultdict(set);current={};recorded=defaultdict(list);seen=set()
for r in rows:
    kind,campaign,rev,role,trace=(r[k] for k in ('kind','campaign','revision','review_role','trace_id'))
    if kind not in ('expected','recorded') or trace in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (campaign,rev,role,trace)):raise ValueError('invalid review record')
    seen.add(trace)
    if kind=='expected':
        if role in expected[campaign] or (campaign in current and current[campaign]!=rev):raise ValueError('inconsistent expected circuit')
        expected[campaign].add(role);current[campaign]=rev
    else:recorded[(campaign,role)].append(rev)
keys={(campaign,role) for campaign,roles in expected.items() for role in roles}|set(recorded)
for campaign,role in sorted(keys):
    revision=current.get(campaign);is_expected=role in expected.get(campaign,set());traces=recorded.get((campaign,role),[])
    count=sum(v==revision for v in traces);other=len(traces)-count
    status='missing_circuit' if revision is None else 'unexpected_role' if not is_expected else 'duplicate_current' if count>1 else 'recorded' if count==1 else 'stale_only' if other else 'missing_review'
    out.append([campaign,revision or '',role,'yes' if is_expected else 'no',count,other,status])"""
SHRINKAGE="""import re
from collections import defaultdict
vals=defaultdict(lambda:{'identified':0});seen=set()
for r in rows:
    kind,scope,key,sku,unit=(r[k] for k in ('kind','scope','record_id','sku','unit'))
    if kind not in ('expected','count','identified') or key in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (scope,key,sku,unit)):raise ValueError('invalid loss record')
    seen.add(key);qty=integer(r['quantity']);g=vals[(scope,sku,unit)]
    if kind=='identified':g[kind]+=qty
    elif kind in g:raise ValueError('duplicate inventory baseline')
    else:g[kind]=qty
for (scope,sku,unit),g in sorted(vals.items()):
    planned=g.get('expected');count=g.get('count');identified=g['identified']
    if planned is None or count is None:
        out.append([scope,sku,unit,'' if planned is None else planned,'' if count is None else count,identified,'','','','','incomplete_inventory']);continue
    shortage=max(planned-count,0);unexplained=max(shortage-identified,0);over=max(identified-shortage,0);surplus=max(count-planned,0)
    status='declared_exceeds_loss' if over else 'surplus' if surplus else 'unexplained_loss' if unexplained else 'reconciled'
    out.append([scope,sku,unit,planned,count,identified,shortage,unexplained,over,surplus,status])"""
WORKFLOWS.update({
 'HOTEL-DAILY-PICKUP-MONITOR':('kind,arrival_date,category,snapshot_date,net_reservations,target_pickup','arrival_date,category,previous_date,current_date,previous_net,current_net,pickup,target_pickup,gap,status',
 'target,2026-04-03,DBL,,0,4\nprevious,2026-04-03,DBL,2026-04-01,10,0\ncurrent,2026-04-03,DBL,2026-04-02,8,0\ncurrent,2026-04-03,SGL,2026-04-02,5,0\n',
 [['2026-04-03','DBL','2026-04-01','2026-04-02','10','8','-2','4','-6','below_target'],['2026-04-03','SGL','','2026-04-02','','5','','','','missing_snapshot']],HOTEL_PICKUP),
 'COMMUNICATION-REVISION-REVIEW-CIRCUIT':('kind,campaign,revision,review_role,trace_id','campaign,revision,review_role,expected,current_count,other_revision_count,status',
 'expected,C,R2,EDITOR,T1\nexpected,C,R2,DESIGN,T2\nrecorded,C,R1,EDITOR,T3\nrecorded,C,R2,DESIGN,T4\nrecorded,C,R2,DESIGN,T5\nrecorded,C,R2,OTHER,T6\n',
 [['C','R2','DESIGN','yes','2','0','duplicate_current'],['C','R2','EDITOR','yes','0','1','stale_only'],['C','R2','OTHER','no','1','0','unexpected_role']],REVIEW_CIRCUIT),
 'RETAIL-SHRINKAGE-ATTRIBUTION':('kind,scope,record_id,sku,unit,quantity','scope,sku,unit,expected,count,identified,observed_shortage,unexplained,declared_excess,surplus,status',
 'expected,ROUND,E,ITEM,EA,20\ncount,ROUND,C,ITEM,EA,15\nidentified,ROUND,I,ITEM,EA,3\nidentified,ROUND,J,ITEM,EA,1\nidentified,ROUND,K,OTHER,EA,4\n',
 [['ROUND','ITEM','EA','20','15','4','5','1','0','0','unexplained_loss'],['ROUND','OTHER','EA','','','4','','','','','incomplete_inventory']],SHRINKAGE)
})
GUIDES.update({
 'HOTEL-DAILY-PICKUP-MONITOR':('Suivi du pickup hôtelier par date d’arrivée','Saisir deux instantanés de réservations nettes pour la même date d’arrivée et catégorie de chambre, et une cible minimale de pickup sur le même intervalle. Les nombres doivent être comparables, annulations déjà déduites. Le pickup est signé (négatif en cas de recul), aucune extrapolation. Sépare les catégories et signale les instantanés ou cibles manquantes.'),
 'COMMUNICATION-REVISION-REVIEW-CIRCUIT':('Contrôle du circuit de revue des campagnes par révision','Déclarer les rôles de revue attendus pour une seule révision actuelle par campagne, puis les traces effectivement enregistrées pour chaque rôle et révision. Identifiant de trace unique. Distingue avis absents, anciens, doublons et rôles hors circuit. Une trace enregistrée ne constitue pas un accord ni une autorisation de diffusion.'),
 'RETAIL-SHRINKAGE-ATTRIBUTION':('Ventilation de la démarque constatée et expliquée','Pour chaque périmètre, référence et unité, déclarer la quantité théorique et le comptage validé à la même date, puis les pertes identifiées sans doublon. Calcule la différence non expliquée, les déclarations excédentaires et les surplus de comptage. Ne corrige aucun stock et ne déduit aucune cause de perte.')
})
DESCRIPTIONS.update({
 'HOTEL-DAILY-PICKUP-MONITOR':'Mesure l’évolution nette des réservations entre deux instantanés par date d’arrivée et catégorie. Compare au pickup cible, sans extrapolation ni modification des réservations.',
 'COMMUNICATION-REVISION-REVIEW-CIRCUIT':'Compare le circuit de revue attendu avec les traces enregistrées pour la révision actuelle. Distingue les avis absents, anciens ou doublés sans autoriser une diffusion.',
 'RETAIL-SHRINKAGE-ATTRIBUTION':'Rapproche le stock théorique, le comptage validé et les pertes identifiées. Sépare démarque expliquée, écarts inexpliqués et surplus, sans modifier le stock.'
})

# New profession-specific engines; do not alter any earlier compiled contract.
MANUFACTURING_DEPENDENCIES="""import re
from collections import defaultdict,deque
nodes=defaultdict(dict);edges=defaultdict(set)
for r in rows:
    kind,order,operation,parent,state=(r[k] for k in ('kind','order_id','operation_id','predecessor_id','state'))
    if kind not in ('operation','dependency') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (order,operation)):raise ValueError('invalid operation')
    if kind=='operation':
        if parent or state not in ('pending','active','done') or operation in nodes[order]:raise ValueError('invalid or duplicate operation')
        nodes[order][operation]=state
    else:
        if state or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',parent) or (operation,parent) in edges[order]:raise ValueError('invalid or duplicate dependency')
        edges[order].add((operation,parent))
for order in sorted(set(nodes)|set(edges)):
    declared=nodes[order];relations=edges[order];parents=defaultdict(set);children=defaultdict(set)
    all_ops=set(declared)
    for child,parent in relations:
        all_ops.update((child,parent));parents[child].add(parent);children[parent].add(child)
    degrees={k:len(parents[k]) for k in all_ops};queue=deque(k for k in all_ops if not degrees[k]);visited=set();unresolved=set()
    while queue:
        k=queue.popleft();visited.add(k)
        if k not in declared or any(p in unresolved or declared.get(p)!='done' for p in parents[k]):unresolved.add(k)
        for child in children[k]:
            degrees[child]-=1
            if degrees[child]==0:queue.append(child)
    for k in sorted(all_ops):
        state=declared.get(k,'');missing=sum(p not in declared for p in parents[k]);pending=sum(p in declared and declared[p]!='done' for p in parents[k]);indirect=sum(p in unresolved and declared.get(p)=='done' for p in parents[k]);status=''
        if k not in visited:status='cycle_or_downstream'
        elif k not in declared:status='missing_operation'
        elif missing:status='missing_predecessor'
        elif pending or indirect:status='state_conflict' if state in ('done','active') else 'blocked'
        else:status='ready' if state=='pending' else state
        out.append([order,k,state,len(parents[k]),missing,pending,indirect,status])"""
DELAY_DISPERSION="""import re
from collections import defaultdict
policies={};groups=defaultdict(list);missing=defaultdict(int);seen=set()
for r in rows:
    kind,scope,route,service,key,elapsed,minimum,target=(r[k] for k in ('kind','scope','route','service','record_id','elapsed_minutes','minimum_sample','target_p90_minutes'))
    if kind not in ('policy','observation') or key in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',x) for x in (scope,route,service,key)):raise ValueError('invalid record')
    seen.add(key);g=(scope,route,service)
    if kind=='policy':
        if g in policies or elapsed:raise ValueError('duplicate or invalid policy')
        n=integer(minimum);limit=integer(target)
        if not 1<=n<=100000:raise ValueError('invalid sample minimum')
        policies[g]=(n,limit)
    else:
        if minimum or target:raise ValueError('policy on observation')
        if elapsed=='':missing[g]+=1
        else:groups[g].append(integer(elapsed))
for g in sorted(set(policies)|set(groups)|set(missing)):
    values=sorted(groups[g]);count=len(values);absent=missing[g];policy=policies.get(g)
    p50=p90=low=high='';target='';gap=''
    if policy is None:status='missing_policy'
    else:
        threshold,target=policy
        if count<threshold:status='insufficient_sample'
        else:
            low=values[0];high=values[-1];p50=values[(50*count+99)//100-1];p90=values[(90*count+99)//100-1];gap=p90-target
            status='above_target' if gap>0 else 'meets_target'
    out.append([*g,count,absent,low,p50,p90,high,target,gap,status])"""
SCENARIO_CROSSOVER="""import re
from collections import defaultdict
from fractions import Fraction
groups=defaultdict(dict)
for r in rows:
    kind,scope,unit,currency=(r[k] for k in ('side','scope','unit','currency'))
    if kind not in ('a','b') or not re.fullmatch(r'[A-Z]{3}',currency) or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (scope,unit)):raise ValueError('invalid scenario')
    g=(scope,unit,currency);fixed,variable,volume=(integer(r[k]) for k in ('fixed_cents','per_unit_cents','volume'))
    if kind in groups[g]:raise ValueError('duplicate scenario')
    groups[g][kind]=(fixed,variable,volume)
for g,sides in sorted(groups.items()):
    a=sides.get('a');b=sides.get('b')
    if a is None or b is None:
        out.append([*g,'','','','','','','missing_scenario']);continue
    if a[2]!=b[2]:raise ValueError('different comparison volume')
    volume=a[2];total_a=a[0]+a[1]*volume;total_b=b[0]+b[1]*volume;delta=total_a-total_b;diff=b[1]-a[1];num=den=''
    if diff==0:status='identical_costs' if a[0]==b[0] else 'parallel_no_crossing'
    else:
        cross=Fraction(a[0]-b[0],diff)
        if cross<0:status='no_nonnegative_crossing'
        else:num=cross.numerator;den=cross.denominator;status='integer_crossing' if den==1 else 'between_integer_volumes'
    out.append([*g,volume,total_a,total_b,delta,num,den,status])"""
WORKFLOWS.update({
 'MANUFACTURING-OPERATION-DEPENDENCY-AUDIT':('kind,order_id,operation_id,predecessor_id,state','order_id,operation_id,state,predecessors,missing_predecessors,unfinished_predecessors,indirect_blockers,status',
 'operation,ORDER,A,,pending\noperation,ORDER,B,,done\noperation,ORDER,C,,pending\ndependency,ORDER,B,A,\ndependency,ORDER,C,B,\n',
 [['ORDER','A','pending','0','0','0','0','ready'],['ORDER','B','done','1','0','1','0','state_conflict'],['ORDER','C','pending','1','0','0','1','blocked']],MANUFACTURING_DEPENDENCIES),
 'LOGISTICS-TRANSIT-DELAY-DISPERSION':('kind,scope,route,service,record_id,elapsed_minutes,minimum_sample,target_p90_minutes','scope,route,service,measured,missing,minimum_minutes,p50_minutes,p90_minutes,maximum_minutes,target_p90_minutes,gap_minutes,status',
 'policy,APR,AB,ROAD,P,,3,25\nobservation,APR,AB,ROAD,A,10,,\nobservation,APR,AB,ROAD,B,20,,\nobservation,APR,AB,ROAD,C,40,,\nobservation,APR,AB,ROAD,D,,,\n',
 [['APR','AB','ROAD','3','1','10','20','40','40','25','15','above_target']],DELAY_DISPERSION),
 'LOGISTICS-SCENARIO-COST-CROSSOVER':('side,scope,unit,currency,fixed_cents,per_unit_cents,volume','scope,unit,currency,volume,total_a_cents,total_b_cents,delta_a_minus_b_cents,crossing_numerator,crossing_denominator,status',
 'a,ZONE,ORDER,EUR,100,2,20\nb,ZONE,ORDER,EUR,0,8,20\n',
 [['ZONE','ORDER','EUR','20','140','160','-20','50','3','between_integer_volumes']],SCENARIO_CROSSOVER)
})
GUIDES.update({
 'MANUFACTURING-OPERATION-DEPENDENCY-AUDIT':('Contrôle des dépendances des opérations de fabrication','Déclarer les opérations et états dans chaque ordre, puis les arcs aval → prédécesseur. Les dépendances sont propres à un ordre; complète les références manquantes, repère les états actifs/terminés incohérents et propage les blocages à travers les prédécesseurs déclarés terminés. Les cycles et leurs avals sont signalés sans les confondre avec des opérations disponibles. Ce contrôle administratif ne commande aucune machine ni autorisation de démarrage.'),
 'LOGISTICS-TRANSIT-DELAY-DISPERSION':('Analyse de dispersion des délais de transit','Un périmètre d’observation homogène par période, corridor et service. Indiquer un identifiant unique pour chaque observation, la durée mesurée en minutes ou une cellule vide si inconnue, et une ligne de politique par groupe avec taille minimale et cible P90. P50 et P90 utilisent le rang supérieur (sans interpolation). Aucun percentile publié sous le seuil d’échantillon; le nombre de mesures absentes reste visible.'),
 'LOGISTICS-SCENARIO-COST-CROSSOVER':('Comparateur de coûts et seuil d’égalité des scénarios','Deux scénarios A/B par périmètre, unité et devise, avec coût fixe, coût supplémentaire constant par unité et volume identique, montants en centimes sur une même base fiscale. Calcule les totaux et leur écart, et résout exactement le volume non négatif d’égalité sous forme de fraction réduite. Distingue égalité à un volume entier, entre deux entiers, coûts identiques ou absence d’intersection. Modèle linéaire uniquement, sans choix ni engagement fournisseur.')
})
DESCRIPTIONS.update({
 'MANUFACTURING-OPERATION-DEPENDENCY-AUDIT':'Cartographie les dépendances d’un ordre et repère les opérations non déclarées, les états contradictoires, les blocages en chaîne et les cycles. Aucune commande de machine.',
 'LOGISTICS-TRANSIT-DELAY-DISPERSION':'Compare les délais mesurés par corridor et service avec la cible P90. Calcule les quantiles exacts par rang et signale les échantillons trop petits ou incomplets.',
 'LOGISTICS-SCENARIO-COST-CROSSOVER':'Compare les coûts fixes et unitaires de deux scénarios à volume identique. Calcule l’écart exact et le seuil d’égalité, y compris lorsqu’il se situe entre deux volumes entiers.'
})

# Three new profession-specific operations, without changing prior definitions.
PRINT_IMPOSITION="""import re
seen=set()
for r in rows:
    job=r['job_id'];orientation=r['orientation']
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',job) or job in seen or orientation not in ('normal','rotated'):raise ValueError('invalid job or orientation')
    seen.add(job)
    sw,sh,ml,mr,mt,mb,w,h,bx,by,gx,gy,nx,ny,limit=(integer(r[k]) for k in ('sheet_width','sheet_height','margin_left','margin_right','margin_top','margin_bottom','trim_width','trim_height','bleed_x','bleed_y','gutter_x','gutter_y','declared_columns','declared_rows','declared_capacity'))
    if not min(sw,sh,w,h,nx,ny,limit)>0 or ml+mr>=sw or mt+mb>=sh:raise ValueError('invalid sheet or margins')
    if orientation=='rotated':w,h,bx,by=h,w,by,bx
    width=w+2*bx;height=h+2*by;available_w=sw-ml-mr;available_h=sh-mt-mb
    max_cols=(available_w+gx)//(width+gx);max_rows=(available_h+gy)//(height+gy)
    footprint_w=nx*width+(nx-1)*gx;footprint_h=ny*height+(ny-1)*gy;declared=nx*ny;geometric_capacity=max_cols*max_rows
    excess_w=max(0,footprint_w-available_w);excess_h=max(0,footprint_h-available_h);excess_count=max(0,declared-limit)
    status='geometry_and_capacity_exceeded' if (excess_w or excess_h) and excess_count else 'geometry_exceeded' if excess_w or excess_h else 'declared_capacity_exceeded' if excess_count else 'within_declared_geometry'
    out.append([job,orientation,available_w,available_h,width,height,max_cols,max_rows,geometric_capacity,declared,excess_w,excess_h,excess_count,status])
out.sort(key=lambda x:x[0])"""
SEASON_COVERAGE="""import re,heapq
from datetime import date
from collections import defaultdict
horizons={};seasons=defaultdict(dict)
for r in rows:
    kind,product,market,season,first,last=(r[k] for k in ('kind','product_id','market','season_id','first_date','last_date'))
    if kind not in ('horizon','season') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (product,market)):raise ValueError('invalid season record')
    a,b=date.fromisoformat(first),date.fromisoformat(last)
    if a.isoformat()!=first or b.isoformat()!=last or a>b:raise ValueError('invalid dates')
    key=(product,market);interval=(a.toordinal(),b.toordinal()+1)
    if kind=='horizon':
        if season or key in horizons:raise ValueError('duplicate or invalid horizon')
        horizons[key]=interval
    else:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',season) or season in seasons[key]:raise ValueError('invalid or duplicate season')
        seasons[key][season]=interval
for key in sorted(set(horizons)|set(seasons)):
    if key not in horizons:raise ValueError('horizon missing')
    start,end=horizons[key];events=defaultdict(lambda:[[],[]]);events[start];events[end]
    for season,(a,b) in seasons.get(key,{}).items():
        if not start<=a<b<=end:raise ValueError('season outside declared horizon')
        events[a][0].append(season);events[b][1].append(season)
    active=set();heap=[];positions=sorted(events)
    for point,nxt in zip(positions,positions[1:]):
        adds,removes=events[point]
        for v in removes:active.remove(v)
        for v in adds:active.add(v);heapq.heappush(heap,v)
        while heap and heap[0] not in active:heapq.heappop(heap)
        first=heap[0] if heap else '';second=''
        if len(active)>1:
            heapq.heappop(heap)
            while heap and heap[0] not in active:heapq.heappop(heap)
            second=heap[0];heapq.heappush(heap,first)
        status='overlap' if len(active)>1 else 'covered' if active else 'gap'
        out.append([*key,date.fromordinal(point).isoformat(),date.fromordinal(nxt-1).isoformat(),nxt-point,len(active),first,second,status])"""
HOTEL_LINEN="""import re
from datetime import date
from collections import defaultdict
policies=defaultdict(dict);activity=defaultdict(dict);capacity=defaultdict(dict);seen=set()
for r in rows:
    kind,stamp,hotel,category,linen,ref=(r[k] for k in ('kind','date','hotel','category','linen','record_id'))
    if kind not in ('policy','activity','capacity') or ref in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (hotel,ref)) or date.fromisoformat(stamp).isoformat()!=stamp:raise ValueError('invalid record')
    seen.add(ref);key=(stamp,hotel);d,s,dw,sw,stock=(integer(r[k]) for k in ('departures','stayovers','per_departure','per_stayover','available'))
    valid=lambda v:bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v))
    if kind=='policy':
        if not valid(category) or not valid(linen) or d or s or stock or (category,linen) in policies[key]:raise ValueError('invalid or duplicate policy')
        policies[key][category,linen]=(dw,sw)
    elif kind=='activity':
        if not valid(category) or linen or dw or sw or stock or category in activity[key]:raise ValueError('invalid or duplicate activity')
        activity[key][category]=(d,s)
    else:
        if category or not valid(linen) or d or s or dw or sw or linen in capacity[key]:raise ValueError('invalid or duplicate stock')
        capacity[key][linen]=stock
for key in sorted(set(policies)|set(activity)|set(capacity)):
    p=policies[key];a=activity[key];c=capacity[key];linens=set(c)|{linen for _,linen in p};categories=set(a)|{category for category,_ in p}
    if not linens:raise ValueError('linen plan missing')
    totals=defaultdict(lambda:[0,0,0]);missing_activity=len(categories)-len(a)
    for (category,linen),(dw,sw) in p.items():
        value=totals[linen];value[0]+=1
        if category in a:
            d,s=a[category];value[1]+=d*dw;value[2]+=s*sw
    for linen in sorted(linens):
        policy_count,need_d,need_s=totals[linen];missing_policy=len(categories)-policy_count
        stock=c.get(linen);complete=not (missing_policy or missing_activity) and bool(categories);total=need_d+need_s if complete else '';gap=stock-total if complete and stock is not None else ''
        status='incomplete_plan' if not complete else 'missing_capacity' if stock is None else 'shortage' if gap<0 else 'sufficient'
        out.append([*key,linen,len(categories),missing_policy,missing_activity,need_d if complete else '',need_s if complete else '',total,'' if stock is None else stock,gap,status])"""
WORKFLOWS.update({
 'PRINT-IMPOSITION-GEOMETRY-AUDIT':('job_id,orientation,sheet_width,sheet_height,margin_left,margin_right,margin_top,margin_bottom,trim_width,trim_height,bleed_x,bleed_y,gutter_x,gutter_y,declared_columns,declared_rows,declared_capacity','job_id,orientation,available_width,available_height,imposed_width,imposed_height,max_columns,max_rows,geometric_capacity,declared_poses,excess_width,excess_height,excess_capacity,status',
 'J1,normal,1000,800,50,50,50,50,200,300,10,10,5,5,4,2,7\n',
 [['J1','normal','900','700','220','320','4','2','8','8','0','0','1','declared_capacity_exceeded']],PRINT_IMPOSITION),
 'TRAVEL-SEASON-COVERAGE-MAP':('kind,product_id,market,season_id,first_date,last_date','product_id,market,first_date,last_date,days,active_seasons,first_example,second_example,status',
 'horizon,P,FR,,2026-04-01,2026-04-10\nseason,P,FR,A,2026-04-02,2026-04-05\nseason,P,FR,B,2026-04-05,2026-04-08\n',
 [['P','FR','2026-04-01','2026-04-01','1','0','','','gap'],['P','FR','2026-04-02','2026-04-04','3','1','A','','covered'],['P','FR','2026-04-05','2026-04-05','1','2','A','B','overlap'],['P','FR','2026-04-06','2026-04-08','3','1','B','','covered'],['P','FR','2026-04-09','2026-04-10','2','0','','','gap']],SEASON_COVERAGE),
 'HOTEL-LINEN-DEMAND-CAPACITY':('kind,date,hotel,category,linen,record_id,departures,stayovers,per_departure,per_stayover,available','date,hotel,linen,categories,missing_policies,missing_activities,departure_need,stayover_need,total_need,available,remaining,status',
 'policy,2026-04-01,H,DBL,TOWEL,P1,0,0,4,2,0\npolicy,2026-04-01,H,SGL,TOWEL,P2,0,0,2,1,0\nactivity,2026-04-01,H,DBL,,A1,3,2,0,0,0\nactivity,2026-04-01,H,SGL,,A2,2,1,0,0,0\ncapacity,2026-04-01,H,,TOWEL,C1,0,0,0,0,20\n',
 [['2026-04-01','H','TOWEL','2','0','0','16','5','21','20','-1','shortage']],HOTEL_LINEN)
})
GUIDES.update({
 'PRINT-IMPOSITION-GEOMETRY-AUDIT':('Contrôle géométrique des poses sur feuille','Saisir les dimensions en dixièmes de millimètre, marges de feuille, dimensions de coupe, fonds perdus symétriques par axe et espaces supplémentaires entre poses. Orientation normal ou rotated ; la rotation échange format et fonds perdus. Calcule le nombre maximum de poses dans une grille rectangulaire homogène et compare l’emprise déclarée et le plafond fourni. Ne mélange pas orientations ni ne produit de fichier d’impression.'),
 'TRAVEL-SEASON-COVERAGE-MAP':('Cartographie des saisons et périodes de chevauchement','Déclarer un horizon de commercialisation par produit et marché, puis des périodes saisonnières à dates inclusives. Produit des tranches disjointes couvrant exactement l’horizon, avec nombre de saisons actives et jusqu’à deux références témoins. Distingue lacunes, couverture unique et chevauchements. Ne tranche ni les tarifs ni la disponibilité commerciale.'),
 'HOTEL-LINEN-DEMAND-CAPACITY':('Planification du besoin de linge hôtelier','Déclarer les départs et recouches par hôtel, date et catégorie, les coefficients d’unités de linge pour chaque catégorie et article, et la quantité disponible par article. Une règle de zéro explicite est requise si une catégorie n’utilise pas un article. Calcule le besoin des deux activités, compare au stock et signale les règles ou activités absentes ; aucune commande ni réservation.')
})
DESCRIPTIONS.update({
 'PRINT-IMPOSITION-GEOMETRY-AUDIT':'Vérifie l’emprise des poses sur feuille en tenant compte du format, de l’orientation, des fonds perdus, des marges et des espaces. Signale les dépassements géométriques ou de capacité.',
 'TRAVEL-SEASON-COVERAGE-MAP':'Décompose un calendrier saisonnier en périodes couvertes, sans saison ou en chevauchement, indépendamment par produit et marché. Présente les durées, les effectifs et les références témoins.',
 'HOTEL-LINEN-DEMAND-CAPACITY':'Calcule les besoins de linge par jour et article selon les départs et recouches et les coefficients de chaque catégorie. Identifie les quantités manquantes et les données incomplètes, sans commander.'
})

# Three further distinct business contracts: wholesale lot constraints, market
# concentration from volume shares, and option-aware estimate scenarios.
WHOLESALE_PACKS="""import re
seen=set()
for r in rows:
    key=r['line_id']
    if key in seen or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',key):raise ValueError('invalid or duplicate line')
    seen.add(key)
    requested,minimum,pack,available=(integer(r[k]) for k in ('requested','minimum','pack_size','available'))
    if not requested or not pack:raise ValueError('positive order and pack required')
    candidate=((max(requested,minimum)+pack-1)//pack)*pack
    maximum=(available//pack)*pack
    status='insufficient_capacity' if candidate>maximum else 'adjustment_proposed' if candidate!=requested else 'compliant'
    out.append([key,requested,minimum,pack,available,int(requested<minimum),requested%pack,candidate,maximum,candidate-requested,max(0,candidate-maximum),status])
out.sort(key=lambda x:x[0])"""
PROVIDER_CONCENTRATION="""import re
from collections import defaultdict
groups=defaultdict(lambda:defaultdict(int));seen=set();declared={}
for r in rows:
    kind,region,unit,provider,ref=(r[k] for k in ('kind','region','unit','provider_id','record_id'))
    if kind not in ('total','volume') or ref in seen or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (region,unit,ref)):raise ValueError('invalid identity')
    seen.add(ref);key=(region,unit);volume=integer(r['volume'])
    if kind=='total':
        if provider or key in declared:raise ValueError('invalid or duplicate scope total')
        declared[key]=volume
    else:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',provider):raise ValueError('invalid provider')
        groups[key][provider]+=volume
for key in sorted(set(groups)|set(declared)):
    providers={p:v for p,v in groups[key].items() if v};total=sum(providers.values());expected=declared.get(key)
    status='missing_scope_total' if expected is None else 'scope_mismatch' if total!=expected else 'no_volume' if total==0 else 'complete'
    if status!='complete':out.append([*key,'' if expected is None else expected,total,len(providers),'','','','','',status]);continue
    biggest=min(providers,key=lambda p:(-providers[p],p));numerator=sum(v*v for v in providers.values());denominator=total*total
    from math import gcd
    common=gcd(numerator,denominator);index=(10000*numerator+denominator//2)//denominator;share=(10000*providers[biggest]+total//2)//total
    out.append([*key,expected,total,len(providers),numerator//common,denominator//common,index,biggest,share,status])"""
ESTIMATE_OPTIONS="""import re
from collections import defaultdict
plans=defaultdict(lambda:{'base':{},'options':{}});seen=set()
for r in rows:
    kind,plan,currency,line,target,active=(r[k] for k in ('kind','scenario','currency','line_id','target_line','active'))
    if kind not in ('base','add','replace','remove') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (plan,line)) or not re.fullmatch(r'[A-Z]{3}',currency) or (plan,currency,line) in seen:raise ValueError('invalid or duplicate identity')
    seen.add((plan,currency,line));key=(plan,currency);q,cost=integer(r['quantity']),integer(r['unit_cents']);amount=q*cost
    if kind=='base':
        if target or active!='yes' or not q:raise ValueError('invalid base line')
        plans[key]['base'][line]=amount
    else:
        if active not in ('yes','no') or (kind=='add' and target) or (kind in ('replace','remove') and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',target)) or (kind=='remove' and (q or cost)) or (kind!='remove' and not q):raise ValueError('invalid option')
        plans[key]['options'][line]=(kind,target,active,amount)
for key,data in sorted(plans.items()):
    base=data['base'];options=data['options'];total=sum(base.values());changes=defaultdict(list);additions=[];missing=[]
    for line,(kind,target,active,amount) in sorted(options.items()):
        if active=='no':continue
        if kind=='add':additions.append(amount)
        elif target not in base:missing.append(line)
        else:changes[target].append((line,amount))
    conflict=sorted(k for k,options2 in changes.items() if len(options2)>1)
    status='missing_base' if not base else 'invalid_targets' if missing else 'conflicting_options' if conflict else 'computed'
    delta=sum(additions)+sum(options2[0][1]-base[k] for k,options2 in changes.items()) if status=='computed' else ''
    out.append([*key,len(base),sum(v[2]=='yes' for v in options.values()),total,delta,total+delta if status=='computed' else '',len(missing),len(conflict),missing[0] if missing else '',conflict[0] if conflict else '',status])"""
WORKFLOWS.update({
 'WHOLESALE-MINIMUM-PACK-FEASIBILITY':('line_id,requested,minimum,pack_size,available','line_id,requested,minimum,pack_size,available,below_minimum,pack_remainder,proposed_quantity,maximum_feasible,additional_units,missing_units,status','A,17,20,6,40\nB,24,20,6,23\nC,30,20,6,40\n',[['A','17','20','6','40','1','5','24','36','7','0','adjustment_proposed'],['B','24','20','6','23','0','0','24','18','0','6','insufficient_capacity'],['C','30','20','6','40','0','0','30','36','0','0','compliant']],WHOLESALE_PACKS),
 'LOGISTICS-PROVIDER-VOLUME-CONCENTRATION':('kind,region,unit,provider_id,record_id,volume','region,unit,declared_total,observed_total,active_providers,index_numerator,index_denominator,index_10000,largest_provider,largest_share_bp,status','total,R,COL,,T,100\nvolume,R,COL,A,V1,50\nvolume,R,COL,B,V2,30\nvolume,R,COL,B,V3,20\n',[['R','COL','100','100','2','1','2','5000','A','5000','complete']],PROVIDER_CONCENTRATION),
 'ESTIMATE-ACTIVATED-OPTION-SCENARIO':('kind,scenario,currency,line_id,target_line,active,quantity,unit_cents','scenario,currency,base_lines,active_options,base_cents,delta_cents,scenario_cents,missing_targets,conflicts,first_missing_option,first_conflicting_line,status','base,S,EUR,L1,,yes,2,100\nbase,S,EUR,L2,,yes,1,50\nreplace,S,EUR,O1,L1,yes,3,100\nremove,S,EUR,O2,L2,yes,0,0\nadd,S,EUR,O3,,yes,1,30\n',[['S','EUR','2','3','250','80','330','0','0','','','computed']],ESTIMATE_OPTIONS)
})
GUIDES.update({
 'WHOLESALE-MINIMUM-PACK-FEASIBILITY':('Simulation de commande grossiste par minimum et colisage','Indiquer quantité demandée, minimum explicite, taille du colis en unités et stock disponible sur la même référence. Calcule le plus petit multiple compatible couvrant les deux demandes, le plus grand multiple disponible et le manque éventuel. Aucun ajustement de commande ni réservation automatique.'),
 'LOGISTICS-PROVIDER-VOLUME-CONCENTRATION':('Analyse de concentration des volumes par prestataire','Déclarer un total attendu par région et unité, puis des lignes de volume identifiées par prestataire. Agrège les volumes réellement attribués, calcule la somme exacte des carrés de parts et la présente sur 10 000 avec le premier prestataire et sa part. Aucun indice calculé lorsque le périmètre est incomplet ou vide. Ne mélange pas les unités et ne choisit aucun prestataire.'),
 'ESTIMATE-ACTIVATED-OPTION-SCENARIO':('Simulation de chiffrage par options activées','Déclarer les lignes de base et les options add, replace ou remove par scénario et devise, avec quantités entières et coûts unitaires en centimes. Une option inactive ne change rien. Identifie les cibles absentes et les remplacements/suppressions concurrents ; en cas de conflit, n’affiche aucun total scénario calculé. Aucun devis ou document d’origine modifié.')
})
DESCRIPTIONS.update({
 'WHOLESALE-MINIMUM-PACK-FEASIBILITY':'Vérifie le minimum d’une commande grossiste, le multiple de colisage et la capacité disponible. Propose une quantité compatible et signale les unités supplémentaires ou manquantes.',
 'LOGISTICS-PROVIDER-VOLUME-CONCENTRATION':'Mesure la concentration des volumes confiés aux prestataires par région et unité. Identifie le premier prestataire et vérifie que le périmètre déclaré est complet avant de calculer les parts.',
 'ESTIMATE-ACTIVATED-OPTION-SCENARIO':'Compare un chiffrage de base à un scénario d’options activées, incluant ajouts, remplacements et suppressions. Signale les cibles absentes et les options incompatibles sans modifier le devis.'
})

TRANSFER_PLAN="""import re
from collections import defaultdict,deque
from datetime import date
groups=defaultdict(list);seen=set()
def identity(v):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v):raise ValueError('invalid identifier')
    return v
for r in rows:
    pool,sku,unit,site=(identity(r[k]) for k in ('pool','sku','unit','site'))
    kind=r['kind'];day=date.fromisoformat(r['date'])
    if day.isoformat()!=r['date'] or kind not in ('supply','need'):raise ValueError('invalid date or record kind')
    key=(pool,sku,unit)
    if (*key,site) in seen:raise ValueError('site must have one net position per pool, SKU and unit')
    seen.add((*key,site))
    qty=integer(r['quantity'])
    if not qty:raise ValueError('positive net quantity required')
    groups[key].append((kind,day,site,qty))
for key,records in sorted(groups.items()):
    supplies=sorted([d,s,q] for k,d,s,q in records if k=='supply')
    demands=sorted((d,s,q) for k,d,s,q in records if k=='need')
    available=deque();cursor=0
    for deadline,dest,need in demands:
        while cursor<len(supplies) and supplies[cursor][0]<=deadline:
            available.append(supplies[cursor]);cursor+=1
        left=need
        while left and available:
            ready,site,qty=available[0]
            take=min(left,qty);left-=take;qty-=take
            out.append([*key,dest,deadline.isoformat(),site,ready.isoformat(),take,0,'proposed_transfer'])
            if qty:available[0]=[ready,site,qty]
            else:available.popleft()
        if left:out.append([*key,dest,deadline.isoformat(),'','',0,left,'uncovered_need'])"""
FORECAST_BIAS="""import re
from collections import defaultdict
groups=defaultdict(lambda:[0,0,0,0]);seen=set()
for r in rows:
    family,unit,period=(r[k] for k in ('family','unit','period'))
    if any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (family,unit,period)) or (family,unit,period) in seen:raise ValueError('invalid or duplicate observation')
    seen.add((family,unit,period));forecast,actual=integer(r['forecast']),integer(r['actual'])
    g=groups[(family,unit)];g[0]+=1;g[1]+=forecast;g[2]+=actual;g[3]+=abs(forecast-actual)
for key,(count,forecast,actual,error) in sorted(groups.items()):
    bias=forecast-actual
    # Signed ratio rounds toward zero; absolute ratio always floors.
    bps=(1 if bias>=0 else -1)*(abs(bias)*10000//actual) if actual else ''
    out.append([*key,count,forecast,actual,bias,error,bps,error*10000//actual if actual else '', 'no_actual_volume' if not actual else 'computed'])"""
ARRIVAL_LOAD="""import re
from collections import defaultdict
from datetime import date
groups=defaultdict(lambda:{'arrivals':0,'minutes':0,'capacity':None});seen=set()
def clock(s):
    if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',s):raise ValueError('invalid time')
    return int(s[:2])*60+int(s[3:])
for r in rows:
    kind,hotel,day,desk,slot,ref=(r[k] for k in ('kind','hotel','day','desk','slot','record_id'))
    d=date.fromisoformat(day);start,end=clock(r['start']),clock(r['end'])
    if d.isoformat()!=day or end<=start or kind not in ('capacity','arrival') or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',v) for v in (hotel,desk,slot,ref)):raise ValueError('invalid interval or identity')
    key=(hotel,day,desk,slot);idkey=(*key,ref)
    if idkey in seen:raise ValueError('duplicate record')
    seen.add(idkey);g=groups[key];span=(start,end,r['start'],r['end'])
    if g.setdefault('span',span)!=span:raise ValueError('inconsistent interval')
    n,duration,cap=(integer(r[k]) for k in ('arrivals','minutes_per_arrival','available_person_minutes'))
    if kind=='capacity':
        if n or duration or g['capacity'] is not None:raise ValueError('invalid or duplicate capacity')
        g['capacity']=cap
    else:
        if not n or not duration or cap:raise ValueError('invalid arrivals')
        g['arrivals']+=n;g['minutes']+=n*duration
windows=defaultdict(list)
for key,g in groups.items():windows[key[:3]].append((g['span'][0],g['span'][1],key[3]))
for spans in windows.values():
    spans.sort()
    if any(b[0]<a[1] for a,b in zip(spans,spans[1:])):raise ValueError('overlapping capacity windows')
for key,g in sorted(groups.items()):
    n,m,c=g['arrivals'],g['minutes'],g['capacity']
    out.append([*key,g['span'][2],g['span'][3],n,m,'' if c is None else c,'' if c is None else max(0,m-c),'capacity_unknown' if c is None else 'overloaded' if m>c else 'within_capacity'])"""
WORKFLOWS.update({
 'LOGISTICS-ELIGIBLE-STOCK-TRANSFER-PLAN':('kind,pool,sku,unit,site,date,quantity','pool,sku,unit,destination,need_date,source,available_date,proposed_units,uncovered_units,status','supply,P,S,U,A,2026-12-01,3\nsupply,P,S,U,B,2026-12-03,4\nneed,P,S,U,C,2026-12-02,5\nneed,P,S,U,D,2026-12-04,2\n',[['P','S','U','C','2026-12-02','A','2026-12-01','3','0','proposed_transfer'],['P','S','U','C','2026-12-02','','','0','2','uncovered_need'],['P','S','U','D','2026-12-04','B','2026-12-03','2','0','proposed_transfer']],TRANSFER_PLAN),
 'LOGISTICS-FORECAST-BIAS-ABSOLUTE-ERROR':('family,unit,period,forecast,actual','family,unit,observations,forecast_total,actual_total,signed_bias,absolute_error,bias_bp,wape_bp,status','F,U,A,12,10\nF,U,B,6,10\nG,U,A,3,0\n',[['F','U','2','18','20','-2','6','-1000','3000','computed'],['G','U','1','3','0','3','3','','','no_actual_volume']],FORECAST_BIAS),
 'HOTEL-ARRIVAL-WINDOW-WORKLOAD':('kind,hotel,day,desk,slot,record_id,start,end,arrivals,minutes_per_arrival,available_person_minutes','hotel,day,desk,slot,start,end,arrivals,required_person_minutes,available_person_minutes,missing_person_minutes,status','capacity,H,2026-12-25,D,S,C,10:00,11:00,0,0,60\narrival,H,2026-12-25,D,S,A,10:00,11:00,5,8,0\narrival,H,2026-12-25,D,S,B,10:00,11:00,4,10,0\n',[['H','2026-12-25','D','S','10:00','11:00','9','80','60','20','overloaded']],ARRIVAL_LOAD)
})
GUIDES.update({
 'LOGISTICS-ELIGIBLE-STOCK-TRANSFER-PLAN':('Plan de transferts entre sites selon surplus et dates','Fournir un solde net positif par site, famille de sites déjà déclarés éligibles, référence et unité. supply : quantité excédentaire et date d’arrivée possible déjà confirmée ; need : besoin net et échéance. Une seule position par site et groupe, pas de conversion ni transfert entre références différentes. Sert les échéances les plus proches sans réutiliser un surplus et signale les besoins non couverts. Ne modifie ni stocks ni commandes. Les dates et l’éligibilité sont des données métier fournies, pas des prévisions de transport.'),
 'LOGISTICS-FORECAST-BIAS-ABSOLUTE-ERROR':('Biais et erreur absolue des prévisions logistiques','Fournir une observation par période, famille et unité avec prévision et volume réel entiers non négatifs. Sépare les unités et compare somme prévision moins réel et somme des écarts absolus ; ratios en points de base, tronqués vers zéro pour le biais, indéterminés si le total réel est nul. N’invente pas les périodes absentes.'),
 'HOTEL-ARRIVAL-WINDOW-WORKLOAD':('Charge d’accueil hôtelier par créneau et guichet','Déclarer des créneaux disjoints par hôtel, jour et guichet, puis une capacité en personnes-minutes et les groupes d’arrivées avec durée unitaire déclarée. Calcule le besoin total en minutes et le manque éventuel ; si capacité non déclarée, laisse le manque indéterminé. Ne décide ni effectifs ni tâches individuelles.')
})
DESCRIPTIONS.update({
 'LOGISTICS-ELIGIBLE-STOCK-TRANSFER-PLAN':'Répartit les surplus disponibles entre sites déclarés éligibles selon les dates de besoin. Évite de proposer deux fois les mêmes unités et détaille les demandes restant à couvrir.',
 'LOGISTICS-FORECAST-BIAS-ABSOLUTE-ERROR':'Compare les volumes réels aux prévisions par famille et unité. Mesure la direction du biais, l’erreur absolue cumulée et leur ampleur relative sans mélanger les unités.',
 'HOTEL-ARRIVAL-WINDOW-WORKLOAD':'Compare les durées de prise en charge prévues à la capacité d’accueil déclarée pour chaque guichet et créneau. Identifie les surcharges et les capacités encore inconnues.'
})

# Exact single-route scheduling for a small business with a supplied directed
# travel-time matrix. The earliest finish dominates later finish for the same
# subset and last stop (waiting is allowed, travel times do not vary with time).
DELIVERY_WINDOWS = """import re
routes={}
def ident(s):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',s):raise ValueError('invalid route identity')
    return s
def minute(s):
    if not re.fullmatch(r'[0-9]{1,4}',s):raise ValueError('minute integer required')
    v=int(s)
    if v>1440:raise ValueError('minute outside day')
    return v
for r in rows:
    route=ident(r['route_id']);kind=r['kind'];origin=ident(r['origin'])
    g=routes.setdefault(route,{'shift':None,'stops':{},'legs':{}})
    if len(routes)>40:raise ValueError('maximum 40 routes per file')
    target,earliest,latest,duration=(r[k] for k in ('target','earliest','latest','duration'))
    if kind=='shift':
        start,end=minute(earliest),minute(latest)
        if g['shift'] is not None or target or duration or start>=end:raise ValueError('invalid shift')
        g['shift']=(origin,start,end)
    elif kind=='stop':
        start,end,service=minute(earliest),minute(latest),minute(duration)
        if target or origin in g['stops'] or not start<end or not service or service>end-start:raise ValueError('invalid stop')
        g['stops'][origin]=(start,end,service)
        if len(g['stops'])>12:raise ValueError('maximum 12 stops per route')
    elif kind=='leg':
        target=ident(target);travel=minute(duration)
        if earliest or latest or target==origin or (origin,target) in g['legs']:raise ValueError('invalid leg')
        g['legs'][origin,target]=travel
        if len(g['legs'])>156:raise ValueError('maximum 156 directed legs')
    else:raise ValueError('invalid row kind')
# Validate every route before producing any result. Missing travel data must
# never be treated as zero minutes. An omitted stop is not silently discarded.
for route,g in sorted(routes.items()):
    if g['shift'] is None or not g['stops']:raise ValueError('shift and stops required')
    depot,start,end=g['shift'];stops=g['stops'];legs=g['legs']
    if depot in stops:raise ValueError('depot must not be a stop')
    ids=sorted(stops);nodes=[depot]+ids
    if set(legs)!={(a,b) for a in nodes for b in nodes if a!=b}:raise ValueError('complete directed matrix required')
    n=len(ids);full=(1<<n)-1
    # Earliest service finish per (visited mask,last). Store one predecessor;
    # reconstruct the chosen path once, not at every transition.
    dp={};prev={}
    for i,job in enumerate(ids):
        a,b,d=stops[job];finish=max(start+legs[depot,job],a)+d
        if finish<=b and finish<=end:
            k=(1<<i,i);dp[k]=finish;prev[k]=None
    best=(0,start,0,-1)
    for mask in range(1,full+1):
        for i,job in enumerate(ids):
            k=(mask,i)
            if k not in dp:continue
            finish=dp[k];back=finish+legs[job,depot]
            if back<=end:
                rank=(-mask.bit_count(),back,mask,i)
                if rank<best:best=rank
            remaining=full^mask
            while remaining:
                bit=remaining&-remaining;remaining-=bit;j=bit.bit_length()-1;next_job=ids[j]
                a,b,d=stops[next_job];t=max(finish+legs[job,next_job],a)+d
                nk=(mask|bit,j)
                if t<=b and t<=end and t<dp.get(nk,1441):
                    dp[nk]=t;prev[nk]=k
    count,returned,mask,last=best
    chosen=[];k=(mask,last) if last>=0 else None
    while k is not None:chosen.append(ids[k[1]]);k=prev[k]
    chosen.reverse();clock=start;current=depot
    for sequence,job in enumerate(chosen,1):
        a,b,d=stops[job];travel=legs[current,job];arrival=clock+travel;begin=max(arrival,a);finish=begin+d
        out.append([route,sequence,job,travel,arrival,begin,finish,begin-arrival,'scheduled'])
        current=job;clock=finish
    back=legs[current,depot] if current!=depot else 0
    out.append([route,len(chosen)+1,depot,back,returned,returned,returned,0,'complete_return' if len(chosen)==n else 'partial_return'])
    for job in sorted(set(ids)-set(chosen)):
        out.append([route,'',job,'','','','','','not_scheduled'])"""

_DELIVERY_HEADER='route_id,kind,origin,target,earliest,latest,duration'
_DELIVERY_OUTPUT='route_id,sequence,location,travel_minutes,arrival_minute,service_start,service_end,waiting_minutes,status'
_DELIVERY_EXAMPLE='R,shift,D,,480,600,\nR,stop,A,,480,530,10\nR,stop,B,,510,570,10\nR,leg,D,A,,,15\nR,leg,D,B,,,20\nR,leg,A,D,,,15\nR,leg,A,B,,,10\nR,leg,B,D,,,10\nR,leg,B,A,,,10\n'
WORKFLOWS['DELIVERY-EXACT-TIME-WINDOW-ROUTE']=(_DELIVERY_HEADER,_DELIVERY_OUTPUT,_DELIVERY_EXAMPLE,[['R','1','A','15','495','495','505','0','scheduled'],['R','2','B','10','515','515','525','0','scheduled'],['R','3','D','10','535','535','535','0','complete_return']],DELIVERY_WINDOWS)
GUIDES['DELIVERY-EXACT-TIME-WINDOW-ROUTE']=('Planification exacte des petites tournées à créneaux','Préparer jusqu’à 40 tournées indépendantes de 1 à 12 visites. Pour chaque tournée : une ligne shift avec dépôt et début/fin de service (minutes de 0 à 1440 sur la même journée), une ligne stop par visite avec heure au plus tôt, heure limite de fin et durée, puis une ligne leg pour chaque trajet dirigé entre dépôt et visites, durée en minutes. Le calcul maximise les visites réalisables et, parmi elles, minimise l’heure de retour, avec des durées fixes fournies ; il ne minimise pas les kilomètres. Les visites non retenues sont explicitement signalées. Les pauses, capacités et contraintes réglementaires ne sont pas calculées : réserver des créneaux compatibles avant utilisation et contrôler la proposition. Pas de GPS, de trafic temps réel ni d’envoi automatique.')
DESCRIPTIONS['DELIVERY-EXACT-TIME-WINDOW-ROUTE']='Planifie les petites tournées de livraison par créneaux horaires à partir de vos propres durées de trajet. Repère les visites impossibles dans les horaires déclarés, calcule le meilleur nombre de visites et l’heure de retour la plus précoce pour ce nombre. Le calcul s’effectue localement, sans abonnement cartographique.'

# Exact bounded one-dimensional stock allocation for small workshop batches.
# User supplies dimensions, trim and kerf; no machine instructions or control.
CUT_PLAN_EXACT = """import re
from collections import defaultdict
plans=defaultdict(lambda:{'stock':None,'pieces':{}})
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
for r in rows:
    batch,kind,key=r['batch_id'],r['kind'],r['item_id']
    if not identity.fullmatch(batch) or not identity.fullmatch(key):raise ValueError('invalid identifier')
    g=plans[batch]
    if len(plans)>20:raise ValueError('maximum 20 independent batches')
    length=integer(r['length_mm'])
    if not 0<length<=1000000:raise ValueError('length outside supported range')
    if kind=='stock':
        if g['stock'] is not None:raise ValueError('duplicate stock specification')
        kerf,trim=integer(r['kerf_mm']),integer(r['trim_each_end_mm'])
        if kerf>1000 or trim>100000 or 2*trim>=length:raise ValueError('invalid kerf or trimming')
        g['stock']=(length,kerf,trim)
    elif kind=='piece':
        if r['kerf_mm'] or r['trim_each_end_mm'] or key in g['pieces']:raise ValueError('invalid or duplicate piece')
        g['pieces'][key]=length
        if len(g['pieces'])>16:raise ValueError('maximum 16 pieces per batch')
    else:raise ValueError('unknown row kind')
for batch,g in sorted(plans.items()):
    if g['stock'] is None or not g['pieces']:raise ValueError('stock and pieces required')
    stock,kerf,trim=g['stock'];capacity=stock-2*trim
    ids=sorted(k for k,v in g['pieces'].items() if v+kerf<=capacity)
    weights=[g['pieces'][k]+kerf for k in ids];n=len(ids);full=(1<<n)-1
    # Every ordering is represented by successive subsets. For fixed count of
    # bars, the smaller load on the last bar dominates all future additions.
    # Lexicographic DP therefore proves the minimum bar count without MIP.
    dp=[None]*(full+1);previous=[None]*(full+1);dp[0]=(0,0)
    for mask in range(full+1):
        bars,load=dp[mask];remaining=full^mask
        while remaining:
            bit=remaining&-remaining;remaining-=bit;i=bit.bit_length()-1
            new_bar=bars==0 or load+weights[i]>capacity
            candidate=(bars+1,weights[i]) if new_bar else (bars,load+weights[i])
            target=mask|bit
            if dp[target] is None or candidate<dp[target]:dp[target]=candidate;previous[target]=(mask,i,new_bar)
    order=[];mask=full
    while mask:
        prior,i,new_bar=previous[mask];order.append((i,new_bar));mask=prior
    order.reverse();bar=0;used=0
    for i,new_bar in order:
        if new_bar:
            if bar:out.append([batch,bar,'','',kerf,used,capacity-used,'bar_total'])
            bar+=1;used=0
        used+=weights[i];key=ids[i]
        out.append([batch,bar,key,g['pieces'][key],kerf,used,capacity-used,'allocated'])
    if bar:out.append([batch,bar,'','',kerf,used,capacity-used,'bar_total'])
    for key in sorted(set(g['pieces'])-set(ids)):
        out.append([batch,'',key,g['pieces'][key],kerf,'','','too_long'])"""
_CUT_HEADER='batch_id,kind,item_id,length_mm,kerf_mm,trim_each_end_mm'
_CUT_OUTPUT='batch_id,bar_number,piece_id,length_mm,kerf_mm,used_mm,remaining_mm,status'
_CUT_EXAMPLE='A,stock,S,1000,5,10\nA,piece,P1,600,,\nA,piece,P2,350,,\nA,piece,P3,990,,\n'
WORKFLOWS['WOOD-LINEAR-CUT-PLAN-EXACT']=(_CUT_HEADER,_CUT_OUTPUT,_CUT_EXAMPLE,[['A','1','P1','600','5','605','375','allocated'],['A','1','P2','350','5','960','20','allocated'],['A','1','','','5','960','20','bar_total'],['A','','P3','990','5','','','too_long']],CUT_PLAN_EXACT)
GUIDES['WOOD-LINEAR-CUT-PLAN-EXACT']=('Optimisation exacte de débit linéaire en atelier','Traiter au maximum 20 lots indépendants de 16 pièces. Une ligne stock par lot définit la longueur identique des barres, la perte réservée par pièce (trait de coupe) et la marge à retirer à chaque extrémité. Une ligne piece par pièce avec identifiant unique et longueur en millimètres ; laisser les colonnes de marge et de trait vides. Le calcul minimise le nombre de barres parmi les pièces compatibles et donne le reliquat de capacité utile par barre. Les pièces trop longues sont signalées ; aucune pièce n’est silencieusement éliminée. Hypothèses : barres identiques en longueur, matériau et section compatibles par lot, une perte par pièce même la dernière ; pas de stock de chutes hétérogènes, défauts de matière, tolérance machine, optimisation 2D ni commande de machine. Vérifier les mesures réelles et la proposition avant fabrication.')
DESCRIPTIONS['WOOD-LINEAR-CUT-PLAN-EXACT']='Calcule la quantité minimale de barres identiques nécessaire à de petits lots de pièces, en réservant le trait de coupe et les marges aux extrémités. Présente les affectations, les longueurs restantes et les pièces trop longues, sans piloter les machines.'

# Exact bounded dynamic lot sizing: known demand, constant nonnegative setup
# and holding costs, zero lead time, unlimited order quantities. Advisory only.
LOT_COST_EXACT = """import re
from collections import defaultdict
groups=defaultdict(lambda:{'config':None,'demand':{}})
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
for r in rows:
    kind,sku=r['kind'],r['sku']
    if not identity.fullmatch(sku):raise ValueError('invalid stock identifier')
    g=groups[sku]
    if len(groups)>100:raise ValueError('maximum 100 independent items')
    if kind=='config':
        if g['config'] is not None or r['period'] or r['demand_units']:raise ValueError('invalid or duplicate configuration')
        opening,setup,hold=(integer(r[k]) for k in ('opening_stock','setup_cents','holding_cents_per_unit_period'))
        if opening>10**9 or max(setup,hold)>10**6:raise ValueError('configuration outside supported range')
        g['config']=(opening,setup,hold)
    elif kind=='demand':
        if any(r[k] for k in ('opening_stock','setup_cents','holding_cents_per_unit_period')):raise ValueError('unexpected configuration in demand row')
        period,demand=integer(r['period']),integer(r['demand_units'])
        if not 1<=period<=120 or demand>10**6 or period in g['demand']:raise ValueError('invalid or duplicate period')
        g['demand'][period]=demand
    else:raise ValueError('invalid row kind')
for sku,g in sorted(groups.items()):
    if g['config'] is None or not g['demand']:raise ValueError('configuration and demand required')
    opening,setup,hold=g['config'];n=max(g['demand'])
    if set(g['demand'])!=set(range(1,n+1)):raise ValueError('periods must be contiguous including zero demand')
    # Opening stock is consumed first. Its unavoidable carrying cost is
    # independent of new orders; optimize only demand not already covered.
    remaining=opening;needs=[];demand=[g['demand'][i] for i in range(1,n+1)]
    for i,qty in enumerate(demand,1):
        used=min(remaining,qty);remaining-=used
        if qty>used:needs.append((i,qty-used))
    # Constant nonnegative holding cost and identical setup: there is an
    # optimum ordering only when net inventory would run out. Partition
    # positive net demand into successive lots, costing each lot exactly.
    m=len(needs);sumq=[0];sumt=[0]
    for i,q in needs:sumq.append(sumq[-1]+q);sumt.append(sumt[-1]+i*q)
    dp=[(0,0)]+[None]*m;prev=[None]*(m+1)
    for end in range(1,m+1):
        best=None
        for start in range(end):
            at=needs[start][0];qty=sumq[end]-sumq[start]
            carried=sumt[end]-sumt[start]-at*qty
            candidate=(dp[start][0]+setup+hold*carried,dp[start][1]+1,start)
            if best is None or candidate<best:best=candidate
        dp[end]=best[:2];prev[end]=best[2]
    orders={};end=m
    while end:
        start=prev[end];orders[needs[start][0]]=sumq[end]-sumq[start];end=start
    stock=opening;setup_total=holding_total=0;limit=2**53-1;result=[]
    for i,qty in enumerate(demand,1):
        prior=stock;order=orders.get(i,0);stock+=order-qty
        if stock<0:raise ValueError('internal stock conservation')
        fee=setup if order else 0;carrying=hold*stock;setup_total+=fee;holding_total+=carrying
        if setup_total+holding_total>limit:raise ValueError('cost outside supported exact range')
        result.append([sku,i,qty,prior,order,stock,fee,carrying,fee+carrying,'order' if order else 'no_order'])
    # Independently recompute holding for opening stock to cross-check DP total.
    remaining=opening;unavoidable=0
    for qty in demand:remaining=max(0,remaining-qty);unavoidable+=hold*remaining
    if stock!=remaining or setup_total+holding_total!=dp[m][0]+unavoidable:raise ValueError('cost conservation')
    out.extend(result)
    out.append([sku,'',sum(demand),opening,sum(orders.values()),stock,setup_total,holding_total,setup_total+holding_total,'horizon_total'])"""
_LOT_HEADER='kind,sku,period,demand_units,opening_stock,setup_cents,holding_cents_per_unit_period'
_LOT_OUTPUT='sku,period,demand_units,opening_inventory,order_units,closing_inventory,setup_cost_cents,holding_cost_cents,total_cost_cents,status'
_LOT_EXAMPLE='config,A,,,2,10,1\ndemand,A,1,3,,,\ndemand,A,2,2,,,\ndemand,A,3,4,,,\n'
WORKFLOWS['LOGISTICS-EXACT-LOT-COST-PLAN']=(_LOT_HEADER,_LOT_OUTPUT,_LOT_EXAMPLE,[['A','1','3','2','7','6','10','6','16','order'],['A','2','2','6','0','4','0','4','4','no_order'],['A','3','4','4','0','0','0','0','0','no_order'],['A','','9','2','7','0','10','10','20','horizon_total']],LOT_COST_EXACT)
GUIDES['LOGISTICS-EXACT-LOT-COST-PLAN']=('Plan d’approvisionnement multi-périodes à coût minimal','Saisir pour chaque référence une ligne config avec stock initial en unités, coût fixe par commande en centimes et coût de stockage par unité restant en fin de période, puis les lignes demand numérotées de 1 à 120 sans lacune, y compris les périodes à zéro. Optimise exactement le coût de lancement des commandes et de stockage, avec demandes connues et coûts constants non négatifs, livraison immédiate, sans rupture planifiée. Le stock initial est consommé en premier et son coût de stockage inévitable est inclus ; l’excédent initial demeure signalé. Quantité totale commandée fixée par le besoin net : le prix unitaire constant n’entre pas dans la comparaison. Coût exprimé en centimes d’une même devise. Jusqu’à 100 références indépendantes, 120 périodes chacune. Pas de délai fournisseur, capacité, quantité minimale, prix variable, péremption, prévision ou stock de sécurité calculé. Aucun achat ou changement de stock. Contrôler les hypothèses avant de décider.')
DESCRIPTIONS['LOGISTICS-EXACT-LOT-COST-PLAN']='Compare le coût fixe des commandes et le coût de stockage pour répartir les approvisionnements sur un horizon de demandes connues. Produit un calendrier de quantités, de stocks et de coûts, avec un minimum exact sous les hypothèses déclarées, sans passer de commande.'

# Exact single-resource, nonpreemptive sequence, all jobs ready at time zero.
# The EDD reference is a comparison baseline, not a rival software benchmark.
WORKSHOP_TARDINESS_EXACT = """import re
from collections import defaultdict
groups=defaultdict(dict)
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
for r in rows:
    batch,job=r['batch'],r['job_id']
    if not identity.fullmatch(batch) or not identity.fullmatch(job):raise ValueError('invalid identifier')
    group=groups[batch]
    if len(groups)>20 or len(group)>=14 or job in group:raise ValueError('duplicate or unsupported group size')
    duration,due,penalty=(integer(r[k]) for k in ('duration_minutes','due_minutes','penalty_cents_per_late_minute'))
    if not 1<=duration<=100000 or due>10000000 or penalty>1000000:raise ValueError('unsupported job parameters')
    group[job]=(duration,due,penalty)
for batch,group in sorted(groups.items()):
    ids=sorted(group);n=len(ids);size=1<<n;all_jobs=size-1
    durations,due,weights=zip(*(group[j] for j in ids))
    elapsed=[0]*size
    for mask in range(1,size):
        bit=mask&-mask;j=bit.bit_length()-1
        elapsed[mask]=elapsed[mask^bit]+durations[j]
    # Given the set of already scheduled jobs, the start of the next job
    # depends only on that set. Dynamic programming yields a global optimum.
    costs=[0]*size;choice=[-1]*size
    for mask in range(all_jobs-1,-1,-1):
        remaining=all_jobs^mask;best=None
        while remaining:
            bit=remaining&-remaining;remaining^=bit;j=bit.bit_length()-1
            candidate=max(0,elapsed[mask]+durations[j]-due[j])*weights[j]+costs[mask|bit]
            if best is None or candidate<best:
                best=candidate;choice[mask]=j
        costs[mask]=best
    # Baseline earliest due date with deterministic identity tie-break.
    baseline=0;clock=0
    for j in sorted(range(n),key=lambda j:(due[j],ids[j])):
        clock+=durations[j];baseline+=max(0,clock-due[j])*weights[j]
    mask=0;cost=late_total=0;seq=0
    while mask!=all_jobs:
        j=choice[mask];start=elapsed[mask];end=start+durations[j];late=max(0,end-due[j]);fee=late*weights[j]
        seq+=1;cost+=fee;late_total+=late
        out.append([batch,seq,ids[j],start,end,due[j],late,fee,'','','late' if late else 'on_time'])
        mask|=1<<j
    if cost!=costs[0] or cost>baseline:raise ValueError('objective conservation')
    out.append([batch,'','','',elapsed[all_jobs],'',late_total,cost,baseline,baseline-cost,'batch_total'])"""
_WORKSHOP_HEADER='batch,job_id,duration_minutes,due_minutes,penalty_cents_per_late_minute'
_WORKSHOP_OUTPUT='batch,sequence,job_id,start_minutes,end_minutes,due_minutes,late_minutes,penalty_cents,edd_penalty_cents,savings_vs_edd_cents,status'
_WORKSHOP_EXAMPLE='A,J1,5,4,1\nA,J2,3,5,20\n'
WORKFLOWS['WORKSHOP-EXACT-WEIGHTED-TARDINESS']=(_WORKSHOP_HEADER,_WORKSHOP_OUTPUT,_WORKSHOP_EXAMPLE,[['A','1','J2','0','3','5','0','0','','','on_time'],['A','2','J1','3','8','4','4','4','','','late'],['A','','','','8','','4','4','61','57','batch_total']],WORKSHOP_TARDINESS_EXACT)
GUIDES['WORKSHOP-EXACT-WEIGHTED-TARDINESS']=('Ordonnancement exact des commandes atelier à retard pondéré','Saisir pour chaque lot de planification indépendant un identifiant de commande, sa durée entière positive en minutes, l’échéance en minutes depuis le début de l’horizon et la pénalité déclarée en centimes par minute de retard. Jusqu’à 20 lots de 14 commandes. Toutes les commandes doivent être prêtes au début, sur une ressource unique disponible sans interruption, sans changement de série, dépendance ni panne. Calcule l’ordre minimisant la somme des pénalités, présente début, fin, retard et pénalité par commande, puis compare au tri par échéance croissante. La différence est un écart théorique sous les hypothèses saisies, pas une économie constatée ni une promesse. Les priorités doivent refléter les engagements métier vérifiés ; aucune commande de machine ni modification d’ERP. Contrôler les durées, disponibilités et échéances avant d’appliquer la proposition.')
DESCRIPTIONS['WORKSHOP-EXACT-WEIGHTED-TARDINESS']='Propose un ordre optimal pour des commandes prêtes sur une ressource d’atelier, en minimisant les pénalités pondérées de retard. Détaille les horaires et les retards, et compare la pénalité calculée à un classement par échéance croissante. Ne pilote pas les machines.'

# Exact, bounded allocation of individual rental assets to overlapping requests.
# Only declared compatible pairs are eligible; no inventory is reserved.
RENTAL_ASSIGNMENT_EXACT = """import heapq,re
from collections import defaultdict
groups=defaultdict(lambda:{'assets':set(),'requests':set(),'pairs':{}})
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
assets_seen=set();requests_seen=set()
for r in rows:
    kind,batch,asset,request,cost=(r[k] for k in ('kind','batch','asset_id','request_id','cost_cents'))
    if not identity.fullmatch(batch):raise ValueError('invalid batch identifier')
    g=groups[batch]
    if len(groups)>20:raise ValueError('maximum 20 independent batches')
    if kind=='asset':
        if not identity.fullmatch(asset) or request or cost or asset in assets_seen or len(g['assets'])>=40:raise ValueError('invalid or duplicate asset')
        assets_seen.add(asset);g['assets'].add(asset)
    elif kind=='request':
        if not identity.fullmatch(request) or asset or cost or request in requests_seen or len(g['requests'])>=40:raise ValueError('invalid or duplicate request')
        requests_seen.add(request);g['requests'].add(request)
    elif kind=='compatible':
        pair=(asset,request)
        if not identity.fullmatch(asset) or not identity.fullmatch(request) or pair in g['pairs'] or len(g['pairs'])>=1600:raise ValueError('invalid or duplicate compatibility')
        fee=integer(cost)
        if not 0<=fee<=10**9:raise ValueError('cost outside supported range')
        g['pairs'][pair]=fee
    else:raise ValueError('invalid row kind')
for batch,g in sorted(groups.items()):
    assets=sorted(g['assets']);requests=sorted(g['requests'])
    if not requests or not assets:raise ValueError('asset and request declarations required')
    if any(a not in g['assets'] or r not in g['requests'] for a,r in g['pairs']):raise ValueError('undeclared compatible pair')
    # Unit-capacity bipartite flow, successive shortest augmenting paths
    # with reduced costs. Every augmentation increases cardinality by one;
    # shortest residual paths minimize cost at that cardinality.
    na,nr=len(assets),len(requests);sink=na+nr+1;N=sink+1
    graph=[[] for _ in range(N)]
    def edge(u,v,cost):
        idx=len(graph[u]);graph[u].append([v,len(graph[v]),1,cost])
        graph[v].append([u,idx,0,-cost]);return idx
    amap={a:i+1 for i,a in enumerate(assets)}
    rmap={r:na+1+i for i,r in enumerate(requests)}
    for a in assets:edge(0,amap[a],0)
    refs={}
    for (a,r),fee in sorted(g['pairs'].items()):refs[a,r]=(amap[a],edge(amap[a],rmap[r],fee))
    for r in requests:edge(rmap[r],sink,0)
    potentials=[0]*N;total=flow=0
    while True:
        dist=[None]*N;parent=[None]*N;dist[0]=0;queue=[(0,0)]
        while queue:
            d,u=heapq.heappop(queue)
            if d!=dist[u]:continue
            for i,(v,rev,cap,cost) in enumerate(graph[u]):
                if not cap:continue
                reduced=cost+potentials[u]-potentials[v]
                if reduced<0:raise ValueError('internal reduced cost')
                nd=d+reduced
                if dist[v] is None or nd<dist[v]:
                    dist[v]=nd;parent[v]=(u,i);heapq.heappush(queue,(nd,v))
        if dist[sink] is None:break
        for u,d in enumerate(dist):
            if d is not None:potentials[u]+=d
        v=sink
        while v:
            u,i=parent[v];dest,rev,cap,fee=graph[u][i];graph[u][i][2]=0;graph[v][rev][2]=1;total+=fee;v=u
        flow+=1
    assigned={};used=set()
    for (a,r),(u,i) in refs.items():
        if graph[u][i][2]==0:
            if a in used or r in assigned:raise ValueError('internal duplicate allocation')
            assigned[r]=(a,g['pairs'][a,r]);used.add(a)
    eligible_requests={r for a,r in g['pairs']}
    if len(assigned)!=flow or sum(fee for a,fee in assigned.values())!=total:raise ValueError('objective conservation')
    for r in requests:
        if r in assigned:
            a,fee=assigned[r];out.append([batch,r,a,fee,'','','assigned'])
        else:out.append([batch,r,'','','','','unfilled_capacity' if r in eligible_requests else 'no_compatible_asset'])
    out.append([batch,'','',total,flow,nr-flow,'batch_total'])"""
_RENTAL_HEADER='kind,batch,asset_id,request_id,cost_cents'
_RENTAL_OUTPUT='batch,request_id,asset_id,cost_cents,filled_requests,unfilled_requests,status'
_RENTAL_EXAMPLE='asset,A,A1,,\nasset,A,A2,,\nrequest,A,,R1,\nrequest,A,,R2,\nrequest,A,,R3,\ncompatible,A,A1,R1,1\ncompatible,A,A1,R2,2\ncompatible,A,A2,R1,4\n'
WORKFLOWS['RENTAL-EXACT-ASSET-ASSIGNMENT']=(_RENTAL_HEADER,_RENTAL_OUTPUT,_RENTAL_EXAMPLE,[['A','R1','A2','4','','','assigned'],['A','R2','A1','2','','','assigned'],['A','R3','','','','','no_compatible_asset'],['A','','','6','2','1','batch_total']],RENTAL_ASSIGNMENT_EXACT)
GUIDES['RENTAL-EXACT-ASSET-ASSIGNMENT']=('Affectation exacte du parc de location aux réservations simultanées','Saisir une ligne asset par équipement individuel déjà déclaré disponible pour toute la période, une ligne request par réservation exigeant exactement un équipement, puis une ligne compatible par paire autorisée, avec le coût additionnel en centimes d’une même devise. L’absence de paire signifie incompatible, jamais coût nul. Jusqu’à 20 lots simultanés indépendants, 40 équipements et 40 réservations chacun, avec identifiants équipement et réservation uniques dans tout le fichier. Le calcul optimise d’abord le nombre de demandes satisfaites, puis le total des coûts parmi ces affectations ; départage déterministe. Aucun calendrier calculé : les disponibilités, compatibilités, vérifications et coûts doivent être établis avant import. Pas de réservation réelle, de facturation, de regroupement d’équipements, ni d’affectation entre lots. Contrôler le résultat avant toute modification du planning.')
DESCRIPTIONS['RENTAL-EXACT-ASSET-ASSIGNMENT']='Affecte un parc d’équipements disponibles à des réservations simultanées selon les compatibilités et coûts déclarés. Maximise le nombre de réservations couvertes, puis minimise le coût total ; distingue absence de matériel compatible et capacité insuffisante. Ne modifie aucune réservation.'

# Exact reconciliation proposal for one receipt and a declared isolated set of
# open invoice balances. Ambiguous subset sums never produce assignments.
PAYMENT_INVOICE_SUBSET_EXACT = """import re
from collections import defaultdict
groups=defaultdict(lambda:{'payment':None,'invoices':{},'currency':None})
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
invoice_ids=set();payment_ids=set()
for r in rows:
    kind,group,key,currency,raw=(r[k] for k in ('kind','group_id','record_id','currency','amount_cents'))
    if not identity.fullmatch(group) or not identity.fullmatch(key) or not re.fullmatch(r'[A-Z]{3}',currency):raise ValueError('invalid identifier or currency')
    amount=integer(raw)
    if not 1<=amount<=10**12:raise ValueError('positive amount required')
    g=groups[group]
    if len(groups)>100:raise ValueError('maximum 100 independent groups')
    if g['currency'] is not None and g['currency']!=currency:raise ValueError('mixed currency')
    g['currency']=currency
    if kind=='payment':
        if g['payment'] is not None or key in payment_ids:raise ValueError('duplicate payment')
        payment_ids.add(key);g['payment']=(key,amount)
    elif kind=='invoice':
        if key in invoice_ids or len(g['invoices'])>=24:raise ValueError('duplicate or too many invoices')
        invoice_ids.add(key);g['invoices'][key]=amount
    else:raise ValueError('invalid kind')
for group,g in sorted(groups.items()):
    if g['payment'] is None:raise ValueError('one payment required per group')
    payment,target=g['payment'];currency=g['currency'];items=sorted(g['invoices'].items())
    mid=len(items)//2;left=items[:mid];right=items[mid:]
    def sums(values):
        totals=[0]
        for _,value in values:totals.extend([t+value for t in totals])
        return totals
    # Meet in the middle: enumerate at most 4096 subsets per half. For a
    # sum, retain one witness plus multiplicity capped at two. Positive
    # balances and one currency are prerequisites; no tolerance implied.
    index={}
    for mask,amount in enumerate(sums(right)):
        if amount>target:continue
        old=index.get(amount)
        if old is None:index[amount]=(mask,1)
        elif old[1]==1:index[amount]=(old[0],2)
    witness=None;count=0
    for lm,total in enumerate(sums(left)):
        if total>target:continue
        candidate=index.get(target-total)
        if candidate is None:continue
        if not count:witness=(lm,candidate[0])
        count=min(2,count+candidate[1])
        if count==2:break
    if count==1:
        selected=[item for half,mask in zip((left,right),witness) for i,item in enumerate(half) if mask&(1<<i)]
        if sum(v for _,v in selected)!=target or not selected:raise ValueError('objective conservation')
        for inv,value in selected:out.append([group,payment,currency,target,inv,value,'','unique_exact_candidate'])
        out.append([group,payment,currency,target,'','',1,'unique_summary'])
    else:
        out.append([group,payment,currency,target,'','',count,'ambiguous_multiple' if count else 'no_exact_match'])"""
_PAYMENT_SUBSET_HEADER='kind,group_id,record_id,currency,amount_cents'
_PAYMENT_SUBSET_OUTPUT='group_id,payment_id,currency,payment_cents,invoice_id,invoice_cents,match_count_capped,status'
_PAYMENT_SUBSET_EXAMPLE='payment,A,P1,EUR,100\ninvoice,A,I1,EUR,30\ninvoice,A,I2,EUR,70\ninvoice,A,I3,EUR,90\npayment,B,P2,EUR,100\ninvoice,B,I4,EUR,100\ninvoice,B,I5,EUR,40\ninvoice,B,I6,EUR,60\n'
WORKFLOWS['ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET']=(_PAYMENT_SUBSET_HEADER,_PAYMENT_SUBSET_OUTPUT,_PAYMENT_SUBSET_EXAMPLE,[['A','P1','EUR','100','I1','30','','unique_exact_candidate'],['A','P1','EUR','100','I2','70','','unique_exact_candidate'],['A','P1','EUR','100','','','1','unique_summary'],['B','P2','EUR','100','','','2','ambiguous_multiple']],PAYMENT_INVOICE_SUBSET_EXACT)
GUIDES['ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET']=('Proposition exacte de rapprochement d’un paiement groupé','Par lot indépendant et même devise, saisir un règlement déjà enregistré et les soldes positifs de factures ouvertes autorisées, déjà dédupliqués, en centimes. Une seule ligne payment et au plus 24 lignes invoice par lot ; 100 lots au maximum, identifiants distincts dans l’ensemble du fichier. Le groupe doit correspondre au même tiers et à un périmètre validé ; ne jamais diviser un ensemble concurrent de factures entre plusieurs règlements. Calcule si une unique combinaison de soldes entiers égale exactement le règlement. S’il existe plusieurs combinaisons ou aucune, aucune affectation n’est proposée. match_count_capped vaut 2 pour deux ou davantage. Ne gère ni acomptes, avoirs, devises mixtes, escomptes ou affectations partielles, ni date ou ordre de règlement. Une combinaison unique est une proposition arithmétique, non une preuve d’intention du payeur. Vérifier les justificatifs et confirmer manuellement. Aucun accès bancaire, encaissement, écriture comptable ni lettrage automatique.')
DESCRIPTIONS['ACCOUNTING-EXACT-PAYMENT-INVOICE-SUBSET']='Recherche la combinaison de soldes de factures correspondant exactement à un paiement groupé déclaré. Distingue une correspondance unique, plusieurs combinaisons possibles et l’absence de correspondance. Aucun accès bancaire ni lettrage automatique.'

# Exact edit alignment to a declared finite-state workflow (not inferred
# conformance certification). A model move is a hypothesis, not a real event.
PROCESS_ALIGNMENT_EXACT = """if rows:
    import heapq,re
    from collections import defaultdict,deque
    identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
    start=None;accept=set();edges=defaultdict(dict);states=set();cases={};event_count=0;transition_count=0
    for r in rows:
        kind,case,seq,source_state,destination_state,act=(r[k] for k in ('kind','case_id','sequence','from_state','to_state','activity'))
        if kind=='start':
            if start is not None or not identity.fullmatch(source_state) or case or seq or destination_state or act:raise ValueError('invalid start')
            start=source_state;states.add(source_state)
        elif kind=='accept':
            if not identity.fullmatch(source_state) or source_state in accept or case or seq or destination_state or act:raise ValueError('invalid accepting state')
            accept.add(source_state);states.add(source_state)
        elif kind=='transition':
            if case or seq or not all(identity.fullmatch(x) for x in (source_state,destination_state,act)) or act in edges[source_state]:raise ValueError('invalid or ambiguous transition')
            edges[source_state][act]=destination_state;states.update((source_state,destination_state));transition_count+=1
            if transition_count>200:raise ValueError('maximum 200 transitions')
        elif kind=='case':
            if not identity.fullmatch(case) or case in cases or seq or source_state or destination_state or act or len(cases)>=100:raise ValueError('invalid or duplicate case')
            cases[case]={}
        elif kind=='event':
            if not identity.fullmatch(case) or not identity.fullmatch(act) or source_state or destination_state:raise ValueError('invalid event')
            # Events can precede their declarations in the imported file.
            event_count+=1
            if event_count>20000:raise ValueError('maximum 20000 events')
        else:raise ValueError('invalid record kind')
        if len(states)>40:raise ValueError('maximum 40 model states')
    if start is None or not accept or not cases:raise ValueError('model start, end and cases required')
    reachable={start};todo=deque([start])
    while todo:
        u=todo.popleft()
        for v in edges[u].values():
            if v not in reachable:reachable.add(v);todo.append(v)
    if not accept&reachable:raise ValueError('model cannot reach accepting state')
    for r in rows:
        if r['kind']!='event':continue
        case=r['case_id'];pos=integer(r['sequence'])
        if case not in cases or not 1<=pos<=200 or pos in cases[case]:raise ValueError('unknown case, duplicate or invalid sequence')
        cases[case][pos]=r['activity']
    # State/position graph: synchronous transition cost zero, extra log
    # event costs one, missing model transition costs one. Dijkstra returns
    # a minimum insert/delete alignment to a complete accepted model path.
    for case,seq in sorted(cases.items()):
        n=len(seq)
        if set(seq)!=set(range(1,n+1)):raise ValueError('event sequence must be contiguous')
        events=[seq[i] for i in range(1,n+1)]
        first=(0,start);dist={first:0};parent={};heap=[(0,0,start)];goal=None
        def relax(u,v,cost,op,activity,position):
            candidate=dist[u]+cost
            if v not in dist or candidate<dist[v]:
                dist[v]=candidate;parent[v]=(u,op,activity,position,cost);heapq.heappush(heap,(candidate,*v))
        while heap:
            cost,pos,state=heapq.heappop(heap);u=(pos,state)
            if cost!=dist[u]:continue
            if pos==n and state in accept:goal=u;break
            allowed=edges[state]
            if pos<n:
                act=events[pos]
                if act in allowed:relax(u,(pos+1,allowed[act]),0,'matched',act,pos+1)
                relax(u,(pos+1,state),1,'extra_event',act,pos+1)
            for act,destination_state in sorted(allowed.items()):
                relax(u,(pos,destination_state),1,'missing_event',act,'')
        if goal is None:raise ValueError('internal alignment failure')
        moves=[];v=goal
        while v!=first:
            u,op,act,position,cost=parent[v];moves.append((position,act,u[1],v[1],op,cost));v=u
        moves.reverse();matched=missing=extra=0
        for i,(position,act,source_state,destination_state,op,cost) in enumerate(moves,1):
            matched+=int(op=='matched');missing+=int(op=='missing_event');extra+=int(op=='extra_event')
            out.append([case,i,position,act,source_state,destination_state,op,cost,'','','',''])
        if matched+extra!=n or missing+extra!=dist[goal]:raise ValueError('alignment conservation')
        out.append([case,'','','',start,goal[1],'summary',dist[goal],matched,missing,extra,'conformant_to_model' if not dist[goal] else 'deviations_to_review'])"""
_PROCESS_HEADER='kind,case_id,sequence,from_state,to_state,activity'
_PROCESS_OUTPUT='case_id,alignment_step,observed_position,activity,from_state,to_state,operation,edit_cost,matched_events,missing_events,extra_events,status'
_PROCESS_EXAMPLE='start,,,S,,\naccept,,,E,,\ntransition,,,S,M,receive\ntransition,,,M,E,check\ncase,C1,,,,\nevent,C1,1,,,receive\nevent,C1,2,,,other\n'
WORKFLOWS['QUALITY-EXACT-PROCESS-ALIGNMENT']=(_PROCESS_HEADER,_PROCESS_OUTPUT,_PROCESS_EXAMPLE,[['C1','1','1','receive','S','M','matched','0','','','',''],['C1','2','','check','M','E','missing_event','1','','','',''],['C1','3','2','other','E','E','extra_event','1','','','',''],['C1','','','','S','E','summary','2','1','1','1','deviations_to_review']],PROCESS_ALIGNMENT_EXACT)
GUIDES['QUALITY-EXACT-PROCESS-ALIGNMENT']=('Alignement exact des traces avec un processus de référence','Déclarer un état start, au moins un état accept et les transitions autorisées entre états par nom d’activité. Pour chaque état, une activité ne peut mener qu’à un état. Déclarer chaque case, puis ses événements numérotés à partir de 1 sans lacune. Un cas vide est accepté si déclaré. Maximum 40 états, 200 transitions, 100 cas de 200 événements, 20 000 événements au total. Calcule l’alignement complet minimisant le nombre d’événements manquants et supplémentaires, coût unitaire 1 ; un événement correspondant à une transition coûte zéro. Affiche le chemin, les écarts et un récapitulatif, avec départage déterministe mais sans prétendre que le chemin minimal est unique. Une transition manquante est uniquement une hypothèse de rapprochement, jamais une preuve d’événement réel. L’état de fin est celui du modèle et non une attestation de conformité réglementaire ou qualité. Pas de BPMN, temps, acteurs, décisions automatiques, écriture de journal ou action externe. Valider le modèle et les traces avant interprétation.')
DESCRIPTIONS['QUALITY-EXACT-PROCESS-ALIGNMENT']='Compare des journaux d’événements à un modèle de processus explicitement déclaré. Calcule un alignement exact qui minimise les événements manquants ou supplémentaires et détaille les écarts à examiner. Aucun événement ni dossier réel modifié.'

# Exact homogeneous step-and-repeat strip layout. The optimization domain
# is horizontal or vertical full strips, not arbitrary 2-D rectangle nesting.
PRINT_STRIP_IMPOSITION_EXACT = """import re
from math import gcd
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
seen=set()
if len(rows)>5000:raise ValueError('maximum 5000 independent layouts')
for r in rows:
    job=r['job_id']
    if not identity.fullmatch(job) or job in seen:raise ValueError('invalid or duplicate job')
    seen.add(job)
    sw,sh,pw,ph=(integer(r[k]) for k in ('sheet_w','sheet_h','piece_w','piece_h'))
    ml,mr,mt,mb,gx,gy=(integer(r[k]) for k in ('margin_left','margin_right','margin_top','margin_bottom','gutter_x','gutter_y'))
    qty=integer(r['copies_needed']);rot=r['rotation_allowed']
    if not all(10<=x<=20000 for x in (sw,sh,pw,ph)) or max(ml,mr,mt,mb,gx,gy)>20000 or not 1<=qty<=10**9 or rot not in ('yes','no'):raise ValueError('unsupported dimensions, copies or rotation')
    width=sw-ml-mr;height=sh-mt-mb
    if width<=0 or height<=0:raise ValueError('margins consume sheet')
    def capacity(span,dimension,gap):
        return (span+gap)//(dimension+gap) if span>=dimension else 0
    baseline=max(capacity(width,pw,gx)*capacity(height,ph,gy),capacity(width,ph,gx)*capacity(height,pw,gy) if rot=='yes' else 0)
    best=None
    for direction,cross,depth,gc,gd,c0,d0,c1,d1 in (
        ('horizontal',width,height,gx,gy,pw,ph,ph,pw),
        ('vertical',height,width,gy,gx,ph,pw,pw,ph)):
        across0=capacity(cross,c0,gc);across1=capacity(cross,c1,gc) if rot=='yes' else 0
        n0=capacity(depth,d0,gd) if across0 else 0
        n1=capacity(depth,d1,gd) if across1 else 0
        p0,p1=d0+gd,d1+gd;available=depth+gd
        # The value and occupancy change linearly along a residue class:
        # increasing a by p1/gcd decreases b by p0/gcd, with exactly
        # unchanged occupied depth. Hence an endpoint of each class
        # suffices, even with deterministic tie-breaking. Enumerate the
        # cheaper of the two equivalent residue families.
        if not n0 or not n1:
            pairs=[(n0,0),(0,n1)]
        else:
            common=gcd(p0,p1);step_a,step_b=p1//common,p0//common
            pairs=[]
            if min(n0+1,step_a)<=min(n1+1,step_b):
                delta=step_a*across0-step_b*across1
                for a in range(min(n0+1,step_a)):
                    if delta>=0:a+=((n0-a)//step_a)*step_a
                    b=(available-a*p0)//p1
                    pairs.append((a,b))
            else:
                delta=step_b*across1-step_a*across0
                for b in range(min(n1+1,step_b)):
                    if delta>0:b+=((n1-b)//step_b)*step_b
                    a=(available-b*p1)//p0
                    pairs.append((a,b))
        for a,b in pairs:
            copies=a*across0+b*across1
            if not copies:continue
            occupied=a*p0+b*p1-gd
            if occupied>depth:raise ValueError('internal layout bound')
            # Compare exact optimum residue endpoints for both strip directions.
            # Tie prefers less occupied depth, horizontal then fewer rotations.
            rank=(-copies,occupied,int(direction=='vertical'),b,a)
            if best is None or rank<best[0]:best=(rank,direction,a,b,across0,across1,depth-occupied)
    if best is None:
        out.append([job,'',0,0,0,0,0,baseline,'','','','',0,'no_fit']);continue
    rank,direction,a,b,across0,across1,remainder=best
    copies=-rank[0]
    if copies<baseline or not baseline or copies*pw*ph>width*height:raise ValueError('layout conservation')
    sheets=(qty+copies-1)//copies;uniform=(qty+baseline-1)//baseline
    utilization=copies*pw*ph*10000//(sw*sh)
    out.append([job,direction,a,b,across0 if a else 0,across1 if b else 0,copies,baseline,remainder,sheets,uniform,uniform-sheets,utilization,'fits'])"""
_PRINT_STRIP_HEADER='job_id,sheet_w,sheet_h,piece_w,piece_h,margin_left,margin_right,margin_top,margin_bottom,gutter_x,gutter_y,rotation_allowed,copies_needed'
_PRINT_STRIP_OUTPUT='job_id,strip_direction,normal_strips,rotated_strips,normal_pieces_per_strip,rotated_pieces_per_strip,copies_per_sheet,uniform_copies_per_sheet,remaining_strip_depth,sheets_needed,uniform_sheets_needed,sheets_saved_vs_uniform,utilization_bps,status'
_PRINT_STRIP_EXAMPLE='P,1000,700,400,300,0,0,0,0,0,0,yes,100\n'
WORKFLOWS['PRINT-EXACT-STRIP-IMPOSITION']=(_PRINT_STRIP_HEADER,_PRINT_STRIP_OUTPUT,_PRINT_STRIP_EXAMPLE,[['P','horizontal','1','1','2','3','5','4','0','20','25','5','8571','fits']],PRINT_STRIP_IMPOSITION_EXACT)
GUIDES['PRINT-EXACT-STRIP-IMPOSITION']=('Optimisation exacte de poses en bandes pour pièces identiques','Saisir les dimensions en dixièmes de millimètre : feuille et format extérieur de la pièce avec fond perdu déjà inclus, marges de feuille aux quatre côtés, gouttières horizontale et verticale, autorisation explicite de rotation à 90 degrés, nombre de copies souhaité. Jusqu’à 5000 dossiers indépendants. Optimise le nombre de poses parmi les bandes horizontales ou verticales de pièces identiques, avec orientation unique dans chaque bande. Le calcul n’est pas une optimisation générale de placement 2D. Compare au meilleur quadrillage d’orientation uniforme, indique les bandes, poses par bande, reliquat de profondeur, feuilles théoriques et part de surface occupée (points de base, pièce avec fond perdu incluse). L’écart de feuilles est théorique ; aucun PDF, fichier d’impression, trait de coupe, calage, perte de démarrage, recto-verso, sens des fibres ou commande de machine calculé. Contrôler dimensions, autorisation de rotation et contraintes imprimeur avant emploi.')
DESCRIPTIONS['PRINT-EXACT-STRIP-IMPOSITION']='Optimise les poses de pièces imprimées identiques sur une feuille dans un modèle de bandes, avec marges, gouttières et rotation autorisée. Compare les feuilles nécessaires à un quadrillage uniforme et détaille le gain théorique. Ne modifie aucun fichier d’impression.'

# Exact civil-minute support SLA calculation on one declared weekly calendar.
# No live clock, time zone inference, ticket update or contractual conclusion.
SUPPORT_SLA_EXACT = """import re,bisect
from datetime import datetime,date
from collections import defaultdict
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
windows=defaultdict(list);closures=set();tickets={};pauses=defaultdict(list)
def clock(value,end=False):
    if end and value=='24:00':return 1440
    if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',value):raise ValueError('invalid civil clock')
    return int(value[:2])*60+int(value[3:])
def day(value):
    d=date.fromisoformat(value)
    if d.isoformat()!=value or not 2000<=d.year<=2100:raise ValueError('invalid calendar date')
    return d.toordinal()-1
def stamp(value):
    instant=datetime.fromisoformat(value)
    if instant.tzinfo is not None or instant.isoformat(timespec='minutes')!=value or not 2000<=instant.year<=2100:raise ValueError('local ISO minute required')
    return (instant.date().toordinal()-1)*1440+instant.hour*60+instant.minute
for r in rows:
    kind=r['kind']
    required={'window':('weekday','window_start','window_end'),'closure':('closed_date',),'ticket':('ticket_id','start_local','end_local','target_minutes','ticket_status'),'pause':('ticket_id','start_local','end_local')}.get(kind)
    if required is None or any(not r[k] for k in required) or any(r[k] for k in r if k not in ('kind',*required)):raise ValueError('invalid record fields')
    if kind=='window':
        wd=integer(r['weekday']);a=clock(r['window_start']);b=clock(r['window_end'],True)
        if wd>6 or b<=a or len(windows[wd])>=4:raise ValueError('invalid weekly window')
        windows[wd].append((a,b))
    elif kind=='closure':
        d=day(r['closed_date'])
        if d in closures or len(closures)>=1000:raise ValueError('duplicate or too many closures')
        closures.add(d)
    elif kind=='ticket':
        key=r['ticket_id'];a,b=stamp(r['start_local']),stamp(r['end_local']);target=integer(r['target_minutes']);status=r['ticket_status']
        if not identity.fullmatch(key) or key in tickets or len(tickets)>=1000 or not 0<=b-a<=366*1440 or not 1<=target<=10**6 or status not in ('open','closed'):raise ValueError('invalid or duplicate ticket')
        tickets[key]=(a,b,target,status)
    elif kind=='pause':
        key=r['ticket_id'];a,b=stamp(r['start_local']),stamp(r['end_local'])
        if not identity.fullmatch(key) or b<=a or len(pauses[key])>=32:raise ValueError('invalid pause')
        pauses[key].append((a,b))
if rows:
    if not windows:raise ValueError('weekly calendar required')
    for wd,intervals in windows.items():
        intervals.sort()
        if any(b>c for (a,b),(c,d) in zip(intervals,intervals[1:])):raise ValueError('overlapping weekly windows')
    if any(key not in tickets for key in pauses):raise ValueError('pause without ticket')
    # Ordinal day zero is Monday. Prefix business time consists of full
    # weeks, the partial week and the current day. Closed dates subtract
    # their whole scheduled day through a separate sorted prefix index.
    day_totals=[sum(b-a for a,b in windows.get(wd,[])) for wd in range(7)]
    week_prefix=[0]
    for v in day_totals:week_prefix.append(week_prefix[-1]+v)
    days=sorted(closures);excluded_prefix=[0]
    for d in days:excluded_prefix.append(excluded_prefix[-1]+day_totals[d%7])
    def prefix(t):
        d,minute=divmod(t,1440);weeks,wd=divmod(d,7)
        before=weeks*week_prefix[-1]+week_prefix[wd]-excluded_prefix[bisect.bisect_left(days,d)]
        if d in closures:return before
        return before+sum(max(0,min(minute,b)-a) for a,b in windows.get(wd,[]))
    for key,(a,b,target,status) in sorted(tickets.items()):
        gross=prefix(b)-prefix(a)
        merged=[]
        for x,y in sorted(pauses.get(key,[])):
            if x<a or y>b:raise ValueError('pause outside ticket')
            if merged and x<=merged[-1][1]:merged[-1]=(merged[-1][0],max(y,merged[-1][1]))
            else:merged.append((x,y))
        paused=sum(prefix(y)-prefix(x) for x,y in merged);net=gross-paused
        if not 0<=paused<=gross:raise ValueError('time conservation')
        remaining=max(0,target-net);over=max(0,net-target)
        label=('closed_breached' if over else 'closed_within') if status=='closed' else ('open_breached' if over else 'open_remaining' if remaining else 'open_at_limit')
        out.append([key,b-a,gross,paused,net,target,remaining,over,label])"""
_SLA_HEADER='kind,ticket_id,weekday,window_start,window_end,closed_date,start_local,end_local,target_minutes,ticket_status'
_SLA_OUTPUT='ticket_id,civil_elapsed_minutes,business_minutes,paused_business_minutes,net_business_minutes,target_minutes,remaining_minutes,overdue_minutes,status'
_SLA_EXAMPLE='window,,3,09:00,17:00,,,,,\nwindow,,4,09:00,17:00,,,,,\nwindow,,0,09:00,17:00,,,,,\nclosure,,,,,2026-12-25,,,,\nticket,T1,,,,,2026-12-24T15:00,2026-12-28T11:00,150,open\npause,T1,,,,,2026-12-24T15:30,2026-12-24T16:30,,\npause,T1,,,,,2026-12-24T16:00,2026-12-24T17:30,,\n'
WORKFLOWS['SUPPORT-EXACT-BUSINESS-SLA']=(_SLA_HEADER,_SLA_OUTPUT,_SLA_EXAMPLE,[['T1','5520','240','90','150','150','0','0','open_at_limit']],SUPPORT_SLA_EXACT)
GUIDES['SUPPORT-EXACT-BUSINESS-SLA']=('Mesure exacte des délais de support en minutes ouvrées','Déclarer une seule semaine de référence par fichier, weekday de 0 lundi à 6 dimanche, jusqu’à quatre créneaux par jour HH:MM non chevauchants (24:00 uniquement comme fin), et les journées de fermeture dates ISO. Les jours non déclarés sont fermés. Déclarer jusqu’à 1000 tickets avec identifiant, début et fin ou horodatage de revue local YYYY-MM-DDTHH:MM, objectif en minutes ouvrées, statut open ou closed, durée maximale 366 jours. Jusqu’à 32 pauses autorisées par ticket, toutes incluses dans son intervalle ; les pauses qui se recouvrent sont fusionnées et seules les minutes ouvrées sont déduites. Tous les horaires doivent être du même calendrier civil local ; pas de conversion UTC/fuseau ni de compensation de changement d’heure, pas de calcul de délai contractuel ou pénalités. Entrer la règle de pause, les jours fériés et l’horodatage final réellement applicables. Aucune connexion au support, fermeture, notification, action automatique ou évaluation du personnel.')
DESCRIPTIONS['SUPPORT-EXACT-BUSINESS-SLA']='Calcule le délai net des tickets de support dans un calendrier ouvré déclaré, avec fermetures et pauses superposées. Distingue temps civil, temps ouvré, temps déduit et marge ou dépassement de l’objectif. Aucun ticket ni calendrier modifié.'

# Exact, single-product shift loss accounting; no machine control.
OEE_SHIFT_EXACT = """import re
from collections import defaultdict
shifts={};events=defaultdict(list)
for r in rows:
    kind,key=r['kind'],r['shift_id']
    if kind not in ('shift','excluded','stop') or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}',key):raise ValueError('invalid shift identity')
    a,b=integer(r['start_s']),integer(r['end_s'])
    if b<=a or b-a>86400:raise ValueError('invalid time range')
    if kind=='shift':
        if key in shifts or len(shifts)>=5000:raise ValueError('duplicate or too many shifts')
        ideal,total,good=(integer(r[k]) for k in ('ideal_ms','total_parts','good_parts'))
        if not 1<=ideal<=86400000 or total>10**8 or good>total:raise ValueError('invalid quantity or ideal cycle')
        shifts[key]=(a,b,ideal,total,good)
    else:
        if any(r[k] for k in ('ideal_ms','total_parts','good_parts')) or len(events[key])>=1000:raise ValueError('invalid event fields or limit')
        events[key].append((a,b,kind))
if any(k not in shifts for k in events):raise ValueError('event without shift')
def ratio(n,d):
    return (n*10000)//d if d else ''
for key,(a,b,ideal,total,good) in sorted(shifts.items()):
    edges=defaultdict(lambda:[0,0]);edges[a];edges[b]
    for x,y,kind in events.get(key,[]):
        if not a<=x<y<=b:raise ValueError('event outside shift')
        k=0 if kind=='excluded' else 1
        edges[x][k]+=1;edges[y][k]-=1
    prev=a;excluded=stopped=0;ex=st=0
    for t,(dx,ds) in sorted(edges.items()):
        span=t-prev
        if ex:excluded+=span
        elif st:stopped+=span
        ex+=dx;st+=ds;prev=t
    planned=(b-a-excluded)*1000;downtime=stopped*1000;run=planned-downtime
    ideal_total=total*ideal;productive=good*ideal
    if not planned:label='no_planned_time' if not total else 'review_no_planned_time'
    elif not run:label='no_run_time' if not total else 'review_no_run_time'
    elif ideal_total>run:label='review_ideal_cycle'
    elif not total:label='no_parts'
    else:label='ok'
    if label.startswith('review'):
        perf=qual=oee=speedloss=qualityloss=productive_out=''
    else:
        perf=ratio(ideal_total,run);qual=ratio(good,total);oee=ratio(productive,planned)
        speedloss=run-ideal_total;qualityloss=ideal_total-productive;productive_out=productive
        if downtime+speedloss+qualityloss+productive!=planned:raise ValueError('loss conservation')
    out.append([key,b-a,excluded,planned,downtime,run,total,good,ratio(run,planned),perf,qual,oee,speedloss,qualityloss,productive_out,label])"""
_OEE_HEADER='kind,shift_id,start_s,end_s,ideal_ms,total_parts,good_parts'
_OEE_OUTPUT='shift_id,shift_seconds,excluded_seconds,planned_ms,stop_loss_ms,run_ms,total_parts,good_parts,availability_bps,performance_bps,quality_bps,oee_bps,speed_loss_ms,quality_loss_ms,productive_ms,status'
_OEE_EXAMPLE='shift,S,0,100,1000,60,54\nexcluded,S,10,20,,,\nstop,S,15,30,,,\nstop,S,25,40,,,\n'
WORKFLOWS['MANUFACTURING-EXACT-SHIFT-OEE']=(_OEE_HEADER,_OEE_OUTPUT,_OEE_EXAMPLE,[['S','100','10','90000','20000','70000','60','54','7777','8571','9000','6000','10000','6000','54000','ok']],OEE_SHIFT_EXACT)
GUIDES['MANUFACTURING-EXACT-SHIFT-OEE']=('Calcul du TRS et décomposition exacte des pertes par poste','Pour chaque poste indépendant et mono-produit, déclarer une ligne shift avec les bornes en secondes entières sur un même repère, cycle idéal en millisecondes par pièce, pièces totales et pièces bonnes. Déclarer les périodes exclues du temps planifié (excluded) et les arrêts pendant la production (stop), toutes incluses dans le poste. Les chevauchements sont fusionnés ; les exclusions priment sur les arrêts afin de ne pas compter deux fois une perte. Décompose chaque temps planifié en arrêt, perte de vitesse, perte qualité et temps productif idéal. Les taux disponibilité, performance, qualité et TRS sont tronqués au point de base sur leurs fractions exactes sans multiplication de taux arrondis. Dénominateur zéro : valeur absente ; cadence idéale incohérente ou production hors temps : statut de revue et pas de TRS. Jusqu’à 5000 postes de 24 h maximum, 1000 événements par poste sous limite globale du fichier. Ne compare pas les salariés, ne mélange pas des vitesses de produits différentes, ne déduit pas de catégories d’arrêt automatiquement et ne commande aucune machine. Vérifier le cycle idéal et la classification des événements avant décision.')
DESCRIPTIONS['MANUFACTURING-EXACT-SHIFT-OEE']='Décompose le temps de production planifié par poste en pertes d’arrêt, de vitesse et de qualité, puis calcule le TRS à partir des quantités et de la cadence idéale déclarées. Évite les doubles comptes d’arrêts et signale les cadences incohérentes, sans modifier les équipements.'

# Interval partitioning for interchangeable event rooms. Half-open buffered
# intervals allow reuse exactly at release; the peak overlap is a lower bound
# and heap assignment attains it without moving any booking.
ROOM_POOL_EXACT = """import heapq,re
from collections import defaultdict
pools={};bookings=defaultdict(list);seen=set()
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
for r in rows:
    kind,pool=r['kind'],r['pool_id']
    if not identity.fullmatch(pool):raise ValueError('invalid pool identity')
    if kind=='pool':
        if pool in pools or any(r[k] for k in ('booking_id','start_min','end_min','setup_min','reset_min')):raise ValueError('invalid pool or duplicate')
        capacity=integer(r['available_rooms'])
        if capacity>10000 or len(pools)>=5000:raise ValueError('pool capacity or count')
        pools[pool]=capacity
    elif kind=='booking':
        key=r['booking_id']
        if not identity.fullmatch(key) or (pool,key) in seen or r['available_rooms']:raise ValueError('invalid booking or duplicate')
        a,b,setup,reset=(integer(r[k]) for k in ('start_min','end_min','setup_min','reset_min'))
        if not 0<=a-setup or not a<b or b+reset>5256000 or max(setup,reset)>1440:raise ValueError('invalid booking time')
        seen.add((pool,key));bookings[pool].append((a-setup,b+reset,key,a,b))
    else:raise ValueError('invalid record')
if any(p not in pools for p in bookings):raise ValueError('booking without pool')
for pool,capacity in sorted(pools.items()):
    active=[];free=[];allocated=0;peak=0;peak_at=''
    for start,end,key,a,b in sorted(bookings.get(pool,[])):
        while active and active[0][0]<=start:
            _,released=heapq.heappop(active);heapq.heappush(free,released)
        if free:room=heapq.heappop(free)
        else:allocated+=1;room=allocated
        heapq.heappush(active,(end,room))
        if len(active)>peak:peak=len(active);peak_at=start
        out.append([pool,key,a,b,start,end,room,capacity,'','','','assigned' if room<=capacity else 'additional_room_required'])
    if allocated!=peak:raise ValueError('capacity invariant')
    out.append([pool,'','','','','','',capacity,peak,max(0,peak-capacity),peak_at,'pool_total'])"""
_ROOM_HEADER='kind,pool_id,booking_id,start_min,end_min,setup_min,reset_min,available_rooms'
_ROOM_OUTPUT='pool_id,booking_id,start_min,end_min,occupied_start_min,occupied_end_min,virtual_room,available_rooms,minimum_rooms,additional_rooms,first_peak_min,status'
_ROOM_EXAMPLE='pool,A,,,,,,1\nbooking,A,B1,10,20,0,5,\nbooking,A,B2,20,30,0,0,\nbooking,A,B3,25,40,0,0,\n'
WORKFLOWS['EVENT-EXACT-ROOM-POOL']=(_ROOM_HEADER,_ROOM_OUTPUT,_ROOM_EXAMPLE,[['A','B1','10','20','10','25','1','1','','','','assigned'],['A','B2','20','30','20','30','2','1','','','','additional_room_required'],['A','B3','25','40','25','40','1','1','','','','assigned'],['A','','','','','','','1','2','1','20','pool_total']],ROOM_POOL_EXACT)
GUIDES['EVENT-EXACT-ROOM-POOL']=('Dimensionnement exact des salles événementielles','Déclarer un groupe pool par type de salles strictement interchangeables et le nombre réellement disponible. Pour chaque réservation booking, saisir un identifiant unique dans le groupe, début et fin en minutes entières sur un même repère (0 à 5 256 000), préparation setup_min avant le début et remise en état reset_min après la fin (0 à 1440 chacune), tous compris dans le repère. Les créneaux occupés sont semi-ouverts : une salle libérée à la minute de début suivante est réutilisable. Le résultat propose des numéros de salle virtuels, le minimum exact de salles requises, leur écart avec le parc et la première minute où ce maximum est atteint. Les numéros au-delà du parc signalent des salles supplémentaires nécessaires : aucune réservation réelle ni choix de répartition de priorité en cas de pénurie. L’optimalité concerne uniquement des salles interchangeables et des horaires fixes ; ne combine pas des capacités d’accueil différentes, ne déplace pas de rendez-vous, ne vérifie pas les contraintes réglementaires, d’accessibilité ou de sécurité. Jusqu’à 5000 groupes, 10000 salles disponibles par groupe, sous limite globale du fichier.')
DESCRIPTIONS['EVENT-EXACT-ROOM-POOL']='Dimensionne les salles interchangeables nécessaires à un planning événementiel fixe en incluant préparation et remise en état. Propose une affectation sans chevauchement, le minimum exact, la pénurie de salles et l’heure du premier pic. Ne modifie aucune réservation.'

# Exact multi-supplier allocation within declared non-cumulative all-units
# price tiers, pack multiples, minimum, maximum, fixed fees and excess limit.
SUPPLIER_TIER_EXACT = """import re,bisect
from collections import defaultdict
requests={};suppliers=defaultdict(dict);tiers=defaultdict(dict)
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
fields={'request':('demand_units','max_excess_units','currency'),'supplier':('supplier_id','pack_units','min_units','max_units','fixed_fee_cents'),'tier':('supplier_id','threshold_units','unit_cents')}
for r in rows:
    kind,key=r['kind'],r['request_id'];required=fields.get(kind)
    if required is None or not identity.fullmatch(key) or any(not r[k] for k in required) or any(r[k] for k in r if k not in ('kind','request_id',*required)):raise ValueError('invalid record')
    if kind=='request':
        demand,excess=(integer(r[k]) for k in ('demand_units','max_excess_units'))
        if key in requests or len(requests)>=1024 or not 1<=demand<=500 or demand+excess>500 or not re.fullmatch(r'[A-Z]{3}',r['currency']):raise ValueError('request limit or identity')
        requests[key]=(demand,excess,r['currency'])
    elif kind=='supplier':
        supplier=r['supplier_id'];pack,minimum,maximum,fee=(integer(r[k]) for k in ('pack_units','min_units','max_units','fixed_fee_cents'))
        if not identity.fullmatch(supplier) or supplier in suppliers[key] or len(suppliers[key])>=12 or not 1<=pack<=500 or not 1<=minimum<=maximum<=500 or fee>10**9:raise ValueError('supplier limits')
        suppliers[key][supplier]=(pack,minimum,maximum,fee)
    else:
        supplier=r['supplier_id'];threshold,price=(integer(r[k]) for k in ('threshold_units','unit_cents'))
        group=tiers[(key,supplier)]
        if not identity.fullmatch(supplier) or not 1<=threshold<=500 or price>10**9 or threshold in group or len(group)>=12:raise ValueError('tier limits')
        group[threshold]=price
if any(key not in requests for key in suppliers) or any(supplier not in suppliers.get(key,{}) for key,supplier in tiers):raise ValueError('orphan supplier or tier')
budget=0
for key,(demand,excess,currency) in sorted(requests.items()):
    cap=demand+excess;vendor=sorted(suppliers.get(key,{}));options=[]
    for supplier in vendor:
        pack,minimum,maximum,fee=suppliers[key][supplier];table=tiers.get((key,supplier),{})
        if 1 not in table or any(v>maximum for v in table):raise ValueError('tiers require base at one and fit supplier maximum')
        levels=sorted(table);choices=[(0,0,0,0)]
        for q in range(((minimum+pack-1)//pack)*pack,min(maximum,cap)+1,pack):
            price=table[levels[bisect.bisect_right(levels,q)-1]]
            choices.append((q,price,fee,q*price+fee))
        options.append(choices)
    # Bound exact search by worst-case transitions, never silently approximate.
    budget+=(cap+1)*sum(len(c) for c in options)
    if budget>20000000:raise ValueError('work limit; split independent requests')
    # Quantity -> (cost, active suppliers, quantity tuple), exact lexicographic
    # state dominance is valid because future costs depend only on quantities.
    dp={0:(0,0,())}
    for choices in options:
        nxt={}
        for total,(cost,active,plan) in dp.items():
            for q,price,fee,paid in choices:
                n=total+q
                if n>cap:break
                candidate=(cost+paid,active+bool(q),plan+(q,))
                if n not in nxt or candidate<nxt[n]:nxt[n]=candidate
        dp=nxt
    feasible=[(cost,n-demand,active,plan,n) for n,(cost,active,plan) in dp.items() if n>=demand]
    if not feasible:
        out.append([key,'',demand,'','','','','','','',currency,'no_feasible_plan']);continue
    cost,over,active,plan,total=min(feasible)
    for supplier,q,choices in zip(vendor,plan,options):
        qty,price,fee,paid=next(c for c in choices if c[0]==q)
        out.append([key,supplier,demand,qty,price,fee,paid,'','','',currency,'selected' if q else 'not_selected'])
    out.append([key,'',demand,'','','','',total,over,cost,currency,'optimal_total'])"""
_SUPPLIER_HEADER='kind,request_id,supplier_id,demand_units,max_excess_units,currency,pack_units,min_units,max_units,fixed_fee_cents,threshold_units,unit_cents'
_SUPPLIER_OUTPUT='request_id,supplier_id,demand_units,order_units,unit_cents,fixed_fee_cents,supplier_cost_cents,total_units,excess_units,total_cost_cents,currency,status'
_SUPPLIER_EXAMPLE='request,R,,8,2,EUR,,,,,,\nsupplier,R,A,,,,2,2,10,10,,\nsupplier,R,B,,,,1,1,6,0,,\ntier,R,A,,,,,,,,1,100\ntier,R,A,,,,,,,,10,60\ntier,R,B,,,,,,,,1,75\n'
WORKFLOWS['PROCUREMENT-EXACT-SUPPLIER-TIERS']=(_SUPPLIER_HEADER,_SUPPLIER_OUTPUT,_SUPPLIER_EXAMPLE,[['R','A','8','10','60','10','610','','','','EUR','selected'],['R','B','8','0','0','0','0','','','','EUR','not_selected'],['R','','8','','','','','10','2','610','EUR','optimal_total']],SUPPLIER_TIER_EXACT)
GUIDES['PROCUREMENT-EXACT-SUPPLIER-TIERS']=('Allocation optimale des achats avec tarifs par quantité','Une demande indépendante request porte sur un seul article interchangeable, une quantité entière, un maximum de surplus autorisé et une devise ISO déclarée commune à toutes les offres. Chaque fournisseur supplier déclare conditionnement entier, minimum, maximum et frais fixes en centimes de cette même devise. Chaque tier indique le seuil entier inclusif (base obligatoire à 1) et le prix unitaire en centimes appliqué à TOUTES les unités de la commande, pas uniquement aux unités au-delà du seuil. Le calcul minimise le coût total exact, puis le surplus, puis le nombre de fournisseurs, avec départage stable par quantités dans l’ordre des identifiants. Les frais fixes ne sont dus que si une commande est proposée. Les fournisseurs doivent être prévalidés pour équivalence, délai, qualité et conditions ; saisir tous les coûts obligatoires, comparer hors taxes ou taxes comprises sur une base homogène. Ne passe aucune commande, ne convertit aucune devise ni taxe, ne gère pas les remises cumulées historiques, contrats multi-articles, ni colis indivisibles au-delà du conditionnement déclaré. Jusqu’à 500 unités par demande, 12 fournisseurs, 12 paliers chacun, 1024 demandes et 20 millions de transitions estimées maximum par fichier ; fractionner les demandes indépendantes si nécessaire. Si aucun plan respecte les limites, le résultat le signale sans proposition fictive.')
DESCRIPTIONS['PROCUREMENT-EXACT-SUPPLIER-TIERS']='Calcule la combinaison de fournisseurs minimisant le coût des achats pour un article avec conditionnements, quantités minimales et maximales, frais fixes et paliers de prix déclarés. Quantifie le surplus autorisé et les demandes impossibles, sans engager de commande.'

# Analytical peak rolling average from declared interval-energy observations.
# Piecewise-linear energy interpolation; extrema occur at window edges.
ENERGY_ROLLING_PEAK_EXACT = """import re,bisect
from collections import defaultdict
from fractions import Fraction
configs={};readings=defaultdict(list)
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
for r in rows:
    kind,key=r['kind'],r['meter_id']
    if not identity.fullmatch(key):raise ValueError('invalid meter identity')
    if kind=='config':
        if key in configs or len(configs)>=5000 or any(r[k] for k in ('start_min','end_min','energy_wh')):raise ValueError('invalid config')
        width,threshold=(integer(r[k]) for k in ('window_min','threshold_w'))
        if not 1<=width<=1440 or threshold>10**12:raise ValueError('invalid window or threshold')
        configs[key]=(width,threshold)
    elif kind=='reading':
        a,b,wh=(integer(r[k]) for k in ('start_min','end_min','energy_wh'))
        if not 0<=a<b<=5256000 or b-a>1440 or wh>10**9 or any(r[k] for k in ('window_min','threshold_w')):raise ValueError('invalid reading')
        readings[key].append((a,b,wh))
    else:raise ValueError('invalid record')
if any(key not in configs for key in readings):raise ValueError('reading without config')
for key,(width,threshold) in sorted(configs.items()):
    data=sorted(readings.get(key,[]));total=sum(e for a,b,e in data);covered=sum(b-a for a,b,e in data)
    if not data:
        out.append([key,width,threshold,0,0,'','','','','','missing_data']);continue
    for (_,b,_),(a,_,_) in zip(data,data[1:]):
        if a<b:raise ValueError('overlapping readings')
    if any(b!=a for (_,b,_),(a,_,_) in zip(data,data[1:])):
        out.append([key,width,threshold,total,covered,'','','','','','gap_review']);continue
    start,end=data[0][0],data[-1][1]
    if end-start<width:
        out.append([key,width,threshold,total,covered,'','','','','','insufficient_coverage']);continue
    edges=[a for a,b,e in data]+[end];prefix=[0]
    for a,b,e in data:prefix.append(prefix[-1]+e)
    def energy(t):
        if t==end:return Fraction(prefix[-1])
        i=bisect.bisect_right(edges,t)-1
        a,b,e=data[i]
        return prefix[i]+Fraction(e*(t-a),b-a)
    candidates=sorted({t for edge in edges for t in (edge,edge-width) if start<=t<=end-width})
    best=None;at=start
    for t in candidates:
        value=(energy(t+width)-energy(t))*60/width
        if best is None or value>best:best=value;at=t
    label='above_threshold' if best>threshold else 'at_threshold' if best==threshold else 'below_threshold'
    out.append([key,width,threshold,total,covered,at,at+width,best.numerator,best.denominator,best.numerator//best.denominator,label])"""
_ENERGY_HEADER='kind,meter_id,start_min,end_min,energy_wh,window_min,threshold_w'
_ENERGY_OUTPUT='meter_id,window_min,threshold_w,observed_energy_wh,observed_minutes,peak_start_min,peak_end_min,peak_w_num,peak_w_den,peak_w_floor,status'
_ENERGY_EXAMPLE='config,M,,,,15,2000\nreading,M,0,10,100,,\nreading,M,10,20,500,,\nreading,M,20,30,100,,\n'
WORKFLOWS['ENERGY-EXACT-ROLLING-PEAK']=(_ENERGY_HEADER,_ENERGY_OUTPUT,_ENERGY_EXAMPLE,[['M','15','2000','700','30','5','20','2200','1','2200','above_threshold']],ENERGY_ROLLING_PEAK_EXACT)
GUIDES['ENERGY-EXACT-ROLLING-PEAK']=('Analyse exacte des pics de puissance moyenne glissante','Déclarer un config par compteur ou série indépendante avec fenêtre en minutes entières (1 à 1440) et seuil indicatif en watts. Déclarer les readings d’énergie active consommée en wattheures entiers sur des périodes contiguës, non superposées, bornées en minutes sur un repère commun (0 à 5 256 000), chaque période d’au plus 1440 minutes. Le modèle suppose un débit énergétique constant À L’INTÉRIEUR de chaque intervalle mesuré : ce calcul exact sur le modèle interpolé n’est PAS une mesure de la puissance instantanée réelle ni un compteur de facturation. La somme observée et durée couverte sont conservées ; une lacune, absence ou durée insuffisante ne produit aucun pic. Le maximum de moyenne glissante est donné sous forme de fraction exacte en watts, entier inférieur pour lecture et première fenêtre du pic, comparaison au seuil sur la fraction exacte. Pas de calcul de facture, pilotage électrique, dimensionnement de protection, contrôle de matériel, traitement de puissance réactive ou recommandation de raccordement. Aucun accès au compteur. Jusqu’à 5000 séries, sous limite globale du fichier. Vérifier la résolution et les unités des mesures avant interprétation.')
DESCRIPTIONS['ENERGY-EXACT-ROLLING-PEAK']='Repère les pics de puissance moyenne sur des relevés d’énergie, à fenêtre glissante et résolution déclarées. Localise le premier pic, compare un seuil et signale les lacunes de données. Le résultat suppose une consommation constante dans chaque intervalle ; aucune mesure instantanée ni commande électrique.'

# Exact three-sigma count boundaries for a pooled-reference variable-n p chart.
# Baseline and monitoring samples remain separate. No release decision.
PCHART_EXACT = """import re,math
from collections import defaultdict
groups=defaultdict(lambda:{'baseline':[],'monitor':[]});seen=set()
identity=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
for r in rows:
    kind,key,sample=r['kind'],r['process_id'],r['sample_id']
    if kind not in ('baseline','monitor') or not identity.fullmatch(key) or not identity.fullmatch(sample) or (key,sample) in seen:raise ValueError('invalid or duplicate sample')
    n,d=(integer(r[k]) for k in ('units','nonconforming_units'))
    if not 1<=n<=10**9 or d>n:raise ValueError('invalid counts')
    seen.add((key,sample));groups[key][kind].append((sample,n,d))
def limits(n,D,N):
    # Strictly outside three sigma. Integer square root avoids approximation
    # and preserves exact equality inside the limits.
    root=math.isqrt(9*n*D*(N-D))
    return (n*D-root-1)//N,(n*D+root)//N+1
for key,g in sorted(groups.items()):
    base=g['baseline'];N=sum(x[1] for x in base);D=sum(x[2] for x in base);size=len(base)
    if size<20:state='baseline_insufficient'
    elif D==0 or D==N:state='baseline_degenerate'
    elif any(n*D<5*N or n*(N-D)<5*N for _,n,d in base):state='baseline_small_expected'
    elif any(d<=limits(n,D,N)[0] or d>=limits(n,D,N)[1] for _,n,d in base):state='baseline_review'
    else:state='baseline_no_single_point_signal'
    for sample,n,d in sorted(g['monitor']):
        low=high=znum=zden=''
        if state!='baseline_no_single_point_signal':label=state
        elif n*D<5*N or n*(N-D)<5*N:label='monitor_small_expected'
        else:
            lo,hi=limits(n,D,N)
            low=lo if lo>=0 else '';high=hi if hi<=n else ''
            raw=(d*N-n*D)**2;den=n*D*(N-D);div=math.gcd(raw,den)
            znum=raw//div;zden=den//div
            label='below_lower' if d<=lo else 'above_upper' if d>=hi else 'no_single_point_signal'
        out.append([key,sample,n,d,size,N,D,low,high,znum,zden,label])
    if not g['monitor']:out.append([key,'','','',size,N,D,'','','','',state])"""
_PCHART_HEADER='kind,process_id,sample_id,units,nonconforming_units'
_PCHART_OUTPUT='process_id,sample_id,units,nonconforming_units,baseline_samples,baseline_units,baseline_nonconforming,max_low_signal_count,min_high_signal_count,z_squared_num,z_squared_den,status'
_PCHART_EXAMPLE=''.join(f'baseline,P,B{i:02d},100,10\n' for i in range(20))+'monitor,P,M1,100,20\nmonitor,P,M2,100,1\nmonitor,P,M3,100,0\n'
WORKFLOWS['QUALITY-EXACT-PCHART-REVIEW']=(_PCHART_HEADER,_PCHART_OUTPUT,_PCHART_EXAMPLE,[['P','M1','100','20','20','2000','200','0','20','100','9','above_upper'],['P','M2','100','1','20','2000','200','0','20','9','1','no_single_point_signal'],['P','M3','100','0','20','2000','200','0','20','100','9','below_lower']],PCHART_EXACT)
GUIDES['QUALITY-EXACT-PCHART-REVIEW']=('Contrôle statistique des proportions non conformes à effectif variable','Déclarer un groupe par procédé homogène et échantillons indépendants : baseline pour historique de référence et monitor pour les échantillons ultérieurs, avec identifiants distincts, effectif total et nombre d’unités non conformes (une unité comptée une seule fois). Baseline d’au moins 20 échantillons, taux ni nul ni unitaire, et effectifs attendus d’au moins cinq unités conformes et cinq non conformes, règle prudente retenue pour le modèle normal. Si un point historique dépasse déjà trois écarts-types, la référence est à revoir et les points nouveaux ne sont pas interprétés. Le seuil entier inférieur et supérieur correspond au dernier ou premier nombre d’unités STRICTEMENT hors de la limite à trois écarts-types, calculé sans arrondi ; valeur vide si aucun compte de 0 à n ne peut dépasser ce côté. z² est une fraction exacte ; un point exactement sur la limite ne déclenche pas de signal. Ce diagnostic ne teste pas toutes les causes de non-stationnarité, autocorrélations, dérives ou sous/surdispersion. L’absence de signal ne prouve ni maîtrise du procédé ni conformité contractuelle ou réglementaire. Ne valide aucun lot, ne décide d’aucun contrôle de sécurité, ne remplace aucun contrôle qualité. Aucun système externe modifié.')
DESCRIPTIONS['QUALITY-EXACT-PCHART-REVIEW']='Analyse les changements de proportion d’unités non conformes sur des échantillons de tailles variables, avec une référence séparée, limites entières exactes et signalement des effectifs insuffisants. Repère les écarts à examiner sans approuver ni refuser un lot.'

# Exact multi-recipe purchasing demand, with declared usable yields.
MENU_INGREDIENT_EXACT = """import re,math
from fractions import Fraction
from collections import defaultdict
ident=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
recipes={};lines={};stock={};units={};used=set()
def check_id(v):
    if not ident.fullmatch(v):raise ValueError('invalid identifier')
def num(v,low=0,high=10**9):
    if not re.fullmatch(r'[0-9]{1,10}',v):raise ValueError('invalid integer')
    n=integer(v)
    if not low<=n<=high:raise ValueError('integer outside bound')
    return n
for r in rows:
    kind,p,recipe,item,unit=(r[k] for k in ('kind','plan','recipe','ingredient','unit'));check_id(p)
    if kind=='recipe':
        check_id(recipe)
        if any(r[k] for k in ('ingredient','unit','net_qty','yield_bp','stock_qty','pack_qty','price_cents')) or (p,recipe) in recipes:raise ValueError('invalid or duplicate recipe')
        recipes[p,recipe]=(num(r['base_servings'],1),num(r['target_servings']))
    elif kind in ('ingredient','supply'):
        check_id(item)
        if unit not in ('g','ml','unit'):raise ValueError('explicit compatible unit required')
        key=(p,item)
        if units.setdefault(key,unit)!=unit:raise ValueError('incompatible ingredient unit')
        if kind=='ingredient':
            check_id(recipe)
            if any(r[k] for k in ('base_servings','target_servings','stock_qty','pack_qty','price_cents')) or (p,recipe,item) in lines:raise ValueError('invalid or duplicate ingredient')
            lines[p,recipe,item]=(num(r['net_qty'],1),num(r['yield_bp'],1,10000));used.add((p,recipe))
        else:
            if any(r[k] for k in ('recipe','base_servings','target_servings','net_qty','yield_bp')) or key in stock:raise ValueError('invalid or duplicate supply')
            stock[key]=(num(r['stock_qty']),num(r['pack_qty'],1),num(r['price_cents']))
    else:raise ValueError('invalid row kind')
if used!=set(recipes):raise ValueError('missing recipe or recipe lines')
net=defaultdict(Fraction);gross=defaultdict(Fraction);count=defaultdict(int)
for (p,recipe,item),(qty,yield_bp) in lines.items():
    base,target=recipes[p,recipe];key=p,item
    count[key]+=1
    if count[key]>64:raise ValueError('ingredient exceeds 64 recipe lines')
    demand=Fraction(qty*target,base);net[key]+=demand;gross[key]+=demand*10000/yield_bp
for key in sorted(net):
    p,item=key;n,g=net[key],gross[key]
    if key not in stock:extra=['','','','','','','missing_supply']
    else:
        have,pack,cents=stock[key];needed=max(Fraction(0),g-have);packs=math.ceil(needed/pack);surplus=have+packs*pack-g
        extra=[have,packs,packs*pack,packs*cents,surplus.numerator,surplus.denominator,'purchase_required' if packs else 'stock_sufficient']
    out.append([p,item,units[key],count[key],n.numerator,n.denominator,g.numerator,g.denominator,*extra])"""
_MENU_HEADER='kind,plan,recipe,ingredient,unit,base_servings,target_servings,net_qty,yield_bp,stock_qty,pack_qty,price_cents'
_MENU_OUTPUT='plan,ingredient,unit,recipe_lines,net_num,net_den,gross_num,gross_den,stock_qty,packs,ordered_qty,cost_cents,surplus_num,surplus_den,status'
_MENU_EXAMPLE='recipe,P,R1,,,10,15,,,,,\nrecipe,P,R2,,,4,2,,,,,\ningredient,P,R1,I,g,,,300,7500,,,\ningredient,P,R2,I,g,,,200,10000,,,\nsupply,P,,I,g,,,,,100,250,300\n'
WORKFLOWS['CATERING-EXACT-MENU-PURCHASE']=(_MENU_HEADER,_MENU_OUTPUT,_MENU_EXAMPLE,[['P','I','g','2','550','1','700','1','100','3','750','900','150','1','purchase_required']],MENU_INGREDIENT_EXACT)
GUIDES['CATERING-EXACT-MENU-PURCHASE']=('Plan exact des achats d’ingrédients pour plusieurs recettes','Déclarer un plan indépendant par service ou période, recette avec rendement de référence en portions et nombre prévu ; chaque ligne ingrédient indique une quantité NETTE pour le rendement de référence et le rendement utilisable déclaré en points de base (1 à 10000). Un même ingrédient utilise exclusivement g, ml ou unit, sans conversion implicite. Les besoins bruts sont additionnés sous forme de fractions exactes AVANT tout arrondi. Stock réellement utilisable, conditionnement et prix par conditionnement en centimes sont déclarés dans supply ; le logiciel calcule le plus petit nombre entier de conditionnements complémentaires, coût estimé et surplus exact. Ligne supply manquante signalée sans inventer un stock. Maximum 64 recettes contributrices par ingrédient ; les montants sont des estimations sur le même prix et la même devise. N’ajuste pas les assaisonnements, ne garantit pas la qualité d’une recette, ne vérifie ni allergènes, péremption, hygiène, nutrition, température ou sécurité alimentaire et ne réalise aucune commande. Le professionnel valide les recettes, rendements, stocks et achats.')
DESCRIPTIONS['CATERING-EXACT-MENU-PURCHASE']='Consolide les besoins d’ingrédients de plusieurs recettes, ajuste les rendements déclarés, déduit le stock utilisable et calcule les conditionnements à prévoir sans arrondis intermédiaires. Indique les coûts estimés et les données manquantes, sans effectuer de commande.'

# Stationary M/M/n planning for a single interchangeable-agent queue.
# Erlang B recurrence avoids factorial overflow; conversion to C is stable
# with the explicit occupancy ceiling. This is a forecast, not an SLA promise.
CONTACT_QUEUE_STAFF = """import math,re
seen=set()
ident=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
for r in sorted(rows,key=lambda x:x['interval_id']):
    key=r['interval_id']
    if not ident.fullmatch(key) or key in seen:raise ValueError('invalid or duplicate interval')
    seen.add(key)
    calls,duration,handle,seconds,target,occ,shrink,cap=(integer(r[k]) for k in ('forecast_calls','interval_seconds','handle_seconds','answer_target_seconds','service_target_bp','max_occupancy_bp','shrinkage_bp','max_online_agents'))
    if not (0<=calls<=100000 and 300<=duration<=86400 and 1<=handle<=3600 and 0<=seconds<=3600 and 1<=target<=9999 and 1<=occ<=9900 and 0<=shrink<=9500 and 1<=cap<=500):raise ValueError('invalid planning bounds')
    load_num=calls*handle
    load=load_num/duration
    if not calls:
        out.append([key,0,0,0,0,10000,0,0,'no_forecast_calls'])
        continue
    min_online=(load_num*10000+duration*occ-1)//(duration*occ)
    chosen=None;state='cap_insufficient';b=1.0
    for n in range(1,cap+1):
        b=load*b/(n+load*b)
        if n<min_online:continue
        rho=load/n
        wait=b/(1-rho+rho*b)
        service=1-wait*math.exp(-(n-load)*seconds/handle)
        delta=service-target/10000
        # Do not silently decide a minimal staffing count near a numerical
        # boundary. A professional can review the model target if this occurs.
        if abs(delta)<=1e-10:
            state='boundary_review'
            break
        if delta>0:
            chosen=(n,(n*10000+9999-shrink)//(10000-shrink),round(wait*10000),round(service*10000),round(rho*10000),round(wait*handle/(n-load)*1000))
            state='modeled_target_met'
            break
    out.append([key,(load_num*1000+duration//2)//duration,*(chosen if chosen else ('','','','','','')),state])"""
_QUEUE_STAFF_HEADER='interval_id,forecast_calls,interval_seconds,handle_seconds,answer_target_seconds,service_target_bp,max_occupancy_bp,shrinkage_bp,max_online_agents'
_QUEUE_STAFF_OUTPUT='interval_id,load_millierlangs,minimum_online_agents,scheduled_agents_with_shrinkage,wait_probability_bp,modeled_service_bp,occupancy_bp,mean_queue_wait_ms,status'
_QUEUE_STAFF_EXAMPLE='A,10,600,60,0,6000,9000,2000,10\nB,1,600,300,0,5000,9000,0,10\nC,100,600,60,20,8000,9000,0,5\nD,0,600,60,20,8000,9000,0,5\n'
WORKFLOWS['CONTACT-CENTER-QUEUE-STAFFING']=(_QUEUE_STAFF_HEADER,_QUEUE_STAFF_OUTPUT,_QUEUE_STAFF_EXAMPLE,[['A','1000','2','3','3333','6667','5000','20000','modeled_target_met'],['B','500','','','','','','','boundary_review'],['C','10000','','','','','','','cap_insufficient'],['D','0','0','0','0','10000','0','0','no_forecast_calls']],CONTACT_QUEUE_STAFF)
GUIDES['CONTACT-CENTER-QUEUE-STAFFING']=('Dimensionnement indicatif d’une file d’appels homogène','Déclarer un intervalle indépendant, nombre d’appels prévu, durée de l’intervalle et traitement moyen en secondes, objectif d’attente en secondes, pourcentage de service cible et plafond d’occupation en points de base, indisponibilité prévisionnelle et plafond d’agents en ligne. Modèle stationnaire M/M/n (arrivées de Poisson, durées exponentielles indépendantes, une file FIFO, agents interchangeables, aucun abandon ni rappel, pas de report entre intervalles). Calcule le plus petit effectif en ligne du modèle jusqu’à 500 agents, puis l’effectif planifié après indisponibilité, sans arrondir les critères de capacité. Probabilités et attente affichées arrondies ; la décision utilise les valeurs non arrondies. Au voisinage numérique du seuil, résultat à examiner, aucun effectif prétendument minimal. Si le plafond est insuffisant, aucun chiffre de personnel inventé. Zéro appel prévu donne zéro besoin modélisé et ne signifie pas que tout service réel peut fermer. Ne décide ni horaires, ni embauche, ni obligations de service, ni traitement d’urgence. Utiliser uniquement des données agrégées anonymes et valider les hypothèses avec les mesures réelles ; aucun contact client ni modification de planning.')
DESCRIPTIONS['CONTACT-CENTER-QUEUE-STAFFING']='Estime les agents nécessaires pour une file d’appels homogène à partir des volumes, durées de traitement, cibles d’attente et indisponibilités. Donne un effectif modélisé et signale les limites et seuils incertains, sans établir de planning.'


# Offline fleet energy allocation; no equipment connection or control.
FLEET_CHARGE_PLAN = """import re,heapq
from collections import defaultdict
ident=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
plans=defaultdict(lambda:{'slot':{},'vehicle':{}})
for r in rows:
    kind,p,key=(r[k] for k in ('kind','plan','item'))
    if kind not in ('slot','vehicle') or not ident.fullmatch(p) or not ident.fullmatch(key):raise ValueError('invalid identifier or row kind')
    g=plans[p][kind]
    if key in g:raise ValueError('duplicate item')
    if kind=='slot':
        if any(r[k] for k in ('arrival_index','departure_index','need_wh','vehicle_max_wh')):raise ValueError('unexpected vehicle data')
        index,capacity=(integer(r[k]) for k in ('slot_index','site_max_wh'))
        raw=r['price_millieur_per_kwh'];tag=r['tariff_kind']
        if not re.fullmatch(r'[0-9]{1,6}',raw) or tag not in ('charge','credit'):raise ValueError('invalid tariff direction or magnitude')
        price=int(raw)*(-1 if tag=='credit' else 1)
        if not (0<=index<48 and 0<=capacity<=1000000 and -100000<=price<=100000):raise ValueError('slot bounds exceeded')
        g[key]=(index,capacity,price)
    else:
        if any(r[k] for k in ('slot_index','site_max_wh','tariff_kind','price_millieur_per_kwh')):raise ValueError('unexpected slot data')
        start,end,need,limit=(integer(r[k]) for k in ('arrival_index','departure_index','need_wh','vehicle_max_wh'))
        if not (0<=start<end<=48 and 0<=need<=1000000 and 1<=limit<=1000000):raise ValueError('vehicle bounds exceeded')
        g[key]=(start,end,need,limit)
    if len(g)>(48 if kind=='slot' else 24):raise ValueError('plan exceeds dimension bound')
if len(plans)>1000:raise ValueError('batch exceeds 1000 plans')
work_budget=0
for plan,g in sorted(plans.items()):
    slots=sorted(g['slot'].items(),key=lambda x:x[1][0]);vehicles=sorted(g['vehicle'].items())
    if not slots or not vehicles or [v[0] for _,v in slots]!=list(range(len(slots))):raise ValueError('slot horizon must be contiguous and complete')
    if any(v[1]>len(slots) for _,v in vehicles):raise ValueError('vehicle outside horizon')
    nv,ns=len(vehicles),len(slots);sink=1+nv+ns;n=sink+1;net=[[] for _ in range(n)];refs=[]
    def edge(a,b,cap,cost):
        forward=[b,len(net[b]),cap,cost];back=[a,len(net[a]),0,-cost]
        net[a].append(forward);net[b].append(back);return forward
    floor=min(0,min(s[2] for _,s in slots))
    for i,(name,(start,end,need,limit)) in enumerate(vehicles):
        edge(0,1+i,need,0)
        for j in range(start,end):
            slot,(index,capacity,price)=slots[j];cap=min(need,limit,capacity)
            if cap:
                e=edge(1+i,1+nv+j,cap,price-floor);refs.append((i,j,cap,e))
    for j,(_,(_,cap,_)) in enumerate(slots):edge(1+nv+j,sink,cap,0)
    demand=sum(v[2] for _,v in vehicles);sent=0;pot=[0]*n;steps=0;edge_bound=sum(map(len,net))
    while sent<demand:
        work_budget+=edge_bound
        if work_budget>8000000:raise ValueError('batch optimization budget exceeded; split input into smaller plans')
        dist=[None]*n;dist[0]=0;prev=[None]*n;heap=[(0,0)]
        while heap:
            d,a=heapq.heappop(heap)
            if dist[a]!=d:continue
            for k,e in enumerate(net[a]):
                b,_,cap,cost=e
                if cap<=0:continue
                nd=d+cost+pot[a]-pot[b]
                if dist[b] is None or nd<dist[b]:dist[b]=nd;prev[b]=(a,k);heapq.heappush(heap,(nd,b))
        if dist[sink] is None:break
        steps+=1
        if steps>4096:raise ValueError('optimization budget exceeded; split plan')
        for a,d in enumerate(dist):
            if d is not None:pot[a]+=d
        cap=demand-sent;a=sink
        while a:
            b,k=prev[a];cap=min(cap,net[b][k][2]);a=b
        a=sink
        while a:
            b,k=prev[a];e=net[b][k];e[2]-=cap;net[a][e[1]][2]+=cap;a=b
        sent+=cap
    used=[0]*nv;costs=[0]*nv;slot_used=[0]*ns;slot_cost=[0]*ns;total_cost=0
    for i,j,cap,e in refs:
        amount=cap-e[2]
        if amount:
            cost=amount*slots[j][1][2];used[i]+=amount;costs[i]+=cost;slot_used[j]+=amount;slot_cost[j]+=cost;total_cost+=cost
            out.append([plan,'allocation',vehicles[i][0],slots[j][0],amount,'','',cost,'allocated'])
    for i,(name,(_,_,need,_)) in enumerate(vehicles):out.append([plan,'vehicle',name,'',used[i],need,need-used[i],costs[i],'need_met' if used[i]==need else 'need_unmet'])
    for j,(name,(_,capacity,_)) in enumerate(slots):out.append([plan,'slot','',name,slot_used[j],capacity,capacity-slot_used[j],slot_cost[j],'capacity_ok'])
    out.append([plan,'plan','','',sent,demand,demand-sent,total_cost,'all_needs_met' if sent==demand else 'insufficient_capacity'])"""
_FLEET_HEADER='kind,plan,item,slot_index,site_max_wh,tariff_kind,price_millieur_per_kwh,arrival_index,departure_index,need_wh,vehicle_max_wh'
_FLEET_OUTPUT='plan,kind,vehicle,slot,allocated_wh,required_or_capacity_wh,remaining_wh,cost_microeur,status'
_FLEET_EXAMPLE='slot,P,S0,0,3,charge,200,,,,\nslot,P,S1,1,3,charge,100,,,,\nvehicle,P,A,,,,,0,2,3,3\nvehicle,P,B,,,,,1,2,2,2\n'
WORKFLOWS['FLEET-EXACT-ENERGY-ALLOCATION']=(_FLEET_HEADER,_FLEET_OUTPUT,_FLEET_EXAMPLE,[['P', 'allocation', 'A', 'S0', '2', '', '', '400', 'allocated'], ['P', 'allocation', 'A', 'S1', '1', '', '', '100', 'allocated'], ['P', 'allocation', 'B', 'S1', '2', '', '', '200', 'allocated'], ['P', 'vehicle', 'A', '', '3', '3', '0', '500', 'need_met'], ['P', 'vehicle', 'B', '', '2', '2', '0', '200', 'need_met'], ['P', 'slot', '', 'S0', '2', '3', '1', '400', 'capacity_ok'], ['P', 'slot', '', 'S1', '3', '3', '0', '300', 'capacity_ok'], ['P', 'plan', '', '', '5', '5', '0', '700', 'all_needs_met']],FLEET_CHARGE_PLAN)
GUIDES['FLEET-EXACT-ENERGY-ALLOCATION']=("Planification indicative de l’énergie d’une flotte sur créneaux","Fournir un plan indépendant par dépôt et période, créneaux consécutifs de durée uniforme avec capacité totale d’énergie utilisable déclarée en Wh et tarif par charge (coût) ou credit (rémunération), montant positif ou nul en milli-euro/kWh ; chaque véhicule indique sa première disponibilité, départ exclusif, énergie totale demandée côté compteur et plafond Wh par créneau. Le logiciel maximise l’énergie affectée aux besoins, puis minimise le coût énergétique parmi ces affectations ; coût exact en micro-euros (Wh × milli-euro/kWh), tarifs négatifs représentés par credit et montant non négatif, sans préfixe de formule. En cas d’énergie insuffisante, présente les besoins non couverts, sans prétendre que les véhicules sont prêts. Un même véhicule est déjà supposé disposer d’un point de recharge compatible pendant toute sa fenêtre. Ne modélise ni rendement, ni état de batterie, ni courbe de charge, ni matériel partagé, ni coûts fixes, ni puissance instantanée, ni obligations opérationnelles ; ne pilote aucune borne, aucun véhicule, aucun réseau électrique. Les limites d’énergie compatibles et déjà validées sont fournies par le professionnel ; utiliser le résultat uniquement pour comparer des scénarios, pas comme consigne électrique. Limites 24 véhicules, 48 créneaux, 1000 plans, budget calcul borné ; scinder les lots si le budget est dépassé. Aucun identifiant personnel ou accès externe nécessaire.")
DESCRIPTIONS['FLEET-EXACT-ENERGY-ALLOCATION']="Compare les créneaux de recharge d’une flotte avec besoins, disponibilités, capacités d’énergie et tarifs déclarés. Calcule une allocation indicativement optimale selon ces données et signale les besoins non couverts, sans commander les équipements."


# Intermittent-demand diagnostic with exact rational state and chronological backtest.
SPARSE_DEMAND = """import re
from collections import defaultdict
from fractions import Fraction
ident=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
series=defaultdict(dict)
for r in rows:
    key=r['item'];period=integer(r['period']);demand=integer(r['demand_units'])
    if not ident.fullmatch(key) or not 1<=period<=730 or not 0<=demand<=1000000000 or period in series[key]:raise ValueError('invalid or duplicate item period')
    series[key][period]=demand

def milli_round(value):return (2*value.numerator+value.denominator)//(2*value.denominator)
for key,data in sorted(series.items()):
    n=len(data)
    if sorted(data)!=list(range(1,n+1)):raise ValueError('periods must be contiguous starting at one; missing periods cannot be treated as zero')
    k=max(8,(n+3)//4);train=n-k;total=0;z=q=prob=Fraction(0);last=0;count=0
    errors=[0]*3;bias=[0]*3;holdout_total=0;train_events=sum(data[i]>0 for i in range(1,max(0,train)+1));eligible=n>=24 and train_events>=2
    for t in range(1,n+1):
        x=data[t]
        if eligible and t>train:
            predicted=[milli_round(Fraction(total*1000,t-1)),milli_round(900*z/q) if q else 0,milli_round(1000*z*prob)]
            for i,f in enumerate(predicted):delta=f-x*1000;errors[i]+=abs(delta);bias[i]+=delta
            holdout_total+=x
        total+=x
        if last:
            prob=(4*prob+int(x>0))/5
            if x:
                z=(4*z+x)/5;q=(4*q+t-last)/5
        elif x:
            z=Fraction(x);q=Fraction(t);prob=Fraction(1,t)
        if x:last=t;count+=1
    forecasts=[milli_round(Fraction(total*1000,n)),milli_round(900*z/q) if q else 0,milli_round(1000*z*prob)]
    if not eligible:
        out.append([key,n,count,n-last,'','','',*forecasts,'','','','','','','','','insufficient_training_history']);continue
    if not holdout_total:
        out.append([key,n,count,n-last,train,k,holdout_total,*forecasts,*errors,*bias,'','','zero_only_holdout']);continue
    chosen=min(range(3),key=lambda i:(errors[i],abs(bias[i]),i));tie=sum((errors[i],abs(bias[i]))==(errors[chosen],abs(bias[chosen])) for i in range(3))>1
    out.append([key,n,count,n-last,train,k,holdout_total,*forecasts,*errors,*bias,('expanding_mean','croston_sba','tsb')[chosen],forecasts[chosen],'backtest_tie' if tie else 'backtest_compared'])"""
_SPARSE_HEADER='item,period,demand_units'
_SPARSE_OUTPUT='item,periods,positive_periods,consecutive_zero_periods,training_periods,holdout_periods,holdout_actual_units,mean_forecast_milliunits,sba_forecast_milliunits,tsb_forecast_milliunits,mean_absolute_error_sum_milliunits,sba_absolute_error_sum_milliunits,tsb_absolute_error_sum_milliunits,mean_bias_sum_milliunits,sba_bias_sum_milliunits,tsb_bias_sum_milliunits,selected_model,selected_forecast_milliunits,status'
_SPARSE_EXAMPLE='A,1,0\nA,2,0\nA,3,0\nA,4,5\nA,5,0\nA,6,0\nA,7,0\nA,8,5\nA,9,0\nA,10,0\nA,11,0\nA,12,5\nA,13,0\nA,14,0\nA,15,0\nA,16,5\nA,17,0\nA,18,0\nA,19,0\nA,20,5\nA,21,0\nA,22,0\nA,23,0\nA,24,5\nB,1,0\nB,2,0\nB,3,0\nB,4,0\nB,5,0\nB,6,0\nB,7,0\nB,8,0\nB,9,0\nB,10,0\nB,11,0\nB,12,0\nB,13,0\nB,14,0\nB,15,0\nB,16,0\nB,17,0\nB,18,0\nB,19,0\nB,20,0\nB,21,0\nB,22,0\nB,23,0\nB,24,0\nC,1,3\nC,2,0\nC,3,3\nC,4,0\nC,5,0\nC,6,0\nC,7,0\nC,8,0\nC,9,0\nC,10,0\nC,11,0\nC,12,0\nC,13,0\nC,14,0\nC,15,0\nC,16,0\nC,17,0\nC,18,0\nC,19,0\nC,20,0\nC,21,0\nC,22,0\nC,23,0\nC,24,0\nC,25,0\nC,26,0\nC,27,0\nC,28,0\n'
WORKFLOWS['SUPPLY-INTERMITTENT-DEMAND-BACKTEST']=(_SPARSE_HEADER,_SPARSE_OUTPUT,_SPARSE_EXAMPLE,[['A', '24', '6', '0', '16', '8', '10', '1250', '1125', '1689', '14973', '14500', '16447', '-747', '-1000', '-127', 'croston_sba', '1125', 'backtest_compared'], ['B', '24', '0', '24', '', '', '', '0', '0', '0', '', '', '', '', '', '', '', '', 'insufficient_training_history'], ['C', '28', '2', '25', '20', '8', '0', '214', '2250', '10', '2063', '18000', '236', '2063', '18000', '236', '', '', 'zero_only_holdout']],SPARSE_DEMAND)
GUIDES['SUPPLY-INTERMITTENT-DEMAND-BACKTEST']=("Comparaison de modèles pour demandes intermittentes","Fournir un identifiant article et une série complète de périodes égales numérotées à partir de 1, jusqu’à 730, avec quantité observée entière non négative ; un vrai zéro doit être déclaré et une période manquante est refusée. Ne pas traiter absence de données, rupture de stock ou demande censurée comme zéro. Trois prévisions à un pas : moyenne cumulative, approximation Croston-SBA avec lissages de 0,2 et facteur 0,9, TSB avec lissages taille/probabilité de 0,2. Initialisation au premier événement positif : taille observée, intervalle égal au numéro de période, probabilité inverse ; avant la première demande, zéro. TSB actualise la probabilité à chaque nouvelle période ; SBA n’actualise taille et intervalle que lors d’une demande positive. États rationnels exacts, prévisions positives arrondies au millième d’unité, demi vers le haut. Sur au moins 24 périodes et deux événements en apprentissage, réserver le dernier quart (au moins huit) pour tester les prévisions chronologiques, sans aucune observation future. Les prédictions sont actualisées après chaque observation ; erreurs absolues cumulées et biais signés (prévu moins observé) au millième d’unité, somme réelle de validation et prévisions suivantes pour chaque modèle. Choix indicatif par somme absolue minimale puis magnitude du biais, égalité départagée dans l’ordre moyenne, SBA, TSB et signalée. Si apprentissage insuffisant ou validation entièrement à zéro, aucun modèle sélectionné. Ne fournit ni intervalle de confiance, ni saisonnalité/causalité, ni seuil de sécurité, ni quantité de commande, ni garantie de demande future ou de disponibilité. Les paramètres fixes sont une comparaison de modèles définie, pas un modèle automatiquement calibré sur les données du client. Contrôler les ruptures, la variabilité et l’utilité des résultats selon les coûts de manque et de surplus. Aucune action sur le stock.")
DESCRIPTIONS['SUPPLY-INTERMITTENT-DEMAND-BACKTEST']="Compare trois modèles de prévision pour articles à demande irrégulière sur des périodes historiques complètes, avec test chronologique sans données futures, erreurs et biais mesurés. Signale les données insuffisantes plutôt que recommander un achat."


# Nonparametric observed reliability under right censoring; no operational safety decisions.
KM_RELIABILITY = """import re,math
from fractions import Fraction
from collections import defaultdict
ident=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
groups=defaultdict(dict);horizon=None
for r in rows:
    g,u,e=(r[k] for k in ('cohort','unit_id','event'))
    t,limit=(integer(r[k]) for k in ('observed_hours','horizon_hours'))
    if not ident.fullmatch(g) or not ident.fullmatch(u) or e not in ('failure','right_censored') or not 0<=t<=1000000000 or not 1<=limit<=1000000000 or u in groups[g]:raise ValueError('invalid or duplicate observation')
    if horizon is None:horizon=limit
    if horizon!=limit:raise ValueError('use one common horizon in the entire file')
    groups[g][u]=(t,e)
    if len(groups[g])>5000:raise ValueError('cohort exceeds 5000 observations; review sampling design')

def rounded(f,scale):
    x=f*scale;return (2*x.numerator+x.denominator)//(2*x.denominator)
def se_ppm(survival,greenwood,failures):
    if not failures or not 0<survival<1:return ''
    v=survival*survival*greenwood*1000000000000
    k=math.isqrt(v.numerator//v.denominator)
    return k+int(4*v.numerator>=v.denominator*(2*k+1)**2)
for g,units in sorted(groups.items()):
    times=defaultdict(lambda:[0,0]);n=len(units);risk=n
    for t,event in units.values():times[t][0 if event=='failure' else 1]+=1
    S=Fraction(1);G=Fraction(0);area=Fraction(0);previous=0;total_f=total_c=0;quantiles=['','',''];hs=None;hg=None;hf=0
    for t,(fail,cens) in sorted(times.items()):
        if previous<horizon:area+=S*(min(t,horizon)-previous)
        if t>horizon and hs is None:hs=S;hg=G;hf=total_f
        total_f+=fail;total_c+=cens
        if fail:
            if fail<risk:G+=Fraction(fail,risk*(risk-fail))
            S*=Fraction(risk-fail,risk)
            for i,threshold in enumerate((Fraction(3,4),Fraction(1,2),Fraction(1,4))):
                if quantiles[i]=='' and S<=threshold:quantiles[i]=t
        out.append([g,'curve',t,n,risk,fail,cens,rounded(S,1000000),se_ppm(S,G,total_f),'','','','','failure_observed' if fail else 'right_censor_only'])
        risk-=fail+cens;previous=t
    if horizon>previous:
        hvalues=['','',''];state='horizon_beyond_followup'
    else:
        if hs is None:hs=S;hg=G;hf=total_f
        hvalues=[rounded(hs,1000000),se_ppm(hs,hg,hf),rounded(area,1000)]
        state='no_observed_failures' if not total_f else 'median_not_reached' if quantiles[1]=='' else 'observational_estimate'
    out.append([g,'summary',horizon,n,'',total_f,total_c,*hvalues,*quantiles,state])"""
_KM_HEADER='cohort,unit_id,observed_hours,event,horizon_hours'
_KM_OUTPUT='cohort,kind,time_hours,sample_size,at_risk,failures,right_censored,survival_ppm,greenwood_se_ppm,restricted_mean_millihours,q1_hours,median_hours,q3_hours,status'
_KM_EXAMPLE='A,U0,2,failure,4\nA,U1,2,right_censored,4\nA,U2,4,failure,4\nA,U3,5,right_censored,4\nB,U0,5,right_censored,4\nB,U1,5,right_censored,4\nB,U2,5,right_censored,4\nB,U3,5,right_censored,4\nC,U0,0,failure,4\nC,U1,0,failure,4\nC,U2,0,failure,4\nD,U0,4,failure,4\nD,U1,4,failure,4\nD,U2,4,failure,4\n'
WORKFLOWS['QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY']=(_KM_HEADER,_KM_OUTPUT,_KM_EXAMPLE,[['A', 'curve', '2', '4', '4', '1', '1', '750000', '216506', '', '', '', '', 'failure_observed'], ['A', 'curve', '4', '4', '2', '1', '0', '375000', '286411', '', '', '', '', 'failure_observed'], ['A', 'curve', '5', '4', '1', '0', '1', '375000', '286411', '', '', '', '', 'right_censor_only'], ['A', 'summary', '4', '4', '', '2', '2', '375000', '286411', '3500', '2', '4', '', 'observational_estimate'], ['B', 'curve', '5', '4', '4', '0', '4', '1000000', '', '', '', '', '', 'right_censor_only'], ['B', 'summary', '4', '4', '', '0', '4', '1000000', '', '4000', '', '', '', 'no_observed_failures'], ['C', 'curve', '0', '3', '3', '3', '0', '0', '', '', '', '', '', 'failure_observed'], ['C', 'summary', '4', '3', '', '3', '0', '', '', '', '0', '0', '0', 'horizon_beyond_followup'], ['D', 'curve', '4', '3', '3', '3', '0', '0', '', '', '', '', '', 'failure_observed'], ['D', 'summary', '4', '3', '', '3', '0', '0', '', '4000', '4', '4', '4', 'observational_estimate']],KM_RELIABILITY)
GUIDES['QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY']=("Analyse empirique de durées jusqu’à la première défaillance avec censure à droite","Fournir un identifiant cohorte et unité non nominatif, durée d’observation en heures entières, événement failure (première défaillance observée) ou right_censored (observation terminée sans cette défaillance), et un horizon commun en heures pour toutes les cohortes. Unités distinctes indépendantes, observations démarrant au même âge de référence, cohorte homogène et censure non informative ; ne pas assimiler pannes inconnues, censure à gauche/par intervalle, événements concurrents ou observations répétées à une censure à droite. Calcul Kaplan-Meier par ensemble à risque, défaillances avant retraits en cas d’égalité des heures. Survie estimée au millionième avec arrondi demi vers le haut, erreur-type de Greenwood au millionième seulement après une défaillance et pour 0<S<1 ; absence d’incertitude affichée ne signifie jamais absence de risque. Quantiles Q1, médiane, Q3 correspondent à la première heure observée où survie <= 0,75 / 0,50 / 0,25 ; absents si seuil non atteint, calculés sur toute la cohorte. Moyenne restreinte en millièmes d’heure = intégrale exacte de la courbe jusqu’à horizon, niveau de survie et erreur-type sur cet horizon ; aucune extrapolation si horizon au-delà du dernier suivi, même survie estimée nulle. Résumé indique la taille, événements et censures totaux, et avertit en cas de médiane non atteinte ou aucune défaillance. Les lignes curve indiquent l’ensemble à risque juste avant l’heure et les événements de cette heure. Limite 5 000 unités par cohorte, pas de réduction d’échantillon automatique. Comparaison descriptive seulement ; aucune comparaison significative, intervalle de confiance, modèle de durée extrapolée, MTBF d’un système réparable ou règle de maintenance/sécurité. Ne décide jamais d’une remise en service, durée de vie garantie ou autorisation réglementaire. Les professionnels valident la collecte et l’interprétation.")
DESCRIPTIONS['QUALITY-EXACT-RIGHT-CENSORED-RELIABILITY']="Analyse les durées observées jusqu’à la première défaillance, y compris les observations terminées sans défaillance. Produit une courbe de survie empirique, des quantiles et une moyenne restreinte à un horizon commun, signale les limites d’observation sans prescrire de maintenance."

# Catalogue label review: exact token-set similarity within operator-supplied families.
LABEL_REVIEW = """import re,unicodedata
from collections import defaultdict,Counter
from fractions import Fraction
ident=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
refs=defaultdict(dict);queries={};budget=0
def tokens(label):
    if not 1<=len(label)<=200:raise ValueError('label length outside supported range')
    text=unicodedata.normalize('NFKD',label.casefold())
    text=''.join(c for c in text if not unicodedata.category(c).startswith('M'))
    result=frozenset(re.findall(r'[^\\W_]+',text))
    if not result or len(result)>50:raise ValueError('label must contain one to fifty tokens')
    return result
for r in rows:
    kind,g,rid,label,threshold=(r[k] for k in ('kind','family','item_id','label','threshold_bp'))
    if not ident.fullmatch(g) or not ident.fullmatch(rid):raise ValueError('invalid identifier')
    t=tokens(label)
    if kind=='reference':
        if threshold or rid in refs[g]:raise ValueError('duplicate or invalid reference')
        refs[g][rid]=t
    elif kind=='query':
        minimum=integer(threshold)
        if not 1<=minimum<=10000 or (g,rid) in queries:raise ValueError('duplicate or invalid query')
        queries[g,rid]=(t,minimum)
    else:raise ValueError('invalid record kind')
index={}
for g,group in refs.items():
    postings=defaultdict(list)
    for rid,ts in group.items():
        for token in ts:postings[token].append(rid)
    index[g]=postings
for (g,qid),(ts,minimum) in queries.items():
    postings=index.get(g,{})
    budget+=sum(len(postings.get(token,())) for token in ts)
    if budget>5000000:raise ValueError('comparison budget exceeded; partition actual reference families')
for (g,qid),(ts,minimum) in sorted(queries.items()):
    group=refs.get(g,{});postings=index.get(g,{})
    if not group:
        out.append([g,qid,'','','',0,0,'no_reference_family']);continue
    overlap=Counter()
    for token in ts:
        overlap.update(postings.get(token,()))
    best=Fraction(0);second=Fraction(0);best_id='';ties=0;eligible=0
    for rid,intersection in overlap.items():
        union=len(ts)+len(group[rid])-intersection
        if 10000*intersection<minimum*union:continue
        score=Fraction(intersection,union);eligible+=1
        if score>best:second=best;best=score;best_id=rid;ties=1
        elif score==best:ties+=1;second=best
        elif score>second:second=score
    if not eligible:out.append([g,qid,'','','',0,0,'no_match_above_threshold']);continue
    def bp(s):return (20000*s.numerator+s.denominator)//(2*s.denominator)
    out.append([g,qid,best_id if ties==1 else '',bp(best),bp(second) if eligible>1 else '',eligible,ties,'unique_review_candidate' if ties==1 else 'ambiguous_review_required'])"""
_LABEL_HEADER='kind,family,item_id,label,threshold_bp'
_LABEL_OUTPUT='family,query_id,best_reference_id,best_score_bp,second_score_bp,eligible_references,best_ties,status'
_LABEL_EXAMPLE='reference,A,R1,Vis acier inox,\nreference,A,R2,Vis acier zingué,\nreference,A,R3,Vis acier inox,\nreference,B,R4,Boulon acier,\nquery,A,Q1,Acier inox vis,5000\nquery,A,Q2,Vis acier zingué,5000\nquery,A,Q3,Écrou laiton,1000\nquery,C,Q4,Vis acier,5000\nquery,B,Q5,Acier boulon,10000\n'
WORKFLOWS['PROCUREMENT-EXACT-LABEL-REVIEW']=(_LABEL_HEADER,_LABEL_OUTPUT,_LABEL_EXAMPLE,[['A','Q1','','10000','10000','3','2','ambiguous_review_required'],['A','Q2','R2','10000','5000','3','1','unique_review_candidate'],['A','Q3','','','','0','0','no_match_above_threshold'],['B','Q5','R4','10000','','1','1','unique_review_candidate'],['C','Q4','','','','0','0','no_reference_family']],LABEL_REVIEW)
GUIDES['PROCUREMENT-EXACT-LABEL-REVIEW']=("Rapprochement contrôlé de libellés de références fournisseurs","Fournir lignes reference et query avec identifiants distincts dans chaque type et famille de produits préalablement validée, libellé de 1 à 200 caractères et seuil query en points de base de 1 à 10000. Normalisation Unicode casse, accents et séparation ponctuation ; comparaison d’ensembles de mots distincts par intersection divisée par union, sans ordre, fréquence, synonymes ou correction orthographique. Aucun rapprochement entre familles. Le résultat affiche le meilleur identifiant seulement si unique au score rationnel exact ; un ex æquo est signalé sans choisir. Deux meilleurs scores arrondis au point de base, nombre de références au seuil et nombre d’ex æquo. Si aucune référence ou score insuffisant, aucun identifiant proposé. Le second score est disponible seulement pour deux candidats au seuil. Ce score ne démontre ni identité, ni équivalence de matière, dimensions, prix ou conformité ; le client valide les identifiants et attributs techniques avant achat. Ne contient aucune action d’achat, fusion, modification ou transmission de fichiers. Limite de cinq millions de visites d’index de mots : fichier refusé intégralement si dépassée ; organiser des familles métiers réelles, ne pas supprimer arbitrairement des références. Les libellés restent sur le poste local.")
DESCRIPTIONS['PROCUREMENT-EXACT-LABEL-REVIEW']="Compare les libellés de produits fournisseurs dans des familles déclarées, propose uniquement un rapprochement textuel unique et signale les égalités, seuils insuffisants et familles absentes. Aucune fusion ni commande automatique."

# Paired nominal ratings; descriptive agreement, not a certificate of correctness.
ATTRIBUTE_AGREEMENT = """import re
from collections import defaultdict,Counter
ident=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}')
groups=defaultdict(dict)
for r in rows:
    g,u,a,b=(r[k] for k in ('batch','sample_id','rating_a','rating_b'))
    if not all(ident.fullmatch(x) for x in (g,u,a,b)) or u in groups[g]:raise ValueError('invalid or duplicate paired sample')
    groups[g][u]=(a,b)
def ppm(num,den):
    return (-1 if num<0 else 1)*((2*abs(num)*1000000+den)//(2*den))
for g,samples in sorted(groups.items()):
    cells=Counter(samples.values());left=Counter();right=Counter()
    for (a,b),c in cells.items():left[a]+=c;right[b]+=c
    labels=left.keys()|right.keys()
    if len(labels)>50:raise ValueError('more than 50 nominal categories in a batch')
    n=len(samples);same=sum(c for (a,b),c in cells.items() if a==b)
    chance=sum(left[a]*right[a] for a in labels);den=n*n-chance
    kappa=ppm(n*same-chance,den) if n>=2 and den else ''
    for (a,b),c in sorted(cells.items()):out.append([g,'cell',a,b,c,'','','','','','agreement_cell' if a==b else 'disagreement_cell'])
    status='insufficient_pairs' if n<2 else 'undefined_chance_agreement' if not den else 'descriptive_agreement'
    out.append([g,'summary','','',n,same,n-same,ppm(same,n),ppm(chance,n*n),kappa,status])"""
_AGREEMENT_HEADER='batch,sample_id,rating_a,rating_b'
_AGREEMENT_OUTPUT='batch,kind,rating_a,rating_b,pairs,agreements,disagreements,observed_agreement_ppm,expected_agreement_ppm,cohen_kappa_ppm,status'
_AGREEMENT_EXAMPLE='A,S1,X,X\nA,S2,X,Y\nA,S3,Y,X\nA,S4,Y,Y\nB,S1,X,X\nB,S2,X,X\nC,S1,X,Y\nC,S2,Y,X\n'
WORKFLOWS['QUALITY-EXACT-ATTRIBUTE-AGREEMENT']=(_AGREEMENT_HEADER,_AGREEMENT_OUTPUT,_AGREEMENT_EXAMPLE,[['A','cell','X','X','1','','','','','','agreement_cell'],['A','cell','X','Y','1','','','','','','disagreement_cell'],['A','cell','Y','X','1','','','','','','disagreement_cell'],['A','cell','Y','Y','1','','','','','','agreement_cell'],['A','summary','','','4','2','2','500000','500000','0','descriptive_agreement'],['B','cell','X','X','2','','','','','','agreement_cell'],['B','summary','','','2','2','0','1000000','1000000','','undefined_chance_agreement'],['C','cell','X','Y','1','','','','','','disagreement_cell'],['C','cell','Y','X','1','','','','','','disagreement_cell'],['C','summary','','','2','0','2','0','500000','-1000000','descriptive_agreement']],ATTRIBUTE_AGREEMENT)
GUIDES['QUALITY-EXACT-ATTRIBUTE-AGREEMENT']=("Analyse des accords entre deux évaluations nominales","Fournir par lot une ligne par échantillon non nominatif, avec deux catégories nominales évaluées indépendamment sur le même échantillon, identifiants ASCII distincts par lot et catégorie non vide, jusqu’à 50 catégories par lot. Les catégories sont comparées exactement, sans normalisation ni ordre de sévérité ; les données manquantes ou doublons sont refusés. Matrice de confusion sous forme des seules cellules non nulles ; les cellules absentes valent zéro. Résumé : nombre de paires, accords et désaccords, proportion observée, proportion attendue à partir des deux marges, kappa de Cohen sans pondération (observé moins attendu divisé par un moins attendu). Calcul entier exact, proportions et kappa au millionième, arrondi demi à l'opposé de zéro. Kappa non défini si accord attendu égal à un ; à moins de deux paires, pas de kappa. Un accord entre deux évaluations ne prouve pas l’exactitude ni la conformité, et dépend fortement des prévalences des catégories. Ne réalise aucune inférence, intervalle de confiance, test d’hypothèse, classement de personnes ni décision de libération, médicale ou de sécurité. Examiner la matrice et les contraintes de l’échantillonnage avec le professionnel. Aucun identifiant personnel, aucun transfert de données.")
DESCRIPTIONS['QUALITY-EXACT-ATTRIBUTE-AGREEMENT']="Compare deux évaluations nominales indépendantes pour les mêmes échantillons, détaille accords et désaccords par catégorie et calcule le kappa de Cohen quand il est défini, sans confondre accord et exactitude."
