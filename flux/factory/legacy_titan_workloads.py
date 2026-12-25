from datetime import date,timedelta
from pathlib import Path
def cases(name):
    rows=[];expected=[]
    if name=='STOCK-MOVEMENT-LEDGER':
        for i in range(1000):
            k=f'S{i:04}'; n=10+i%13
            rows.extend([[k,4,'out',n],[k,2,'out',n+4],[k,3,'in',7],[k,1,'in',n],[k,5,'in',2]])
            expected.extend([[k,1,n,0],[k,2,0,4],[k,3,7,0],[k,4,0,n-7],[k,5,2,0]])
    elif name=='MACHINE-DOWNTIME-UNION':
        for i in range(1000):
            k=f'M{i:04}'; v=i%53
            intervals=[(v+0,v+9),(v+3,v+18),(v+18,v+20),(v+25,v+32),(v+26,v+30)]
            rows.extend([[k,a,b] for a,b in reversed(intervals)])
            occupied={x for a,b in intervals for x in range(a,b)}
            expected.append([k,len(occupied),sum(x-1 not in occupied for x in occupied)])
    elif name=='INVOICE-INSTALLMENT-SCHEDULE':
        for i in range(5000):
            k=f'I{i:04}'; n=1+i%12; total=1000+i; start=date(2026,1,1)+timedelta(days=i%350); interval=1+i%31
            rows.append([k,total,n,start.isoformat(),interval]); prior=0
            # Independent distribute one cent to each installment cyclically.
            cents=[0]*n
            for j in range(total):cents[j%n]+=1
            for j,c in enumerate(cents):expected.append([k,j+1,(start+timedelta(days=j*interval)).isoformat(),c])
    elif name=='SUPPLIER-BID-LANDED-COST':
        for i in range(1000):
            k=f'R{i:04}'; units=2+i%19; cap=5
            bids=[('A',units,100,100,0,3,cap),('B',units,105,0,10,3,cap),('C',units,1,0,0,6,cap),('D',units,100,100,0,2,cap),('E',units,100,100,0,2,cap)]
            rows.extend([[k,*v] for v in reversed(bids)])
            eligible=[(u*p+s-d,l,n) for n,u,p,s,d,l,m in bids if l<=m]
            # Lexicographic min implemented by sorting full vendor matrix.
            amount,lead,vendor=sorted(eligible)[0];expected.append([k,vendor,amount,lead])
    elif name=='PURCHASE-THREE-WAY-MATCH':
        for i in range(5000):
            key=f'P{i//5:04}'; line=str(i%5+1); qty=7+i%22; received=qty+(i%3-1); billed=received+(i%5==0); price=230+i%47; billed_price=price+(i%4==0)*10
            rows.append([key,line,qty,received,billed,price,billed_price]);expected.append([key,line,received-qty,billed-received,billed_price-price,'matched' if (qty,received,price)==(received,billed,billed_price) else 'review'])
    elif name=='PACKING-CARTON-ALLOCATION':
        for i in range(5000):
            key=f'P{i//5:04}'; line=str(i%5+1); total=i%151; cap=1+i%20
            rows.append([key,line,total,cap]);full=len(list(range(cap,total+1,cap))); loose=total-full*cap
            expected.append([key,line,full,loose,full+(loose!=0)])
    elif name=='LOT-TRACEABILITY-IMPACT':
        for i in range(1000):
            k=f'L{i:04}'; A,B,C,D,E=[k+x for x in 'ABCDE']
            rows.extend([[D,C,'no'],[A,D,'yes'],[C,E,'no'],[B,C,'no'],[A,B,'yes']])
            expected.extend([[A,A,0],[A,B,1],[A,D,1],[A,C,2],[A,E,3]])
    elif name=='PROJECT-DEPENDENCY-SCHEDULE':
        for i in range(1000):
            k=f'T{i:04}'; A,B,C,D=[k+x for x in 'ABCD']; a=i%4+1;b=i%7+1;c=i%8+1;d=i%3+1
            rows.extend([[D,C,d],[C,B,c],[C,A,c],[B,A,b],[A,'',a]])
            expected.extend([[A,0,a],[B,a,a+b],[C,a+b,a+b+c],[D,a+b+c,a+b+c+d]])
    elif name=='FEFO-LOT-PICKING':
        for i in range(1000):
            k=f'F{i:04}'; stock=2+i%8; request=stock*2+1+i%3
            # Equal dates test lot-name tie; early lot first then late lots.
            lots=[('D','2027-03-01',stock),('B','2027-01-01',stock),('A','2027-01-01',stock),('C','2027-02-01',stock),('E','2027-04-01',0)]
            rows.extend([[k,lot,day,n,request] for lot,day,n in lots])
            # Enumerate and consume individual pieces, not the production min algorithm.
            ordered=sorted(lots,key=lambda x:(x[1],x[0])); units=[lot for lot,_,n in ordered for j in range(n)];selected=units[:request];total=0
            for lot,day,n in ordered:
                count=selected.count(lot);total+=count;expected.append([k,lot,count,n-count,request-total])
    elif name=='PAYMENT-RECONCILIATION':
        for i in range(1000):
            k=f'I{i:04}';due=1000+i%100;paid=[100,200,300,400, i%201]
            rows.extend([[k,due,n] for n in reversed(paid)])
            total=sum(paid);expected.append([k,total,max(0,due-total),max(0,total-due)])
    elif name=='FIFO-STOCK-ISSUE-COST':
        for i in range(1000):
            k=f'F{i:04}'; prices=[100+i%31,200+i%17];n=3+i%5;m=5+i%3
            events=[(1,'in',n,prices[0]),(2,'in',m,prices[1]),(3,'out',n+1,0),(4,'out',m,0),(5,'in',2,prices[0])]
            rows.extend([[k,*e] for e in reversed(events)]);units=[]
            for seq,d,q,price in events:
                if d=='in':units.extend([price]*q);cost=short=0
                else:cost=sum(units[:q]);short=max(0,q-len(units));units=units[q:]
                expected.append([k,seq,len(units),cost,short])
    elif name=='RECURRING-SERVICE-CALENDAR':
        for i in range(5000):
            k=f'A{i:04}';start=date(2026,1,1)+timedelta(days=i%200);interval=1+i%30;horizon=start+timedelta(days=i%75)
            rows.append([k,start.isoformat(),interval,horizon.isoformat()]);n=0
            for day in range(1,(horizon-start).days+1):
                if day%interval==0:n+=1;expected.append([k,(start+timedelta(days=day)).isoformat(),n])
    elif name=='CONDITIONAL-TRACE-CHECK':
        for i in range(5000):
            k=f'R{i:04}';state='closed' if i%2==0 else 'open';trace='T'+k if i%5==0 else '';rows.append([k,state,'closed',trace]);
            if i%2==0 and i%5!=0:expected.append([k,'closed','missing_required_trace'])
    elif name=='OPEN-REVIEW-DEADLINE':
        for i in range(5000):
            k=f'R{i:04}';ref=date(2026,12,24);delta=i%17-8;due=ref-timedelta(days=delta);status='open' if i%3 else 'closed';rows.append([k,due.isoformat(),ref.isoformat(),status]);
            if i%3 and delta>0:expected.append([k,due.isoformat(),delta])
    elif name=='REGISTER-MEMBERSHIP-RECONCILIATION':
        for i in range(1000):
            k=f'R{i:04}';a,b,c=[k+x for x in 'ABC'];rows.extend([['target',c],['source',a],['source',b],['source',b],['target',a]]);expected.extend([[a,'both',1,1],[b,'source_only',2,0],[c,'target_only',0,1]])
    elif name=='AMOUNT-TOLERANCE-RECONCILIATION':
        for i in range(5000):
            k=f'R{i:04}';a=1000+i;delta=i%21-10;tol=i%5;rows.append([k,a,a+delta,tol]);
            if not a-tol<=a+delta<=a+tol:expected.append([k,delta,abs(delta),'outside_tolerance'])
    elif name=='REGISTER-VERSION-CHECK':
        for i in range(5000):
            k=f'R{i:04}';a,b=[('v1','v1'),('v2','v1'),('','v3'),('v4','')][i%4];rows.append([k,a,b]);
            if i%4:expected.append([k,a,b,'revision_mismatch' if i%4==1 else 'missing_revision'])
    elif name=='CUSTOMER-REPEAT-ORDER-COHORT':
        for i in range(1000):
            k=f'C{i:04}';month=1+i%6;first=date(2026,month,1);deltas=[0,5,30,31,45] if i%2==0 else [0,31,35,40,45]
            rows.extend([[k,k+str(j),(first+timedelta(days=day)).isoformat(),100+j] for j,day in reversed(list(enumerate(deltas)))])
        for m in range(1,7):
            ids=[i for i in range(1000) if 1+i%6==m];repeats=sum(i%2==0 for i in ids);expected.append([f'2026-{m:02}',len(ids),repeats,303*repeats+100*(len(ids)-repeats)])
    elif name=='SHIPMENT-WEIGHT-BINNING':
        # A dense destination of 20,000 parcels heavier than half capacity:
        # each must occupy its own box; exact tie-breaking is parcel ID.
        for i in range(20000):
            parcel=f'P{i:05d}';rows.append(['DENSE',parcel,501+i%500,1000])
        for number,(_,parcel,_,_) in enumerate(sorted(rows,key=lambda x:(-x[2],x[1])),1):
            expected.append(['DENSE',parcel,number])
        # Mixed allocations across 1,000 destinations. Same fixture as V2,
        # including fill, tie, overflow to a new box, and unsorted input.
        for i in range(1000):
            k=f'Z{i:04}';rows.extend([[k,'E',2,10],[k,'B',6,10],[k,'A',7,10],[k,'D',3,10],[k,'C',4,10]]);expected.extend([[k,'A',1],[k,'B',2],[k,'C',2],[k,'D',1],[k,'E',3]])
    elif name=='SERVICE-APPOINTMENT-CONFLICTS':
        for i in range(1000):
            k=f'R{i:04}';o=i%19;intervals=[('A',o,o+10),('B',o+5,o+15),('C',o+9,o+12),('D',o+15,o+20),('E',o+19,o+22)];rows.extend([[k,n,a,b] for n,a,b in reversed(intervals)]);
            for n,a,b in intervals:
                for old,x,y in intervals:
                    if (x,y,old)<(a,b,n):
                        overlap=len(set(range(a,b))&set(range(x,y)))
                        if overlap:expected.append([k,old,n,overlap])
    elif name=='MULTILEVEL-BOM-EXPLOSION':
        for i in range(1000):
            k=f'P{i:04}';n=1+i%5;a,b,c=[k+x for x in 'ABC'];rows.extend([[k,k,a,2,n],[k,k,b,1,n],[k,a,c,3,n],[k,a,b,2,n],[k,b,c,4,n]]);expected.append([k,c,n*(2*3+(1+2*2)*4)])
        # Dense shared subassembly: every parent contributes 2*3 units
        # and each leaf uses five. Independent closed-form oracle.
        for i in range(5000):
            rows.append(['Z','Z',f'N{i:05}',2,3])
            rows.append(['Z',f'N{i:05}','S',3,3])
        for i in range(5000):
            leaf=f'L{i:05}';rows.append(['Z','S',leaf,5,3]);expected.append(['Z',leaf,5000*2*3*5*3])
    elif name=='DECLARED-REFERENCE-CONFLICT':
        for i in range(1000):
            k=f'R{i:04}';r1,r2=[k+x for x in 'AB'];rows.extend([[r1,'scope','north'],[r1,'scope','south'],[r1,'scope','north'],[r2,'scope',''],[r2,'scope','east']]);expected.extend([[r1,'scope',2,'contradiction'],[r2,'scope',1,'missing_value']])
    elif name=='TRANSLATION-REVERSE-WORKDAY-SCHEDULE':
        # Independent calendar oracle: enumerate previous valid dates for
        # ten calendars once, then use 5,000 distinct long projects.
        templates=[]
        for i in range(10):
            due=date(2028,2,29)+timedelta(days=i*3)
            closures={due-timedelta(days=1),due-timedelta(days=370+i)}
            durations=(365-i,240+i,120+i)
            eligible=[];day=due
            while len(eligible)<sum(durations):
                if day.weekday()<5 and day not in closures:eligible.append(day)
                day-=timedelta(days=1)
            dates=[];offset=0
            for order in range(3,0,-1):
                duration=durations[order-1]
                period=eligible[offset:offset+duration]
                dates.append((order,'phase'+str(order),period[-1].isoformat(),period[0].isoformat(),duration));offset+=duration
            templates.append((due,sorted(closures),durations,list(reversed(dates))))
        for i in range(5000):
            project=f'P{i:05d}';due,closures,durations,dates=templates[i%10]
            for order,duration in enumerate(durations,1):rows.append([project,'phase',order,'phase'+str(order),duration,due.isoformat(),''])
            for day in closures:rows.append([project,'closed','','','',due.isoformat(),day.isoformat()])
            expected.extend([[project,*row] for row in dates])
    elif name=='LOGISTICS-CARTON-DIMENSION-MATCH':
        # One dense category, 500 actual sizes; analytically known minima.
        # 497 small identical cartons, two equal-volume size/weight choices,
        # one larger, plus unknown category and no-fit cases.
        for i in range(497):rows.append(['carton',f'C{i:04d}','A',100,100,100,1000])
        rows.extend([['carton','C0497','A',200,300,400,500],['carton','C0498','A',400,200,300,1200],['carton','C0499','A',250,350,450,2000]])
        scenarios=(
          ('A',(50,50,50),500,'C0000',1000000,'fits'),
          ('A',(300,200,400),400,'C0497',24000000,'fits'),
          ('A',(200,300,400),1000,'C0498',24000000,'fits'),
          ('A',(250,350,450),1500,'C0499',39375000,'fits'),
          ('A',(500,250,450),1000,'',0,'no_fit'),
          ('missing',(50,50,50),500,'',0,'unknown_category'),
          ('A',(50,50,50),2100,'',0,'no_fit'))
        for i in range(25000):
            category,dims,mass,chosen,volume,kind=scenarios[i%len(scenarios)]
            ident=f'I{i:05d}';rows.append(['item',ident,category,*dims,mass])
            expected.append([ident,chosen,volume if chosen else '',volume-dims[0]*dims[1]*dims[2] if chosen else '',kind])
    else:raise ValueError(name)
    return rows,[[str(v) for v in row] for row in expected]

names=('STOCK-MOVEMENT-LEDGER','MACHINE-DOWNTIME-UNION','INVOICE-INSTALLMENT-SCHEDULE','SUPPLIER-BID-LANDED-COST','PURCHASE-THREE-WAY-MATCH','PACKING-CARTON-ALLOCATION')

