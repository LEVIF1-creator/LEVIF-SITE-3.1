from datetime import date
from collections import Counter
import math
def purchase_price_breaks(qty,tiers):
    return qty*min(t['price'] for t in tiers if qty>=t['minimum'])

def supplier_response_deadline(requests,today):
    return [r['id'] for r in requests if r['due']<today and not r['answered']]

def purchase_open_commitments(orders):
    return sum(o['qty']*o['price'] for o in orders if not o['closed'])

def receipt_batch_mismatch(receipts,expected):
    return [r['id'] for r in receipts if r['batch']!=expected.get(r['sku'])]

def contract_deliverable_progress(deliverables):
    return sum(d['weight'] for d in deliverables if d['accepted'])/sum(d['weight'] for d in deliverables)

def payment_overallocation(payments):
    return [p['id'] for p in payments if sum(p['allocations'])>p['amount']]

def invoice_currency_mismatch(invoices,orders):
    return [i['id'] for i in invoices if i['currency']!=orders.get(i['order'])]

def expense_approval_queue(expenses):
    return [e['id'] for e in expenses if e['submitted'] and not e['approved']]

def budget_scenario_delta(base,scenario):
    return {k:scenario.get(k,0)-base.get(k,0) for k in sorted(set(base)|set(scenario))}

def cash_weekday_profile(entries):
    return {str(k):sum(e['amount'] for e in entries if date.fromisoformat(e['date']).weekday()==k) for k in sorted({date.fromisoformat(e['date']).weekday() for e in entries})}

def customer_inactive_accounts(customers,today,days):
    return [c['id'] for c in customers if (date.fromisoformat(today)-date.fromisoformat(c['last_order'])).days>=days]

def customer_order_size_median(sizes):
    return (sorted(sizes)[(len(sizes)-1)//2]+sorted(sizes)[len(sizes)//2])/2

def lead_missing_owner(leads):
    return [l['id'] for l in leads if not l.get('owner')]

def campaign_incremental_revenue(baseline,actual,cost):
    return actual-baseline-cost

def subscription_renewal_calendar(plans,start,end):
    return [p['id'] for p in plans if start<=p['renewal']<=end]

def service_ticket_reopen_rate(tickets):
    return sum(t['reopened'] for t in tickets)/len(tickets)

def technician_parts_picklist(jobs,tech):
    return {k:sum(j['parts'].get(k,0) for j in jobs if j['tech']==tech) for k in sorted({k for j in jobs if j['tech']==tech for k in j['parts']})}

def equipment_meter_projection(current,daily,days):
    return current+daily*days

def maintenance_priority_score(jobs):
    return sorted(jobs,key=lambda j:-(j['severity']*j['likelihood']))

def energy_cost_by_device(devices,rate):
    return {d['id']:round(d['kw']*d['hours']*rate,2) for d in devices}

def water_refill_schedule(tanks,daily):
    return {t['id']:math.floor(t['volume']/daily[t['id']]) for t in tanks}

def waste_route_stop_count(stops):
    return dict(Counter(s['route'] for s in stops))

def recycling_material_balance(input_kg,outputs):
    return input_kg-sum(outputs)

def warehouse_storage_cost(items,rate):
    return sum(i['positions']*i['days']*rate for i in items)

def warehouse_zone_assignment(items,zones):
    return {i['id']:sorted(z['id'] for z in zones if i['type'] in z['types']) for i in items}

def shipment_declared_value(packages):
    return sum(p['qty']*p['value'] for p in packages)

def delivery_driver_load(stops):
    return {k:sum(s['weight'] for s in stops if s['driver']==k) for k in sorted({s['driver'] for s in stops})}

def inventory_adjustment_approval(adjustments,limit):
    return [a['id'] for a in adjustments if abs(a['qty']*a['cost'])>limit and not a['approved']]

def production_work_in_progress(orders):
    return sum(o['units']*o['unit_cost'] for o in orders if o['started'] and not o['finished'])

def production_station_bottleneck(stations):
    return min(stations,key=lambda s:s['units_per_hour'])['id']

def quality_defect_severity_mix(defects):
    return dict(Counter(d['severity'] for d in defects))

def quality_supplier_acceptance(receipts):
    return sum(r['accepted'] for r in receipts)/sum(r['received'] for r in receipts)

def measurement_conversion_batch(values,factor):
    return [round(v*factor,6) for v in values]

def sample_duplicate_identifier(samples):
    return sorted(k for k,v in Counter(s['id'] for s in samples).items() if v>1)

def audit_evidence_expiry(evidence,today):
    return [e['id'] for e in evidence if e['expires']<today]

def document_revision_sequence(versions):
    return sorted(set(range(1,max(versions)+1))-set(versions))

def account_department_mismatch(accounts,staff):
    return [a['id'] for a in accounts if a['department']!=staff.get(a['owner'])]

def backup_checksum_inventory(files):
    return [f['id'] for f in files if f['expected']!=f['actual']]

def data_decimal_precision(values,places):
    return [round(v,places) for v in values]

def staff_emergency_contact_gap(staff):
    return [s['id'] for s in staff if not s.get('emergency_contact')]

def shift_paid_hours(shifts):
    return sum(s['end']-s['start']-s['unpaid_break'] for s in shifts)

def training_prerequisite_check(requests,completed):
    return [r['id'] for r in requests if set(r['required'])<=set(completed.get(r['staff'],[]))]

def event_session_overlap(sessions):
    return [[a['id'],b['id']] for i,a in enumerate(sessions) for b in sessions[i+1:] if a['speaker']==b['speaker'] and a['start']<b['end'] and b['start']<a['end']]

def exhibit_insurance_total(objects):
    return sum(o['insured_value'] for o in objects)

def media_transcode_queue(files,target):
    return [f['id'] for f in files if f['codec']!=target]

def translation_revision_cost(jobs):
    return sum(j['revised_words']*j['revision_rate'] for j in jobs)

def print_duplex_sheet_count(pages,copies):
    return math.ceil(pages/2)*copies

def archive_access_request_age(requests,today):
    return {r['id']:(date.fromisoformat(today)-date.fromisoformat(r['created'])).days for r in requests if not r['fulfilled']}

SPECS=[["purchase_price_breaks",[20,[{"minimum":1,"price":5},{"minimum":10,"price":4}]],80],["supplier_response_deadline",[[{"id":"A","due":"2026-01-01","answered":False}],"2026-01-02"],["A"]],["purchase_open_commitments",[[{"qty":3,"price":10,"closed":False}]],30],["receipt_batch_mismatch",[[{"id":"A","sku":"X","batch":"B"}],{"X":"C"}],["A"]],["contract_deliverable_progress",[[{"weight":3,"accepted":True},{"weight":1,"accepted":False}]],0.75],["payment_overallocation",[[{"id":"A","allocations":[60,50],"amount":100}]],["A"]],["invoice_currency_mismatch",[[{"id":"A","currency":"EUR","order":"X"}],{"X":"USD"}],["A"]],["expense_approval_queue",[[{"id":"A","submitted":True,"approved":False}]],["A"]],["budget_scenario_delta",[{"A":10},{"A":12,"B":3}],{"A":2,"B":3}],["cash_weekday_profile",[[{"date":"2026-01-05","amount":10}]],{"0":10}],["customer_inactive_accounts",[[{"id":"A","last_order":"2026-01-01"}],"2026-02-01",30],["A"]],["customer_order_size_median",[[1,4,8,9]],6],["lead_missing_owner",[[{"id":"A"}]],["A"]],["campaign_incremental_revenue",[100,150,20],30],["subscription_renewal_calendar",[[{"id":"A","renewal":"2026-01-05"}],"2026-01-01","2026-01-10"],["A"]],["service_ticket_reopen_rate",[[{"reopened":True},{"reopened":False}]],0.5],["technician_parts_picklist",[[{"tech":"T","parts":{"A":2}}],"T"],{"A":2}],["equipment_meter_projection",[100,5,10],150],["maintenance_priority_score",[[{"severity":2,"likelihood":2},{"severity":3,"likelihood":2}]],[{"severity":3,"likelihood":2},{"severity":2,"likelihood":2}]],["energy_cost_by_device",[[{"id":"A","kw":2,"hours":5}],0.2],{"A":2}],["water_refill_schedule",[[{"id":"A","volume":100}],{"A":20}],{"A":5}],["waste_route_stop_count",[[{"route":"A"},{"route":"A"}]],{"A":2}],["recycling_material_balance",[100,[60,30]],10],["warehouse_storage_cost",[[{"positions":2,"days":5}],3],30],["warehouse_zone_assignment",[[{"id":"A","type":"cold"}],[{"id":"Z","types":["cold"]}]],{"A":["Z"]}],["shipment_declared_value",[[{"qty":3,"value":20}]],60],["delivery_driver_load",[[{"driver":"A","weight":10}]],{"A":10}],["inventory_adjustment_approval",[[{"id":"A","qty":-10,"cost":5,"approved":False}],40],["A"]],["production_work_in_progress",[[{"units":5,"unit_cost":10,"started":True,"finished":False}]],50],["production_station_bottleneck",[[{"id":"A","units_per_hour":10},{"id":"B","units_per_hour":5}]],"B"],["quality_defect_severity_mix",[[{"severity":"major"},{"severity":"minor"}]],{"major":1,"minor":1}],["quality_supplier_acceptance",[[{"accepted":90,"received":100}]],0.9],["measurement_conversion_batch",[[1,2],1000],[1000,2000]],["sample_duplicate_identifier",[[{"id":"A"},{"id":"A"}]],["A"]],["audit_evidence_expiry",[[{"id":"A","expires":"2026-01-01"}],"2026-01-02"],["A"]],["document_revision_sequence",[[1,3,4]],[2]],["account_department_mismatch",[[{"id":"A","department":"X","owner":"T"}],{"T":"Y"}],["A"]],["backup_checksum_inventory",[[{"id":"A","expected":"abc","actual":"def"}]],["A"]],["data_decimal_precision",[[1.234,2.567],2],[1.23,2.57]],["staff_emergency_contact_gap",[[{"id":"A"}]],["A"]],["shift_paid_hours",[[{"end":17,"start":9,"unpaid_break":1}]],7],["training_prerequisite_check",[[{"id":"A","staff":"T","required":["X"]}],{"T":["X"]}],["A"]],["event_session_overlap",[[{"id":"A","speaker":"S","start":1,"end":3},{"id":"B","speaker":"S","start":2,"end":4}]],[["A","B"]]],["exhibit_insurance_total",[[{"insured_value":100},{"insured_value":200}]],300],["media_transcode_queue",[[{"id":"A","codec":"h264"}],"av1"],["A"]],["translation_revision_cost",[[{"revised_words":100,"revision_rate":0.05}]],5],["print_duplex_sheet_count",[5,10],30],["archive_access_request_age",[[{"id":"A","created":"2026-01-01","fulfilled":False}],"2026-01-03"],{"A":2}]]
