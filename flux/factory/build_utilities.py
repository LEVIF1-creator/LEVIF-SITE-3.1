"""Distinct offline business utilities, with executable acceptance fixtures."""
import csv, io, json, zipfile, subprocess, sys, tempfile
from pathlib import Path
PROGRAMS = {
"FLUX-PY-STOCK-REORDER-001": ("sku,stock,minimum,target", "sku,quantity", "A,2,5,12\nB,8,5,12\n", [["A","10"]], """
for r in rows:
    stock,minimum,target=(integer(r[k]) for k in ("stock","minimum","target"))
    if target<minimum: raise ValueError("target below minimum")
    if stock<minimum: out.append([r["sku"],target-stock])
"""),
"FLUX-PY-INVOICE-DUPLICATES-001": ("supplier,invoice,amount_cents", "supplier,invoice,occurrences", "X,F1,100\nX,F1,100\nY,F1,200\n", [["X","F1","2"]], """
counts={}
for r in rows:
    integer(r["amount_cents"])
    key=(r["supplier"].strip().casefold(),r["invoice"].strip().casefold())
    if not all(key): raise ValueError("empty identifier")
    if key not in counts: counts[key]=[r["supplier"],r["invoice"],0]
    counts[key][2]+=1
out.extend(v for v in counts.values() if v[2]>1)
"""),
"FLUX-PY-CAPACITY-001": ("employee,date,minutes,capacity", "employee,date,excess_minutes", "A,2026-12-15,300,480\nA,2026-12-15,240,480\n", [["A","2026-12-15","60"]], """
from datetime import date
groups={}
for r in rows:
    date.fromisoformat(r["date"])
    key=(r["employee"],r["date"])
    minutes,capacity=integer(r["minutes"]),integer(r["capacity"])
    total,old=groups.get(key,(0,capacity))
    if old!=capacity: raise ValueError("inconsistent capacity")
    groups[key]=(total+minutes,capacity)
out.extend([*k,total-cap] for k,(total,cap) in groups.items() if total>cap)
"""),
"FLUX-PY-MARGIN-001": ("sku,price_cents,cost_cents,quantity", "sku,margin_cents", "A,150,100,3\nB,80,100,2\n", [["A","150"],["B","-40"]], """
for r in rows:
    price,cost,qty=(integer(r[k]) for k in ("price_cents","cost_cents","quantity"))
    out.append([r["sku"],(price-cost)*qty])
"""),
"FLUX-PY-DELIVERY-LATE-001": ("order,due,delivered", "order,days_late", "A,2026-12-01,2026-12-04\nB,2026-12-04,2026-12-03\n", [["A","3"]], """
from datetime import date
for r in rows:
    days=(date.fromisoformat(r["delivered"])-date.fromisoformat(r["due"])).days
    if days>0: out.append([r["order"],days])
"""),
"FLUX-PY-QUALITY-001": ("batch,inspected,defective,limit_bps", "batch,defect_bps", "A,100,5,300\nB,100,1,300\n", [["A","500"]], """
for r in rows:
    n,d,limit=(integer(r[k]) for k in ("inspected","defective","limit_bps"))
    if not n or d>n or limit>10000: raise ValueError("invalid inspection")
    if d*10000>limit*n: out.append([r["batch"],(d*10000+n-1)//n])
"""),
"FLUX-PY-EXPIRY-001": ("item,expiry,reference,warning_days", "item,days_remaining", "A,2026-12-20,2026-12-15,7\nB,2027-01-01,2026-12-15,7\n", [["A","5"]], """
from datetime import date
for r in rows:
    days=(date.fromisoformat(r["expiry"])-date.fromisoformat(r["reference"])).days
    if days<=integer(r["warning_days"]): out.append([r["item"],days])
"""),
"FLUX-PY-RECONCILE-001": ("reference,expected_cents,received_cents", "reference,difference_cents", "A,1000,900\nB,500,500\n", [["A","-100"]], """
for r in rows:
    delta=integer(r["received_cents"])-integer(r["expected_cents"])
    if delta: out.append([r["reference"],delta])
"""),
"FLUX-PY-BUDGET-001": ("category,budget_cents,actual_cents", "category,overrun_cents", "A,1000,1200\nB,500,400\n", [["A","200"]], """
for r in rows:
    delta=integer(r["actual_cents"])-integer(r["budget_cents"])
    if delta>0: out.append([r["category"],delta])
"""),
"FLUX-PY-LEADTIME-001": ("supplier,ordered,received", "supplier,average_days", "A,2026-12-01,2026-12-03\nA,2026-12-01,2026-12-05\n", [["A","3.00"]], """
from datetime import date
groups={}
for r in rows:
    days=(date.fromisoformat(r["received"])-date.fromisoformat(r["ordered"])).days
    if days<0: raise ValueError("invalid chronology")
    groups.setdefault(r["supplier"],[]).append(days)
out.extend([k,format(sum(v)/len(v),".2f")] for k,v in sorted(groups.items()))
"""),
"FLUX-PY-APPOINTMENTS-001": ("resource,start,end", "resource,first_start,second_start", "A,2026-12-15T09:00,2026-12-15T10:00\nA,2026-12-15T09:30,2026-12-15T11:00\n", [["A","2026-12-15T09:00","2026-12-15T09:30"]], """
from datetime import datetime
groups={}
for r in rows:
    a,b=map(datetime.fromisoformat,(r["start"],r["end"]))
    if a.tzinfo or b.tzinfo or b<=a: raise ValueError("invalid local interval")
    groups.setdefault(r["resource"],[]).append((a,b,r["start"]))
for k,intervals in sorted(groups.items()):
    active=[]
    for a,b,label in sorted(intervals):
        active=[(end,old) for end,old in active if end>a]
        out.extend([k,old,label] for end,old in active)
        active.append((b,label))
"""),
"FLUX-PY-ABC-STOCK-001": ("sku,annual_units,unit_cost_cents", "sku,annual_value_cents,class", "A,10,90\nB,10,10\n", [["A","900","A"],["B","100","B"]], """
items=[]
seen=set()
for r in rows:
    if r["sku"] in seen: raise ValueError("duplicate SKU")
    seen.add(r["sku"])
    items.append((r["sku"],integer(r["annual_units"])*integer(r["unit_cost_cents"])))
total=sum(v for k,v in items)
cumulative=0
for k,v in sorted(items,key=lambda x:(-x[1],x[0])):
    category="A" if cumulative*100<80*total else "B" if cumulative*100<95*total else "C"
    out.append([k,v,category])
    cumulative+=v
"""),
}
PROGRAMS.update({
"FLUX-PY-CASHFLOW-001": ("date,income_cents,expense_cents","date,balance_cents","2026-01-02,0,50\n2026-01-01,100,0\n",[["2026-01-01","100"],["2026-01-02","50"]],"from datetime import date\ngroups={}\nfor r in rows:\n    d=date.fromisoformat(r[\"date\"])\n    groups[d]=groups.get(d,0)+integer(r[\"income_cents\"])-integer(r[\"expense_cents\"])\nbalance=0\nfor d,v in sorted(groups.items()):\n    balance+=v\n    out.append([d.isoformat(),balance])"),
"FLUX-PY-SUPPLIER-SCORE-001": ("supplier,orders,on_time,accepted","supplier,on_time_bps,quality_bps","A,10,8,9\nA,10,10,9\n",[["A","9000","9000"]],"groups={}\nfor r in rows:\n    n,t,q=(integer(r[k]) for k in (\"orders\",\"on_time\",\"accepted\"))\n    if not n or max(t,q)>n: raise ValueError(\"invalid totals\")\n    a,b,c=groups.get(r[\"supplier\"],(0,0,0))\n    groups[r[\"supplier\"]]=(a+n,b+t,c+q)\nfor k,(n,t,q) in sorted(groups.items()):\n    out.append([k,t*10000//n,q*10000//n])"),
"FLUX-PY-BREAK-EVEN-001": ("product,fixed_cents,price_cents,variable_cents","product,units_required","A,1000,150,90\n",[["A","17"]],"for r in rows:\n    fixed,price,var=(integer(r[k]) for k in (\"fixed_cents\",\"price_cents\",\"variable_cents\"))\n    margin=price-var\n    if margin<=0: raise ValueError(\"nonpositive contribution\")\n    out.append([r[\"product\"],(fixed+margin-1)//margin])"),
"FLUX-PY-STOCK-COVERAGE-001": ("sku,stock,daily_units","sku,coverage_days","A,100,8\n",[["A","12.50"]],"from decimal import Decimal\nfor r in rows:\n    stock,daily=(integer(r[k]) for k in (\"stock\",\"daily_units\"))\n    if not daily: raise ValueError(\"zero daily consumption\")\n    out.append([r[\"sku\"],format(Decimal(stock)/Decimal(daily),\".2f\")])"),
"FLUX-PY-RECEIVABLE-AGING-001": ("invoice,due,reference,balance_cents","invoice,bucket,balance_cents","A,2026-01-01,2026-02-15,100\n",[["A","31-60","100"]],"from datetime import date\nfor r in rows:\n    days=(date.fromisoformat(r[\"reference\"])-date.fromisoformat(r[\"due\"])).days\n    amount=integer(r[\"balance_cents\"])\n    bucket=\"current\" if days<=0 else \"1-30\" if days<=30 else \"31-60\" if days<=60 else \"61-90\" if days<=90 else \"90+\"\n    if amount: out.append([r[\"invoice\"],bucket,amount])")
})
PROGRAMS.update({
"FLUX-PY-ORDER-FILL-001": ("order,requested,shipped","order,missing","A,10,7\n",[["A","3"]],"for r in rows:\n    a,b=(integer(r[k]) for k in (\"requested\",\"shipped\"))\n    if b>a: raise ValueError(\"excess shipment\")\n    if a>b: out.append([r[\"order\"],a-b])"),
"FLUX-PY-PROJECT-COST-001": ("project,hours,rate_cents,materials_cents","project,total_cents","A,2,100,50\nA,3,100,0\n",[["A","550"]],"groups={}\nfor r in rows:\n    h,v,m=(integer(r[k]) for k in (\"hours\",\"rate_cents\",\"materials_cents\"))\n    groups[r[\"project\"]]=groups.get(r[\"project\"],0)+h*v+m\nout.extend(sorted(groups.items()))"),
"FLUX-PY-WASTE-001": ("batch,input_units,output_units","batch,waste_units","A,100,90\n",[["A","10"]],"for r in rows:\n    a,b=(integer(r[k]) for k in (\"input_units\",\"output_units\"))\n    if b>a: raise ValueError(\"invalid yield\")\n    out.append([r[\"batch\"],a-b])"),
"FLUX-PY-MAINTENANCE-001": ("asset,last_service,current_hours,interval_hours","asset,overdue_hours","A,100,220,100\n",[["A","20"]],"for r in rows:\n    a,b,c=(integer(r[k]) for k in (\"last_service\",\"current_hours\",\"interval_hours\"))\n    if b<a or not c: raise ValueError(\"invalid service interval\")\n    if b-a>=c: out.append([r[\"asset\"],b-a-c])")
})
PROGRAMS.update({
  "FLUX-PY-REORDER-POINT-001": [
    "sku,daily_demand,lead_days,safety_stock",
    "sku,reorder_point",
    "A,12,5,20\n",
    [
      [
        "A",
        "80"
      ]
    ],
    "for r in rows:\n    d,l,s=(integer(r[k]) for k in ('daily_demand','lead_days','safety_stock'))\n    out.append([r['sku'],d*l+s])"
  ],
  "FLUX-PY-SERVICE-SLA-001": [
    "ticket,opened,closed,limit_minutes",
    "ticket,excess_minutes",
    "A,2026-01-01T09:00,2026-01-01T11:00,60\n",
    [
      [
        "A",
        "60"
      ]
    ],
    "from datetime import datetime\nfor r in rows:\n    a,b=map(datetime.fromisoformat,(r['opened'],r['closed']))\n    if a.tzinfo or b.tzinfo or b<a: raise ValueError('invalid interval')\n    excess=int((b-a).total_seconds()//60)-integer(r['limit_minutes'])\n    if excess>0: out.append([r['ticket'],excess])"
  ],
  "FLUX-PY-QUOTE-VARIANCE-001": [
    "project,quoted_cents,actual_cents",
    "project,variance_cents",
    "A,1000,1200\nB,1000,900\n",
    [
      [
        "A",
        "200"
      ],
      [
        "B",
        "-100"
      ]
    ],
    "for r in rows:\n    out.append([r['project'],integer(r['actual_cents'])-integer(r['quoted_cents'])])"
  ],
  "FLUX-PY-TRAINING-EXPIRY-001": [
    "employee,course,valid_until,reference",
    "employee,course,days_overdue",
    "A,Safety,2026-01-01,2026-01-05\n",
    [
      [
        "A",
        "Safety",
        "4"
      ]
    ],
    "from datetime import date\nfor r in rows:\n    d=(date.fromisoformat(r['reference'])-date.fromisoformat(r['valid_until'])).days\n    if d>0: out.append([r['employee'],r['course'],d])"
  ]
})
PROGRAMS.update({
  "FLUX-PY-CASH-RUNWAY-001": [
    "account,cash_cents,monthly_cost_cents",
    "account,runway_months",
    "A,120000,30000\n",
    [
      [
        "A",
        "4.00"
      ]
    ],
    "from decimal import Decimal\nfor r in rows:\n    cash,cost=(integer(r[k]) for k in ('cash_cents','monthly_cost_cents'))\n    if not cost: raise ValueError('zero monthly cost')\n    out.append([r['account'],format(Decimal(cash)/Decimal(cost),'.2f')])"
  ],
  "FLUX-PY-STOCK-COUNT-001": [
    "sku,recorded,counted,unit_cost_cents",
    "sku,quantity_variance,value_variance_cents",
    "A,10,7,200\nB,5,6,100\n",
    [
      [
        "A",
        "-3",
        "-600"
      ],
      [
        "B",
        "1",
        "100"
      ]
    ],
    "seen=set()\nfor r in rows:\n    if r['sku'] in seen: raise ValueError('duplicate SKU')\n    seen.add(r['sku'])\n    a,b,c=(integer(r[k]) for k in ('recorded','counted','unit_cost_cents'))\n    if a!=b: out.append([r['sku'],b-a,(b-a)*c])"
  ],
  "FLUX-PY-PAYMENT-ALLOCATION-001": [
    "invoice,amount_cents,payment_cents",
    "invoice,remaining_cents,overpayment_cents",
    "A,1000,600\nA,1000,500\nB,800,200\n",
    [
      [
        "A",
        "0",
        "100"
      ],
      [
        "B",
        "600",
        "0"
      ]
    ],
    "groups={}\nfor r in rows:\n    a,p=(integer(r[k]) for k in ('amount_cents','payment_cents'))\n    old,total=groups.get(r['invoice'],(a,0))\n    if old!=a: raise ValueError('inconsistent invoice amount')\n    groups[r['invoice']]=(a,total+p)\nfor k,(a,p) in sorted(groups.items()): out.append([k,max(0,a-p),max(0,p-a)])"
  ],
  "FLUX-PY-PRODUCTION-YIELD-001": [
    "line,input_units,good_units",
    "line,yield_bps,rejected_units",
    "A,100,90\nA,50,45\n",
    [
      [
        "A",
        "9000",
        "15"
      ]
    ],
    "groups={}\nfor r in rows:\n    a,b=(integer(r[k]) for k in ('input_units','good_units'))\n    if not a or b>a: raise ValueError('invalid yield')\n    x,y=groups.get(r['line'],(0,0));groups[r['line']]=(x+a,y+b)\nfor k,(a,b) in sorted(groups.items()): out.append([k,b*10000//a,a-b])"
  ]
})
PROGRAMS.update({
"FLUX-PY-BOM-REQUIREMENTS-001": ("component,units_per_product,planned_products,available","component,required,shortage","A,3,10,20\nA,2,5,20\n",[["A","40","20"]],"""
groups={}
for r in rows:
    k=r["component"]
    need=integer(r["units_per_product"])*integer(r["planned_products"])
    stock=integer(r["available"])
    n,s=groups.get(k,(0,stock))
    if s!=stock:raise ValueError("inconsistent stock")
    groups[k]=(n+need,s)
for k,(n,s) in sorted(groups.items()):out.append([k,n,max(0,n-s)])
"""),
"FLUX-PY-CUSTOMER-CONCENTRATION-001": ("customer,revenue_cents","customer,revenue_cents,share_bps","A,300\nB,100\n",[["A","300","7500"],["B","100","2500"]],"""
groups={}
for r in rows:
    k=r["customer"]
    groups[k]=groups.get(k,0)+integer(r["revenue_cents"])
total=sum(groups.values())
for k,v in sorted(groups.items()):out.append([k,v,v*10000//total if total else 0])
"""),
"FLUX-PY-SHIFT-COVERAGE-001": ("shift,required_staff,assigned_staff","shift,missing_staff","A,5,3\nB,2,3\n",[["A","2"]],"""
seen=set()
for r in rows:
    k=r["shift"]
    if k in seen:raise ValueError("duplicate shift")
    seen.add(k)
    gap=integer(r["required_staff"])-integer(r["assigned_staff"])
    if gap>0:out.append([k,gap])
"""),
"FLUX-PY-ENERGY-INTENSITY-001": ("machine,watt_hours,units","machine,watt_hours_per_unit","A,1000,4\nA,500,2\n",[["A","250"]],"""
groups={}
for r in rows:
    k=r["machine"]
    e,n=groups.get(k,(0,0))
    groups[k]=(e+integer(r["watt_hours"]),n+integer(r["units"]))
for k,(e,n) in sorted(groups.items()):
    if not n:raise ValueError("zero production")
    out.append([k,(e+n-1)//n])
"""),
})

# Curated business contracts; do not multiply by occupation or marketing title.
from titan_intelligence import compile_rule
RULE_CONTRACTS={
    "FLUX-PY-CREDIT-LIMIT-001":dict(identifier="customer",actual="exposure_cents",threshold="credit_limit_cents",operator="gt"),
    "FLUX-PY-BACKUP-AGE-001":dict(identifier="system",actual="backup_age_hours",threshold="maximum_age_hours",operator="gt"),
}
# Only unambiguous nonnegative measurement contracts are admitted.
for _sku,_contract in RULE_CONTRACTS.items():
    PROGRAMS.setdefault(_sku,compile_rule(_contract))

PROGRAMS.update({
"FLUX-PY-PURCHASE-PLAN-001": ("component,planned_units,units_per_product,stock,inbound,pack_size,unit_cost_cents","component,net_need,order_units,order_cost_cents","A,10,3,5,4,8,100\nB,2,1,5,0,1,20\n",[["A","21","24","2400"],["B","0","0","0"]],"""
seen=set()
for r in rows:
    k=r["component"]
    if k in seen:raise ValueError("duplicate component")
    seen.add(k)
    planned,usage,stock,inbound,pack,cost=(integer(r[x]) for x in ("planned_units","units_per_product","stock","inbound","pack_size","unit_cost_cents"))
    if not pack:raise ValueError("invalid pack size")
    need=max(0,planned*usage-stock-inbound)
    order=((need+pack-1)//pack)*pack
    out.append([k,need,order,order*cost])
"""),
"FLUX-PY-CASH-FORECAST-001": ("date,opening_cents,confirmed_income_cents,committed_expense_cents,reserve_cents","date,closing_cents,reserve_gap_cents","2026-12-01,1000,200,500,800\n2026-12-02,0,100,900,800\n",[["2026-12-01","700","100"],["2026-12-02","-100","900"]],"""
from datetime import date
ordered=sorted(rows,key=lambda r:date.fromisoformat(r["date"]))
balance=0
seen=set()
for i,r in enumerate(ordered):
    d=date.fromisoformat(r["date"])
    if d in seen:raise ValueError("duplicate date")
    seen.add(d)
    opening,income,expense,reserve=(integer(r[x]) for x in ("opening_cents","confirmed_income_cents","committed_expense_cents","reserve_cents"))
    if i and opening:raise ValueError("opening balance only on first date")
    balance+=opening+income-expense
    out.append([d.isoformat(),balance,max(0,reserve-balance)])
"""),
})

from titan_intelligence import compile_aggregate
# Distinct business contracts, not occupation-name permutations.
AGGREGATE_CONTRACTS={
    "FLUX-PY-FREIGHT-LOAD-001":dict(identifier="vehicle",actual="cargo_kg",threshold="capacity_kg"),
    "FLUX-PY-PROJECT-HOURS-001":dict(identifier="project",actual="worked_minutes",threshold="budget_minutes"),
    "FLUX-PY-PURCHASE-COMMITMENTS-001":dict(identifier="cost_center",actual="commitment_cents",threshold="authorization_cents"),
}
for _sku,_contract in AGGREGATE_CONTRACTS.items():
    PROGRAMS.setdefault(_sku,compile_aggregate(_contract))

# Integrated exception workflow: validate records, detect duplicate identifiers,
# missing required fields and reconcile declared totals with calculated totals.
PROGRAMS.setdefault("FLUX-PY-ORDER-INTEGRITY-001",(
    "order_id,customer,quantity,unit_cents,declared_cents",
    "order_id,issue,expected_cents,declared_cents",
    "A,Client,2,100,200\nB,,3,100,250\nA,Client,1,100,100\n",
    [["B","missing_customer","300","250"],["B","amount_mismatch","300","250"],["A","duplicate_order","100","100"]],
    """seen=set()
for r in rows:
    key=r["order_id"].strip()
    expected=integer(r["quantity"])*integer(r["unit_cents"])
    declared=integer(r["declared_cents"])
    if not key:out.append([key,"missing_order_id",expected,declared])
    elif key in seen:out.append([key,"duplicate_order",expected,declared])
    seen.add(key)
    if not r["customer"].strip():out.append([key,"missing_customer",expected,declared])
    if expected!=declared:out.append([key,"amount_mismatch",expected,declared])
"""
))

from titan_intelligence import compile_integrity
INTEGRITY_CONTRACTS={
    "FLUX-PY-RECEIPT-INTEGRITY-001":dict(identifier="receipt_id",required="supplier",quantity="received_units",unit="unit_cents",declared="receipt_cents"),
    "FLUX-PY-TIMESHEET-INTEGRITY-001":dict(identifier="entry_id",required="employee_code",quantity="worked_minutes",unit="cents_per_minute",declared="labor_cents"),
}
for _sku,_contract in INTEGRITY_CONTRACTS.items():
    PROGRAMS.setdefault(_sku,compile_integrity(_contract))

# New curated design, admitted by the innovation queue only after fixture tests.
# Allocate shared stock across requests by priority; not a market-demand claim.
ALLOCATION_CONTRACTS={
    "STOCK-PRIORITY-ALLOCATION":dict(identifier="request_id",resource="sku",available="stock",requested="requested_units",priority="priority_rank"),
}

CURATED_WORKFLOWS={
    "STOCK-MOVEMENT-LEDGER": ("sku,sequence,direction,units","sku,sequence,balance,shortage","X,3,out,8\nX,1,in,10\nX,2,out,5\nY,1,in,2\n",[["X","1","10","0"],["X","2","5","0"],["X","3","0","3"],["Y","1","2","0"]],"""
balances={}
seen=set()
events=[]
for r in rows:
    sku=r["sku"].strip()
    seq=integer(r["sequence"])
    direction=r["direction"]
    if not sku or (sku,seq) in seen or direction not in ("in","out"):raise ValueError("invalid movement")
    seen.add((sku,seq))
    events.append((sku,seq,direction,integer(r["units"])))
for sku,seq,direction,units in sorted(events):
    balance=balances.get(sku,0)
    shortage=max(0,units-balance) if direction=="out" else 0
    balance=balance+units if direction=="in" else max(0,balance-units)
    balances[sku]=balance
    out.append([sku,seq,balance,shortage])
"""),
    "MACHINE-DOWNTIME-UNION": ("machine,start_minute,end_minute","machine,downtime_minutes,merged_intervals","M,10,30\nM,20,40\nM,45,50\nN,0,10\n",[["M","35","2"],["N","10","1"]],"""
groups={}
for r in rows:
    machine=r["machine"].strip()
    a,b=integer(r["start_minute"]),integer(r["end_minute"])
    if not machine or b<=a:raise ValueError("invalid interval")
    groups.setdefault(machine,[]).append((a,b))
for machine,intervals in sorted(groups.items()):
    merged=[]
    for a,b in sorted(intervals):
        if merged and a<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    out.append([machine,sum(b-a for a,b in merged),len(merged)])
"""),
    "INVOICE-INSTALLMENT-SCHEDULE": ("invoice,total_cents,installments,first_due,interval_days","invoice,installment,due_date,amount_cents","A,100,3,2026-01-01,10\nB,50,1,2026-02-01,30\n",[["A","1","2026-01-01","34"],["A","2","2026-01-11","33"],["A","3","2026-01-21","33"],["B","1","2026-02-01","50"]],"""
from datetime import date,timedelta
seen=set()
for r in rows:
    invoice=r["invoice"].strip()
    total,n,days=(integer(r[k]) for k in ("total_cents","installments","interval_days"))
    first=date.fromisoformat(r["first_due"])
    if not invoice or invoice in seen or not 1<=n<=120 or not 1<=days<=366:raise ValueError("invalid schedule")
    seen.add(invoice)
    base,remainder=divmod(total,n)
    for i in range(n):
        out.append([invoice,i+1,(first+timedelta(days=i*days)).isoformat(),base+int(i<remainder)])
"""),
    "SUPPLIER-BID-LANDED-COST": ("request,supplier,units,unit_cents,shipping_cents,discount_cents,lead_days,max_lead_days","request,supplier,landed_cents,lead_days","R,A,10,100,200,0,3,5\nR,B,10,110,0,50,4,5\nR,C,10,50,0,0,8,5\nS,D,2,200,50,0,1,2\n",[["R","B","1050","4"],["S","D","450","1"]],"""
groups={}
seen=set()
requirements={}
for r in rows:
    request,supplier=r["request"].strip(),r["supplier"].strip()
    units,unit,shipping,discount,lead,maximum=(integer(r[k]) for k in ("units","unit_cents","shipping_cents","discount_cents","lead_days","max_lead_days"))
    gross=units*unit+shipping
    if not request or not supplier or (request,supplier) in seen or units==0 or discount>gross:raise ValueError("invalid bid")
    seen.add((request,supplier))
    if request in requirements and requirements[request]!=(units,maximum):raise ValueError("inconsistent request")
    requirements[request]=(units,maximum)
    if lead<=maximum:groups.setdefault(request,[]).append((gross-discount,lead,supplier))
for request,bids in sorted(groups.items()):
    cost,lead,supplier=min(bids)
    out.append([request,supplier,cost,lead])
"""),
    "LOT-TRACEABILITY-IMPACT": ("parent_lot,child_lot,affected_source","source_lot,affected_lot,depth","A,B,yes\nB,C,no\nA,D,yes\nD,C,no\nX,Y,no\n",[["A","A","0"],["A","B","1"],["A","D","1"],["A","C","2"]],"""
from collections import deque
edges={}
sources=set()
for r in rows:
    a,b=r["parent_lot"].strip(),r["child_lot"].strip()
    flag=r["affected_source"]
    if not a or not b or a==b or flag not in ("yes","no"):raise ValueError("invalid trace link")
    edges.setdefault(a,set()).add(b)
    if flag=="yes":sources.add(a)
for source in sorted(sources):
    queue=deque([(source,0)])
    seen={source}
    while queue:
        lot,depth=queue.popleft()
        out.append([source,lot,depth])
        for child in sorted(edges.get(lot,())):
            if child not in seen:
                seen.add(child)
                queue.append((child,depth+1))
"""),
    "PROJECT-DEPENDENCY-SCHEDULE": ("task,predecessor,duration_days","task,earliest_start,earliest_finish","C,A,4\nC,B,4\nA,,2\nB,A,3\nD,,1\n",[["A","0","2"],["B","2","5"],["C","5","9"],["D","0","1"]],"""
durations={}
deps={}
for r in rows:
    task,previous=r["task"].strip(),r["predecessor"].strip()
    duration=integer(r["duration_days"])
    if not task or task==previous or (task in durations and durations[task]!=duration):raise ValueError("invalid task")
    durations[task]=duration
    deps.setdefault(task,set())
    if previous:deps[task].add(previous)
if any(p not in durations for values in deps.values() for p in values):raise ValueError("unknown predecessor")
from collections import defaultdict
import heapq
followers=defaultdict(list)
remaining={task:len(values) for task,values in deps.items()}
for task,values in deps.items():
    for previous in values:followers[previous].append(task)
ready=[task for task,n in remaining.items() if n==0]
heapq.heapify(ready)
finish={}
starts={}
while ready:
    task=heapq.heappop(ready)
    start=max((finish[p] for p in deps[task]),default=0)
    starts[task]=start
    finish[task]=start+durations[task]
    for next_task in followers[task]:
        remaining[next_task]-=1
        if remaining[next_task]==0:heapq.heappush(ready,next_task)
if len(finish)!=len(durations):raise ValueError("dependency cycle")
for task in sorted(finish):out.append([task,starts[task],finish[task]])
"""),
}
CURATED_WORKFLOWS.update({
    "PAYMENT-RECONCILIATION": ("invoice,invoice_cents,payment_cents","invoice,paid_cents,outstanding_cents,overpaid_cents","A,100,30\nA,100,50\nB,50,60\n",[["A","80","20","0"],["B","60","0","10"]],"""
totals={}
for r in rows:
    invoice=r["invoice"].strip()
    due,paid=integer(r["invoice_cents"]),integer(r["payment_cents"])
    if not invoice or (invoice in totals and totals[invoice][0]!=due):raise ValueError("inconsistent invoice")
    totals[invoice]=(due,totals.get(invoice,(due,0))[1]+paid)
for invoice,(due,paid) in sorted(totals.items()):
    out.append([invoice,paid,max(0,due-paid),max(0,paid-due)])
"""),
    "PACKING-CARTON-ALLOCATION": ("order,line,units,carton_capacity","order,line,full_cartons,loose_units,cartons_required","A,1,13,5\nA,2,10,5\nB,1,0,4\n",[["A","1","2","3","3"],["A","2","2","0","2"],["B","1","0","0","0"]],"""
seen=set()
for r in rows:
    order,line=r["order"].strip(),r["line"].strip()
    units,capacity=integer(r["units"]),integer(r["carton_capacity"])
    if not order or not line or (order,line) in seen or capacity==0:raise ValueError("invalid packing line")
    seen.add((order,line))
    full,loose=divmod(units,capacity)
    out.append([order,line,full,loose,full+int(loose>0)])
"""),
    "FEFO-LOT-PICKING": ("sku,lot,expiry,stock,request","sku,lot,picked,remaining,unfilled_request","A,L2,2027-02-01,5,6\nA,L1,2027-01-01,4,6\nB,L3,2027-03-01,2,4\n",[["A","L1","4","0","2"],["A","L2","2","3","0"],["B","L3","2","0","2"]],"""
from datetime import date
groups={}
requests={}
seen=set()
for r in rows:
    sku,lot=r["sku"].strip(),r["lot"].strip()
    expiry=date.fromisoformat(r["expiry"])
    stock,request=integer(r["stock"]),integer(r["request"])
    if not sku or not lot or (sku,lot) in seen or (sku in requests and requests[sku]!=request):raise ValueError("invalid lot")
    seen.add((sku,lot))
    requests[sku]=request
    groups.setdefault(sku,[]).append((expiry,lot,stock))
for sku,lots in sorted(groups.items()):
    remaining=requests[sku]
    for expiry,lot,stock in sorted(lots):
        picked=min(stock,remaining)
        remaining-=picked
        out.append([sku,lot,picked,stock-picked,remaining])
"""),
    "SERVICE-APPOINTMENT-CONFLICTS": ("resource,appointment,start_minute,end_minute","resource,first_appointment,second_appointment,overlap_minutes","R,A,0,20\nR,B,10,30\nR,C,30,40\nS,D,0,10\n",[["R","A","B","10"]],"""
groups={}
seen=set()
for r in rows:
    resource,appointment=r["resource"].strip(),r["appointment"].strip()
    start,end=integer(r["start_minute"]),integer(r["end_minute"])
    if not resource or not appointment or (resource,appointment) in seen or end<=start:raise ValueError("invalid appointment")
    seen.add((resource,appointment))
    groups.setdefault(resource,[]).append((start,end,appointment))
for resource,appointments in sorted(groups.items()):
    active=[]
    for start,end,appointment in sorted(appointments):
        active=[(b,name) for b,name in active if b>start]
        for b,name in active:
            out.append([resource,name,appointment,min(b,end)-start])
        active.append((end,appointment))
"""),
})
CURATED_WORKFLOWS.update({
    "PURCHASE-THREE-WAY-MATCH": ("order,line,ordered_units,received_units,billed_units,agreed_unit_cents,billed_unit_cents", "order,line,receipt_delta,billing_delta,unit_price_delta_cents,status", "P,1,10,8,10,100,100\nP,2,5,5,5,200,210\nQ,1,3,3,3,50,50\n", [["P","1","-2","2","0","review"],["P","2","0","0","10","review"],["Q","1","0","0","0","matched"]], "seen=set()\nfor r in rows:\n    order,line=r[\"order\"].strip(),r[\"line\"].strip()\n    if not order or not line or (order,line) in seen:raise ValueError(\"invalid purchase line\")\n    seen.add((order,line))\n    ordered,received,billed,agreed,price=(integer(r[k]) for k in (\"ordered_units\",\"received_units\",\"billed_units\",\"agreed_unit_cents\",\"billed_unit_cents\"))\n    deltas=(received-ordered,billed-received,price-agreed)\n    out.append([order,line,*deltas,\"matched\" if not any(deltas) else \"review\"])"),
    "MULTILEVEL-BOM-EXPLOSION": ("product,parent,component,units_per,planned_units", "product,leaf_component,required_units", "P,P,X,2,5\nP,P,Y,1,5\nP,X,Y,3,5\nQ,Q,Z,4,2\n", [["P","Y","35"],["Q","Z","8"]], "from collections import Counter\nfrom functools import lru_cache\ngroups={}\nplans={}\nfor r in rows:\n    product,parent,component=(r[k].strip() for k in (\"product\",\"parent\",\"component\"))\n    units,planned=integer(r[\"units_per\"]),integer(r[\"planned_units\"])\n    if not product or not parent or not component or parent==component or units==0:raise ValueError(\"invalid BOM\")\n    if product in plans and plans[product]!=planned:raise ValueError(\"inconsistent plan\")\n    plans[product]=planned\n    children=groups.setdefault(product,{}).setdefault(parent,{})\n    if component in children:raise ValueError(\"duplicate BOM edge\")\n    children[component]=units\nfor product,edges in sorted(groups.items()):\n    visiting=set()\n    visited=set()\n    @lru_cache(maxsize=None)\n    def expand(node):\n        if node in visiting or len(visiting)>=100:raise ValueError(\"cyclic or excessive BOM depth\")\n        if node not in edges:return Counter({node:1})\n        visiting.add(node)\n        visited.add(node)\n        leaves=Counter()\n        for child,qty in edges[node].items():\n            for leaf,count in expand(child).items():leaves[leaf]+=qty*count\n        visiting.remove(node)\n        return leaves\n    result=expand(product)\n    if visited!=set(edges):raise ValueError(\"disconnected BOM\")\n    for leaf,count in sorted(result.items()):out.append([product,leaf,count*plans[product]])"),
    "FIFO-STOCK-ISSUE-COST": ("sku,sequence,direction,units,unit_cents", "sku,sequence,remaining_units,issued_cost_cents,shortage_units", "A,1,in,4,100\nA,2,in,3,200\nA,3,out,5,0\nA,4,out,3,0\n", [["A","1","4","0","0"],["A","2","7","0","0"],["A","3","2","600","0"],["A","4","0","400","1"]], "from collections import deque\nevents=[]\nseen=set()\nfor r in rows:\n    sku,seq,direction=r[\"sku\"].strip(),integer(r[\"sequence\"]),r[\"direction\"]\n    qty,price=integer(r[\"units\"]),integer(r[\"unit_cents\"])\n    if not sku or (sku,seq) in seen or direction not in (\"in\",\"out\") or (direction==\"out\" and price):raise ValueError(\"invalid stock event\")\n    seen.add((sku,seq))\n    events.append((sku,seq,direction,qty,price))\nlots={}\nbalances={}\nfor sku,seq,direction,qty,price in sorted(events):\n    queue=lots.setdefault(sku,deque())\n    balance=balances.get(sku,0)\n    cost=shortage=0\n    if direction==\"in\":\n        if qty:queue.append((qty,price))\n        balance+=qty\n    else:\n        remaining=qty\n        while remaining and queue:\n            available,unit=queue.popleft()\n            take=min(remaining,available)\n            cost+=take*unit\n            remaining-=take\n            balance-=take\n            if available>take:queue.appendleft((available-take,unit))\n        shortage=remaining\n    balances[sku]=balance\n    out.append([sku,seq,balance,cost,shortage])"),
    "SHIPMENT-WEIGHT-BINNING": ("destination,parcel,grams,capacity_grams", "destination,parcel,container", "A,p1,6,10\nA,p2,4,10\nA,p3,7,10\nB,p4,5,5\n", [["A","p3","1"],["A","p1","2"],["A","p2","2"],["B","p4","1"]], "groups={}\ncaps={}\nseen=set()\nfor r in rows:\n    dest,parcel=r[\"destination\"].strip(),r[\"parcel\"].strip()\n    weight,cap=integer(r[\"grams\"]),integer(r[\"capacity_grams\"])\n    if not dest or not parcel or (dest,parcel) in seen or not 0<weight<=cap:raise ValueError(\"invalid parcel\")\n    if dest in caps and caps[dest]!=cap:raise ValueError(\"inconsistent capacity\")\n    caps[dest]=cap\n    seen.add((dest,parcel))\n    groups.setdefault(dest,[]).append((weight,parcel))\nfor dest,parcels in sorted(groups.items()):\n    remaining=[]\n    for weight,parcel in sorted(parcels,key=lambda p:(-p[0],p[1])):\n        index=next((i for i,free in enumerate(remaining) if free>=weight),None)\n        if index is None:\n            index=len(remaining)\n            remaining.append(caps[dest])\n        remaining[index]-=weight\n        out.append([dest,parcel,index+1])"),
    "RECURRING-SERVICE-CALENDAR": ("asset,last_service,interval_days,horizon", "asset,scheduled_date,occurrence", "A,2026-12-01,10,2026-12-25\nB,2026-12-10,30,2026-12-20\n", [["A","2026-12-11","1"],["A","2026-12-21","2"]], "from datetime import date,timedelta\nseen=set()\nfor r in rows:\n    asset=r[\"asset\"].strip()\n    start,end=date.fromisoformat(r[\"last_service\"]),date.fromisoformat(r[\"horizon\"])\n    interval=integer(r[\"interval_days\"])\n    if not asset or asset in seen or interval==0 or end<start:raise ValueError(\"invalid service schedule\")\n    seen.add(asset)\n    count=(end-start).days//interval\n    if count>500:raise ValueError(\"schedule horizon too large\")\n    for i in range(1,count+1):out.append([asset,(start+timedelta(days=i*interval)).isoformat(),i])"),
    "CUSTOMER-REPEAT-ORDER-COHORT": ("customer,order_id,order_date,net_cents", "first_order_month,customers,repeat_customers_30d,net_cents_30d", "A,1,2026-12-01,100\nA,2,2026-12-20,50\nA,3,2027-01-05,80\nB,4,2026-12-02,200\nC,5,2026-11-30,70\nC,6,2026-12-01,30\n", [["2026-11","1","1","100"],["2026-12","2","1","350"]], "from datetime import date\ngroups={}\nseen=set()\nfor r in rows:\n    customer,order=r[\"customer\"].strip(),r[\"order_id\"].strip()\n    if not customer or not order or order in seen:raise ValueError(\"invalid order\")\n    seen.add(order)\n    groups.setdefault(customer,[]).append((date.fromisoformat(r[\"order_date\"]),integer(r[\"net_cents\"])))\ncohorts={}\nfor customer,orders in groups.items():\n    first=min(d for d,_ in orders)\n    window=[amount for d,amount in orders if (d-first).days<=30]\n    record=cohorts.setdefault(first.strftime(\"%Y-%m\"),[0,0,0])\n    record[0]+=1\n    record[1]+=int(len(window)>1)\n    record[2]+=sum(window)\nfor month,values in sorted(cohorts.items()):out.append([month,*values])"),
})
CURATED_WORKFLOWS.update({
    "REGISTER-VERSION-CHECK": ("record,source_revision,register_revision", "record,source_revision,register_revision,issue", "A,v2,v1\nB,v3,v3\nC,,v3\n", [["A","v2","v1","revision_mismatch"],["C","","v3","missing_revision"]], "seen=set()\nfor r in rows:\n    record,source,register=(r[k].strip() for k in (\"record\",\"source_revision\",\"register_revision\"))\n    if not record or record in seen:raise ValueError(\"invalid record\")\n    seen.add(record)\n    if not source or not register:out.append([record,source,register,\"missing_revision\"])\n    elif source!=register:out.append([record,source,register,\"revision_mismatch\"])"),
    "AMOUNT-TOLERANCE-RECONCILIATION": ("record,expected_cents,observed_cents,tolerance_cents", "record,delta_cents,absolute_delta_cents,issue", "A,100,110,5\nB,100,98,2\nC,200,190,3\n", [["A","10","10","outside_tolerance"],["C","-10","10","outside_tolerance"]], "seen=set()\nfor r in rows:\n    record=r[\"record\"].strip()\n    if not record or record in seen:raise ValueError(\"invalid record\")\n    seen.add(record)\n    expected,observed,tolerance=(integer(r[k]) for k in (\"expected_cents\",\"observed_cents\",\"tolerance_cents\"))\n    delta=observed-expected\n    if abs(delta)>tolerance:out.append([record,delta,abs(delta),\"outside_tolerance\"])"),
    "CONDITIONAL-TRACE-CHECK": ("record,state,required_state,trace_reference", "record,state,issue", "A,closed,closed,\nB,open,closed,\nC,closed,closed,T3\n", [["A","closed","missing_required_trace"]], "seen=set()\nfor r in rows:\n    record,state,required,trace=(r[k].strip() for k in (\"record\",\"state\",\"required_state\",\"trace_reference\"))\n    if not record or not state or not required or record in seen:raise ValueError(\"invalid record\")\n    seen.add(record)\n    if state==required and not trace:out.append([record,state,\"missing_required_trace\"])"),
    "OPEN-REVIEW-DEADLINE": ("record,due_date,reference_date,review_state", "record,due_date,days_overdue", "A,2026-12-01,2026-12-05,open\nB,2026-12-01,2026-12-05,closed\nC,2026-12-05,2026-12-05,open\n", [["A","2026-12-01","4"]], "from datetime import date\nseen=set()\nfor r in rows:\n    record,status=r[\"record\"].strip(),r[\"review_state\"].strip()\n    due,reference=date.fromisoformat(r[\"due_date\"]),date.fromisoformat(r[\"reference_date\"])\n    if not record or record in seen or status not in (\"open\",\"closed\"):raise ValueError(\"invalid review\")\n    seen.add(record)\n    if status==\"open\" and due<reference:out.append([record,due.isoformat(),(reference-due).days])"),
    "REGISTER-MEMBERSHIP-RECONCILIATION": ("register,reference", "reference,presence,source_count,target_count", "source,A\nsource,B\nsource,B\ntarget,A\ntarget,C\n", [["A","both","1","1"],["B","source_only","2","0"],["C","target_only","0","1"]], "from collections import Counter\nsources,targets=Counter(),Counter()\nfor r in rows:\n    register,reference=r[\"register\"].strip(),r[\"reference\"].strip()\n    if register not in (\"source\",\"target\") or not reference:raise ValueError(\"invalid register entry\")\n    (sources if register==\"source\" else targets)[reference]+=1\nfor reference in sorted(set(sources)|set(targets)):\n    a,b=sources[reference],targets[reference]\n    out.append([reference,\"both\" if a and b else \"source_only\" if a else \"target_only\",a,b])"),
    "DECLARED-REFERENCE-CONFLICT": ("record,attribute,declared_value", "record,attribute,distinct_values,issue", "A,scope,north\nA,scope,south\nA,scope,north\nB,scope,east\nC,scope,\n", [["A","scope","2","contradiction"],["C","scope","0","missing_value"]], "groups={}\nfor r in rows:\n    record,attribute,value=(r[k].strip() for k in (\"record\",\"attribute\",\"declared_value\"))\n    if not record or not attribute:raise ValueError(\"invalid declaration\")\n    groups.setdefault((record,attribute),set()).add(value)\nfor (record,attribute),values in sorted(groups.items()):\n    distinct=len(values-{\"\"})\n    if distinct>1:out.append([record,attribute,distinct,\"contradiction\"])\n    if \"\" in values:out.append([record,attribute,distinct,\"missing_value\"])"),
})
# Distinct profession workflows from concrete FLUX catalogue needs. No wrappers or renamed clones.
CURATED_WORKFLOWS.update({
    "ECOM-PAID-ORDER-PREPARATION": ("order_id,payment,paid_date,review_date,preparation_limit_days,ordered_units,prepared_units", "order_id,unprepared_units,days_overdue,priority", "A,confirmed,2026-12-01,2026-12-05,2,4,0\nB,confirmed,2026-12-03,2026-12-05,2,2,0\nC,confirmed,2026-12-01,2026-12-05,1,6,6\nD,pending,2026-12-01,2026-12-05,1,5,0\nE,confirmed,2026-12-01,2026-12-05,1,6,2\n", [["A","4","2","urgent_unstarted"],["E","4","3","urgent_partial"]], "if len(rows)>100000:raise ValueError(\"maximum 100000 rows\")\nfrom datetime import date\nseen=set()\nfor r in rows:\n    order=r[\"order_id\"].strip()\n    if not order or order in seen:raise ValueError(\"invalid or duplicate order\")\n    seen.add(order)\n    payment=r[\"payment\"]\n    if payment not in (\"confirmed\",\"pending\",\"refunded\",\"cancelled\"):raise ValueError(\"invalid payment status\")\n    paid,review=date.fromisoformat(r[\"paid_date\"]),date.fromisoformat(r[\"review_date\"])\n    limit,ordered,prepared=(integer(r[k]) for k in (\"preparation_limit_days\",\"ordered_units\",\"prepared_units\"))\n    if limit>365 or not ordered or prepared>ordered or paid>review:raise ValueError(\"inconsistent order\")\n    overdue=(review-paid).days-limit\n    if payment==\"confirmed\" and overdue>0 and prepared<ordered:\n        out.append([order,ordered-prepared,overdue,\"urgent_unstarted\" if prepared==0 else \"urgent_partial\"])"),
    "ECOM-BASKET-LINE-RECONCILIATION": ("order_id,line_id,units,unit_cents,shipping_cents,tax_cents,discount_cents,reported_total_cents", "order_id,line_count,items_cents,expected_total_cents,reported_total_cents,delta_cents,status", "A,1,2,100,30,40,20,350\nA,2,1,100,30,40,20,350\nB,1,3,200,0,120,100,615\nC,1,1,500,50,0,550,0\n", [["A","2","300","350","350","0","match"],["B","1","600","620","615","-5","mismatch"],["C","1","500","0","0","0","match"]], "if len(rows)>100000:raise ValueError(\"maximum 100000 rows\")\ngroups={}\nseen=set()\nfor r in rows:\n    order,line=(r[k].strip() for k in (\"order_id\",\"line_id\"))\n    if not order or not line or (order,line) in seen:raise ValueError(\"invalid or duplicate line\")\n    seen.add((order,line))\n    units,unit,shipping,tax,discount,reported=(integer(r[k]) for k in (\"units\",\"unit_cents\",\"shipping_cents\",\"tax_cents\",\"discount_cents\",\"reported_total_cents\"))\n    if not units:raise ValueError(\"zero units\")\n    terms=(shipping,tax,discount,reported)\n    subtotal,count,previous=groups.get(order,(0,0,terms))\n    if terms!=previous:raise ValueError(\"inconsistent order totals\")\n    groups[order]=(subtotal+units*unit,count+1,terms)\nfor order,(subtotal,count,terms) in sorted(groups.items()):\n    shipping,tax,discount,reported=terms\n    expected=subtotal+shipping+tax-discount\n    if expected<0:raise ValueError(\"discount above order total\")\n    delta=reported-expected\n    out.append([order,count,subtotal,expected,reported,delta,\"match\" if not delta else \"mismatch\"])"),
    "ECOM-SELLABLE-STOCK-RECONCILIATION": ("sku,warehouse,physical_units,reserved_units,allocated_units,blocked_units,displayed_units", "sku,warehouses,physical_units,unavailable_units,sellable_units,displayed_units,delta_units,status", "A,W1,10,2,1,1,13\nA,W2,9,1,2,0,13\nB,W1,3,1,1,1,2\nC,W1,5,0,0,0,2\nD,W1,0,0,0,0,0\n", [["A","2","19","7","12","13","1","oversell_risk"],["B","1","3","3","0","2","2","oversell_risk"],["C","1","5","0","5","2","-3","underlisted"],["D","1","0","0","0","0","0","match"]], "if len(rows)>100000:raise ValueError(\"maximum 100000 rows\")\ngroups={}\nseen=set()\nfor r in rows:\n    sku,warehouse=(r[k].strip() for k in (\"sku\",\"warehouse\"))\n    if not sku or not warehouse or (sku,warehouse) in seen:raise ValueError(\"invalid or duplicate warehouse stock\")\n    seen.add((sku,warehouse))\n    physical,reserved,allocated,blocked,displayed=(integer(r[k]) for k in (\"physical_units\",\"reserved_units\",\"allocated_units\",\"blocked_units\",\"displayed_units\"))\n    unavailable=reserved+allocated+blocked\n    if unavailable>physical:raise ValueError(\"unavailable stock exceeds physical stock\")\n    count,old_stock,old_unavailable,old_display=groups.get(sku,(0,0,0,displayed))\n    if old_display!=displayed:raise ValueError(\"inconsistent displayed stock\")\n    groups[sku]=(count+1,old_stock+physical,old_unavailable+unavailable,displayed)\nfor sku,(count,physical,unavailable,displayed) in sorted(groups.items()):\n    sellable=physical-unavailable\n    delta=displayed-sellable\n    out.append([sku,count,physical,unavailable,sellable,displayed,delta,\"oversell_risk\" if delta>0 else \"underlisted\" if delta<0 else \"match\"])"),
    "LOGISTICS-NET-REPLENISHMENT": ("sku,daily_usage_units,lead_days,safety_units,available_units,inbound_on_time_units,lot_multiple", "sku,lead_demand_units,target_units,projected_units,shortage_units,order_units,excess_due_to_lot_units", "A,10,3,5,11,5,10\nB,2,4,2,8,2,5\nC,0,1,6,1,0,4\nD,3,2,0,0,0,1\n", [["A","30","35","16","19","20","1"],["B","8","10","10","0","0","0"],["C","0","6","1","5","8","3"],["D","6","6","0","6","6","0"]], "if len(rows)>100000:raise ValueError(\"maximum 100000 rows\")\nseen=set()\nfor r in rows:\n    sku=r[\"sku\"].strip()\n    if not sku or sku in seen:raise ValueError(\"invalid or duplicate SKU\")\n    seen.add(sku)\n    usage,lead,safety,available,inbound,multiple=(integer(r[k]) for k in (\"daily_usage_units\",\"lead_days\",\"safety_units\",\"available_units\",\"inbound_on_time_units\",\"lot_multiple\"))\n    if not multiple or lead>3650:raise ValueError(\"invalid lot or lead time\")\n    demand=usage*lead\n    target=demand+safety\n    projected=available+inbound\n    shortage=max(0,target-projected)\n    qty=((shortage+multiple-1)//multiple)*multiple\n    out.append([sku,demand,target,projected,shortage,qty,qty-shortage])"),
})
PROFESSION_WORKFLOW_GUIDES={
    "ECOM-PAID-ORDER-PREPARATION": ("Suivi des commandes payées non préparées", "Une ligne par commande. payment = confirmed/pending/refunded/cancelled ; paid_date et review_date au format AAAA-MM-JJ ; délai en jours calendaires (0 à 365), quantités entières. Signale les commandes payées en retard de préparation, distingue absence et préparation partielle ; les commandes dans le délai, annulées, remboursées ou complètes ne sortent pas. Ne modifie pas les commandes."),
    "ECOM-BASKET-LINE-RECONCILIATION": ("Contrôle des totaux de panier et des remises", "Une ligne par article, order_id répété et line_id unique par commande. Prix en centimes entiers, mêmes montants globaux de port/taxes/remise/total sur chaque ligne de la commande. Ces valeurs sont appliquées une seule fois. delta = total source moins total recalculé. Contrôle les données saisies ; ne calcule aucun taux de TVA et n'effectue aucun paiement."),
    "ECOM-SELLABLE-STOCK-RECONCILIATION": ("Rapprochement du stock vendable multi-entrepôts", "Une ligne par référence et entrepôt. reserved, allocated et blocked doivent être des catégories disjointes (ne pas compter deux fois une réservation). displayed = quantité totale affichée sur la boutique, répétée pour chaque entrepôt d'une référence. Le système compare disponibilités réelles et affichage, n'écrit pas dans le stock ni dans la boutique."),
    "LOGISTICS-NET-REPLENISHMENT": ("Calcul de réapprovisionnement net avec délai et multiple de lot", "Une ligne par référence. Consommation moyenne entière journalière, délai en jours, stock de sécurité, disponible non réservé, arrivages confirmés avant échéance, multiple de lot strictement positif. Calcule le besoin net et arrondit au multiple, en indiquant le surplus induit. Ne lance aucune commande fournisseur."),
}
# Additional exact profession contracts; existing source hashes are unchanged.
CURATED_WORKFLOWS.update({'LOGISTICS-DOCK-OVERLAP': ('dock_id,appointment_id,start_utc,end_utc', 'dock_id,appointment_id,witness_appointment_id,overlap_seconds', 'D,A,2026-12-01T08:00:00Z,2026-12-01T10:00:00Z\nD,B,2026-12-01T09:00:00Z,2026-12-01T09:30:00Z\nD,C,2026-12-01T10:00:00Z,2026-12-01T11:00:00Z\nE,X,2026-12-01T09:00:00Z,2026-12-01T10:00:00Z\n', [['D', 'B', 'A', '1800']], 'from datetime import datetime\nseen=set()\ngroups={}\ndef ident(value):\n    value=value.strip()\n    if not value or value.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return value\ndef instant(value):\n    parsed=datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ")\n    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ")!=value:raise ValueError("UTC timestamp required")\n    return parsed\nfor r in rows:\n    dock,appointment=ident(r["dock_id"]),ident(r["appointment_id"])\n    if appointment in seen:raise ValueError("duplicate appointment")\n    seen.add(appointment)\n    start,end=instant(r["start_utc"]),instant(r["end_utc"])\n    if end<=start:raise ValueError("invalid appointment window")\n    groups.setdefault(dock,[]).append((start,end,appointment))\nfor dock,windows in sorted(groups.items()):\n    latest_end=None\n    witness=None\n    for start,end,appointment in sorted(windows):\n        if latest_end is not None and start<latest_end:\n            out.append([dock,appointment,witness,int((min(end,latest_end)-start).total_seconds())])\n        if latest_end is None or end>latest_end:\n            latest_end,witness=end,appointment'), 'LOGISTICS-OTIF-BY-CARRIER': ('shipment_id,carrier,promised_date,delivered_date,ordered_units,delivered_units,review_date', 'carrier,due_shipments,on_time_shipments,complete_shipments,otif_shipments', 'S1,A,2026-12-01,2026-12-01,5,5,2026-12-03\nS2,A,2026-12-02,2026-12-03,3,3,2026-12-03\nS3,A,2026-12-02,,3,0,2026-12-03\nS4,B,2026-12-04,,2,0,2026-12-03\nS5,B,2026-12-02,2026-12-01,4,2,2026-12-03\n', [['A', '3', '1', '2', '1'], ['B', '1', '1', '0', '0']], 'from datetime import date\nseen=set()\ngroups={}\nreview=None\ndef ident(value):\n    value=value.strip()\n    if not value or value.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return value\ndef day(value):\n    parsed=date.fromisoformat(value)\n    if parsed.isoformat()!=value:raise ValueError("ISO date required")\n    return parsed\nfor r in rows:\n    shipment,carrier=ident(r["shipment_id"]),ident(r["carrier"])\n    if shipment in seen:raise ValueError("duplicate shipment")\n    seen.add(shipment)\n    promised,reference=day(r["promised_date"]),day(r["review_date"])\n    if review is None:review=reference\n    if review!=reference:raise ValueError("inconsistent review date")\n    delivered=day(r["delivered_date"]) if r["delivered_date"] else None\n    ordered,received=integer(r["ordered_units"]),integer(r["delivered_units"])\n    if not ordered or received>ordered or (delivered is not None and delivered>review) or (delivered is None and received) or (delivered is not None and not received):raise ValueError("inconsistent shipment")\n    if promised>review:continue\n    on_time=delivered is not None and delivered<=promised\n    complete=delivered is not None and received==ordered\n    counts=groups.setdefault(carrier,[0,0,0,0])\n    for i,increment in enumerate((1,int(on_time),int(complete),int(on_time and complete))):counts[i]+=increment\nfor carrier,counts in sorted(groups.items()):out.append([carrier,*counts])'), 'ECOM-REFUND-REVIEW': ('order_id,paid_cents,refunded_cents,proposed_cents,return_required,return_confirmed', 'order_id,remaining_cents,excess_cents,status', 'A,1000,100,900,yes,yes\nB,1000,700,400,yes,no\nC,1000,0,250,no,no\nD,1000,0,100,yes,no\n', [['A', '900', '0', 'within_recorded_limit'], ['B', '300', '100', 'exceeds_limit_and_return_unconfirmed'], ['C', '1000', '0', 'within_recorded_limit'], ['D', '1000', '0', 'return_unconfirmed']], 'seen=set()\nfor r in rows:\n    order=r["order_id"].strip()\n    if not order or order in seen:raise ValueError("invalid or duplicate order")\n    seen.add(order)\n    paid,refunded,proposed=(integer(r[k]) for k in ("paid_cents","refunded_cents","proposed_cents"))\n    required,confirmed=r["return_required"],r["return_confirmed"]\n    if required not in ("yes","no") or confirmed not in ("yes","no") or not proposed:raise ValueError("invalid review inputs")\n    remaining=max(0,paid-refunded)\n    excess=max(0,refunded+proposed-paid)\n    missing=required=="yes" and confirmed=="no"\n    status=("exceeds_limit_and_return_unconfirmed" if missing else "exceeds_limit") if excess else ("return_unconfirmed" if missing else "within_recorded_limit")\n    out.append([order,remaining,excess,status])')})
PROFESSION_WORKFLOW_GUIDES.update({'LOGISTICS-DOCK-OVERLAP': ('Chevauchements des rendez-vous de quai', 'Une ligne par rendez-vous unique. Dates UTC explicites AAAA-MM-JJTHH:MM:SSZ. Pour chaque quai, identifie un rendez-vous antérieur en conflit avec le créneau courant, avec durée commune en secondes. Les extrémités jointives ne sont pas un conflit. Un témoin par créneau, pas toutes les paires. Ne modifie pas les réservations.'), 'LOGISTICS-OTIF-BY-CARRIER': ('Bilan OTIF des expéditions échues par transporteur', 'Une ligne par expédition unique, même date de revue pour le fichier, dates AAAA-MM-JJ. Date livrée vide si aucune livraison constatée. Quantités commandées positives et livrées cumulées ; utiliser la date de livraison finale constatée, pas une date estimée. Ne compte que les promesses échues à la revue. Donne dénominateur, numérateurs à temps, complet et les deux. Aucun score extrapolé ni changement de transporteur.'), 'ECOM-REFUND-REVIEW': ('Contrôle préalable des remboursements', 'Une ligne par commande, montants en centimes entiers, remboursement envisagé strictement positif, autres remboursements déjà enregistrés cumulés. return_required et return_confirmed = yes/no selon procédure saisie. Compare disponible et dépassement, signale le retour manquant si requis. Aucun remboursement effectué, aucune décision de droit ou validation automatique.')})
# Concrete receipt reconciliation and exact conversion-rate comparison.
CURATED_WORKFLOWS.update({'LOGISTICS-ASN-SCAN-RECONCILIATION': ('source,record_id,line_id,reference,unit,lot,quantity', 'line_id,reference,unit,lot,expected_units,scanned_units,delta_units,status', 'asn,A1,1,REF,EA,L1,10\nscan,S1,1,REF,EA,L1,3\nscan,S2,1,REF,EA,L1,5\nasn,A2,2,REF,EA,L2,4\nscan,S3,2,REF,EA,L3,2\n', [['1', 'REF', 'EA', 'L1', '10', '8', '-2', 'short'], ['2', 'REF', 'EA', 'L2', '4', '0', '-4', 'missing'], ['2', 'REF', 'EA', 'L3', '0', '2', '2', 'unknown']], 'seen=set()\nexpected={}\nscanned={}\nline_seen=set()\ndef ident(value):\n    value=value.strip()\n    if not value or value.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return value\nfor r in rows:\n    source=r["source"]\n    if source not in ("asn","scan"):raise ValueError("unknown source")\n    record=ident(r["record_id"])\n    if (source,record) in seen:raise ValueError("duplicate source record")\n    seen.add((source,record))\n    key=tuple(ident(r[k]) for k in ("line_id","reference","unit","lot"))\n    quantity=integer(r["quantity"])\n    if quantity==0:raise ValueError("quantity must be positive")\n    if source=="asn":\n        if key[0] in line_seen:raise ValueError("duplicate ASN line")\n        line_seen.add(key[0])\n        expected[key]=quantity\n    else:\n        scanned[key]=scanned.get(key,0)+quantity\nfor key in sorted(expected.keys()|scanned.keys()):\n    e,a=expected.get(key,0),scanned.get(key,0)\n    status="unknown" if key not in expected else "missing" if not a else "short" if a<e else "excess" if a>e else "match"\n    out.append([*key,e,a,a-e,status])'), 'ECOM-CONVERSION-DROP': ('channel,previous_visits,previous_orders,current_visits,current_orders,min_visits,tolerance_bps', 'channel,previous_visits,current_visits,drop_bps_floor,status', 'A,1000,120,1000,100,100,100\nB,1000,100,1000,90,100,100\nC,10,1,1000,20,100,0\nD,1000,50,1000,60,100,100\n', [['A', '1000', '1000', '200', 'drop_exceeds_tolerance'], ['B', '1000', '1000', '100', 'within_tolerance'], ['C', '10', '1000', '', 'insufficient_volume'], ['D', '1000', '1000', '0', 'within_tolerance']], 'seen=set()\nfor r in rows:\n    channel=r["channel"].strip()\n    if not channel or channel.startswith(("=","+","-","@")) or channel in seen:raise ValueError("invalid or duplicate channel")\n    seen.add(channel)\n    pv,po,cv,co,minimum,tolerance=(integer(r[k]) for k in ("previous_visits","previous_orders","current_visits","current_orders","min_visits","tolerance_bps"))\n    if not minimum or tolerance>10000 or po>pv or co>cv:raise ValueError("invalid conversion inputs")\n    if min(pv,cv)<minimum:\n        out.append([channel,pv,cv,"","insufficient_volume"])\n        continue\n    numerator=max(0,(po*cv-co*pv)*10000)\n    denominator=pv*cv\n    # Compare exact fractions, never a rounded display value.\n    out.append([channel,pv,cv,numerator//denominator,"drop_exceeds_tolerance" if numerator>tolerance*denominator else "within_tolerance"])')})
PROFESSION_WORKFLOW_GUIDES.update({'LOGISTICS-ASN-SCAN-RECONCILIATION': ('Rapprochement des avis d’expédition et des scans', 'Un fichier CSV consolidé pour une réception. source = asn ou scan ; record_id unique dans chaque source. Une ligne ASN unique par line_id, scans distincts cumulés. Quantités positives entières et unités non converties ; comparaison exacte des identifiants ligne, référence, unité et lot. Les scans inconnus restent séparés des écarts de référence ou de lot, aucun rapprochement approximatif. Aucun mouvement de stock effectué.'), 'ECOM-CONVERSION-DROP': ('Détection du recul de conversion par canal', 'Une ligne par canal comparable, deux périodes de mesure déjà choisies et de définition identique. previous/current_visits = visites, previous/current_orders = commandes attribuées (au plus une par visite). min_visits > 0 dans chacune des périodes, tolerance_bps = seuil de recul en points de base, de 0 à 10000. Comparaison exacte par produits croisés ; drop_bps_floor est la partie entière positive du recul observé, non le seuil de décision. Le volume minimal ne constitue pas un test de significativité statistique. Aucun changement de campagne.')})

CURATED_WORKFLOWS.update({'LOGISTICS-DORMANT-STOCK': ('position,sku,quantity,last_movement_date,review_date,inactive_days', 'position,sku,quantity,days_since_movement,status', 'P1,A,5,2026-11-01,2026-12-01,30\nP2,A,5,,2026-12-01,30\nP3,A,5,2026-11-02,2026-12-01,30\nP4,B,0,,2026-12-01,30\n', [['P1', 'A', '5', '30', 'dormant'], ['P2', 'A', '5', '', 'unknown_date']], 'from datetime import date\nseen=set()\ndef ident(value):\n    value=value.strip()\n    if not value or value.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return value\ndef day(value):\n    d=date.fromisoformat(value)\n    if d.isoformat()!=value:raise ValueError("ISO date required")\n    return d\nfor r in rows:\n    position,sku=ident(r["position"]),ident(r["sku"])\n    if (position,sku) in seen:raise ValueError("duplicate stock position")\n    seen.add((position,sku))\n    qty,days=integer(r["quantity"]),integer(r["inactive_days"])\n    review=day(r["review_date"])\n    last=day(r["last_movement_date"]) if r["last_movement_date"] else None\n    if not days or (last and last>review):raise ValueError("invalid inactivity window")\n    age=(review-last).days if last else None\n    if qty and (age is None or age>=days):out.append([position,sku,qty,"" if age is None else age,"unknown_date" if age is None else "dormant"])\n'), 'ECOM-DELIVERY-PROMISE-RISK': ('shipment_id,promised_date,estimated_date,delivered_date,review_date', 'shipment_id,days_overdue,estimated_delay_days,status', 'A,2026-12-02,2026-12-04,,2026-12-01\nB,2026-12-01,,,2026-12-03\nC,2026-12-02,2026-12-04,2026-12-02,2026-12-03\nD,2026-12-03,2026-12-03,,2026-12-01\n', [['A', '0', '2', 'estimated_late'], ['B', '2', '', 'overdue']], 'from datetime import date\nseen=set()\ndef day(value):\n    d=date.fromisoformat(value)\n    if d.isoformat()!=value:raise ValueError("ISO date required")\n    return d\nfor r in rows:\n    shipment=r["shipment_id"].strip()\n    if not shipment or shipment.startswith(("=","+","-","@")) or shipment in seen:raise ValueError("invalid or duplicate shipment")\n    seen.add(shipment)\n    promised,review=day(r["promised_date"]),day(r["review_date"])\n    estimated=day(r["estimated_date"]) if r["estimated_date"] else None\n    delivered=day(r["delivered_date"]) if r["delivered_date"] else None\n    if delivered and delivered>review:raise ValueError("delivery after review")\n    if delivered:continue\n    overdue=max(0,(review-promised).days)\n    delay=max(0,(estimated-promised).days) if estimated else None\n    if overdue or delay:\n        out.append([shipment,overdue,"" if delay is None else delay,"overdue" if overdue else "estimated_late"])\n'), 'ECOM-RETURN-REASON-RATE': ('reason,orders_observed,returned_reason,min_orders,threshold_bps', 'reason,orders_observed,returned_reason,rate_bps_floor,status', 'size,100,12,100,1000\nquality,100,10,100,1000\nother,5,2,100,1000\n', [['size', '100', '12', '1200', 'above_threshold'], ['quality', '100', '10', '1000', 'within_threshold'], ['other', '5', '2', '', 'insufficient_volume']], 'seen=set()\nfor r in rows:\n    reason=r["reason"].strip()\n    if not reason or reason.startswith(("=","+","-","@")) or reason in seen:raise ValueError("invalid or duplicate reason")\n    seen.add(reason)\n    count,returned,minimum,threshold=(integer(r[k]) for k in ("orders_observed","returned_reason","min_orders","threshold_bps"))\n    if not minimum or returned>count or threshold>10000:raise ValueError("inconsistent return rate")\n    if count<minimum:out.append([reason,count,returned,"","insufficient_volume"]);continue\n    numerator=returned*10000\n    out.append([reason,count,returned,numerator//count,"above_threshold" if numerator>threshold*count else "within_threshold"])\n'), 'ECOM-PROMOTION-MARGIN': ('offer_id,gross_cents,discount_cents,fees_cents,direct_cost_cents,min_margin_bps', 'offer_id,net_revenue_cents,contribution_cents,margin_bps_floor,status', 'A,10000,1000,1000,5000,3000\nB,10000,1000,1000,6000,3000\nC,1000,1000,100,100,2000\n', [['A', '9000', '3000', '3333', 'within_threshold'], ['B', '9000', '2000', '2222', 'below_threshold'], ['C', '0', '-200', '', 'no_net_revenue']], 'seen=set()\nfor r in rows:\n    offer=r["offer_id"].strip()\n    if not offer or offer.startswith(("=","+","-","@")) or offer in seen:raise ValueError("invalid or duplicate offer")\n    seen.add(offer)\n    gross,discount,fees,cost,threshold=(integer(r[k]) for k in ("gross_cents","discount_cents","fees_cents","direct_cost_cents","min_margin_bps"))\n    if discount>gross or threshold>10000:raise ValueError("inconsistent promotion")\n    net=gross-discount\n    contribution=net-fees-cost\n    if not net:out.append([offer,net,contribution,"","no_net_revenue"]);continue\n    numerator=contribution*10000\n    out.append([offer,net,contribution,numerator//net,"below_threshold" if numerator<threshold*net else "within_threshold"])\n')})
PROFESSION_WORKFLOW_GUIDES.update({'LOGISTICS-DORMANT-STOCK': ('Détection des stocks dormants', 'Une ligne par position et SKU, quantité entière ; date du dernier mouvement connu ou vide si inconnue, date de revue et durée d’inactivité positive. Repère les stocks positifs dont la dernière activité connue est au moins aussi ancienne que le seuil, ou sans date fiable. Ne modifie pas les stocks.'), 'ECOM-DELIVERY-PROMISE-RISK': ('Détection des promesses de livraison à risque', 'Une ligne par colis unique. Dates ISO AAAA-MM-JJ, estimation et livraison effective facultatives. Signale les colis non livrés dont la promesse est échue (jours strictement positifs) ou dont l’estimation dépasse la promesse. Aucun changement de commande ni notification.'), 'ECOM-RETURN-REASON-RATE': ('Détection des motifs de retour récurrents', 'Une ligne par motif agrégé, nombre de commandes observées et nombre de commandes retournées pour ce motif sur la même période, seuil en points de base, minimum positif. Une commande comptée au plus une fois par motif. Exactitude par produits croisés ; le volume minimal n’est pas une preuve de significativité.'), 'ECOM-PROMOTION-MARGIN': ('Contrôle de la marge de contribution après promotion', 'Une ligne par offre, montants en centimes sur une base fiscale et une quantité homogènes. Recette nette = brut moins remise ; contribution = recette nette moins frais et coût direct. Seuil de contribution sur recette nette en points de base, comparaison exacte, montant nul signalé séparément. Ne modifie ni prix ni promotion.')})

CURATED_WORKFLOWS.update({'TRANSLATION-PLACEHOLDER-PARITY': ('segment_id,source,target', 'segment_id,missing_occurrences,extra_occurrences,status', 'A,Bonjour {nom} %s,Hello {nom} %s\nB,Total %1$d %2$s %%,Total %2$s %%\nC,{x} {x},{x} {y}\n', [['A', '0', '0', 'match'], ['B', '1', '0', 'mismatch'], ['C', '1', '1', 'mismatch']], 'import re\nfrom collections import Counter\nseen=set()\npattern=re.compile(r"%%|%(?:[1-9][0-9]*\\$)?[sd]|\\{[A-Za-z_][A-Za-z0-9_]*\\}")\ndef placeholders(text):\n    return Counter(t for t in pattern.findall(text) if t!="%%")\nfor r in rows:\n    key=r["segment_id"].strip()\n    if not key or key.startswith(("=","+","-","@")) or key in seen:raise ValueError("invalid or duplicate segment")\n    seen.add(key)\n    a,b=placeholders(r["source"]),placeholders(r["target"])\n    missing,extra=sum((a-b).values()),sum((b-a).values())\n    out.append([key,missing,extra,"mismatch" if missing or extra else "match"])\n'), 'TRANSLATION-NUMBER-PARITY': ('segment_id,source,target', 'segment_id,missing_tokens,extra_tokens,status', 'A,Date 2026 et 003,Date 2026 and 003\nB,Lot 12 et 12,Lot 12\nC,Article 001,Article 1\n', [['A', '0', '0', 'match'], ['B', '1', '0', 'mismatch'], ['C', '1', '1', 'mismatch']], 'import re\nfrom collections import Counter\nseen=set()\nfor r in rows:\n    key=r["segment_id"].strip()\n    if not key or key.startswith(("=","+","-","@")) or key in seen:raise ValueError("invalid or duplicate segment")\n    seen.add(key)\n    a,b=(Counter(re.findall(r"[0-9]+",r[k])) for k in ("source","target"))\n    missing,extra=sum((a-b).values()),sum((b-a).values())\n    out.append([key,missing,extra,"mismatch" if missing or extra else "match"])\n'), 'TRANSLATION-REPETITION-CONSISTENCY': ('segment_id,locale,domain,source,target', 'segment_id,witness_segment_id,status', 'A,fr,interface,Save,Enregistrer\nB,fr,interface,Save,Sauvegarder\nC,de,interface,Save,Speichern\nD,fr,interface, Save ,Enregistrer\n', [['B', 'A', 'inconsistent_target']], 'import unicodedata\nseen=set()\ngroups={}\ndef norm(s):return " ".join(unicodedata.normalize("NFC",s).split())\nfor r in rows:\n    key=r["segment_id"].strip()\n    if not key or key.startswith(("=","+","-","@")) or key in seen:raise ValueError("invalid or duplicate segment")\n    seen.add(key)\n    locale,domain,source,target=(norm(r[k]) for k in ("locale","domain","source","target"))\n    if not all((locale,domain,source,target)):raise ValueError("missing segment context or translation")\n    group=(locale,domain,source)\n    if group not in groups:groups[group]=(key,target)\n    else:\n        witness,first=groups[group]\n        if target!=first:out.append([key,witness,"inconsistent_target"])\n'), 'RETAIL-COMPARABLE-WEEKDAY-MEDIAN': ('scope,observation_date,review_date,units,atypical,stockout', 'scope,review_date,eligible_days,median_units,status', 'A,2026-12-03,2026-12-24,6,no,no\nA,2026-12-10,2026-12-24,10,no,no\nA,2026-12-17,2026-12-24,100,yes,no\nA,2026-12-23,2026-12-24,100,no,no\nB,2026-12-17,2026-12-24,0,no,yes\n', [['A', '2026-12-24', '2', '6', 'calculated'], ['B', '2026-12-24', '0', '', 'no_comparable_day']], 'from datetime import date\nseen=set()\ngroups={}\ndef day(s):\n    d=date.fromisoformat(s)\n    if d.isoformat()!=s:raise ValueError("ISO date required")\n    return d\nfor r in rows:\n    scope=r["scope"].strip()\n    if not scope or scope.startswith(("=","+","-","@")):raise ValueError("invalid scope")\n    obs,review=day(r["observation_date"]),day(r["review_date"])\n    if (scope,obs) in seen or obs>=review:raise ValueError("duplicate observation or observation outside history")\n    seen.add((scope,obs))\n    units=integer(r["units"])\n    atypical,stockout=r["atypical"],r["stockout"]\n    if atypical not in ("yes","no") or stockout not in ("yes","no"):raise ValueError("invalid exclusion flags")\n    previous,values=groups.setdefault(scope,(review,[]))\n    if previous!=review:raise ValueError("inconsistent review date")\n    if 1<=(review-obs).days<=112 and obs.weekday()==review.weekday() and atypical==stockout=="no":values.append(units)\nfor scope,(review,values) in sorted(groups.items()):\n    values.sort()\n    out.append([scope,review.isoformat(),len(values),values[(len(values)-1)//2] if values else "","calculated" if values else "no_comparable_day"])\n')})
PROFESSION_WORKFLOW_GUIDES.update({'TRANSLATION-PLACEHOLDER-PARITY': ('Contrôle de parité des variables de traduction', 'Segments courts (200 caractères maximum par cellule) identifiés et uniques. Compare exactement les occurrences de {nom}, %s, %d et formes simples positionnées %1$s / %2$d ; %% est un littéral ignoré. Ne certifie pas les autres syntaxes ni la qualité linguistique. Retourne seulement les comptes manquants et supplémentaires.'), 'TRANSLATION-NUMBER-PARITY': ('Contrôle des occurrences numériques de traduction', 'Segments courts (200 caractères maximum par cellule). Compare les suites contiguës de chiffres ASCII et leur multiplicité, sans interpréter la locale, les séparateurs, les valeurs décimales ou unités. Les zéros initiaux sont significatifs. Ne modifie pas les textes.'), 'TRANSLATION-REPETITION-CONSISTENCY': ('Cohérence des répétitions dans un lot de traduction', 'Segments courts de même langue cible et domaine ; normalisation Unicode NFC et espaces uniquement, pas de synonymes ou de casse ignorée. Compare chaque cible au premier segment source identique de son groupe ; indique un témoin et non une correction automatique. Aucun transfert de texte.'), 'RETAIL-COMPARABLE-WEEKDAY-MEDIAN': ('Référence de vente par jour comparable sur 16 semaines', 'Une ligne par périmètre et date historique, même date de clôture par périmètre, quantités entières non négatives. Ne retient que les observations des 112 jours précédents, de même jour de semaine, sans opération atypique ou rupture déclarée. Médiane basse et nombre de jours disponibles ; aucun calcul de causalité ou prévision garantie.')})
CURATED_WORKFLOWS.update({'TRANSLATION-REVERSE-WORKDAY-SCHEDULE': ('project_id,kind,phase_order,phase_id,workdays,due_date,closed_date', 'project_id,phase_order,phase_id,start_date,end_date,workdays', 'P,phase,1,translate,2,2026-12-28,\nP,phase,2,review,1,2026-12-28,\nP,closed,,,,2026-12-28,2026-12-25\n', [['P', '1', 'translate', '2026-12-23', '2026-12-24', '2'], ['P', '2', 'review', '2026-12-28', '2026-12-28', '1']], 'from datetime import date,timedelta\nprojects={}\ndef ident(v):\n    v=v.strip()\n    if not v or v.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return v\ndef day(v):\n    d=date.fromisoformat(v)\n    if d.isoformat()!=v:raise ValueError("ISO date required")\n    return d\nfor r in rows:\n    project=ident(r["project_id"]);due=day(r["due_date"])\n    previous,phases,closed=projects.setdefault(project,(due,{},set()))\n    if previous!=due:raise ValueError("inconsistent project deadline")\n    if r["kind"]=="closed":\n        if any(r[k] for k in ("phase_order","phase_id","workdays")):raise ValueError("invalid closure row")\n        d=day(r["closed_date"])\n        if d in closed:raise ValueError("duplicate closure")\n        closed.add(d)\n    elif r["kind"]=="phase":\n        if r["closed_date"]:raise ValueError("invalid phase row")\n        order,duration=integer(r["phase_order"]),integer(r["workdays"])\n        phase=ident(r["phase_id"])\n        if not order or not 1<=duration<=365 or order in phases:raise ValueError("invalid phase sequence")\n        phases[order]=(phase,duration)\n    else:raise ValueError("invalid row kind")\nfor project,(due,phases,closed) in sorted(projects.items()):\n    if not phases or len(phases)>100 or sorted(phases)!=list(range(1,len(phases)+1)) or len({p for p,d in phases.values()})!=len(phases) or sum(d for p,d in phases.values())>3650:raise ValueError("invalid project phases")\n    def previous_workday(d):\n        while d.weekday()>=5 or d in closed:d-=timedelta(days=1)\n        return d\n    end=previous_workday(due);result=[]\n    for order,(phase,duration) in sorted(phases.items(),reverse=True):\n        start=end\n        for _ in range(duration-1):start=previous_workday(start-timedelta(days=1))\n        result.append([project,order,phase,start.isoformat(),end.isoformat(),duration])\n        if order>1:end=previous_workday(start-timedelta(days=1))\n    out.extend(reversed(result))\n'), 'RETAIL-SHELF-FACING-CAPACITY': ('shelf_id,sku,facings,unit_width_mm,available_width_mm', 'shelf_id,sku_count,required_width_mm,available_width_mm,unused_width_mm,excess_width_mm,status', 'S1,A,3,200,1000\nS1,B,2,220,1000\nS2,A,2,100,1000\n', [['S1', '2', '1040', '1000', '0', '40', 'exceeds_capacity'], ['S2', '1', '200', '1000', '800', '0', 'within_capacity']], 'seen=set();groups={}\ndef ident(v):\n    v=v.strip()\n    if not v or v.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return v\nfor r in rows:\n    shelf,sku=ident(r["shelf_id"]),ident(r["sku"])\n    if (shelf,sku) in seen:raise ValueError("duplicate shelf SKU")\n    seen.add((shelf,sku))\n    facings,width,available=(integer(r[k]) for k in ("facings","unit_width_mm","available_width_mm"))\n    if not width or not available:raise ValueError("invalid measurement")\n    capacity,count,used=groups.get(shelf,(available,0,0))\n    if capacity!=available:raise ValueError("inconsistent shelf width")\n    groups[shelf]=(capacity,count+1,used+facings*width)\nfor shelf,(capacity,count,used) in sorted(groups.items()):\n    out.append([shelf,count,used,capacity,max(0,capacity-used),max(0,used-capacity),"exceeds_capacity" if used>capacity else "within_capacity"])\n'), 'LOGISTICS-PICK-WAVE-CAPACITY': ('sector,work_date,order_id,line_count,wave_capacity_lines', 'sector,work_date,order_id,wave_number,line_count,remaining_wave_lines,status', 'S,2026-12-24,A,4,10\nS,2026-12-24,B,7,10\nS,2026-12-24,C,12,10\nS,2026-12-24,D,3,10\n', [['S', '2026-12-24', 'A', '1', '4', '6', 'assigned'], ['S', '2026-12-24', 'B', '2', '7', '3', 'assigned'], ['S', '2026-12-24', 'C', '', '12', '', 'oversized_order'], ['S', '2026-12-24', 'D', '2', '3', '0', 'assigned']], 'from datetime import date\nseen=set();groups={}\ndef ident(v):\n    v=v.strip()\n    if not v or v.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return v\nfor r in rows:\n    sector,order=ident(r["sector"]),ident(r["order_id"])\n    day=date.fromisoformat(r["work_date"])\n    if day.isoformat()!=r["work_date"]:raise ValueError("ISO date required")\n    group=(sector,day.isoformat());key=(*group,order)\n    if key in seen:raise ValueError("duplicate order in sector/date")\n    seen.add(key)\n    lines,cap=(integer(r[k]) for k in ("line_count","wave_capacity_lines"))\n    if not lines or not cap:raise ValueError("invalid picking capacity")\n    known,orders=groups.setdefault(group,(cap,[]))\n    if known!=cap:raise ValueError("inconsistent wave capacity")\n    orders.append((order,lines))\nfor group,(cap,orders) in sorted(groups.items()):\n    wave=1;left=cap\n    for order,lines in sorted(orders):\n        if lines>cap:out.append([*group,order,"",lines,"","oversized_order"]);continue\n        if lines>left:wave+=1;left=cap\n        left-=lines\n        out.append([*group,order,wave,lines,left,"assigned"])\n')})
PROFESSION_WORKFLOW_GUIDES.update({'TRANSLATION-REVERSE-WORKDAY-SCHEDULE': ('Planning inverse des phases de traduction', 'Un projet, une date butoir et des phases séquentielles numérotées 1..n avec durées entières positives (jours ouvrés). Lignes closed optionnelles par projet, dates ISO ; week-ends et fermetures explicitement saisies exclus. Si échéance non ouvrée, termine au dernier jour ouvré antérieur. Calcule dates inclusives des phases sans chevauchement ni réservation d’équipe. Pas de jours fériés implicites.'), 'RETAIL-SHELF-FACING-CAPACITY': ('Audit de capacité linéaire et facings', 'Une ligne par rayon/étagère et référence. Nombre de facings entier, largeur unitaire et capacité disponible strictement positives en millimètres ; même capacité sur toutes les lignes d’une étagère. Calcule largeur utilisée, surplus et place restante à partir des dimensions saisies. Ne déplace pas de produit.'), 'LOGISTICS-PICK-WAVE-CAPACITY': ('Planification des vagues de préparation', 'Une ligne par ordre, secteur et date, nombre de lignes strictement positif, plafond identique par secteur/date. Affectation séquentielle par identifiant d’ordre, sans fractionner ; ouvre une nouvelle vague lorsqu’un ordre ne tient pas. Ordres dépassant seuls le plafond signalés à part. Ne confirme ni envoie d’ordre de préparation.')})
CURATED_WORKFLOWS.update({'PRINT-EFFECTIVE-IMAGE-DENSITY': ('job_id,asset_id,pixels_width,pixels_height,print_width_tenth_mm,print_height_tenth_mm,target_dpi', 'job_id,asset_id,dpi_width_floor,dpi_height_floor,target_dpi,status', 'J,A,3000,2400,2540,2032,300\nJ,B,1000,2400,2540,2032,300\n', [['J', 'A', '300', '300', '300', 'within_target'], ['J', 'B', '100', '300', '300', 'below_width']], 'seen=set()\ndef ident(v):\n    v=v.strip()\n    if not v or v.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return v\nfor r in rows:\n    job,asset=ident(r["job_id"]),ident(r["asset_id"])\n    if (job,asset) in seen:raise ValueError("duplicate job asset")\n    seen.add((job,asset))\n    pw,ph,w,h,target=(integer(r[k]) for k in ("pixels_width","pixels_height","print_width_tenth_mm","print_height_tenth_mm","target_dpi"))\n    if not all((pw,ph,w,h,target)) or target>100000:raise ValueError("invalid density inputs")\n    x,y=pw*254,ph*254\n    lowx=x<target*w;lowy=y<target*h\n    status="below_both" if lowx and lowy else "below_width" if lowx else "below_height" if lowy else "within_target"\n    out.append([job,asset,x//w,y//h,target,status])\n'), 'SALES-QUOTE-LINE-VERSION-DIFF': ('side,quote_id,line_id,reference,units,unit_cents,discount_cents,currency', 'quote_id,line_id,old_net_cents,new_net_cents,delta_cents,old_currency,new_currency,change_fields,status', 'old,Q,1,A,2,100,10,EUR\nnew,Q,1,A,3,100,10,EUR\nold,Q,2,B,1,100,0,EUR\nnew,Q,3,C,1,200,0,USD\n', [['Q', '1', '190', '290', '100', 'EUR', 'EUR', 'units', 'changed'], ['Q', '2', '100', '', '-100', 'EUR', '', '', 'removed'], ['Q', '3', '', '200', '200', '', 'USD', '', 'added']], 'import re\nsides={"old":{},"new":{}}\ndef ident(v):\n    v=v.strip()\n    if not v or v.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return v\nfor r in rows:\n    side=r["side"]\n    if side not in sides:raise ValueError("invalid side")\n    key=tuple(ident(r[k]) for k in ("quote_id","line_id"));reference=ident(r["reference"])\n    if key in sides[side]:raise ValueError("duplicate line in snapshot")\n    units,unit,discount=(integer(r[k]) for k in ("units","unit_cents","discount_cents"));currency=r["currency"]\n    if not units or discount>units*unit or not re.fullmatch(r"[A-Z]{3}",currency):raise ValueError("invalid line terms")\n    sides[side][key]=(reference,units,unit,discount,currency,units*unit-discount)\nfor key in sorted(sides["old"].keys()|sides["new"].keys()):\n    a,b=sides["old"].get(key),sides["new"].get(key)\n    if a is None:out.append([*key,"",b[5],b[5],"",b[4],"","added"]);continue\n    if b is None:out.append([*key,a[5],"",-a[5],a[4],"","","removed"]);continue\n    changes=",".join(label for label,x,y in zip(("reference","units","unit_cents","discount_cents","currency"),a[:5],b[:5]) if x!=y)\n    same=a[4]==b[4]\n    out.append([*key,a[5],b[5],b[5]-a[5] if same else "",a[4],b[4],changes,"currency_mismatch" if not same else "changed" if changes else "match"])\n'), 'SERVICE-WAITLIST-SLOT-MATCH': ('slot_id,slot_minutes,request_id,requested_minutes,correspondence_validated,authorization,request_date', 'slot_id,request_id,eligible_rank,remaining_minutes,status', 'S,60,R2,30,yes,yes,2026-12-02\nS,60,R1,45,yes,yes,2026-12-01\nS,60,R3,90,yes,yes,2026-12-01\nS,60,R4,20,yes,no,2026-12-01\n', [['S', 'R1', '1', '15', 'eligible'], ['S', 'R2', '2', '30', 'eligible'], ['S', 'R3', '', '', 'duration_exceeds'], ['S', 'R4', '', '', 'authorization_missing']], 'from datetime import date\nseen=set();groups={}\ndef ident(v):\n    v=v.strip()\n    if not v or v.startswith(("=","+","-","@")):raise ValueError("unsafe identifier")\n    return v\nfor r in rows:\n    slot,request=ident(r["slot_id"]),ident(r["request_id"])\n    if (slot,request) in seen:raise ValueError("duplicate request per slot")\n    seen.add((slot,request))\n    duration,needed=(integer(r[k]) for k in ("slot_minutes","requested_minutes"))\n    valid,authorized=r["correspondence_validated"],r["authorization"]\n    day=date.fromisoformat(r["request_date"])\n    if day.isoformat()!=r["request_date"] or not 1<=duration<=1440 or not 1<=needed<=1440 or valid not in ("yes","no") or authorized not in ("yes","no"):raise ValueError("invalid scheduling inputs")\n    known,candidates=groups.setdefault(slot,(duration,[]))\n    if known!=duration:raise ValueError("inconsistent slot duration")\n    status="authorization_missing" if authorized!="yes" else "correspondence_unconfirmed" if valid!="yes" else "duration_exceeds" if needed>duration else "eligible"\n    candidates.append((day,request,needed,status))\nfor slot,(duration,candidates) in sorted(groups.items()):\n    rank=0\n    for day,request,needed,status in sorted(candidates,key=lambda x:(x[3]!="eligible",x[0],x[1])):\n        if status=="eligible":\n            rank+=1;out.append([slot,request,rank,duration-needed,status])\n        else:out.append([slot,request,"","",status])\n')})
PROFESSION_WORKFLOW_GUIDES.update({'PRINT-EFFECTIVE-IMAGE-DENSITY': ('Contrôle de densité effective d’images à imprimer', 'Une ligne par dossier et image, pixels source en largeur/hauteur, dimensions imprimées dans l’orientation déjà validée en dixièmes de millimètre, DPI minimum du dossier. Compare les densités exactes par produits croisés ; affiche les parties entières. Ne redimensionne aucune image, ne certifie pas la qualité d’impression ni le profil colorimétrique.'), 'SALES-QUOTE-LINE-VERSION-DIFF': ('Comparatif ligne à ligne des versions de devis', 'Lignes old/new identifiées par devis et ligne. Quantités positives, prix et remise totale de ligne en centimes sur une même base fiscale ; devise à trois lettres. Compare références, quantités, prix unitaires, remises et devise ; différentiel net seulement dans la même devise. Lignes ajoutées ou supprimées affichées séparément. N’envoie ni ne modifie aucun devis.'), 'SERVICE-WAITLIST-SLOT-MATCH': ('Recherche de créneau compatible avec liste d’attente', 'Une ligne par créneau et demande, durées positives en minutes, date ISO de la demande, correspondance et autorisation déclarées yes/no. Trie les candidats compatibles par ancienneté et identifiant, distingue motif d’inéligibilité. Suggère seulement des options, ne contacte ni ne réserve automatiquement.')})
from profession_next_workflows import WORKFLOWS as NEXT_WORKFLOWS, GUIDES as NEXT_GUIDES
CURATED_WORKFLOWS.update(NEXT_WORKFLOWS)
PROFESSION_WORKFLOW_GUIDES.update(NEXT_GUIDES)
CURATED_WORKFLOW_CONTRACTS={name:dict(workflow=name) for name in CURATED_WORKFLOWS}

def source(header, output, body):
    program="""import csv,sys
from pathlib import Path
def integer(s):
    n=int(s)
    if n<0: raise ValueError("negative input")
    return n
def main():
    if len(sys.argv)!=3: raise SystemExit("Usage: python app.py input.csv output.csv")
    src,dst=map(Path,sys.argv[1:])
    if src.resolve()==dst.resolve(): raise ValueError("input and output must differ")
    with src.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=HEADER: raise ValueError("invalid CSV columns")
        rows=list(reader)
    out=[]
""" .replace("HEADER",repr(header.split(","))) + "".join("    "+line+"\n" for line in body.strip().splitlines()) + """
    with dst.open("x",encoding="utf-8",newline="") as f:
        w=csv.writer(f);w.writerow(OUTPUT);w.writerows(out)
if __name__=="__main__": main()
""".replace("OUTPUT",repr(output.split(",")))
    # Only the new profession modules add these explicit bounds. Earlier source
    # bytes and archive version identities remain exactly unchanged.
    from titan_intelligence import HISTOGRAM_HEADER,HISTOGRAM_COLUMNS,SEQUENCE_HEADER,SEQUENCE_COLUMNS,TERMINOLOGY_HEADER,TERMINOLOGY_COLUMNS,CAPACITY_ASSIGNMENT_HEADER,CAPACITY_ASSIGNMENT_COLUMNS,ERROR_BUDGET_HEADER,ERROR_BUDGET_COLUMNS,RESTORE_EVIDENCE_HEADER,RESTORE_EVIDENCE_COLUMNS,TICKET_CLASSIFIER_HEADER,TICKET_CLASSIFIER_COLUMNS,PRICE_GRID_HEADER,PRICE_GRID_COLUMNS,COMPLAINT_QUEUE_HEADER,COMPLAINT_QUEUE_COLUMNS,CHANNEL_CONTRIBUTION_HEADER,CHANNEL_CONTRIBUTION_COLUMNS,RENTAL_ROTATION_HEADER,RENTAL_ROTATION_COLUMNS,RECIPE_COST_HEADER,RECIPE_COST_COLUMNS
    if (header.startswith("group_id,unit,record_id,observed,") and output in ("group_id,unit,observed_count,unobserved_count,result","group_id,unit,observed_count,unobserved_count,result_numerator,result_denominator")) or (header,output) in ((HISTOGRAM_HEADER,HISTOGRAM_COLUMNS),(SEQUENCE_HEADER,SEQUENCE_COLUMNS),(TERMINOLOGY_HEADER,TERMINOLOGY_COLUMNS),(CAPACITY_ASSIGNMENT_HEADER,CAPACITY_ASSIGNMENT_COLUMNS),(ERROR_BUDGET_HEADER,ERROR_BUDGET_COLUMNS),(RESTORE_EVIDENCE_HEADER,RESTORE_EVIDENCE_COLUMNS),(TICKET_CLASSIFIER_HEADER,TICKET_CLASSIFIER_COLUMNS),(PRICE_GRID_HEADER,PRICE_GRID_COLUMNS),(COMPLAINT_QUEUE_HEADER,COMPLAINT_QUEUE_COLUMNS),(CHANNEL_CONTRIBUTION_HEADER,CHANNEL_CONTRIBUTION_COLUMNS),(RENTAL_ROTATION_HEADER,RENTAL_ROTATION_COLUMNS),(RECIPE_COST_HEADER,RECIPE_COST_COLUMNS)) or any((header,output,body)==(CURATED_WORKFLOWS[n][0],CURATED_WORKFLOWS[n][1],CURATED_WORKFLOWS[n][4]) for n in PROFESSION_WORKFLOW_GUIDES):
        program=program.replace('    if n<0: raise ValueError("negative input")','    if not 0<=n<=10**12: raise ValueError("integer outside supported bounds")')
        program=program.replace('    with src.open(encoding="utf-8-sig",newline="") as f:', '    if src.stat().st_size>32*1024**2:raise ValueError("input exceeds 32 MiB")\n    with src.open(encoding="utf-8-sig",newline="") as f:')
        program=program.replace('        rows=list(reader)', '        rows=[]\n        for row in reader:\n            if len(rows)>=100000:raise ValueError("maximum 100000 rows")\n            if None in row or any(not isinstance(v,str) or len(v)>200 or any(ord(c)<32 for c in v) for v in row.values()):raise ValueError("invalid row or unsupported cell")\n            for k in ("order_id","line_id","sku","warehouse"):\n                if k in row and row[k].lstrip().startswith(("=","+","-","@")):raise ValueError("unsafe CSV identifier")\n            rows.append(row)')
    return program
PROFESSION_LAUNCHER="""import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def chosen(prompt,default=None):
    value=input(prompt).strip()
    if not value and default is not None:return default
    if len(value)>=2 and value[0]==value[-1]=='"':value=value[1:-1]
    if not value:raise ValueError("Chemin vide")
    return Path(value).expanduser().resolve()
def main():
    print("LEVIF FLUX | Traitement CSV local")
    try:
        src=chosen("Fichier CSV (Entree = exemple) : ",ROOT/"example.csv")
        if not src.is_file():raise ValueError("Fichier source introuvable")
        dst=chosen("Nouveau fichier CSV de resultat (chemin complet) : ")
        if src==dst or dst.exists():raise ValueError("Choisir un nouveau fichier de resultat")
        if not dst.parent.is_dir():raise ValueError("Dossier de destination introuvable")
        result=subprocess.run([sys.executable,"-I",str(ROOT/"app.py"),str(src),str(dst)],timeout=120,capture_output=True,text=True,errors="replace")
        if result.returncode:raise ValueError("Entree invalide ou traitement impossible. Consultez GUIDE-FR.txt.")
        print("Resultat enregistre :",dst)
        return 0
    except (OSError,ValueError,EOFError,subprocess.TimeoutExpired) as exc:
        print("Operation non terminee :",str(exc))
        return 1
if __name__=="__main__":raise SystemExit(main())
"""
# The generic compiler source is immutable once an archive is recorded.
# Bound customer-supplied CSV at the launcher boundary rather than silently
# changing the functional contract/source hash of a previously built utility.
GENERIC_SAFE_LAUNCHER=PROFESSION_LAUNCHER.replace(
    "import subprocess,sys","import csv,subprocess,sys,tempfile"
).replace(
    "def main():",
    """def validate_input(src):
    if not 0<src.stat().st_size<=32*1024*1024:raise ValueError("CSV vide ou supérieur à 32 Mio")
    with src.open(encoding="utf-8-sig",newline="") as stream:
        reader=csv.reader(stream,strict=True)
        header=next(reader,None)
        if header!=EXPECTED_COLUMNS:raise ValueError("Colonnes CSV non conformes")
        for i,row in enumerate(reader):
            if i>=100000:raise ValueError("Maximum 100 000 lignes")
            if len(row)!=len(header) or any(len(v)>200 or any(ord(c)<32 or ord(c)==127 for c in v) for v in row):
                raise ValueError("Ligne ou cellule hors limites")
            # Generic outputs may reproduce identifiers/free text in a CSV.
            # Fail closed on spreadsheet formula prefixes (including '+').
            # No negative numeric input is required by these closed contracts.
            if any(v.lstrip().startswith(("=","+","-","@")) for v in row):
                raise ValueError("Préfixe de formule non autorisé")
def main():"""
).replace(
    'result=subprocess.run([sys.executable,"-I",str(ROOT/"app.py"),str(src),str(dst)],timeout=120,capture_output=True,text=True,errors="replace")',
    """with tempfile.TemporaryDirectory() as work:
            snapshot=Path(work)/"input.csv"
            with src.open("rb") as f:data=f.read(32*1024*1024+1)
            if not 0<len(data)<=32*1024*1024:raise ValueError("CSV vide ou supérieur à 32 Mio")
            snapshot.write_bytes(data)
            del data
            validate_input(snapshot)
            result=subprocess.run([sys.executable,"-I",str(ROOT/"app.py"),str(snapshot),str(dst)],timeout=120,capture_output=True,text=True,errors="replace")"""
).replace("except (OSError,ValueError,EOFError,subprocess.TimeoutExpired)","except (OSError,ValueError,csv.Error,EOFError,subprocess.TimeoutExpired)")

def build_one(output,sku,spec,enhanced_launcher=False,generic_safety=False):
    header,columns,fixture,expected,body=spec
    code=source(header,columns,body)
    example=header+"\n"+fixture
    with tempfile.TemporaryDirectory() as d:
        p=Path(d); (p/"app.py").write_text(code,encoding="utf8")
        (p/"input.csv").write_text(example,encoding="utf8")
        cmd=[sys.executable,str(p/"app.py"),str(p/"input.csv"),str(p/"out.csv")]
        subprocess.run(cmd,check=True,timeout=20,capture_output=True)
        with (p/"out.csv").open(newline="",encoding="utf8") as f:
            assert list(csv.reader(f))==[columns.split(",")]+expected
        assert subprocess.run(cmd,timeout=20,capture_output=True).returncode!=0
        (p/"input.csv").write_text("invalid\n1\n",encoding="utf8")
        assert subprocess.run(cmd[:-1]+[str(p/"bad.csv")],timeout=20,capture_output=True).returncode!=0
        assert not (p/"bad.csv").exists()
        # Empty datasets must produce a valid header-only result.
        (p/"input.csv").write_text(header+"\n",encoding="utf8")
        subprocess.run(cmd[:-1]+[str(p/"empty.csv")],check=True,timeout=20,capture_output=True)
        with (p/"empty.csv").open(newline="",encoding="utf8") as f:
            assert list(csv.reader(f))==[columns.split(",")]
        # Reject attempts to overwrite the input itself.
        assert subprocess.run(cmd[:-1]+[str(p/"input.csv")],timeout=20,capture_output=True).returncode!=0
        assert (p/"input.csv").read_text(encoding="utf8")==header+"\n"
        # Verify UTF-8 BOM compatibility and reproducible fixture results.
        (p/"input.csv").write_text(example,encoding="utf-8-sig")
        subprocess.run(cmd[:-1]+[str(p/"bom.csv")],check=True,timeout=20,capture_output=True)
        with (p/"bom.csv").open(newline="",encoding="utf8") as f:
            assert list(csv.reader(f))==[columns.split(",")]+expected

    guide=next((PROFESSION_WORKFLOW_GUIDES[name] for name in PROFESSION_WORKFLOW_GUIDES if CURATED_WORKFLOWS[name]==spec),None)
    from titan_intelligence import HISTOGRAM_HEADER,HISTOGRAM_COLUMNS,HISTOGRAM_GUIDE,SEQUENCE_HEADER,SEQUENCE_COLUMNS,SEQUENCE_GUIDE,TERMINOLOGY_HEADER,TERMINOLOGY_COLUMNS,TERMINOLOGY_GUIDE,CAPACITY_ASSIGNMENT_HEADER,CAPACITY_ASSIGNMENT_COLUMNS,CAPACITY_ASSIGNMENT_GUIDE,ERROR_BUDGET_HEADER,ERROR_BUDGET_COLUMNS,ERROR_BUDGET_GUIDE,RESTORE_EVIDENCE_HEADER,RESTORE_EVIDENCE_COLUMNS,RESTORE_EVIDENCE_GUIDE,TICKET_CLASSIFIER_HEADER,TICKET_CLASSIFIER_COLUMNS,TICKET_CLASSIFIER_GUIDE,PRICE_GRID_HEADER,PRICE_GRID_COLUMNS,PRICE_GRID_GUIDE,COMPLAINT_QUEUE_HEADER,COMPLAINT_QUEUE_COLUMNS,COMPLAINT_QUEUE_GUIDE,CHANNEL_CONTRIBUTION_HEADER,CHANNEL_CONTRIBUTION_COLUMNS,CHANNEL_CONTRIBUTION_GUIDE,RENTAL_ROTATION_HEADER,RENTAL_ROTATION_COLUMNS,RENTAL_ROTATION_GUIDE,RECIPE_COST_HEADER,RECIPE_COST_COLUMNS,RECIPE_COST_GUIDE
    if (header,columns)==(HISTOGRAM_HEADER,HISTOGRAM_COLUMNS):guide=HISTOGRAM_GUIDE
    if (header,columns)==(SEQUENCE_HEADER,SEQUENCE_COLUMNS):guide=SEQUENCE_GUIDE
    if (header,columns)==(TERMINOLOGY_HEADER,TERMINOLOGY_COLUMNS):guide=TERMINOLOGY_GUIDE
    if (header,columns)==(CAPACITY_ASSIGNMENT_HEADER,CAPACITY_ASSIGNMENT_COLUMNS):guide=CAPACITY_ASSIGNMENT_GUIDE
    if (header,columns)==(ERROR_BUDGET_HEADER,ERROR_BUDGET_COLUMNS):guide=ERROR_BUDGET_GUIDE
    if (header,columns)==(RESTORE_EVIDENCE_HEADER,RESTORE_EVIDENCE_COLUMNS):guide=RESTORE_EVIDENCE_GUIDE
    if (header,columns)==(TICKET_CLASSIFIER_HEADER,TICKET_CLASSIFIER_COLUMNS):guide=TICKET_CLASSIFIER_GUIDE
    if (header,columns)==(PRICE_GRID_HEADER,PRICE_GRID_COLUMNS):guide=PRICE_GRID_GUIDE
    if (header,columns)==(COMPLAINT_QUEUE_HEADER,COMPLAINT_QUEUE_COLUMNS):guide=COMPLAINT_QUEUE_GUIDE
    if (header,columns)==(CHANNEL_CONTRIBUTION_HEADER,CHANNEL_CONTRIBUTION_COLUMNS):guide=CHANNEL_CONTRIBUTION_GUIDE
    if (header,columns)==(RENTAL_ROTATION_HEADER,RENTAL_ROTATION_COLUMNS):guide=RENTAL_ROTATION_GUIDE
    if (header,columns)==(RECIPE_COST_HEADER,RECIPE_COST_COLUMNS):guide=RECIPE_COST_GUIDE
    if header.startswith("group_id,unit,record_id,observed,") and columns=="group_id,unit,observed_count,unobserved_count,result":
        guide=("Agrégation composée locale de données tracées", "Fournir group_id (groupe), unit (unité déclarée), record_id unique, observed yes/non (yes ou no dans le CSV), et les rôles numériques a à d demandés par l'en-tête. Les calculs gardent chaque unité distincte, incluent uniquement les lignes explicitement observées pour les contrats de traçabilité, affichent séparément les nombres observés/non observés. Résultat vide si aucune observation. Valeurs entières non négatives jusqu'à un milliard; aucune conversion ni valeur inventée. L'exemple permet de vérifier le calcul avant import; les champs numériques sont des rôles de calcul, pas des données réelles imposées.")
    if header=="group_id,unit,record_id,observed,a" and columns=="group_id,unit,observed_count,unobserved_count,result_numerator,result_denominator":
        from titan_typed_ratio import GUIDE
        guide=GUIDE
    generic=guide is None and enhanced_launcher and sku.startswith("FLUX-PY-INNOV-")
    if generic:
        # New approved generic contracts receive a real input/output launcher.
        # Do not invent business semantics for generic compiler field names.
        guide=("Traitement local CSV","Utilisez les colonnes exactes et les données de votre dossier. Le programme calcule un rapport local selon son contrat ; les noms génériques doivent être associés aux champs métier appropriés. Il ne modifie aucun fichier d’origine ni service externe.")
    with zipfile.ZipFile(output/(sku+".zip"),"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("app.py",code)
        z.writestr("example.csv",example)
        z.writestr("README.txt",sku+" — LEVIF FLUX\nPython 3.12, standard library only.\nRun: python app.py example.csv result.csv\nCSV columns: "+header+"\nOutput: "+columns+"\nUse a new output filename. Fixture-tested candidate; business validation pending.")
        if guide:
            title,detail=guide
            if generic and generic_safety:
                z.writestr("GUIDE-FR.txt",title+" — LEVIF FLUX\n\n"+detail+"\n\nInstallation : Python 3.12, aucun paquet externe. Double-cliquez START.bat, choisissez votre CSV puis un nouveau fichier résultat.\nColonnes d’entrée : "+header+"\nColonnes de sortie : "+columns+"\nLe lanceur vérifie une copie temporaire locale, les colonnes, 32 Mio, 100 000 lignes, 200 caractères par cellule et refuse les caractères de contrôle et les préfixes de formule de tableur dans les données. Le moteur peut imposer des limites métier plus strictes. Respectez le format des nombres et identifiants de votre contrat. Pour ces contrôles d’entrée, utilisez le lanceur ; app.py est le moteur sous-jacent.\nExemple fictif, validation métier et licence commerciale encore requises.\n")
            else:z.writestr("GUIDE-FR.txt",title+" — LEVIF FLUX\n\n"+detail+"\n\nInstallation : Python 3.12, aucun paquet externe.\nLancement Windows : double-cliquez START.bat, choisissez votre CSV puis le fichier résultat. En ligne de commande : python app.py example.csv resultat.csv\nColonnes d’entrée : "+header+"\nColonnes de sortie : "+columns+"\nUtilisez une copie CSV et un nouveau fichier de résultat.\nMaximum 100 000 lignes et 32 Mio par traitement ; cellules jusqu’à 200 caractères, identifiants sans préfixes de formule de tableur, valeurs entières jusqu’à 10^12.\nExemple fictif, validation métier et licence commerciale encore requises.\n")
        if guide:
            z.writestr("launcher.py",GENERIC_SAFE_LAUNCHER.replace("EXPECTED_COLUMNS",repr(header.split(","))) if generic and generic_safety else PROFESSION_LAUNCHER)
            z.writestr("START.bat",'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 launcher.py\r\npause\r\n')
        else:
            z.writestr("START.bat",'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 app.py example.csv result.csv\r\npause\r\n')
    return {"sku":sku,"tests":6,"status":"fixture_candidate"}
def build(output,include_legacy_editions=True):
    import concurrent.futures, os
    output.mkdir(parents=True,exist_ok=True)
    workers=min(4,max(1,(os.cpu_count() or 2)//2))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        reports=list(pool.map(lambda item:build_one(output,*item),PROGRAMS.items()))
    if not include_legacy_editions:return reports
    import ast
    desktop="import tkinter as tk\nfrom tkinter import filedialog, messagebox\nimport subprocess, sys\nfrom pathlib import Path\ndef run():\n    src=filedialog.askopenfilename(filetypes=[(\"CSV\",\"*.csv\")])\n    if not src:return\n    dst=filedialog.asksaveasfilename(defaultextension=\".csv\")\n    if not dst:return\n    try:\n        p=subprocess.run([sys.executable,str(Path(__file__).with_name(\"app.py\")),src,dst],capture_output=True,text=True,timeout=120)\n        if p.returncode:raise ValueError(p.stderr[-1000:])\n        messagebox.showinfo(\"LEVIF FLUX\",\"Résultat enregistré : \"+dst)\n    except Exception as e:messagebox.showerror(\"LEVIF FLUX\",str(e))\nroot=tk.Tk()\nroot.title(\"LEVIF FLUX — Assistant métier\")\nroot.geometry(\"600x240\")\ntk.Label(root,text=\"LEVIF | FLUX\",font=(\"Segoe UI\",24,\"bold\")).pack(pady=20)\ntk.Label(root,text=\"Traitement local de vos données CSV\").pack()\ntk.Button(root,text=\"Choisir et traiter un fichier\",command=run).pack(pady=20)\nroot.mainloop()\n"
    ast.parse(desktop)
    for sku in PROGRAMS:
        edition=sku+"-DESKTOP-V1"
        with zipfile.ZipFile(output/(sku+".zip")) as src, zipfile.ZipFile(output/(edition+".zip"),"w",zipfile.ZIP_DEFLATED) as dst:
            for name in src.namelist():
                if name not in ("START.bat","README.txt"): dst.writestr(name,src.read(name))
            dst.writestr("desktop.py",desktop)
            dst.writestr("START.bat","@echo off\r\ncd /d \"%~dp0\"\r\npy -3.12 desktop.py\r\npause\r\n")
            dst.writestr("README.txt",src.read("README.txt").decode("utf8")+"\nDesktop edition: requires Tkinter. GUI validation pending.")
        reports.append({"sku":edition,"inherited_cli_tests":6,"gui_syntax_checked":True,"status":"desktop_candidate_gui_review_required"})
    # Curated complementary workflows, generated automatically from available engines.
    groups={"FINANCE":["CASHFLOW","BUDGET","RECONCILE","RECEIVABLE-AGING","BREAK-EVEN","MARGIN"],"STOCK":["STOCK-REORDER","STOCK-COVERAGE","ABC-STOCK","EXPIRY","ORDER-FILL"],"OPERATIONS":["CAPACITY","PROJECT-COST","MAINTENANCE","WASTE","QUALITY"],"SUPPLIERS":["SUPPLIER-SCORE","LEADTIME","DELIVERY-LATE","INVOICE-DUPLICATES"]}
    import itertools
    for group,keys in groups.items():
        available=[k for k in keys if "FLUX-PY-"+k+"-001" in PROGRAMS]
        for count in range(2,min(4,len(available))+1):
            for combo in itertools.combinations(available,count):
                sku="FLUX-SUITE-"+group+"-"+"-".join(combo)
                with zipfile.ZipFile(output/(sku+".zip"),"w",zipfile.ZIP_DEFLATED) as z:
                    for key in combo:
                        with zipfile.ZipFile(output/("FLUX-PY-"+key+"-001.zip")) as src:
                            for name in src.namelist(): z.writestr(key+"/"+name,src.read(name))
                    z.writestr("README.txt","LEVIF FLUX — "+group+"\\nComplementary offline tools: "+", ".join(combo)+"\\nEach tool has its own input schema, example and launcher. Suite integration review pending.")
                reports.append({"sku":sku,"components":list(combo),"status":"component_tested_bundle_candidate"})
    # Integrated workstations: one launcher, curated tools, no network or private data.
    import ast
    for group,keys in groups.items():
        available=[k for k in keys if "FLUX-PY-"+k+"-001" in PROGRAMS]
        sku="FLUX-WORKSTATION-"+group+"-V1"
        manifest={k:{"input":PROGRAMS["FLUX-PY-"+k+"-001"][0],"output":PROGRAMS["FLUX-PY-"+k+"-001"][1]} for k in available}
        launcher='''import json,sys,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TOOLS=json.loads((ROOT/"tools.json").read_text(encoding="utf8"))
def main():
    if len(sys.argv)==2 and sys.argv[1]=="--list":
        print(json.dumps(TOOLS));return
    if len(sys.argv)!=4 or sys.argv[1] not in TOOLS:
        raise SystemExit("Usage: workstation.py TOOL input.csv output.csv; --list lists tools")
    tool,src,dst=sys.argv[1:]
    raise SystemExit(subprocess.run([sys.executable,str(ROOT/tool/"app.py"),src,dst],timeout=120).returncode)
if __name__=="__main__":main()
'''
        ast.parse(launcher)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"workstation.py").write_text(launcher,encoding="utf8")
            (root/"tools.json").write_text(json.dumps(manifest),encoding="utf8")
            for key in available:
                spec=PROGRAMS["FLUX-PY-"+key+"-001"]
                folder=root/key;folder.mkdir()
                (folder/"app.py").write_text(source(spec[0],spec[1],spec[4]),encoding="utf8")
                (folder/"example.csv").write_text(spec[0]+"\n"+spec[2],encoding="utf8")
                subprocess.run([sys.executable,str(root/"workstation.py"),key,str(folder/"example.csv"),str(folder/"result.csv")],check=True,timeout=30,capture_output=True)
                with (folder/"result.csv").open(encoding="utf8",newline="") as f:
                    if list(csv.reader(f))!=[spec[1].split(",")]+spec[3]: raise ValueError("workstation acceptance mismatch")
                (folder/"result.csv").unlink()
            listed=subprocess.check_output([sys.executable,str(root/"workstation.py"),"--list"],timeout=20)
            if json.loads(listed)!=manifest: raise ValueError("workstation registry mismatch")
            with zipfile.ZipFile(output/(sku+".zip"),"w",zipfile.ZIP_DEFLATED) as z:
                for p in sorted(root.rglob("*")):
                    if p.is_file(): z.write(p,p.relative_to(root).as_posix())
                z.writestr("README.txt","LEVIF FLUX — "+group+" workstation\nPython 3.12. Offline. List tools: py -3.12 workstation.py --list\nRun: py -3.12 workstation.py TOOL input.csv output.csv\nEach tool includes synthetic sample data. Business review pending.")
                z.writestr("START.bat",'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 workstation.py --list\r\npause\r\n')
        reports.append({"sku":sku,"tools":len(available),"integration_checks":len(available)+1,"status":"workstation_fixture_candidate"})
    return reports
