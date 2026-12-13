from datetime import date
from collections import Counter
import math
def purchase_reorder_calendar(items,today):
    return [i['id'] for i in items if i['next_order']<=today]

def supplier_quote_expiry(quotes,today):
    return [q['id'] for q in quotes if q['valid_until']<today]

def purchase_unit_price_normalize(price,pack):
    return price/pack

def receipt_unallocated_quantity(received,allocated):
    return received-sum(allocated)

def contract_milestone_balance(milestones):
    return sum(m['amount'] for m in milestones if not m['accepted'])

def payment_settlement_lag(payments):
    return {p['id']:(date.fromisoformat(p['settled'])-date.fromisoformat(p['paid'])).days for p in payments}

def invoice_partial_due(invoices):
    return sum(max(0,i['total']-i['paid']) for i in invoices)

def expense_advance_balance(advances,claims):
    return {k:v-claims.get(k,0) for k,v in advances.items()}

def budget_category_overrun(budget,actual):
    return {k:actual[k]-budget.get(k,0) for k in actual if actual[k]>budget.get(k,0)}

def cash_daily_minimum(opening,changes):
    return min([opening]+[opening+sum(changes[:i]) for i in range(1,len(changes)+1)])

def customer_last_order(orders):
    return {k:max(o['date'] for o in orders if o['customer']==k) for k in sorted({o['customer'] for o in orders})}

def customer_referral_counts(customers):
    return dict(Counter(c['referrer'] for c in customers if c.get('referrer')))

def lead_stage_duration(leads,today):
    return {l['id']:(date.fromisoformat(today)-date.fromisoformat(l['stage_since'])).days for l in leads}

def campaign_landing_conversion(visits,forms):
    return forms/visits

def subscription_annual_equivalent(plans):
    return sum(p['monthly']*12+p['annual'] for p in plans)

def service_first_visit_resolution(jobs):
    return sum(j['visits']==1 and j['closed'] for j in jobs)/len(jobs)

def technician_overtime_queue(staff,limit):
    return [s['id'] for s in staff if s['hours']>limit]

def equipment_downtime_cost(faults):
    return sum(f['hours']*f['rate'] for f in faults)

def maintenance_vendor_assignment(jobs,vendors):
    return {j['id']:sorted(v['id'] for v in vendors if j['type'] in v['types']) for j in jobs}

def energy_daily_profile(readings):
    return {k:sum(r['kwh'] for r in readings if r['day']==k) for k in sorted({r['day'] for r in readings})}

def water_irrigation_duration(litres,flow):
    return litres/flow

def waste_collection_cost_per_kg(cost,kg):
    return cost/kg

def recycling_sorting_labor(loads):
    return sum(l['minutes']*l['workers']/60 for l in loads)

def warehouse_shelf_load(shelves):
    return [s['id'] for s in shelves if sum(s['weights'])>s['limit']]

def warehouse_receipt_priority(receipts):
    return sorted(receipts,key=lambda r:(not r['urgent'],r['date']))

def shipment_multi_order_merge(orders):
    return {k:sorted(o['id'] for o in orders if o['address']==k) for k in sorted({o['address'] for o in orders})}

def delivery_failed_attempts(events):
    return dict(Counter(e['order'] for e in events if e['status']=='failed'))

def inventory_stockout_revenue(items):
    return sum(i['missed_units']*i['price'] for i in items)

def production_labor_variance(jobs):
    return sum(j['actual_hours']-j['standard_hours'] for j in jobs)

def production_changeover_sequence(products):
    return sum(a!=b for a,b in zip(products,products[1:]))

def quality_customer_complaint_rate(complaints,orders):
    return complaints/orders

def quality_test_coverage(required,executed):
    return len(set(required)&set(executed))/len(set(required))

def measurement_range_utilization(value,minimum,maximum):
    return (value-minimum)/(maximum-minimum)

def sample_container_requirement(volumes,capacity):
    return sum(math.ceil(v/capacity) for v in volumes)

def audit_control_owner_gap(controls):
    return [c['id'] for c in controls if not c.get('owner')]

def document_filename_collision(files):
    return sorted(k for k,v in Counter(f.lower() for f in files).items() if v>1)

def account_expiry_queue(accounts,today):
    return [a['id'] for a in accounts if a['active'] and a['expires']<=today]

def backup_transfer_duration(bytes_count,bytes_per_second):
    return bytes_count/bytes_per_second

def data_required_nonempty(rows,fields):
    return [i for i,r in enumerate(rows) if any(r.get(f) in (None,'') for f in fields)]

def staff_onboarding_tasks(staff,required):
    return {s['id']:sorted(set(required)-set(s['completed'])) for s in staff}

def shift_night_hours(shifts):
    return sum(s['night_hours'] for s in shifts)

def training_room_allocation(sessions,rooms):
    return {s['id']:sorted(r['id'] for r in rooms if r['capacity']>=s['attendees']) for s in sessions}

def event_catering_quantity(attendees,portion,buffer):
    return math.ceil(round(attendees*portion*(1+buffer),9))

def exhibit_wall_space(works,gap):
    return sum(works)+max(0,len(works)-1)*gap

def media_frame_count(seconds,fps):
    return round(seconds*fps)

def translation_reuse_savings(words,reused,rate):
    return reused*rate

def print_ink_coverage(pages):
    return sum(p['area']*p['coverage']*p['copies'] for p in pages)

def archive_shelf_capacity(shelves):
    return sum(s['length']//s['box_width'] for s in shelves)

SPECS=[["purchase_reorder_calendar",[[{"id":"A","next_order":"2026-01-01"}],"2026-01-02"],["A"]],["supplier_quote_expiry",[[{"id":"A","valid_until":"2026-01-01"}],"2026-01-02"],["A"]],["purchase_unit_price_normalize",[24,12],2],["receipt_unallocated_quantity",[100,[20,30]],50],["contract_milestone_balance",[[{"amount":100,"accepted":False}]],100],["payment_settlement_lag",[[{"id":"A","settled":"2026-01-03","paid":"2026-01-01"}]],{"A":2}],["invoice_partial_due",[[{"total":100,"paid":40}]],60],["expense_advance_balance",[{"A":100},{"A":30}],{"A":70}],["budget_category_overrun",[{"A":100},{"A":120}],{"A":20}],["cash_daily_minimum",[100,[-30,20,-50]],40],["customer_last_order",[[{"customer":"A","date":"2026-01-01"},{"customer":"A","date":"2026-01-02"}]],{"A":"2026-01-02"}],["customer_referral_counts",[[{"referrer":"A"},{"referrer":"A"}]],{"A":2}],["lead_stage_duration",[[{"id":"A","stage_since":"2026-01-01"}],"2026-01-03"],{"A":2}],["campaign_landing_conversion",[200,10],0.05],["subscription_annual_equivalent",[[{"monthly":10,"annual":20}]],140],["service_first_visit_resolution",[[{"visits":1,"closed":True},{"visits":2,"closed":True}]],0.5],["technician_overtime_queue",[[{"id":"A","hours":40}],35],["A"]],["equipment_downtime_cost",[[{"hours":2,"rate":50}]],100],["maintenance_vendor_assignment",[[{"id":"A","type":"pump"}],[{"id":"V","types":["pump"]}]],{"A":["V"]}],["energy_daily_profile",[[{"day":"mon","kwh":10},{"day":"mon","kwh":5}]],{"mon":15}],["water_irrigation_duration",[100,20],5],["waste_collection_cost_per_kg",[50,100],0.5],["recycling_sorting_labor",[[{"minutes":30,"workers":2}]],1],["warehouse_shelf_load",[[{"id":"A","weights":[10,20],"limit":25}]],["A"]],["warehouse_receipt_priority",[[{"urgent":False,"date":"2026-01-01"},{"urgent":True,"date":"2026-01-02"}]],[{"urgent":True,"date":"2026-01-02"},{"urgent":False,"date":"2026-01-01"}]],["shipment_multi_order_merge",[[{"id":"A","address":"X"},{"id":"B","address":"X"}]],{"X":["A","B"]}],["delivery_failed_attempts",[[{"order":"A","status":"failed"}]],{"A":1}],["inventory_stockout_revenue",[[{"missed_units":3,"price":10}]],30],["production_labor_variance",[[{"actual_hours":5,"standard_hours":3}]],2],["production_changeover_sequence",[["A","A","B","C"]],2],["quality_customer_complaint_rate",[2,100],0.02],["quality_test_coverage",[["A","B"],["A"]],0.5],["measurement_range_utilization",[50,0,100],0.5],["sample_container_requirement",[[12,21],10],5],["audit_control_owner_gap",[[{"id":"A"}]],["A"]],["document_filename_collision",[["A.pdf","a.pdf"]],["a.pdf"]],["account_expiry_queue",[[{"id":"A","active":True,"expires":"2026-01-01"}],"2026-01-02"],["A"]],["backup_transfer_duration",[1000,100],10],["data_required_nonempty",[[{"a":""},{"a":"ok"}],["a"]],[0]],["staff_onboarding_tasks",[[{"id":"A","completed":["X"]}],["X","Y"]],{"A":["Y"]}],["shift_night_hours",[[{"night_hours":4},{"night_hours":2}]],6],["training_room_allocation",[[{"id":"A","attendees":20}],[{"id":"R","capacity":30}]],{"A":["R"]}],["event_catering_quantity",[100,2,0.1],220],["exhibit_wall_space",[[1,2,3],0.5],7],["media_frame_count",[10,25],250],["translation_reuse_savings",[100,20,0.1],2],["print_ink_coverage",[[{"area":2,"coverage":0.5,"copies":10}]],10],["archive_shelf_capacity",[[{"length":100,"box_width":30}]],3]]
