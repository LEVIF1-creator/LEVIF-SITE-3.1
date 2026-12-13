from datetime import date
from collections import Counter
import math
def purchase_supplier_payment_term_saving(amount,days,annual_rate):
    return round(amount*days/365*annual_rate,2)

def supplier_order_confirmation_quantity_gap(orders):
    return {o['id']:o['ordered']-o['confirmed'] for o in orders}

def purchase_order_line_delivery_split(orders):
    return {o['id']:len(o['deliveries']) for o in orders}

def receipt_damage_photo_gap(receipts):
    return [r['id'] for r in receipts if r['damaged'] and not r['photos']]

def contract_service_hour_overrun(contracts):
    return {c['id']:max(0,sum(c['hours'])-c['limit']) for c in contracts}

def payment_processor_reserve_release(payments,today):
    return sum(p['reserve'] for p in payments if p['release']<=today)

def invoice_line_currency_consistency(invoices):
    return [i['id'] for i in invoices if any(l!=i['currency'] for l in i['line_currencies'])]

def expense_receipt_tax_component_total(claims):
    return sum(c['gross']-c['net'] for c in claims)

def budget_project_monthly_burn(spent,months):
    return spent/months

def cash_bank_account_concentration(balances):
    return max(balances)/sum(balances)

def customer_order_delivery_slot_capacity(orders,limits):
    return {k:max(0,sum(o['slot']==k for o in orders)-v) for k,v in limits.items()}

def customer_support_escalation_owner_gap(tickets):
    return [t['id'] for t in tickets if t['escalated'] and not t.get('owner')]

def lead_pipeline_value_by_region(leads):
    return {k:sum(l['value'] for l in leads if l['region']==k) for k in sorted({l['region'] for l in leads})}

def campaign_ad_variant_conversion_gap(variants,target):
    return {v['id']:max(0,target-v['conversions']) for v in variants}

def subscription_billing_retry_schedule(accounts,today):
    return [a['id'] for a in accounts if a['retry_date']<=today and a['unpaid']]

def service_job_quote_line_coverage(jobs):
    return {j['id']:sorted(set(j['performed'])-set(j['quoted'])) for j in jobs}

def technician_job_daily_distance_total(jobs):
    return {k:sum(j['km'] for j in jobs if j['tech']==k) for k in sorted({j['tech'] for j in jobs})}

def equipment_lease_monthly_cost_per_use(monthly,uses):
    return monthly/uses

def maintenance_parts_stockout_exposure(parts):
    return sum(p['downtime_cost'] for p in parts if p['stock']==0)

def energy_meter_weekend_consumption_share(days):
    return sum(d['kwh'] for d in days if d['weekend'])/sum(d['kwh'] for d in days)

def water_tank_refill_frequency(levels,threshold):
    return sum(a>=threshold and b<threshold for a,b in zip(levels,levels[1:]))

def waste_collection_route_weight_limit(routes):
    return [r['id'] for r in routes if sum(r['weights'])>r['limit']]

def recycling_material_sale_price_variance(sales):
    return sum(s['weight']*(s['actual_price']-s['target_price']) for s in sales)

def warehouse_pick_order_priority_sequence(orders):
    return [o['id'] for o in sorted(orders,key=lambda o:(-o['priority'],o['due']))]

def warehouse_storage_rack_load_gap(racks):
    return {r['id']:max(0,sum(r['loads'])-r['limit']) for r in racks}

def shipment_carrier_delivery_confirmation_gap(shipments):
    return [s['id'] for s in shipments if s['delivered'] and not s['confirmed']]

def delivery_route_daily_distance_variance(routes):
    return {r['id']:r['actual_km']-r['budget_km'] for r in routes}

def inventory_stock_count_completion_by_zone(zones):
    return {z['id']:z['counted']/z['total'] for z in zones}

def production_batch_machine_idle_minutes(batches):
    return sum(b['available']-b['running'] for b in batches)

def production_order_component_return_value(returns):
    return sum(r['qty']*r['unit_cost'] for r in returns)

def quality_defect_repair_deadline_gap(defects,today):
    return [d['id'] for d in defects if d['due']<today and not d['fixed']]

def quality_inspection_operator_workload(checks):
    return {k:sum(c['minutes'] for c in checks if c['operator']==k) for k in sorted({c['operator'] for c in checks})}

def measurement_sensor_reading_median(values):
    return (sorted(values)[(len(values)-1)//2]+sorted(values)[len(values)//2])/2

def sample_lab_test_result_deadline(tests,today):
    return [t['id'] for t in tests if t['due']<today and not t['result_ready']]

def audit_control_evidence_size_total(controls):
    return sum(sum(c['sizes']) for c in controls)

def document_review_approval_chain_gap(docs):
    return {d['id']:sorted(set(d['required'])-set(d['approved'])) for d in docs}

def account_access_request_rejection_ratio(requests):
    return sum(r['rejected'] for r in requests)/len(requests)

def backup_storage_replica_cost(gb,replicas,rate):
    return gb*replicas*rate

def data_string_character_limit_gap(values,limit):
    return {str(i):len(v)-limit for i,v in enumerate(values) if len(v)>limit}

def staff_equipment_issue_quantity_gap(staff):
    return {s['id']:max(0,s['required']-s['issued']) for s in staff}

def shift_daily_work_minutes_balance(shifts):
    return sum(s['end']-s['start']-s['break'] for s in shifts)

def training_course_assessment_average(scores):
    return sum(scores)/len(scores)

def event_room_booking_cleanup_cost(rooms):
    return sum(r['cleanup_hours']*r['rate'] for r in rooms)

def exhibit_object_display_width_fit(objects,limit):
    return [o['id'] for o in objects if o['width']+o['clearance']>limit]

def media_audio_track_silence_ratio(tracks):
    return sum(t['silence'] for t in tracks)/sum(t['duration'] for t in tracks)

def translation_project_review_cost_variance(jobs):
    return sum(j['actual_review_cost']-j['planned_review_cost'] for j in jobs)

def print_job_sheet_pack_cost(sheets,pack,price):
    return math.ceil(sheets/pack)*price

def archive_record_box_volume_total(boxes):
    return sum(b['width']*b['height']*b['depth'] for b in boxes)

SPECS=[["purchase_supplier_payment_term_saving",[3650,30,0.1],30],["supplier_order_confirmation_quantity_gap",[[{"id":"A","ordered":10,"confirmed":8}]],{"A":2}],["purchase_order_line_delivery_split",[[{"id":"A","deliveries":[3,4]}]],{"A":2}],["receipt_damage_photo_gap",[[{"id":"A","damaged":True,"photos":[]}]],["A"]],["contract_service_hour_overrun",[[{"id":"A","hours":[5,6],"limit":10}]],{"A":1}],["payment_processor_reserve_release",[[{"reserve":20,"release":"2026-01-01"}],"2026-01-02"],20],["invoice_line_currency_consistency",[[{"id":"A","currency":"EUR","line_currencies":["USD"]}]],["A"]],["expense_receipt_tax_component_total",[[{"gross":120,"net":100}]],20],["budget_project_monthly_burn",[120,3],40],["cash_bank_account_concentration",[[80,20]],0.8],["customer_order_delivery_slot_capacity",[[{"slot":"A"},{"slot":"A"}],{"A":1}],{"A":1}],["customer_support_escalation_owner_gap",[[{"id":"A","escalated":True}]],["A"]],["lead_pipeline_value_by_region",[[{"region":"A","value":50}]],{"A":50}],["campaign_ad_variant_conversion_gap",[[{"id":"A","conversions":3}],5],{"A":2}],["subscription_billing_retry_schedule",[[{"id":"A","retry_date":"2026-01-01","unpaid":True}],"2026-01-02"],["A"]],["service_job_quote_line_coverage",[[{"id":"A","performed":["X","Y"],"quoted":["X"]}]],{"A":["Y"]}],["technician_job_daily_distance_total",[[{"tech":"T","km":20}]],{"T":20}],["equipment_lease_monthly_cost_per_use",[100,20],5],["maintenance_parts_stockout_exposure",[[{"stock":0,"downtime_cost":50}]],50],["energy_meter_weekend_consumption_share",[[{"kwh":20,"weekend":True},{"kwh":80,"weekend":False}]],0.2],["water_tank_refill_frequency",[[20,5,20,5],10],2],["waste_collection_route_weight_limit",[[{"id":"A","weights":[5,6],"limit":10}]],["A"]],["recycling_material_sale_price_variance",[[{"weight":10,"actual_price":5,"target_price":4}]],10],["warehouse_pick_order_priority_sequence",[[{"id":"A","priority":1,"due":2},{"id":"B","priority":2,"due":3}]],["B","A"]],["warehouse_storage_rack_load_gap",[[{"id":"A","loads":[60,50],"limit":100}]],{"A":10}],["shipment_carrier_delivery_confirmation_gap",[[{"id":"A","delivered":True,"confirmed":False}]],["A"]],["delivery_route_daily_distance_variance",[[{"id":"A","actual_km":120,"budget_km":100}]],{"A":20}],["inventory_stock_count_completion_by_zone",[[{"id":"A","counted":5,"total":10}]],{"A":0.5}],["production_batch_machine_idle_minutes",[[{"available":60,"running":40}]],20],["production_order_component_return_value",[[{"qty":3,"unit_cost":5}]],15],["quality_defect_repair_deadline_gap",[[{"id":"A","due":"2026-01-01","fixed":False}],"2026-01-02"],["A"]],["quality_inspection_operator_workload",[[{"operator":"A","minutes":20}]],{"A":20}],["measurement_sensor_reading_median",[[1,5,3,7]],4],["sample_lab_test_result_deadline",[[{"id":"A","due":"2026-01-01","result_ready":False}],"2026-01-02"],["A"]],["audit_control_evidence_size_total",[[{"sizes":[5,10]}]],15],["document_review_approval_chain_gap",[[{"id":"A","required":["X","Y"],"approved":["X"]}]],{"A":["Y"]}],["account_access_request_rejection_ratio",[[{"rejected":True},{"rejected":False}]],0.5],["backup_storage_replica_cost",[100,2,0.1],20],["data_string_character_limit_gap",[["abcd","a"],3],{"0":1}],["staff_equipment_issue_quantity_gap",[[{"id":"A","required":5,"issued":3}]],{"A":2}],["shift_daily_work_minutes_balance",[[{"start":0,"end":480,"break":30}]],450],["training_course_assessment_average",[[60,80]],70],["event_room_booking_cleanup_cost",[[{"cleanup_hours":2,"rate":30}]],60],["exhibit_object_display_width_fit",[[{"id":"A","width":80,"clearance":30}],100],["A"]],["media_audio_track_silence_ratio",[[{"silence":10,"duration":100}]],0.1],["translation_project_review_cost_variance",[[{"actual_review_cost":50,"planned_review_cost":40}]],10],["print_job_sheet_pack_cost",[1050,500,10],30],["archive_record_box_volume_total",[[{"width":2,"height":3,"depth":4}]],24]]
