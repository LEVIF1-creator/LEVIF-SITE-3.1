from datetime import date
from collections import Counter
import math
def purchase_currency_exposure(orders):
    return {k:sum(o['amount'] for o in orders if o['currency']==k) for k in sorted({o['currency'] for o in orders})}

def supplier_contact_coverage(suppliers):
    return [s['id'] for s in suppliers if not s.get('email') and not s.get('phone')]

def purchase_pack_rounding(quantity,pack):
    return math.ceil(quantity/pack)

def receipt_date_variance(receipts):
    return {r['id']:(date.fromisoformat(r['actual'])-date.fromisoformat(r['planned'])).days for r in receipts}

def contract_indexation(base,old,new):
    return round(base*new/old,2)

def payment_fee_net(payments):
    return sum(p['gross']-p['fee'] for p in payments)

def invoice_line_duplicate(lines):
    return sorted(k for k,v in Counter(l['id'] for l in lines).items() if v>1)

def expense_project_totals(expenses):
    return {k:sum(e['amount'] for e in expenses if e['project']==k) for k in sorted({e['project'] for e in expenses})}

def budget_utilization_forecast(spent,elapsed,total):
    return spent/elapsed*total

def cash_float_requirement(target,denominations):
    return max(0,target-sum(denominations))

def customer_first_purchase(orders):
    return {k:min(o['date'] for o in orders if o['customer']==k) for k in sorted({o['customer'] for o in orders})}

def customer_product_affinity(orders,sku):
    return sorted({p for o in orders if sku in o['items'] for p in o['items'] if p!=sku})

def lead_contact_attempts(events):
    return dict(Counter(e['lead'] for e in events if e['type']=='contact'))

def campaign_impression_cost(impressions,spend):
    return 1000*spend/impressions

def subscription_proration(price,remaining,total):
    return round(price*remaining/total,2)

def service_repeat_customer(visits):
    return sorted(k for k,v in Counter(v['customer'] for v in visits).items() if v>1)

def technician_job_duration(jobs):
    return {j['id']:j['end']-j['start'] for j in jobs}

def equipment_fault_interval(hours):
    return [b-a for a,b in zip(hours,hours[1:])]

def maintenance_critical_spares(parts):
    return [p['id'] for p in parts if p['critical'] and p['stock']==0]

def energy_load_factor(average,peak):
    return average/peak

def water_pump_cost(kw,hours,rate):
    return round(kw*hours*rate,2)

def waste_weight_variance(planned,actual):
    return actual-planned

def recycling_material_price(loads):
    return {k:sum(l['kg']*l['rate'] for l in loads if l['material']==k) for k in sorted({l['material'] for l in loads})}

def warehouse_aisle_density(bins):
    return {k:sum(b['occupied'] for b in bins if b['aisle']==k)/sum(b['capacity'] for b in bins if b['aisle']==k) for k in sorted({b['aisle'] for b in bins})}

def warehouse_putaway_queue(receipts):
    return [r['id'] for r in receipts if r['received'] and not r['stored']]

def shipment_package_count(shipments):
    return sum(len(s['packages']) for s in shipments)

def delivery_stop_duration(stops):
    return sum(s['departure']-s['arrival'] for s in stops)

def inventory_negative_stock(items):
    return [i['sku'] for i in items if i['stock']<0]

def production_rework_hours(orders):
    return sum(o['hours'] for o in orders if o['rework'])

def production_tool_change_cost(changes):
    return sum(c['minutes']*c['hourly']/60+c['tool'] for c in changes)

def quality_failure_by_lot(tests):
    return dict(Counter(t['lot'] for t in tests if not t['passed']))

def quality_inspection_interval(units,interval):
    return list(range(interval,units+1,interval))

def measurement_relative_error(reference,value):
    return round(abs(value-reference)/abs(reference),6)

def sample_transport_time(samples):
    return {s['id']:s['received']-s['sent'] for s in samples}

def audit_risk_weighted_score(controls):
    return sum(c['risk']*c['score'] for c in controls)/sum(c['risk'] for c in controls)

def document_attachment_gap(docs):
    return [d['id'] for d in docs if d['required'] and not d['attachments']]

def account_shared_email(accounts):
    return sorted(k for k,v in Counter(a['email'] for a in accounts).items() if v>1)

def backup_retention_count(backups,minimum):
    return {k:max(0,minimum-v) for k,v in backups.items()}

def data_text_length_check(values,maximum):
    return [i for i,v in enumerate(values) if len(v)>maximum]

def staff_contract_hours_gap(staff):
    return {s['id']:s['contract']-s['scheduled'] for s in staff}

def shift_weekend_count(shifts):
    return dict(Counter(s['employee'] for s in shifts if date.fromisoformat(s['date']).weekday()>=5))

def training_waitlist(requests,seats):
    return requests[seats:]

def event_room_turnover(sessions):
    return {k:sum(s['cleanup'] for s in sessions if s['room']==k) for k in sorted({s['room'] for s in sessions})}

def exhibit_transport_crates(objects,capacity):
    return math.ceil(sum(o['volume'] for o in objects)/capacity)

def media_bitrate_storage(seconds,kbps):
    return seconds*kbps*1000/8

def translation_deadline_capacity(jobs,daily):
    return math.ceil(sum(j['words'] for j in jobs)/daily)

def print_paper_weight(sheets,area,gsm):
    return sheets*area*gsm/1000

def archive_box_label_gap(boxes):
    return [b['id'] for b in boxes if not b.get('label')]

SPECS=[["purchase_currency_exposure",[[{"currency":"EUR","amount":10}]],{"EUR":10}],["supplier_contact_coverage",[[{"id":"A"}]],["A"]],["purchase_pack_rounding",[25,12],3],["receipt_date_variance",[[{"id":"A","actual":"2026-01-03","planned":"2026-01-01"}]],{"A":2}],["contract_indexation",[100,100,105],105],["payment_fee_net",[[{"gross":100,"fee":3}]],97],["invoice_line_duplicate",[[{"id":"A"},{"id":"A"}]],["A"]],["expense_project_totals",[[{"project":"A","amount":20}]],{"A":20}],["budget_utilization_forecast",[20,2,12],120],["cash_float_requirement",[100,[20,30]],50],["customer_first_purchase",[[{"customer":"A","date":"2026-01-02"},{"customer":"A","date":"2026-01-01"}]],{"A":"2026-01-01"}],["customer_product_affinity",[[{"items":["A","B"]}],"A"],["B"]],["lead_contact_attempts",[[{"lead":"A","type":"contact"}]],{"A":1}],["campaign_impression_cost",[10000,20],2],["subscription_proration",[30,10,30],10],["service_repeat_customer",[[{"customer":"A"},{"customer":"A"}]],["A"]],["technician_job_duration",[[{"id":"A","start":9,"end":12}]],{"A":3}],["equipment_fault_interval",[[10,30,50]],[20,20]],["maintenance_critical_spares",[[{"id":"A","critical":True,"stock":0}]],["A"]],["energy_load_factor",[50,100],0.5],["water_pump_cost",[2,10,0.2],4],["waste_weight_variance",[100,120],20],["recycling_material_price",[[{"material":"paper","kg":10,"rate":2}]],{"paper":20}],["warehouse_aisle_density",[[{"aisle":"A","occupied":5,"capacity":10}]],{"A":0.5}],["warehouse_putaway_queue",[[{"id":"A","received":True,"stored":False}]],["A"]],["shipment_package_count",[[{"packages":["A","B"]}]],2],["delivery_stop_duration",[[{"departure":20,"arrival":10}]],10],["inventory_negative_stock",[[{"sku":"A","stock":-1}]],["A"]],["production_rework_hours",[[{"hours":3,"rework":True}]],3],["production_tool_change_cost",[[{"minutes":30,"hourly":60,"tool":10}]],40],["quality_failure_by_lot",[[{"lot":"A","passed":False}]],{"A":1}],["quality_inspection_interval",[25,10],[10,20]],["measurement_relative_error",[100,105],0.05],["sample_transport_time",[[{"id":"A","received":12,"sent":9}]],{"A":3}],["audit_risk_weighted_score",[[{"risk":2,"score":4},{"risk":1,"score":1}]],3],["document_attachment_gap",[[{"id":"A","required":True,"attachments":[]}]],["A"]],["account_shared_email",[[{"email":"a@example.com"},{"email":"a@example.com"}]],["a@example.com"]],["backup_retention_count",[{"A":2},3],{"A":1}],["data_text_length_check",[["abc","abcdef"],4],[1]],["staff_contract_hours_gap",[[{"id":"A","contract":35,"scheduled":30}]],{"A":5}],["shift_weekend_count",[[{"employee":"A","date":"2026-01-03"}]],{"A":1}],["training_waitlist",[["A","B","C"],2],["C"]],["event_room_turnover",[[{"room":"A","cleanup":15}]],{"A":15}],["exhibit_transport_crates",[[{"volume":10},{"volume":15}],10],3],["media_bitrate_storage",[60,1000],7500000],["translation_deadline_capacity",[[{"words":1200}],500],3],["print_paper_weight",[100,0.5,80],4],["archive_box_label_gap",[[{"id":"A"}]],["A"]]]
