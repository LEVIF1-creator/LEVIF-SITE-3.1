from datetime import date
from collections import Counter
import math
def purchase_supplier_open_order_count(rows):
    return dict(Counter(r['supplier'] for r in rows if not r['closed']))

def supplier_quote_installation_cost(rows):
    return {r['id']:r['price']+r['installation'] for r in rows}

def purchase_order_line_remaining_value(rows):
    return sum((r['ordered']-r['received'])*r['price'] for r in rows)

def receipt_missing_purchase_order(rows):
    return [r['id'] for r in rows if not r.get('purchase_order')]

def contract_service_quarterly_visit_gap(rows):
    return {r['id']:max(0,r['quarter_target']-sum(r['monthly_visits'])) for r in rows}

def payment_processor_variable_fee_total(rows):
    return sum(r['amount']*r['rate'] for r in rows)

def invoice_line_zero_price_check(rows):
    return [r['id'] for r in rows if r['price']==0 and not r['free']]

def expense_receipt_currency_gap(rows):
    return [r['id'] for r in rows if not r.get('currency')]

def budget_project_remaining_deliverable_cost(remaining,count):
    return remaining/count

def cash_bank_fee_by_account(rows):
    return {k:sum(r['fee'] for r in rows if r['account']==k) for k in sorted({r['account'] for r in rows})}

def customer_order_pickup_delay_days(rows,today):
    return {r['id']:max(0,(date.fromisoformat(today)-date.fromisoformat(r['due'])).days) for r in rows if not r['collected']}

def customer_support_ticket_attachment_gap(rows):
    return [r['id'] for r in rows if r['requires_attachment'] and not r['attachments']]

def lead_pipeline_missing_contact_channel(rows):
    return [r['id'] for r in rows if not r.get('channel')]

def campaign_ad_variant_profit_share(rows):
    return {r['id']:(r['revenue']-r['cost'])/sum(x['revenue']-x['cost'] for x in rows) for r in rows}

def subscription_billing_currency_gap(rows):
    return [r['id'] for r in rows if r['invoice_currency']!=r['plan_currency']]

def service_job_quote_approval_delay(rows):
    return {r['id']:r['approved_day']-r['sent_day'] for r in rows}

def technician_job_daily_parts_volume(rows):
    return sum(r['qty']*r['volume'] for r in rows)

def equipment_lease_residual_value_gap(rows):
    return sum(r['residual']-r['market'] for r in rows)

def maintenance_parts_bin_assignment_gap(rows):
    return [r['id'] for r in rows if r['stock']>0 and not r.get('bin')]

def energy_meter_daily_peak_cost(rows):
    return max(r['kwh']*r['rate'] for r in rows)

def water_tank_refill_volume_total(rows):
    return sum(max(0,r['target']-r['level']) for r in rows)

def waste_collection_route_duplicate_bins(bins):
    return sorted(k for k,v in Counter(bins).items() if v>1)

def recycling_material_sale_dry_value(weight,moisture,price):
    return weight*(1-moisture)*price

def warehouse_pick_order_temperature_gap(rows):
    return [r['id'] for r in rows if not r['min']<=r['temperature']<=r['max']]

def warehouse_storage_rack_empty_slots(rows):
    return {r['id']:r['slots']-r['occupied'] for r in rows}

def shipment_carrier_package_fragile_label_gap(rows):
    return [r['id'] for r in rows if r['fragile'] and not r['label']]

def delivery_route_daily_parking_cost(rows):
    return sum(sum(r['parking']) for r in rows)

def inventory_stock_count_missing_batch(rows):
    return [r['id'] for r in rows if r['batch_tracked'] and not r.get('batch')]

def production_batch_machine_speed_ratio(rows):
    return {r['id']:r['actual_speed']/r['target_speed'] for r in rows}

def production_order_component_reserved_value(rows):
    return sum(r['reserved']*r['cost'] for r in rows)

def quality_defect_repair_external_cost(rows):
    return sum(r['external_cost'] for r in rows if r['outsourced'])

def quality_inspection_operator_method_counts(rows):
    return dict(Counter(r['method'] for r in rows))

def measurement_sensor_reading_mean_absolute_deviation(values):
    return sum(abs(v-sum(values)/len(values)) for v in values)/len(values)

def sample_lab_test_result_reference_gap(rows):
    return [r['id'] for r in rows if not r.get('reference')]

def audit_control_evidence_date_gap(rows):
    return [r['id'] for r in rows if not r.get('date')]

def document_review_comment_priority_counts(rows):
    return dict(Counter(r['priority'] for r in rows if not r['resolved']))

def account_access_request_pending_by_role(rows):
    return dict(Counter(r['role'] for r in rows if not r['decided']))

def backup_storage_immutable_coverage(rows):
    return sum(r['gb'] for r in rows if r['immutable'])/sum(r['gb'] for r in rows)

def data_string_alpha_only_check(values):
    return [v for v in values if not v.isalpha()]

def staff_equipment_issue_condition_gap(rows):
    return [r['id'] for r in rows if not r.get('condition')]

def shift_daily_weekend_premium_cost(rows):
    return sum(r['hours']*r['premium'] for r in rows if r['weekend'])

def training_course_assessment_absence_count(rows):
    return sum(r['registered']-r['attended'] for r in rows)

def event_room_booking_heating_cost(rows):
    return sum(r['kwh']*r['rate'] for r in rows)

def exhibit_object_display_clearance_gap(rows):
    return [r['id'] for r in rows if r['actual']<r['required']]

def media_audio_track_dynamic_range(peak,noise_floor):
    return peak-noise_floor

def translation_project_review_missing_reviewer(rows):
    return [r['id'] for r in rows if not r.get('reviewer')]

def print_job_sheet_perforation_time(sheets,rate):
    return sheets/rate

def archive_record_box_move_distance_total(rows):
    return sum(r['distance'] for r in rows)

SPECS=[["purchase_supplier_open_order_count",[[{"supplier":"A","closed":False}]],{"A":1}],["supplier_quote_installation_cost",[[{"id":"A","price":10,"installation":5}]],{"A":15}],["purchase_order_line_remaining_value",[[{"ordered":5,"received":2,"price":10}]],30],["receipt_missing_purchase_order",[[{"id":"A"}]],["A"]],["contract_service_quarterly_visit_gap",[[{"id":"A","quarter_target":10,"monthly_visits":[2,3,1]}]],{"A":4}],["payment_processor_variable_fee_total",[[{"amount":100,"rate":0.03}]],3],["invoice_line_zero_price_check",[[{"id":"A","price":0,"free":False}]],["A"]],["expense_receipt_currency_gap",[[{"id":"A"}]],["A"]],["budget_project_remaining_deliverable_cost",[200,4],50],["cash_bank_fee_by_account",[[{"account":"A","fee":5}]],{"A":5}],["customer_order_pickup_delay_days",[[{"id":"A","due":"2026-01-01","collected":False}],"2026-01-04"],{"A":3}],["customer_support_ticket_attachment_gap",[[{"id":"A","requires_attachment":True,"attachments":[]}]],["A"]],["lead_pipeline_missing_contact_channel",[[{"id":"A"}]],["A"]],["campaign_ad_variant_profit_share",[[{"id":"A","revenue":30,"cost":10},{"id":"B","revenue":90,"cost":10}]],{"A":0.2,"B":0.8}],["subscription_billing_currency_gap",[[{"id":"A","invoice_currency":"USD","plan_currency":"EUR"}]],["A"]],["service_job_quote_approval_delay",[[{"id":"A","approved_day":5,"sent_day":2}]],{"A":3}],["technician_job_daily_parts_volume",[[{"qty":3,"volume":2}]],6],["equipment_lease_residual_value_gap",[[{"residual":100,"market":80}]],20],["maintenance_parts_bin_assignment_gap",[[{"id":"A","stock":2}]],["A"]],["energy_meter_daily_peak_cost",[[{"kwh":10,"rate":0.2},{"kwh":20,"rate":0.3}]],6],["water_tank_refill_volume_total",[[{"target":100,"level":30}]],70],["waste_collection_route_duplicate_bins",[["A","B","A"]],["A"]],["recycling_material_sale_dry_value",[100,0.1,2],180],["warehouse_pick_order_temperature_gap",[[{"id":"A","min":2,"max":8,"temperature":10}]],["A"]],["warehouse_storage_rack_empty_slots",[[{"id":"A","slots":10,"occupied":3}]],{"A":7}],["shipment_carrier_package_fragile_label_gap",[[{"id":"A","fragile":True,"label":False}]],["A"]],["delivery_route_daily_parking_cost",[[{"parking":[2,3]}]],5],["inventory_stock_count_missing_batch",[[{"id":"A","batch_tracked":True}]],["A"]],["production_batch_machine_speed_ratio",[[{"id":"A","actual_speed":8,"target_speed":10}]],{"A":0.8}],["production_order_component_reserved_value",[[{"reserved":3,"cost":5}]],15],["quality_defect_repair_external_cost",[[{"external_cost":50,"outsourced":True}]],50],["quality_inspection_operator_method_counts",[[{"method":"A"},{"method":"A"}]],{"A":2}],["measurement_sensor_reading_mean_absolute_deviation",[[1,3]],1],["sample_lab_test_result_reference_gap",[[{"id":"A"}]],["A"]],["audit_control_evidence_date_gap",[[{"id":"A"}]],["A"]],["document_review_comment_priority_counts",[[{"priority":"high","resolved":False}]],{"high":1}],["account_access_request_pending_by_role",[[{"role":"A","decided":False}]],{"A":1}],["backup_storage_immutable_coverage",[[{"gb":25,"immutable":True},{"gb":75,"immutable":False}]],0.25],["data_string_alpha_only_check",[["abc","a1"]],["a1"]],["staff_equipment_issue_condition_gap",[[{"id":"A"}]],["A"]],["shift_daily_weekend_premium_cost",[[{"hours":2,"premium":5,"weekend":True}]],10],["training_course_assessment_absence_count",[[{"registered":10,"attended":8}]],2],["event_room_booking_heating_cost",[[{"kwh":100,"rate":0.2}]],20],["exhibit_object_display_clearance_gap",[[{"id":"A","actual":5,"required":10}]],["A"]],["media_audio_track_dynamic_range",[-3,-60],57],["translation_project_review_missing_reviewer",[[{"id":"A"}]],["A"]],["print_job_sheet_perforation_time",[200,20],10],["archive_record_box_move_distance_total",[[{"distance":10},{"distance":20}]],30]]
