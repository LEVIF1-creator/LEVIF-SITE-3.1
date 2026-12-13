from datetime import date
from collections import Counter
import math
def order_backlog_age(orders,today):
    return {o['id']:(date.fromisoformat(today)-date.fromisoformat(o['created'])).days for o in orders if not o['closed']}

def supplier_minimum_batch(needs,minimum):
    return {k:math.ceil(v/minimum[k])*minimum[k] for k,v in needs.items()}

def purchase_delivery_gap(orders,receipts):
    return {o['id']:o['qty']-sum(r['qty'] for r in receipts if r['order']==o['id']) for o in orders}

def supplier_invoice_conflict(invoices):
    return sorted(k for k,v in Counter(i['supplier']+':'+i['number'] for i in invoices).items() if v>1)

def contract_volume_remaining(contracts):
    return {c['id']:c['volume']-c['used'] for c in contracts}

def payment_batch_total(payments,currency):
    return sum(p['amount'] for p in payments if p['currency']==currency)

def invoice_credit_balance(invoices,credits):
    return {i['id']:i['amount']-sum(c['amount'] for c in credits if c['invoice']==i['id']) for i in invoices}

def expense_policy_limit(expenses,limits):
    return [e['id'] for e in expenses if e['amount']>limits[e['category']]]

def budget_transfer_check(balances,source,target,amount):
    return {**balances,source:balances[source]-amount,target:balances[target]+amount} if source!=target and 0<=amount<=balances[source] else None

def cashflow_weekly_group(entries):
    return {k:sum(e['amount'] for e in entries if e['week']==k) for k in sorted({e['week'] for e in entries})}

def customer_region_revenue(orders):
    return {k:sum(o['amount'] for o in orders if o['region']==k) for k in sorted({o['region'] for o in orders})}

def customer_credit_expiry(credits,today):
    return [c['id'] for c in credits if c['expires']<=today and c['balance']>0]

def lead_followup_queue(leads,today):
    return [l['id'] for l in leads if l['next_contact']<=today and l['open']]

def campaign_conversion_by_channel(rows):
    return {k:sum(r['conversions'] for r in rows if r['channel']==k)/sum(r['visits'] for r in rows if r['channel']==k) for k in sorted({r['channel'] for r in rows})}

def subscription_pause_queue(subscriptions,today):
    return [s['id'] for s in subscriptions if s['paused'] and s['resume']<=today]

def service_parts_reservation(jobs):
    return {k:sum(j['parts'].get(k,0) for j in jobs if j['confirmed']) for k in sorted({k for j in jobs if j['confirmed'] for k in j['parts']})}

def technician_travel_total(visits):
    return {k:sum(v['km'] for v in visits if v['tech']==k) for k in sorted({v['tech'] for v in visits})}

def equipment_fault_counts(faults):
    return dict(Counter(f['asset'] for f in faults))

def maintenance_parts_cost(jobs):
    return {j['id']:sum(p['qty']*p['price'] for p in j['parts']) for j in jobs}

def energy_meter_cost_split(meters,rate):
    return {m['id']:(m['end']-m['start'])*rate for m in meters}

def water_tank_reorder(tanks):
    return [t['id'] for t in tanks if t['level']<=t['minimum']]

def waste_collection_weight(routes):
    return {r['id']:sum(r['weights']) for r in routes}

def recycling_sort_yield(input_kg,sorted_kg):
    return sorted_kg/input_kg

def warehouse_bin_conflict(items):
    return sorted(k for k,v in Counter(i['bin'] for i in items if i['exclusive']).items() if v>1)

def warehouse_expiry_priority(lots):
    return sorted(lots,key=lambda l:(l['expiry'],l['id']))

def shipment_tracking_gap(shipments):
    return [s['id'] for s in shipments if s['dispatched'] and not s['tracking']]

def delivery_window_check(deliveries):
    return [d['id'] for d in deliveries if not d['start']<=d['actual']<=d['end']]

def inventory_reserved_balance(items):
    return {i['id']:i['stock']-i['reserved'] for i in items}

def production_batch_completion(batches):
    return {b['id']:b['completed']/b['planned'] for b in batches}

def production_scrap_value(scraps):
    return sum(s['qty']*s['unit_cost'] for s in scraps)

def quality_checklist_completion(checks):
    return sum(c['done'] for c in checks)/len(checks)

def quality_supplier_rejects(receipts):
    return {k:sum(r['rejected'] for r in receipts if r['supplier']==k) for k in sorted({r['supplier'] for r in receipts})}

def measurement_resolution_check(instruments,required):
    return [i['id'] for i in instruments if i['resolution']>required]

def sample_label_conflict(samples):
    return sorted(k for k,v in Counter(s['label'] for s in samples).items() if v>1)

def audit_overdue_by_owner(actions,today):
    return dict(Counter(a['owner'] for a in actions if not a['done'] and a['due']<today))

def document_approval_gap(docs,roles):
    return {d['id']:sorted(set(roles)-set(d['approved_by'])) for d in docs}

def account_privilege_inventory(accounts):
    return sorted(a['id'] for a in accounts if a['active'] and 'admin' in a['roles'])

def backup_size_change(previous,current):
    return {k:current[k]-previous[k] for k in sorted(set(previous)&set(current))}

def data_date_validation(values):
    return [i for i,v in enumerate(values) if not isinstance(v,str) or len(v)!=10 or v[4]!='-' or v[7]!='-']

def staff_availability_matrix(staff,day):
    return sorted(s['id'] for s in staff if day in s['days'])

def shift_unfilled_roles(required,assigned):
    return {k:max(0,v-assigned.get(k,0)) for k,v in required.items()}

def training_certificate_count(records):
    return dict(Counter(r['course'] for r in records if r['passed']))

def event_checkin_by_session(entries):
    return dict(Counter(e['session'] for e in entries if e['checked_in']))

def exhibit_condition_alert(objects):
    return [o['id'] for o in objects if o['condition']!=o['previous_condition']]

def media_format_inventory(files):
    return dict(Counter(f['format'] for f in files))

def translation_review_queue(jobs):
    return [j['id'] for j in jobs if j['translated'] and not j['reviewed']]

def print_color_cost(pages,mono,color):
    return sum(p['copies']*(color if p['color'] else mono) for p in pages)

def archive_retention_inventory(boxes,year):
    return [b['id'] for b in boxes if b['retention_year']<=year and not b['hold']]

SPECS=[["order_backlog_age",[[{"id":"A","created":"2026-01-01","closed":False}],"2026-01-03"],{"A":2}],["supplier_minimum_batch",[{"A":11},{"A":5}],{"A":15}],["purchase_delivery_gap",[[{"id":"A","qty":10}],[{"order":"A","qty":4}]],{"A":6}],["supplier_invoice_conflict",[[{"supplier":"A","number":"1"},{"supplier":"A","number":"1"}]],["A:1"]],["contract_volume_remaining",[[{"id":"A","volume":100,"used":40}]],{"A":60}],["payment_batch_total",[[{"amount":10,"currency":"EUR"},{"amount":20,"currency":"USD"}],"EUR"],10],["invoice_credit_balance",[[{"id":"A","amount":100}],[{"invoice":"A","amount":20}]],{"A":80}],["expense_policy_limit",[[{"id":"A","amount":60,"category":"meal"}],{"meal":50}],["A"]],["budget_transfer_check",[{"A":100,"B":20},"A","B",30],{"A":70,"B":50}],["cashflow_weekly_group",[[{"week":"01","amount":100},{"week":"01","amount":-30}]],{"01":70}],["customer_region_revenue",[[{"region":"A","amount":20},{"region":"A","amount":30}]],{"A":50}],["customer_credit_expiry",[[{"id":"A","expires":"2026-01-01","balance":10}],"2026-01-02"],["A"]],["lead_followup_queue",[[{"id":"A","next_contact":"2026-01-01","open":True}],"2026-01-02"],["A"]],["campaign_conversion_by_channel",[[{"channel":"A","conversions":2,"visits":10}]],{"A":0.2}],["subscription_pause_queue",[[{"id":"A","paused":True,"resume":"2026-01-01"}],"2026-01-02"],["A"]],["service_parts_reservation",[[{"confirmed":True,"parts":{"A":2}},{"confirmed":False,"parts":{"A":3}}]],{"A":2}],["technician_travel_total",[[{"tech":"A","km":10},{"tech":"A","km":5}]],{"A":15}],["equipment_fault_counts",[[{"asset":"A"},{"asset":"A"}]],{"A":2}],["maintenance_parts_cost",[[{"id":"A","parts":[{"qty":2,"price":5}]}]],{"A":10}],["energy_meter_cost_split",[[{"id":"A","start":10,"end":20}],0.2],{"A":2}],["water_tank_reorder",[[{"id":"A","level":10,"minimum":15}]],["A"]],["waste_collection_weight",[[{"id":"A","weights":[10,20]}]],{"A":30}],["recycling_sort_yield",[100,80],0.8],["warehouse_bin_conflict",[[{"bin":"A","exclusive":True},{"bin":"A","exclusive":True}]],["A"]],["warehouse_expiry_priority",[[{"id":"B","expiry":"2026-02-01"},{"id":"A","expiry":"2026-01-01"}]],[{"id":"A","expiry":"2026-01-01"},{"id":"B","expiry":"2026-02-01"}]],["shipment_tracking_gap",[[{"id":"A","dispatched":True,"tracking":""}]],["A"]],["delivery_window_check",[[{"id":"A","start":9,"end":11,"actual":12}]],["A"]],["inventory_reserved_balance",[[{"id":"A","stock":10,"reserved":3}]],{"A":7}],["production_batch_completion",[[{"id":"A","completed":5,"planned":10}]],{"A":0.5}],["production_scrap_value",[[{"qty":3,"unit_cost":5}]],15],["quality_checklist_completion",[[{"done":True},{"done":False}]],0.5],["quality_supplier_rejects",[[{"supplier":"A","rejected":2},{"supplier":"A","rejected":3}]],{"A":5}],["measurement_resolution_check",[[{"id":"A","resolution":0.1}],0.01],["A"]],["sample_label_conflict",[[{"label":"A"},{"label":"A"}]],["A"]],["audit_overdue_by_owner",[[{"owner":"A","done":False,"due":"2026-01-01"}],"2026-01-02"],{"A":1}],["document_approval_gap",[[{"id":"A","approved_by":["X"]}],["X","Y"]],{"A":["Y"]}],["account_privilege_inventory",[[{"id":"A","active":True,"roles":["admin"]}]],["A"]],["backup_size_change",[{"A":100},{"A":120}],{"A":20}],["data_date_validation",[["2026-01-01","bad"]],[1]],["staff_availability_matrix",[[{"id":"A","days":["mon"]}],"mon"],["A"]],["shift_unfilled_roles",[{"A":3,"B":2},{"A":2,"B":2}],{"A":1,"B":0}],["training_certificate_count",[[{"course":"A","passed":True}]],{"A":1}],["event_checkin_by_session",[[{"session":"A","checked_in":True}]],{"A":1}],["exhibit_condition_alert",[[{"id":"A","condition":"fair","previous_condition":"good"}]],["A"]],["media_format_inventory",[[{"format":"png"},{"format":"png"}]],{"png":2}],["translation_review_queue",[[{"id":"A","translated":True,"reviewed":False}]],["A"]],["print_color_cost",[[{"copies":10,"color":True},{"copies":10,"color":False}],0.1,0.5],6],["archive_retention_inventory",[[{"id":"A","retention_year":2025,"hold":False}],2026],["A"]]]
