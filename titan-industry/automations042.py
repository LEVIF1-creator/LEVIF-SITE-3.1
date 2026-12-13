from datetime import date
from collections import Counter
import math
def purchase_order_weighted_delivery_days(orders):
    return sum(o['qty']*o['days'] for o in orders)/sum(o['qty'] for o in orders)

def supplier_return_authorization_gap(returns):
    return [r['id'] for r in returns if r['sent'] and not r['authorization']]

def purchase_order_partial_receipt_value(orders):
    return sum(o['received']*o['price'] for o in orders if o['received']<o['ordered'])

def receipt_country_origin_gap(lots):
    return [l['id'] for l in lots if not l.get('origin')]

def contract_monthly_service_allowance(contracts):
    return {c['id']:max(0,c['allowance']-sum(c['visits'])) for c in contracts}

def payment_processor_payout_variance(payouts):
    return {p['id']:p['gross']-p['fees']-p['net'] for p in payouts}

def invoice_customer_reference_missing(invoices):
    return [i['id'] for i in invoices if i['requires_ref'] and not i.get('ref')]

def expense_shared_trip_allocation(amount,weights):
    return {k:round(amount*v/sum(weights.values()),2) for k,v in weights.items()}

def budget_cost_center_transfer_balance(transfers):
    return {k:sum(t['amount'] for t in transfers if t['to']==k)-sum(t['amount'] for t in transfers if t['from']==k) for k in sorted({t['to'] for t in transfers}|{t['from'] for t in transfers})}

def cash_expected_receipt_date_shift(receipts):
    return {r['id']:(date.fromisoformat(r['new'])-date.fromisoformat(r['old'])).days for r in receipts}

def customer_order_gift_message_gap(orders):
    return [o['id'] for o in orders if o['gift'] and not o.get('message')]

def customer_support_queue_by_language(tickets):
    return dict(Counter(t['language'] for t in tickets if not t['closed']))

def lead_qualification_score_weighted(scores,weights):
    return sum(scores[k]*v for k,v in weights.items())/sum(weights.values())

def campaign_cost_per_landing_visit(spend,visits):
    return round(spend/visits,2)

def subscription_unused_credit_expiry(accounts,today):
    return sum(a['balance'] for a in accounts if a['expiry']<=today)

def service_job_customer_signature_gap(jobs):
    return [j['id'] for j in jobs if j['completed'] and not j['signed']]

def technician_job_travel_window(jobs):
    return [j['id'] for j in jobs if j['arrival']+j['duration']>j['window_end']]

def equipment_hourly_rental_margin(hours,revenue_rate,cost_rate):
    return hours*(revenue_rate-cost_rate)

def maintenance_parts_warranty_queue(parts,today):
    return [p['id'] for p in parts if p['failed'] and p['warranty_end']>=today]

def energy_meter_missing_interval_count(timestamps,step):
    return sum(max(0,(b-a)//step-1) for a,b in zip(timestamps,timestamps[1:]))

def water_daily_usage_per_occupant(volume,occupants):
    return volume/occupants

def waste_container_overfill_queue(bins):
    return [b['id'] for b in bins if b['weight']>b['max_weight']]

def recycling_material_transport_margin(loads):
    return sum(l['weight']*l['price']-l['transport'] for l in loads)

def warehouse_pick_zone_workload(orders):
    return {k:sum(o['lines'] for o in orders if o['zone']==k) for k in sorted({o['zone'] for o in orders})}

def warehouse_bin_dimension_fit(item,bins):
    return [b['id'] for b in bins if all(x<=y for x,y in zip(sorted(item),sorted(b['dimensions'])))]

def shipment_carrier_service_level_gap(shipments):
    return [s['id'] for s in shipments if s['actual_days']>s['promised_days']]

def delivery_route_fuel_budget(distance,liters_per_100,price):
    return round(distance*liters_per_100/100*price,2)

def inventory_lot_expiry_value_exposure(lots,today):
    return sum(l['qty']*l['cost'] for l in lots if l['expiry']<=today)

def production_batch_labor_hour_gap(batches):
    return {b['id']:b['actual_hours']-b['standard_hours'] for b in batches}

def production_order_tool_availability(orders,tools):
    return {o['id']:sorted(set(o['tools'])-set(tools)) for o in orders}

def quality_defect_repair_time_total(defects):
    return sum(d['repair_minutes'] for d in defects)

def quality_inspection_lot_coverage_ratio(lots):
    return sum(l['inspected'] for l in lots)/sum(l['qty'] for l in lots)

def measurement_sensor_range_headroom(value,minimum,maximum):
    return min(value-minimum,maximum-value)

def sample_lab_result_missing_fields(samples,required):
    return {s['id']:sorted(set(required)-set(s['result'])) for s in samples}

def audit_finding_remediation_cost_gap(findings):
    return {f['id']:f['actual_cost']-f['budget'] for f in findings}

def document_translation_version_gap(docs):
    return [d['id'] for d in docs if d['source_version']!=d['target_version']]

def account_privilege_review_overdue(accounts,today):
    return [a['id'] for a in accounts if a['review_due']<today and a['privileged']]

def backup_snapshot_count_gap(systems):
    return {s['id']:max(0,s['required']-s['snapshots']) for s in systems}

def data_row_field_count_check(rows,expected):
    return [i for i,r in enumerate(rows) if len(r)!=expected]

def staff_equipment_issue_cost(staff):
    return sum(e['cost'] for s in staff for e in s['issued'])

def shift_weekly_break_minutes(shifts):
    return {k:sum(s['break_minutes'] for s in shifts if s['staff']==k) for k in sorted({s['staff'] for s in shifts})}

def training_course_capacity_by_skill(courses):
    return {k:sum(c['seats'] for c in courses if c['skill']==k) for k in sorted({c['skill'] for c in courses})}

def event_vendor_certificate_gap(vendors):
    return [v['id'] for v in vendors if not v.get('certificate')]

def exhibit_object_display_area(objects):
    return sum(o['width']*o['depth'] for o in objects)

def media_video_transcode_time_estimate(minutes,speed):
    return sum(minutes)/speed

def translation_project_revision_ratio(jobs):
    return sum(j['revised_words'] for j in jobs)/sum(j['words'] for j in jobs)

def print_job_trim_area_ratio(sheet,finished):
    return 1-(finished[0]*finished[1])/(sheet[0]*sheet[1])

def archive_record_digitization_cost(records,rate):
    return sum(r['pages']*rate for r in records)

SPECS=[["purchase_order_weighted_delivery_days",[[{"qty":10,"days":2},{"qty":10,"days":4}]],3],["supplier_return_authorization_gap",[[{"id":"A","sent":True,"authorization":""}]],["A"]],["purchase_order_partial_receipt_value",[[{"received":3,"ordered":5,"price":10}]],30],["receipt_country_origin_gap",[[{"id":"A"}]],["A"]],["contract_monthly_service_allowance",[[{"id":"A","allowance":10,"visits":[2,3]}]],{"A":5}],["payment_processor_payout_variance",[[{"id":"A","gross":100,"fees":5,"net":90}]],{"A":5}],["invoice_customer_reference_missing",[[{"id":"A","requires_ref":True}]],["A"]],["expense_shared_trip_allocation",[100,{"A":1,"B":3}],{"A":25,"B":75}],["budget_cost_center_transfer_balance",[[{"from":"A","to":"B","amount":10}]],{"A":-10,"B":10}],["cash_expected_receipt_date_shift",[[{"id":"A","new":"2026-01-05","old":"2026-01-01"}]],{"A":4}],["customer_order_gift_message_gap",[[{"id":"A","gift":True}]],["A"]],["customer_support_queue_by_language",[[{"language":"fr","closed":False}]],{"fr":1}],["lead_qualification_score_weighted",[{"A":10,"B":20},{"A":1,"B":1}],15],["campaign_cost_per_landing_visit",[100,40],2.5],["subscription_unused_credit_expiry",[[{"balance":20,"expiry":"2026-01-01"}],"2026-01-02"],20],["service_job_customer_signature_gap",[[{"id":"A","completed":True,"signed":False}]],["A"]],["technician_job_travel_window",[[{"id":"A","arrival":10,"duration":3,"window_end":12}]],["A"]],["equipment_hourly_rental_margin",[10,20,12],80],["maintenance_parts_warranty_queue",[[{"id":"A","failed":True,"warranty_end":"2026-02-01"}],"2026-01-01"],["A"]],["energy_meter_missing_interval_count",[[0,15,45],15],1],["water_daily_usage_per_occupant",[100,5],20],["waste_container_overfill_queue",[[{"id":"A","weight":120,"max_weight":100}]],["A"]],["recycling_material_transport_margin",[[{"weight":100,"price":2,"transport":50}]],150],["warehouse_pick_zone_workload",[[{"zone":"A","lines":10}]],{"A":10}],["warehouse_bin_dimension_fit",[[2,3,4],[{"id":"A","dimensions":[4,3,2]}]],["A"]],["shipment_carrier_service_level_gap",[[{"id":"A","actual_days":5,"promised_days":3}]],["A"]],["delivery_route_fuel_budget",[100,8,2],16],["inventory_lot_expiry_value_exposure",[[{"qty":5,"cost":10,"expiry":"2026-01-01"}],"2026-01-02"],50],["production_batch_labor_hour_gap",[[{"id":"A","actual_hours":12,"standard_hours":10}]],{"A":2}],["production_order_tool_availability",[[{"id":"A","tools":["X","Y"]}],["X"]],{"A":["Y"]}],["quality_defect_repair_time_total",[[{"repair_minutes":20},{"repair_minutes":10}]],30],["quality_inspection_lot_coverage_ratio",[[{"inspected":10,"qty":20}]],0.5],["measurement_sensor_range_headroom",[8,0,10],2],["sample_lab_result_missing_fields",[[{"id":"A","result":{"X":1}}],["X","Y"]],{"A":["Y"]}],["audit_finding_remediation_cost_gap",[[{"id":"A","actual_cost":120,"budget":100}]],{"A":20}],["document_translation_version_gap",[[{"id":"A","source_version":2,"target_version":1}]],["A"]],["account_privilege_review_overdue",[[{"id":"A","review_due":"2026-01-01","privileged":True}],"2026-01-02"],["A"]],["backup_snapshot_count_gap",[[{"id":"A","required":5,"snapshots":3}]],{"A":2}],["data_row_field_count_check",[[[1,2],[3]],2],[1]],["staff_equipment_issue_cost",[[{"issued":[{"cost":20},{"cost":30}]}]],50],["shift_weekly_break_minutes",[[{"staff":"A","break_minutes":30}]],{"A":30}],["training_course_capacity_by_skill",[[{"skill":"X","seats":10}]],{"X":10}],["event_vendor_certificate_gap",[[{"id":"A"}]],["A"]],["exhibit_object_display_area",[[{"width":2,"depth":3}]],6],["media_video_transcode_time_estimate",[[10,20],2],15],["translation_project_revision_ratio",[[{"revised_words":20,"words":100}]],0.2],["print_job_trim_area_ratio",[[10,10],[5,10]],0.5],["archive_record_digitization_cost",[[{"pages":100}],0.2],20]]
