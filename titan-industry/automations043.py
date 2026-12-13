from datetime import date
from collections import Counter
import math
def purchase_supplier_delivery_calendar_load(orders):
    return {k:sum(o['qty'] for o in orders if o['day']==k) for k in sorted({o['day'] for o in orders})}

def supplier_price_revision_impact(items):
    return sum(i['annual_qty']*(i['new_price']-i['old_price']) for i in items)

def purchase_order_missing_cost_allocation(orders):
    return [o['id'] for o in orders if sum(o['allocations'])!=o['total']]

def receipt_inspection_sampling_quantity(lots,rate):
    return {l['id']:math.ceil(l['qty']*rate) for l in lots}

def contract_service_penalty_cap(penalties,cap):
    return min(sum(penalties),cap)

def payment_bank_statement_date_gap(entries):
    return [e['id'] for e in entries if e['booking_date']<e['transaction_date']]

def invoice_discount_authorization_gap(invoices):
    return [i['id'] for i in invoices if i['discount']>i['authorized']]

def expense_currency_conversion_variance(claims):
    return sum(c['reimbursed']-c['foreign_amount']*c['rate'] for c in claims)

def budget_project_remaining_commitments(projects):
    return {p['id']:p['budget']-p['spent']-p['committed'] for p in projects}

def cash_daily_balance_projection(opening,flows):
    return [opening+sum(flows[:i+1]) for i in range(len(flows))]

def customer_order_delivery_instruction_gap(orders):
    return [o['id'] for o in orders if o['special_delivery'] and not o.get('instructions')]

def customer_support_first_reply_gap(tickets,limit):
    return [t['id'] for t in tickets if t['reply_minutes']>limit]

def lead_pipeline_stage_probability_value(leads,probabilities):
    return sum(l['value']*probabilities[l['stage']] for l in leads)

def campaign_ad_group_spend_variance(groups):
    return {g['id']:g['actual']-g['planned'] for g in groups}

def subscription_billing_address_review(accounts):
    return [a['id'] for a in accounts if a['billing_country']!=a['registered_country']]

def service_job_replacement_part_margin(parts):
    return sum(p['qty']*(p['sale']-p['cost']) for p in parts)

def technician_job_priority_conflict(jobs):
    return [[a['id'],b['id']] for i,a in enumerate(jobs) for b in jobs[i+1:] if a['tech']==b['tech'] and a['start']<b['end'] and b['start']<a['end']]

def equipment_spare_stock_coverage(assets,stock):
    return {a['id']:sorted(set(a['spares'])-set(stock)) for a in assets}

def maintenance_work_order_completion_ratio(orders):
    return sum(o['closed'] for o in orders)/len(orders)

def energy_meter_cost_by_interval(intervals):
    return sum(i['kwh']*i['rate'] for i in intervals)

def water_storage_refill_cost(tanks,rate):
    return sum(max(0,t['target']-t['current'])*rate for t in tanks)

def waste_collection_bin_weight_average(bins):
    return sum(b['weight'] for b in bins)/len(bins)

def recycling_material_contamination_cost(loads):
    return sum(l['weight']*l['contamination']*l['disposal_rate'] for l in loads)

def warehouse_pick_order_line_gap(orders):
    return {o['id']:sorted(set(o['required'])-set(o['picked'])) for o in orders}

def warehouse_storage_location_utilization(locations):
    return {l['id']:l['occupied']/l['slots'] for l in locations}

def shipment_carrier_invoice_surcharge_gap(shipments):
    return {s['id']:s['billed_surcharge']-s['agreed_surcharge'] for s in shipments}

def delivery_route_stop_density(stops,distance):
    return len(stops)/distance

def inventory_stock_transfer_transit_gap(transfers):
    return {t['id']:t['sent']-t['received'] for t in transfers}

def production_batch_material_variance_value(batches):
    return sum((b['actual']-b['standard'])*b['unit_cost'] for b in batches)

def production_order_machine_capacity_gap(orders,capacity):
    return {k:max(0,sum(o['hours'] for o in orders if o['machine']==k)-v) for k,v in capacity.items()}

def quality_defect_rework_material_cost(defects):
    return sum(d['parts']*d['unit_cost'] for d in defects)

def quality_inspection_certificate_expiry(certificates,today):
    return [c['id'] for c in certificates if c['expires']<today]

def measurement_sensor_offset_variance(offsets):
    return sum((x-sum(offsets)/len(offsets))**2 for x in offsets)/len(offsets)

def sample_lab_reagent_expiry_queue(reagents,today):
    return [r['id'] for r in reagents if r['expiry']<=today and r['stock']>0]

def audit_control_remediation_hours(actions):
    return sum(a['hours'] for a in actions if not a['closed'])

def document_external_reference_version_gap(docs,versions):
    return [d['id'] for d in docs if versions.get(d['reference'])!=d['version']]

def account_department_transfer_access_gap(accounts):
    return {a['id']:sorted(set(a['old_roles'])&set(a['active_roles'])-set(a['approved_roles'])) for a in accounts}

def backup_storage_monthly_cost(tiers):
    return sum(t['gb']*t['rate'] for t in tiers)

def data_string_suffix_validation(values,suffix):
    return [v for v in values if not v.endswith(suffix)]

def staff_training_budget_by_department(staff):
    return {k:sum(s['budget'] for s in staff if s['department']==k) for k in sorted({s['department'] for s in staff})}

def shift_overtime_cost_by_week(shifts):
    return {k:sum(s['overtime']*s['rate'] for s in shifts if s['week']==k) for k in sorted({s['week'] for s in shifts})}

def training_course_completion_deadline(learners,today):
    return [l['id'] for l in learners if l['deadline']<today and not l['completed']]

def event_room_equipment_assignment_gap(rooms):
    return {r['id']:sorted(set(r['required'])-set(r['assigned'])) for r in rooms}

def exhibit_object_transport_volume(objects):
    return sum(o['width']*o['height']*o['depth'] for o in objects)

def media_audio_duration_budget(tracks,limit):
    return max(0,sum(tracks)-limit)

def translation_project_glossary_review_gap(jobs):
    return [j['id'] for j in jobs if j['terms_changed'] and not j['reviewed']]

def print_job_paper_pack_requirement(sheets,pack):
    return math.ceil(sheets/pack)

def archive_record_location_label_gap(records):
    return [r['id'] for r in records if r['location']!=r['label_location']]

SPECS=[["purchase_supplier_delivery_calendar_load",[[{"day":"Mon","qty":10}]],{"Mon":10}],["supplier_price_revision_impact",[[{"annual_qty":100,"new_price":12,"old_price":10}]],200],["purchase_order_missing_cost_allocation",[[{"id":"A","allocations":[20],"total":30}]],["A"]],["receipt_inspection_sampling_quantity",[[{"id":"A","qty":21}],0.1],{"A":3}],["contract_service_penalty_cap",[[20,30],40],40],["payment_bank_statement_date_gap",[[{"id":"A","booking_date":"2026-01-01","transaction_date":"2026-01-02"}]],["A"]],["invoice_discount_authorization_gap",[[{"id":"A","discount":20,"authorized":10}]],["A"]],["expense_currency_conversion_variance",[[{"reimbursed":110,"foreign_amount":100,"rate":1}]],10],["budget_project_remaining_commitments",[[{"id":"A","budget":100,"spent":30,"committed":20}]],{"A":50}],["cash_daily_balance_projection",[100,[-20,30]],[80,110]],["customer_order_delivery_instruction_gap",[[{"id":"A","special_delivery":True}]],["A"]],["customer_support_first_reply_gap",[[{"id":"A","reply_minutes":60}],30],["A"]],["lead_pipeline_stage_probability_value",[[{"value":100,"stage":"A"}],{"A":0.5}],50],["campaign_ad_group_spend_variance",[[{"id":"A","actual":50,"planned":40}]],{"A":10}],["subscription_billing_address_review",[[{"id":"A","billing_country":"FR","registered_country":"BE"}]],["A"]],["service_job_replacement_part_margin",[[{"qty":2,"sale":20,"cost":10}]],20],["technician_job_priority_conflict",[[{"id":"A","tech":"T","start":1,"end":3},{"id":"B","tech":"T","start":2,"end":4}]],[["A","B"]]],["equipment_spare_stock_coverage",[[{"id":"A","spares":["X","Y"]}],["X"]],{"A":["Y"]}],["maintenance_work_order_completion_ratio",[[{"closed":True},{"closed":False}]],0.5],["energy_meter_cost_by_interval",[[{"kwh":10,"rate":0.2},{"kwh":5,"rate":0.4}]],4],["water_storage_refill_cost",[[{"target":100,"current":60}],0.5],20],["waste_collection_bin_weight_average",[[{"weight":20},{"weight":40}]],30],["recycling_material_contamination_cost",[[{"weight":100,"contamination":0.1,"disposal_rate":2}]],20],["warehouse_pick_order_line_gap",[[{"id":"A","required":["X","Y"],"picked":["X"]}]],{"A":["Y"]}],["warehouse_storage_location_utilization",[[{"id":"A","occupied":5,"slots":10}]],{"A":0.5}],["shipment_carrier_invoice_surcharge_gap",[[{"id":"A","billed_surcharge":20,"agreed_surcharge":10}]],{"A":10}],["delivery_route_stop_density",[["A","B"],10],0.2],["inventory_stock_transfer_transit_gap",[[{"id":"A","sent":10,"received":8}]],{"A":2}],["production_batch_material_variance_value",[[{"actual":12,"standard":10,"unit_cost":5}]],10],["production_order_machine_capacity_gap",[[{"machine":"M","hours":12}],{"M":10}],{"M":2}],["quality_defect_rework_material_cost",[[{"parts":3,"unit_cost":5}]],15],["quality_inspection_certificate_expiry",[[{"id":"A","expires":"2026-01-01"}],"2026-01-02"],["A"]],["measurement_sensor_offset_variance",[[1,3]],1],["sample_lab_reagent_expiry_queue",[[{"id":"A","expiry":"2026-01-01","stock":2}],"2026-01-02"],["A"]],["audit_control_remediation_hours",[[{"hours":5,"closed":False}]],5],["document_external_reference_version_gap",[[{"id":"A","reference":"X","version":1}],{"X":2}],["A"]],["account_department_transfer_access_gap",[[{"id":"A","old_roles":["X"],"active_roles":["X"],"approved_roles":[]}]],{"A":["X"]}],["backup_storage_monthly_cost",[[{"gb":100,"rate":0.1}]],10],["data_string_suffix_validation",[["a.csv","b.txt"],".csv"],["b.txt"]],["staff_training_budget_by_department",[[{"department":"A","budget":100}]],{"A":100}],["shift_overtime_cost_by_week",[[{"week":"W1","overtime":2,"rate":20}]],{"W1":40}],["training_course_completion_deadline",[[{"id":"A","deadline":"2026-01-01","completed":False}],"2026-01-02"],["A"]],["event_room_equipment_assignment_gap",[[{"id":"A","required":["X","Y"],"assigned":["X"]}]],{"A":["Y"]}],["exhibit_object_transport_volume",[[{"width":2,"height":3,"depth":4}]],24],["media_audio_duration_budget",[[30,40],60],10],["translation_project_glossary_review_gap",[[{"id":"A","terms_changed":True,"reviewed":False}]],["A"]],["print_job_paper_pack_requirement",[1050,500],3],["archive_record_location_label_gap",[[{"id":"A","location":"X","label_location":"Y"}]],["A"]]]
