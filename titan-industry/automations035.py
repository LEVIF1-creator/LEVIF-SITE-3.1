from datetime import date
from collections import Counter
import math
def purchase_order_amendment_value(old,new):
    return sum(new.values())-sum(old.values())

def supplier_capacity_calendar(requests,capacity):
    return {k:max(0,v-capacity.get(k,0)) for k,v in requests.items()}

def purchase_quote_validity_window(quotes,today):
    return [q['id'] for q in quotes if q['start']<=today<=q['end']]

def receipt_pallet_exchange_balance(received,returned):
    return sum(received)-sum(returned)

def contract_service_credit(hours,allowed,rate,cap):
    return min(cap,max(0,hours-allowed)*rate)

def payment_bank_batch_control(payments,declared):
    return sum(p['amount'] for p in payments)-declared

def invoice_line_tax_reconcile(lines,declared):
    return round(sum(l['net']*l['rate'] for l in lines)-declared,2)

def expense_project_cap(claims,caps):
    return {k:max(0,sum(c['amount'] for c in claims if c['project']==k)-v) for k,v in caps.items()}

def budget_encumbrance_forecast(budget,spent,committed):
    return budget-spent-committed

def cash_register_shift_summary(entries):
    return {k:sum(e['amount'] for e in entries if e['shift']==k) for k in sorted({e['shift'] for e in entries})}

def customer_delivery_preference_gap(orders,preferences):
    return [o['id'] for o in orders if o['method']!=preferences.get(o['customer'])]

def customer_discount_budget(orders,limit):
    return max(0,limit-sum(o['discount'] for o in orders))

def lead_territory_assignment(leads,territories):
    return {l['id']:territories.get(l['region'],'unassigned') for l in leads}

def campaign_conversion_lag(conversions):
    return sum(c['conversion_day']-c['click_day'] for c in conversions)/len(conversions)

def subscription_plan_migration_gap(accounts,target):
    return [a['id'] for a in accounts if a['eligible'] and a['plan']!=target]

def service_visit_material_cost(visits):
    return {v['id']:sum(p['qty']*p['cost'] for p in v['parts']) for v in visits}

def technician_certification_expiry(staff,today):
    return {s['id']:[c['name'] for c in s['certs'] if c['end']<=today] for s in staff}

def equipment_spare_compatibility(assets,parts):
    return {a['id']:[p['id'] for p in parts if a['model'] in p['models']] for a in assets}

def maintenance_meter_due_projection(assets):
    return {a['id']:max(0,math.ceil((a['due']-a['current'])/a['daily'])) for a in assets}

def energy_tariff_break_even(fixed_a,rate_a,fixed_b,rate_b):
    return round((fixed_b-fixed_a)/(rate_a-rate_b),6)

def water_daily_meter_profile(readings):
    return [b-a for a,b in zip(readings,readings[1:])]

def waste_container_deposit_balance(containers):
    return sum(c['deposit'] for c in containers if not c['returned'])

def recycling_collection_density(weight,volume):
    return weight/volume

def warehouse_slot_weight_check(slots):
    return [s['id'] for s in slots if sum(s['weights'])>s['limit']]

def warehouse_order_pick_completion(orders):
    return {o['id']:sum(o['picked'])/sum(o['required']) for o in orders}

def shipment_label_count_gap(shipments):
    return {s['id']:max(0,s['packages']-s['labels']) for s in shipments}

def delivery_customer_notification_gap(orders):
    return [o['id'] for o in orders if o['dispatched'] and not o['notified']]

def inventory_consignment_balance(items):
    return {i['id']:i['received']-i['sold']-i['returned'] for i in items}

def production_labor_skill_assignment(jobs,staff):
    return {j['id']:[s['id'] for s in staff if set(j['skills'])<=set(s['skills'])] for j in jobs}

def production_machine_energy_cost(jobs,rate):
    return sum(j['kw']*j['hours']*rate for j in jobs)

def quality_hold_inventory_value(lots):
    return sum(l['qty']*l['cost'] for l in lots if l['hold'])

def quality_test_equipment_conflict(tests):
    return [[a['id'],b['id']] for i,a in enumerate(tests) for b in tests[i+1:] if a['device']==b['device'] and a['start']<b['end'] and b['start']<a['end']]

def measurement_calibration_interval_gap(devices):
    return {d['id']:max(0,d['elapsed']-d['interval']) for d in devices}

def sample_aliquot_volume_balance(samples):
    return {s['id']:s['volume']-sum(s['aliquots']) for s in samples}

def audit_scope_coverage(required,tested):
    return len(set(required)&set(tested))/len(set(required))

def document_external_link_inventory(docs):
    return {d['id']:sorted(set(d['links'])) for d in docs}

def account_access_expiry_gap(accounts,today):
    return [a['id'] for a in accounts if a['active'] and a['end']<today]

def backup_restore_point_age(systems,today):
    return {s['id']:(date.fromisoformat(today)-date.fromisoformat(s['last_backup'])).days for s in systems}

def data_column_uniqueness_ratio(values):
    return len(set(values))/len(values)

def staff_contract_end_calendar(staff,start,end):
    return [s['id'] for s in staff if start<=s['end']<=end]

def shift_location_travel_gap(shifts,minimum):
    return [s['id'] for s in shifts if s['next_start']-s['end']<minimum and s['location']!=s['next_location']]

def training_material_stock(sessions,stock):
    return max(0,sum(s['attendees']*s['kits'] for s in sessions)-stock)

def event_supplier_payment_balance(suppliers):
    return sum(s['contract']-s['paid'] for s in suppliers)

def exhibit_display_case_fit(objects,cases):
    return {o['id']:[c['id'] for c in cases if all(a<=b for a,b in zip(o['size'],c['size']))] for o in objects}

def media_file_transfer_estimate(size_mb,mbps):
    return size_mb*8/mbps

def translation_language_pair_cost(jobs,rates):
    return sum(j['words']*rates[j['pair']] for j in jobs)

def print_finished_format_fit(sheet,finished):
    return max((sheet[0]//finished[0])*(sheet[1]//finished[1]),(sheet[0]//finished[1])*(sheet[1]//finished[0]))

def archive_retention_review_cost(records,rate):
    return sum(r['minutes'] for r in records if r['review_due'])*rate/60

SPECS=[["purchase_order_amendment_value",[{"A":100},{"A":120,"B":10}],30],["supplier_capacity_calendar",[{"Mon":12},{"Mon":10}],{"Mon":2}],["purchase_quote_validity_window",[[{"id":"A","start":"2026-01-01","end":"2026-02-01"}],"2026-01-15"],["A"]],["receipt_pallet_exchange_balance",[[10,5],[8]],7],["contract_service_credit",[10,4,20,100],100],["payment_bank_batch_control",[[{"amount":10},{"amount":20}],25],5],["invoice_line_tax_reconcile",[[{"net":100,"rate":0.2}],19],1],["expense_project_cap",[[{"project":"A","amount":120}],{"A":100}],{"A":20}],["budget_encumbrance_forecast",[1000,300,400],300],["cash_register_shift_summary",[[{"shift":"A","amount":20},{"shift":"A","amount":-5}]],{"A":15}],["customer_delivery_preference_gap",[[{"id":"A","method":"post","customer":"C"}],{"C":"pickup"}],["A"]],["customer_discount_budget",[[{"discount":20}],100],80],["lead_territory_assignment",[[{"id":"A","region":"N"}],{"N":"T"}],{"A":"T"}],["campaign_conversion_lag",[[{"conversion_day":5,"click_day":2}]],3],["subscription_plan_migration_gap",[[{"id":"A","eligible":True,"plan":"old"}],"new"],["A"]],["service_visit_material_cost",[[{"id":"A","parts":[{"qty":2,"cost":5}]}]],{"A":10}],["technician_certification_expiry",[[{"id":"A","certs":[{"name":"X","end":"2026-01-01"}]}],"2026-01-02"],{"A":["X"]}],["equipment_spare_compatibility",[[{"id":"A","model":"M"}],[{"id":"P","models":["M"]}]],{"A":["P"]}],["maintenance_meter_due_projection",[[{"id":"A","due":100,"current":80,"daily":5}]],{"A":4}],["energy_tariff_break_even",[10,0.3,30,0.1],100],["water_daily_meter_profile",[[100,110,125]],[10,15]],["waste_container_deposit_balance",[[{"deposit":20,"returned":False}]],20],["recycling_collection_density",[100,5],20],["warehouse_slot_weight_check",[[{"id":"A","weights":[20,30],"limit":40}]],["A"]],["warehouse_order_pick_completion",[[{"id":"A","picked":[2,3],"required":[5,5]}]],{"A":0.5}],["shipment_label_count_gap",[[{"id":"A","packages":5,"labels":3}]],{"A":2}],["delivery_customer_notification_gap",[[{"id":"A","dispatched":True,"notified":False}]],["A"]],["inventory_consignment_balance",[[{"id":"A","received":20,"sold":5,"returned":3}]],{"A":12}],["production_labor_skill_assignment",[[{"id":"A","skills":["X"]}],[{"id":"T","skills":["X","Y"]}]],{"A":["T"]}],["production_machine_energy_cost",[[{"kw":5,"hours":2}],0.2],2],["quality_hold_inventory_value",[[{"qty":10,"cost":3,"hold":True}]],30],["quality_test_equipment_conflict",[[{"id":"A","device":"D","start":1,"end":3},{"id":"B","device":"D","start":2,"end":4}]],[["A","B"]]],["measurement_calibration_interval_gap",[[{"id":"A","elapsed":100,"interval":90}]],{"A":10}],["sample_aliquot_volume_balance",[[{"id":"A","volume":10,"aliquots":[2,3]}]],{"A":5}],["audit_scope_coverage",[["A","B"],["A"]],0.5],["document_external_link_inventory",[[{"id":"A","links":["X","X","Y"]}]],{"A":["X","Y"]}],["account_access_expiry_gap",[[{"id":"A","active":True,"end":"2026-01-01"}],"2026-01-02"],["A"]],["backup_restore_point_age",[[{"id":"A","last_backup":"2026-01-01"}],"2026-01-03"],{"A":2}],["data_column_uniqueness_ratio",[["A","A","B","B"]],0.5],["staff_contract_end_calendar",[[{"id":"A","end":"2026-01-15"}],"2026-01-01","2026-02-01"],["A"]],["shift_location_travel_gap",[[{"id":"A","next_start":12,"end":11,"location":"X","next_location":"Y"}],2],["A"]],["training_material_stock",[[{"attendees":10,"kits":2}],15],5],["event_supplier_payment_balance",[[{"contract":100,"paid":40}]],60],["exhibit_display_case_fit",[[{"id":"A","size":[2,3,4]}],[{"id":"C","size":[3,4,5]}]],{"A":["C"]}],["media_file_transfer_estimate",[100,20],40],["translation_language_pair_cost",[[{"words":100,"pair":"fr-en"}],{"fr-en":0.1}],10],["print_finished_format_fit",[[100,60],[30,20]],10],["archive_retention_review_cost",[[{"minutes":30,"review_due":True}],40],20]]
