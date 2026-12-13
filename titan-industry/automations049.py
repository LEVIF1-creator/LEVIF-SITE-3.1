from datetime import date
from collections import Counter
import math
def purchase_supplier_order_quantity_dispersion(v):
    return max(v)-min(v)

def supplier_quote_warranty_value_comparison(rows):
    return {r['id']:r['price']/r['warranty_months'] for r in rows}

def purchase_order_line_receipt_completion(rows):
    return {r['id']:r['received']/r['ordered'] for r in rows}

def receipt_missing_inspection_record(rows):
    return [r['id'] for r in rows if r['inspection_required'] and not r.get('inspection')]

def contract_service_annual_visit_forecast(visits,months):
    return sum(visits)/months*12

def payment_processor_effective_net_rate(gross,net):
    return (gross-net)/gross

def invoice_line_missing_cost_center(rows):
    return [r['id'] for r in rows if not r.get('cost_center')]

def expense_receipt_payment_method_gap(rows):
    return [r['id'] for r in rows if not r.get('method')]

def budget_project_deliverable_weighted_progress(rows):
    return sum(r['weight']*r['progress'] for r in rows)/sum(r['weight'] for r in rows)

def cash_bank_balance_by_currency(rows):
    return {k:sum(r['balance'] for r in rows if r['currency']==k) for k in sorted({r['currency'] for r in rows})}

def customer_order_pickup_storage_cost(rows):
    return sum(r['days']*r['daily_rate'] for r in rows if not r['collected'])

def customer_support_ticket_priority_change_count(rows):
    return sum(a!=b for r in rows for a,b in zip(r['priorities'],r['priorities'][1:]))

def lead_pipeline_missing_expected_value(rows):
    return [r['id'] for r in rows if 'value' not in r]

def campaign_ad_variant_conversion_cost(rows):
    return {r['id']:r['cost']/r['conversions'] for r in rows if r['conversions']>0}

def subscription_billing_duplicate_period(rows):
    return sorted(k for k,v in Counter(r['account']+'|'+r['period'] for r in rows).items() if v>1)

def service_job_quote_material_price_gap(rows):
    return sum(r['qty']*(r['actual_price']-r['quoted_price']) for r in rows)

def technician_job_daily_equipment_conflict(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['equipment']==b['equipment'] and a['start']<b['end'] and b['start']<a['end']]

def equipment_lease_maintenance_inclusion_gap(rows):
    return [r['id'] for r in rows if r['maintenance_required'] and not r['included']]

def maintenance_parts_supplier_stock_gap(rows):
    return [r['id'] for r in rows if r['required']>r['local_stock']+r['supplier_stock']]

def energy_meter_daily_cost_per_unit(kwh,rate,units):
    return kwh*rate/units

def water_tank_refill_schedule_conflict(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['pump']==b['pump'] and a['start']<b['end'] and b['start']<a['end']]

def waste_collection_route_vehicle_cost(rows):
    return sum(r['km']*r['rate']+r['fixed'] for r in rows)

def recycling_material_sale_grade_gap(rows):
    return [r['id'] for r in rows if r['actual_grade']!=r['contract_grade']]

def warehouse_pick_order_batch_trace_gap(rows):
    return [r['id'] for r in rows if r['trace_required'] and not r.get('batch')]

def warehouse_storage_rack_occupancy_by_zone(rows):
    return {k:sum(r['occupied'] for r in rows if r['zone']==k)/sum(r['slots'] for r in rows if r['zone']==k) for k in sorted({r['zone'] for r in rows})}

def shipment_carrier_package_address_label_gap(rows):
    return [r['id'] for r in rows if r['label_address']!=r['order_address']]

def delivery_route_daily_driver_cost(rows):
    return sum(r['hours']*r['rate'] for r in rows)

def inventory_stock_count_missing_counter(rows):
    return [r['id'] for r in rows if not r.get('counter')]

def production_batch_machine_speed_loss_units(rows):
    return sum(max(0,r['target_speed']-r['actual_speed'])*r['minutes'] for r in rows)

def production_order_component_shortage_value(rows):
    return sum(max(0,r['required']-r['available'])*r['cost'] for r in rows)

def quality_defect_repair_total_turnaround(rows):
    return sum(r['completed']-r['opened'] for r in rows)

def quality_inspection_operator_failure_ratio(rows):
    return {k:sum(r['failed'] for r in rows if r['operator']==k)/sum(r['operator']==k for r in rows) for k in sorted({r['operator'] for r in rows})}

def measurement_sensor_reading_coefficient_variation(v):
    return math.sqrt(sum((x-sum(v)/len(v))**2 for x in v)/len(v))/(sum(v)/len(v))

def sample_lab_test_result_duplicate_id(rows):
    return sorted(k for k,v in Counter(r['result_id'] for r in rows).items() if v>1)

def audit_control_evidence_expired_count(rows,today):
    return sum(r['expiry']<today for r in rows)

def document_review_comment_reopen_ratio(rows):
    return sum(r['reopened'] for r in rows)/len(rows)

def account_access_request_duplicate_scope(rows):
    return sorted(k for k,v in Counter(r['account']+'|'+r['scope'] for r in rows if not r['decided']).items() if v>1)

def backup_storage_restore_read_cost(rows):
    return sum(r['restored_gb']*r['read_rate'] for r in rows)

def data_string_alphanumeric_check(v):
    return [x for x in v if not x.isalnum()]

def staff_equipment_issue_acknowledgment_gap(rows):
    return [r['id'] for r in rows if r['issued'] and not r['acknowledged']]

def shift_daily_holiday_premium_cost(rows):
    return sum(r['hours']*r['premium'] for r in rows if r['holiday'])

def training_course_assessment_improvement(rows):
    return {r['id']:r['post']-r['pre'] for r in rows}

def event_room_booking_cooling_cost(rows):
    return sum(r['hours']*r['kw']*r['rate'] for r in rows)

def exhibit_object_display_rotation_due(rows,today):
    return [r['id'] for r in rows if r['rotation_due']<=today]

def media_audio_track_sample_count(seconds,rate,channels):
    return seconds*rate*channels

def translation_project_review_unresolved_queries(rows):
    return sum(r['queries']-r['resolved'] for r in rows)

def print_job_sheet_lamination_cost(sheets,area,rate):
    return sheets*area*rate

def archive_record_box_move_schedule_gap(rows):
    return [r['id'] for r in rows if r['scheduled']>r['deadline']]

SPECS=[["purchase_supplier_order_quantity_dispersion",[[10,30]],20],["supplier_quote_warranty_value_comparison",[[{"id":"A","price":120,"warranty_months":12}]],{"A":10}],["purchase_order_line_receipt_completion",[[{"id":"A","received":5,"ordered":10}]],{"A":0.5}],["receipt_missing_inspection_record",[[{"id":"A","inspection_required":True}]],["A"]],["contract_service_annual_visit_forecast",[[2,4],2],36],["payment_processor_effective_net_rate",[100,95],0.05],["invoice_line_missing_cost_center",[[{"id":"A"}]],["A"]],["expense_receipt_payment_method_gap",[[{"id":"A"}]],["A"]],["budget_project_deliverable_weighted_progress",[[{"weight":2,"progress":0.5},{"weight":2,"progress":1}]],0.75],["cash_bank_balance_by_currency",[[{"currency":"EUR","balance":100}]],{"EUR":100}],["customer_order_pickup_storage_cost",[[{"days":3,"daily_rate":2,"collected":False}]],6],["customer_support_ticket_priority_change_count",[[{"priorities":["low","high","high"]}]],1],["lead_pipeline_missing_expected_value",[[{"id":"A"}]],["A"]],["campaign_ad_variant_conversion_cost",[[{"id":"A","cost":50,"conversions":5}]],{"A":10}],["subscription_billing_duplicate_period",[[{"account":"A","period":"P"},{"account":"A","period":"P"}]],["A|P"]],["service_job_quote_material_price_gap",[[{"qty":2,"actual_price":15,"quoted_price":10}]],10],["technician_job_daily_equipment_conflict",[[{"id":"A","equipment":"X","start":1,"end":3},{"id":"B","equipment":"X","start":2,"end":4}]],[["A","B"]]],["equipment_lease_maintenance_inclusion_gap",[[{"id":"A","maintenance_required":True,"included":False}]],["A"]],["maintenance_parts_supplier_stock_gap",[[{"id":"A","required":10,"local_stock":2,"supplier_stock":3}]],["A"]],["energy_meter_daily_cost_per_unit",[100,0.2,10],2],["water_tank_refill_schedule_conflict",[[{"id":"A","pump":"X","start":1,"end":3},{"id":"B","pump":"X","start":2,"end":4}]],[["A","B"]]],["waste_collection_route_vehicle_cost",[[{"km":10,"rate":2,"fixed":5}]],25],["recycling_material_sale_grade_gap",[[{"id":"A","actual_grade":"B","contract_grade":"A"}]],["A"]],["warehouse_pick_order_batch_trace_gap",[[{"id":"A","trace_required":True}]],["A"]],["warehouse_storage_rack_occupancy_by_zone",[[{"zone":"A","occupied":5,"slots":10}]],{"A":0.5}],["shipment_carrier_package_address_label_gap",[[{"id":"A","label_address":"X","order_address":"Y"}]],["A"]],["delivery_route_daily_driver_cost",[[{"hours":5,"rate":20}]],100],["inventory_stock_count_missing_counter",[[{"id":"A"}]],["A"]],["production_batch_machine_speed_loss_units",[[{"target_speed":10,"actual_speed":8,"minutes":5}]],10],["production_order_component_shortage_value",[[{"required":10,"available":8,"cost":5}]],10],["quality_defect_repair_total_turnaround",[[{"completed":10,"opened":2}]],8],["quality_inspection_operator_failure_ratio",[[{"operator":"A","failed":True},{"operator":"A","failed":False}]],{"A":0.5}],["measurement_sensor_reading_coefficient_variation",[[1,3]],0.5],["sample_lab_test_result_duplicate_id",[[{"result_id":"A"},{"result_id":"A"}]],["A"]],["audit_control_evidence_expired_count",[[{"expiry":"2026-01-01"}],"2026-01-02"],1],["document_review_comment_reopen_ratio",[[{"reopened":True},{"reopened":False}]],0.5],["account_access_request_duplicate_scope",[[{"account":"A","scope":"X","decided":False},{"account":"A","scope":"X","decided":False}]],["A|X"]],["backup_storage_restore_read_cost",[[{"restored_gb":100,"read_rate":0.2}]],20],["data_string_alphanumeric_check",[["A1","A-1"]],["A-1"]],["staff_equipment_issue_acknowledgment_gap",[[{"id":"A","issued":True,"acknowledged":False}]],["A"]],["shift_daily_holiday_premium_cost",[[{"hours":4,"premium":5,"holiday":True}]],20],["training_course_assessment_improvement",[[{"id":"A","post":80,"pre":60}]],{"A":20}],["event_room_booking_cooling_cost",[[{"hours":5,"kw":2,"rate":0.2}]],2],["exhibit_object_display_rotation_due",[[{"id":"A","rotation_due":"2026-01-01"}],"2026-01-02"],["A"]],["media_audio_track_sample_count",[10,48000,2],960000],["translation_project_review_unresolved_queries",[[{"queries":10,"resolved":7}]],3],["print_job_sheet_lamination_cost",[100,0.1,2],20],["archive_record_box_move_schedule_gap",[[{"id":"A","scheduled":5,"deadline":3}]],["A"]]]
