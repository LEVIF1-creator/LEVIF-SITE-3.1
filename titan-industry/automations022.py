from datetime import date
import math
def unit_contribution(price,variable):
    return price-variable

def working_capital(assets,liabilities):
    return assets-liabilities

def current_ratio(assets,liabilities):
    return assets/liabilities

def quick_ratio(assets,inventory,liabilities):
    return (assets-inventory)/liabilities

def interest_coverage(ebit,interest):
    return ebit/interest

def simple_interest(principal,rate,years):
    return principal*rate*years

def compound_balance(principal,rate,years):
    return round(principal*(1+rate)**years,2)

def loan_to_value(loan,value):
    return loan/value

def discounted_cashflows(flows,rate):
    return round(sum(v/(1+rate)**i for i,v in enumerate(flows,1)),2)

def payback_period(investment,annual):
    return investment/annual

def revenue_growth(prior,current):
    return (current-prior)/prior

def sales_mix(sales):
    return {k:v/sum(sales.values()) for k,v in sales.items()}

def average_order(orders):
    return sum(orders)/len(orders)

def basket_units(orders):
    return sum(orders)/len(orders)

def coupon_redemption(issued,used):
    return used/issued

def lead_response(leads):
    return [x['id'] for x in leads if x['minutes']>x['target']]

def renewal_value(contracts):
    return sum(x['value'] for x in contracts if x['renewed'])

def cart_abandonment(carts,orders):
    return 1-orders/carts

def product_attach(base,addons):
    return addons/base

def market_share(own,total):
    return own/total

def dock_utilization(occupied,total):
    return occupied/total

def truck_cube(packages):
    return sum(x['l']*x['w']*x['h']*x['count'] for x in packages)

def delivery_density(stops,km):
    return stops/km

def freight_allocation(cost,weights):
    return [round(cost*w/sum(weights),2) for w in weights]

def warehouse_slotting(items):
    return sorted(items,key=lambda x:-x['picks'])

def lot_age(lots,today):
    return {x['id']:(date.fromisoformat(today)-date.fromisoformat(x['received'])).days for x in lots}

def stock_coverage_alert(items):
    return [x['id'] for x in items if x['stock']<x['daily']*x['lead']]

def order_fill(ordered,shipped):
    return shipped/ordered

def batch_cost(materials,labor,units):
    return (sum(materials)+labor)/units

def line_efficiency(output,ideal):
    return output/ideal

def setup_cost(minutes,rate):
    return minutes/60*rate

def reject_cost(rejects,unit_cost):
    return rejects*unit_cost

def material_density(mass,volume):
    return mass/volume

def mix_concentration(solute,total):
    return solute/total

def dilution_volume(initial,target,volume):
    return initial*volume/target

def temperature_delta(before,after):
    return after-before

def airflow_volume(flow,hours):
    return flow*hours

def filter_pressure_alert(readings,limit):
    return [i for i,x in enumerate(readings) if x>limit]

def maintenance_cost_share(maintenance,total):
    return maintenance/total

def spare_parts_budget(parts):
    return sum(x['qty']*x['cost'] for x in parts)

def meeting_cost(attendees,hours):
    return sum(attendees)*hours

def staffing_shortfall(required,available):
    return max(0,required-available)

def training_hours(sessions):
    return sum(x['hours']*x['participants'] for x in sessions)

def workload_balance(teams):
    return {k:v-sum(teams.values())/len(teams) for k,v in teams.items()}

def document_retention_due(docs,today):
    return [x['id'] for x in docs if date.fromisoformat(x['retain_until'])<=date.fromisoformat(today)]

def record_change_set(before,after):
    return sorted(k for k in set(before)|set(after) if before.get(k)!=after.get(k))

def survey_weighted_mean(scores,weights):
    return sum(a*b for a,b in zip(scores,weights))/sum(weights)

def incident_frequency(incidents,hours):
    return incidents/hours*1000

SPECS=[["unit_contribution",[20,12],8],["working_capital",[100,40],60],["current_ratio",[100,50],2],["quick_ratio",[100,20,40],2],["interest_coverage",[100,20],5],["simple_interest",[1000,0.05,2],100],["compound_balance",[1000,0.1,2],1210],["loan_to_value",[80,100],0.8],["discounted_cashflows",[[110],0.1],100],["payback_period",[1000,250],4],["revenue_growth",[100,120],0.2],["sales_mix",[{"A":25,"B":75}],{"A":0.25,"B":0.75}],["average_order",[[20,40]],30],["basket_units",[[2,4]],3],["coupon_redemption",[100,10],0.1],["lead_response",[[{"id":"A","minutes":20,"target":10}]],["A"]],["renewal_value",[[{"value":100,"renewed":True}]],100],["cart_abandonment",[100,25],0.75],["product_attach",[100,20],0.2],["market_share",[10,100],0.1],["dock_utilization",[4,8],0.5],["truck_cube",[[{"l":2,"w":1,"h":1,"count":3}]],6],["delivery_density",[20,100],0.2],["freight_allocation",[100,[1,3]],[25,75]],["warehouse_slotting",[[{"id":"A","picks":1},{"id":"B","picks":5}]],[{"id":"B","picks":5},{"id":"A","picks":1}]],["lot_age",[[{"id":"A","received":"2026-01-01"}],"2026-01-03"],{"A":2}],["stock_coverage_alert",[[{"id":"A","stock":5,"daily":2,"lead":3}]],["A"]],["order_fill",[100,90],0.9],["batch_cost",[[10,20],10,4],10],["line_efficiency",[80,100],0.8],["setup_cost",[30,60],30],["reject_cost",[5,10],50],["material_density",[10,2],5],["mix_concentration",[5,100],0.05],["dilution_volume",[10,2,5],25],["temperature_delta",[10,15],5],["airflow_volume",[100,2],200],["filter_pressure_alert",[[1,5,2],3],[1]],["maintenance_cost_share",[10,100],0.1],["spare_parts_budget",[[{"qty":2,"cost":5}]],10],["meeting_cost",[[20,30],2],100],["staffing_shortfall",[10,7],3],["training_hours",[[{"hours":2,"participants":5}]],10],["workload_balance",[{"A":10,"B":20}],{"A":-5,"B":5}],["document_retention_due",[[{"id":"A","retain_until":"2026-01-01"}],"2026-01-02"],["A"]],["record_change_set",[{"A":1},{"A":2,"B":3}],["A","B"]],["survey_weighted_mean",[[1,5],[1,1]],3],["incident_frequency",[2,1000],2]]
