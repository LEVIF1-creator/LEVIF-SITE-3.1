from datetime import date
from collections import Counter
import math
def lead_time(orders):
    return {x['id']:(date.fromisoformat(x['delivered'])-date.fromisoformat(x['ordered'])).days for x in orders}

def abc_stock(items):
    return sorted(items,key=lambda x:-x['annual_units']*x['unit_cost'])

def break_even(fixed,price,cost):
    return math.ceil(fixed/(price-cost))

def reorder_point(daily,lead,safety):
    return daily*lead+safety

def overtime(hours,standard):
    return sum(max(0,x-standard) for x in hours)

def conversion_funnel(counts):
    return [round(b/a*100,2) for a,b in zip(counts,counts[1:])]

def invoice_tax_split(gross,rate):
    return round(gross-gross/(1+rate),2)

def asset_depreciation(cost,residual,years):
    return (cost-residual)/years

def delivery_otif(orders):
    return sum(x['on_time'] and x['complete'] for x in orders)/len(orders)

def energy_peak(readings):
    return max(readings,key=lambda x:x['kw'])

def duplicate_contacts(emails):
    return sorted(k for k,v in Counter(x.strip().lower() for x in emails).items() if v>1)

def project_critical_tasks(tasks):
    return [x['id'] for x in tasks if x['remaining']>x['days_available']]

def cash_runway(cash,burn):
    return cash/burn

def return_rate(sold,returned):
    return returned/sold

def supplier_concentration(spend):
    return max(spend.values())/sum(spend.values())

def appointment_gaps(slots):
    return [b[0]-a[1] for a,b in zip(sorted(slots),sorted(slots)[1:])]

def fleet_cost(fuel,maintenance,distance):
    return (fuel+maintenance)/distance

def batch_expiry(lots,today):
    return [x['id'] for x in lots if date.fromisoformat(x['expiry'])<date.fromisoformat(today)]

def weighted_grade(scores,weights):
    return sum(s*w for s,w in zip(scores,weights))/sum(weights)

def water_intensity(litres,units):
    return litres/units

def service_backlog(tickets):
    return dict(Counter(x['team'] for x in tickets if not x['done']))

def discount_ladder(amount,tiers):
    return amount*(1-max([x[1] for x in tiers if amount>=x[0]]+[0]))

def schedule_overlap(slots):
    return [[a[0],b[0]] for i,a in enumerate(slots) for b in slots[i+1:] if a[1]<b[2] and b[1]<a[2]]

def forecast_error(actual,predicted):
    return sum(abs(a-b) for a,b in zip(actual,predicted))/len(actual)

SPECS=[["lead_time",[[{"id":"A","ordered":"2026-01-01","delivered":"2026-01-03"}]],{"A":2}],["abc_stock",[[{"annual_units":2,"unit_cost":3}]],[{"annual_units":2,"unit_cost":3}]],["break_even",[100,15,5],10],["reorder_point",[5,4,10],30],["overtime",[[40,42],35],12],["conversion_funnel",[[100,50,10]],[50,20]],["invoice_tax_split",[120,0.2],20],["asset_depreciation",[1000,100,3],300],["delivery_otif",[[{"on_time":True,"complete":True},{"on_time":False,"complete":True}]],0.5],["energy_peak",[[{"hour":1,"kw":2},{"hour":2,"kw":4}]],{"hour":2,"kw":4}],["duplicate_contacts",[["A@x","a@x"]],["a@x"]],["project_critical_tasks",[[{"id":"A","remaining":5,"days_available":3}]],["A"]],["cash_runway",[1000,200],5],["return_rate",[100,4],0.04],["supplier_concentration",[{"A":80,"B":20}],0.8],["appointment_gaps",[[[0,30],[45,60]]],[15]],["fleet_cost",[100,50,300],0.5],["batch_expiry",[[{"id":"A","expiry":"2026-01-01"}],"2026-02-01"],["A"]],["weighted_grade",[[10,20],[1,3]],17.5],["water_intensity",[100,20],5],["service_backlog",[[{"team":"A","done":False}]],{"A":1}],["discount_ladder",[100,[[50,0.1]]],90],["schedule_overlap",[[["A",0,10],["B",5,15]]],[["A","B"]]],["forecast_error",[[10,20],[12,16]],3]]
