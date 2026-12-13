from datetime import date
from collections import Counter
import math
def supplier_quote_rank(quotes):
    return sorted(quotes,key=lambda q:(q['price'],q['days']))

def purchase_split_alert(orders,limit):
    return [k for k in sorted({o['supplier'] for o in orders}) if sum(o['amount'] for o in orders if o['supplier']==k)>limit and all(o['amount']<=limit for o in orders if o['supplier']==k)]

def receipt_discrepancy(expected,received):
    return {k:received.get(k,0)-expected.get(k,0) for k in sorted(set(expected)|set(received)) if received.get(k,0)!=expected.get(k,0)}

def supplier_return_queue(receipts):
    return [r['id'] for r in receipts if r['damaged']>0 and not r['returned']]

def contract_price_check(lines,prices):
    return [l['id'] for l in lines if l['sku'] in prices and l['price']!=prices[l['sku']]]

def invoice_due_buckets(invoices,today):
    return {str(k):sum(i['amount'] for i in invoices if max(0,(date.fromisoformat(today)-date.fromisoformat(i['due'])).days)//30==k) for k in range(4)}

def deposit_reconciliation(orders,deposits):
    return {o['id']:o['deposit']-sum(d['amount'] for d in deposits if d['order']==o['id']) for o in orders}

def expense_receipt_gap(expenses):
    return [e['id'] for e in expenses if e['amount']>0 and not e['receipt']]

def budget_monthly_spread(annual,weights):
    return [round(annual*w/sum(weights),2) for w in weights]

def cash_collection_priority(invoices):
    return sorted(invoices,key=lambda i:(i['due'],-i['amount']))

def product_price_change(old,new):
    return {k:new[k]-old[k] for k in sorted(set(old)&set(new)) if old[k]!=new[k]}

def customer_order_frequency(orders):
    return dict(Counter(o['customer'] for o in orders))

def lead_assignment(leads,owners):
    return {l:owners[i%len(owners)] for i,l in enumerate(leads)}

def campaign_channel_mix(spend):
    return {k:v/sum(spend.values()) for k,v in spend.items()}

def subscription_upgrade_value(changes):
    return sum(c['new']-c['old'] for c in changes)

def service_repeat_visit(visits):
    return sorted(k for k,v in Counter(v['job'] for v in visits).items() if v>1)

def job_estimate_variance(jobs):
    return {j['id']:j['actual']-j['estimate'] for j in jobs}

def technician_daily_load(jobs):
    return {k:sum(j['hours'] for j in jobs if j['tech']==k) for k in sorted({j['tech'] for j in jobs})}

def preventive_maintenance_gap(assets,completed):
    return sorted(set(assets)-set(completed))

def meter_reading_gap(expected,readings):
    return sorted(set(expected)-{r['date'] for r in readings})

def energy_demand_charge(peaks,rate):
    return max(peaks)*rate

def water_leak_screen(night_flows,threshold):
    return [i for i,v in enumerate(night_flows) if v>threshold]

def waste_container_schedule(containers):
    return [c['id'] for c in containers if c['fill']>=c['trigger']]

def recycling_revenue_net(loads,cost):
    return sum(l['kg']*l['rate'] for l in loads)-cost

def warehouse_replenishment(bins):
    return {b['id']:max(0,b['target']-b['stock']) for b in bins}

def shipment_document_gap(shipments,required):
    return {s['id']:sorted(set(required)-set(s['docs'])) for s in shipments}

def delivery_exception_summary(deliveries):
    return dict(Counter(d['reason'] for d in deliveries if not d['delivered']))

def inventory_lot_location(lots,sku):
    return sorted({l['location'] for l in lots if l['sku']==sku})

def production_material_shortage(requirements,stock):
    return {k:v-stock.get(k,0) for k,v in requirements.items() if v>stock.get(k,0)}

def production_order_sequence(orders):
    return sorted(orders,key=lambda o:(o['due'],-o['priority']))

def quality_defect_by_station(defects):
    return dict(Counter(d['station'] for d in defects))

def quality_release_gate(checks):
    return all(c['passed'] for c in checks) and bool(checks)

def measurement_unit_check(readings,units):
    return [r['id'] for r in readings if r['unit'] not in units]

def sample_storage_capacity(samples,capacity):
    return capacity-sum(s['volume'] for s in samples)

def audit_evidence_count(controls):
    return {c['id']:len(c['evidence']) for c in controls}

def policy_version_mismatch(records,current):
    return [r['id'] for r in records if r['version']!=current]

def account_inactive_review(accounts,today,days):
    return [a['id'] for a in accounts if (date.fromisoformat(today)-date.fromisoformat(a['last_seen'])).days>days]

def backup_restore_coverage(systems,tests):
    return len(set(systems)&{t['system'] for t in tests if t['passed']})/len(set(systems))

def data_value_whitelist(rows,field,allowed):
    return [i for i,r in enumerate(rows) if r.get(field) not in allowed]

def staff_skill_coverage(staff,skills):
    return {s:sum(s in v for v in staff.values()) for s in skills}

def shift_swap_eligibility(requests,skills):
    return [r['id'] for r in requests if r['skill'] in skills.get(r['replacement'],[])]

def training_attendance_gap(enrolled,attended):
    return sorted(set(enrolled)-set(attended))

def event_ticket_inventory(categories):
    return {c['id']:c['capacity']-c['sold']-c['reserved'] for c in categories}

def exhibition_loan_due(loans,today):
    return [l['id'] for l in loans if l['return_due']<=today and not l['returned']]

def media_caption_coverage(assets):
    return sum(bool(a['caption']) for a in assets)/len(assets)

def translation_glossary_gap(terms,glossary):
    return sorted(set(terms)-set(glossary))

def print_page_imposition(pages,signature):
    return math.ceil(pages/signature)*signature

def archive_location_conflict(boxes):
    return sorted(k for k,v in Counter(b['location'] for b in boxes).items() if v>1)

SPECS=[["supplier_quote_rank",[[{"price":20,"days":2},{"price":10,"days":3}]],[{"price":10,"days":3},{"price":20,"days":2}]],["purchase_split_alert",[[{"supplier":"A","amount":60},{"supplier":"A","amount":60}],100],["A"]],["receipt_discrepancy",[{"A":10},{"A":8,"B":2}],{"A":-2,"B":2}],["supplier_return_queue",[[{"id":"A","damaged":2,"returned":False}]],["A"]],["contract_price_check",[[{"id":"A","sku":"X","price":12}],{"X":10}],["A"]],["invoice_due_buckets",[[{"amount":10,"due":"2026-01-01"}],"2026-01-15"],{"0":10,"1":0,"2":0,"3":0}],["deposit_reconciliation",[[{"id":"A","deposit":100}],[{"order":"A","amount":40}]],{"A":60}],["expense_receipt_gap",[[{"id":"A","amount":20,"receipt":False}]],["A"]],["budget_monthly_spread",[120,[1,2,3]],[20,40,60]],["cash_collection_priority",[[{"due":"2026-02-01","amount":20},{"due":"2026-01-01","amount":10}]],[{"due":"2026-01-01","amount":10},{"due":"2026-02-01","amount":20}]],["product_price_change",[{"A":10,"B":5},{"A":12,"B":5}],{"A":2}],["customer_order_frequency",[[{"customer":"A"},{"customer":"A"},{"customer":"B"}]],{"A":2,"B":1}],["lead_assignment",[["A","B","C"],["X","Y"]],{"A":"X","B":"Y","C":"X"}],["campaign_channel_mix",[{"A":25,"B":75}],{"A":0.25,"B":0.75}],["subscription_upgrade_value",[[{"new":30,"old":20}]],10],["service_repeat_visit",[[{"job":"A"},{"job":"A"}]],["A"]],["job_estimate_variance",[[{"id":"A","actual":12,"estimate":10}]],{"A":2}],["technician_daily_load",[[{"tech":"A","hours":2},{"tech":"A","hours":3}]],{"A":5}],["preventive_maintenance_gap",[["A","B"],["A"]],["B"]],["meter_reading_gap",[["2026-01-01","2026-01-02"],[{"date":"2026-01-01"}]],["2026-01-02"]],["energy_demand_charge",[[10,20,15],3],60],["water_leak_screen",[[1,5,2],3],[1]],["waste_container_schedule",[[{"id":"A","fill":80,"trigger":75}]],["A"]],["recycling_revenue_net",[[{"kg":10,"rate":2}],5],15],["warehouse_replenishment",[[{"id":"A","target":10,"stock":4}]],{"A":6}],["shipment_document_gap",[[{"id":"A","docs":["invoice"]}],["invoice","packing"]],{"A":["packing"]}],["delivery_exception_summary",[[{"delivered":False,"reason":"delay"}]],{"delay":1}],["inventory_lot_location",[[{"sku":"A","location":"Z"}],"A"],["Z"]],["production_material_shortage",[{"A":10,"B":2},{"A":8,"B":3}],{"A":2}],["production_order_sequence",[[{"due":"2026-02-01","priority":1},{"due":"2026-01-01","priority":2}]],[{"due":"2026-01-01","priority":2},{"due":"2026-02-01","priority":1}]],["quality_defect_by_station",[[{"station":"A"},{"station":"A"}]],{"A":2}],["quality_release_gate",[[{"passed":True},{"passed":False}]],False],["measurement_unit_check",[[{"id":"A","unit":"cm"}],["mm"]],["A"]],["sample_storage_capacity",[[{"volume":10}],30],20],["audit_evidence_count",[[{"id":"A","evidence":["x","y"]}]],{"A":2}],["policy_version_mismatch",[[{"id":"A","version":1}],2],["A"]],["account_inactive_review",[[{"id":"A","last_seen":"2026-01-01"}],"2026-02-01",30],["A"]],["backup_restore_coverage",[["A","B"],[{"system":"A","passed":True}]],0.5],["data_value_whitelist",[[{"status":"ok"},{"status":"bad"}],"status",["ok"]],[1]],["staff_skill_coverage",[{"A":["X"],"B":["X","Y"]},["X","Y"]],{"X":2,"Y":1}],["shift_swap_eligibility",[[{"id":"A","skill":"X","replacement":"B"}],{"B":["X"]}],["A"]],["training_attendance_gap",[["A","B"],["A"]],["B"]],["event_ticket_inventory",[[{"id":"A","capacity":100,"sold":40,"reserved":10}]],{"A":50}],["exhibition_loan_due",[[{"id":"A","return_due":"2026-01-01","returned":False}],"2026-01-02"],["A"]],["media_caption_coverage",[[{"caption":"text"},{"caption":""}]],0.5],["translation_glossary_gap",[["A","B"],["A"]],["B"]],["print_page_imposition",[33,16],48],["archive_location_conflict",[[{"location":"A"},{"location":"A"}]],["A"]]]
