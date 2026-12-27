"""Private revision of exact older TITAN utilities, not new manufacture or an edition count."""
import csv,hashlib,io,json,os,re,stat,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
import build_utilities as utilities
import pilot_qualification as pilot
import heritage_qualification as heritage
import heritage_recovery as recovery
import archive_key_windows as keys
import factory_control as control
from harden_legacy_source import hardened
from legacy_titan_workloads import cases
import legacy_dynamic_workloads as dynamic
import titan_innovation
PROFILES=json.loads(Path(__file__).with_name('legacy-titan-profiles.json').read_bytes())
START=b'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 launcher.py\r\npause\r\n'
GUIDES={
 'TRANSLATION-REVERSE-WORKDAY-SCHEDULE':'Calcule les dates de début et fin des phases successives de traduction en jours ouvrés, depuis la date limite. Déduit les fermetures déclarées, les week-ends et détecte les phases manquantes ou incohérentes. Recherche calendaire indexée, aucun planning réel modifié.',
 'LOGISTICS-CARTON-DIMENSION-MATCH':'Sélectionne le carton compatible de plus petit volume, puis identifiant à égalité, en autorisant la rotation orthogonale. Indexe les dimensions et la masse pour éviter de rescanner tous les cartons à chaque article. Aucun achat ni changement de stock. 500 formats maximum par catégorie.',
 'STOCK-MOVEMENT-LEDGER':'Retrouve le solde de stock par référence et séquence, et signale les quantités non couvertes. Un événement sortant ne crée pas de stock négatif. N’écrit pas dans le stock réel.',
 'MACHINE-DOWNTIME-UNION':'Réunit les plages horaires d’arrêt qui se chevauchent ou se touchent. Mesure la durée totale, sans compter deux fois les mêmes minutes.',
 'INVOICE-INSTALLMENT-SCHEDULE':'Répartit un montant entier en centimes sur les échéances indiquées. Les centimes restants sont attribués aux premières échéances. Ne crée ni facture ni prélèvement.',
 'SUPPLIER-BID-LANDED-COST':'Compare les offres d’une même demande sur quantité, prix, transport, remise et délai. Ignore les délais incompatibles ; départage coût puis délai puis fournisseur. Ne commande rien.',
 'PURCHASE-THREE-WAY-MATCH':'Rapproche par commande et ligne les quantités commandées, reçues et facturées ainsi que les prix unitaires. Signale les écarts à examiner.',
 'PACKING-CARTON-ALLOCATION':'Calcule par ligne le nombre de cartons complets, le reliquat et le nombre total de cartons selon la capacité indiquée. Ne mélange pas les articles entre lignes.',
 'LOT-TRACEABILITY-IMPACT':'Identifie les lots descendants concernés et leur distance depuis les sources signalées, en suivant les liens orientés. Ne décide ni retrait ni rappel.',
 'PROJECT-DEPENDENCY-SCHEDULE':'Calcule les dates relatives minimales de début et de fin des tâches selon leurs dépendances. Les durées sont des entiers en jours, sans calendrier de jours ouvrés.',
 'FEFO-LOT-PICKING':'Répartit la demande de chaque référence en commençant par la date de péremption la plus proche puis le nom de lot. Les dates ne sont pas filtrées par rapport à aujourd’hui : exclure les lots non éligibles avant import.',
 'PAYMENT-RECONCILIATION':'Calcule les totaux de paiements déclarés, les montants restant dus et les trop-perçus par facture. Le modèle historique ne possède pas d’identifiant unique de transaction : ne fournir que des lignes préalablement dédupliquées. Aucune opération financière.',
 'FIFO-STOCK-ISSUE-COST':'Valorise les sorties selon les lots entrés en premier. Signale les quantités non couvertes, sans modifier votre stock réel.',
 'RECURRING-SERVICE-CALENDAR':'Calcule les échéances d’entretien suivant un intervalle fixe en jours et une date de fin. Ne déclenche aucun rendez-vous.',
 'CONDITIONAL-TRACE-CHECK':'Signale les enregistrements à l’état exigeant une référence justificative quand celle-ci manque.',
 'OPEN-REVIEW-DEADLINE':'Signale les revues ouvertes dont la date limite est passée, à partir de la date de référence fournie.',
 'REGISTER-MEMBERSHIP-RECONCILIATION':'Compare deux registres par référence. Compte les occurrences dans chacun et indique les références absentes de l’un des deux.',
 'AMOUNT-TOLERANCE-RECONCILIATION':'Compare des montants en centimes et signale les écarts dépassant la tolérance définie pour chaque ligne.',
 'REGISTER-VERSION-CHECK':'Signale les versions absentes ou divergentes pour chaque identifiant de registre.',
 'CUSTOMER-REPEAT-ORDER-COHORT':'Regroupe les clients par mois de première commande, mesure les répétitions et le montant net déclaré pendant les 30 premiers jours. Identifiants de commandes obligatoires et uniques.',
 'SHIPMENT-WEIGHT-BINNING':'Répartit les colis d’une destination par poids en utilisant une heuristique premier emplacement disponible, plus lourds d’abord. N’affirme pas une optimalité globale et ne vérifie pas les dimensions physiques.',
 'SERVICE-APPOINTMENT-CONFLICTS':'Identifie les chevauchements de rendez-vous d’une même ressource, en minutes, sans modifier le calendrier.',
 'MULTILEVEL-BOM-EXPLOSION':'Calcule les besoins totaux des composants terminaux pour une nomenclature multiniveau, à partir de la quantité planifiée. Refuse les cycles.',
 'DECLARED-REFERENCE-CONFLICT':'Repère les valeurs contradictoires ou manquantes pour les déclarations portant sur le même identifiant et attribut.',
}
GUIDES.update({
 'DYNAMIC-AUDIT-DATE-REFERENCE':'Contrôle la chronologie des dates ISO et la concordance des références, et produit un registre explicite des lignes en anomalie.',
 'DYNAMIC-AUDIT-REQUIRED-REFERENCE':'Contrôle les champs obligatoires et références manquantes ou divergentes.',
 'DYNAMIC-AUDIT-REQUIRED-REFERENCE-UNIQUE':'Contrôle les champs obligatoires, références et identifiants répétés. Les doublons sont signalés, jamais modifiés.',
 'DYNAMIC-PIPELINE-DEDUP-ALERT':'Déduplique les enregistrements identiques, refuse les doublons contradictoires, agrège les valeurs par groupe et signale les dépassements.',
 'DYNAMIC-PIPELINE-DEDUP-RANK':'Déduplique les enregistrements, agrège par groupe, signale les dépassements et classe par total décroissant avec départage stable.',
 'DYNAMIC-ALLOCATION':'Alloue les ressources limitées aux demandes par priorité numérique croissante, à égalité dans l’ordre d’entrée. Ne réserve ni ne modifie les ressources réelles.',
})
POSITIONS={'TRANSLATION-REVERSE-WORKDAY-SCHEDULE':4,'LOGISTICS-CARTON-DIMENSION-MATCH':3,'STOCK-MOVEMENT-LEDGER':3,'MACHINE-DOWNTIME-UNION':2,'INVOICE-INSTALLMENT-SCHEDULE':1,'SUPPLIER-BID-LANDED-COST':2,'PURCHASE-THREE-WAY-MATCH':2,'PACKING-CARTON-ALLOCATION':2,'PROJECT-DEPENDENCY-SCHEDULE':2,'FEFO-LOT-PICKING':3,'PAYMENT-RECONCILIATION':1,'LOT-TRACEABILITY-IMPACT':2,'FIFO-STOCK-ISSUE-COST':3,'RECURRING-SERVICE-CALENDAR':2,'OPEN-REVIEW-DEADLINE':1,'AMOUNT-TOLERANCE-RECONCILIATION':1,'CUSTOMER-REPEAT-ORDER-COHORT':3,'SHIPMENT-WEIGHT-BINNING':2,'SERVICE-APPOINTMENT-CONFLICTS':3,'MULTILEVEL-BOM-EXPLOSION':3}

def zip_members(members):
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in sorted(members.items()):
   info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
 return out.getvalue()

def profiles_for_state(state):
    # Extend the existing packaging lane only for a known, compiled workflow
    # with a real archive-bound Windows stress receipt. Static legacy profiles
    # and their receipts are never replaced. Newly fabricated products need no
    # hand-written SHA registry edit to enter private customer conditioning.
    profiles=dict(PROFILES)
    if state is None:return profiles
    doc=pilot.receipt_ledger(Path(state)/'product-stress.json',pilot.STRESS_REVISION)
    if doc is None:return profiles
    records=doc['products'];base_doc=pilot.receipt_ledger(Path(state)/'product-qualification.json',pilot.PRODUCT_QUALITY_REVISION)
    if base_doc is None:return profiles
    baseline=base_doc.get('products',{})
    if not isinstance(records,dict) or not isinstance(baseline,dict):return profiles
    for definition in pilot.PRODUCT_PROFILES:
        name,workflow,key,_=definition
        if workflow in profiles or (workflow not in utilities.PROFESSION_WORKFLOW_GUIDES and workflow not in pilot.AUTONOMOUS_PROFILE_KINDS):continue
        r=records.get(name,{});base=baseline.get(name,{})
        if any(not isinstance(q,dict) or q.get('status')!='technical_passed' or q.get('windows') is not True or q.get('payment_enabled') is not False or q.get('checks')!=6 for q in (r,base)):continue
        if any(type(q.get(k)) is not int or not 0<=q[k]<=1000000 for q in (r,base) for k in ('input_rows','expected_rows')) or not base['input_rows'] or r['input_rows']!=4*base['input_rows']:continue
        resolved=pilot.resolve_profile(state,definition)
        if resolved is None:continue
        digest=resolved[3];sku='FLUX-PY-INNOV-'+key
        if any(q.get('sku')!=sku or q.get('sha256')!=digest for q in (r,base)):continue
        if any(p['sku']==sku for p in profiles.values()):continue
        # Actual independent oracle is replayed by verify() before the pack
        # exists. Do not regenerate large workloads at every status poll.
        h,c,f,e,b=pilot.profile_definition(workflow);code=utilities.source(h,c,b).encode('utf8')
        profiles[workflow]={'sku':sku,'archive_sha256':digest,'source_sha256':recovery.sha(code),'input_rows':base['input_rows'],'output_rows':base['expected_rows'],'modern_pack':name,'customer_pack':True}
        if workflow in pilot.AUTONOMOUS_PROFILE_KINDS:
            if not all(pilot.source_provenance(Path(state).resolve(),sku,code).values()):
                profiles.pop(workflow);continue
            kind=pilot.AUTONOMOUS_PROFILE_KINDS[workflow]
            profiles[workflow].update(kind=kind,contract={'kind':kind})
    return profiles

def contract_definition(name,spec=None,profile=None):
 p=PROFILES[name] if profile is None else profile
 if 'kind' not in p:return utilities.CURATED_WORKFLOWS[name]
 if not isinstance(spec,dict) or spec.get('kind')!=p['kind'] or dynamic.canonical_id(spec)!=p['sku'].removeprefix('FLUX-PY-INNOV-'):raise ValueError('exact admitted contract required')
 if 'contract' in p and spec!=p['contract']:raise ValueError('contract mismatch')
 return titan_innovation.COMPILERS[spec['kind']](spec)

def optimized_carton_source(code):
    old='    for candidates in boxes.values():candidates.sort(key=lambda c:(c[0],c[1]))\n    for key,category,dims,mass in sorted(items):\n        chosen=next((c for c in boxes[category] if mass<=c[3] and all(x<=y for x,y in zip(dims,c[2]))),None)\n'
    new='    from bisect import bisect_left\n    indexes={}\n    for category,candidates in boxes.items():\n        candidates.sort(key=lambda c:(c[0],c[1]))\n        if len(candidates)<16:continue\n        attributes=[]\n        for field in range(4):\n            pairs=sorted((c[2][field] if field<3 else c[3],pos) for pos,c in enumerate(candidates))\n            values=[p[0] for p in pairs]\n            suffix=[0]*(len(pairs)+1)\n            for i in range(len(pairs)-1,-1,-1):suffix[i]=suffix[i+1]|(1<<pairs[i][1])\n            attributes.append((values,suffix))\n        indexes[category]=attributes\n    for key,category,dims,mass in sorted(items):\n        chosen=None\n        if category in indexes:\n            mask=(1<<len(boxes[category]))-1\n            for threshold,(values,suffix) in zip((*dims,mass),indexes[category]):\n                mask &= suffix[bisect_left(values,threshold)]\n                if not mask:break\n            if mask:chosen=boxes[category][(mask&-mask).bit_length()-1]\n        else:\n            chosen=next((c for c in boxes[category] if mass<=c[3] and all(x<=y for x,y in zip(dims,c[2]))),None)\n'
    if code.count(old)!=1:raise ValueError('carton source fragment mismatch')
    return code.replace(old,new,1)

def optimized_shipping_source(code):
    old='    for dest,parcels in sorted(groups.items()):\n        remaining=[]\n        for weight,parcel in sorted(parcels,key=lambda p:(-p[0],p[1])):\n            index=next((i for i,free in enumerate(remaining) if free>=weight),None)\n            if index is None:\n                index=len(remaining)\n                remaining.append(caps[dest])\n            remaining[index]-=weight\n            out.append([dest,parcel,index+1])\n'
    new='    for dest,parcels in sorted(groups.items()):\n        if len(parcels)<32:\n            remaining=[]\n            for weight,parcel in sorted(parcels,key=lambda p:(-p[0],p[1])):\n                index=next((i for i,free in enumerate(remaining) if free>=weight),None)\n                if index is None:\n                    index=len(remaining);remaining.append(caps[dest])\n                remaining[index]-=weight\n                out.append([dest,parcel,index+1])\n            continue\n        size=1<<(len(parcels)-1).bit_length()\n        tree=[0]*(2*size)\n        used=0\n        for weight,parcel in sorted(parcels,key=lambda p:(-p[0],p[1])):\n            if tree[1]<weight:\n                index=used;used+=1;free=caps[dest]\n            else:\n                node=1\n                while node<size:\n                    node=2*node if tree[2*node]>=weight else 2*node+1\n                index=node-size;free=tree[node]\n            node=size+index;tree[node]=free-weight\n            while node>1:\n                node//=2;tree[node]=max(tree[2*node],tree[2*node+1])\n            out.append([dest,parcel,index+1])\n'
    if code.count(old)!=1:raise ValueError('shipping source fragment mismatch')
    return code.replace(old,new,1)

def optimized_schedule_source(code):
    old='        def previous_workday(d):\n            while d.weekday()>=5 or d in closed:d-=timedelta(days=1)\n            return d\n        end=previous_workday(due);result=[]\n        for order,(phase,duration) in sorted(phases.items(),reverse=True):\n            start=end\n            for _ in range(duration-1):start=previous_workday(start-timedelta(days=1))\n            result.append([project,order,phase,start.isoformat(),end.isoformat(),duration])\n            if order>1:end=previous_workday(start-timedelta(days=1))\n'
    new='        from bisect import bisect_right\n        excluded=sorted(d.toordinal() for d in closed if d.weekday()<5)\n        def weekday_count(n):\n            weeks,rest=divmod(n,7)\n            return weeks*5+min(rest,5)\n        def work_count(n):\n            return weekday_count(n)-bisect_right(excluded,n)\n        def select_back(d,n):\n            end=d.toordinal();target=work_count(end)-n+1\n            if target<1:raise ValueError("insufficient calendar history")\n            lo,hi=1,end\n            while lo<hi:\n                mid=(lo+hi)//2\n                if work_count(mid)>=target:hi=mid\n                else:lo=mid+1\n            return date.fromordinal(lo)\n        end=select_back(due,1);result=[]\n        for order,(phase,duration) in sorted(phases.items(),reverse=True):\n            start=select_back(end,duration)\n            result.append([project,order,phase,start.isoformat(),end.isoformat(),duration])\n            if order>1:end=select_back(start-timedelta(days=1),1)\n'
    if code.count(old)!=1:raise ValueError('schedule source fragment mismatch')
    return code.replace(old,new,1)

def optimized_bom_source(code):
    old='    for product,edges in sorted(groups.items()):\n        visiting=set()\n        visited=set()\n        @lru_cache(maxsize=None)\n        def expand(node):\n            if node in visiting or len(visiting)>=100:raise ValueError("cyclic or excessive BOM depth")\n            if node not in edges:return Counter({node:1})\n            visiting.add(node)\n            visited.add(node)\n            leaves=Counter()\n            for child,qty in edges[node].items():\n                for leaf,count in expand(child).items():leaves[leaf]+=qty*count\n            visiting.remove(node)\n            return leaves\n        result=expand(product)\n        if visited!=set(edges):raise ValueError("disconnected BOM")\n        for leaf,count in sorted(result.items()):out.append([product,leaf,count*plans[product]])'
    new='    for product,edges in sorted(groups.items()):\n        visiting=set()\n        done=set()\n        order=[]\n        def visit(node):\n            if node in done:return\n            if node in visiting or len(visiting)>=100:raise ValueError("cyclic or excessive BOM depth")\n            if node in edges:\n                visiting.add(node)\n                for child in edges[node]:visit(child)\n                visiting.remove(node)\n            done.add(node);order.append(node)\n        visit(product)\n        if done.intersection(edges)!=set(edges):raise ValueError("disconnected BOM")\n        demand=Counter({product:1})\n        for node in reversed(order):\n            if node in edges:\n                for child,qty in edges[node].items():demand[child]+=qty*demand[node]\n        for leaf in sorted(done.difference(edges)):out.append([product,leaf,demand[leaf]*plans[product]])'
    if code.count(old)!=1:raise ValueError("BOM source fragment mismatch")
    return code.replace(old,new,1)

def modern_pack_source(code):
    pairs=(
        ('reader=csv.DictReader(f)', 'reader=csv.DictReader(f,strict=True)'),
        ('any(ord(c)<32 for c in v)', 'any(ord(c)<32 or ord(c)==127 for c in v)'),
        ('            for k in ("order_id","line_id","sku","warehouse"):\n                if k in row and row[k].lstrip().startswith(("=","+","-","@")):raise ValueError("unsafe CSV identifier")',
         '            if any(v.lstrip().startswith(("=","+","-","@")) for v in row.values()):raise ValueError("unsafe CSV input")'),
    )
    for old,new in pairs:
        if code.count(old)!=1:raise ValueError('modern compiler template mismatch')
        code=code.replace(old,new,1)
    return code

def customer_pack_source(code):
    """Use exact maintained engine, strengthen its customer CSV boundary."""
    code=modern_pack_source(code)
    old='    with dst.open("x",encoding="utf-8",newline="") as f:'
    new='    if len(out)>200000:raise ValueError("maximum 200000 output rows")\n    import re\n    for record in out:\n        for value in record:\n            text=str(value)\n            if any(ord(c)<32 or ord(c)==127 for c in text):raise ValueError("unsafe output cell")\n            value_text=text.lstrip()\n            if value_text.startswith(("=","+","-","@")) and not re.fullmatch(r"-?[0-9]+(?:\\.[0-9]+)?",value_text):raise ValueError("unsafe output formula")\n    with dst.open("x",encoding="utf-8",newline="") as f:'
    if code.count(old)!=1:raise ValueError('customer output template mismatch')
    return code.replace(old,new,1)

PLAN_INPUT='offer_id,gross_cents,discount_cents,fees_cents,direct_cost_cents,min_margin_bps,variable_fee_bps,currency'
PLAN_COLUMNS='offer_id,minimum_net_cents,maximum_discount_cents,current_discount_cents,extra_discount_capacity_cents,discount_reduction_required_cents,minimum_margin_bps,variable_fee_bps,currency,status'
PLAN_START=b'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 launcher-plan.py\r\npause\r\n'

def promotion_plan_source(code):
    # The original audit input/output remains unchanged. This optional tool
    # supports explicitly declared proportional fees and one currency per file.
    old='        net=gross-discount\n        contribution=net-fees-cost\n        if not net:out.append([offer,net,contribution,"","no_net_revenue"]);continue\n        numerator=contribution*10000\n        out.append([offer,net,contribution,numerator//net,"below_threshold" if numerator<threshold*net else "within_threshold"])\n'
    new='        rate=integer(r["variable_fee_bps"]) if extended else 0\n        currency=r["currency"] if extended else "UNSPECIFIED"\n        if rate>10000 or (extended and (len(currency)!=3 or not currency.isascii() or not currency.isalpha() or not currency.isupper())):raise ValueError("invalid fee or currency")\n        currencies.add(currency)\n        if len(currencies)>1:raise ValueError("mixed currencies")\n        fixed=fees+cost\n        divisor=10000-threshold-rate\n        if divisor<=0:\n            minimum=1 if divisor==0 and fixed==0 else None\n        else:\n            minimum=max(1,(fixed*10000+divisor-1)//divisor)\n        if minimum is None or minimum>gross:\n            out.append([offer,minimum if minimum is not None else "","",discount,"","",threshold,rate,currency,"target_unreachable"])\n            continue\n        ceiling=gross-minimum\n        extra=max(0,ceiling-discount);reduction=max(0,discount-ceiling)\n        out.append([offer,minimum,ceiling,discount,extra,reduction,threshold,rate,currency,"reduce_discount" if reduction else "within_target"])\n'
    old_header="['offer_id', 'net_revenue_cents', 'contribution_cents', 'margin_bps_floor', 'status']"
    input_check="        if reader.fieldnames!=['offer_id', 'gross_cents', 'discount_cents', 'fees_cents', 'direct_cost_cents', 'min_margin_bps']: raise ValueError(\"invalid CSV columns\")"
    new_input="        extended=reader.fieldnames=="+repr(PLAN_INPUT.split(','))+"\n        if not extended and reader.fieldnames!="+repr(PLAN_INPUT.split(',')[:-2])+":raise ValueError(\"invalid CSV columns\")"
    for a,b in [(old,new),(old_header,repr(PLAN_COLUMNS.split(','))),(input_check,new_input),('    seen=set()','    seen=set()\n    currencies=set()')]:
        if code.count(a)!=1:raise ValueError('promotion compiler template mismatch')
        code=code.replace(a,b,1)
    return code

def promotion_plan_oracle(rows):
    # Independent exhaustive enumeration for deliberately small test prices.
    from fractions import Fraction
    import math
    result=[]
    for row in rows:
        offer,gross,discount,fees,cost,threshold=row[:6]
        gross,discount,fees,cost,threshold=map(int,(gross,discount,fees,cost,threshold))
        rate,currency=(int(row[6]),row[7]) if len(row)==8 else (0,'UNSPECIFIED')
        feasible=[d for d in range(gross) if Fraction(gross-d-fees-cost,gross-d)-Fraction(rate,10000)>=Fraction(threshold,10000)]
        if not feasible:
            combined=threshold+rate
            minimum=max(1,math.ceil(Fraction((fees+cost)*10000,10000-combined))) if combined<10000 else 1 if combined==10000 and fees+cost==0 else ''
            result.append([offer,minimum,'',discount,'','',threshold,rate,currency,'target_unreachable'])
        else:
            cap=max(feasible);result.append([offer,gross-cap,cap,discount,max(0,cap-discount),max(0,discount-cap),threshold,rate,currency,'reduce_discount' if discount>cap else 'within_target'])
    return [[str(v) for v in x] for x in result]

CRITICAL_COLUMNS='task,earliest_start,earliest_finish,latest_start,latest_finish,total_float,free_float,project_duration,critical'
CRITICAL_START=b'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 launcher-critical.py\r\npause\r\n'

def critical_path_source(code):
    """Preserve the original calculator; create an additional decision view."""
    pairs=(
        ('    starts={}\n','    starts={}\n    ordered=[]\n'),
        ('        task=heapq.heappop(ready)\n','        task=heapq.heappop(ready)\n        ordered.append(task)\n'),
        ('    for task in sorted(finish):out.append([task,starts[task],finish[task]])',
         '    project_end=max(finish.values(),default=0)\n    late_start={};late_finish={}\n    for task in reversed(ordered):\n        late_finish[task]=min((late_start[n] for n in followers[task]),default=project_end)\n        late_start[task]=late_finish[task]-durations[task]\n    for task in sorted(finish):\n        total=late_start[task]-starts[task]\n        free=min((starts[n] for n in followers[task]),default=project_end)-finish[task]\n        out.append([task,starts[task],finish[task],late_start[task],late_finish[task],total,free,project_end,"yes" if total==0 else "no"])'),
        ("['task', 'earliest_start', 'earliest_finish']",repr(CRITICAL_COLUMNS.split(','))),
        ('reader=csv.DictReader(f)','reader=csv.DictReader(f,strict=True)'),
        ('any(ord(c)<32 for c in v)','any(ord(c)<32 or ord(c)==127 for c in v)'),
        ('            if any(v.lstrip().startswith', '            import unicodedata\n            if any(unicodedata.normalize("NFKC",v).lstrip().startswith'),
    )
    for old,new in pairs:
        if code.count(old)!=1:raise ValueError('critical path compiler template mismatch')
        code=code.replace(old,new,1)
    return code

def critical_oracle(rows):
    # Independent exhaustive enumeration of directed paths, only small DAGs.
    durations={r[0]:int(r[2]) for r in rows}
    edges={(r[1],r[0]) for r in rows if r[1]}
    paths=[]
    def walk(path):
        paths.append(tuple(path))
        for a,b in edges:
            if a==path[-1]:walk(path+[b])
    for node in durations:walk([node])
    def weight(path):return sum(durations[t] for t in path)
    finish={n:max(weight(p) for p in paths if p[-1]==n) for n in durations}
    project=max(finish.values(),default=0)
    result=[]
    for n in sorted(durations):
        es=finish[n]-durations[n]
        ls=project-max(weight(p) for p in paths if p[0]==n)
        free=min((finish[b]-durations[b] for a,b in edges if a==n),default=project)-finish[n]
        total=ls-es
        result.append([str(v) for v in [n,es,finish[n],ls,ls+durations[n],total,free,project,'yes' if total==0 else 'no']])
    return result

TRACE_INPUT='kind,lot,related_lot'
TRACE_COLUMNS='focus_lot,direction,lot,depth,via_lot,cycle_member'
TRACE_START=b'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 launcher-trace.py\r\npause\r\n'
TRACE_EXAMPLE_ROWS=[['link','A','B'],['link','A','D'],['link','B','C'],['link','D','C'],['focus','C',''],['focus','A','']]
TRACE_BODY="""from collections import defaultdict,deque
nodes=set();focus=set();forward=defaultdict(set);reverse=defaultdict(set)
for r in rows:
    kind,a,b=r['kind'],r['lot'].strip(),r['related_lot'].strip()
    if not a:raise ValueError('missing lot')
    if kind=='link':
        if not b or a==b:raise ValueError('invalid lot link')
        nodes.update((a,b));forward[a].add(b);reverse[b].add(a)
    elif kind=='lot' and not b:nodes.add(a)
    elif kind=='focus' and not b:focus.add(a)
    else:raise ValueError('invalid trace record')
if not focus or not focus<=nodes:raise ValueError('unknown or absent focus lot')
fwd={n:tuple(sorted(forward[n])) for n in nodes};rev={n:tuple(sorted(reverse[n])) for n in nodes}
# Iterative Kosaraju: SCC membership distinguishes a real directed cycle
# from a converging branch. Avoid recursive depth failure on long chains.
seen=set();order=[]
for first in sorted(nodes):
    if first in seen:continue
    seen.add(first);stack=[(first,iter(fwd[first]))]
    while stack:
        n,it=stack[-1];child=next(it,None)
        if child is None:
            order.append(n);stack.pop()
        elif child not in seen:
            seen.add(child);stack.append((child,iter(fwd[child])))
seen.clear();cycles=set()
for first in reversed(order):
    if first in seen:continue
    seen.add(first);stack=[first];component=[]
    while stack:
        n=stack.pop();component.append(n)
        for child in rev[n]:
            if child not in seen:seen.add(child);stack.append(child)
    if len(component)>1:cycles.update(component)
visits=0
for selected in sorted(focus):
    out.append([selected,'focus',selected,0,'','yes' if selected in cycles else 'no'])
    for direction,graph in [('upstream',rev),('downstream',fwd)]:
        seen={selected};queue=deque([(selected,0)])
        while queue:
            parent,depth=queue.popleft()
            for lot in graph[parent]:
                visits+=1
                if visits>2000000:raise ValueError('trace exploration budget exceeded; split the focus list')
                if lot in seen:continue
                seen.add(lot);queue.append((lot,depth+1))
                out.append([selected,direction,lot,depth+1,parent,'yes' if lot in cycles else 'no'])
"""

def trace_source():
    code=hardened(utilities.source(TRACE_INPUT,TRACE_COLUMNS,TRACE_BODY))
    for old,new in (('reader=csv.DictReader(f)','reader=csv.DictReader(f,strict=True)'),
      ('any(ord(c)<32 for c in v)','any(ord(c)<32 or ord(c)==127 for c in v)'),
      ('            if any(v.lstrip().startswith','            import unicodedata\n            if any(unicodedata.normalize("NFKC",v).lstrip().startswith')):
        if code.count(old)!=1:raise ValueError('trace compiler template mismatch')
        code=code.replace(old,new,1)
    return code

def trace_independent(rows):
    # Floyd-Warshall is intentionally different from the production BFS/SCC.
    nodes=sorted({v for kind,a,b in rows if kind!='focus' for v in (a,b) if v})
    links={(a,b) for kind,a,b in rows if kind=='link'};focus={a for kind,a,b in rows if kind=='focus'}
    inf=len(nodes)+1;dist={(a,b):0 if a==b else 1 if (a,b) in links else inf for a in nodes for b in nodes}
    for k in nodes:
        for a in nodes:
            for b in nodes:dist[a,b]=min(dist[a,b],dist[a,k]+dist[k,b])
    cycle={a:any(b!=a and dist[a,b]<inf and dist[b,a]<inf for b in nodes) for a in nodes}
    expected={}
    for a in focus:
        expected[a,'focus',a]=(0,cycle[a])
        for b in nodes:
            if b==a:continue
            if dist[a,b]<inf:expected[a,'downstream',b]=(dist[a,b],cycle[b])
            if dist[b,a]<inf:expected[a,'upstream',b]=(dist[b,a],cycle[b])
    return expected,links

def trace_verify_rows(rows,result):
    expected,links=trace_independent(rows);observed={}
    for a,d,b,n,via,cycle in result:
        key=(a,d,b)
        if key in observed or key not in expected or cycle not in ('yes','no'):raise ValueError('unexpected trace row')
        observed[key]=(int(n),cycle=='yes')
        if observed[key]!=expected[key]:raise ValueError('trace distance or cycle mismatch')
        if d=='focus':
            if via:raise ValueError('focus witness')
        else:
            edge=(via,b) if d=='downstream' else (b,via)
            preceding=expected.get((a,'focus' if via==a else d,via))
            if edge not in links or preceding is None or preceding[0]+1!=int(n):raise ValueError('trace witness mismatch')
    if observed!=expected:raise ValueError('incomplete trace')

def example_csv(header,rows):
    stream=io.StringIO(newline='');csv.writer(stream,lineterminator='\r\n').writerows([header.split(',')]+rows)
    return stream.getvalue().encode('utf-8-sig')

def check_count(name,p):
    return 10+(name=='INVOICE-INSTALLMENT-SCHEDULE' or 'kind' in p)+2*bool(p.get('modern_pack'))+5*bool(p.get('promotion_plan'))+2*bool(p.get('customer_pack'))+4*bool(p.get('critical_path'))+4*bool(p.get('bidirectional_trace'))

def revision_for(p):
    return p.get('revision','legacy-safe2')

def revision_scope(name,p,revision):
    checks=check_count(name,p)
    if revision==revision_for(p):return p['input_rows'],p['output_rows'],checks
    if revision=='legacy-safe2' and p.get('revision') in ('legacy-fast3','legacy-pro3'):return p['previous_input_rows'],p['previous_output_rows'],p.get('previous_checks',checks)
    return None

def prepare(raw,name,inspect,privacy,spec=None,profile=None):
 p=PROFILES[name] if profile is None else profile;h,c,f,e,b=contract_definition(name,spec,p)
 if recovery.sha(raw)!=p['archive_sha256']:raise ValueError('original archive SHA mismatch')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  inspect(z);privacy(z);expected={'app.py','example.csv','README.txt','START.bat'}
  if ('kind' in p or p.get('modern_pack') or p.get('optimized') in ('carton_bitset','schedule_rank')) and set(z.namelist())==expected|{'launcher.py','GUIDE-FR.txt'}:
   expected|={'launcher.py','GUIDE-FR.txt'}
  if set(z.namelist())!=expected or len(z.namelist())!=len(expected) or z.testzip():raise ValueError('old archive layout mismatch')
  old={n:z.read(n) for n in expected}
 code=utilities.source(h,c,b).encode('utf8')
 if old['app.py']!=code or recovery.sha(code)!=p.get('source_sha256',recovery.sha(code)) or old['example.csv']!=(h+'\n'+f).encode('utf8'):raise ValueError('old source or fixture mismatch')
 new=(optimized_carton_source(code.decode('utf8')) if p.get('optimized')=='carton_bitset' else optimized_schedule_source(code.decode('utf8')) if p.get('optimized')=='schedule_rank' else customer_pack_source(code.decode('utf8')) if p.get('customer_pack') else modern_pack_source(code.decode('utf8')) if p.get('modern_pack') else hardened(code.decode('utf8'))).encode('utf8')
 if p.get('modern_pack')=='channel_contribution' and p.get('kind')=='channel_contribution':
  # This exact contract validates signed amounts itself. Permit only strict
  # bounded negative integer literals in the three numeric columns; the usual
  # spreadsheet-formula guard remains unchanged in every textual field.
  guard='            if any(v.lstrip().startswith(("=","+","-","@")) for v in row.values()):raise ValueError("unsafe CSV input")'
  replacement='            import re\n            for k,v in row.items():\n                if v.lstrip().startswith(("=","+","-","@")) and not (k in ("net_sales_minor","cost_minor","fee_minor") and re.fullmatch(r"-[0-9]{1,13}",v) and abs(int(v))<=10**12):raise ValueError("unsafe CSV input")'
  rendered=new.decode('utf8')
  if rendered.count(guard)!=1:raise ValueError('signed amount guard template mismatch')
  new=rendered.replace(guard,replacement,1).encode('utf8')
 if p.get('optimized')=='shipping_segment_tree':new=optimized_shipping_source(new.decode('utf8')).encode('utf8')
 if p.get('optimized')=='bom_topological':new=optimized_bom_source(new.decode('utf8')).encode('utf8')
 guide=((pilot.profile_guide(name)[1] if p.get('modern_pack') else GUIDES[name])+f'\n\nLEVIF FLUX : {p["sku"]}\nInstallation : Python 3.12, aucun paquet externe. Décompresser puis double-cliquer sur START.bat. Choisir le CSV et un nouveau fichier résultat.\nColonnes entrée : {h}\nColonnes sortie : {c}\nLimites : 32 Mio, 100 000 lignes en entrée, 200 000 en sortie, cellules de 200 caractères, entiers 0 à 10^12. Les résultats restent locaux. Aucun paiement, ni transmission ni écrasement. Licence et qualification commerciale non validées.\n').encode('utf8')
 members={**old,'app.py':new,'START.bat':START,'launcher.py':utilities.PROFESSION_LAUNCHER.encode(),'GUIDE-FR.txt':guide,'FLUX-FILIATION.json':recovery.canonical({'sku':p['sku'],'revision':revision_for(p),'original_sha256':p['archive_sha256'],'original_source_sha256':recovery.sha(code),'candidate_source_sha256':recovery.sha(new),'payment_enabled':False})}
 if p.get('modern_pack')=='channel_contribution' and p.get('kind')=='channel_contribution':
  members['GUIDE-FR.txt']=members['GUIDE-FR.txt'].replace(b'entiers 0 ',b'entiers de -10^12 ')
 if p.get('modern_pack'):
  members['MODELE.csv']=example_csv(h,[])
  members['RESULTAT-EXEMPLE.csv']=example_csv(c,e)
  members['GUIDE-FR.txt']+=('\nPrise en main : décompressez l’archive dans un dossier de votre choix. Si Python 3.12 n’est pas installé, installez cette version depuis python.org puis relancez START.bat. Dans START.bat, appuyez sur Entrée pour utiliser example.csv, puis choisissez un nouveau fichier résultat dans un dossier accessible. Comparez les valeurs avec RESULTAT-EXEMPLE.csv (les valeurs négatives calculées sont normales). Pour vos propres données, copiez MODELE.csv, conservez exactement l’en-tête et exportez en CSV UTF-8 séparé par virgules. Les montants ne sont pas en euros mais en centimes lorsque les colonnes indiquent cents. Les préfixes de formule dans les données sources et les CSV mal formés sont refusés. Aucun accès réseau requis.\n').encode('utf8')
 if p.get('customer_pack'):
  members['GUIDE-FR.txt']+=('\nLe CSV de résultat est limité à 200 000 lignes. Les caractères de contrôle et formules textuelles dans les résultats sont refusés avant toute création du fichier ; les nombres négatifs calculés restent des valeurs numériques. Le programme ne modifie pas vos données sources.\n').encode('utf8')
 if p.get('promotion_plan'):
  members['promotion-plan.py']=promotion_plan_source(new.decode('utf8')).encode('utf8')
  members['launcher-plan.py']=utilities.PROFESSION_LAUNCHER.replace('app.py','promotion-plan.py').encode('utf8')
  members['PLAN-PROMOTION.bat']=PLAN_START
  # The example is verified against the actual code during qualification.
  members['PLAN-EXEMPLE.csv']=example_csv(PLAN_COLUMNS,[['A',8572,1428,1000,428,0,3000,0,'UNSPECIFIED','within_target'],['B',10000,0,1000,0,1000,3000,0,'UNSPECIFIED','reduce_discount'],['C',250,750,1000,0,250,2000,0,'UNSPECIFIED','reduce_discount']])
  members['PLAN-MODELE.csv']=example_csv(PLAN_INPUT,[])
  members['PLAN-FRAIS-EXEMPLE.csv']=example_csv(PLAN_INPUT,[['A',10000,3055,0,5000,2500,300,'EUR'],['B',10000,0,0,7500,2500,300,'EUR']])
  members['PLAN-FRAIS-RESULTAT.csv']=example_csv(PLAN_COLUMNS,[['A',6945,3055,3055,0,0,2500,300,'EUR','within_target'],['B',10417,'',0,'','',2500,300,'EUR','target_unreachable']])
  members['GUIDE-FR.txt']+=('\nPLAN-PROMOTION.bat : simule le plafond de remise compatible avec votre objectif de marge, calcule la remise supplémentaire possible ou la réduction de remise nécessaire. Comparez au PLAN-EXEMPLE.csv. Dans PLAN-MODELE.csv, renseignez fees_cents (frais fixes), direct_cost_cents (coût direct), variable_fee_bps (commission sur le prix réellement payé, 300 = 3 %), et currency (un seul code devise de trois lettres majuscules par fichier). Un coût absent n’est jamais interprété comme zéro. Le format historique à six colonnes utilise une commission proportionnelle nulle et suppose une devise unique. Les frais proportionnels sont calculés sans arrondi intermédiaire ; si votre prestataire arrondit chaque commission, vérifiez sa règle séparément. N’utilisez que des montants hors taxe homogènes, sans double comptage. Le fichier PLAN-FRAIS-EXEMPLE.csv et son résultat montrent ces règles. Une recette strictement positive est exigée. Le moteur ne modifie aucun prix ni aucune boutique ; tout résultat est une aide à la décision locale.\n').encode('utf8')
 if p.get('critical_path'):
  members['critical-path.py']=critical_path_source(new.decode('utf8')).encode('utf8')
  members['launcher-critical.py']=utilities.PROFESSION_LAUNCHER.replace('app.py','critical-path.py').encode('utf8')
  members['CHEMIN-CRITIQUE.bat']=CRITICAL_START
  members['CRITIQUE-EXEMPLE.csv']=example_csv(CRITICAL_COLUMNS,[['A',0,2,0,2,0,0,9,'yes'],['B',2,5,2,5,0,0,9,'yes'],['C',5,9,5,9,0,0,9,'yes'],['D',0,1,8,9,8,8,9,'no']])
  members['CRITIQUE-MODELE.csv']=example_csv(h,[])
  members['GUIDE-FR.txt']+=('\nCHEMIN-CRITIQUE.bat : même fichier CSV que le calcul historique. Le rapport affiche dates relatives au plus tôt et au plus tard, marges totale et libre, durée minimale globale et tâches sans marge. Tous les liens sont fin-début sans décalage. Une tâche sans marge retarde la date de fin si sa durée augmente et que rien d’autre ne change. Les durées sont des jours relatifs (0 autorisé pour un jalon) ; il n’y a ni calendrier ouvrable, ni gestion de ressources, ni dates imposées. Traitez chaque projet dans son propre fichier. Comparez au CRITIQUE-EXEMPLE.csv ; le modèle à remplir est CRITIQUE-MODELE.csv. Aucun planning réel n’est modifié.\n').encode('utf8')
 if p.get('bidirectional_trace'):
  members['lot-trace.py']=trace_source().encode('utf8')
  members['launcher-trace.py']=utilities.PROFESSION_LAUNCHER.replace('app.py','lot-trace.py').replace('example.csv','TRACE-EXEMPLE-ENTREE.csv').encode('utf8')
  members['TRACE-AMONT-AVAL.bat']=TRACE_START
  members['TRACE-EXEMPLE-ENTREE.csv']=example_csv(TRACE_INPUT,TRACE_EXAMPLE_ROWS)
  members['TRACE-EXEMPLE-RESULTAT.csv']=example_csv(TRACE_COLUMNS,[['A','focus','A',0,'','no'],['A','downstream','B',1,'A','no'],['A','downstream','D',1,'A','no'],['A','downstream','C',2,'B','no'],['C','focus','C',0,'','no'],['C','upstream','B',1,'C','no'],['C','upstream','D',1,'C','no'],['C','upstream','A',2,'B','no']])
  members['TRACE-MODELE.csv']=example_csv(TRACE_INPUT,[])
  members['GUIDE-FR.txt']+=('\nTRACE-AMONT-AVAL.bat : utilise le modèle TRACE-MODELE.csv (kind,lot,related_lot). Renseignez link pour chaque lien amont → aval, lot pour déclarer un lot isolé, focus pour sélectionner un lot déjà déclaré. Pour chaque lot choisi, le résultat distingue amont et aval, profondeur minimale et lien témoin via_lot, avec indicateur de lot appartenant à un cycle dans les liens déclarés. En cas de chemins équivalents, le premier chemin lexicographique est retenu ; les doublons identiques sont réunis. Un lot inconnu ou un lien vers lui-même est refusé. Maximum 100 000 lignes source, 200 000 résultats et 2 millions de parcours de liens ; répartissez les lots étudiés en plusieurs fichiers si nécessaire. Les résultats décrivent les liens fournis, jamais une traçabilité exhaustive garantie, aucune quantité ou date, certification GS1 ni rappel automatique. Vérifiez les données auprès de vos systèmes métier. Aucun fichier source ni stock réel modifié.\n').encode('utf8')
 data=zip_members(members)
 with zipfile.ZipFile(io.BytesIO(data)) as z:inspect(z);privacy(z);assert z.testzip() is None
 return data

def verify(data,name,inspect,privacy,spec=None,profile=None):
 p=PROFILES[name] if profile is None else profile;h,c,fixture_text,e,b=contract_definition(name,spec,p);rows,oracle=pilot.independent_workload(p['modern_pack']) if p.get('modern_pack') else dynamic.cases(spec) if 'kind' in p else cases(name)
 if p.get('modern_pack'):oracle=[[str(v) for v in row] for row in oracle]
 if (len(rows),len(oracle))!=(p['input_rows'],p['output_rows']):raise ValueError('oracle scope mismatch')
 with tempfile.TemporaryDirectory() as d:
  root=Path(d).resolve();work=root/'product';work.mkdir();env=heritage.child_env(root)
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   inspect(z);privacy(z)
   expected_members={'app.py','example.csv','README.txt','START.bat','launcher.py','GUIDE-FR.txt','FLUX-FILIATION.json'}
   if p.get('modern_pack'):expected_members|={'MODELE.csv','RESULTAT-EXEMPLE.csv'}
   if p.get('promotion_plan'):expected_members|={'promotion-plan.py','launcher-plan.py','PLAN-PROMOTION.bat','PLAN-EXEMPLE.csv','PLAN-MODELE.csv','PLAN-FRAIS-EXEMPLE.csv','PLAN-FRAIS-RESULTAT.csv'}
   if p.get('critical_path'):expected_members|={'critical-path.py','launcher-critical.py','CHEMIN-CRITIQUE.bat','CRITIQUE-EXEMPLE.csv','CRITIQUE-MODELE.csv'}
   if p.get('bidirectional_trace'):expected_members|={'lot-trace.py','launcher-trace.py','TRACE-AMONT-AVAL.bat','TRACE-EXEMPLE-ENTREE.csv','TRACE-EXEMPLE-RESULTAT.csv','TRACE-MODELE.csv'}
   if set(z.namelist())!=expected_members:raise ValueError('candidate layout')
   for n in z.namelist():(work/n).write_bytes(z.read(n))
  def write(path,values):
   with path.open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows([h.split(',')]+values)
  def run(src,dst):return subprocess.run([sys.executable,'-X','utf8','-I',str(work/'launcher.py')],input=str(src)+'\n'+str(dst)+'\n',text=True,encoding='utf8',errors='replace',cwd=work,env=env,capture_output=True,timeout=60)
  src=root/'source.csv';dst=root/'rapport avec espaces.csv';write(src,rows);dig=recovery.sha(src.read_bytes());start=time.perf_counter();r=run(src,dst);ms=round((time.perf_counter()-start)*1000)
  if r.returncode or not dst.is_file():raise ValueError('launcher failed')
  with dst.open(encoding='utf8',newline='') as f:
   if list(csv.reader(f))!=[c.split(',')]+oracle:raise ValueError('oracle mismatch')
  if recovery.sha(src.read_bytes())!=dig:raise ValueError('input modified')
  prev=recovery.sha(dst.read_bytes());r=run(src,dst)
  if r.returncode==0 or recovery.sha(dst.read_bytes())!=prev:raise ValueError('overwrite guard')
  base=rows[-1] if name=='PROJECT-DEPENDENCY-SCHEDULE' else rows[0]
  variants=[base+['extra'],base[:-1],['=1+1',*base[1:]],['X'*201,*base[1:]],['\t=1+1',*base[1:]]];large=base.copy();pos=2 if p.get("kind") in ("pipeline","allocation") else POSITIONS.get(name,0);large[pos]=10**12+1 if name in POSITIONS or p.get("kind") in ("pipeline","allocation") else "";variants.append(large if not p.get('customer_pack') else [*base[:-1],'invalid\x7fcell'])
  if p.get('modern_pack'):
   # Prove the exact customer's blank template and worked example in a fresh directory.
   sample=root/'résultat exemple.csv'
   if run(work/'example.csv',sample).returncode or not sample.is_file():raise ValueError('example launch failed')
   with sample.open(encoding='utf-8-sig',newline='') as a,(work/'RESULTAT-EXEMPLE.csv').open(encoding='utf-8-sig',newline='') as b:
    if list(csv.reader(a))!=list(csv.reader(b)):raise ValueError('documented example mismatch')
   if (work/'MODELE.csv').read_bytes()!=example_csv(h,[]):raise ValueError('customer template mismatch')
   # A truncated quoted last field was silently accepted by the former compiler.
   first=next(csv.reader(io.StringIO(fixture_text)));last=first.pop()
   truncated=root/'truncated.csv';truncated.write_text(h+'\n'+','.join(first)+',"'+last,encoding='utf8')
   invalid=root/'truncated-out.csv'
   if run(truncated,invalid).returncode==0 or invalid.exists():raise ValueError('malformed quoted CSV accepted')
  if p.get('customer_pack'):
   # Rehearse a first launch from the extracted archive without copying any data.
   first_out=root/'premier démarrage.csv'
   first_run=subprocess.run([sys.executable,'-X','utf8','-I',str(work/'launcher.py')],input='\n'+str(first_out)+'\n',text=True,encoding='utf8',errors='replace',cwd=root,env=env,capture_output=True,timeout=60)
   if first_run.returncode or not first_out.is_file():raise ValueError('default sample failed')
   with first_out.open(encoding='utf-8-sig',newline='') as a,(work/'RESULTAT-EXEMPLE.csv').open(encoding='utf-8-sig',newline='') as b:
    if list(csv.reader(a))!=list(csv.reader(b)):raise ValueError('default sample mismatch')
   # Reject a formula in a non-primary field, including hidden whitespace,
   # without creating a partial result. Existing check already probes field 0.
   bad_row=next(csv.reader(io.StringIO(fixture_text)));bad_row[-1]='  =1+1'
   unsafe=root/'unsafe.csv';unsafe_out=root/'unsafe-out.csv';write(unsafe,[bad_row])
   if run(unsafe,unsafe_out).returncode==0 or unsafe_out.exists():raise ValueError('non-primary formula accepted')
   if p.get('modern_pack')=='channel_contribution' and p.get('kind')=='channel_contribution':
    for i,(column,value) in enumerate(((3,'-1+1'),(4,'-1E9'),(5,'-1000000000001'),(1,'-1'))):
     bad=next(csv.reader(io.StringIO(fixture_text)));bad[column]=value
     invalid=root/f'signed-invalid-{i}.csv';result=root/f'signed-invalid-{i}-out.csv';write(invalid,[bad])
     if run(invalid,result).returncode==0 or result.exists():raise ValueError('unsafe signed amount accepted')
  if p.get('promotion_plan'):
   # Use the same input as customers and independently enumerate all feasible discounts.
   def run_plan(src,dst):return subprocess.run([sys.executable,'-X','utf8','-I',str(work/'launcher-plan.py')],input=str(src)+'\n'+str(dst)+'\n',text=True,encoding='utf8',errors='replace',cwd=work,env=env,capture_output=True,timeout=60)
   plan_rows=[]
   for i in range(5000):
    gross=i%173;discount=i%(gross+1);fees=i%43;cost=i%107;threshold=(0,2500,5000,9000,9999,10000)[i%6]
    plan_rows.append([f'P{i:05}',gross,discount,fees,cost,threshold])
   plan_input=root/'plan.csv';plan_output=root/'plan-result.csv';write(plan_input,plan_rows)
   plan_digest=recovery.sha(plan_input.read_bytes())
   if run_plan(plan_input,plan_output).returncode or not plan_output.is_file():raise ValueError('promotion plan failed')
   with plan_output.open(encoding='utf8',newline='') as stream:
    if list(csv.reader(stream))!=[PLAN_COLUMNS.split(',')]+promotion_plan_oracle(plan_rows):raise ValueError('promotion plan oracle mismatch')
   if recovery.sha(plan_input.read_bytes())!=plan_digest:raise ValueError('plan input modified')
   sample_plan=root/'exemple plan.csv'
   if run_plan(work/'example.csv',sample_plan).returncode:raise ValueError('plan example launch failed')
   with sample_plan.open(encoding='utf-8-sig',newline='') as a,(work/'PLAN-EXEMPLE.csv').open(encoding='utf-8-sig',newline='') as b:
    if list(csv.reader(a))!=list(csv.reader(b)):raise ValueError('plan documented example mismatch')
   # 100 SKU complete customer path, explicit rate and currency, including
   # independently checked example of 69.45 versus 69.44 euros.
   extended_rows=[[f'E{i:03}',100+i%37,i%19,5+i%13,20+i%41,2500,(0,300,1200,7500,9000)[i%5],'EUR'] for i in range(100)]
   ext=root/'catalogue client.csv';ext_out=root/'décision client.csv';ext.write_bytes(example_csv(PLAN_INPUT,extended_rows))
   started=time.perf_counter()
   if run_plan(ext,ext_out).returncode:raise ValueError('extended plan failed')
   plan_customer_ms=round((time.perf_counter()-started)*1000)
   with ext_out.open(encoding='utf8',newline='') as stream:
    if list(csv.reader(stream))!=[PLAN_COLUMNS.split(',')]+promotion_plan_oracle(extended_rows):raise ValueError('extended plan mismatch')
   known=root/'résultat frais.csv'
   if run_plan(work/'PLAN-FRAIS-EXEMPLE.csv',known).returncode:raise ValueError('fee example failed')
   with known.open(encoding='utf-8-sig',newline='') as a,(work/'PLAN-FRAIS-RESULTAT.csv').open(encoding='utf-8-sig',newline='') as b:
    if list(csv.reader(a))!=list(csv.reader(b)):raise ValueError('fee example mismatch')
   if (work/'PLAN-MODELE.csv').read_bytes()!=example_csv(PLAN_INPUT,[]):raise ValueError('fee template mismatch')
   invalid=root/'plan-incomplet.csv';invalid_out=root/'plan-incomplet-result.csv'
   for invalid_rows in ([['A',10000,0,0,'',2500,300,'EUR']], [['A',10000,0,0,0,2500,300,'EUR'],['B',10000,0,0,0,2500,300,'USD']],[['A',10000,0,0,0,2500,'','EUR']]):
    invalid.write_bytes(example_csv(PLAN_INPUT,invalid_rows))
    if run_plan(invalid,invalid_out).returncode==0 or invalid_out.exists():raise ValueError('missing or mixed cost accepted')
   plan_hash=recovery.sha(plan_output.read_bytes())
   if run_plan(plan_input,plan_output).returncode==0 or recovery.sha(plan_output.read_bytes())!=plan_hash:raise ValueError('plan overwrite guard')
  if p.get('critical_path'):
   def run_critical(src,dst):return subprocess.run([sys.executable,'-X','utf8','-I',str(work/'launcher-critical.py')],input=str(src)+'\n'+str(dst)+'\n',text=True,encoding='utf8',errors='replace',cwd=work,env=env,capture_output=True,timeout=60)
   # 80 distinct small networks evaluated by exhaustive directed path enumeration.
   import random
   rng=random.Random(137);merged=[]
   for g in range(80):
    ns=[f'G{g:03}-{j}' for j in range(7)];graph=[]
    for j,n in enumerate(ns):
     dur=rng.randrange(9);pred=[k for k in ns[:j] if rng.randrange(3)==0] or ['']
     graph.extend([[n,k,dur] for k in pred])
    merged.extend(graph)
   # The maximum across components is common to the file, including isolated tasks.
   expected=critical_oracle(merged)
   rng.shuffle(merged);src2=root/'graphe.csv';dst2=root/'chemin critique.csv';write(src2,merged);digest=recovery.sha(src2.read_bytes())
   if run_critical(src2,dst2).returncode:raise ValueError('critical path failed')
   with dst2.open(encoding='utf8',newline='') as stream:
    if list(csv.reader(stream))!=[CRITICAL_COLUMNS.split(',')]+expected:raise ValueError('critical path oracle mismatch')
   if recovery.sha(src2.read_bytes())!=digest:raise ValueError('critical path input changed')
   sample=root/'chemin-exemple.csv'
   if run_critical(work/'example.csv',sample).returncode:raise ValueError('critical path example failed')
   with sample.open(encoding='utf-8-sig',newline='') as a,(work/'CRITIQUE-EXEMPLE.csv').open(encoding='utf-8-sig',newline='') as b:
    if list(csv.reader(a))!=list(csv.reader(b)):raise ValueError('critical example mismatch')
   if (work/'CRITIQUE-MODELE.csv').read_bytes()!=example_csv(h,[]):raise ValueError('critical template mismatch')
   # A graph with 20,000 tasks and deterministic one-day chain has an exact closed-form oracle.
   large=root/'chaine.csv';large_out=root/'chaine-resultat.csv';n=20000
   write(large,[[f'T{i:05}',f'T{i-1:05}' if i else '',1] for i in range(n)])
   critical_started=time.perf_counter()
   if run_critical(large,large_out).returncode:raise ValueError('critical path large input failed')
   critical_customer_ms=round((time.perf_counter()-critical_started)*1000)
   with large_out.open(encoding='utf8',newline='') as stream:
    reader=csv.reader(stream)
    if next(reader)!=CRITICAL_COLUMNS.split(',') or any(r!=[f'T{i:05}',str(i),str(i+1),str(i),str(i+1),'0','0',str(n),'yes'] for i,r in enumerate(reader)) or reader.line_num!=n+1:raise ValueError('critical path large oracle mismatch')
   invalid=root/'chemin-invalide.csv';invalid_out=root/'chemin-invalide-result.csv'
   for invalid_rows in ([['A','B',1],['B','A',1]],[['A','absent',1]],[['A','',1],['A','',2]],[['A','=1+1',1]],[['Ａ','＝1+1',1]]):
    write(invalid,invalid_rows)
    if run_critical(invalid,invalid_out).returncode==0 or invalid_out.exists():raise ValueError('invalid critical path accepted')
   previous=recovery.sha(dst2.read_bytes())
   if run_critical(src2,dst2).returncode==0 or recovery.sha(dst2.read_bytes())!=previous:raise ValueError('critical path overwrite guard')
  if p.get('bidirectional_trace'):
   def run_trace(src,dst):return subprocess.run([sys.executable,'-X','utf8','-I',str(work/'launcher-trace.py')],input=str(src)+'\n'+str(dst)+'\n',text=True,encoding='utf8',errors='replace',cwd=work,env=env,capture_output=True,timeout=60)
   import random
   rng=random.Random(137)
   for idx in range(24):
    nodes=[f'L{i}' for i in range(8)];graph=[['lot',n,''] for n in nodes]
    graph.extend(['link',a,b] for a in nodes for b in nodes if a!=b and rng.randrange(5)==0)
    graph.extend([['focus',nodes[0],''],['focus',nodes[-1],'']]);rng.shuffle(graph)
    source=root/'trace.csv';target=root/f'trace-{idx}.csv';source.write_bytes(example_csv(TRACE_INPUT,graph));digest=recovery.sha(source.read_bytes())
    if run_trace(source,target).returncode:raise ValueError('trace graph failed')
    with target.open(encoding='utf8',newline='') as stream:
     reader=csv.reader(stream)
     if next(reader)!=TRACE_COLUMNS.split(','):raise ValueError('trace columns')
     trace_verify_rows(graph,list(reader))
    if recovery.sha(source.read_bytes())!=digest:raise ValueError('trace source changed')
   sample=root/'trace-exemple.csv'
   if run_trace(work/'TRACE-EXEMPLE-ENTREE.csv',sample).returncode:raise ValueError('trace example failed')
   with sample.open(encoding='utf-8-sig',newline='') as a,(work/'TRACE-EXEMPLE-RESULTAT.csv').open(encoding='utf-8-sig',newline='') as b:
    if list(csv.reader(a))!=list(csv.reader(b)):raise ValueError('trace example mismatch')
   if (work/'TRACE-MODELE.csv').read_bytes()!=example_csv(TRACE_INPUT,[]):raise ValueError('trace template mismatch')
   # 20 000 nodes in a chain, exact depth and witness, no recursion depth.
   n=20000;chain=root/'trace-long.csv';chain_result=root/'trace-long-result.csv';center=n//2
   chain.write_bytes(example_csv(TRACE_INPUT,[['link',f'L{i:05}',f'L{i+1:05}'] for i in range(n-1)]+[['focus',f'L{center:05}','']]))
   started=time.perf_counter()
   if run_trace(chain,chain_result).returncode:raise ValueError('trace chain failed')
   trace_customer_ms=round((time.perf_counter()-started)*1000)
   with chain_result.open(encoding='utf8',newline='') as stream:
    reader=csv.reader(stream)
    if next(reader)!=TRACE_COLUMNS.split(','):raise ValueError('trace chain columns')
    expected=[[f'L{center:05}','focus',f'L{center:05}','0','','no']]+[[f'L{center:05}','upstream',f'L{i:05}',str(center-i),f'L{i+1:05}','no'] for i in range(center-1,-1,-1)]+[[f'L{center:05}','downstream',f'L{i:05}',str(i-center),f'L{i-1:05}','no'] for i in range(center+1,n)]
    if list(reader)!=expected:raise ValueError('trace chain oracle mismatch')
   malformed=root/'trace-invalid.csv';badout=root/'trace-invalid-out.csv'
   for graph in ([['focus','absent','']],[['link','A','A'],['focus','A','']],[['lot','A','B'],['focus','A','']],[['link','A','＝1+1'],['focus','A','']]):
    malformed.write_bytes(example_csv(TRACE_INPUT,graph))
    if run_trace(malformed,badout).returncode==0 or badout.exists():raise ValueError('invalid trace accepted')
   old=recovery.sha(sample.read_bytes())
   if run_trace(work/'TRACE-EXEMPLE-ENTREE.csv',sample).returncode==0 or recovery.sha(sample.read_bytes())!=old:raise ValueError('trace overwrite guard')
  bad=root/'bad.csv';badout=root/'badout.csv'
  for variant in variants:
   write(bad,[variant]);r=run(bad,badout)
   if r.returncode==0 or badout.exists():raise ValueError('malformed row accepted')
  write(bad,[rows[0]]*100001);r=run(bad,badout)
  if r.returncode==0 or badout.exists():raise ValueError('input row cap')
  if 'kind' in p:
   if p['kind']=='pipeline':
    conflict=rows[0].copy();conflict[2]+=1;invalid=[rows[0],conflict]
   elif p['kind']=='allocation':invalid=[rows[0],rows[0]]
   else:
    invalid=[rows[0].copy()];invalid[0][0]=''
   write(bad,invalid);r=run(bad,badout)
   if r.returncode==0 or badout.exists():raise ValueError('invalid contract record accepted')
  if name=='INVOICE-INSTALLMENT-SCHEDULE':
   write(bad,[[f'B{i:04}',120,120,'2026-01-01',1] for i in range(1667)]);r=run(bad,badout)
   if r.returncode==0 or badout.exists():raise ValueError('output cap')
  return {'input_rows':len(rows),'expected_rows':len(oracle),'runtime_ms':ms,'checks':check_count(name,p),'candidate_sha256':recovery.sha(data),'windows':os.name=='nt','payment_enabled':False,**({'plan_customer_rows':100,'plan_customer_ms':plan_customer_ms} if p.get('promotion_plan') else {}),**({'critical_customer_rows':20000,'critical_customer_ms':critical_customer_ms} if p.get('critical_path') else {}),**({'trace_customer_rows':20000,'trace_customer_ms':trace_customer_ms} if p.get('bidirectional_trace') else {})}

def records(state):
 d=pilot.receipt_ledger(Path(state)/'legacy-titan-qualification.json',1)
 return d['products'] if d is not None else {}

def tick(state,checkout,settings,inspect,privacy):
 if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')=='true' or not control.enabled(settings,'inventory_and_publication'):return False
 state=Path(state).resolve();snap=control.resource_snapshot(state)
 if (snap.get('available_memory_bytes') or 0)<3*control.GIB or snap.get('disk_free_bytes',0)<2*control.GIB:return False
 ledger=state/'legacy-titan-qualification.json';loaded=pilot.receipt_ledger(ledger,1,allow_missing=True)
 if loaded is None:
  import logging
  logging.warning('FLUX packaging ledger unreadable; existing receipts preserved')
  return False
 status=loaded['products'];dest=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'legacy-titan-revisions');root=state/'output'/'utilities'
 if root.resolve()!=root:return False
 for name,p in sorted(profiles_for_state(state).items(),key=lambda item:('kind' in item[1],item[0])):
  sku=p['sku'];revision=revision_for(p);original=root/(sku+'.zip');out=keys.private_path(dest/(sku+'-'+revision+'.zip'));prior=status.get(name,{});now=int(time.time())
  if original.resolve()!=original or not original.is_file():continue
  pending=prior.get('upgrade_attempt',{})
  if isinstance(pending,dict) and pending.get('revision')==revision and 0<=now-pending.get('updated_at',0)<86400:continue
  if prior.get('status')=='review_required' and 0<=now-prior.get('updated_at',0)<86400:continue
  try:
   ident=pilot.identity(original)
   if not 0<ident[2]<=pilot.MAX_ARCHIVE:raise ValueError('archive bound')
   raw=original.read_bytes()
   if recovery.sha(raw)!=p['archive_sha256']:raise ValueError('source digest')
   if prior.get('status')=='technical_passed' and prior.get('candidate_revision','legacy-safe2')==revision and prior.get('original_sha256')==p['archive_sha256'] and out.is_file() and recovery.sha(keys.bounded(out,pilot.MAX_ARCHIVE))==prior.get('candidate_sha256'):continue
   with zipfile.ZipFile(io.BytesIO(raw)) as z:
    inspect(z);privacy(z);source=z.read('app.py')
   if not all(pilot.source_provenance(state,sku,source).values()):raise ValueError('admitted contract provenance')
   spec=dynamic.approved_spec(state,p) if 'kind' in p else None
   data=prepare(raw,name,inspect,privacy,spec,profile=p);proof=verify(data,name,inspect,privacy,spec,profile=p)
   if not proof['windows']:raise ValueError('Windows proof needed')
   if out.exists() and recovery.sha(keys.bounded(out,pilot.MAX_ARCHIVE))!=proof['candidate_sha256']:raise ValueError('version collision')
   if not out.exists():
    try:keys.secure_create(out,data)
    except FileExistsError:pass
   if recovery.sha(keys.bounded(out,pilot.MAX_ARCHIVE))!=proof['candidate_sha256'] or pilot.identity(original)!=ident or recovery.sha(original.read_bytes())!=p['archive_sha256']:raise ValueError('source or destination changed')
   status[name]={'status':'technical_passed','sku':sku,'original_sha256':p['archive_sha256'],'updated_at':now,**proof}
   if revision!='legacy-safe2':
    status[name]['candidate_revision']=revision
    previous=prior.get('previous_revision')
    if prior.get('status')=='technical_passed' and prior.get('candidate_revision','legacy-safe2')=='legacy-safe2':
     previous={k:v for k,v in prior.items() if k not in ('previous_revision','upgrade_attempt')}
    if isinstance(previous,dict):status[name]['previous_revision']=previous
  except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
   # Never erase a known earlier exact receipt or overwrite its archive.
   previous=prior if prior.get('status')=='technical_passed' and prior.get('candidate_revision','legacy-safe2')!=revision else prior.get('previous_revision')
   if revision!='legacy-safe2' and isinstance(previous,dict) and previous.get('status')=='technical_passed':
    status[name]={**previous,'upgrade_attempt':{'revision':revision,'updated_at':now,'error':type(exc).__name__}}
   else:status[name]={'status':'review_required','sku':sku,'updated_at':now,'error':type(exc).__name__}

  if pilot.write_receipt_ledger(ledger,1,status):return True
  import logging
  logging.warning('FLUX packaging ledger update withheld; existing receipts preserved')
  return False
 return False

def run_fair(state,checkout,settings,inspect,privacy):
 """One attempt maximum, two turns for existing heritage then one older TITAN."""
 import heritage_extended as extended
 state=Path(state).resolve();path=state/'heritage-quality-legacy-turn.json';saved=pilot.read(path,1024).get('turn',0)
 turn=saved if type(saved) is int and saved in (0,1,2) else 0
 actions=(tick,extended.run_fair) if turn==2 else (extended.run_fair,tick)
 for action in actions:
  if action(state,checkout,settings,inspect,privacy):
   control.atomic_json(path,{'turn':(turn+1)%3});return True
 return False

def verified_receipts(state,profiles=None):
 state=Path(state).resolve();data=records(state)
 profiles=profiles_for_state(state) if profiles is None else profiles
 if not data:return []
 target=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'legacy-titan-revisions');root=state/'output'/'utilities';receipts=[]
 if root.resolve()!=root:return []
 for name,p in profiles.items():
  active=data.get(name,{})
  # If an upgraded archive cannot be re-read, retain only the old exact
  # receipt when its independent digest still matches the immutable file.
  versions=[active]
  if isinstance(active,dict) and isinstance(active.get('previous_revision'),dict):versions.append(active['previous_revision'])
  for q in versions:
   try:
    if q.get('status')!='technical_passed' or q.get('windows') is not True or q.get('payment_enabled') is not False or q.get('sku')!=p['sku'] or q.get('original_sha256')!=p['archive_sha256']:continue
    revision=q.get('candidate_revision','legacy-safe2')
    if (q.get('input_rows'),q.get('expected_rows'),q.get('checks'))!=revision_scope(name,p,revision):continue
    if type(q.get('runtime_ms')) is not int or not 0<=q['runtime_ms']<=1000000:continue
    src=root/(p['sku']+'.zip');out=target/(p['sku']+'-'+revision+'.zip')
    if src.resolve()!=src or not src.is_file() or not 0<src.stat().st_size<=pilot.MAX_ARCHIVE or recovery.sha(src.read_bytes())!=p['archive_sha256']:continue
    if recovery.sha(keys.bounded(out,pilot.MAX_ARCHIVE))!=q['candidate_sha256']:continue
    receipts.append([name,p['sku'],p['archive_sha256'],q['candidate_sha256'],q['input_rows'],q['expected_rows'],q['runtime_ms'],q['checks']]);break
   except (OSError,ValueError,TypeError,KeyError,AttributeError):continue
 return receipts

def snapshot(state,now):
 data=records(state)
 if not data:return None
 profiles=profiles_for_state(state);receipts=verified_receipts(state,profiles)
 recent=next((r for r in receipts if (r[0] not in PROFILES or profiles[r[0]].get('revision') in ('legacy-fast3','legacy-pro3')) and r[4]==profiles[r[0]]['input_rows'] and 0<=now-data[r[0]].get('updated_at',0)<1800),None)
 report={'v':1,'kind':'legacy_titan_qualification','t':int(now),'passed':len(receipts),'expected':len(profiles),'review':sum(name in profiles and isinstance(x,dict) and x.get('status')=='review_required' for name,x in data.items()),'receipt':recent or (receipts[int(now//900)%len(receipts)] if receipts else None)}
 if any(isinstance(x,dict) and isinstance(x.get('upgrade_attempt'),dict) for x in data.values()):report['upgrade_pending']=True
 return report

def valid_revision(sku,digest,proof):
 if not isinstance(proof,dict) or set(proof)!={'kind','version','original_sha256','candidate_sha256','input_rows','output_rows','runtime_ms','checks','availability'}:return False
 profile=next(((name,p) for name,p in PROFILES.items() if p['sku']==sku and p['archive_sha256']==digest),None)
 if profile is None:return False
 name,p=profile
 return (proof['kind']=='independent_windows_upgrade' and revision_scope(name,p,proof['version']) is not None and proof['availability']=='private_candidate' and proof['original_sha256']==digest and isinstance(proof['candidate_sha256'],str) and re.fullmatch(r'[a-f0-9]{64}',proof['candidate_sha256']) is not None and proof['candidate_sha256']!=digest and (proof['input_rows'],proof['output_rows'],proof['checks'])==revision_scope(name,p,proof['version']) and type(proof['runtime_ms']) is int and 0<=proof['runtime_ms']<=1000000)

def private_encryption_candidates(state,staging):
 # Reuse the exact locally verified revisions, separately from the transfer
 # manifest. A versioned candidate is never implicitly a commercial release.
 target=keys.private_path(Path(staging).parent/'legacy-titan-revisions')
 candidates=[]
 profiles=profiles_for_state(state)
 for name,sku,orig,digest,inputs,outputs,ms,checks in verified_receipts(state,profiles):
  p=profiles[name]
  revision=next((v for v in (revision_for(p),'legacy-safe2') if revision_scope(name,p,v)==(inputs,outputs,checks)),None)
  if revision is None or digest==orig:continue
  path=keys.private_path(target/(sku+'-'+revision+'.zip'))
  candidates.append((sku,revision,digest,path))
 return candidates

def attach_revisions(products,state):
 revisions={sku:{'kind':'independent_windows_upgrade','version':next(v for v in (revision_for(PROFILES[name]),'legacy-safe2') if revision_scope(name,PROFILES[name],v)==(inputs,outputs,checks)),'original_sha256':orig,'candidate_sha256':candidate,'input_rows':inputs,'output_rows':outputs,'runtime_ms':ms,'checks':checks,'availability':'private_candidate'} for name,sku,orig,candidate,inputs,outputs,ms,checks in verified_receipts(state) if name in PROFILES}
 return [{**p,'qualified_revision':revisions[p['sku']]} if p.get('sku') in revisions and p.get('payment_enabled') is False and p.get('status')=='fixture_tested' and valid_revision(p['sku'],p.get('sha256'),revisions[p['sku']]) else p for p in products]

