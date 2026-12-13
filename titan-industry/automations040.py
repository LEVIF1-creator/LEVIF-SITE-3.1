from datetime import date
from collections import Counter
import math
def purchase_supplier_currency_limit(orders,limits):
    return {k:max(0,sum(o['amount'] for o in orders if o['currency']==k)-v) for k,v in limits.items()}

def supplier_delivery_quantity_score(orders):
    return sum(min(o['received'],o['ordered']) for o in orders)/sum(o['ordered'] for o in orders)

def purchase_order_approval_age(orders,today):
    return {o['id']:(date.fromisoformat(today)-date.fromisoformat(o['created'])).days for o in orders if not o['approved']}

def receipt_unexpected_sku_queue(receipts,expected):
    return [r['id'] for r in receipts if r['sku'] not in expected]

def contract_renewal_notice_cost(contracts,today):
    return sum(c['fee'] for c in contracts if c['notice_due']<=today and not c['notice_sent'])

def payment_split_tender_balance(total,tenders):
    return total-sum(tenders)

def invoice_unit_conversion_check(lines):
    return [l['id'] for l in lines if l['billed_qty']!=l['ordered_qty']*l['factor']]

def expense_advance_settlement_queue(advances):
    return {a['id']:a['paid']-a['documented']-a['returned'] for a in advances}

def budget_department_share(departments):
    return {k:round(v/sum(departments.values()),4) for k,v in departments.items()}

def cash_weekly_receipt_forecast(receipts):
    return {k:sum(r['amount']*r['probability'] for r in receipts if r['week']==k) for k in sorted({r['week'] for r in receipts})}

def customer_order_split_shipment_cost(orders):
    return {o['id']:sum(o['shipment_costs']) for o in orders if len(o['shipment_costs'])>1}

def customer_support_refund_ratio(tickets):
    return sum(t['refund'] for t in tickets)/sum(t['order_value'] for t in tickets)

def lead_source_missing_attribution(leads):
    return [l['id'] for l in leads if not l.get('source')]

def campaign_creative_budget_share(creatives):
    return {c['id']:c['spend']/sum(x['spend'] for x in creatives) for c in creatives}

def subscription_invoice_period_gap(accounts):
    return [a['id'] for a in accounts if a['next_start']!=a['last_end']]

def service_job_travel_time_share(jobs):
    return sum(j['travel'] for j in jobs)/sum(j['travel']+j['work'] for j in jobs)

def technician_job_equipment_fit(jobs,staff):
    return {j['id']:[s['id'] for s in staff if set(j['tools'])<=set(s['tools'])] for j in jobs}

def equipment_meter_rollover_delta(previous,current,maximum):
    return current-previous if current>=previous else maximum-previous+current+1

def maintenance_vendor_invoice_gap(jobs):
    return {j['id']:j['invoice']-j['approved_cost'] for j in jobs}

def energy_daily_base_load(readings):
    return min(readings)

def water_pump_runtime_projection(volume,flow):
    return volume/flow

def waste_disposal_cost_by_site(loads):
    return {k:sum(l['cost'] for l in loads if l['site']==k) for k in sorted({l['site'] for l in loads})}

def recycling_material_bale_revenue(bales,prices):
    return sum(b['weight']*prices[b['type']] for b in bales)

def warehouse_storage_temperature_excursion(zones):
    return [z['id'] for z in zones if any(t<z['min'] or t>z['max'] for t in z['readings'])]

def warehouse_pallet_exchange_queue(partners):
    return {p['id']:p['sent']-p['returned'] for p in partners}

def shipment_tracking_event_order(events):
    return [e['id'] for i,e in enumerate(events) if i and e['time']<events[i-1]['time']]

def delivery_failed_stop_cost(stops):
    return sum(s['cost'] for s in stops if not s['delivered'])

def inventory_stock_count_tolerance(items,tolerance):
    return [i['id'] for i in items if abs(i['counted']-i['recorded'])>tolerance]

def production_batch_packaging_gap(batches):
    return {b['id']:max(0,math.ceil(b['units']/b['pack_size'])-b['packs']) for b in batches}

def production_station_queue_minutes(jobs):
    return {k:sum(j['minutes'] for j in jobs if j['station']==k) for k in sorted({j['station'] for j in jobs})}

def quality_supplier_corrective_action_gap(suppliers):
    return [s['id'] for s in suppliers if s['defects']>s['limit'] and not s['action']]

def quality_inspection_sample_cost(plans):
    return sum(p['samples']*p['unit_cost'] for p in plans)

def measurement_percent_tolerance_used(actual,target,tolerance):
    return abs(actual-target)/tolerance*100

def sample_lab_assignment_capacity(samples,labs):
    return {s['id']:[l['id'] for l in labs if s['method'] in l['methods'] and l['capacity']>=s['units']] for s in samples}

def audit_evidence_owner_missing(evidence):
    return [e['id'] for e in evidence if not e.get('owner')]

def document_access_review_due(docs,today):
    return [d['id'] for d in docs if d['review_due']<=today and not d['reviewed']]

def account_role_count_limit(accounts,limit):
    return [a['id'] for a in accounts if len(set(a['roles']))>limit]

def backup_daily_growth_rate(sizes):
    return [(b-a)/a for a,b in zip(sizes,sizes[1:])]

def data_required_column_gap(columns,required):
    return sorted(set(required)-set(columns))

def staff_leave_hours_conversion(days,hours_per_day):
    return days*hours_per_day

def shift_staffing_cost_by_role(shifts):
    return {k:sum(s['hours']*s['rate'] for s in shifts if s['role']==k) for k in sorted({s['role'] for s in shifts})}

def training_course_no_show_rate(sessions):
    return sum(s['absent'] for s in sessions)/sum(s['registered'] for s in sessions)

def event_session_capacity_remaining(sessions):
    return {s['id']:s['capacity']-s['registered'] for s in sessions}

def exhibit_object_insurance_gap(objects):
    return {o['id']:max(0,o['value']-o['insured']) for o in objects}

def media_video_frame_rate_conversion(frames,source,target):
    return round(frames/source*target)

def translation_project_deadline_gap(jobs):
    return [j['id'] for j in jobs if j['remaining_words']>j['days_left']*j['daily_capacity']]

def print_job_color_page_ratio(jobs):
    return sum(j['color_pages'] for j in jobs)/sum(j['pages'] for j in jobs)

def archive_record_duplicate_reference(records):
    return sorted(k for k,v in Counter(r['reference'] for r in records).items() if v>1)

SPECS=[["purchase_supplier_currency_limit",[[{"currency":"EUR","amount":120}],{"EUR":100}],{"EUR":20}],["supplier_delivery_quantity_score",[[{"received":8,"ordered":10}]],0.8],["purchase_order_approval_age",[[{"id":"A","created":"2026-01-01","approved":False}],"2026-01-03"],{"A":2}],["receipt_unexpected_sku_queue",[[{"id":"A","sku":"X"}],["Y"]],["A"]],["contract_renewal_notice_cost",[[{"fee":100,"notice_due":"2026-01-01","notice_sent":False}],"2026-01-02"],100],["payment_split_tender_balance",[100,[20,30]],50],["invoice_unit_conversion_check",[[{"id":"A","billed_qty":10,"ordered_qty":2,"factor":6}]],["A"]],["expense_advance_settlement_queue",[[{"id":"A","paid":100,"documented":60,"returned":10}]],{"A":30}],["budget_department_share",[{"A":25,"B":75}],{"A":0.25,"B":0.75}],["cash_weekly_receipt_forecast",[[{"week":"W1","amount":100,"probability":0.5}]],{"W1":50}],["customer_order_split_shipment_cost",[[{"id":"A","shipment_costs":[5,7]}]],{"A":12}],["customer_support_refund_ratio",[[{"refund":20,"order_value":100}]],0.2],["lead_source_missing_attribution",[[{"id":"A"}]],["A"]],["campaign_creative_budget_share",[[{"id":"A","spend":25},{"id":"B","spend":75}]],{"A":0.25,"B":0.75}],["subscription_invoice_period_gap",[[{"id":"A","next_start":12,"last_end":10}]],["A"]],["service_job_travel_time_share",[[{"travel":2,"work":6}]],0.25],["technician_job_equipment_fit",[[{"id":"A","tools":["X"]}],[{"id":"T","tools":["X","Y"]}]],{"A":["T"]}],["equipment_meter_rollover_delta",[98,3,99],5],["maintenance_vendor_invoice_gap",[[{"id":"A","invoice":120,"approved_cost":100}]],{"A":20}],["energy_daily_base_load",[[5,8,6]],5],["water_pump_runtime_projection",[100,20],5],["waste_disposal_cost_by_site",[[{"site":"A","cost":10},{"site":"A","cost":20}]],{"A":30}],["recycling_material_bale_revenue",[[{"weight":100,"type":"paper"}],{"paper":0.2}],20],["warehouse_storage_temperature_excursion",[[{"id":"A","min":2,"max":8,"readings":[4,9]}]],["A"]],["warehouse_pallet_exchange_queue",[[{"id":"A","sent":20,"returned":15}]],{"A":5}],["shipment_tracking_event_order",[[{"id":"A","time":5},{"id":"B","time":3}]],["B"]],["delivery_failed_stop_cost",[[{"cost":20,"delivered":False}]],20],["inventory_stock_count_tolerance",[[{"id":"A","counted":10,"recorded":15}],2],["A"]],["production_batch_packaging_gap",[[{"id":"A","units":100,"pack_size":10,"packs":8}]],{"A":2}],["production_station_queue_minutes",[[{"station":"A","minutes":30}]],{"A":30}],["quality_supplier_corrective_action_gap",[[{"id":"A","defects":5,"limit":2,"action":False}]],["A"]],["quality_inspection_sample_cost",[[{"samples":10,"unit_cost":3}]],30],["measurement_percent_tolerance_used",[11,10,2],50],["sample_lab_assignment_capacity",[[{"id":"A","method":"X","units":2}],[{"id":"L","methods":["X"],"capacity":5}]],{"A":["L"]}],["audit_evidence_owner_missing",[[{"id":"A"}]],["A"]],["document_access_review_due",[[{"id":"A","review_due":"2026-01-01","reviewed":False}],"2026-01-02"],["A"]],["account_role_count_limit",[[{"id":"A","roles":["X","Y"]}],1],["A"]],["backup_daily_growth_rate",[[100,110]],[0.1]],["data_required_column_gap",[["A"],["A","B"]],["B"]],["staff_leave_hours_conversion",[3,7],21],["shift_staffing_cost_by_role",[[{"role":"A","hours":5,"rate":20}]],{"A":100}],["training_course_no_show_rate",[[{"absent":2,"registered":10}]],0.2],["event_session_capacity_remaining",[[{"id":"A","capacity":100,"registered":80}]],{"A":20}],["exhibit_object_insurance_gap",[[{"id":"A","value":100,"insured":80}]],{"A":20}],["media_video_frame_rate_conversion",[100,25,30],120],["translation_project_deadline_gap",[[{"id":"A","remaining_words":1000,"days_left":2,"daily_capacity":400}]],["A"]],["print_job_color_page_ratio",[[{"color_pages":20,"pages":100}]],0.2],["archive_record_duplicate_reference",[[{"reference":"X"},{"reference":"X"}]],["X"]]]
