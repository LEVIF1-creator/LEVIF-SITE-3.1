from datetime import date
from collections import Counter
import math
def purchase_tax_breakdown(lines):
    return {str(k):round(sum(l['net']*k for l in lines if l['rate']==k),2) for k in sorted({l['rate'] for l in lines})}

def supplier_country_mix(suppliers):
    return dict(Counter(s['country'] for s in suppliers))

def purchase_order_revision(old,new):
    return sorted(k for k in set(old)|set(new) if old.get(k)!=new.get(k))

def receipt_unit_conversion(receipts,factors):
    return sum(r['qty']*factors[r['unit']] for r in receipts)

def contract_notice_queue(contracts,today):
    return [c['id'] for c in contracts if c['notice']<=today and not c['notified']]

def payment_method_totals(payments):
    return {k:sum(p['amount'] for p in payments if p['method']==k) for k in sorted({p['method'] for p in payments})}

def invoice_rounding_check(lines,total):
    return round(total-sum(round(l['qty']*l['price'],2) for l in lines),2)

def expense_distance_claim(trips,rate):
    return round(sum(t['km'] for t in trips)*rate,2)

def budget_commitment_balance(budget,spent,committed):
    return budget-spent-committed

def cash_denomination_count(counts):
    return sum(float(k)*v for k,v in counts.items())

def customer_address_gap(customers):
    return [c['id'] for c in customers if not all(c.get(k) for k in ('street','city','postal'))]

def customer_discount_conflict(orders,maximum):
    return [o['id'] for o in orders if o['discount']>maximum]

def lead_age_distribution(leads,today):
    return dict(Counter(str((date.fromisoformat(today)-date.fromisoformat(l['created'])).days//7) for l in leads))

def campaign_click_cost(clicks,spend):
    return spend/clicks

def subscription_seat_balance(plans):
    return {p['id']:p['seats']-p['assigned'] for p in plans}

def service_travel_cost(visits,rate):
    return {v['id']:round(v['km']*rate+v['tolls'],2) for v in visits}

def technician_tool_gap(jobs,tools):
    return {j['id']:sorted(set(j['tools'])-set(tools.get(j['tech'],[]))) for j in jobs}

def equipment_hour_threshold(assets):
    return [a['id'] for a in assets if a['hours']-a['last_service']>=a['interval']]

def maintenance_calendar_load(jobs):
    return dict(Counter(j['date'] for j in jobs))

def energy_power_factor(real,apparent):
    return real/apparent

def water_filter_runtime(filters):
    return {f['id']:f['limit']-f['hours'] for f in filters}

def waste_pickup_missed(planned,actual):
    return sorted(set(planned)-set(actual))

def recycling_containers_needed(volume,capacity):
    return math.ceil(volume/capacity)

def warehouse_pick_path(locations):
    return sorted(locations,key=lambda l:(l['aisle'],l['bay']))

def warehouse_count_variance_value(items):
    return sum((i['counted']-i['book'])*i['cost'] for i in items)

def shipment_weight_limit(shipments,limit):
    return [s['id'] for s in shipments if sum(s['weights'])>limit]

def delivery_proof_gap(deliveries):
    return [d['id'] for d in deliveries if d['delivered'] and not d['proof']]

def inventory_sku_alias_conflict(aliases):
    return sorted(k for k in {a['alias'] for a in aliases} if len({a['sku'] for a in aliases if a['alias']==k})>1)

def production_shift_output(rows):
    return {k:sum(r['units'] for r in rows if r['shift']==k) for k in sorted({r['shift'] for r in rows})}

def production_bom_explosion(units,bom):
    return {k:units*v for k,v in bom.items()}

def quality_corrective_action_age(actions,today):
    return {a['id']:(date.fromisoformat(today)-date.fromisoformat(a['opened'])).days for a in actions if not a['closed']}

def quality_test_cost(tests):
    return sum(t['count']*t['unit_cost'] for t in tests)

def measurement_tolerance_margin(value,target,tolerance):
    return round(tolerance-abs(value-target),6)

def sample_freezer_assignment(samples,slots):
    return {s:slots[i] for i,s in enumerate(samples[:len(slots)])}

def audit_control_frequency(controls):
    return dict(Counter(c['frequency'] for c in controls))

def document_reference_gap(docs,known):
    return {d['id']:sorted(set(d['refs'])-set(known)) for d in docs}

def account_owner_gap(accounts,owners):
    return [a['id'] for a in accounts if a['owner'] not in owners]

def backup_schedule_conflict(jobs):
    return [[a['id'],b['id']] for i,a in enumerate(jobs) for b in jobs[i+1:] if a['host']==b['host'] and a['start']<b['end'] and b['start']<a['end']]

def data_numeric_bounds(values,low,high):
    return [i for i,v in enumerate(values) if not low<=v<=high]

def staff_department_headcount(staff):
    return dict(Counter(s['department'] for s in staff if s['active']))

def shift_break_coverage(slots,minimum):
    return [s['time'] for s in slots if s['staff']-s['breaks']<minimum]

def training_cost_per_pass(cost,passed):
    return cost/passed

def event_badge_reprint(attendees):
    return [a['id'] for a in attendees if a['badge_lost'] and not a['reprinted']]

def exhibit_light_exposure(objects):
    return {o['id']:o['lux']*o['hours'] for o in objects}

def media_aspect_ratio_check(files,w,h):
    return [f['id'] for f in files if f['width']*h!=f['height']*w]

def translation_language_load(jobs):
    return {k:sum(j['words'] for j in jobs if j['language']==k) for k in sorted({j['language'] for j in jobs})}

def print_bleed_dimensions(width,height,bleed):
    return [width+2*bleed,height+2*bleed]

def archive_checkout_duration(loans,today):
    return {l['id']:(date.fromisoformat(today)-date.fromisoformat(l['out'])).days for l in loans if not l['returned']}

SPECS=[["purchase_tax_breakdown",[[{"net":100,"rate":0.2}]],{"0.2":20}],["supplier_country_mix",[[{"country":"FR"},{"country":"FR"}]],{"FR":2}],["purchase_order_revision",[{"qty":2},{"qty":3}],["qty"]],["receipt_unit_conversion",[[{"qty":2,"unit":"box"}],{"box":12}],24],["contract_notice_queue",[[{"id":"A","notice":"2026-01-01","notified":False}],"2026-01-02"],["A"]],["payment_method_totals",[[{"method":"card","amount":10}]],{"card":10}],["invoice_rounding_check",[[{"qty":2,"price":3}],7],1],["expense_distance_claim",[[{"km":10},{"km":20}],0.5],15],["budget_commitment_balance",[100,20,30],50],["cash_denomination_count",[{"5":3,"10":2}],35],["customer_address_gap",[[{"id":"A","city":"Paris"}]],["A"]],["customer_discount_conflict",[[{"id":"A","discount":0.3}],0.2],["A"]],["lead_age_distribution",[[{"created":"2026-01-01"}],"2026-01-09"],{"1":1}],["campaign_click_cost",[100,20],0.2],["subscription_seat_balance",[[{"id":"A","seats":10,"assigned":7}]],{"A":3}],["service_travel_cost",[[{"id":"A","km":10,"tolls":2}],0.5],{"A":7}],["technician_tool_gap",[[{"id":"A","tech":"T","tools":["X","Y"]}],{"T":["X"]}],{"A":["Y"]}],["equipment_hour_threshold",[[{"id":"A","hours":100,"last_service":20,"interval":80}]],["A"]],["maintenance_calendar_load",[[{"date":"2026-01-01"},{"date":"2026-01-01"}]],{"2026-01-01":2}],["energy_power_factor",[80,100],0.8],["water_filter_runtime",[[{"id":"A","limit":100,"hours":40}]],{"A":60}],["waste_pickup_missed",[["A","B"],["A"]],["B"]],["recycling_containers_needed",[21,10],3],["warehouse_pick_path",[[{"aisle":2,"bay":1},{"aisle":1,"bay":3}]],[{"aisle":1,"bay":3},{"aisle":2,"bay":1}]],["warehouse_count_variance_value",[[{"counted":8,"book":10,"cost":5}]],-10],["shipment_weight_limit",[[{"id":"A","weights":[10,20]}],25],["A"]],["delivery_proof_gap",[[{"id":"A","delivered":True,"proof":""}]],["A"]],["inventory_sku_alias_conflict",[[{"alias":"X","sku":"A"},{"alias":"X","sku":"B"}]],["X"]],["production_shift_output",[[{"shift":"A","units":10},{"shift":"A","units":5}]],{"A":15}],["production_bom_explosion",[10,{"A":2,"B":3}],{"A":20,"B":30}],["quality_corrective_action_age",[[{"id":"A","opened":"2026-01-01","closed":False}],"2026-01-03"],{"A":2}],["quality_test_cost",[[{"count":3,"unit_cost":5}]],15],["measurement_tolerance_margin",[11,10,2],1],["sample_freezer_assignment",[["A","B"],["X"]],{"A":"X"}],["audit_control_frequency",[[{"frequency":"monthly"}]],{"monthly":1}],["document_reference_gap",[[{"id":"A","refs":["X","Y"]}],["X"]],{"A":["Y"]}],["account_owner_gap",[[{"id":"A","owner":"X"}],["Y"]],["A"]],["backup_schedule_conflict",[[{"id":"A","host":"H","start":1,"end":3},{"id":"B","host":"H","start":2,"end":4}]],[["A","B"]]],["data_numeric_bounds",[[1,5,9],2,8],[0,2]],["staff_department_headcount",[[{"department":"A","active":True}]],{"A":1}],["shift_break_coverage",[[{"time":"12:00","staff":3,"breaks":2}],2],["12:00"]],["training_cost_per_pass",[100,5],20],["event_badge_reprint",[[{"id":"A","badge_lost":True,"reprinted":False}]],["A"]],["exhibit_light_exposure",[[{"id":"A","lux":50,"hours":10}]],{"A":500}],["media_aspect_ratio_check",[[{"id":"A","width":100,"height":100}],16,9],["A"]],["translation_language_load",[[{"language":"FR","words":100}]],{"FR":100}],["print_bleed_dimensions",[100,200,3],[106,206]],["archive_checkout_duration",[[{"id":"A","out":"2026-01-01","returned":False}],"2026-01-03"],{"A":2}]]
