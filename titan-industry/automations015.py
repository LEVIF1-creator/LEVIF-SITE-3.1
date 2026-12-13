from datetime import date
from collections import Counter
from decimal import Decimal
def reorder(stock,reserved,minimum,target):
    if min(stock,reserved,minimum,target)<0 or target<minimum:raise ValueError('invalid stock')
    available=stock-reserved
    return max(0,target-available) if available<minimum else 0
def invoice_age(invoices,as_of):
    today=date.fromisoformat(as_of)
    return {x['id']:max(0,(today-date.fromisoformat(x['due'])).days) for x in invoices if not x['paid']}
def batch_trace(edges,origin):
    seen=set();todo=[origin]
    while todo:
        node=todo.pop()
        if node in seen:continue
        seen.add(node);todo.extend(b for a,b in edges if a==node)
    return sorted(seen)
def energy_cost(readings,tariff):
    if tariff<0 or any(x<0 for x in readings):raise ValueError('negative input')
    return round(sum(readings)*tariff,2)
def expiry_queue(items,as_of):
    today=date.fromisoformat(as_of)
    return sorted([x['id'] for x in items if date.fromisoformat(x['expiry'])<=today])
def quality_yield(good,rejected):
    if min(good,rejected)<0 or good+rejected==0:raise ValueError('invalid counts')
    return round(good/(good+rejected)*100,2)
def duplicate_orders(orders):
    return sorted(k for k,v in Counter(x['reference'] for x in orders).items() if v>1)
def cash_forecast(opening,flows):
    result=[]
    for x in flows:
        opening=Decimal(str(opening))+Decimal(str(x));result.append(str(opening))
    return result
def maintenance_due(hours,last,interval):
    if hours<last or interval<=0:raise ValueError('invalid meter')
    return {'remaining':max(0,interval-(hours-last)),'due':hours-last>=interval}
def capacity_plan(jobs,capacity):
    if capacity<=0 or any(x<0 for x in jobs):raise ValueError('invalid capacity')
    return {'load':sum(jobs),'overflow':max(0,sum(jobs)-capacity)}
def supplier_score(deliveries):
    if not deliveries:raise ValueError('empty deliveries')
    return round(100*sum(x['on_time'] and x['accepted'] for x in deliveries)/len(deliveries),2)
def document_check(required,present):
    return sorted(set(required)-set(present))
