from datetime import date
from collections import Counter
import math
def purchase_supplier_split(qty,capacities):
    return {k:min(v,max(0,qty-sum(list(capacities.values())[:i]))) for i,(k,v) in enumerate(capacities.items())}

def supplier_delivery_penalty(orders,rate):
    return sum(max(0,o['late_days'])*rate for o in orders)

def purchase_price_ceiling(quotes,ceiling):
    return [q['id'] for q in quotes if q['price']>ceiling]

def receipt_serial_reconcile(expected,received):
    return {'missing':sorted(set(expected)-set(received)),'extra':sorted(set(received)-set(expected))}

def contract_notice_days(contracts,today):
    return {c['id']:(date.fromisoformat(c['end'])-date.fromisoformat(today)).days-c['notice'] for c in contracts}

def payment_processor_reconcile(gross,fees,settled):
    return gross-fees-settled

def invoice_missing_delivery_proof(invoices):
    return [i['id'] for i in invoices if i['requires_proof'] and not i.get('proof')]

def expense_cost_center_gap(expenses):
    return [e['id'] for e in expenses if not e.get('center')]

def budget_rolling_variance(planned,actual):
    return [sum(actual[:i])-sum(planned[:i]) for i in range(1,len(planned)+1)]

def cash_foreign_denomination_value(notes,rates):
    return sum(n['count']*n['value']*rates[n['currency']] for n in notes)

def customer_credit_utilization(accounts):
    return {a['id']:a['used']/a['limit'] for a in accounts}

def customer_order_cancel_reasons(orders):
    return dict(Counter(o['reason'] for o in orders if o['cancelled']))

def lead_contact_window(leads,hour):
    return [l['id'] for l in leads if l['start']<=hour<l['end']]

def campaign_budget_reallocation(channels,total):
    return {c['id']:round(total*c['score']/sum(x['score'] for x in channels),2) for c in channels}

def subscription_discount_expiry(plans,today):
    return [p['id'] for p in plans if p['discount']>0 and p['discount_end']<=today]

def service_unbilled_work(jobs):
    return sum(j['hours']*j['rate'] for j in jobs if j['done'] and not j['billed'])

def technician_vehicle_assignment_gap(jobs,vehicles):
    return [j['id'] for j in jobs if j['tech'] not in vehicles]

def equipment_utilization_by_location(assets):
    return {k:sum(a['used'] for a in assets if a['location']==k)/sum(a['available'] for a in assets if a['location']==k) for k in sorted({a['location'] for a in assets})}

def maintenance_service_cost_variance(jobs):
    return {j['id']:j['actual']-j['estimate'] for j in jobs}

def energy_weekly_peak_demand(readings):
    return {k:max(r['kw'] for r in readings if r['week']==k) for k in sorted({r['week'] for r in readings})}

def water_usage_per_batch(batches):
    return {b['id']:b['litres']/b['units'] for b in batches}

def waste_segregation_audit(bins):
    return [b['id'] for b in bins if any(x!=b['type'] for x in b['contents'])]

def recycling_bale_count(weight,bale_capacity):
    return math.ceil(weight/bale_capacity)

def warehouse_relocation_distance(moves):
    return sum(abs(m['from_x']-m['to_x'])+abs(m['from_y']-m['to_y']) for m in moves)

def warehouse_dock_booking_overlap(bookings):
    return [[a['id'],b['id']] for i,a in enumerate(bookings) for b in bookings[i+1:] if a['dock']==b['dock'] and a['start']<b['end'] and b['start']<a['end']]

def shipment_temperature_log_gap(shipments):
    return [s['id'] for s in shipments if s['cold'] and not s['readings']]

def delivery_route_cost_per_stop(routes):
    return {r['id']:r['cost']/r['stops'] for r in routes}

def inventory_reservation_expiry(reservations,today):
    return [r['id'] for r in reservations if r['expires']<=today and not r['fulfilled']]

def production_component_substitution(requirements,stock,alternatives):
    return {k:[a for a in alternatives.get(k,[]) if stock.get(a,0)>=v] for k,v in requirements.items() if stock.get(k,0)<v}

def production_hourly_output_gap(hours,target):
    return [max(0,target-v) for v in hours]

def quality_inspection_failure_cost(checks):
    return sum(c['retest_cost'] for c in checks if not c['passed'])

def quality_lot_release_time(lots):
    return {l['id']:l['released_hour']-l['received_hour'] for l in lots}

def measurement_repeat_count_gap(measurements,required):
    return {k:max(0,required-v) for k,v in Counter(m['sample'] for m in measurements).items()}

def sample_storage_temperature_alert(samples):
    return [s['id'] for s in samples if any(not s['min']<=t<=s['max'] for t in s['readings'])]

def audit_remediation_budget(findings):
    return sum(f['cost'] for f in findings if not f['closed'])

def document_signature_sequence(docs):
    return [d['id'] for d in docs if d['signed']!=d['required'][:len(d['signed'])]]

def account_orphan_permission(permissions,accounts):
    return [p['id'] for p in permissions if p['account'] not in accounts]

def backup_offsite_copy_gap(systems):
    return [s['id'] for s in systems if s['required'] and not s['offsite']]

def data_lookup_reference_gap(rows,valid):
    return [i for i,r in enumerate(rows) if r['ref'] not in valid]

def staff_training_hours_balance(staff,target):
    return {s['id']:max(0,target-s['hours']) for s in staff}

def shift_split_interval(shifts):
    return {s['id']:s['second_start']-s['first_end'] for s in shifts}

def training_instructor_load(sessions):
    return {k:sum(s['hours'] for s in sessions if s['instructor']==k) for k in sorted({s['instructor'] for s in sessions})}

def event_waitlist_promotion(waiting,cancelled):
    return waiting[:cancelled]

def exhibit_condition_change(objects):
    return [o['id'] for o in objects if o['arrival_condition']!=o['departure_condition']]

def media_caption_duration_gap(clips):
    return {c['id']:max(0,c['duration']-sum(c['caption_lengths'])) for c in clips}

def translation_delivery_batch(jobs,deadline):
    return [j['id'] for j in jobs if j['due']<=deadline and j['reviewed']]

def print_paper_stock_gap(jobs,stock):
    return max(0,sum(j['sheets'] for j in jobs)-stock)

def archive_retrieval_service_level(requests,limit):
    return sum(r['hours']<=limit for r in requests)/len(requests)

SPECS=[["purchase_supplier_split",[15,{"A":10,"B":10}],{"A":10,"B":5}],["supplier_delivery_penalty",[[{"late_days":3},{"late_days":-1}],10],30],["purchase_price_ceiling",[[{"id":"A","price":12}],10],["A"]],["receipt_serial_reconcile",[["A","B"],["B","C"]],{"missing":["A"],"extra":["C"]}],["contract_notice_days",[[{"id":"A","end":"2026-02-01","notice":10}],"2026-01-01"],{"A":21}],["payment_processor_reconcile",[100,5,90],5],["invoice_missing_delivery_proof",[[{"id":"A","requires_proof":True}]],["A"]],["expense_cost_center_gap",[[{"id":"A"}]],["A"]],["budget_rolling_variance",[[10,20],[12,18]],[2,0]],["cash_foreign_denomination_value",[[{"count":2,"value":10,"currency":"EUR"}],{"EUR":1}],20],["customer_credit_utilization",[[{"id":"A","used":40,"limit":100}]],{"A":0.4}],["customer_order_cancel_reasons",[[{"cancelled":True,"reason":"stock"}]],{"stock":1}],["lead_contact_window",[[{"id":"A","start":9,"end":12}],10],["A"]],["campaign_budget_reallocation",[[{"id":"A","score":1},{"id":"B","score":3}],100],{"A":25,"B":75}],["subscription_discount_expiry",[[{"id":"A","discount":5,"discount_end":"2026-01-01"}],"2026-01-02"],["A"]],["service_unbilled_work",[[{"hours":2,"rate":50,"done":True,"billed":False}]],100],["technician_vehicle_assignment_gap",[[{"id":"A","tech":"T"}],{}],["A"]],["equipment_utilization_by_location",[[{"location":"A","used":5,"available":10}]],{"A":0.5}],["maintenance_service_cost_variance",[[{"id":"A","actual":120,"estimate":100}]],{"A":20}],["energy_weekly_peak_demand",[[{"week":"A","kw":5},{"week":"A","kw":7}]],{"A":7}],["water_usage_per_batch",[[{"id":"A","litres":100,"units":20}]],{"A":5}],["waste_segregation_audit",[[{"id":"A","type":"paper","contents":["paper","glass"]}]],["A"]],["recycling_bale_count",[250,100],3],["warehouse_relocation_distance",[[{"from_x":0,"to_x":3,"from_y":1,"to_y":5}]],7],["warehouse_dock_booking_overlap",[[{"id":"A","dock":"D","start":1,"end":3},{"id":"B","dock":"D","start":2,"end":4}]],[["A","B"]]],["shipment_temperature_log_gap",[[{"id":"A","cold":True,"readings":[]}]],["A"]],["delivery_route_cost_per_stop",[[{"id":"A","cost":100,"stops":5}]],{"A":20}],["inventory_reservation_expiry",[[{"id":"A","expires":"2026-01-01","fulfilled":False}],"2026-01-02"],["A"]],["production_component_substitution",[{"A":5},{"A":2,"B":10},{"A":["B"]}],{"A":["B"]}],["production_hourly_output_gap",[[8,12,5],10],[2,0,5]],["quality_inspection_failure_cost",[[{"passed":False,"retest_cost":20}]],20],["quality_lot_release_time",[[{"id":"A","released_hour":10,"received_hour":3}]],{"A":7}],["measurement_repeat_count_gap",[[{"sample":"A"},{"sample":"A"}],3],{"A":1}],["sample_storage_temperature_alert",[[{"id":"A","min":2,"max":8,"readings":[4,9]}]],["A"]],["audit_remediation_budget",[[{"cost":100,"closed":False}]],100],["document_signature_sequence",[[{"id":"A","signed":["B"],"required":["A","B"]}]],["A"]],["account_orphan_permission",[[{"id":"A","account":"X"}],["Y"]],["A"]],["backup_offsite_copy_gap",[[{"id":"A","required":True,"offsite":False}]],["A"]],["data_lookup_reference_gap",[[{"ref":"A"},{"ref":"B"}],["A"]],[1]],["staff_training_hours_balance",[[{"id":"A","hours":5}],10],{"A":5}],["shift_split_interval",[[{"id":"A","second_start":14,"first_end":12}]],{"A":2}],["training_instructor_load",[[{"instructor":"A","hours":3}]],{"A":3}],["event_waitlist_promotion",[["A","B","C"],2],["A","B"]],["exhibit_condition_change",[[{"id":"A","arrival_condition":"good","departure_condition":"marked"}]],["A"]],["media_caption_duration_gap",[[{"id":"A","duration":10,"caption_lengths":[3,4]}]],{"A":3}],["translation_delivery_batch",[[{"id":"A","due":"2026-01-01","reviewed":True}],"2026-01-02"],["A"]],["print_paper_stock_gap",[[{"sheets":100},{"sheets":50}],120],30],["archive_retrieval_service_level",[[{"hours":2},{"hours":8}],4],0.5]]
