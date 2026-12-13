from datetime import date
from collections import Counter
import math
def purchase_order_line_balance(lines):
    return {l['id']:l['ordered']-l['received']-l['cancelled'] for l in lines}

def supplier_certificate_calendar(suppliers,start,end):
    return [s['id'] for s in suppliers if start<=s['certificate_end']<=end]

def purchase_volume_discount_gap(qty,target,price,discount):
    return {'remaining':max(0,target-qty),'potential_saving':round(target*price*discount,2)}

def receipt_temperature_exception(receipts):
    return [r['id'] for r in receipts if not r['min']<=r['temperature']<=r['max']]

def contract_obligation_owner(obligations):
    return {k:[o['id'] for o in obligations if o['owner']==k and not o['done']] for k in sorted({o['owner'] for o in obligations})}

def payment_duplicate_transaction(payments):
    return sorted(k for k,v in Counter(p['transaction'] for p in payments).items() if v>1)

def invoice_service_period_overlap(invoices):
    return [[a['id'],b['id']] for i,a in enumerate(invoices) for b in invoices[i+1:] if a['contract']==b['contract'] and a['start']<=b['end'] and b['start']<=a['end']]

def expense_currency_receipt_total(claims,rates):
    return round(sum(c['amount']*rates[c['currency']] for c in claims),2)

def budget_fixed_variable_split(costs):
    return {k:sum(c['amount'] for c in costs if c['type']==k) for k in sorted({c['type'] for c in costs})}

def cash_minimum_balance_dates(entries,opening,minimum):
    return [e['date'] for i,e in enumerate(entries) if opening+sum(x['amount'] for x in entries[:i+1])<minimum]

def customer_unfulfilled_credit(credits,today):
    return [c['id'] for c in credits if c['balance']>0 and c['expires']<=today]

def customer_order_channel_mix(orders):
    return dict(Counter(o['channel'] for o in orders))

def lead_pipeline_weighted_age(leads):
    return sum(l['age']*l['value'] for l in leads)/sum(l['value'] for l in leads)

def campaign_cost_per_qualified_lead(cost,leads):
    return cost/sum(l['qualified'] for l in leads)

def subscription_seat_overage(plans):
    return {p['id']:max(0,p['used']-p['included'])*p['rate'] for p in plans}

def service_contract_visit_balance(contracts):
    return {c['id']:c['included']-c['used'] for c in contracts}

def technician_daily_distance_limit(routes,limit):
    return [r['id'] for r in routes if sum(r['legs'])>limit]

def equipment_inspection_evidence(assets):
    return [a['id'] for a in assets if a['inspected'] and not a.get('report')]

def maintenance_shutdown_window(jobs,window):
    return [j['id'] for j in jobs if j['duration']<=window and j['shutdown']]

def energy_meter_reading_reconcile(main,submeters):
    return main-sum(submeters)

def water_filter_replacement_cost(filters):
    return sum(f['annual_changes']*f['unit_cost'] for f in filters)

def waste_pickup_invoice_check(pickups,rate):
    return {p['id']:round(p['billed']-p['kg']*rate,2) for p in pickups}

def recycling_storage_days(capacity,current,daily):
    return max(0,(capacity-current)/daily)

def warehouse_pick_batch_group(orders):
    return {k:[o['id'] for o in orders if o['zone']==k] for k in sorted({o['zone'] for o in orders})}

def warehouse_oversize_location(items,locations):
    return {i['id']:[l['id'] for l in locations if all(a<=b for a,b in zip(i['dimensions'],l['dimensions']))] for i in items}

def shipment_dispatch_batch(orders,cutoff):
    return [o['id'] for o in orders if o['ready'] and o['hour']<=cutoff]

def delivery_partial_quantity(orders):
    return {o['id']:o['ordered']-o['delivered'] for o in orders if o['delivered']<o['ordered']}

def inventory_count_frequency_cost(items):
    return sum(i['counts']*i['minutes']*i['hourly']/60 for i in items)

def production_order_due_slack(jobs):
    return {j['id']:j['due_hour']-j['remaining_hours'] for j in jobs}

def production_batch_minimum_gap(batches):
    return {b['id']:max(0,b['minimum']-b['planned']) for b in batches}

def quality_nonconformance_value(defects):
    return sum(d['qty']*d['unit_cost'] for d in defects)

def quality_sampling_acceptance(samples,limit):
    return [s['id'] for s in samples if s['defects']<=limit]

def measurement_pair_difference(reference,observed):
    return [round(b-a,6) for a,b in zip(reference,observed)]

def sample_retest_due(samples,today):
    return [s['id'] for s in samples if s['retest']<=today and not s['completed']]

def audit_finding_recurrence(findings):
    return sorted(k for k,v in Counter(f['control'] for f in findings).items() if v>1)

def document_distribution_gap(docs):
    return {d['id']:sorted(set(d['required'])-set(d['sent'])) for d in docs}

def account_service_owner_review(accounts):
    return [a['id'] for a in accounts if a['type']=='service' and not a.get('owner')]

def backup_incremental_ratio(full,incremental):
    return sum(incremental)/full

def data_cross_field_consistency(rows):
    return [i for i,r in enumerate(rows) if r['end']<r['start']]

def staff_equipment_return(staff):
    return {s['id']:sorted(set(s['issued'])-set(s['returned'])) for s in staff if s['departed']}

def shift_weekly_cost_by_team(shifts):
    return {k:sum(s['hours']*s['rate'] for s in shifts if s['team']==k) for k in sorted({s['team'] for s in shifts})}

def training_assessment_gap(results,threshold):
    return [r['id'] for r in results if r['score']<threshold]

def event_registration_refund(registrations):
    return sum(r['paid']-r['fee'] for r in registrations if r['cancelled'])

def exhibit_crate_weight_limit(crates):
    return [c['id'] for c in crates if c['tare']+sum(c['weights'])>c['limit']]

def media_audio_channel_check(files,channels):
    return [f['id'] for f in files if f['channels']!=channels]

def translation_project_margin(jobs):
    return sum(j['revenue']-j['vendor_cost']-j['review_cost'] for j in jobs)

def print_binding_material(books,pages,thickness):
    return books*pages*thickness

def archive_record_index_gap(records):
    return [r['id'] for r in records if not r.get('index') and r['digitized']]

SPECS=[["purchase_order_line_balance",[[{"id":"A","ordered":20,"received":10,"cancelled":2}]],{"A":8}],["supplier_certificate_calendar",[[{"id":"A","certificate_end":"2026-02-01"}],"2026-01-01","2026-03-01"],["A"]],["purchase_volume_discount_gap",[80,100,10,0.1],{"remaining":20,"potential_saving":100}],["receipt_temperature_exception",[[{"id":"A","min":2,"max":8,"temperature":10}]],["A"]],["contract_obligation_owner",[[{"id":"A","owner":"T","done":False}]],{"T":["A"]}],["payment_duplicate_transaction",[[{"transaction":"X"},{"transaction":"X"}]],["X"]],["invoice_service_period_overlap",[[{"id":"A","contract":"X","start":1,"end":3},{"id":"B","contract":"X","start":2,"end":4}]],[["A","B"]]],["expense_currency_receipt_total",[[{"amount":20,"currency":"USD"}],{"USD":0.9}],18],["budget_fixed_variable_split",[[{"type":"fixed","amount":10},{"type":"variable","amount":5}]],{"fixed":10,"variable":5}],["cash_minimum_balance_dates",[[{"date":"2026-01-01","amount":-30}],100,80],["2026-01-01"]],["customer_unfulfilled_credit",[[{"id":"A","balance":10,"expires":"2026-01-01"}],"2026-01-02"],["A"]],["customer_order_channel_mix",[[{"channel":"web"},{"channel":"store"}]],{"web":1,"store":1}],["lead_pipeline_weighted_age",[[{"age":10,"value":100},{"age":20,"value":100}]],15],["campaign_cost_per_qualified_lead",[100,[{"qualified":True},{"qualified":False}]],100],["subscription_seat_overage",[[{"id":"A","used":12,"included":10,"rate":5}]],{"A":10}],["service_contract_visit_balance",[[{"id":"A","included":10,"used":4}]],{"A":6}],["technician_daily_distance_limit",[[{"id":"A","legs":[40,50]}],80],["A"]],["equipment_inspection_evidence",[[{"id":"A","inspected":True}]],["A"]],["maintenance_shutdown_window",[[{"id":"A","duration":2,"shutdown":True}],3],["A"]],["energy_meter_reading_reconcile",[100,[40,50]],10],["water_filter_replacement_cost",[[{"annual_changes":4,"unit_cost":20}]],80],["waste_pickup_invoice_check",[[{"id":"A","billed":30,"kg":100}],0.2],{"A":10}],["recycling_storage_days",[100,40,20],3],["warehouse_pick_batch_group",[[{"id":"A","zone":"Z"},{"id":"B","zone":"Z"}]],{"Z":["A","B"]}],["warehouse_oversize_location",[[{"id":"A","dimensions":[2,3,4]}],[{"id":"L","dimensions":[3,3,5]}]],{"A":["L"]}],["shipment_dispatch_batch",[[{"id":"A","ready":True,"hour":10}],12],["A"]],["delivery_partial_quantity",[[{"id":"A","ordered":10,"delivered":6}]],{"A":4}],["inventory_count_frequency_cost",[[{"counts":4,"minutes":15,"hourly":20}]],20],["production_order_due_slack",[[{"id":"A","due_hour":10,"remaining_hours":7}]],{"A":3}],["production_batch_minimum_gap",[[{"id":"A","minimum":100,"planned":80}]],{"A":20}],["quality_nonconformance_value",[[{"qty":3,"unit_cost":20}]],60],["quality_sampling_acceptance",[[{"id":"A","defects":1}],2],["A"]],["measurement_pair_difference",[[10,20],[12,19]],[2,-1]],["sample_retest_due",[[{"id":"A","retest":"2026-01-01","completed":False}],"2026-01-02"],["A"]],["audit_finding_recurrence",[[{"control":"A"},{"control":"A"}]],["A"]],["document_distribution_gap",[[{"id":"A","required":["X","Y"],"sent":["X"]}]],{"A":["Y"]}],["account_service_owner_review",[[{"id":"A","type":"service"}]],["A"]],["backup_incremental_ratio",[100,[10,20]],0.3],["data_cross_field_consistency",[[{"start":3,"end":2},{"start":1,"end":2}]],[0]],["staff_equipment_return",[[{"id":"A","issued":["X","Y"],"returned":["X"],"departed":True}]],{"A":["Y"]}],["shift_weekly_cost_by_team",[[{"team":"A","hours":5,"rate":20}]],{"A":100}],["training_assessment_gap",[[{"id":"A","score":60}],70],["A"]],["event_registration_refund",[[{"paid":100,"fee":10,"cancelled":True}]],90],["exhibit_crate_weight_limit",[[{"id":"A","tare":10,"weights":[30,40],"limit":70}]],["A"]],["media_audio_channel_check",[[{"id":"A","channels":1}],2],["A"]],["translation_project_margin",[[{"revenue":100,"vendor_cost":50,"review_cost":10}]],40],["print_binding_material",[10,100,0.1],100],["archive_record_index_gap",[[{"id":"A","digitized":True}]],["A"]]]
