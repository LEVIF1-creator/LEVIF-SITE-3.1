from datetime import date
from collections import Counter
import math
def purchase_approval(orders,limit):
    return [o['id'] for o in orders if o['amount']>limit and not o['approved']]

def supplier_coverage(parts,suppliers):
    return sorted(set(parts)-{p for s in suppliers for p in s['parts']})

def price_history_delta(prices):
    return [b-a for a,b in zip(prices,prices[1:])]

def purchase_consolidation(orders):
    return {k:sum(o['qty'] for o in orders if o['sku']==k) for k in sorted({o['sku'] for o in orders})}

def invoice_three_way(order,receipt,invoice):
    return order==receipt==invoice

def credit_limit_alert(customers):
    return [c['id'] for c in customers if c['outstanding']+c['pending']>c['limit']]

def payment_schedule_gap(payments,due):
    return sorted(set(due)-{p['invoice'] for p in payments})

def cash_register_difference(opening,sales,withdrawals,counted):
    return counted-(opening+sales-withdrawals)

def price_floor(cost,margin):
    return round(cost/(1-margin),2)

def bundle_availability(stock,bundles):
    return {k:min(stock.get(s,0)//q for s,q in v.items()) for k,v in bundles.items()}

def customer_segmentation(customers,threshold):
    return {c['id']:('priority' if c['spend']>=threshold else 'standard') for c in customers}

def campaign_budget_remaining(campaigns):
    return {c['id']:c['budget']-c['spent'] for c in campaigns}

def ad_frequency(impressions,reach):
    return impressions/reach

def lead_source_counts(leads):
    return dict(Counter(l['source'] for l in leads))

def sales_target_gap(targets,actual):
    return {k:v-actual.get(k,0) for k,v in targets.items()}

def service_contract_hours(contracts):
    return {c['id']:c['included']-c['used'] for c in contracts}

def work_order_materials(orders):
    return {k:sum(o['materials'].get(k,0) for o in orders) for k in sorted({k for o in orders for k in o['materials']})}

def technician_assignment(jobs,skills):
    return {j['id']:sorted(t for t,s in skills.items() if j['skill'] in s) for j in jobs}

def equipment_service_window(assets,start,end):
    return [a['id'] for a in assets if start<=a['due']<=end]

def meter_reset_detection(readings):
    return [i for i in range(1,len(readings)) if readings[i]<readings[i-1]]

def energy_tariff_cost(readings,rates):
    return sum(r['kwh']*rates[r['period']] for r in readings)

def water_meter_balance(meters):
    return sum(m['end']-m['start'] for m in meters)

def waste_sorting_breakdown(loads):
    return {k:sum(x['kg'] for x in loads if x['type']==k) for k in sorted({x['type'] for x in loads})}

def collection_route_capacity(stops,capacity):
    return sum(s['kg'] for s in stops)<=capacity

def warehouse_zone_alert(zones):
    return [z['id'] for z in zones if z['temperature']>z['max'] or z['temperature']<z['min']]

def lot_quarantine(lots):
    return [l['id'] for l in lots if l['status']!='released']

def inspection_missing_evidence(checks):
    return [c['id'] for c in checks if c['required'] and not c['evidence']]

def quality_retest_queue(tests):
    return [t['id'] for t in tests if t['result']=='inconclusive']

def calibration_certificate_gap(assets,certificates):
    return sorted(set(assets)-{c['asset'] for c in certificates if c['valid']})

def measurement_repeatability(values):
    return round(math.sqrt(sum((x-sum(values)/len(values))**2 for x in values)/len(values)),6)

def sample_chain_gap(samples,events):
    return sorted(set(samples)-{e['sample'] for e in events if e['received']})

def document_review_queue(docs):
    return [d['id'] for d in docs if d['version']>d['approved_version']]

def policy_acknowledgment(staff,ack):
    return sorted(set(staff)-set(ack))

def access_role_conflict(users,forbidden):
    return [u['id'] for u in users if any(set(pair)<=set(u['roles']) for pair in forbidden)]

def backup_inventory_gap(expected,backups):
    return sorted(set(expected)-{b['id'] for b in backups if b['verified']})

def data_schema_check(records,schema):
    return [i for i,r in enumerate(records) if not set(schema)<=set(r)]

def file_size_budget(files,limit):
    return [f['name'] for f in files if f['bytes']>limit]

def staff_certification_matrix(staff,required):
    return {k:sorted(set(required)-set(v)) for k,v in staff.items()}

def shift_rest_alert(shifts,minimum):
    return [s['id'] for s in shifts if s['rest_hours']<minimum]

def training_budget_remaining(budget,courses):
    return budget-sum(c['cost'] for c in courses)

def meeting_action_tracker(actions):
    return {a['owner']:sum(1 for b in actions if b['owner']==a['owner'] and not b['done']) for a in actions}

def event_equipment_gap(required,available):
    return {k:max(0,v-available.get(k,0)) for k,v in required.items()}

def venue_booking_conflicts(bookings):
    return [[a['id'],b['id']] for i,a in enumerate(bookings) for b in bookings[i+1:] if a['room']==b['room'] and a['start']<b['end'] and b['start']<a['end']]

def exhibit_inventory_gap(objects,displayed,stored):
    return sorted(set(objects)-set(displayed)-set(stored))

def media_rights_expiry(assets,today):
    return [a['id'] for a in assets if a['rights_until']<today]

def translation_progress(jobs):
    return sum(j['done'] for j in jobs)/sum(j['words'] for j in jobs)

def print_stock_requirement(runs,stock):
    return max(0,sum(r['copies']*r['pages'] for r in runs)-stock)

def archive_retrieval_queue(requests):
    return sorted(requests,key=lambda r:(-r['priority'],r['date']))

SPECS=[["purchase_approval",[[{"id":"A","amount":200,"approved":False}],100],["A"]],["supplier_coverage",[["A","B"],[{"parts":["A"]}]],["B"]],["price_history_delta",[[10,12,11]],[2,-1]],["purchase_consolidation",[[{"sku":"A","qty":2},{"sku":"A","qty":3}]],{"A":5}],["invoice_three_way",[10,10,9],False],["credit_limit_alert",[[{"id":"A","outstanding":80,"pending":30,"limit":100}]],["A"]],["payment_schedule_gap",[[{"invoice":"A"}],["A","B"]],["B"]],["cash_register_difference",[100,200,50,245],-5],["price_floor",[80,0.2],100],["bundle_availability",[{"A":10,"B":4},{"X":{"A":2,"B":1}}],{"X":4}],["customer_segmentation",[[{"id":"A","spend":100}],50],{"A":"priority"}],["campaign_budget_remaining",[[{"id":"A","budget":100,"spent":40}]],{"A":60}],["ad_frequency",[1000,250],4],["lead_source_counts",[[{"source":"web"},{"source":"web"}]],{"web":2}],["sales_target_gap",[{"A":100},{"A":80}],{"A":20}],["service_contract_hours",[[{"id":"A","included":20,"used":8}]],{"A":12}],["work_order_materials",[[{"materials":{"A":2}},{"materials":{"A":3,"B":1}}]],{"A":5,"B":1}],["technician_assignment",[[{"id":"J","skill":"A"}],{"T":["A"],"U":["B"]}],{"J":["T"]}],["equipment_service_window",[[{"id":"A","due":"2026-01-05"}],"2026-01-01","2026-01-10"],["A"]],["meter_reset_detection",[[10,20,2]],[2]],["energy_tariff_cost",[[{"kwh":10,"period":"peak"}],{"peak":0.2}],2],["water_meter_balance",[[{"start":10,"end":15},{"start":20,"end":23}]],8],["waste_sorting_breakdown",[[{"type":"paper","kg":5},{"type":"paper","kg":2}]],{"paper":7}],["collection_route_capacity",[[{"kg":10},{"kg":20}],40],True],["warehouse_zone_alert",[[{"id":"A","temperature":9,"max":8,"min":2}]],["A"]],["lot_quarantine",[[{"id":"A","status":"hold"},{"id":"B","status":"released"}]],["A"]],["inspection_missing_evidence",[[{"id":"A","required":True,"evidence":""}]],["A"]],["quality_retest_queue",[[{"id":"A","result":"inconclusive"}]],["A"]],["calibration_certificate_gap",[["A","B"],[{"asset":"A","valid":True}]],["B"]],["measurement_repeatability",[[2,2,2]],0],["sample_chain_gap",[["A","B"],[{"sample":"A","received":True}]],["B"]],["document_review_queue",[[{"id":"A","version":2,"approved_version":1}]],["A"]],["policy_acknowledgment",[["A","B"],["A"]],["B"]],["access_role_conflict",[[{"id":"A","roles":["pay","approve"]}],[["pay","approve"]]],["A"]],["backup_inventory_gap",[["A","B"],[{"id":"A","verified":True}]],["B"]],["data_schema_check",[[{"a":1},{"b":2}],["a"]],[1]],["file_size_budget",[[{"name":"A","bytes":100}],50],["A"]],["staff_certification_matrix",[{"A":["X"]},["X","Y"]],{"A":["Y"]}],["shift_rest_alert",[[{"id":"A","rest_hours":8}],11],["A"]],["training_budget_remaining",[100,[{"cost":30}]],70],["meeting_action_tracker",[[{"owner":"A","done":False},{"owner":"A","done":True}]],{"A":1}],["event_equipment_gap",[{"A":10},{"A":6}],{"A":4}],["venue_booking_conflicts",[[{"id":"A","room":"R","start":1,"end":3},{"id":"B","room":"R","start":2,"end":4}]],[["A","B"]]],["exhibit_inventory_gap",[["A","B"],["A"],[]],["B"]],["media_rights_expiry",[[{"id":"A","rights_until":"2026-01-01"}],"2026-02-01"],["A"]],["translation_progress",[[{"done":50,"words":100}]],0.5],["print_stock_requirement",[[{"copies":10,"pages":20}],100],100],["archive_retrieval_queue",[[{"id":"A","priority":1,"date":"2026-01-01"},{"id":"B","priority":2,"date":"2026-01-02"}]],[{"id":"B","priority":2,"date":"2026-01-02"},{"id":"A","priority":1,"date":"2026-01-01"}]]]
