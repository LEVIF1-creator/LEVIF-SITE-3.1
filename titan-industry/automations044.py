from datetime import date
from collections import Counter
import math
def purchase_supplier_order_frequency(orders):
    return dict(Counter(o['supplier'] for o in orders))

def supplier_quote_quantity_coverage(quotes,required):
    return [q['id'] for q in quotes if q['capacity']>=required]

def purchase_order_deposit_gap(orders):
    return {o['id']:max(0,o['required_deposit']-o['paid']) for o in orders}

def receipt_packaging_unit_variance(receipts):
    return {r['id']:r['units']-r['packs']*r['pack_size'] for r in receipts}

def contract_service_response_penalty(jobs,rate):
    return sum(max(0,j['response']-j['limit'])*rate for j in jobs)

def payment_bank_reference_normalization(references):
    return [r.strip().upper().replace(' ','') for r in references]

def invoice_billing_period_duration(invoices):
    return {i['id']:(date.fromisoformat(i['end'])-date.fromisoformat(i['start'])).days for i in invoices}

def expense_receipt_attachment_count(claims):
    return {c['id']:len(c['attachments']) for c in claims}

def budget_project_contingency_usage(projects):
    return {p['id']:p['contingency']-p['used'] for p in projects}

def cash_expected_payment_week_group(payments):
    return {k:sum(p['amount'] for p in payments if p['week']==k) for k in sorted({p['week'] for p in payments})}

def customer_order_contact_number_gap(orders):
    return [o['id'] for o in orders if o['delivery'] and not o.get('phone')]

def customer_support_open_ticket_age(tickets,today):
    return {t['id']:(date.fromisoformat(today)-date.fromisoformat(t['opened'])).days for t in tickets if not t['closed']}

def lead_pipeline_expected_close_week(leads):
    return {k:sum(l['value'] for l in leads if l['week']==k) for k in sorted({l['week'] for l in leads})}

def campaign_ad_variant_click_share(variants):
    return {v['id']:v['clicks']/sum(x['clicks'] for x in variants) for v in variants}

def subscription_plan_feature_gap(accounts,plans):
    return {a['id']:sorted(set(a['used_features'])-set(plans[a['plan']])) for a in accounts}

def service_job_labor_margin(jobs):
    return sum(j['hours']*(j['bill_rate']-j['cost_rate']) for j in jobs)

def technician_job_travel_distance_gap(jobs):
    return {j['id']:j['actual_km']-j['planned_km'] for j in jobs}

def equipment_lease_buyout_comparison(remaining,monthly,buyout):
    return remaining*monthly-buyout

def maintenance_parts_delivery_deadline(parts):
    return [p['id'] for p in parts if p['arrival']>p['needed']]

def energy_meter_peak_interval_index(readings):
    return max(range(len(readings)),key=lambda i:readings[i])

def water_tank_daily_evaporation_estimate(area,depth_loss):
    return area*depth_loss*1000

def waste_collection_bin_capacity_gap(bins):
    return {b['id']:max(0,b['forecast']-b['capacity']) for b in bins}

def recycling_material_sale_invoice_gap(sales):
    return sum(s['weight']*s['price']-s['invoiced'] for s in sales)

def warehouse_pick_route_distance_estimate(positions):
    return sum(abs(b[0]-a[0])+abs(b[1]-a[1]) for a,b in zip(positions,positions[1:]))

def warehouse_storage_bin_expiry_review(bins,today):
    return [b['id'] for b in bins if b['review_due']<today]

def shipment_carrier_package_weight_variance(packages):
    return {p['id']:p['carrier_weight']-p['declared_weight'] for p in packages}

def delivery_route_unassigned_order_gap(orders,assigned):
    return sorted(set(orders)-set(assigned))

def inventory_stock_count_adjustment_cost(items):
    return sum(abs(i['counted']-i['recorded'])*i['cost'] for i in items)

def production_batch_machine_setup_variance(batches):
    return {b['id']:b['actual_setup']-b['planned_setup'] for b in batches}

def production_order_component_issue_gap(orders):
    return {o['id']:max(0,o['required']-o['issued']) for o in orders}

def quality_defect_repair_success_by_type(defects):
    return {k:sum(d['fixed'] for d in defects if d['type']==k)/sum(d['type']==k for d in defects) for k in sorted({d['type'] for d in defects})}

def quality_inspection_missing_operator(checks):
    return [c['id'] for c in checks if not c.get('operator')]

def measurement_sensor_reading_range(readings):
    return max(readings)-min(readings)

def sample_lab_test_duplicate_request(requests):
    return sorted(k for k,v in Counter(r['sample']+'|'+r['method'] for r in requests).items() if v>1)

def audit_control_owner_workload(controls):
    return dict(Counter(c['owner'] for c in controls if not c['closed']))

def document_review_comment_resolution(docs):
    return {d['id']:d['comments']-d['resolved'] for d in docs}

def account_access_request_approval_age(requests,today):
    return {r['id']:(date.fromisoformat(today)-date.fromisoformat(r['created'])).days for r in requests if not r['approved']}

def backup_storage_free_capacity_days(free_gb,daily_growth):
    return math.floor(free_gb/daily_growth)

def data_string_trim_difference(values):
    return [i for i,v in enumerate(values) if v!=v.strip()]

def staff_equipment_return_deadline(staff,today):
    return [s['id'] for s in staff if s['return_due']<today and not s['returned']]

def shift_daily_paid_break_cost(shifts):
    return sum(s['paid_break_minutes']/60*s['hourly_rate'] for s in shifts)

def training_course_assessment_pass_gap(courses):
    return {c['id']:c['participants']-c['passed'] for c in courses}

def event_room_booking_setup_cost(rooms):
    return sum(r['setup_hours']*r['hourly_rate'] for r in rooms)

def exhibit_object_display_height_fit(objects,limit):
    return [o['id'] for o in objects if o['height']+o['stand_height']>limit]

def media_audio_file_size_estimate(seconds,bitrate_kbps):
    return seconds*bitrate_kbps/8000

def translation_project_review_word_capacity(reviewers):
    return sum(r['hours']*r['words_per_hour'] for r in reviewers)

def print_job_sheet_weight_estimate(sheets,area_m2,gsm):
    return sheets*area_m2*gsm/1000

def archive_record_box_weight_limit(boxes):
    return [b['id'] for b in boxes if sum(b['weights'])>b['limit']]

SPECS=[["purchase_supplier_order_frequency",[[{"supplier":"A"},{"supplier":"A"}]],{"A":2}],["supplier_quote_quantity_coverage",[[{"id":"A","capacity":20}],10],["A"]],["purchase_order_deposit_gap",[[{"id":"A","required_deposit":50,"paid":20}]],{"A":30}],["receipt_packaging_unit_variance",[[{"id":"A","units":21,"packs":2,"pack_size":10}]],{"A":1}],["contract_service_response_penalty",[[{"response":5,"limit":3}],10],20],["payment_bank_reference_normalization",[[" ab 12 "]],["AB12"]],["invoice_billing_period_duration",[[{"id":"A","start":"2026-01-01","end":"2026-01-10"}]],{"A":9}],["expense_receipt_attachment_count",[[{"id":"A","attachments":["X","Y"]}]],{"A":2}],["budget_project_contingency_usage",[[{"id":"A","contingency":100,"used":30}]],{"A":70}],["cash_expected_payment_week_group",[[{"week":"W1","amount":50}]],{"W1":50}],["customer_order_contact_number_gap",[[{"id":"A","delivery":True}]],["A"]],["customer_support_open_ticket_age",[[{"id":"A","opened":"2026-01-01","closed":False}],"2026-01-04"],{"A":3}],["lead_pipeline_expected_close_week",[[{"week":"W1","value":100}]],{"W1":100}],["campaign_ad_variant_click_share",[[{"id":"A","clicks":10},{"id":"B","clicks":30}]],{"A":0.25,"B":0.75}],["subscription_plan_feature_gap",[[{"id":"A","used_features":["X","Y"],"plan":"P"}],{"P":["X"]}],{"A":["Y"]}],["service_job_labor_margin",[[{"hours":2,"bill_rate":50,"cost_rate":30}]],40],["technician_job_travel_distance_gap",[[{"id":"A","actual_km":30,"planned_km":20}]],{"A":10}],["equipment_lease_buyout_comparison",[10,100,800],200],["maintenance_parts_delivery_deadline",[[{"id":"A","arrival":5,"needed":3}]],["A"]],["energy_meter_peak_interval_index",[[2,8,4]],1],["water_tank_daily_evaporation_estimate",[10,0.002],20],["waste_collection_bin_capacity_gap",[[{"id":"A","forecast":120,"capacity":100}]],{"A":20}],["recycling_material_sale_invoice_gap",[[{"weight":10,"price":5,"invoiced":40}]],10],["warehouse_pick_route_distance_estimate",[[[0,0],[2,3],[3,3]]],6],["warehouse_storage_bin_expiry_review",[[{"id":"A","review_due":"2026-01-01"}],"2026-01-02"],["A"]],["shipment_carrier_package_weight_variance",[[{"id":"A","carrier_weight":12,"declared_weight":10}]],{"A":2}],["delivery_route_unassigned_order_gap",[["A","B"],["A"]],["B"]],["inventory_stock_count_adjustment_cost",[[{"counted":8,"recorded":10,"cost":5}]],10],["production_batch_machine_setup_variance",[[{"id":"A","actual_setup":40,"planned_setup":30}]],{"A":10}],["production_order_component_issue_gap",[[{"id":"A","required":10,"issued":7}]],{"A":3}],["quality_defect_repair_success_by_type",[[{"type":"X","fixed":True},{"type":"X","fixed":False}]],{"X":0.5}],["quality_inspection_missing_operator",[[{"id":"A"}]],["A"]],["measurement_sensor_reading_range",[[2,8,4]],6],["sample_lab_test_duplicate_request",[[{"sample":"A","method":"X"},{"sample":"A","method":"X"}]],["A|X"]],["audit_control_owner_workload",[[{"owner":"A","closed":False}]],{"A":1}],["document_review_comment_resolution",[[{"id":"A","comments":10,"resolved":7}]],{"A":3}],["account_access_request_approval_age",[[{"id":"A","created":"2026-01-01","approved":False}],"2026-01-03"],{"A":2}],["backup_storage_free_capacity_days",[100,12],8],["data_string_trim_difference",[["a"," b "]],[1]],["staff_equipment_return_deadline",[[{"id":"A","return_due":"2026-01-01","returned":False}],"2026-01-02"],["A"]],["shift_daily_paid_break_cost",[[{"paid_break_minutes":30,"hourly_rate":20}]],10],["training_course_assessment_pass_gap",[[{"id":"A","participants":10,"passed":8}]],{"A":2}],["event_room_booking_setup_cost",[[{"setup_hours":2,"hourly_rate":30}]],60],["exhibit_object_display_height_fit",[[{"id":"A","height":80,"stand_height":30}],100],["A"]],["media_audio_file_size_estimate",[100,320],4],["translation_project_review_word_capacity",[[{"hours":2,"words_per_hour":500}]],1000],["print_job_sheet_weight_estimate",[100,0.1,100],1],["archive_record_box_weight_limit",[[{"id":"A","weights":[5,6],"limit":10}]],["A"]]]
