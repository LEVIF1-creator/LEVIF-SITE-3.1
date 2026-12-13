from datetime import date
from collections import Counter
import math
def purchase_supplier_order_quantity_cv(v):
    return math.sqrt(sum((x-sum(v)/len(v))**2 for x in v)/len(v))/(sum(v)/len(v))

def supplier_quote_delivery_cost_per_unit(rows):
    return {r['id']:(r['price']+r['delivery'])/r['qty'] for r in rows}

def purchase_order_line_unbilled_receipt_value(rows):
    return sum(max(0,r['received']-r['billed'])*r['price'] for r in rows)

def receipt_missing_quality_disposition(rows):
    return [r['id'] for r in rows if r['inspected'] and not r.get('disposition')]

def contract_service_visit_backlog_priority(rows):
    return [r['id'] for r in sorted(rows,key=lambda r:(r['due'],-r['priority'])) if not r['done']]

def payment_processor_dispute_recovery_ratio(rows):
    return sum(r['recovered'] for r in rows)/sum(r['amount'] for r in rows)

def invoice_line_missing_tax_category(rows):
    return [r['id'] for r in rows if not r.get('tax_category')]

def expense_receipt_reimbursement_balance(rows):
    return sum(r['approved']-r['paid'] for r in rows)

def budget_project_schedule_performance(earned,planned):
    return earned/planned

def cash_bank_balance_weighted_interest(rows):
    return sum(r['balance']*r['rate'] for r in rows)/sum(r['balance'] for r in rows)

def customer_order_pickup_daily_capacity_gap(rows):
    return {r['day']:max(0,r['orders']-r['capacity']) for r in rows}

def customer_support_ticket_resolution_percentile(v,p):
    return sorted(v)[max(0,math.ceil(len(v)*p)-1)]

def lead_pipeline_missing_budget_range(rows):
    return [r['id'] for r in rows if r['qualified'] and ('budget_min' not in r or 'budget_max' not in r)]

def campaign_ad_variant_margin_after_acquisition(rows):
    return {r['id']:r['revenue']-r['product_cost']-r['ad_cost'] for r in rows}

def subscription_billing_seat_change_history(rows):
    return {r['id']:sum(b-a for a,b in zip(r['seats'],r['seats'][1:])) for r in rows}

def service_job_quote_labor_rate_gap(rows):
    return sum(r['hours']*(r['actual_rate']-r['quoted_rate']) for r in rows)

def technician_job_daily_travel_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['tech']==b['tech'] and a['start']<b['end'] and b['start']<a['end']]

def equipment_lease_effective_cost_per_hour(total,hours):
    return total/hours

def maintenance_parts_supplier_alternative_gap(rows):
    return [r['id'] for r in rows if r['critical'] and len(set(r['suppliers']))<2]

def energy_meter_daily_peak_duration(rows,threshold):
    return sum(r['minutes'] for r in rows if r['kw']>=threshold)

def water_tank_refill_pump_energy_budget(rows):
    return sum(r['hours']*r['kw'] for r in rows)

def waste_collection_route_vehicle_utilization(rows):
    return sum(r['load'] for r in rows)/sum(r['capacity'] for r in rows)

def recycling_material_sale_grade_margin(rows):
    return {k:sum(r['weight']*(r['price']-r['cost']) for r in rows if r['grade']==k) for k in sorted({r['grade'] for r in rows})}

def warehouse_pick_order_serial_duplicate(rows):
    return sorted(k for k,v in Counter(s for r in rows for s in r['serials']).items() if v>1)

def warehouse_storage_rack_weight_headroom(rows):
    return {r['id']:r['limit']-sum(r['loads']) for r in rows}

def shipment_carrier_package_label_expiry(rows,today):
    return [r['id'] for r in rows if r['label_expiry']<today and not r['shipped']]

def delivery_route_daily_vehicle_fixed_cost(rows):
    return sum(r['daily_fixed'] for r in rows if r['used'])

def inventory_stock_count_missing_approval(rows):
    return [r['id'] for r in rows if r['variance']!=0 and not r['approved']]

def production_batch_machine_speed_weighted_average(rows):
    return sum(r['speed']*r['minutes'] for r in rows)/sum(r['minutes'] for r in rows)

def production_order_component_recovery_value(rows):
    return sum(r['recovered']*r['unit_value'] for r in rows)

def quality_defect_repair_turnaround_maximum(rows):
    return max(r['completed']-r['opened'] for r in rows)

def quality_inspection_operator_retest_cost(rows):
    return sum(r['minutes']/60*r['rate'] for r in rows if r['retest'])

def measurement_sensor_reading_mean_squared_error(actual,reference):
    return sum((a-b)**2 for a,b in zip(actual,reference))/len(actual)

def sample_lab_test_result_approval_queue(rows):
    return [r['id'] for r in sorted(rows,key=lambda r:r['due']) if r['ready'] and not r['approved']]

def audit_control_evidence_expiry_by_owner(rows,today):
    return dict(Counter(r['owner'] for r in rows if r['expiry']<today))

def document_review_comment_resolution_ratio(rows):
    return sum(r['resolved'] for r in rows)/len(rows)

def account_access_request_missing_justification(rows):
    return [r['id'] for r in rows if not r.get('justification')]

def backup_storage_restore_parallel_capacity(sizes,bandwidth):
    return sum(sizes)/bandwidth

def data_string_forbidden_token_gap(values,tokens):
    return [v for v in values if any(t in v for t in tokens)]

def staff_equipment_issue_replacement_calendar(rows):
    return {k:sum(r['cost'] for r in rows if r['due'][:7]==k) for k in sorted({r['due'][:7] for r in rows})}

def shift_daily_split_shift_gap_minutes(rows):
    return sum(max(0,b[0]-a[1]) for r in rows for a,b in zip(r['segments'],r['segments'][1:]))

def training_course_assessment_pass_by_module(rows,threshold):
    return {k:sum(r['score']>=threshold for r in rows if r['module']==k) for k in sorted({r['module'] for r in rows})}

def event_room_booking_water_cost(rows):
    return sum(r['liters']/1000*r['rate'] for r in rows)

def exhibit_object_display_rotation_staff_hours(rows):
    return sum(r['moves']*r['staff']*r['minutes']/60 for r in rows)

def media_audio_track_pcm_transfer_seconds(bytes_count,bytes_per_second):
    return bytes_count/bytes_per_second

def translation_project_review_query_priority(rows):
    return [r['id'] for r in sorted(rows,key=lambda r:(-r['severity'],r['due'])) if not r['resolved']]

def print_job_sheet_lamination_roll_count(area,roll_area):
    return math.ceil(area/roll_area)

def archive_record_box_move_vehicle_cost(trips,cost):
    return trips*cost

SPECS=[["purchase_supplier_order_quantity_cv",[[10,30]],0.5],["supplier_quote_delivery_cost_per_unit",[[{"id":"A","price":100,"delivery":20,"qty":10}]],{"A":12}],["purchase_order_line_unbilled_receipt_value",[[{"received":12,"billed":10,"price":5}]],10],["receipt_missing_quality_disposition",[[{"id":"A","inspected":True}]],["A"]],["contract_service_visit_backlog_priority",[[{"id":"A","due":2,"priority":1,"done":False},{"id":"B","due":1,"priority":2,"done":False}]],["B","A"]],["payment_processor_dispute_recovery_ratio",[[{"recovered":40,"amount":100}]],0.4],["invoice_line_missing_tax_category",[[{"id":"A"}]],["A"]],["expense_receipt_reimbursement_balance",[[{"approved":100,"paid":80}]],20],["budget_project_schedule_performance",[80,100],0.8],["cash_bank_balance_weighted_interest",[[{"balance":100,"rate":0.02},{"balance":100,"rate":0.04}]],0.03],["customer_order_pickup_daily_capacity_gap",[[{"day":"A","orders":12,"capacity":10}]],{"A":2}],["customer_support_ticket_resolution_percentile",[[10,20,40],0.9],40],["lead_pipeline_missing_budget_range",[[{"id":"A","qualified":True}]],["A"]],["campaign_ad_variant_margin_after_acquisition",[[{"id":"A","revenue":100,"product_cost":40,"ad_cost":20}]],{"A":40}],["subscription_billing_seat_change_history",[[{"id":"A","seats":[5,8,7]}]],{"A":2}],["service_job_quote_labor_rate_gap",[[{"hours":2,"actual_rate":50,"quoted_rate":40}]],20],["technician_job_daily_travel_overlap",[[{"id":"A","tech":"T","start":1,"end":3},{"id":"B","tech":"T","start":2,"end":4}]],[["A","B"]]],["equipment_lease_effective_cost_per_hour",[1000,200],5],["maintenance_parts_supplier_alternative_gap",[[{"id":"A","critical":True,"suppliers":["X"]}]],["A"]],["energy_meter_daily_peak_duration",[[{"minutes":15,"kw":10},{"minutes":15,"kw":5}],8],15],["water_tank_refill_pump_energy_budget",[[{"hours":2,"kw":3}]],6],["waste_collection_route_vehicle_utilization",[[{"load":80,"capacity":100}]],0.8],["recycling_material_sale_grade_margin",[[{"grade":"A","weight":10,"price":3,"cost":2}]],{"A":10}],["warehouse_pick_order_serial_duplicate",[[{"serials":["X","Y"]},{"serials":["X"]}]],["X"]],["warehouse_storage_rack_weight_headroom",[[{"id":"A","limit":100,"loads":[20,30]}]],{"A":50}],["shipment_carrier_package_label_expiry",[[{"id":"A","label_expiry":"2026-01-01","shipped":False}],"2026-01-02"],["A"]],["delivery_route_daily_vehicle_fixed_cost",[[{"daily_fixed":30,"used":True}]],30],["inventory_stock_count_missing_approval",[[{"id":"A","variance":2,"approved":False}]],["A"]],["production_batch_machine_speed_weighted_average",[[{"speed":10,"minutes":1},{"speed":20,"minutes":3}]],17.5],["production_order_component_recovery_value",[[{"recovered":3,"unit_value":5}]],15],["quality_defect_repair_turnaround_maximum",[[{"completed":10,"opened":2},{"completed":5,"opened":1}]],8],["quality_inspection_operator_retest_cost",[[{"minutes":30,"rate":40,"retest":True}]],20],["measurement_sensor_reading_mean_squared_error",[[1,3],[2,2]],1],["sample_lab_test_result_approval_queue",[[{"id":"A","due":2,"ready":True,"approved":False}]],["A"]],["audit_control_evidence_expiry_by_owner",[[{"owner":"A","expiry":"2026-01-01"}],"2026-01-02"],{"A":1}],["document_review_comment_resolution_ratio",[[{"resolved":True},{"resolved":False}]],0.5],["account_access_request_missing_justification",[[{"id":"A"}]],["A"]],["backup_storage_restore_parallel_capacity",[[100,200],50],6],["data_string_forbidden_token_gap",[["abc","xyz"],["xy"]],["xyz"]],["staff_equipment_issue_replacement_calendar",[[{"due":"2026-01-01","cost":50}]],{"2026-01":50}],["shift_daily_split_shift_gap_minutes",[[{"segments":[[0,120],[180,300]]}]],60],["training_course_assessment_pass_by_module",[[{"module":"A","score":80},{"module":"A","score":40}],60],{"A":1}],["event_room_booking_water_cost",[[{"liters":500,"rate":4}]],2],["exhibit_object_display_rotation_staff_hours",[[{"moves":2,"staff":3,"minutes":30}]],3],["media_audio_track_pcm_transfer_seconds",[1000000,100000],10],["translation_project_review_query_priority",[[{"id":"A","severity":1,"due":2,"resolved":False},{"id":"B","severity":2,"due":3,"resolved":False}]],["B","A"]],["print_job_sheet_lamination_roll_count",[110,50],3],["archive_record_box_move_vehicle_cost",[3,40],120]]
