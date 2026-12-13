from datetime import date
from collections import Counter
import math
def purchase_order_currency_totals(orders):
    return {k:sum(o['amount'] for o in orders if o['currency']==k) for k in sorted({o['currency'] for o in orders})}

def supplier_unresolved_dispute_value(disputes):
    return sum(d['amount'] for d in disputes if not d['closed'])

def purchase_delivery_week_group(orders):
    return {k:[o['id'] for o in orders if o['week']==k] for k in sorted({o['week'] for o in orders})}

def receipt_weight_tolerance(receipts,tolerance):
    return [r['id'] for r in receipts if abs(r['actual']-r['expected'])>tolerance]

def contract_milestone_payment_queue(milestones):
    return [m['id'] for m in milestones if m['accepted'] and not m['paid']]

def payment_refund_fee_loss(refunds):
    return sum(r['original_fee']-r['returned_fee'] for r in refunds)

def invoice_credit_note_reference_gap(notes,invoices):
    return [n['id'] for n in notes if n['invoice'] not in invoices]

def expense_receipt_date_mismatch(claims):
    return [c['id'] for c in claims if c['claim_date']<c['receipt_date']]

def budget_project_completion_forecast(spent,progress):
    return spent/progress

def cash_bank_transfer_pair_gap(transfers):
    return [t['id'] for t in transfers if t['sent']!=t['received']]

def customer_order_minimum_gap(orders,minimum):
    return {o['id']:max(0,minimum-o['total']) for o in orders}

def customer_service_channel_cost(tickets,rates):
    return sum(rates[t['channel']]*t['minutes'] for t in tickets)

def lead_reactivation_queue(leads,today,days):
    return [l['id'] for l in leads if l['status']=='dormant' and (date.fromisoformat(today)-date.fromisoformat(l['last_contact'])).days>=days]

def campaign_budget_hourly_pacing(budget,hours,elapsed,spent):
    return round(spent-budget*elapsed/hours,2)

def subscription_usage_credit_balance(accounts):
    return {a['id']:a['credits']-sum(a['usage']) for a in accounts}

def service_job_acceptance_gap(jobs):
    return [j['id'] for j in jobs if j['finished'] and not j['accepted']]

def technician_route_start_gap(routes):
    return [r['id'] for r in routes if r['actual_start']>r['planned_start']]

def equipment_operating_cost_per_hour(assets):
    return {a['id']:(a['energy']+a['maintenance'])/a['hours'] for a in assets}

def maintenance_work_order_priority_age(orders):
    return [o['id'] for o in sorted(orders,key=lambda o:(-o['priority'],-o['age'])) if not o['closed']]

def energy_equipment_idle_cost(devices,rate):
    return sum(d['idle_kw']*d['idle_hours']*rate for d in devices)

def water_daily_capacity_shortfall(demand,capacity):
    return [max(0,d-capacity) for d in demand]

def waste_container_label_gap(bins):
    return [b['id'] for b in bins if b['label']!=b['material']]

def recycling_material_collection_target(actual,target):
    return {k:max(0,v-actual.get(k,0)) for k,v in target.items()}

def warehouse_pick_order_weight(orders):
    return {o['id']:sum(l['qty']*l['weight'] for l in o['lines']) for o in orders}

def warehouse_bin_label_duplicate(bins):
    return sorted(k for k,v in Counter(b['label'] for b in bins).items() if v>1)

def shipment_carrier_cutoff_gap(shipments):
    return [s['id'] for s in shipments if s['ready_hour']>s['cutoff']]

def delivery_order_stop_consolidation(orders):
    return {k:[o['id'] for o in orders if o['address']==k] for k in sorted({o['address'] for o in orders})}

def inventory_reorder_supplier_batch(items):
    return {i['id']:math.ceil(max(0,i['target']-i['stock'])/i['pack'])*i['pack'] for i in items}

def production_batch_setup_hours(batches):
    return sum(b['setup'] for i,b in enumerate(batches) if i==0 or b['tool']!=batches[i-1]['tool'])

def production_material_cost_by_order(orders):
    return {o['id']:sum(m['qty']*m['cost'] for m in o['materials']) for o in orders}

def quality_defect_batch_concentration(defects):
    return max(Counter(d['batch'] for d in defects).values())/len(defects)

def quality_release_document_gap(lots):
    return [l['id'] for l in lots if l['released'] and not l['certificate']]

def measurement_sensor_pair_alert(pairs,limit):
    return [p['id'] for p in pairs if abs(p['a']-p['b'])>limit]

def sample_collection_schedule_gap(samples):
    return [s['id'] for s in samples if s['actual_hour']>s['planned_hour']]

def audit_control_exception_value(exceptions):
    return sum(e['exposure'] for e in exceptions if not e['resolved'])

def document_retention_category_gap(docs,policies):
    return [d['id'] for d in docs if d['category'] not in policies]

def account_last_login_age(accounts,today):
    return {a['id']:(date.fromisoformat(today)-date.fromisoformat(a['last_login'])).days for a in accounts}

def backup_storage_tier_allocation(files):
    return {k:sum(f['gb'] for f in files if f['tier']==k) for k in sorted({f['tier'] for f in files})}

def data_case_insensitive_collision(values):
    return sorted(k for k in {v.lower() for v in values} if len({v for v in values if v.lower()==k})>1)

def staff_onboarding_equipment_gap(staff):
    return {s['id']:sorted(set(s['required'])-set(s['issued'])) for s in staff}

def shift_daily_role_coverage(shifts,required):
    return {k:max(0,v-sum(s['count'] for s in shifts if s['role']==k)) for k,v in required.items()}

def training_assessment_score_change(results):
    return {r['id']:r['after']-r['before'] for r in results}

def event_ticket_scan_duplicate(scans):
    return sorted(k for k,v in Counter(s['ticket'] for s in scans).items() if v>1)

def exhibit_object_location_history_gap(objects):
    return [o['id'] for o in objects if not o['locations']]

def media_audio_sample_rate_check(files,target):
    return [f['id'] for f in files if f['sample_rate']!=target]

def translation_source_revision_queue(jobs):
    return [j['id'] for j in jobs if j['source_version']!=j['translated_version']]

def print_binding_batch_capacity(books,capacity):
    return math.ceil(books/capacity)

def archive_request_priority_queue(requests):
    return [r['id'] for r in sorted(requests,key=lambda r:(-r['priority'],r['created'])) if not r['fulfilled']]

SPECS=[["purchase_order_currency_totals",[[{"currency":"EUR","amount":10}]],{"EUR":10}],["supplier_unresolved_dispute_value",[[{"amount":50,"closed":False}]],50],["purchase_delivery_week_group",[[{"id":"A","week":"W1"}]],{"W1":["A"]}],["receipt_weight_tolerance",[[{"id":"A","actual":110,"expected":100}],5],["A"]],["contract_milestone_payment_queue",[[{"id":"A","accepted":True,"paid":False}]],["A"]],["payment_refund_fee_loss",[[{"original_fee":5,"returned_fee":2}]],3],["invoice_credit_note_reference_gap",[[{"id":"A","invoice":"X"}],["Y"]],["A"]],["expense_receipt_date_mismatch",[[{"id":"A","claim_date":"2026-01-01","receipt_date":"2026-01-02"}]],["A"]],["budget_project_completion_forecast",[400,0.5],800],["cash_bank_transfer_pair_gap",[[{"id":"A","sent":100,"received":90}]],["A"]],["customer_order_minimum_gap",[[{"id":"A","total":30}],50],{"A":20}],["customer_service_channel_cost",[[{"channel":"phone","minutes":10}],{"phone":2}],20],["lead_reactivation_queue",[[{"id":"A","status":"dormant","last_contact":"2026-01-01"}],"2026-02-01",30],["A"]],["campaign_budget_hourly_pacing",[100,10,5,60],10],["subscription_usage_credit_balance",[[{"id":"A","credits":100,"usage":[20,30]}]],{"A":50}],["service_job_acceptance_gap",[[{"id":"A","finished":True,"accepted":False}]],["A"]],["technician_route_start_gap",[[{"id":"A","actual_start":10,"planned_start":9}]],["A"]],["equipment_operating_cost_per_hour",[[{"id":"A","energy":100,"maintenance":50,"hours":30}]],{"A":5}],["maintenance_work_order_priority_age",[[{"id":"A","priority":1,"age":10,"closed":False},{"id":"B","priority":2,"age":1,"closed":False}]],["B","A"]],["energy_equipment_idle_cost",[[{"idle_kw":2,"idle_hours":5}],0.2],2],["water_daily_capacity_shortfall",[[10,20,30],20],[0,0,10]],["waste_container_label_gap",[[{"id":"A","label":"paper","material":"glass"}]],["A"]],["recycling_material_collection_target",[{"A":10},{"A":20,"B":5}],{"A":10,"B":5}],["warehouse_pick_order_weight",[[{"id":"A","lines":[{"qty":3,"weight":2}]}]],{"A":6}],["warehouse_bin_label_duplicate",[[{"label":"X"},{"label":"X"}]],["X"]],["shipment_carrier_cutoff_gap",[[{"id":"A","ready_hour":15,"cutoff":14}]],["A"]],["delivery_order_stop_consolidation",[[{"id":"A","address":"X"},{"id":"B","address":"X"}]],{"X":["A","B"]}],["inventory_reorder_supplier_batch",[[{"id":"A","target":20,"stock":7,"pack":5}]],{"A":15}],["production_batch_setup_hours",[[{"tool":"A","setup":2},{"tool":"A","setup":2},{"tool":"B","setup":3}]],5],["production_material_cost_by_order",[[{"id":"A","materials":[{"qty":3,"cost":4}]}]],{"A":12}],["quality_defect_batch_concentration",[[{"batch":"A"},{"batch":"A"},{"batch":"B"},{"batch":"B"}]],0.5],["quality_release_document_gap",[[{"id":"A","released":True,"certificate":""}]],["A"]],["measurement_sensor_pair_alert",[[{"id":"A","a":10,"b":15}],3],["A"]],["sample_collection_schedule_gap",[[{"id":"A","actual_hour":10,"planned_hour":9}]],["A"]],["audit_control_exception_value",[[{"exposure":100,"resolved":False}]],100],["document_retention_category_gap",[[{"id":"A","category":"X"}],["Y"]],["A"]],["account_last_login_age",[[{"id":"A","last_login":"2026-01-01"}],"2026-01-05"],{"A":4}],["backup_storage_tier_allocation",[[{"tier":"cold","gb":10}]],{"cold":10}],["data_case_insensitive_collision",[["A","a","B"]],["a"]],["staff_onboarding_equipment_gap",[[{"id":"A","required":["X","Y"],"issued":["X"]}]],{"A":["Y"]}],["shift_daily_role_coverage",[[{"role":"A","count":2}],{"A":3,"B":1}],{"A":1,"B":1}],["training_assessment_score_change",[[{"id":"A","after":80,"before":50}]],{"A":30}],["event_ticket_scan_duplicate",[[{"ticket":"X"},{"ticket":"X"}]],["X"]],["exhibit_object_location_history_gap",[[{"id":"A","locations":[]}]],["A"]],["media_audio_sample_rate_check",[[{"id":"A","sample_rate":44100}],48000],["A"]],["translation_source_revision_queue",[[{"id":"A","source_version":2,"translated_version":1}]],["A"]],["print_binding_batch_capacity",[250,100],3],["archive_request_priority_queue",[[{"id":"A","priority":1,"created":1,"fulfilled":False},{"id":"B","priority":2,"created":2,"fulfilled":False}]],["B","A"]]]
