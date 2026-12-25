"""Offline Make Code callable editions of exact curated TITAN engines.

The paid Make runtime is never contacted. A design is not an import-verified
blueprint, a live Make test, or a separately counted business system.
"""
import csv,hashlib,io,json,re,zipfile
from pathlib import Path
# These are bounded, pure local curated computations with independent oracles.
WORKFLOWS={
 'DELIVERY-EXACT-TIME-WINDOW-ROUTE':('delivery_exact',6760),
 'WOOD-LINEAR-CUT-PLAN-EXACT':('cut_exact',340),
 'LOGISTICS-EXACT-LOT-COST-PLAN':('lot_cost_exact',12100),
 'WORKSHOP-EXACT-WEIGHTED-TARDINESS':('workshop_exact',280),
}
MAX_JSON=4*1024**2

def approved_contracts(db):
    import titan_innovation
    titan_innovation.init(db);result={}
    for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved'"):
        spec=json.loads(raw);name=spec.get('workflow')
        if spec!={'kind':'curated','workflow':name} or name not in WORKFLOWS:continue
        digest=hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        if key!=digest:continue
        result['FLUX-PY-INNOV-'+key.upper()]=spec
    return result

def base_proof(state,base,contract):
    from pilot_qualification import PRODUCT_PROFILES,resolve_profile,read,STRESS_REVISION,PRODUCT_QUALITY_REVISION
    name=contract.get('workflow')
    if contract!={'kind':'curated','workflow':name} or name not in WORKFLOWS:return None
    definition=next((x for x in PRODUCT_PROFILES if x[1]==name and 'FLUX-PY-INNOV-'+x[2]==base),None)
    if definition is None:return None
    resolved=resolve_profile(state,definition)
    if resolved is None:return None
    digest=resolved[3];state=Path(state).resolve()
    for filename,revision in (('product-qualification.json',PRODUCT_QUALITY_REVISION),('product-stress.json',STRESS_REVISION)):
        doc=read(state/filename,65536)
        q=doc.get('products',{}).get(definition[0],{}) if doc.get('revision')==revision and isinstance(doc.get('products'),dict) else {}
        if not isinstance(q,dict) or q.get('sku')!=base or q.get('sha256')!=digest or q.get('status')!='technical_passed' or q.get('windows') is not True or q.get('payment_enabled') is not False or q.get('checks')!=6:return None
    source=state/'output'/'utilities'/(base+'.zip')
    try:
        if source.resolve()!=source or not source.is_file() or source.stat().st_size>4*1024**2 or hashlib.sha256(source.read_bytes()).hexdigest()!=digest:return None
        import build_utilities
        h,c,f,e,b=build_utilities.CURATED_WORKFLOWS[name]
        with zipfile.ZipFile(source) as z:
            if z.read('app.py')!=build_utilities.source(h,c,b).encode('utf8') or z.read('example.csv')!=(h+'\n'+f).encode('utf8'):return None
    except (OSError,ValueError,KeyError,zipfile.BadZipFile):return None
    return digest

def code_snippet(contract):
    import build_utilities
    name=contract['workflow'];_,max_rows=WORKFLOWS[name];header,columns,fixture,expected,body=build_utilities.CURATED_WORKFLOWS[name]
    # The code is derived from exact trusted compiler source, never model or
    # customer code. Digital input is JSON only; there are no filesystem/HTTP calls.
    prefix='''import json
from unicodedata import normalize

if not isinstance(input,dict) or set(input)!={'payload_json'}:raise ValueError('payload_json required')
payload=input['payload_json']
if not isinstance(payload,str) or len(payload.encode('utf8'))>4194304:raise ValueError('payload too large or not text')
def pairs(items):
    out={}
    for k,v in items:
        if k in out:raise ValueError('duplicate JSON key')
        out[k]=v
    return out
def bad_constant(v):raise ValueError('non-finite JSON')
def integer(s):
    n=int(s)
    if not 0<=n<=10**12:raise ValueError('integer outside supported bounds')
    return n
source=json.loads(payload,object_pairs_hook=pairs,parse_constant=bad_constant)
if not isinstance(source,list) or not 1<=len(source)<=MAX_ROWS:raise ValueError('invalid row count')
rows=[]
for row in source:
    if not isinstance(row,dict) or set(row)!=set(HEADER):raise ValueError('invalid columns')
    normalized={}
    for k,v in row.items():
        if type(v) not in (int,str):raise ValueError('unsupported value type')
        if type(v) is int and not 0<=v<=10**12:raise ValueError('integer outside supported bounds')
        s=str(v)
        if len(s)>200 or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in s):raise ValueError('unsafe text')
        if normalize('NFKC',s).lstrip().startswith(('=','+','-','@')):raise ValueError('unsafe formula input')
        normalized[k]=s
    rows.append(normalized)
out=[]
'''.replace('MAX_ROWS',str(max_rows)).replace('HEADER',repr(header.split(',')))
    suffix='''
if len(out)>200000:raise ValueError('output bound')
if any(len(r)!=len(OUTPUT) for r in out):raise ValueError('output shape')
result=[]
for row in out:
    cooked=[]
    for v in row:
        cell=str(v)
        if len(cell)>200 or any(ord(c)<32 or ord(c)==127 or 0xD800<=ord(c)<=0xDFFF for c in cell):raise ValueError('unsafe output')
        if normalize('NFKC',cell).lstrip().startswith(('=','+','-','@')):raise ValueError('unsafe formula output')
        cooked.append(cell)
    result.append(cooked)
encoded=json.dumps({'columns':OUTPUT,'rows':result},ensure_ascii=False,separators=(',',':'),allow_nan=False)
if len(encoded.encode('utf8'))>4194304:raise ValueError('output too large')
return {'result_json':encoded}
'''.replace('OUTPUT',repr(columns.split(',')))
    return prefix+body.strip()+'\n'+suffix

def scenario_design(base,contract):
    code=code_snippet(contract)
    return {'name':'LEVIF FLUX '+contract['workflow']+' — calcul métier appelable','autoActivate':False,'scheduling':{'type':'on-demand'},
      'interface':{'input':[{'name':'payload_json','type':'text','label':'Tableau JSON de lignes conformes au modèle','required':True}],
                   'output':[{'name':'result_json','type':'text','label':'Rapport JSON de calcul local'}]},
      'modules':[{'id':1,'module':'scenario-service:StartSubscenario','version':2,'root':'main','config':{}},
                 {'id':2,'module':'code:ExecuteCode','version':1,'follows':1,'config':{'mapper':{'language':'python','inputFormat':'editor','codeEditorPython':code,'input':[{'name':'payload_json','value':'{{1.payload_json}}'}]}}},
                 {'id':3,'module':'scenario-service:ReturnData','version':2,'follows':2,'config':{'mapper':{'result_json':'{{2.result.result_json}}'}}}],
      'scope':{'base_sku':base,'make_import_verified':False,'make_execution_verified':False,'requires_paid_make_plan':True}}

def simulate(design,base,contract,payload):
    # Exact design equality before compiling only repository-owned specimen;
    # never run arbitrary code from a customer's uploaded scenario.
    import textwrap
    if design!=scenario_design(base,contract):raise ValueError('unrecognized scenario design')
    code=design['modules'][1]['config']['mapper']['codeEditorPython'];namespace={}
    exec(compile('def run_code(input):\n'+textwrap.indent(code,'    '),'trusted-editor-fixture','exec'),namespace)
    r=namespace['run_code']({'payload_json':payload})
    if not isinstance(r,dict) or set(r)!={'result_json'} or not isinstance(r['result_json'],str):raise ValueError('invalid result bundle')
    return json.loads(r['result_json'])

def encode_input(header,rows):return json.dumps([dict(zip(header.split(','),map(str,r))) for r in rows],ensure_ascii=False,separators=(',',':'))

def expected_result(columns,rows):return {'columns':columns.split(','),'rows':[[str(v) for v in r] for r in rows]}

def code_edition_members(base,contract,digest):
    import build_utilities
    if not re.fullmatch(r'[a-f0-9]{64}',digest):raise ValueError('invalid original digest')
    name=contract['workflow'];h,c,f,e,b=build_utilities.CURATED_WORKFLOWS[name]
    rows=list(csv.reader(io.StringIO(f)));payload=encode_input(h,rows);want=expected_result(c,e);design=scenario_design(base,contract)
    if simulate(design,base,contract,payload)!=want:raise ValueError('offline code fixture mismatch')
    files={'scenario-design.json':json.dumps(design,ensure_ascii=False,indent=2),'MAKE-CODE-PYTHON.txt':code_snippet(contract),'EXEMPLE-ENTREE.json':payload,'EXEMPLE-RESULTAT.json':json.dumps(want,ensure_ascii=False,indent=2),
      'FLUX-FILIATION.json':json.dumps({'base_sku':base,'original_sha256':digest,'compiler_sha256':hashlib.sha256(build_utilities.source(h,c,b).encode('utf8')).hexdigest(),'edition':'Make','make_import_verified':False,'make_execution_verified':False,'payment_enabled':False},sort_keys=True),
      'GUIDE-MAKE-FR.txt':('LEVIF FLUX — édition Make du moteur '+name+'\n'+build_utilities.PROFESSION_WORKFLOW_GUIDES[name][1]+'\nCréer un scénario à la demande non actif dans un espace de recette autorisé. Définir une entrée texte payload_json et une sortie texte result_json. Ajouter Start scenario, Make Code / Run code en Python / Code Editor, coller MAKE-CODE-PYTHON.txt, mapper la variable payload_json depuis Start scenario, puis Return output et mapper la propriété result_json du résultat. scenario-design.json est un plan de configuration et non un blueprint importable garanti. Vérifier le mapping effectivement proposé par Make. EXEMPLE-ENTREE.json et EXEMPLE-RESULTAT.json sont les données de recette. Ne pas déclencher avant autorisation de vos crédits : Make Code nécessite un forfait payant et la documentation officielle indique deux crédits par seconde de code. Aucune connexion externe, action, fichier ou planification automatique. Le calcul Make est testé localement hors ligne, import et exécution sur Make non vérifiés. Ne pas commercialiser comme scénario validé avant recette réelle. https://apps.make.com/code et https://help.make.com/scenario-inputs-and-outputs.\n')}
    return {k:v.encode('utf8') for k,v in files.items()}

def verify_code_edition(path,base,contract,digest,stress=False):
    expected=code_edition_members(base,contract,digest)
    with zipfile.ZipFile(path) as z:
        if z.testzip() or sorted(z.namelist())!=sorted(expected) or any(z.read(k)!=v for k,v in expected.items()):raise ValueError('unrecognized code edition')
    if stress:
        import pilot_qualification,build_utilities
        name,max_rows=WORKFLOWS[contract['workflow']];h,c,f,e,b=build_utilities.CURATED_WORKFLOWS[contract['workflow']];design=scenario_design(base,contract)
        for scale in (1,4):
            rows,oracle=pilot_qualification.independent_workload(name,scale)
            if len(rows)>max_rows or simulate(design,base,contract,encode_input(h,rows))!=expected_result(c,oracle):raise ValueError('independent code workload mismatch')
        original=json.loads(expected['EXEMPLE-ENTREE.json']);first=original[0]
        invalid=['[{"x":1,"x":2}]','[NaN]',json.dumps([{'wrong':1}]),json.dumps([first,first]),json.dumps([{**first,next(iter(first)):'=1+1'}]),json.dumps([{**first,next(iter(first)):'x\x7f'}])]
        for value in invalid:
            try:simulate(design,base,contract,value)
            except (ValueError,TypeError,KeyError):continue
            raise ValueError('invalid code input accepted')
    return ['exact_scenario_design','exact_compiler_source','offline_fixture','no_connections']
