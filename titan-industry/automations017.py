from datetime import date,datetime
from collections import Counter
def water_loss(supplied, billed):
    return supplied-billed

def scrap_rate(input_mass, scrap):
    return round(100*scrap/input_mass,2)

def route_load(weights, limit):
    return {'total':sum(weights),'overload':sum(weights)>limit}

def temperature_excursions(readings, low, high):
    return [i for i,x in enumerate(readings) if not low<=x<=high]

def calibration_schedule(last, interval, today):
    return (date.fromisoformat(today)-date.fromisoformat(last)).days>=interval

def rental_charge(days, daily, deposit):
    return {'charge':days*daily,'deposit':deposit}

def shift_coverage(required, assigned):
    return sorted(set(required)-set(assigned))

def material_cost(lines):
    return round(sum(x['quantity']*x['unit_price'] for x in lines),2)

def defect_pareto(defects):
    return sorted(Counter(defects).items(),key=lambda x:(-x[1],x[0]))

def booking_duration(start, end):
    return (datetime.fromisoformat(end)-datetime.fromisoformat(start)).total_seconds()/60

def solar_yield(actual, expected):
    return round(actual/expected*100,2)

def warranty_check(purchase, months, today):
    p=date.fromisoformat(purchase); t=date.fromisoformat(today)
    return (t.year-p.year)*12+t.month-p.month<months or ((t.year-p.year)*12+t.month-p.month==months and t.day<p.day)

def stock_valuation(items):
    return round(sum(x['count']*x['cost'] for x in items),2)

def service_sla(tickets, hours):
    return [x['id'] for x in tickets if x['elapsed']>hours and not x['closed']]

def batch_mix(ingredients):
    total=sum(ingredients.values())
    return {k:round(v/total*100,2) for k,v in ingredients.items()}

def equipment_utilization(used, available):
    return round(used/available*100,2)

def quote_margin(revenue, cost):
    return round((revenue-cost)/revenue*100,2)

def inventory_reconcile(expected, counted):
    return {k:counted.get(k,0)-expected.get(k,0) for k in sorted(set(expected)|set(counted))}

def payment_allocation(balance, payments):
    return max(0,balance-sum(payments))

def inspection_check(checks):
    return [k for k,v in checks.items() if v is not True]

def work_order_sort(orders):
    return [x['id'] for x in sorted(orders,key=lambda x:(-x['priority'],x['due']))]

def packaging_volume(length, width, height, count):
    return length*width*height*count

def attendance_summary(records):
    return dict(Counter(x['status'] for x in records))

def consumption_variance(actual, budget):
    return {'difference':actual-budget,'over_budget':actual>budget}

SPECS=[["water_loss",[100,90],10],["scrap_rate",[100,5],5],["route_load",[[5,8],10],{"total":13,"overload":True}],["temperature_excursions",[[2,5,9],3,8],[0,2]],["calibration_schedule",["2026-01-01",30,"2026-02-01"],True],["rental_charge",[3,20,50],{"charge":60,"deposit":50}],["shift_coverage",[["A","B"],["A"]],["B"]],["material_cost",[[{"quantity":3,"unit_price":2}]],6],["defect_pareto",[["A","B","A"]],[["A",2],["B",1]]],["booking_duration",["2026-12-13T10:00","2026-12-13T11:30"],90],["solar_yield",[80,100],80],["warranty_check",["2025-01-01",24,"2026-12-01"],True],["stock_valuation",[[{"count":4,"cost":5}]],20],["service_sla",[[{"id":"A","elapsed":8,"closed":False}],4],["A"]],["batch_mix",[{"A":30,"B":70}],{"A":30,"B":70}],["equipment_utilization",[5,10],50],["quote_margin",[100,70],30],["inventory_reconcile",[{"A":5},{"A":3,"B":2}],{"A":-2,"B":2}],["payment_allocation",[100,[30,20]],50],["inspection_check",[{"A":True,"B":False}],["B"]],["work_order_sort",[[{"id":"A","priority":1,"due":"2026-12-13"},{"id":"B","priority":2,"due":"2026-12-14"}]],["B","A"]],["packaging_volume",[2,3,4,5],120],["attendance_summary",[[{"status":"present"},{"status":"absent"}]],{"present":1,"absent":1}],["consumption_variance",[120,100],{"difference":20,"over_budget":True}]]
