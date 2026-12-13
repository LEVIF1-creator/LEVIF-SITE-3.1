from datetime import date
from collections import Counter
import math
def purchase_supplier_invoice_count(rows):
    return dict(Counter(r['supplier'] for r in rows if r['invoiced']))

def supplier_quote_packaging_cost(quotes):
    return {q['id']:q['price']+q['packaging'] for q in quotes}

def purchase_order_line_cancelled_value(lines):
    return sum(l['cancelled']*l['price'] for l in lines)

def receipt_missing_delivery_note(rows):
    return [r['id'] for r in rows if not r.get('note')]

def contract_service_monthly_visit_gap(rows):
    return {r['id']:max(0,r['planned']-r['done']) for r in rows}

def payment_processor_fixed_fee_total(count,fee):
    return count*fee

def invoice_line_quantity_negative_check(rows):
    return [r['id'] for r in rows if r['qty']<0 and not r['credit']]

def expense_receipt_vendor_gap(rows):
    return [r['id'] for r in rows if not r.get('vendor')]

def budget_project_cost_per_deliverable(cost,count):
    return cost/count

def cash_bank_interest_total(rows):
    return sum(r['interest'] for r in rows)

def customer_order_pickup_slot_counts(rows):
    return dict(Counter(r['slot'] for r in rows if not r['collected']))

def customer_support_ticket_transfer_count(rows):
    return sum(r['transfers'] for r in rows)

def lead_pipeline_missing_company(rows):
    return [r['id'] for r in rows if not r.get('company')]

def campaign_ad_variant_revenue_share(rows):
    return {r['id']:r['revenue']/sum(x['revenue'] for x in rows) for r in rows}

def subscription_billing_tax_difference(rows):
    return sum(r['tax_billed']-r['tax_expected'] for r in rows)

def service_job_quote_revision_count(rows):
    return {r['id']:len(r['revisions']) for r in rows}

def technician_job_daily_parts_weight(rows):
    return sum(r['qty']*r['weight'] for r in rows)

def equipment_lease_early_exit_cost(fee,remaining_credit):
    return max(0,fee-remaining_credit)

def maintenance_parts_serial_missing(rows):
    return [r['id'] for r in rows if r['tracked'] and not r.get('serial')]

def energy_meter_daily_cost_variance(rows):
    return sum(r['actual_cost']-r['planned_cost'] for r in rows)

def water_tank_refill_energy_cost(liters,kwh_per_liter,rate):
    return liters*kwh_per_liter*rate

def waste_collection_route_unserved_bins(planned,served):
    return sorted(set(planned)-set(served))

def recycling_material_sale_moisture_adjustment(weight,moisture):
    return weight*(1-moisture)

def warehouse_pick_order_fragile_count(rows):
    return sum(r['qty'] for r in rows if r['fragile'])

def warehouse_storage_rack_label_gap(rows):
    return [r['id'] for r in rows if not r.get('label')]

def shipment_carrier_package_volume_total(rows):
    return sum(r['length']*r['width']*r['height'] for r in rows)

def delivery_route_daily_toll_cost(rows):
    return sum(sum(r['tolls']) for r in rows)

def inventory_stock_count_missing_unit(rows):
    return [r['id'] for r in rows if not r.get('unit')]

def production_batch_machine_speed_gap(rows):
    return {r['id']:r['target_speed']-r['actual_speed'] for r in rows}

def production_order_component_issue_value(rows):
    return sum(r['issued']*r['cost'] for r in rows)

def quality_defect_repair_parts_count(rows):
    return sum(len(r['parts']) for r in rows)

def quality_inspection_operator_shift_counts(rows):
    return dict(Counter(r['shift'] for r in rows))

def measurement_sensor_reading_rms(values):
    return math.sqrt(sum(v*v for v in values)/len(values))

def sample_lab_test_result_unit_gap(rows):
    return [r['id'] for r in rows if r['unit']!=r['expected_unit']]

def audit_control_evidence_owner_gap(rows):
    return [r['id'] for r in rows if not r.get('owner')]

def document_review_comment_category_counts(rows):
    return dict(Counter(r['category'] for r in rows))

def account_access_request_approval_minutes(rows):
    return sum(r['approval_minutes'] for r in rows if r['approved'])

def backup_storage_encryption_coverage(rows):
    return sum(r['gb'] for r in rows if r['encrypted'])/sum(r['gb'] for r in rows)

def data_string_digit_only_check(values):
    return [v for v in values if not v.isdigit()]

def staff_equipment_issue_serial_conflict(rows):
    return sorted(k for k,v in Counter(r['serial'] for r in rows).items() if v>1)

def shift_daily_night_premium_cost(rows):
    return sum(r['night_hours']*r['premium'] for r in rows)

def training_course_assessment_retake_count(rows):
    return sum(r['retakes'] for r in rows)

def event_room_booking_security_cost(rows):
    return sum(r['guard_hours']*r['rate'] for r in rows)

def exhibit_object_display_floor_load(weight,area):
    return weight/area

def media_audio_track_clipping_count(samples,limit):
    return sum(abs(v)>=limit for v in samples)

def translation_project_review_missing_language(rows):
    return [r['id'] for r in rows if not r.get('language')]

def print_job_sheet_folding_time(sheets,rate):
    return sheets/rate

def archive_record_box_move_cost(rows):
    return sum(r['distance']*r['rate'] for r in rows)

SPECS=[["purchase_supplier_invoice_count",[[{"supplier":"A","invoiced":True}]],{"A":1}],["supplier_quote_packaging_cost",[[{"id":"A","price":10,"packaging":2}]],{"A":12}],["purchase_order_line_cancelled_value",[[{"cancelled":2,"price":5}]],10],["receipt_missing_delivery_note",[[{"id":"A"}]],["A"]],["contract_service_monthly_visit_gap",[[{"id":"A","planned":5,"done":2}]],{"A":3}],["payment_processor_fixed_fee_total",[10,0.5],5],["invoice_line_quantity_negative_check",[[{"id":"A","qty":-2,"credit":False}]],["A"]],["expense_receipt_vendor_gap",[[{"id":"A"}]],["A"]],["budget_project_cost_per_deliverable",[100,5],20],["cash_bank_interest_total",[[{"interest":2},{"interest":3}]],5],["customer_order_pickup_slot_counts",[[{"slot":"A","collected":False}]],{"A":1}],["customer_support_ticket_transfer_count",[[{"transfers":2}]],2],["lead_pipeline_missing_company",[[{"id":"A"}]],["A"]],["campaign_ad_variant_revenue_share",[[{"id":"A","revenue":20},{"id":"B","revenue":80}]],{"A":0.2,"B":0.8}],["subscription_billing_tax_difference",[[{"tax_billed":20,"tax_expected":15}]],5],["service_job_quote_revision_count",[[{"id":"A","revisions":[1,2]}]],{"A":2}],["technician_job_daily_parts_weight",[[{"qty":3,"weight":2}]],6],["equipment_lease_early_exit_cost",[100,30],70],["maintenance_parts_serial_missing",[[{"id":"A","tracked":True}]],["A"]],["energy_meter_daily_cost_variance",[[{"actual_cost":30,"planned_cost":20}]],10],["water_tank_refill_energy_cost",[100,0.01,0.5],0.5],["waste_collection_route_unserved_bins",[["A","B"],["A"]],["B"]],["recycling_material_sale_moisture_adjustment",[100,0.1],90],["warehouse_pick_order_fragile_count",[[{"qty":3,"fragile":True}]],3],["warehouse_storage_rack_label_gap",[[{"id":"A"}]],["A"]],["shipment_carrier_package_volume_total",[[{"length":2,"width":3,"height":4}]],24],["delivery_route_daily_toll_cost",[[{"tolls":[2,3]}]],5],["inventory_stock_count_missing_unit",[[{"id":"A"}]],["A"]],["production_batch_machine_speed_gap",[[{"id":"A","target_speed":10,"actual_speed":8}]],{"A":2}],["production_order_component_issue_value",[[{"issued":3,"cost":5}]],15],["quality_defect_repair_parts_count",[[{"parts":["A","B"]}]],2],["quality_inspection_operator_shift_counts",[[{"shift":"A"},{"shift":"A"}]],{"A":2}],["measurement_sensor_reading_rms",[[3,3]],3],["sample_lab_test_result_unit_gap",[[{"id":"A","unit":"mg","expected_unit":"g"}]],["A"]],["audit_control_evidence_owner_gap",[[{"id":"A"}]],["A"]],["document_review_comment_category_counts",[[{"category":"A"}]],{"A":1}],["account_access_request_approval_minutes",[[{"approval_minutes":20,"approved":True}]],20],["backup_storage_encryption_coverage",[[{"gb":20,"encrypted":True},{"gb":80,"encrypted":False}]],0.2],["data_string_digit_only_check",[["123","A1"]],["A1"]],["staff_equipment_issue_serial_conflict",[[{"serial":"X"},{"serial":"X"}]],["X"]],["shift_daily_night_premium_cost",[[{"night_hours":2,"premium":5}]],10],["training_course_assessment_retake_count",[[{"retakes":2}]],2],["event_room_booking_security_cost",[[{"guard_hours":3,"rate":20}]],60],["exhibit_object_display_floor_load",[100,2],50],["media_audio_track_clipping_count",[[0,0.5,1,-1],1],2],["translation_project_review_missing_language",[[{"id":"A"}]],["A"]],["print_job_sheet_folding_time",[100,20],5],["archive_record_box_move_cost",[[{"distance":10,"rate":2}]],20]]
