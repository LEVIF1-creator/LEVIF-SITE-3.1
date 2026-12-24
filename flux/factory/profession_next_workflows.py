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
