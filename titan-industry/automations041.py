from datetime import date
from collections import Counter
import math
def purchase_supplier_prepaid_exposure(orders):
    return sum(o['prepaid'] for o in orders if not o['received'])

def supplier_quote_leadtime_tradeoff(quotes,day_cost):
    return min(quotes,key=lambda q:q['price']+q['days']*day_cost)['id']

def purchase_order_closed_balance(orders):
    return sum(o['ordered']-o['received'] for o in orders if o['closed'])

def receipt_serial_quantity_gap(lots):
    return [l['id'] for l in lots if len(set(l['serials']))!=l['qty']]

def contract_service_area_gap(jobs,areas):
    return [j['id'] for j in jobs if j['area'] not in areas]

def payment_refund_currency_gap(refunds):
    return [r['id'] for r in refunds if r['currency']!=r['original_currency']]

def invoice_line_net_rounding(lines):
    return round(sum(round(l['qty']*l['price'],2) for l in lines),2)

def expense_travel_night_budget(trips):
    return sum(t['nights']*t['night_rate'] for t in trips)

def budget_unassigned_cost_center(entries,centers):
    return sum(e['amount'] for e in entries if e['center'] not in centers)

def cash_deposit_frequency_gap(days,maximum):
    return [b-a for a,b in zip(days,days[1:]) if b-a>maximum]

def customer_order_packaging_preference(orders):
    return [o['id'] for o in orders if o['packaging']!=o['requested']]

def customer_support_language_gap(tickets,languages):
    return [t['id'] for t in tickets if t['language'] not in languages]

def lead_contact_window_fit(leads,hour):
    return [l['id'] for l in leads if l['start']<=hour<l['end']]

def campaign_coupon_cost_per_order(orders):
    return sum(o['discount'] for o in orders)/len(orders)

def subscription_seat_overage_cost(accounts,rate):
    return sum(max(0,a['used']-a['included'])*rate for a in accounts)

def service_job_material_return_value(jobs):
    return sum(p['qty']*p['price'] for j in jobs for p in j['returned'])

def technician_region_travel_budget(jobs,rates):
    return sum(j['distance']*rates[j['region']] for j in jobs)

def equipment_lease_remaining_months(assets):
    return {a['id']:max(0,a['term']-a['elapsed']) for a in assets}

def maintenance_asset_document_gap(assets):
    return {a['id']:sorted(set(a['required'])-set(a['documents'])) for a in assets}

def energy_meter_interval_kwh(watts,minutes):
    return sum(watts)*minutes/60000

def water_filter_replacement_budget(filters):
    return sum(f['cost'] for f in filters if f['hours']>=f['limit'])

def waste_pickup_invoice_variance(loads):
    return sum(l['billed']-l['agreed'] for l in loads)

def recycling_material_storage_days(lots,today):
    return {l['id']:(date.fromisoformat(today)-date.fromisoformat(l['received'])).days for l in lots}

def warehouse_bin_volume_utilization(bins):
    return {b['id']:sum(b['volumes'])/b['capacity'] for b in bins}

def warehouse_receipt_dock_conflict(slots):
    return [[a['id'],b['id']] for i,a in enumerate(slots) for b in slots[i+1:] if a['dock']==b['dock'] and a['start']<b['end'] and b['start']<a['end']]

def shipment_insurance_value_gap(shipments):
    return {s['id']:max(0,s['value']-s['insured']) for s in shipments}

def delivery_stop_service_minutes(stops):
    return sum(s['departure']-s['arrival'] for s in stops)

def inventory_lot_reservation_conflict(lots):
    return [l['id'] for l in lots if sum(l['reservations'])>l['stock']]

def production_batch_machine_hour_cost(batches,rates):
    return sum(b['hours']*rates[b['machine']] for b in batches)

def production_order_component_substitution(orders,alternatives):
    return {o['id']:alternatives.get(o['missing'],[]) for o in orders}

def quality_defect_disposition_balance(lots):
    return {l['id']:l['defects']-l['reworked']-l['scrapped'] for l in lots}

def quality_inspection_device_expiry(checks,today):
    return [c['id'] for c in checks if c['calibration_end']<today]

def measurement_signed_bias_mean(actual,reference):
    return sum(a-b for a,b in zip(actual,reference))/len(reference)

def sample_reagent_quantity_gap(tests,stock):
    return {k:max(0,sum(t['qty'] for t in tests if t['reagent']==k)-stock.get(k,0)) for k in sorted({t['reagent'] for t in tests})}

def audit_finding_reopen_count(findings):
    return sum(f['reopened'] for f in findings)

def document_attachment_size_total(docs):
    return {d['id']:sum(d['sizes']) for d in docs}

def account_department_license_cost(accounts):
    return {k:sum(a['cost'] for a in accounts if a['department']==k) for k in sorted({a['department'] for a in accounts})}

def backup_restore_test_interval(systems,today):
    return {s['id']:(date.fromisoformat(today)-date.fromisoformat(s['last_test'])).days for s in systems}

def data_allowed_prefix_check(values,prefixes):
    return [v for v in values if not any(v.startswith(p) for p in prefixes)]

def staff_training_release_hours(staff):
    return sum(s['training_hours'] for s in staff if s['approved'])

def shift_role_overlap_minutes(a,b):
    return max(0,min(a[1],b[1])-max(a[0],b[0]))

def training_course_material_cost(courses):
    return sum(c['participants']*c['material_cost'] for c in courses)

def event_supplier_arrival_gap(suppliers):
    return [s['id'] for s in suppliers if s['arrival']>s['setup_deadline']]

def exhibit_object_mount_capacity(objects,mounts):
    return {o['id']:[m['id'] for m in mounts if m['limit']>=o['weight']] for o in objects}

def media_audio_channel_count_gap(files,target):
    return [f['id'] for f in files if f['channels']!=target]

def translation_project_language_cost(jobs):
    return {k:sum(j['words']*j['rate'] for j in jobs if j['language']==k) for k in sorted({j['language'] for j in jobs})}

def print_job_finishing_capacity(jobs,capacity):
    return math.ceil(sum(j['copies'] for j in jobs)/capacity)

def archive_record_scan_quality_gap(records,minimum):
    return [r['id'] for r in records if r['dpi']<minimum]

SPECS=[["purchase_supplier_prepaid_exposure",[[{"prepaid":50,"received":False}]],50],["supplier_quote_leadtime_tradeoff",[[{"id":"A","price":10,"days":5},{"id":"B","price":15,"days":1}],2],"B"],["purchase_order_closed_balance",[[{"ordered":10,"received":8,"closed":True}]],2],["receipt_serial_quantity_gap",[[{"id":"A","serials":["X"],"qty":2}]],["A"]],["contract_service_area_gap",[[{"id":"A","area":"X"}],["Y"]],["A"]],["payment_refund_currency_gap",[[{"id":"A","currency":"EUR","original_currency":"USD"}]],["A"]],["invoice_line_net_rounding",[[{"qty":3,"price":1.234}]],3.7],["expense_travel_night_budget",[[{"nights":3,"night_rate":50}]],150],["budget_unassigned_cost_center",[[{"amount":50,"center":"X"}],["Y"]],50],["cash_deposit_frequency_gap",[[1,3,10],4],[7]],["customer_order_packaging_preference",[[{"id":"A","packaging":"X","requested":"Y"}]],["A"]],["customer_support_language_gap",[[{"id":"A","language":"fr"}],["en"]],["A"]],["lead_contact_window_fit",[[{"id":"A","start":9,"end":12}],10],["A"]],["campaign_coupon_cost_per_order",[[{"discount":10},{"discount":20}]],15],["subscription_seat_overage_cost",[[{"used":12,"included":10}],5],10],["service_job_material_return_value",[[{"returned":[{"qty":2,"price":3}]}]],6],["technician_region_travel_budget",[[{"distance":20,"region":"A"}],{"A":0.5}],10],["equipment_lease_remaining_months",[[{"id":"A","term":36,"elapsed":20}]],{"A":16}],["maintenance_asset_document_gap",[[{"id":"A","required":["X","Y"],"documents":["X"]}]],{"A":["Y"]}],["energy_meter_interval_kwh",[[1000,2000],30],1.5],["water_filter_replacement_budget",[[{"cost":20,"hours":100,"limit":90}]],20],["waste_pickup_invoice_variance",[[{"billed":120,"agreed":100}]],20],["recycling_material_storage_days",[[{"id":"A","received":"2026-01-01"}],"2026-01-04"],{"A":3}],["warehouse_bin_volume_utilization",[[{"id":"A","volumes":[2,3],"capacity":10}]],{"A":0.5}],["warehouse_receipt_dock_conflict",[[{"id":"A","dock":1,"start":1,"end":3},{"id":"B","dock":1,"start":2,"end":4}]],[["A","B"]]],["shipment_insurance_value_gap",[[{"id":"A","value":100,"insured":70}]],{"A":30}],["delivery_stop_service_minutes",[[{"departure":20,"arrival":5}]],15],["inventory_lot_reservation_conflict",[[{"id":"A","reservations":[5,6],"stock":10}]],["A"]],["production_batch_machine_hour_cost",[[{"hours":5,"machine":"M"}],{"M":20}],100],["production_order_component_substitution",[[{"id":"A","missing":"X"}],{"X":["Y"]}],{"A":["Y"]}],["quality_defect_disposition_balance",[[{"id":"A","defects":10,"reworked":4,"scrapped":3}]],{"A":3}],["quality_inspection_device_expiry",[[{"id":"A","calibration_end":"2026-01-01"}],"2026-01-02"],["A"]],["measurement_signed_bias_mean",[[12,18],[10,20]],0],["sample_reagent_quantity_gap",[[{"reagent":"X","qty":10}],{"X":4}],{"X":6}],["audit_finding_reopen_count",[[{"reopened":2},{"reopened":1}]],3],["document_attachment_size_total",[[{"id":"A","sizes":[10,20]}]],{"A":30}],["account_department_license_cost",[[{"department":"A","cost":20}]],{"A":20}],["backup_restore_test_interval",[[{"id":"A","last_test":"2026-01-01"}],"2026-01-10"],{"A":9}],["data_allowed_prefix_check",[["AB1","CD2"],["AB"]],["CD2"]],["staff_training_release_hours",[[{"training_hours":5,"approved":True}]],5],["shift_role_overlap_minutes",[[0,60],[30,90]],30],["training_course_material_cost",[[{"participants":10,"material_cost":5}]],50],["event_supplier_arrival_gap",[[{"id":"A","arrival":10,"setup_deadline":9}]],["A"]],["exhibit_object_mount_capacity",[[{"id":"A","weight":5}],[{"id":"M","limit":10}]],{"A":["M"]}],["media_audio_channel_count_gap",[[{"id":"A","channels":1}],2],["A"]],["translation_project_language_cost",[[{"language":"fr","words":100,"rate":0.1}]],{"fr":10}],["print_job_finishing_capacity",[[{"copies":150}],100],2],["archive_record_scan_quality_gap",[[{"id":"A","dpi":150}],300],["A"]]]
