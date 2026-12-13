from datetime import date
from collections import Counter
import math
def purchase_supplier_order_quantity_mad(v):
    return sum(abs(x-sum(v)/len(v)) for x in v)/len(v)

def supplier_quote_pack_size_waste(qty,pack):
    return math.ceil(qty/pack)*pack-qty

def purchase_order_line_unreceived_tax_value(rows):
    return sum(max(0,r['ordered']-r['received'])*r['price']*r['tax'] for r in rows)

def receipt_missing_quarantine_location(rows):
    return [r['id'] for r in rows if r['quarantined'] and not r.get('location')]

def contract_service_visit_backlog_cost(rows):
    return sum(r['hours']*r['rate'] for r in rows if not r['done'])

def payment_processor_dispute_deadline_queue(rows,today):
    return [r['id'] for r in rows if not r['closed'] and r['deadline']<=today]

def invoice_line_missing_delivery_date(rows):
    return [r['id'] for r in rows if r['physical'] and not r.get('delivery_date')]

def expense_receipt_reimbursement_delay(rows):
    return {r['id']:r['paid_day']-r['approved_day'] for r in rows}

def budget_project_cost_performance_index(earned,actual):
    return earned/actual

def cash_bank_balance_interest_projection(rows):
    return sum(r['balance']*r['rate']*r['days']/365 for r in rows)

def customer_order_pickup_daily_weight(rows):
    return {k:sum(r['weight'] for r in rows if r['day']==k) for k in sorted({r['day'] for r in rows})}

def customer_support_ticket_resolution_sla_cost(rows):
    return sum(r['penalty'] for r in rows if r['minutes']>r['limit'])

def lead_pipeline_missing_product_interest(rows):
    return [r['id'] for r in rows if not r.get('products')]

def campaign_ad_variant_incremental_margin(rows):
    return {r['id']:r['incremental_units']*r['unit_margin']-r['cost'] for r in rows}

def subscription_billing_seat_day_total(rows):
    return sum(r['seats']*r['days'] for r in rows)

def service_job_quote_travel_cost_gap(rows):
    return sum(r['actual_km']*r['rate']-r['quoted_cost'] for r in rows)

def technician_job_daily_tool_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if set(a['tools'])&set(b['tools']) and a['start']<b['end'] and b['start']<a['end']]

def equipment_lease_effective_cost_per_output(cost,units):
    return cost/units

def maintenance_parts_supplier_order_consolidation(rows):
    return {k:sum(r['qty'] for r in rows if r['supplier']==k) for k in sorted({r['supplier'] for r in rows})}

def energy_meter_daily_peak_excess_kwh(rows,limit):
    return sum(max(0,r['kw']-limit)*r['minutes']/60 for r in rows)

def water_tank_refill_pump_runtime_gap(rows):
    return sum(max(0,r['required_minutes']-r['available_minutes']) for r in rows)

def waste_collection_route_vehicle_trip_count(rows):
    return sum(math.ceil(r['weight']/r['capacity']) for r in rows)

def recycling_material_sale_grade_yield(rows):
    return {r['grade']:r['accepted']/r['input'] for r in rows}

def warehouse_pick_order_serial_format_gap(rows,prefix):
    return [s for r in rows for s in r['serials'] if not s.startswith(prefix)]

def warehouse_storage_rack_volume_headroom(rows):
    return {r['id']:r['volume']-sum(r['occupied']) for r in rows}

def shipment_carrier_package_label_reprint_cost(rows):
    return sum(r['reprints']*r['unit_cost'] for r in rows)

def delivery_route_daily_vehicle_variable_cost(rows):
    return sum(r['km']*r['variable_rate'] for r in rows)

def inventory_stock_count_missing_recount(rows):
    return [r['id'] for r in rows if abs(r['variance'])>r['limit'] and not r['recounted']]

def production_batch_machine_speed_minimum_gap(rows):
    return [r['id'] for r in rows if min(r['speeds'])<r['minimum']]

def production_order_component_recovery_ratio(rows):
    return sum(r['recovered'] for r in rows)/sum(r['scrapped'] for r in rows)

def quality_defect_repair_turnaround_sla_ratio(rows):
    return sum(r['completed']-r['opened']<=r['sla'] for r in rows)/len(rows)

def quality_inspection_operator_retest_minutes(rows):
    return sum(r['minutes'] for r in rows if r['retest'])

def measurement_sensor_reading_root_mean_squared_error(a,b):
    return math.sqrt(sum((x-y)**2 for x,y in zip(a,b))/len(a))

def sample_lab_test_result_approval_workload(rows):
    return {k:sum(r['minutes'] for r in rows if r['reviewer']==k and not r['approved']) for k in sorted({r['reviewer'] for r in rows})}

def audit_control_evidence_expiry_by_category(rows,today):
    return dict(Counter(r['category'] for r in rows if r['expiry']<today))

def document_review_comment_resolution_cost(rows):
    return sum(r['hours']*r['rate'] for r in rows if r['resolved'])

def account_access_request_missing_expiry(rows):
    return [r['id'] for r in rows if r['temporary'] and not r.get('expiry')]

def backup_storage_restore_parallel_batch_count(sizes,capacity):
    return math.ceil(sum(sizes)/capacity)

def data_string_required_token_gap(values,token):
    return [v for v in values if token not in v]

def staff_equipment_issue_replacement_priority(rows):
    return [r['id'] for r in sorted(rows,key=lambda r:(-r['criticality'],r['due']))]

def shift_daily_split_shift_segment_count(rows):
    return sum(len(r['segments']) for r in rows)

def training_course_assessment_pass_rate_by_module(rows,threshold):
    return {k:sum(r['score']>=threshold for r in rows if r['module']==k)/sum(r['module']==k for r in rows) for k in sorted({r['module'] for r in rows})}

def event_room_booking_cleaning_supply_cost(rows):
    return sum(r['qty']*r['price'] for r in rows)

def exhibit_object_display_rotation_crate_gap(rows):
    return [r['id'] for r in rows if r['objects']>r['crates']*r['capacity']]

def media_audio_track_pcm_archive_cost(bytes_count,rate):
    return bytes_count/1000000000*rate

def translation_project_review_query_resolution_ratio(rows):
    return sum(r['resolved'] for r in rows)/len(rows)

def print_job_sheet_lamination_setup_time(jobs,minutes):
    return jobs*minutes

def archive_record_box_move_staff_hours(rows):
    return sum(r['staff']*r['minutes']/60 for r in rows)

SPECS=[["purchase_supplier_order_quantity_mad",[[10,30]],10],["supplier_quote_pack_size_waste",[23,10],7],["purchase_order_line_unreceived_tax_value",[[{"ordered":10,"received":5,"price":20,"tax":0.2}]],20],["receipt_missing_quarantine_location",[[{"id":"A","quarantined":True}]],["A"]],["contract_service_visit_backlog_cost",[[{"hours":2,"rate":30,"done":False}]],60],["payment_processor_dispute_deadline_queue",[[{"id":"A","closed":False,"deadline":"2026-01-01"}],"2026-01-02"],["A"]],["invoice_line_missing_delivery_date",[[{"id":"A","physical":True}]],["A"]],["expense_receipt_reimbursement_delay",[[{"id":"A","paid_day":8,"approved_day":3}]],{"A":5}],["budget_project_cost_performance_index",[80,100],0.8],["cash_bank_balance_interest_projection",[[{"balance":3650,"rate":0.1,"days":10}]],10],["customer_order_pickup_daily_weight",[[{"day":"A","weight":20}]],{"A":20}],["customer_support_ticket_resolution_sla_cost",[[{"penalty":50,"minutes":60,"limit":30}]],50],["lead_pipeline_missing_product_interest",[[{"id":"A"}]],["A"]],["campaign_ad_variant_incremental_margin",[[{"id":"A","incremental_units":10,"unit_margin":5,"cost":20}]],{"A":30}],["subscription_billing_seat_day_total",[[{"seats":5,"days":10}]],50],["service_job_quote_travel_cost_gap",[[{"actual_km":50,"rate":0.5,"quoted_cost":20}]],5],["technician_job_daily_tool_overlap",[[{"id":"A","tools":["X"],"start":1,"end":3},{"id":"B","tools":["X"],"start":2,"end":4}]],[["A","B"]]],["equipment_lease_effective_cost_per_output",[1000,500],2],["maintenance_parts_supplier_order_consolidation",[[{"supplier":"A","qty":3},{"supplier":"A","qty":2}]],{"A":5}],["energy_meter_daily_peak_excess_kwh",[[{"kw":12,"minutes":30}],10],1],["water_tank_refill_pump_runtime_gap",[[{"required_minutes":60,"available_minutes":40}]],20],["waste_collection_route_vehicle_trip_count",[[{"weight":250,"capacity":100}]],3],["recycling_material_sale_grade_yield",[[{"grade":"A","accepted":80,"input":100}]],{"A":0.8}],["warehouse_pick_order_serial_format_gap",[[{"serials":["AB1","XY2"]}],"AB"],["XY2"]],["warehouse_storage_rack_volume_headroom",[[{"id":"A","volume":100,"occupied":[20,30]}]],{"A":50}],["shipment_carrier_package_label_reprint_cost",[[{"reprints":3,"unit_cost":2}]],6],["delivery_route_daily_vehicle_variable_cost",[[{"km":100,"variable_rate":0.2}]],20],["inventory_stock_count_missing_recount",[[{"id":"A","variance":5,"limit":2,"recounted":False}]],["A"]],["production_batch_machine_speed_minimum_gap",[[{"id":"A","speeds":[5,10],"minimum":6}]],["A"]],["production_order_component_recovery_ratio",[[{"recovered":3,"scrapped":10}]],0.3],["quality_defect_repair_turnaround_sla_ratio",[[{"completed":10,"opened":2,"sla":9}]],1],["quality_inspection_operator_retest_minutes",[[{"minutes":30,"retest":True}]],30],["measurement_sensor_reading_root_mean_squared_error",[[1,3],[2,2]],1],["sample_lab_test_result_approval_workload",[[{"reviewer":"A","minutes":20,"approved":False}]],{"A":20}],["audit_control_evidence_expiry_by_category",[[{"category":"A","expiry":"2026-01-01"}],"2026-01-02"],{"A":1}],["document_review_comment_resolution_cost",[[{"hours":2,"rate":30,"resolved":True}]],60],["account_access_request_missing_expiry",[[{"id":"A","temporary":True}]],["A"]],["backup_storage_restore_parallel_batch_count",[[100,200],100],3],["data_string_required_token_gap",[["abc","xyz"],"a"],["xyz"]],["staff_equipment_issue_replacement_priority",[[{"id":"A","criticality":1,"due":2},{"id":"B","criticality":2,"due":3}]],["B","A"]],["shift_daily_split_shift_segment_count",[[{"segments":[[0,120],[180,300]]}]],2],["training_course_assessment_pass_rate_by_module",[[{"module":"A","score":80},{"module":"A","score":40}],60],{"A":0.5}],["event_room_booking_cleaning_supply_cost",[[{"qty":5,"price":4}]],20],["exhibit_object_display_rotation_crate_gap",[[{"id":"A","objects":10,"crates":2,"capacity":4}]],["A"]],["media_audio_track_pcm_archive_cost",[1000000000,2],2],["translation_project_review_query_resolution_ratio",[[{"resolved":True},{"resolved":False}]],0.5],["print_job_sheet_lamination_setup_time",[3,10],30],["archive_record_box_move_staff_hours",[[{"staff":2,"minutes":30}]],1]]
