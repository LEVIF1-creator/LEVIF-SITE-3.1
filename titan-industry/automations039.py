from datetime import date
from collections import Counter
import math
def purchase_order_tax_inclusive_total(lines):
    return sum(l['qty']*l['price']*(1+l['tax']) for l in lines)

def supplier_response_deadline_gap(requests,today):
    return [r['id'] for r in requests if r['due']<today and not r['answered']]

def purchase_contract_catalogue_gap(orders,catalogue):
    return [o['id'] for o in orders if o['sku'] not in catalogue]

def receipt_batch_expiry_minimum(lots,today,minimum):
    return [l['id'] for l in lots if (date.fromisoformat(l['expiry'])-date.fromisoformat(today)).days<minimum]

def contract_deliverable_completion(contracts):
    return {c['id']:len(set(c['done'])&set(c['required']))/len(set(c['required'])) for c in contracts}

def payment_gateway_fee_comparison(amount,options):
    return {o['id']:round(amount*o['rate']+o['fixed'],2) for o in options}

def invoice_installment_reconciliation(invoices):
    return {i['id']:i['total']-sum(i['installments']) for i in invoices}

def expense_daily_meal_cap(claims,cap):
    return {k:max(0,sum(c['amount'] for c in claims if c['day']==k)-cap) for k in sorted({c['day'] for c in claims})}

def budget_cost_driver_projection(drivers):
    return sum(d['volume']*d['unit_cost'] for d in drivers)

def cash_receipt_number_gap(numbers):
    return sorted(set(range(min(numbers),max(numbers)+1))-set(numbers))

def customer_order_address_change_queue(orders):
    return [o['id'] for o in orders if o['original_address']!=o['current_address'] and not o['shipped']]

def customer_support_repeat_issue(tickets):
    return sorted(k for k,v in Counter(t['customer']+'|'+t['issue'] for t in tickets).items() if v>1)

def lead_meeting_conversion_ratio(leads):
    return sum(l['won'] for l in leads if l['meeting'])/sum(l['meeting'] for l in leads)

def campaign_frequency_cap_gap(audience,cap):
    return [a['id'] for a in audience if a['impressions']>cap]

def subscription_trial_end_queue(trials,today):
    return [t['id'] for t in trials if t['end']<=today and not t['converted']]

def service_job_photo_evidence_gap(jobs):
    return [j['id'] for j in jobs if j['done'] and len(j['photos'])<j['required_photos']]

def technician_tool_return_balance(staff):
    return {s['id']:sorted(set(s['borrowed'])-set(s['returned'])) for s in staff}

def equipment_operating_hours_variance(assets):
    return {a['id']:a['actual']-a['planned'] for a in assets}

def maintenance_parts_resupply_days(parts):
    return {p['id']:max(0,math.ceil((p['target']-p['stock'])/p['daily_supply'])) for p in parts}

def energy_offpeak_shift_saving(kwh,peak,offpeak):
    return round(kwh*(peak-offpeak),2)

def water_tank_refill_schedule(levels,threshold):
    return [i for i,v in enumerate(levels) if v<threshold]

def waste_disposal_certificate_gap(loads):
    return [l['id'] for l in loads if l['disposed'] and not l['certificate']]

def recycling_material_moisture_adjustment(weight,moisture):
    return round(weight*(1-moisture),2)

def warehouse_storage_cost_by_sku(items,rate):
    return {i['id']:i['volume']*i['days']*rate for i in items}

def warehouse_pallet_height_limit(pallets):
    return [p['id'] for p in pallets if p['base']+sum(p['layers'])>p['limit']]

def shipment_package_dimension_gap(packages):
    return [p['id'] for p in packages if len(p['dimensions'])!=3 or any(v<=0 for v in p['dimensions'])]

def delivery_driver_manifest_gap(assigned,manifest):
    return sorted(set(assigned)-set(manifest))

def inventory_purchase_price_layer_value(layers):
    return sum(l['remaining']*l['unit_price'] for l in layers)

def production_order_sequence_gap(orders):
    return [o['id'] for i,o in enumerate(orders) if i and o['start']<orders[i-1]['end']]

def production_batch_yield_variance(batches):
    return {b['id']:b['output']-b['input']*b['expected_yield'] for b in batches}

def quality_defect_severity_index(defects,weights):
    return sum(weights[d['severity']] for d in defects)

def quality_inspection_shift_coverage(required,actual):
    return {k:max(0,v-actual.get(k,0)) for k,v in required.items()}

def measurement_resolution_ratio(tolerance,resolution):
    return tolerance/resolution

def sample_chain_signature_gap(samples):
    return {s['id']:sorted(set(s['handlers'])-set(s['signed'])) for s in samples}

def audit_finding_age_by_severity(findings):
    return {k:max(f['age'] for f in findings if f['severity']==k) for k in sorted({f['severity'] for f in findings})}

def document_review_version_conflict(docs):
    return [d['id'] for d in docs if d['reviewed_version']!=d['current_version']]

def account_license_seat_recovery(accounts):
    return [a['id'] for a in accounts if a['licensed'] and not a['active']]

def backup_restore_duration_variance(runs):
    return {r['id']:r['actual_minutes']-r['target_minutes'] for r in runs}

def data_numeric_precision_check(values,decimals):
    return [i for i,v in enumerate(values) if abs(v-round(v,decimals))>1e-9]

def staff_emergency_contact_review_age(staff):
    return [s['id'] for s in staff if s.get('review_age', 366)>365]

def shift_handover_document_gap(shifts):
    return [s['id'] for s in shifts if s['finished'] and not s['handover']]

def training_course_prerequisite_gap(learners,required):
    return {l['id']:sorted(set(required)-set(l['completed'])) for l in learners}

def event_ticket_category_revenue(tickets):
    return {k:sum(t['price'] for t in tickets if t['category']==k) for k in sorted({t['category'] for t in tickets})}

def exhibit_display_duration_budget(objects):
    return sum(o['days']*o['daily_cost'] for o in objects)

def media_video_resolution_check(files,width,height):
    return [f['id'] for f in files if f['width']<width or f['height']<height]

def translation_word_count_reconcile(jobs):
    return {j['id']:j['actual_words']-j['quoted_words'] for j in jobs}

def print_duplex_sheet_requirement(pages,copies):
    return math.ceil(pages/2)*copies

def archive_access_request_expiry(requests,today):
    return [r['id'] for r in requests if r['expires']<today and r['active']]

SPECS=[["purchase_order_tax_inclusive_total",[[{"qty":2,"price":10,"tax":0.2}]],24],["supplier_response_deadline_gap",[[{"id":"A","due":"2026-01-01","answered":False}],"2026-01-02"],["A"]],["purchase_contract_catalogue_gap",[[{"id":"A","sku":"X"}],["Y"]],["A"]],["receipt_batch_expiry_minimum",[[{"id":"A","expiry":"2026-01-05"}],"2026-01-01",7],["A"]],["contract_deliverable_completion",[[{"id":"A","done":["X"],"required":["X","Y"]}]],{"A":0.5}],["payment_gateway_fee_comparison",[100,[{"id":"A","rate":0.02,"fixed":1}]],{"A":3}],["invoice_installment_reconciliation",[[{"id":"A","total":100,"installments":[30,40]}]],{"A":30}],["expense_daily_meal_cap",[[{"day":"Mon","amount":30}],20],{"Mon":10}],["budget_cost_driver_projection",[[{"volume":10,"unit_cost":3}]],30],["cash_receipt_number_gap",[[1,3,4]],[2]],["customer_order_address_change_queue",[[{"id":"A","original_address":"X","current_address":"Y","shipped":False}]],["A"]],["customer_support_repeat_issue",[[{"customer":"A","issue":"X"},{"customer":"A","issue":"X"}]],["A|X"]],["lead_meeting_conversion_ratio",[[{"meeting":True,"won":True},{"meeting":True,"won":False}]],0.5],["campaign_frequency_cap_gap",[[{"id":"A","impressions":8}],5],["A"]],["subscription_trial_end_queue",[[{"id":"A","end":"2026-01-01","converted":False}],"2026-01-02"],["A"]],["service_job_photo_evidence_gap",[[{"id":"A","done":True,"photos":[],"required_photos":2}]],["A"]],["technician_tool_return_balance",[[{"id":"A","borrowed":["X","Y"],"returned":["X"]}]],{"A":["Y"]}],["equipment_operating_hours_variance",[[{"id":"A","actual":120,"planned":100}]],{"A":20}],["maintenance_parts_resupply_days",[[{"id":"A","target":20,"stock":5,"daily_supply":5}]],{"A":3}],["energy_offpeak_shift_saving",[100,0.3,0.1],20],["water_tank_refill_schedule",[[20,5,30],10],[1]],["waste_disposal_certificate_gap",[[{"id":"A","disposed":True,"certificate":""}]],["A"]],["recycling_material_moisture_adjustment",[100,0.1],90],["warehouse_storage_cost_by_sku",[[{"id":"A","volume":2,"days":5}],3],{"A":30}],["warehouse_pallet_height_limit",[[{"id":"A","base":10,"layers":[30,40],"limit":70}]],["A"]],["shipment_package_dimension_gap",[[{"id":"A","dimensions":[10,0,20]}]],["A"]],["delivery_driver_manifest_gap",[["A","B"],["A"]],["B"]],["inventory_purchase_price_layer_value",[[{"remaining":5,"unit_price":10},{"remaining":3,"unit_price":12}]],86],["production_order_sequence_gap",[[{"id":"A","start":1,"end":3},{"id":"B","start":2,"end":4}]],["B"]],["production_batch_yield_variance",[[{"id":"A","output":80,"input":100,"expected_yield":0.9}]],{"A":-10}],["quality_defect_severity_index",[[{"severity":"high"},{"severity":"low"}],{"high":5,"low":1}],6],["quality_inspection_shift_coverage",[{"day":3,"night":2},{"day":2}],{"day":1,"night":2}],["measurement_resolution_ratio",[1,0.25],4],["sample_chain_signature_gap",[[{"id":"A","handlers":["X","Y"],"signed":["X"]}]],{"A":["Y"]}],["audit_finding_age_by_severity",[[{"severity":"high","age":10},{"severity":"high","age":20}]],{"high":20}],["document_review_version_conflict",[[{"id":"A","reviewed_version":1,"current_version":2}]],["A"]],["account_license_seat_recovery",[[{"id":"A","licensed":True,"active":False}]],["A"]],["backup_restore_duration_variance",[[{"id":"A","actual_minutes":50,"target_minutes":30}]],{"A":20}],["data_numeric_precision_check",[[1.234,2.1],2],[0]],["staff_emergency_contact_review_age",[[{"id":"A"}]],["A"]],["shift_handover_document_gap",[[{"id":"A","finished":True,"handover":False}]],["A"]],["training_course_prerequisite_gap",[[{"id":"A","completed":["X"]}],["X","Y"]],{"A":["Y"]}],["event_ticket_category_revenue",[[{"category":"VIP","price":50}]],{"VIP":50}],["exhibit_display_duration_budget",[[{"days":10,"daily_cost":5}]],50],["media_video_resolution_check",[[{"id":"A","width":1280,"height":720}],1920,1080],["A"]],["translation_word_count_reconcile",[[{"id":"A","actual_words":120,"quoted_words":100}]],{"A":20}],["print_duplex_sheet_requirement",[11,10],60],["archive_access_request_expiry",[[{"id":"A","expires":"2026-01-01","active":True}],"2026-01-02"],["A"]]]
