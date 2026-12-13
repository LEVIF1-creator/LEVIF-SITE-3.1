from datetime import date
from collections import Counter
import math
def purchase_supplier_order_value_median(values):
    return (sorted(values)[(len(values)-1)//2]+sorted(values)[len(values)//2])/2

def supplier_quote_transport_inclusion_gap(quotes):
    return [q['id'] for q in quotes if not q['transport_included']]

def purchase_order_line_tax_amount(lines):
    return round(sum(l['net']*l['rate'] for l in lines),2)

def receipt_batch_label_mismatch(receipts):
    return [r['id'] for r in receipts if r['label']!=r['expected']]

def contract_service_unused_visit_value(contracts):
    return sum(max(0,c['included']-c['used'])*c['rate'] for c in contracts)

def payment_processor_fee_percentage(gross,fees):
    return fees/gross*100

def invoice_line_service_code_gap(lines,codes):
    return [l['id'] for l in lines if l['code'] not in codes]

def expense_receipt_date_range_check(claims,start,end):
    return [c['id'] for c in claims if not start<=c['date']<=end]

def budget_project_remaining_monthly_rate(remaining,months):
    return remaining/months

def cash_bank_transfer_fee_total(transfers):
    return sum(t['fee'] for t in transfers)

def customer_order_pickup_deadline_gap(orders,today):
    return [o['id'] for o in orders if o['pickup_due']<today and not o['collected']]

def customer_support_resolution_cost(tickets):
    return sum(t['minutes']/60*t['rate'] for t in tickets)

def lead_pipeline_missing_next_action(leads):
    return [l['id'] for l in leads if not l.get('next_action')]

def campaign_ad_variant_impression_share(variants):
    return {v['id']:v['impressions']/sum(x['impressions'] for x in variants) for v in variants}

def subscription_billing_credit_application(balance,credit):
    return [max(0,balance-credit),max(0,credit-balance)]

def service_job_quote_expired_queue(jobs,today):
    return [j['id'] for j in jobs if j['quote_expiry']<today and not j['accepted']]

def technician_job_daily_billable_ratio(jobs):
    return sum(j['billable'] for j in jobs)/sum(j['total'] for j in jobs)

def equipment_lease_insurance_cost_gap(assets):
    return sum(a['actual_insurance']-a['budget_insurance'] for a in assets)

def maintenance_parts_reorder_leadtime_gap(parts):
    return [p['id'] for p in parts if p['stock']<p['daily_use']*p['lead_days']]

def energy_meter_daily_consumption_variance(days):
    return {d['id']:d['actual']-d['baseline'] for d in days}

def water_tank_refill_duration(current,target,flow):
    return max(0,target-current)/flow

def waste_collection_route_bin_count(routes):
    return {r['id']:len(r['bins']) for r in routes}

def recycling_material_sale_net_weight(loads):
    return sum(l['gross']-l['tare'] for l in loads)

def warehouse_pick_order_weight_total(orders):
    return {o['id']:sum(l['qty']*l['weight'] for l in o['lines']) for o in orders}

def warehouse_storage_rack_inspection_due(racks,today):
    return [r['id'] for r in racks if r['inspection_due']<=today]

def shipment_carrier_package_dimension_gap(packages,limit):
    return [p['id'] for p in packages if max(p['dimensions'])>limit]

def delivery_route_daily_stop_variance(routes):
    return {r['id']:r['actual_stops']-r['planned_stops'] for r in routes}

def inventory_stock_count_missing_location(items):
    return [i['id'] for i in items if not i.get('location')]

def production_batch_machine_utilization_ratio(batches):
    return sum(b['running'] for b in batches)/sum(b['available'] for b in batches)

def production_order_component_scrap_cost(orders):
    return sum(o['scrap_qty']*o['unit_cost'] for o in orders)

def quality_defect_repair_labor_cost(defects):
    return sum(d['hours']*d['rate'] for d in defects)

def quality_inspection_operator_certification_gap(checks):
    return [c['id'] for c in checks if c['method'] not in c['certifications']]

def measurement_sensor_reading_standard_deviation(values):
    return math.sqrt(sum((v-sum(values)/len(values))**2 for v in values)/len(values))

def sample_lab_test_result_approval_gap(tests):
    return [t['id'] for t in tests if t['result_ready'] and not t['approved']]

def audit_control_evidence_format_gap(controls,formats):
    return [c['id'] for c in controls if c['format'] not in formats]

def document_review_comment_age(comments,today):
    return {c['id']:(date.fromisoformat(today)-date.fromisoformat(c['created'])).days for c in comments if not c['resolved']}

def account_access_request_department_counts(requests):
    return dict(Counter(r['department'] for r in requests))

def backup_storage_compression_saving(original,compressed):
    return 1-compressed/original

def data_string_case_mismatch(values):
    return [v for v in values if v!=v.upper()]

def staff_equipment_issue_date_gap(staff,today):
    return [s['id'] for s in staff if s['issue_due']<today and not s['issued']]

def shift_daily_unpaid_break_total(shifts):
    return sum(s['unpaid_break'] for s in shifts)

def training_course_assessment_score_range(scores):
    return max(scores)-min(scores)

def event_room_booking_av_cost(rooms):
    return sum(r['av_hours']*r['av_rate'] for r in rooms)

def exhibit_object_display_depth_fit(objects,limit):
    return [o['id'] for o in objects if o['depth']+o['clearance']>limit]

def media_audio_track_peak_gap(tracks,limit):
    return [t['id'] for t in tracks if t['peak']>limit]

def translation_project_review_progress_ratio(jobs):
    return sum(j['reviewed'] for j in jobs)/sum(j['total'] for j in jobs)

def print_job_sheet_cutting_time(sheets,per_stack,minutes):
    return math.ceil(sheets/per_stack)*minutes

def archive_record_box_free_capacity(boxes):
    return {b['id']:b['capacity']-sum(b['volumes']) for b in boxes}

SPECS=[["purchase_supplier_order_value_median",[[10,20,30]],20],["supplier_quote_transport_inclusion_gap",[[{"id":"A","transport_included":False}]],["A"]],["purchase_order_line_tax_amount",[[{"net":100,"rate":0.2}]],20],["receipt_batch_label_mismatch",[[{"id":"A","label":"X","expected":"Y"}]],["A"]],["contract_service_unused_visit_value",[[{"included":10,"used":8,"rate":50}]],100],["payment_processor_fee_percentage",[100,3],3],["invoice_line_service_code_gap",[[{"id":"A","code":"X"}],["Y"]],["A"]],["expense_receipt_date_range_check",[[{"id":"A","date":"2026-01-01"}],"2026-02-01","2026-03-01"],["A"]],["budget_project_remaining_monthly_rate",[300,3],100],["cash_bank_transfer_fee_total",[[{"fee":3},{"fee":4}]],7],["customer_order_pickup_deadline_gap",[[{"id":"A","pickup_due":"2026-01-01","collected":False}],"2026-01-02"],["A"]],["customer_support_resolution_cost",[[{"minutes":30,"rate":40}]],20],["lead_pipeline_missing_next_action",[[{"id":"A"}]],["A"]],["campaign_ad_variant_impression_share",[[{"id":"A","impressions":25},{"id":"B","impressions":75}]],{"A":0.25,"B":0.75}],["subscription_billing_credit_application",[50,70],[0,20]],["service_job_quote_expired_queue",[[{"id":"A","quote_expiry":"2026-01-01","accepted":False}],"2026-01-02"],["A"]],["technician_job_daily_billable_ratio",[[{"billable":6,"total":8}]],0.75],["equipment_lease_insurance_cost_gap",[[{"actual_insurance":120,"budget_insurance":100}]],20],["maintenance_parts_reorder_leadtime_gap",[[{"id":"A","stock":5,"daily_use":2,"lead_days":3}]],["A"]],["energy_meter_daily_consumption_variance",[[{"id":"A","actual":120,"baseline":100}]],{"A":20}],["water_tank_refill_duration",[20,100,10],8],["waste_collection_route_bin_count",[[{"id":"A","bins":["X","Y"]}]],{"A":2}],["recycling_material_sale_net_weight",[[{"gross":100,"tare":20}]],80],["warehouse_pick_order_weight_total",[[{"id":"A","lines":[{"qty":3,"weight":2}]}]],{"A":6}],["warehouse_storage_rack_inspection_due",[[{"id":"A","inspection_due":"2026-01-01"}],"2026-01-02"],["A"]],["shipment_carrier_package_dimension_gap",[[{"id":"A","dimensions":[10,20,30]}],25],["A"]],["delivery_route_daily_stop_variance",[[{"id":"A","actual_stops":12,"planned_stops":10}]],{"A":2}],["inventory_stock_count_missing_location",[[{"id":"A"}]],["A"]],["production_batch_machine_utilization_ratio",[[{"running":40,"available":80}]],0.5],["production_order_component_scrap_cost",[[{"scrap_qty":3,"unit_cost":4}]],12],["quality_defect_repair_labor_cost",[[{"hours":2,"rate":30}]],60],["quality_inspection_operator_certification_gap",[[{"id":"A","method":"X","certifications":["Y"]}]],["A"]],["measurement_sensor_reading_standard_deviation",[[1,3]],1],["sample_lab_test_result_approval_gap",[[{"id":"A","result_ready":True,"approved":False}]],["A"]],["audit_control_evidence_format_gap",[[{"id":"A","format":"txt"}],["pdf"]],["A"]],["document_review_comment_age",[[{"id":"A","created":"2026-01-01","resolved":False}],"2026-01-03"],{"A":2}],["account_access_request_department_counts",[[{"department":"A"},{"department":"A"}]],{"A":2}],["backup_storage_compression_saving",[100,25],0.75],["data_string_case_mismatch",[["ABC","abc"]],["abc"]],["staff_equipment_issue_date_gap",[[{"id":"A","issue_due":"2026-01-01","issued":False}],"2026-01-02"],["A"]],["shift_daily_unpaid_break_total",[[{"unpaid_break":20},{"unpaid_break":30}]],50],["training_course_assessment_score_range",[[60,80]],20],["event_room_booking_av_cost",[[{"av_hours":2,"av_rate":50}]],100],["exhibit_object_display_depth_fit",[[{"id":"A","depth":80,"clearance":30}],100],["A"]],["media_audio_track_peak_gap",[[{"id":"A","peak":-1}],-3],["A"]],["translation_project_review_progress_ratio",[[{"reviewed":50,"total":100}]],0.5],["print_job_sheet_cutting_time",[250,100,5],15],["archive_record_box_free_capacity",[[{"id":"A","capacity":100,"volumes":[20,30]}]],{"A":50}]]
