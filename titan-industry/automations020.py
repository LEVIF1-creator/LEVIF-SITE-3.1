from datetime import date
from collections import Counter
import math
def unpaid_total(rows):
    return sum(r['amount'] for r in rows if not r['paid'])

def median_wait(values):
    return sorted(values)[len(values)//2] if len(values)%2 else sum(sorted(values)[len(values)//2-1:len(values)//2+1])/2

def capacity_remaining(capacity,booked):
    return capacity-sum(booked)

def currency_budget(lines,rate):
    return round(sum(lines)*rate,2)

def refund_reconcile(refunds,ledger):
    return sorted(set(refunds)-set(ledger))

def invoice_sequence(numbers):
    return sorted(set(range(min(numbers),max(numbers)+1))-set(numbers))

def customer_retention(previous,current):
    return len(set(previous)&set(current))/len(set(previous))

def churn_count(previous,current):
    return sorted(set(previous)-set(current))

def weighted_price(lines):
    return sum(x['qty']*x['price'] for x in lines)/sum(x['qty'] for x in lines)

def pallet_count(units,per_pallet):
    return math.ceil(units/per_pallet)

def fuel_efficiency(litres,km):
    return litres/km*100

def inventory_turnover(cost,opening,closing):
    return cost/((opening+closing)/2)

def safety_stock_days(stock,daily):
    return stock/daily

def production_takt(minutes,demand):
    return minutes/demand

def downtime_rate(planned,stopped):
    return stopped/planned

def first_pass_yield(total,reworked,rejected):
    return (total-reworked-rejected)/total

def lot_genealogy(edges,root):
    seen=set();todo=[root]
    while todo:
        x=todo.pop()
        for a,b in edges:
            if a==x and b not in seen and b!=root:seen.add(b);todo.append(b)
    return sorted(seen)

def purchase_variance(actual,standard,qty):
    return (actual-standard)*qty

def oee(availability,performance,quality):
    return round(availability*performance*quality,6)

def defect_ppm(defects,units):
    return defects/units*1000000

def heat_loss(area,u,delta):
    return area*u*delta

def battery_energy(volts,amp_hours):
    return volts*amp_hours

def rain_capture(area,mm,coefficient):
    return area*mm*coefficient

def carbon_inventory(activities):
    return sum(x['quantity']*x['factor'] for x in activities)

def subscription_mrr(subscriptions):
    return sum(x['monthly'] for x in subscriptions if x['active'])

def cohort_revenue(rows):
    out={}
    for r in rows:out[r['cohort']]=out.get(r['cohort'],0)+r['revenue']
    return out

def budget_envelope(budget,committed,paid):
    return budget-committed-paid

def commission(sales,rate,threshold):
    return max(0,sales-threshold)*rate

def tiered_shipping(weight,tiers):
    return next(price for limit,price in sorted(tiers) if weight<=limit)

def contact_consent(contacts):
    return [x['id'] for x in contacts if x['consent'] is True]

def missing_fields(record,required):
    return [k for k in required if record.get(k) in (None,'')]

def file_extensions(names,allowed):
    return [n for n in names if n.rsplit('.',1)[-1].lower() not in allowed]

def access_review(accounts):
    return [x['id'] for x in accounts if x['active'] and not x['approved']]

def training_expiry(records,today):
    return [x['id'] for x in records if date.fromisoformat(x['valid_until'])<date.fromisoformat(today)]

def meeting_quorum(present,eligible,minimum):
    return present/eligible>=minimum

def task_dependencies(tasks,done):
    return [x['id'] for x in tasks if set(x['requires'])<=set(done) and x['id'] not in done]

def queue_wait(arrivals,starts):
    return [b-a for a,b in zip(arrivals,starts)]

def room_capacity(rooms,people):
    return [x['id'] for x in rooms if x['capacity']>=people]

def stock_transfer(source,target,qty):
    return {'source':source-qty,'target':target+qty} if 0<=qty<=source else None

def kit_availability(stock,bom):
    return min(stock.get(k,0)//v for k,v in bom.items())

def cutting_waste(sheet,parts):
    return sheet-sum(parts)

def recipe_scale(recipe,factor):
    return {k:v*factor for k,v in recipe.items()}

def sample_interval(start,end,step):
    return list(range(start,end+1,step))

def rolling_average(values,n):
    return [sum(values[i:i+n])/n for i in range(len(values)-n+1)]

def threshold_hysteresis(values,low,high):
    state=False;out=[]
    for v in values:
        if v>=high:state=True
        elif v<=low:state=False
        out.append(state)
    return out

def survey_distribution(answers):
    return dict(Counter(answers))

def net_promoter(scores):
    return 100*(sum(x>=9 for x in scores)-sum(x<=6 for x in scores))/len(scores)

def reconciliation_keys(left,right):
    return {'missing':sorted(set(left)-set(right)),'extra':sorted(set(right)-set(left))}

SPECS=[["unpaid_total",[[{"amount":10,"paid":False}]],10],["median_wait",[[1,3,9]],3],["capacity_remaining",[20,[3,4]],13],["currency_budget",[[10,20],2],60],["refund_reconcile",[["A","B"],["A"]],["B"]],["invoice_sequence",[[1,3]],[2]],["customer_retention",[["A","B"],["A"]],0.5],["churn_count",[["A","B"],["B"]],["A"]],["weighted_price",[[{"qty":2,"price":5}]],5],["pallet_count",[21,10],3],["fuel_efficiency",[10,200],5],["inventory_turnover",[100,20,30],4],["safety_stock_days",[100,20],5],["production_takt",[480,120],4],["downtime_rate",[100,10],0.1],["first_pass_yield",[100,5,5],0.9],["lot_genealogy",[[["A","B"],["B","C"]],"A"],["B","C"]],["purchase_variance",[6,5,10],10],["oee",[0.9,0.8,1],0.72],["defect_ppm",[1,1000],1000],["heat_loss",[10,2,5],100],["battery_energy",[12,10],120],["rain_capture",[10,5,0.8],40],["carbon_inventory",[[{"quantity":5,"factor":2}]],10],["subscription_mrr",[[{"monthly":10,"active":True}]],10],["cohort_revenue",[[{"cohort":"A","revenue":5}]],{"A":5}],["budget_envelope",[100,20,30],50],["commission",[100,0.1,50],5],["tiered_shipping",[3,[[5,10],[10,20]]],10],["contact_consent",[[{"id":"A","consent":True}]],["A"]],["missing_fields",[{"A":1},["A","B"]],["B"]],["file_extensions",[["a.pdf","b.exe"],["pdf"]],["b.exe"]],["access_review",[[{"id":"A","active":True,"approved":False}]],["A"]],["training_expiry",[[{"id":"A","valid_until":"2025-01-01"}],"2026-01-01"],["A"]],["meeting_quorum",[6,10,0.5],True],["task_dependencies",[[{"id":"B","requires":["A"]}],["A"]],["B"]],["queue_wait",[[0,5],[2,8]],[2,3]],["room_capacity",[[{"id":"A","capacity":10}],5],["A"]],["stock_transfer",[10,2,3],{"source":7,"target":5}],["kit_availability",[{"A":10,"B":5},{"A":2,"B":1}],5],["cutting_waste",[100,[20,30]],50],["recipe_scale",[{"A":2},3],{"A":6}],["sample_interval",[0,10,5],[0,5,10]],["rolling_average",[[1,3,5],2],[2,4]],["threshold_hysteresis",[[0,10,5,0],2,8],[False,True,True,False]],["survey_distribution",[["A","A","B"]],{"A":2,"B":1}],["net_promoter",[[10,5,8]],0],["reconciliation_keys",[["A"],["B"]],{"missing":["A"],"extra":["B"]}]]
