from datetime import date
from collections import Counter
import math
def gross_margin_rate(revenue,cost):
    return (revenue-cost)/revenue

def labor_cost(shifts):
    return sum(x['hours']*x['rate'] for x in shifts)

def tax_reserve(receipts,fraction):
    return sum(receipts)*fraction

def receivable_days(receivables,annual_sales):
    return receivables/annual_sales*365

def payment_discount(invoice,discount):
    return invoice*(1-discount)

def installment_plan(amount,n):
    cents=round(amount*100);q,r=divmod(cents,n)
    return [(q+(i<r))/100 for i in range(n)]

def bank_match(bank,ledger):
    return [x['id'] for x in bank if not any(x['amount']==y['amount'] and x['ref']==y['ref'] for y in ledger)]

def expense_categories(rows):
    out={}
    for r in rows:out[r['category']]=out.get(r['category'],0)+r['amount']
    return out

def quote_expiry(quotes,today):
    return [q['id'] for q in quotes if q['status']=='open' and date.fromisoformat(q['until'])<date.fromisoformat(today)]

def sales_pipeline(deals):
    return sum(d['value']*d['probability'] for d in deals)

def customer_lifetime(monthly,months,margin):
    return monthly*months*margin

def campaign_cpa(cost,conversions):
    return cost/conversions

def campaign_roas(revenue,spend):
    return revenue/spend

def email_bounce(sent,bounced):
    return bounced/sent

def ticket_escalation(tickets):
    return [t['id'] for t in tickets if not t['closed'] and t['age']>t['limit']]

def response_percentile(times,p):
    return sorted(times)[max(0,math.ceil(p*len(times))-1)]

def warehouse_fill(bins):
    return sum(b['used'] for b in bins)/sum(b['capacity'] for b in bins)

def pick_accuracy(correct,total):
    return correct/total

def shipment_weight(packages):
    return sum(p['weight']*p['count'] for p in packages)

def dimensional_weight(length,width,height,divisor):
    return length*width*height/divisor

def cycle_count(items):
    return sorted(x['id'] for x in items if x['days_since_count']>=x['interval'])

def stockout_days(daily):
    return sum(x<=0 for x in daily)

def fifo_pick(lots,qty):
    out=[]
    for lot in sorted(lots,key=lambda x:x['received']):
        n=min(qty,lot['qty']);out.append([lot['id'],n]);qty-=n
        if qty==0:break
    if qty:raise ValueError('Insufficient stock')
    return out

def production_balance(stations):
    return {'bottleneck':max(stations,key=stations.get),'cycle':max(stations.values())}

def machine_changeover(runs):
    return sum(a!=b for a,b in zip(runs,runs[1:]))

def tool_life(tools):
    return [t['id'] for t in tools if t['used']>=t['limit']]

def quality_sampling(lot_size,interval):
    return list(range(interval,lot_size+1,interval))

def measurement_range(values,lower,upper):
    return [v for v in values if not lower<=v<=upper]

def process_spread(values):
    return max(values)-min(values)

def energy_baseline(baseline,current):
    return (baseline-current)/baseline

def pump_volume(flow,minutes):
    return flow*minutes

def irrigation_budget(area,litres_per_m2,days):
    return area*litres_per_m2*days

def solar_self_use(generated,exported):
    return (generated-exported)/generated

def recycling_contamination(total,contaminants):
    return contaminants/total

def transport_emissions(legs):
    return sum(x['km']*x['kg_per_km'] for x in legs)

def room_utilization(booked,available):
    return booked/available

def staff_absence(planned,absent):
    return absent/planned

def leave_balance(earned,taken,carry):
    return earned+carry-taken

def shift_cost(hours,rate,premium_hours,premium):
    return hours*rate+premium_hours*rate*premium

def skills_gap(required,available):
    return sorted(set(required)-set(available))

def document_versions(docs):
    out={}
    for d in docs:out[d['id']]=max(out.get(d['id'],0),d['version'])
    return out

def backup_age(last,today):
    return (date.fromisoformat(today)-date.fromisoformat(last)).days

def password_rotation_due(accounts,today):
    return [a['id'] for a in accounts if (date.fromisoformat(today)-date.fromisoformat(a['changed'])).days>a['max_days']]

def data_completeness(rows,fields):
    return sum(r.get(f) not in (None,'') for r in rows for f in fields)/(len(rows)*len(fields))

def unique_key_conflicts(rows,key):
    return sorted(k for k,v in Counter(r[key] for r in rows).items() if v>1)

def event_attendance(registered,attended):
    return len(set(registered)&set(attended))/len(set(registered))

def survey_completion(started,finished):
    return finished/started

def service_renewal(contracts,today,horizon):
    return [c['id'] for c in contracts if 0<=(date.fromisoformat(c['end'])-date.fromisoformat(today)).days<=horizon]

SPECS=[["gross_margin_rate",[100,60],0.4],["labor_cost",[[{"hours":8,"rate":20}]],160],["tax_reserve",[[100,200],0.2],60],["receivable_days",[100,3650],10],["payment_discount",[100,0.05],95],["installment_plan",[10,3],[3.34,3.33,3.33]],["bank_match",[[{"id":"A","amount":10,"ref":"X"}],[]],["A"]],["expense_categories",[[{"category":"A","amount":5},{"category":"A","amount":3}]],{"A":8}],["quote_expiry",[[{"id":"A","status":"open","until":"2026-01-01"}],"2026-02-01"],["A"]],["sales_pipeline",[[{"value":100,"probability":0.5}]],50],["customer_lifetime",[10,12,0.5],60],["campaign_cpa",[100,5],20],["campaign_roas",[200,50],4],["email_bounce",[100,5],0.05],["ticket_escalation",[[{"id":"A","closed":False,"age":10,"limit":5}]],["A"]],["response_percentile",[[1,2,3,4],0.75],3],["warehouse_fill",[[{"used":5,"capacity":10}]],0.5],["pick_accuracy",[99,100],0.99],["shipment_weight",[[{"weight":2,"count":3}]],6],["dimensional_weight",[50,40,25,5000],10],["cycle_count",[[{"id":"A","days_since_count":30,"interval":20}]],["A"]],["stockout_days",[[2,0,0,1]],2],["fifo_pick",[[{"id":"B","received":"2026-02-01","qty":4},{"id":"A","received":"2026-01-01","qty":3}],5],[["A",3],["B",2]]],["production_balance",[{"A":3,"B":5}],{"bottleneck":"B","cycle":5}],["machine_changeover",[[1,1,2,3]],2],["tool_life",[[{"id":"A","used":10,"limit":10}]],["A"]],["quality_sampling",[20,5],[5,10,15,20]],["measurement_range",[[1,5,9],2,8],[1,9]],["process_spread",[[1,3,7]],6],["energy_baseline",[100,80],0.2],["pump_volume",[10,5],50],["irrigation_budget",[10,2,3],60],["solar_self_use",[100,40],0.6],["recycling_contamination",[100,5],0.05],["transport_emissions",[[{"km":10,"kg_per_km":2}]],20],["room_utilization",[30,60],0.5],["staff_absence",[100,5],0.05],["leave_balance",[25,10,2],17],["shift_cost",[8,10,2,0.5],90],["skills_gap",[["A","B"],["A"]],["B"]],["document_versions",[[{"id":"A","version":1},{"id":"A","version":2}]],{"A":2}],["backup_age",["2026-01-01","2026-01-04"],3],["password_rotation_due",[[{"id":"A","changed":"2026-01-01","max_days":10}],"2026-02-01"],["A"]],["data_completeness",[[{"A":1}],["A","B"]],0.5],["unique_key_conflicts",[[{"id":"A"},{"id":"A"}],"id"],["A"]],["event_attendance",[["A","B"],["A"]],0.5],["survey_completion",[100,80],0.8],["service_renewal",[[{"id":"A","end":"2026-01-10"}],"2026-01-01",10],["A"]]]
