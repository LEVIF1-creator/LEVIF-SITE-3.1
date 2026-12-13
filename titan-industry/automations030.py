from datetime import date
from collections import Counter
import math
def purchase_supplier_capacity(orders,capacity):
    return {k:max(0,sum(o['qty'] for o in orders if o['supplier']==k)-v) for k,v in capacity.items()}

def supplier_delivery_consistency(days):
    return max(days)-min(days)

def purchase_freight_share(lines,freight):
    return {l['id']:round(freight*l['weight']/sum(x['weight'] for x in lines),2) for l in lines}

def receipt_damage_rate(received,damaged):
    return damaged/received

def contract_renewal_value(contracts,today):
    return sum(c['value'] for c in contracts if c['renewal']<=today and c['active'])

def payment_currency_conversion(payments,rates):
    return round(sum(p['amount']*rates[p['currency']] for p in payments),2)

def invoice_missing_purchase_ref(invoices):
    return [i['id'] for i in invoices if not i.get('purchase_ref')]

def expense_duplicate_claim(claims):
    return sorted(k for k,v in Counter(c['receipt'] for c in claims).items() if v>1)

def budget_reserve_release(reserve,approved):
    return max(0,reserve-sum(approved))

def cash_bank_deposit_gap(sales,deposits):
    return sum(sales)-sum(deposits)

def customer_account_merge_candidates(customers):
    return sorted(k for k,v in Counter(c['email'].strip().lower() for c in customers).items() if v>1)

def customer_product_return_rate(sold,returned):
    return {k:returned.get(k,0)/v for k,v in sold.items()}

def lead_channel_priority(leads,weights):
    return sorted(leads,key=lambda l:-weights.get(l['channel'],0))

def campaign_daily_pacing(budget,days,elapsed,spent):
    return round(budget*elapsed/days-spent,2)

def subscription_failed_payment_queue(plans):
    return [p['id'] for p in plans if p['active'] and p['payment_failed']]

def service_quote_acceptance(quotes):
    return sum(q['accepted'] for q in quotes)/len(quotes)

def technician_region_coverage(jobs,staff):
    return {j['id']:sorted(s['id'] for s in staff if j['region'] in s['regions']) for j in jobs}

def equipment_lease_expiry(assets,today):
    return [a['id'] for a in assets if a['lease_end']<=today]

def maintenance_response_delay(tickets):
    return {t['id']:t['arrival']-t['reported'] for t in tickets}

def energy_standby_consumption(devices,hours):
    return sum(d['watts']*hours/1000 for d in devices)

def water_storage_days(volume,daily):
    return volume/daily

def waste_bin_utilization(bins):
    return {b['id']:b['used']/b['capacity'] for b in bins}

def recycling_pickup_revenue(pickups):
    return sum(p['weight']*p['price']-p['transport'] for p in pickups)

def warehouse_pallet_positions(pallets,stack):
    return math.ceil(pallets/stack)

def warehouse_cycle_count_schedule(items,today):
    return [i['sku'] for i in items if i['next_count']<=today]

def shipment_carrier_cost_compare(carriers,weight):
    return sorted([{'id':c['id'],'cost':c['base']+c['rate']*weight} for c in carriers],key=lambda c:c['cost'])

def delivery_address_validation(orders):
    return [o['id'] for o in orders if not o.get('postal') or not o.get('street')]

def inventory_slow_moving_value(items,days):
    return sum(i['stock']*i['cost'] for i in items if i['idle_days']>=days)

def production_machine_queue(jobs):
    return {k:sum(j['minutes'] for j in jobs if j['machine']==k) for k in sorted({j['machine'] for j in jobs})}

def production_batch_trace_gap(batches):
    return [b['id'] for b in batches if not b.get('input_lots')]

def quality_rework_cost(jobs):
    return sum(j['labor']+j['materials'] for j in jobs if j['rework'])

def quality_control_chart_limits(mean,sigma):
    return [mean-3*sigma,mean+3*sigma]

def measurement_offset_correction(values,offset):
    return [round(v-offset,6) for v in values]

def sample_hold_time_alert(samples,limit):
    return [s['id'] for s in samples if s['elapsed']>limit]

def audit_action_completion(actions):
    return sum(a['closed'] for a in actions)/len(actions)

def document_language_inventory(docs):
    return dict(Counter(d['language'] for d in docs))

def account_mfa_gap(accounts):
    return [a['id'] for a in accounts if a['active'] and not a['mfa']]

def backup_storage_forecast(current,growth,months):
    return current+growth*months

def data_integer_validation(values):
    return [i for i,v in enumerate(values) if type(v) is not int]

def staff_probation_review(staff,today):
    return [s['id'] for s in staff if s['review']<=today and not s['reviewed']]

def shift_location_coverage(shifts,required):
    return {k:max(0,v-sum(s['staff'] for s in shifts if s['location']==k)) for k,v in required.items()}

def training_session_fill(sessions):
    return {s['id']:s['booked']/s['capacity'] for s in sessions}

def event_sponsor_balance(sponsors):
    return sum(s['pledged']-s['received'] for s in sponsors)

def exhibit_humidity_alert(rooms,low,high):
    return [r['id'] for r in rooms if not low<=r['humidity']<=high]

def media_audio_duration(clips):
    return sum(c['seconds'] for c in clips if c['type']=='audio')

def translation_vendor_cost(jobs):
    return sum(j['words']*j['rate'] for j in jobs)

def print_trim_waste(sheet_area,used_area,sheets):
    return (sheet_area-used_area)*sheets

def archive_digitization_progress(boxes):
    return sum(b['scanned'] for b in boxes)/sum(b['pages'] for b in boxes)

SPECS=[["purchase_supplier_capacity",[[{"supplier":"A","qty":12}],{"A":10}],{"A":2}],["supplier_delivery_consistency",[[3,5,4]],2],["purchase_freight_share",[[{"id":"A","weight":2},{"id":"B","weight":3}],10],{"A":4,"B":6}],["receipt_damage_rate",[100,4],0.04],["contract_renewal_value",[[{"value":100,"renewal":"2026-01-01","active":True}],"2026-01-02"],100],["payment_currency_conversion",[[{"amount":100,"currency":"USD"}],{"USD":0.9}],90],["invoice_missing_purchase_ref",[[{"id":"A"}]],["A"]],["expense_duplicate_claim",[[{"receipt":"A"},{"receipt":"A"}]],["A"]],["budget_reserve_release",[100,[20,30]],50],["cash_bank_deposit_gap",[[100,50],[120]],30],["customer_account_merge_candidates",[[{"email":"A@x.test"},{"email":"a@x.test"}]],["a@x.test"]],["customer_product_return_rate",[{"A":100},{"A":5}],{"A":0.05}],["lead_channel_priority",[[{"channel":"A"},{"channel":"B"}],{"A":1,"B":2}],[{"channel":"B"},{"channel":"A"}]],["campaign_daily_pacing",[300,30,10,80],20],["subscription_failed_payment_queue",[[{"id":"A","active":True,"payment_failed":True}]],["A"]],["service_quote_acceptance",[[{"accepted":True},{"accepted":False}]],0.5],["technician_region_coverage",[[{"id":"A","region":"N"}],[{"id":"T","regions":["N"]}]],{"A":["T"]}],["equipment_lease_expiry",[[{"id":"A","lease_end":"2026-01-01"}],"2026-01-02"],["A"]],["maintenance_response_delay",[[{"id":"A","arrival":12,"reported":9}]],{"A":3}],["energy_standby_consumption",[[{"watts":100},{"watts":50}],10],1.5],["water_storage_days",[1000,200],5],["waste_bin_utilization",[[{"id":"A","used":40,"capacity":100}]],{"A":0.4}],["recycling_pickup_revenue",[[{"weight":100,"price":0.5,"transport":10}]],40],["warehouse_pallet_positions",[25,3],9],["warehouse_cycle_count_schedule",[[{"sku":"A","next_count":"2026-01-01"}],"2026-01-02"],["A"]],["shipment_carrier_cost_compare",[[{"id":"A","base":10,"rate":2},{"id":"B","base":5,"rate":1}],10],[{"id":"B","cost":15},{"id":"A","cost":30}]],["delivery_address_validation",[[{"id":"A","postal":"12345"}]],["A"]],["inventory_slow_moving_value",[[{"stock":10,"cost":5,"idle_days":100}],90],50],["production_machine_queue",[[{"machine":"A","minutes":20},{"machine":"A","minutes":30}]],{"A":50}],["production_batch_trace_gap",[[{"id":"A","input_lots":[]}]],["A"]],["quality_rework_cost",[[{"labor":20,"materials":5,"rework":True}]],25],["quality_control_chart_limits",[10,2],[4,16]],["measurement_offset_correction",[[10,12],2],[8,10]],["sample_hold_time_alert",[[{"id":"A","elapsed":30}],24],["A"]],["audit_action_completion",[[{"closed":True},{"closed":False}]],0.5],["document_language_inventory",[[{"language":"FR"},{"language":"EN"}]],{"FR":1,"EN":1}],["account_mfa_gap",[[{"id":"A","active":True,"mfa":False}]],["A"]],["backup_storage_forecast",[100,10,6],160],["data_integer_validation",[[1,2.5,"3"]],[1,2]],["staff_probation_review",[[{"id":"A","review":"2026-01-01","reviewed":False}],"2026-01-02"],["A"]],["shift_location_coverage",[[{"location":"A","staff":2}],{"A":3}],{"A":1}],["training_session_fill",[[{"id":"A","booked":5,"capacity":10}]],{"A":0.5}],["event_sponsor_balance",[[{"pledged":100,"received":40}]],60],["exhibit_humidity_alert",[[{"id":"A","humidity":70}],40,60],["A"]],["media_audio_duration",[[{"seconds":10,"type":"audio"},{"seconds":20,"type":"video"}]],10],["translation_vendor_cost",[[{"words":100,"rate":0.2}]],20],["print_trim_waste",[2,1.5,100],50],["archive_digitization_progress",[[{"scanned":50,"pages":100}]],0.5]]
