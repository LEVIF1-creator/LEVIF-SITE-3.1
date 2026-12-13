from datetime import date
from collections import Counter
import math
def purchase_supplier_order_quantity_percentile(v,p):
    return sorted(v)[max(0,math.ceil(len(v)*p)-1)]

def supplier_quote_lifecycle_cost(rows):
    return {r['id']:r['price']+r['annual_cost']*r['years']-r['resale'] for r in rows}

def purchase_order_line_overreceipt_value(rows):
    return sum(max(0,r['received']-r['ordered'])*r['price'] for r in rows)

def receipt_missing_storage_assignment(rows):
    return [r['id'] for r in rows if r['accepted'] and not r.get('storage')]

def contract_service_visit_seasonal_allocation(total,weights):
    return [round(total*w/sum(weights),2) for w in weights]

def payment_processor_dispute_net_loss(rows):
    return sum(r['amount']+r['fee']-r['recovered'] for r in rows)

def invoice_line_missing_project_code(rows):
    return [r['id'] for r in rows if r['project_required'] and not r.get('project')]

def expense_receipt_exchange_rate_gap(rows):
    return [r['id'] for r in rows if r['currency']!=r['base'] and not r.get('rate')]

def budget_project_earned_value_variance(budget,progress,actual):
    return budget*progress-actual

def cash_bank_balance_minimum_gap(rows):
    return {r['id']:max(0,r['minimum']-r['balance']) for r in rows}

def customer_order_pickup_reminder_queue(rows,today):
    return [r['id'] for r in rows if r['ready'] and not r['collected'] and r['reminder_due']<=today]

def customer_support_ticket_resolution_median(v):
    return (sorted(v)[(len(v)-1)//2]+sorted(v)[len(v)//2])/2

def lead_pipeline_missing_decision_date(rows):
    return [r['id'] for r in rows if r['qualified'] and not r.get('decision_date')]

def campaign_ad_variant_break_even_conversions(cost,margin):
    return math.ceil(cost/margin)

def subscription_billing_plan_price_variance(rows):
    return sum((r['billed']-r['expected'])*r['seats'] for r in rows)

def service_job_quote_labor_hour_gap(rows):
    return sum(r['actual_hours']-r['quoted_hours'] for r in rows)

def technician_job_daily_skill_conflict(rows):
    return [r['id'] for r in rows if not set(r['required']).issubset(r['available'])]

def equipment_lease_effective_monthly_cost(deposit,monthly,months,resale):
    return (deposit+monthly*months-resale)/months

def maintenance_parts_supplier_delivery_risk(rows):
    return [r['id'] for r in rows if r['delivery_days']>r['coverage_days']]

def energy_meter_daily_peak_to_average(v):
    return max(v)/(sum(v)/len(v))

def water_tank_refill_pump_capacity_gap(rows):
    return {r['id']:max(0,r['required_liters']-r['flow']*r['minutes']) for r in rows}

def waste_collection_route_vehicle_emissions(rows):
    return sum(r['km']*r['kg_per_km'] for r in rows)

def recycling_material_sale_grade_revenue(rows):
    return {k:sum(r['weight']*r['price'] for r in rows if r['grade']==k) for k in sorted({r['grade'] for r in rows})}

def warehouse_pick_order_serial_trace_gap(rows):
    return [r['id'] for r in rows if r['serial_required'] and len(set(r['serials']))!=r['qty']]

def warehouse_storage_rack_weight_by_zone(rows):
    return {k:sum(r['weight'] for r in rows if r['zone']==k) for k in sorted({r['zone'] for r in rows})}

def shipment_carrier_package_label_duplicate(rows):
    return sorted(k for k,v in Counter(r['label'] for r in rows).items() if v>1)

def delivery_route_daily_vehicle_depreciation(km,annual_km,annual_cost):
    return km/annual_km*annual_cost

def inventory_stock_count_missing_timestamp(rows):
    return [r['id'] for r in rows if not r.get('timestamp')]

def production_batch_machine_speed_loss_cost(rows):
    return sum(max(0,r['target']-r['actual'])*r['minutes']*r['unit_margin'] for r in rows)

def production_order_component_excess_value(rows):
    return sum(max(0,r['issued']-r['required'])*r['cost'] for r in rows)

def quality_defect_repair_median_turnaround(rows):
    return sorted(r['completed']-r['opened'] for r in rows)[len(rows)//2]

def quality_inspection_operator_retest_ratio(rows):
    return sum(r['retest'] for r in rows)/len(rows)

def measurement_sensor_reading_interquartile_span(v):
    return sorted(v)[3*len(v)//4]-sorted(v)[len(v)//4]

def sample_lab_test_result_approval_delay(rows):
    return {r['id']:r['approved_day']-r['result_day'] for r in rows}

def audit_control_evidence_expiry_calendar(rows):
    return {k:sum(r['expiry'][:7]==k for r in rows) for k in sorted({r['expiry'][:7] for r in rows})}

def document_review_comment_resolution_hours(rows):
    return sum(r['resolved_hour']-r['created_hour'] for r in rows if r['resolved'])

def account_access_request_conflicting_roles(rows,conflicts):
    return [r['id'] for r in rows if any(set(c).issubset(r['roles']) for c in conflicts)]

def backup_storage_restore_egress_cost(rows):
    return sum(r['gb']*r['egress_rate']+r['request_fee'] for r in rows)

def data_string_allowed_character_gap(values,allowed):
    return [v for v in values if not set(v).issubset(allowed)]

def staff_equipment_issue_replacement_reserve(rows):
    return sum(r['cost']/r['life_months'] for r in rows)

def shift_daily_split_shift_allowance(rows):
    return sum(r['allowance'] for r in rows if r['segments']>1)

def training_course_assessment_weighted_score(scores,weights):
    return sum(s*w for s,w in zip(scores,weights))/sum(weights)

def event_room_booking_lighting_cost(rows):
    return sum(r['fixtures']*r['watts']/1000*r['hours']*r['rate'] for r in rows)

def exhibit_object_display_rotation_cost(rows):
    return sum(r['moves']*r['cost_per_move'] for r in rows)

def media_audio_track_pcm_storage_bytes(seconds,rate,channels,bits):
    return seconds*rate*channels*bits//8

def translation_project_review_query_age(rows,today):
    return {r['id']:(date.fromisoformat(today)-date.fromisoformat(r['opened'])).days for r in rows if not r['resolved']}

def print_job_sheet_lamination_material_area(sheets,area,waste):
    return sheets*area*(1+waste)

def archive_record_box_move_vehicle_capacity(rows,capacity):
    return math.ceil(sum(r['volume'] for r in rows)/capacity)

SPECS=[["purchase_supplier_order_quantity_percentile",[[10,20,30],0.5],20],["supplier_quote_lifecycle_cost",[[{"id":"A","price":100,"annual_cost":20,"years":3,"resale":10}]],{"A":150}],["purchase_order_line_overreceipt_value",[[{"received":12,"ordered":10,"price":5}]],10],["receipt_missing_storage_assignment",[[{"id":"A","accepted":True}]],["A"]],["contract_service_visit_seasonal_allocation",[100,[1,3]],[25,75]],["payment_processor_dispute_net_loss",[[{"amount":100,"fee":10,"recovered":40}]],70],["invoice_line_missing_project_code",[[{"id":"A","project_required":True}]],["A"]],["expense_receipt_exchange_rate_gap",[[{"id":"A","currency":"USD","base":"EUR"}]],["A"]],["budget_project_earned_value_variance",[1000,0.5,600],-100],["cash_bank_balance_minimum_gap",[[{"id":"A","minimum":100,"balance":80}]],{"A":20}],["customer_order_pickup_reminder_queue",[[{"id":"A","ready":True,"collected":False,"reminder_due":"2026-01-01"}],"2026-01-02"],["A"]],["customer_support_ticket_resolution_median",[[10,20,40]],20],["lead_pipeline_missing_decision_date",[[{"id":"A","qualified":True}]],["A"]],["campaign_ad_variant_break_even_conversions",[100,30],4],["subscription_billing_plan_price_variance",[[{"billed":12,"expected":10,"seats":5}]],10],["service_job_quote_labor_hour_gap",[[{"actual_hours":8,"quoted_hours":5}]],3],["technician_job_daily_skill_conflict",[[{"id":"A","required":["X","Y"],"available":["X"]}]],["A"]],["equipment_lease_effective_monthly_cost",[100,50,10,50],55],["maintenance_parts_supplier_delivery_risk",[[{"id":"A","delivery_days":5,"coverage_days":3}]],["A"]],["energy_meter_daily_peak_to_average",[[10,30]],1.5],["water_tank_refill_pump_capacity_gap",[[{"id":"A","required_liters":100,"flow":5,"minutes":10}]],{"A":50}],["waste_collection_route_vehicle_emissions",[[{"km":100,"kg_per_km":0.2}]],20],["recycling_material_sale_grade_revenue",[[{"grade":"A","weight":10,"price":2}]],{"A":20}],["warehouse_pick_order_serial_trace_gap",[[{"id":"A","serial_required":True,"serials":["X","X"],"qty":2}]],["A"]],["warehouse_storage_rack_weight_by_zone",[[{"zone":"A","weight":50}]],{"A":50}],["shipment_carrier_package_label_duplicate",[[{"label":"X"},{"label":"X"}]],["X"]],["delivery_route_daily_vehicle_depreciation",[100,10000,5000],50],["inventory_stock_count_missing_timestamp",[[{"id":"A"}]],["A"]],["production_batch_machine_speed_loss_cost",[[{"target":10,"actual":8,"minutes":5,"unit_margin":2}]],20],["production_order_component_excess_value",[[{"issued":10,"required":8,"cost":5}]],10],["quality_defect_repair_median_turnaround",[[{"completed":10,"opened":2}]],8],["quality_inspection_operator_retest_ratio",[[{"retest":True},{"retest":False}]],0.5],["measurement_sensor_reading_interquartile_span",[[1,2,3,4]],2],["sample_lab_test_result_approval_delay",[[{"id":"A","approved_day":5,"result_day":2}]],{"A":3}],["audit_control_evidence_expiry_calendar",[[{"expiry":"2026-01-01"}]],{"2026-01":1}],["document_review_comment_resolution_hours",[[{"resolved_hour":10,"created_hour":2,"resolved":True}]],8],["account_access_request_conflicting_roles",[[{"id":"A","roles":["X","Y"]}],[["X","Y"]]],["A"]],["backup_storage_restore_egress_cost",[[{"gb":100,"egress_rate":0.1,"request_fee":2}]],12],["data_string_allowed_character_gap",[["AB","AX"],"AB"],["AX"]],["staff_equipment_issue_replacement_reserve",[[{"cost":120,"life_months":12}]],10],["shift_daily_split_shift_allowance",[[{"allowance":10,"segments":2}]],10],["training_course_assessment_weighted_score",[[60,80],[1,3]],75],["event_room_booking_lighting_cost",[[{"fixtures":10,"watts":100,"hours":5,"rate":0.2}]],1],["exhibit_object_display_rotation_cost",[[{"moves":3,"cost_per_move":20}]],60],["media_audio_track_pcm_storage_bytes",[10,48000,2,16],1920000],["translation_project_review_query_age",[[{"id":"A","opened":"2026-01-01","resolved":False}],"2026-01-04"],{"A":3}],["print_job_sheet_lamination_material_area",[100,1,0.1],110.00000000000001],["archive_record_box_move_vehicle_capacity",[[{"volume":10},{"volume":15}],10],3]]
