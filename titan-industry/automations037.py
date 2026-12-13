from datetime import date
from collections import Counter
import math
def purchase_landed_unit_cost(price,freight,duty,qty):
    return round((price+freight+duty)/qty,2)

def supplier_order_acknowledgment_delay(orders):
    return {o['id']:o['ack_hour']-o['sent_hour'] for o in orders}

def purchase_order_line_cancellation(lines):
    return sum(l['cancelled']*l['price'] for l in lines)

def receipt_packaging_damage_queue(receipts):
    return [r['id'] for r in receipts if r['damaged_packaging'] and not r['reviewed']]

def contract_indexation_calendar(contracts,month):
    return [c['id'] for c in contracts if c['review_month']==month]

def payment_chargeback_reserve(payments,rate):
    return round(sum(p['amount'] for p in payments if p['disputable'])*rate,2)

def invoice_delivery_address_gap(invoices,orders):
    return [i['id'] for i in invoices if i['address']!=orders.get(i['order'])]

def expense_mileage_band(distance,bands):
    return round(sum(max(0,min(distance,b['end'])-b['start'])*b['rate'] for b in bands),2)

def budget_scenario_weighted_cost(scenarios):
    return sum(s['cost']*s['probability'] for s in scenarios)

def cash_bank_fee_breakdown(entries):
    return {k:sum(e['fee'] for e in entries if e['bank']==k) for k in sorted({e['bank'] for e in entries})}

def customer_order_fulfillment_latency(orders):
    return {o['id']:o['fulfilled_hour']-o['ordered_hour'] for o in orders}

def customer_product_warranty_queue(products,today):
    return [p['id'] for p in products if p['claim_open'] and p['warranty_end']>=today]

def lead_score_rule_matrix(leads,weights):
    return {l['id']:sum(weights.get(k,0) for k in l['signals']) for l in leads}

def campaign_creative_fatigue(creatives,threshold):
    return [c['id'] for c in creatives if c['previous_ctr']-c['current_ctr']>=threshold]

def subscription_billing_cycle_gap(accounts):
    return [a['id'] for a in accounts if a['expected_cycle']!=a['actual_cycle']]

def service_job_dependency_queue(jobs,completed):
    return [j['id'] for j in jobs if set(j['dependencies'])<=set(completed)]

def technician_daily_break_gap(shifts,minimum):
    return [s['id'] for s in shifts if sum(s['breaks'])<minimum]

def equipment_lease_cost_comparison(options):
    return min(options,key=lambda o:o['deposit']+o['monthly']*o['months'])['id']

def maintenance_repeat_fault_queue(faults,limit):
    return sorted(k for k,v in Counter(f['asset']+'|'+f['code'] for f in faults).items() if v>=limit)

def energy_consumption_weather_adjustment(actual,degree_days,reference):
    return round(actual*reference/degree_days,2)

def water_storage_overflow_projection(current,inflow,outflow,capacity):
    return max(0,current+inflow-outflow-capacity)

def waste_collection_vehicle_load(routes):
    return {r['id']:sum(r['weights'])/r['capacity'] for r in routes}

def recycling_material_price_exposure(stock,old,new):
    return sum(v*(new[k]-old[k]) for k,v in stock.items())

def warehouse_pick_face_refill(items):
    return {i['id']:min(i['reserve'],max(0,i['target']-i['face'])) for i in items}

def warehouse_loading_sequence(orders):
    return [o['id'] for o in sorted(orders,key=lambda o:(-o['stop'],o['id']))]

def shipment_carrier_claim_balance(claims):
    return {c['id']:c['claimed']-c['paid'] for c in claims}

def delivery_time_window_slack(stops):
    return {s['id']:s['latest']-s['arrival'] for s in stops}

def inventory_shelf_life_remaining(lots,today):
    return {l['id']:(date.fromisoformat(l['expiry'])-date.fromisoformat(today)).days for l in lots}

def production_batch_machine_fit(batches,machines):
    return {b['id']:[m['id'] for m in machines if m['capacity']>=b['qty'] and b['material'] in m['materials']] for b in batches}

def production_order_scrap_allowance(orders):
    return {o['id']:max(0,o['scrap']-o['allowed']) for o in orders}

def quality_inspection_record_gap(lots):
    return {l['id']:sorted(set(l['required'])-set(l['recorded'])) for l in lots}

def quality_rework_success_ratio(jobs):
    return sum(j['passed_after_rework'] for j in jobs)/len(jobs)

def measurement_absolute_error_mean(expected,actual):
    return sum(abs(a-b) for a,b in zip(expected,actual))/len(expected)

def sample_analysis_turnaround(samples):
    return {s['id']:s['result_hour']-s['received_hour'] for s in samples}

def audit_evidence_duplicate_hash(evidence):
    return sorted(k for k,v in Counter(e['hash'] for e in evidence).items() if v>1)

def document_expiry_owner_queue(docs,today):
    return {k:[d['id'] for d in docs if d['owner']==k and d['expires']<=today] for k in sorted({d['owner'] for d in docs})}

def account_role_assignment_gap(accounts,roles):
    return {a['id']:sorted(set(roles.get(a['job'],[]))-set(a['roles'])) for a in accounts}

def backup_bandwidth_window_fit(jobs,mbps,seconds):
    return [j['id'] for j in jobs if j['mb']*8/mbps<=seconds]

def data_duplicate_composite_key(rows,fields):
    return [list(k) for k,v in sorted(Counter(tuple(r[f] for f in fields) for r in rows).items()) if v>1]

def staff_probation_document_gap(staff):
    return [s['id'] for s in staff if s['reviewed'] and not s.get('report')]

def shift_weekly_rest_gap(staff,minimum):
    return {s['id']:max(0,minimum-max(s['rest_intervals'])) for s in staff}

def training_course_waiting_cost(courses):
    return sum(c['waiting']*c['unit_cost'] for c in courses)

def event_room_setup_turnaround(rooms):
    return {r['id']:r['next_start']-r['previous_end']-r['setup'] for r in rooms}

def exhibit_object_transport_cost(objects,rate):
    return sum(o['weight']*o['distance']*rate for o in objects)

def media_proxy_storage_estimate(minutes,mb_per_minute):
    return sum(minutes)*mb_per_minute

def translation_terminology_coverage(required,used):
    return len(set(required)&set(used))/len(set(required))

def print_job_deadline_slack(jobs):
    return {j['id']:j['due_hour']-j['setup_hours']-j['copies']/j['hourly_rate'] for j in jobs}

def archive_digitization_storage_budget(records,mb_per_page,copies):
    return sum(r['pages'] for r in records)*mb_per_page*copies

SPECS=[["purchase_landed_unit_cost",[100,20,10,10],13],["supplier_order_acknowledgment_delay",[[{"id":"A","ack_hour":10,"sent_hour":2}]],{"A":8}],["purchase_order_line_cancellation",[[{"cancelled":3,"price":20}]],60],["receipt_packaging_damage_queue",[[{"id":"A","damaged_packaging":True,"reviewed":False}]],["A"]],["contract_indexation_calendar",[[{"id":"A","review_month":6}],6],["A"]],["payment_chargeback_reserve",[[{"amount":100,"disputable":True}],0.05],5],["invoice_delivery_address_gap",[[{"id":"A","address":"X","order":"O"}],{"O":"Y"}],["A"]],["expense_mileage_band",[150,[{"start":0,"end":100,"rate":0.5},{"start":100,"end":200,"rate":0.3}]],65],["budget_scenario_weighted_cost",[[{"cost":100,"probability":0.5},{"cost":200,"probability":0.5}]],150],["cash_bank_fee_breakdown",[[{"bank":"A","fee":5}]],{"A":5}],["customer_order_fulfillment_latency",[[{"id":"A","fulfilled_hour":20,"ordered_hour":5}]],{"A":15}],["customer_product_warranty_queue",[[{"id":"A","claim_open":True,"warranty_end":"2026-02-01"}],"2026-01-01"],["A"]],["lead_score_rule_matrix",[[{"id":"A","signals":["demo","email"]}],{"demo":5,"email":2}],{"A":7}],["campaign_creative_fatigue",[[{"id":"A","previous_ctr":5,"current_ctr":2}],2],["A"]],["subscription_billing_cycle_gap",[[{"id":"A","expected_cycle":"annual","actual_cycle":"monthly"}]],["A"]],["service_job_dependency_queue",[[{"id":"A","dependencies":["X"]}],["X"]],["A"]],["technician_daily_break_gap",[[{"id":"A","breaks":[10,5]}],20],["A"]],["equipment_lease_cost_comparison",[[{"id":"A","deposit":10,"monthly":20,"months":12},{"id":"B","deposit":0,"monthly":30,"months":12}]],"A"],["maintenance_repeat_fault_queue",[[{"asset":"A","code":"X"},{"asset":"A","code":"X"}],2],["A|X"]],["energy_consumption_weather_adjustment",[120,60,50],100],["water_storage_overflow_projection",[90,30,5,100],15],["waste_collection_vehicle_load",[[{"id":"A","weights":[20,30],"capacity":100}]],{"A":0.5}],["recycling_material_price_exposure",[{"A":100},{"A":2},{"A":3}],100],["warehouse_pick_face_refill",[[{"id":"A","reserve":20,"target":10,"face":3}]],{"A":7}],["warehouse_loading_sequence",[[{"id":"A","stop":1},{"id":"B","stop":3}]],["B","A"]],["shipment_carrier_claim_balance",[[{"id":"A","claimed":100,"paid":40}]],{"A":60}],["delivery_time_window_slack",[[{"id":"A","latest":12,"arrival":10}]],{"A":2}],["inventory_shelf_life_remaining",[[{"id":"A","expiry":"2026-01-10"}],"2026-01-01"],{"A":9}],["production_batch_machine_fit",[[{"id":"A","qty":10,"material":"X"}],[{"id":"M","capacity":20,"materials":["X"]}]],{"A":["M"]}],["production_order_scrap_allowance",[[{"id":"A","scrap":10,"allowed":4}]],{"A":6}],["quality_inspection_record_gap",[[{"id":"A","required":["X","Y"],"recorded":["X"]}]],{"A":["Y"]}],["quality_rework_success_ratio",[[{"passed_after_rework":True},{"passed_after_rework":False}]],0.5],["measurement_absolute_error_mean",[[10,20],[12,16]],3],["sample_analysis_turnaround",[[{"id":"A","result_hour":20,"received_hour":5}]],{"A":15}],["audit_evidence_duplicate_hash",[[{"hash":"X"},{"hash":"X"}]],["X"]],["document_expiry_owner_queue",[[{"id":"A","owner":"T","expires":"2026-01-01"}],"2026-01-02"],{"T":["A"]}],["account_role_assignment_gap",[[{"id":"A","job":"J","roles":["X"]}],{"J":["X","Y"]}],{"A":["Y"]}],["backup_bandwidth_window_fit",[[{"id":"A","mb":100}],20,50],["A"]],["data_duplicate_composite_key",[[{"a":"X","b":1},{"a":"X","b":1}],["a","b"]],[["X",1]]],["staff_probation_document_gap",[[{"id":"A","reviewed":True}]],["A"]],["shift_weekly_rest_gap",[[{"id":"A","rest_intervals":[12,20]}],24],{"A":4}],["training_course_waiting_cost",[[{"waiting":5,"unit_cost":20}]],100],["event_room_setup_turnaround",[[{"id":"A","next_start":12,"previous_end":10,"setup":1}]],{"A":1}],["exhibit_object_transport_cost",[[{"weight":10,"distance":20}],0.5],100],["media_proxy_storage_estimate",[[10,20],5],150],["translation_terminology_coverage",[["A","B"],["A"]],0.5],["print_job_deadline_slack",[[{"id":"A","due_hour":10,"setup_hours":2,"copies":100,"hourly_rate":50}]],{"A":6}],["archive_digitization_storage_budget",[[{"pages":100}],2,3],600]]
