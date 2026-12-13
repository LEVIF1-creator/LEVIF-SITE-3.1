from datetime import date
from decimal import Decimal
def textile_balance(received, reusable, recycled, rejected):
    values=[Decimal(str(x)) for x in (received,reusable,recycled,rejected)]
    if any(not x.is_finite() or x<0 for x in values):raise ValueError('invalid mass')
    total,*outputs=values
    if total<=0:raise ValueError('received mass must be positive')
    difference=total-sum(outputs)
    return {'unaccounted_kg':str(difference),'recovery_percent':str(((outputs[0]+outputs[1])/total*100).quantize(Decimal('.01'))),'balanced':difference==0}
def loan_conflicts(request,loans):
    start,end=map(date.fromisoformat,(request['start'],request['end']))
    if end<=start:raise ValueError('invalid interval')
    conflicts=[]
    for loan in loans:
        if loan['asset']!=request['asset'] or loan.get('status')=='cancelled':continue
        a,b=map(date.fromisoformat,(loan['start'],loan['end']))
        if b<=a:raise ValueError('invalid existing interval')
        if start<b and a<end:conflicts.append(loan['id'])
    return {'available':not conflicts,'conflicts':conflicts}
