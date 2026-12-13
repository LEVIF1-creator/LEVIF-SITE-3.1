from datetime import date
from collections import Counter
import math
def purchase_discount_net(price,qty,discount):
    return round(price*qty*(1-discount),2)

def supplier_unconfirmed_orders(orders):
    return [o['id'] for o in orders if not o['confirmed']]

def purchase_currency_variance(amount,planned,actual):
    return round(amount*(actual-planned),2)

def receipt_missing_certificate(receipts):
    return [r['id'] for r in receipts if r['required'] and not r['certificate']]

def contract_retention_release(amount,rate,accepted):
    return round(amount*rate,2) if accepted else 0

def payment_unmatched_reference(payments,refs):
    return [p['id'] for p in payments if p['ref'] not in refs]

def invoice_quantity_variance(lines):
    return {l['id']:l['billed']-l['received'] for l in lines}

def expense_daily_allowance(days,rate,claimed):
    return max(0,days*rate-claimed)

def budget_quarter_allocation(annual,weights):
    return [round(annual*w/sum(weights),2) for w in weights]

def cash_receipt_sequence_gap(numbers):
    return sorted(set(range(min(numbers),max(numbers)+1))-set(numbers))

def customer_order_interval(dates):
    return [(date.fromisoformat(b)-date.fromisoformat(a)).days for a,b in zip(sorted(dates),sorted(dates)[1:])]

def customer_refund_balance(orders):
    return sum(o['refund_due']-o['refunded'] for o in orders)

def lead_qualification_gap(leads,fields):
    return {l['id']:[f for f in fields if not l.get(f)] for l in leads}

def campaign_frequency_cap(users,cap):
    return [u['id'] for u in users if u['impressions']>cap]

def subscription_trial_expiry(trials,today):
    return [t['id'] for t in trials if t['end']<=today and not t['converted']]

def service_billable_ratio(billable,total):
    return billable/total

def technician_job_skill_gap(jobs,skills):
    return {j['id']:sorted(set(j['required'])-set(skills.get(j['tech'],[]))) for j in jobs}

def equipment_replacement_reserve(assets):
    return sum(a['replacement_cost']/a['remaining_years'] for a in assets)

def maintenance_ticket_age(tickets,today):
    return {t['id']:(date.fromisoformat(today)-date.fromisoformat(t['opened'])).days for t in tickets if not t['resolved']}

def energy_offpeak_share(peak,offpeak):
    return offpeak/(peak+offpeak)

def water_flow_variance(expected,actual):
    return actual-expected

def waste_container_replacement(bins):
    return [b['id'] for b in bins if b['damaged'] and not b['replaced']]

def recycling_material_purity(total,contaminants):
    return (total-contaminants)/total

def warehouse_location_capacity_gap(locations):
    return {l['id']:max(0,l['reserved']-l['capacity']) for l in locations}

def warehouse_crossdock_queue(receipts):
    return [r['id'] for r in receipts if r['crossdock'] and not r['loaded']]

def shipment_insurance_premium(value,rate,minimum):
    return max(minimum,round(value*rate,2))

def delivery_zone_surcharge(orders,rates):
    return sum(rates.get(o['zone'],0) for o in orders)

def inventory_lot_cost_spread(lots):
    return max(l['cost'] for l in lots)-min(l['cost'] for l in lots)

def production_material_yield(input_qty,good_qty):
    return good_qty/input_qty

def production_setup_queue(jobs):
    return sorted(jobs,key=lambda j:(j['tool'],j['due']))

def quality_repeat_defect_alert(defects,threshold):
    return sorted(k for k,v in Counter(d['code'] for d in defects).items() if v>=threshold)

def quality_inspection_labor(checks):
    return sum(c['minutes']*c['inspectors']/60 for c in checks)

def measurement_zero_drift(readings):
    return readings[-1]-readings[0]

def sample_custody_missing_signature(transfers):
    return [t['id'] for t in transfers if not t['signed']]

def audit_control_test_gap(controls):
    return [c['id'] for c in controls if c['required'] and not c['tested']]

def document_review_workload(docs):
    return dict(Counter(d['reviewer'] for d in docs if not d['approved']))

def account_license_utilization(licenses):
    return {l['id']:l['used']/l['purchased'] for l in licenses}

def backup_recovery_time_gap(systems):
    return {s['id']:max(0,s['actual']-s['target']) for s in systems}

def data_category_normalization(values,mapping):
    return [mapping.get(v.strip().lower(),v.strip()) for v in values]

def staff_leave_overlap(requests):
    return [[a['id'],b['id']] for i,a in enumerate(requests) for b in requests[i+1:] if a['team']==b['team'] and a['start']<=b['end'] and b['start']<=a['end']]

def shift_handover_gap(shifts):
    return [s['id'] for s in shifts if s['handover_required'] and not s['handover_done']]

def training_course_completion(courses):
    return {c['id']:c['completed']/c['enrolled'] for c in courses}

def event_ticket_revenue_by_type(tickets):
    return {k:sum(t['price'] for t in tickets if t['type']==k) for k in sorted({t['type'] for t in tickets})}

def exhibit_label_missing(objects):
    return [o['id'] for o in objects if not o.get('label')]

def media_resolution_inventory(files):
    return dict(Counter(str(f['width'])+'x'+str(f['height']) for f in files))

def translation_word_count_variance(source,target):
    return target-source

def print_job_queue_minutes(jobs):
    return sum(j['setup']+j['copies']/j['speed'] for j in jobs)

def archive_container_move_plan(boxes,destination):
    return [{'id':b['id'],'from':b['location'],'to':destination} for b in boxes if b['location']!=destination]

SPECS=[["purchase_discount_net",[10,5,0.1],45],["supplier_unconfirmed_orders",[[{"id":"A","confirmed":False}]],["A"]],["purchase_currency_variance",[100,1,1.1],10],["receipt_missing_certificate",[[{"id":"A","required":True,"certificate":""}]],["A"]],["contract_retention_release",[1000,0.05,True],50],["payment_unmatched_reference",[[{"id":"A","ref":"X"}],["Y"]],["A"]],["invoice_quantity_variance",[[{"id":"A","billed":10,"received":8}]],{"A":2}],["expense_daily_allowance",[3,50,100],50],["budget_quarter_allocation",[100,[1,1,2,1]],[20,20,40,20]],["cash_receipt_sequence_gap",[[10,12]],[11]],["customer_order_interval",[["2026-01-01","2026-01-04"]],[3]],["customer_refund_balance",[[{"refund_due":30,"refunded":10}]],20],["lead_qualification_gap",[[{"id":"A","name":"X"}],["name","budget"]],{"A":["budget"]}],["campaign_frequency_cap",[[{"id":"A","impressions":8}],5],["A"]],["subscription_trial_expiry",[[{"id":"A","end":"2026-01-01","converted":False}],"2026-01-02"],["A"]],["service_billable_ratio",[30,40],0.75],["technician_job_skill_gap",[[{"id":"A","tech":"T","required":["X","Y"]}],{"T":["X"]}],{"A":["Y"]}],["equipment_replacement_reserve",[[{"replacement_cost":1000,"remaining_years":5}]],200],["maintenance_ticket_age",[[{"id":"A","opened":"2026-01-01","resolved":False}],"2026-01-04"],{"A":3}],["energy_offpeak_share",[60,40],0.4],["water_flow_variance",[10,12],2],["waste_container_replacement",[[{"id":"A","damaged":True,"replaced":False}]],["A"]],["recycling_material_purity",[100,5],0.95],["warehouse_location_capacity_gap",[[{"id":"A","reserved":12,"capacity":10}]],{"A":2}],["warehouse_crossdock_queue",[[{"id":"A","crossdock":True,"loaded":False}]],["A"]],["shipment_insurance_premium",[1000,0.01,5],10],["delivery_zone_surcharge",[[{"zone":"A"},{"zone":"B"}],{"A":5}],5],["inventory_lot_cost_spread",[[{"cost":10},{"cost":13}]],3],["production_material_yield",[100,85],0.85],["production_setup_queue",[[{"tool":"B","due":1},{"tool":"A","due":2}]],[{"tool":"A","due":2},{"tool":"B","due":1}]],["quality_repeat_defect_alert",[[{"code":"A"},{"code":"A"}],2],["A"]],["quality_inspection_labor",[[{"minutes":30,"inspectors":2}]],1],["measurement_zero_drift",[[0,0.1,0.2]],0.2],["sample_custody_missing_signature",[[{"id":"A","signed":False}]],["A"]],["audit_control_test_gap",[[{"id":"A","required":True,"tested":False}]],["A"]],["document_review_workload",[[{"reviewer":"A","approved":False}]],{"A":1}],["account_license_utilization",[[{"id":"A","used":5,"purchased":10}]],{"A":0.5}],["backup_recovery_time_gap",[[{"id":"A","actual":5,"target":3}]],{"A":2}],["data_category_normalization",[[" A ","b"],{"a":"Alpha"}],["Alpha","b"]],["staff_leave_overlap",[[{"id":"A","team":"T","start":1,"end":3},{"id":"B","team":"T","start":2,"end":4}]],[["A","B"]]],["shift_handover_gap",[[{"id":"A","handover_required":True,"handover_done":False}]],["A"]],["training_course_completion",[[{"id":"A","completed":8,"enrolled":10}]],{"A":0.8}],["event_ticket_revenue_by_type",[[{"type":"VIP","price":50}]],{"VIP":50}],["exhibit_label_missing",[[{"id":"A"}]],["A"]],["media_resolution_inventory",[[{"width":1920,"height":1080}]],{"1920x1080":1}],["translation_word_count_variance",[100,120],20],["print_job_queue_minutes",[[{"setup":5,"copies":100,"speed":20}]],10],["archive_container_move_plan",[[{"id":"A","location":"X"}],"Y"],[{"id":"A","from":"X","to":"Y"}]]]
