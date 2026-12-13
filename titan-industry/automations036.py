from datetime import date
from collections import Counter
import math
def purchase_supplier_award_matrix(quotes):
    return {k:min((q for q in quotes if q['sku']==k),key=lambda q:q['price'])['supplier'] for k in sorted({q['sku'] for q in quotes})}

def supplier_return_credit_gap(returns):
    return {r['id']:r['expected']-r['credited'] for r in returns}

def purchase_order_duplicate_reference(orders):
    return sorted(k for k,v in Counter((o['supplier']+'|'+o['ref']) for o in orders).items() if v>1)

def receipt_inspection_priority(receipts):
    return sorted([r['id'] for r in sorted(receipts,key=lambda r:-r['risk']) if not r['inspected']],key=lambda x:next(-r['risk'] for r in receipts if r['id']==x))

def contract_annual_commitment_gap(contracts):
    return {c['id']:max(0,c['minimum']-c['spent']) for c in contracts}

def payment_settlement_calendar(payments,day):
    return sum(p['net'] for p in payments if p['settlement']==day)

def invoice_discount_reconcile(lines,declared):
    return round(sum(l['gross']*(1-l['discount']) for l in lines)-declared,2)

def expense_missing_approval_chain(claims):
    return {c['id']:sorted(set(c['required'])-set(c['approved'])) for c in claims}

def budget_monthly_carryover(planned,spent):
    return [sum(planned[:i])-sum(spent[:i]) for i in range(1,len(planned)+1)]

def cash_collection_batch_gap(expected,actual):
    return {k:expected[k]-actual.get(k,0) for k in expected}

def customer_order_profitability(orders):
    return {k:sum(o['revenue']-o['cost'] for o in orders if o['customer']==k) for k in sorted({o['customer'] for o in orders})}

def customer_prepaid_balance(accounts):
    return {a['id']:a['prepaid']-sum(a['charges']) for a in accounts}

def lead_duplicate_company_domain(leads):
    return sorted(k for k,v in Counter(l['domain'].lower() for l in leads).items() if v>1)

def campaign_daily_conversion_target(target,achieved,days_left):
    return max(0,target-achieved)/days_left

def subscription_usage_threshold(accounts):
    return [a['id'] for a in accounts if a['usage']>=a['threshold']]

def service_job_revisit_cost(jobs):
    return sum(j['cost'] for j in jobs if j['revisit'])

def technician_shift_job_fit(jobs,staff):
    return {j['id']:[s['id'] for s in staff if s['start']<=j['start'] and s['end']>=j['end']] for j in jobs}

def equipment_downtime_calendar(events):
    return {k:sum(e['hours'] for e in events if e['day']==k) for k in sorted({e['day'] for e in events})}

def maintenance_work_order_parts_gap(orders,stock):
    return {o['id']:{k:v-stock.get(k,0) for k,v in o['parts'].items() if v>stock.get(k,0)} for o in orders}

def energy_monthly_demand_budget(peaks,rate):
    return sum(peaks)*rate

def water_meter_missing_days(days,readings):
    return sorted(set(days)-set(readings))

def waste_collection_frequency_gap(sites):
    return {s['id']:max(0,s['required']-s['actual']) for s in sites}

def recycling_material_margin_by_type(loads):
    return {k:sum(l['revenue']-l['cost'] for l in loads if l['type']==k) for k in sorted({l['type'] for l in loads})}

def warehouse_aisle_obstruction_queue(aisles):
    return [a['id'] for a in aisles if a['blocked']]

def warehouse_stock_by_temperature_zone(items):
    return {k:sum(i['qty'] for i in items if i['zone']==k) for k in sorted({i['zone'] for i in items})}

def shipment_customs_document_check(shipments):
    return {s['id']:sorted(set(s['required'])-set(s['documents'])) for s in shipments}

def delivery_route_remaining_capacity(routes):
    return {r['id']:r['capacity']-sum(r['loads']) for r in routes}

def inventory_serial_status_conflict(items):
    return sorted(k for k in {i['serial'] for i in items} if len({i['status'] for i in items if i['serial']==k})>1)

def production_batch_labor_allocation(batches,total):
    return {b['id']:round(total*b['hours']/sum(x['hours'] for x in batches),2) for b in batches}

def production_order_material_return(orders):
    return {o['id']:o['issued']-o['used']-o['scrapped'] for o in orders}

def quality_inspection_backlog_hours(checks):
    return sum(c['minutes'] for c in checks if not c['done'])/60

def quality_defect_location_matrix(defects):
    return {k:dict(Counter(d['code'] for d in defects if d['location']==k)) for k in sorted({d['location'] for d in defects})}

def measurement_outlier_iqr(values,q1,q3):
    return [v for v in values if v<q1-1.5*(q3-q1) or v>q3+1.5*(q3-q1)]

def sample_container_label_plan(samples):
    return [s['id']+'-'+str(i+1) for s in samples for i in range(s['containers'])]

def audit_action_deadline_calendar(actions,start,end):
    return [a['id'] for a in actions if not a['closed'] and start<=a['due']<=end]

def document_template_usage(docs):
    return dict(Counter(d['template'] for d in docs))

def account_permission_delta(old,new):
    return {'added':sorted(set(new)-set(old)),'removed':sorted(set(old)-set(new))}

def backup_daily_success_ratio(runs):
    return sum(r['success'] for r in runs)/len(runs)

def data_whitespace_cleanup_report(values):
    return {str(i):v.strip() for i,v in enumerate(values) if v!=v.strip()}

def staff_department_transfer_queue(staff):
    return [s['id'] for s in staff if s['current']!=s['target'] and s['approved']]

def shift_daily_headcount_peak(shifts,hours):
    return {str(h):sum(s['count'] for s in shifts if s['start']<=h<s['end']) for h in hours}

def training_certification_renewal_cost(certs,today):
    return sum(c['cost'] for c in certs if c['end']<=today)

def event_equipment_return_gap(items):
    return {i['id']:i['issued']-i['returned'] for i in items}

def exhibit_object_rotation_schedule(objects,today):
    return [o['id'] for o in objects if o['rotate_on']<=today]

def media_storage_redundancy_budget(files,copies):
    return sum(f['mb'] for f in files)*copies

def translation_review_capacity_gap(jobs,capacity):
    return max(0,sum(j['words'] for j in jobs if not j['reviewed'])-capacity)

def print_job_setup_cost_allocation(jobs,setup):
    return {j['id']:round(setup*j['copies']/sum(x['copies'] for x in jobs),2) for j in jobs}

def archive_record_box_assignment(records,capacity):
    return {r['id']:i//capacity+1 for i,r in enumerate(records)}

SPECS=[["purchase_supplier_award_matrix",[[{"sku":"X","price":10,"supplier":"A"},{"sku":"X","price":8,"supplier":"B"}]],{"X":"B"}],["supplier_return_credit_gap",[[{"id":"A","expected":50,"credited":20}]],{"A":30}],["purchase_order_duplicate_reference",[[{"supplier":"A","ref":"X"},{"supplier":"A","ref":"X"}]],["A|X"]],["receipt_inspection_priority",[[{"id":"A","risk":2,"inspected":False},{"id":"B","risk":5,"inspected":False}]],["B","A"]],["contract_annual_commitment_gap",[[{"id":"A","minimum":100,"spent":80}]],{"A":20}],["payment_settlement_calendar",[[{"net":50,"settlement":"2026-01-01"}],"2026-01-01"],50],["invoice_discount_reconcile",[[{"gross":100,"discount":0.1}],85],5],["expense_missing_approval_chain",[[{"id":"A","required":["X","Y"],"approved":["X"]}]],{"A":["Y"]}],["budget_monthly_carryover",[[100,100],[80,110]],[20,10]],["cash_collection_batch_gap",[{"A":100,"B":50},{"A":90}],{"A":10,"B":50}],["customer_order_profitability",[[{"customer":"A","revenue":100,"cost":60}]],{"A":40}],["customer_prepaid_balance",[[{"id":"A","prepaid":100,"charges":[20,30]}]],{"A":50}],["lead_duplicate_company_domain",[[{"domain":"X.test"},{"domain":"x.test"}]],["x.test"]],["campaign_daily_conversion_target",[100,60,5],8],["subscription_usage_threshold",[[{"id":"A","usage":90,"threshold":80}]],["A"]],["service_job_revisit_cost",[[{"cost":30,"revisit":True}]],30],["technician_shift_job_fit",[[{"id":"A","start":10,"end":12}],[{"id":"T","start":9,"end":17}]],{"A":["T"]}],["equipment_downtime_calendar",[[{"day":"Mon","hours":2},{"day":"Mon","hours":3}]],{"Mon":5}],["maintenance_work_order_parts_gap",[[{"id":"A","parts":{"X":5}}],{"X":2}],{"A":{"X":3}}],["energy_monthly_demand_budget",[[10,12],5],110],["water_meter_missing_days",[["Mon","Tue"],["Mon"]],["Tue"]],["waste_collection_frequency_gap",[[{"id":"A","required":4,"actual":2}]],{"A":2}],["recycling_material_margin_by_type",[[{"type":"paper","revenue":100,"cost":40}]],{"paper":60}],["warehouse_aisle_obstruction_queue",[[{"id":"A","blocked":True}]],["A"]],["warehouse_stock_by_temperature_zone",[[{"zone":"cold","qty":10},{"zone":"cold","qty":5}]],{"cold":15}],["shipment_customs_document_check",[[{"id":"A","required":["X","Y"],"documents":["X"]}]],{"A":["Y"]}],["delivery_route_remaining_capacity",[[{"id":"A","capacity":100,"loads":[20,30]}]],{"A":50}],["inventory_serial_status_conflict",[[{"serial":"A","status":"sold"},{"serial":"A","status":"stock"}]],["A"]],["production_batch_labor_allocation",[[{"id":"A","hours":1},{"id":"B","hours":3}],100],{"A":25,"B":75}],["production_order_material_return",[[{"id":"A","issued":100,"used":80,"scrapped":5}]],{"A":15}],["quality_inspection_backlog_hours",[[{"minutes":90,"done":False}]],1.5],["quality_defect_location_matrix",[[{"location":"A","code":"X"},{"location":"A","code":"X"}]],{"A":{"X":2}}],["measurement_outlier_iqr",[[1,2,3,20],1,3],[20]],["sample_container_label_plan",[[{"id":"A","containers":2}]],["A-1","A-2"]],["audit_action_deadline_calendar",[[{"id":"A","closed":False,"due":"2026-01-05"}],"2026-01-01","2026-01-10"],["A"]],["document_template_usage",[[{"template":"A"},{"template":"A"}]],{"A":2}],["account_permission_delta",[["A","B"],["B","C"]],{"added":["C"],"removed":["A"]}],["backup_daily_success_ratio",[[{"success":True},{"success":False}]],0.5],["data_whitespace_cleanup_report",[[" A ","B"]],{"0":"A"}],["staff_department_transfer_queue",[[{"id":"A","current":"X","target":"Y","approved":True}]],["A"]],["shift_daily_headcount_peak",[[{"start":9,"end":12,"count":3}],[9,12]],{"9":3,"12":0}],["training_certification_renewal_cost",[[{"cost":50,"end":"2026-01-01"}],"2026-01-02"],50],["event_equipment_return_gap",[[{"id":"A","issued":10,"returned":8}]],{"A":2}],["exhibit_object_rotation_schedule",[[{"id":"A","rotate_on":"2026-01-01"}],"2026-01-02"],["A"]],["media_storage_redundancy_budget",[[{"mb":100},{"mb":50}],3],450],["translation_review_capacity_gap",[[{"words":1000,"reviewed":False}],800],200],["print_job_setup_cost_allocation",[[{"id":"A","copies":100},{"id":"B","copies":300}],40],{"A":10,"B":30}],["archive_record_box_assignment",[[{"id":"A"},{"id":"B"},{"id":"C"}],2],{"A":1,"B":1,"C":2}]]
