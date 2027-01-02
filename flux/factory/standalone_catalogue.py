"""Isolated test of a reusable, typed and source-bound static web capability.

No market demand, commercial approval, domain coverage, or production is claimed.
All configurations share one canonical functional identity.
"""
import hashlib,json,re,pathlib,html
CONTRACT={"schema":1,"capability":"catalogue_browse","input":"declared_catalogue","functions":["search_normalized_text","filter_category","filter_declared_availability","paginate_stable","show_details"],"network":False,"checkout":False}
IDENTITY=hashlib.sha256(json.dumps(CONTRACT,sort_keys=True,separators=(',',':')).encode()).hexdigest()
DEF={"schema":1,"draft":True,"brand":"EXEMPLE FICTIF – catalogue","items":[{"id":"P1","name":"Échantillon bleu","category":"Accessoires","description":"Description de démonstration.","availability":"available"},{"id":"P2","name":"Échantillon rouge","category":"Accessoires","description":"Description de démonstration.","availability":"unavailable"},{"id":"P3","name":"Produit crème","category":"Décoration","description":"Description de démonstration.","availability":"unknown"}]}
IDENT=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,47}')
def text(v,n,empty=False):
    if not isinstance(v,str) or len(v)>n or v!=v.strip() or (not empty and not v) or any(ord(c)<32 or ord(c)==127 for c in v):raise ValueError("Texte invalide")
    return v
def validate(c):
    if not isinstance(c,dict) or set(c)!={"schema","draft","brand","items"} or type(c["schema"]) is not int or c["schema"]!=1 or type(c["draft"]) is not bool:raise ValueError("Configuration invalide")
    text(c["brand"],80)
    if not c["draft"] and c["brand"].casefold().startswith("exemple fictif"):raise ValueError("Identité fictive non publiable")
    if not isinstance(c["items"],list) or not 1<=len(c["items"])<=1000:raise ValueError("1 à 1000 articles attendus")
    seen=set()
    for r in c["items"]:
        if not isinstance(r,dict) or set(r)!={"id","name","category","description","availability"} or not isinstance(r["id"],str) or not IDENT.fullmatch(r["id"]) or r["id"] in seen:raise ValueError("Identifiant invalide ou dupliqué")
        seen.add(r["id"]);text(r["name"],100);text(r["category"],60);text(r["description"],500,True)
        if r["availability"] not in ("available","unavailable","unknown"):raise ValueError("Disponibilité non déclarée")
    if len(json.dumps(c,ensure_ascii=False).encode())>1_000_000:raise ValueError("Taille catalogue limitée")
    return c
def source_candidates(taxonomy):
    """Only explicit parent service evidence. No generic 'location'→property rule."""
    path=pathlib.Path(taxonomy)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>8_000_000:raise ValueError("Source invalide")
    raw=path.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    if sha!="21d7614ea0602e944199a7bba22d82f4d0b4ebf61803786bba4033a2bf450ce3":raise ValueError("Snapshot à revoir avant adoption")
    data=json.loads(raw)
    if data["version"]!=2 or len(data["domains"])!=15214:raise ValueError("Source inattendue")
    rows=data["domains"];out=[]
    # Restrict to explicit affirmations in a parent contract, never auto-promote
    # a derivative keyword match, including 'location audio'→property.
    approved=re.compile(r"(?:Catalogue (?:floral et commandes|formations et inscriptions)|Site professionnel : Vente à distance sur catalogue (?:général|spécialisé))")
    for r in rows:
        if r.get("source")=="derived-web-use-case":continue
        if not isinstance(r.get("web"),str) or not approved.fullmatch(r["web"]):continue
        # Partial compatibility, not a fully satisfied business need.
        out.append({"domain_id":r["id"],"source_web":r["web"],"source_sha256":sha,"source_code":r.get("source_code"),"contract":IDENTITY,"coverage":"browse_component_only","market_demand_verified":False})
    return out
STYLE="""*{box-sizing:border-box}body{font-family:system-ui,sans-serif;max-width:1000px;margin:auto;padding:16px;background:#fff;color:#152136}header{border-bottom:1px solid #c7d4e5}h1{font-size:clamp(1.7rem,5vw,2.4rem)}form{display:flex;flex-wrap:wrap;gap:12px;padding:12px 0}label{display:flex;flex-direction:column;gap:6px;min-width:140px}input,select,button{padding:10px;font:inherit;border:1px solid #607188;border-radius:6px;min-height:44px}button{background:#e8eef9;color:#142a4f;cursor:pointer}button:disabled{opacity:.5}button:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #bc6900}#items{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,225px),1fr));gap:12px;list-style:none;padding:0}article{border:1px solid #b4c0d0;border-radius:12px;padding:16px;overflow-wrap:anywhere}summary{cursor:pointer;min-height:44px;padding:10px 0}nav{display:flex;gap:12px;align-items:center}#draft{background:#ffefb0;padding:10px}.note{font-size:.9rem;color:#35455a}"""
JS=r"""'use strict';
const cfg=JSON.parse(document.getElementById('catalog').textContent);
const $=id=>document.getElementById(id);
const norm=s=>s.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().trim();
const labels={available:'Disponible (déclaré)',unavailable:'Indisponible (déclaré)',unknown:'Disponibilité non renseignée'};
const rows=cfg.items.slice().sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
$('brand').textContent=cfg.brand;
$('draft').hidden=!cfg.draft;
for(const c of [...new Set(rows.map(r=>r.category))].sort()){const o=document.createElement('option');o.value=c;o.textContent=c;$('category').append(o);}
let page=0, size=12;
function selection(){const words=norm($('search').value).split(/\s+/).filter(Boolean);return rows.filter(r=>(!$('category').value||r.category===$('category').value)&&(!$('availability').value||r.availability===$('availability').value)&&words.every(w=>norm([r.name,r.description,r.category].join(' ')).includes(w)));}
function render(reset=false){if(reset)page=0;const filtered=selection();const total=filtered.length;page=Math.max(0,Math.min(page,Math.max(0,Math.ceil(total/size)-1)));$('items').replaceChildren();for(const r of filtered.slice(page*size,(page+1)*size)){const li=document.createElement('li'),a=document.createElement('article'),h=document.createElement('h2'),tag=document.createElement('p'),d=document.createElement('details'),s=document.createElement('summary'),p=document.createElement('p');h.textContent=r.name;tag.textContent=r.category+' · '+labels[r.availability];s.textContent='Détails';p.textContent=r.description||'Aucune description renseignée.';d.append(s,p);a.append(h,tag,d);li.append(a);$('items').append(li);}
$('status').textContent=total+' article(s) trouvé(s)';$('empty').hidden=total!==0;$('page').textContent=total?'Page '+(page+1)+' / '+Math.ceil(total/size):'Aucun résultat';$('prev').disabled=page===0;$('next').disabled=(page+1)*size>=total;}
for(const id of ['search','category','availability'])$(id).addEventListener('input',()=>render(true));
$('form').addEventListener('submit',e=>{e.preventDefault();render(true)});
$('reset-filters').addEventListener('click',()=>{$('form').reset();render(true)});
$('prev').addEventListener('click',()=>{page--;render()});$('next').addEventListener('click',()=>{page++;render()});render();
"""
def compile_site(c):
    validate(c)
    raw=json.dumps(c,ensure_ascii=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    # CSP hash permits only the known compiler script; no network or dynamic code.
    import base64
    digest=base64.b64encode(hashlib.sha256(JS.encode()).digest()).decode()
    style_digest=base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
    csp="default-src 'none'; script-src 'sha256-"+digest+"'; style-src 'sha256-"+style_digest+"'; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'"
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="{html.escape(csp,quote=False)}"><title>Catalogue local</title><style>{STYLE}</style></head><body><header><h1 id="brand"></h1><p id="draft" hidden>Exemple fictif à configurer avant publication.</p><p class="note">Informations déclarées par le professionnel, sans commande ni paiement. La disponibilité n'est pas actualisée en direct.</p></header><main><form id="form"><label>Recherche<input id="search" type="search" maxlength="100"></label><label>Catégorie<select id="category"><option value="">Toutes</option></select></label><label>Disponibilité<select id="availability"><option value="">Toutes</option><option value="available">Disponible</option><option value="unavailable">Indisponible</option><option value="unknown">Non renseignée</option></select></label><button id="reset-filters" type="button">Réinitialiser</button></form><p id="status" role="status" aria-live="polite"></p><p id="empty" hidden>Aucun article ne correspond à la recherche.</p><ul id="items"></ul><nav aria-label="Pagination"><button id="prev" type="button">Précédent</button><span id="page"></span><button id="next" type="button">Suivant</button></nav></main><script type="application/json" id="catalog">{raw}</script><script>{JS}</script></body></html>"""
def write_site(config,output):
    output=pathlib.Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x",encoding="utf-8") as f:f.write(compile_site(config))
    return output
if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument("config",type=pathlib.Path);ap.add_argument("output",type=pathlib.Path);a=ap.parse_args()
    if a.config.stat().st_size>1_000_000:raise SystemExit("Configuration trop volumineuse")
    write_site(json.loads(a.config.read_bytes()),a.output)

# Buyer-side configuration is packaging of the SAME visitor capability, not a
# separate product identity. File export only; no external store or checkout.
CONFIG_JS=r"""'use strict';
const $=id=>document.getElementById(id);
const keys=(o,k)=>o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).length===k.length&&k.every(x=>Object.hasOwn(o,x));
const text=(s,n,empty=false)=>typeof s==='string'&&s.length<=n&&s===s.trim()&&(empty||s.length>0)&&!/[\u0000-\u001f\u007f]/.test(s);
function normalize(raw){
 if(typeof raw!=='string'||new TextEncoder().encode(raw).length>1000000)throw Error('Configuration trop volumineuse.');
 const c=JSON.parse(raw);
 if(!keys(c,['schema','draft','brand','items'])||c.schema!==1||typeof c.draft!=='boolean'||!text(c.brand,80)||!Array.isArray(c.items)||c.items.length<1||c.items.length>1000)throw Error('Configuration invalide.');
 const seen=new Set();
 for(const r of c.items){
  if(!keys(r,['id','name','category','description','availability'])||typeof r.id!=='string'||!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,47}$/.test(r.id)||seen.has(r.id)||!text(r.name,100)||!text(r.category,60)||!text(r.description,500,true)||!['available','unavailable','unknown'].includes(r.availability))throw Error('Article invalide ou dupliqué.');
  seen.add(r.id);
 }
 return c;
}
function download(name,data,type){const u=URL.createObjectURL(new Blob([data],{type})),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
function checked(){if(!$('confirm').checked)throw Error('Confirmez votre identité et les informations déclarées.');const c=normalize($('config').value);if(/^exemple fictif/i.test(c.brand))throw Error('Remplacez l’identité fictive.');return {...c,draft:false};}
$('config').value=JSON.stringify(JSON.parse($('example-data').textContent),null,2);
$('config').addEventListener('input',()=>{$('confirm').checked=false;$('status').textContent='Configuration modifiée. Vérifiez puis confirmez.';});
$('verify').addEventListener('click',()=>{try{const c=normalize($('config').value);$('status').textContent=c.items.length+' article(s) valide(s).';}catch(e){$('status').textContent='Invalide : '+e.message;}});
$('export-config').addEventListener('click',()=>{try{const c=normalize($('config').value);download('catalogue-config.json',JSON.stringify(c,null,2),'application/json');$('status').textContent='Configuration locale exportée.';}catch(e){$('status').textContent='Invalide : '+e.message;}});
$('build-site').addEventListener('click',()=>{try{
 const c=checked();const marker='__FLUX_'+'CATALOGUE_DATA__';
 const base=new TextDecoder().decode(Uint8Array.from(atob('__TEMPLATE_BASE64__'),x=>x.charCodeAt(0)));
 if(base.split(marker).length!==2)throw Error('Modèle invalide.');
 const raw=JSON.stringify(c).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026');
 download('index.html',base.replace(marker,()=>raw),'text/html;charset=utf-8');$('status').textContent='Site exporté. Vérifiez-le avant hébergement.';
 }catch(e){$('status').textContent='Invalide : '+e.message;}});
"""
def compile_configurator():
    import base64
    marker='__FLUX_CATALOGUE_DATA__'
    html_site=compile_site(DEF)
    raw=json.dumps(DEF,ensure_ascii=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    if html_site.count(raw)!=1:raise ValueError("configuration marker mismatch")
    template=html_site.replace(raw,marker,1)
    script=CONFIG_JS.replace('__TEMPLATE_BASE64__',base64.b64encode(template.encode()).decode())
    digest=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    style=STYLE+"textarea{width:100%;height:380px;padding:12px;font-family:monospace;font-size:14px}.bar{display:flex;flex-wrap:wrap;gap:8px}"
    style_digest=base64.b64encode(hashlib.sha256(style.encode()).digest()).decode()
    csp="default-src 'none'; script-src 'sha256-"+digest+"'; style-src 'sha256-"+style_digest+"'; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'"
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="{html.escape(csp,quote=False)}"><title>Configuration de votre catalogue</title><style>{style}</style></head><body><main><h1>Configurer mon catalogue</h1><p>Modifiez la configuration fictive. Les données restent sur votre appareil. Le site exporté ne transmet ni commande ni paiement ; la disponibilité est déclarée, non synchronisée.</p><label for="config">Configuration JSON (exemple modifiable)</label><textarea id="config" spellcheck="false"></textarea><p><label><input id="confirm" type="checkbox">Je confirme l'identité et les informations réelles de mon catalogue.</label></p><div class="bar"><button id="verify" type="button">Vérifier</button><button id="export-config" type="button">Sauvegarder JSON</button><button id="build-site" type="button">Créer mon index.html</button></div><p id="status" role="status" aria-live="polite"></p></main><script type="application/json" id="example-data">{raw}</script><script>{script}</script></body></html>"""

def package_members():
    guide=("LEVIF FLUX — Catalogue consultable configurable\n"
           "Décompressez l’archive. Ouvrez CONFIGURER.html ou START.bat. Modifiez le JSON exemple : identité, 1 à 1000 articles, catégorie, description et disponibilité déclarée. "
           "Les identifiants doivent être uniques. Vérifiez, confirmez les données et générez index.html. "
           "Seul l’index.html exporté doit être hébergé. La configuration et le configurateur restent locaux. "
           "Le visiteur peut rechercher, filtrer, parcourir les résultats et consulter les détails. Aucune commande, paiement, formulaire transmis ni connexion à un stock réel. "
           "Exemple fictif, validation métier et commerciale à compléter ; aucun hébergement inclus.\n")
    return {'index.html':compile_site(DEF).encode('utf-8'),'CONFIGURER.html':compile_configurator().encode('utf-8'),'GUIDE-FR.txt':guide.encode('utf-8'),'CONFIG-EXEMPLE.json':json.dumps(DEF,ensure_ascii=False,indent=2).encode('utf-8'),'START.bat':b'@echo off\r\nstart "" "%~dp0CONFIGURER.html"\r\n'}
def build_zip(output):
    import zipfile
    output=pathlib.Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    members=package_members()
    # Fixed ZIP metadata and uncompressed bytes: independent of OS and zlib.
    with zipfile.ZipFile(output,'x',zipfile.ZIP_STORED) as z:
        for name,data in sorted(members.items()):
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.create_system=0;info.external_attr=0x20;z.writestr(info,data)
    return output
def verify_zip(output):
    import zipfile
    members=package_members()
    with zipfile.ZipFile(output) as z:
        if sorted(z.namelist())!=sorted(members) or any(z.read(k)!=v for k,v in members.items()) or z.testzip():raise ValueError('archive mismatch')
    return hashlib.sha256(pathlib.Path(output).read_bytes()).hexdigest()

# TITAN native admission adapter. The browser-tested package bytes remain exact.
BENCH_IDENTITY=IDENTITY
KIND='catalogue_browse'
CONTRACT={'kind':KIND}
CANONICAL=json.dumps(CONTRACT,sort_keys=True,separators=(',',':'))
IDENTITY=hashlib.sha256(CANONICAL.encode()).hexdigest()
SKU='FLUX-WEB-INNOV-'+IDENTITY.upper()
GENERATOR='standalone_catalogue'
DIRECTORY='standalone-sites'
VALIDATOR='catalogue-browse-v5-node-exact-1'
TITLE='Site de catalogue consultable et filtrable'
DESCRIPTION='Configurer un catalogue local puis générer un site autonome : recherche, filtres, pagination et détails de produits déclarés. Aucun paiement, commande, transmission ni synchronisation de stock.'
INPUTS=['declared_catalogue','query','category','declared_availability']
OUTPUTS=['configured_index_html','filtered_sorted_items','page','item_details']
CHECKS=['exact_archive','local_csp','static_control_labels','strict_catalogue_config','normalized_search','category_filter','availability_filter','stable_pagination','literal_text','reset','draft_editor']
CASES=11
SOURCE_SHA='21d7614ea0602e944199a7bba22d82f4d0b4ebf61803786bba4033a2bf450ce3'
SOURCE_ROW_SHA='fa793b3bb7336655ac705f906f1e2f31e2525ab22fd82d7d17459dd686bdf7b6'
SOURCE_ROW=('fleuriste','Catalogue floral et commandes',SOURCE_SHA,'browse_component_only',IDENTITY,SOURCE_ROW_SHA)
DEFAULT_ROOT=pathlib.Path(__file__).resolve().parents[2]

# Only cache a previously verified content digest, never a path or timestamp.
# Rehash the actual file on each check; unchanged source needs no JSON expansion.
_VERIFIED_SOURCE_DIGEST=None

def source_snapshot(root=DEFAULT_ROOT):
    """Re-read actual source; a database receipt alone cannot establish provenance.
    The original reviewed digest binds the complete source. Additive updates
    require the exact reviewed row once per content digest, within a RAM bound.
    """
    global _VERIFIED_SOURCE_DIGEST
    # Current reviewed site partitions are an independent exact source. Older
    # installs/fixtures without a manifest retain the original monolithic path.
    sidecar=pathlib.Path(root)/'flux/titan-next/web-domain-manifest-v1.json'
    if sidecar.exists() or sidecar.is_symlink():
        import titan_web_domain_index
        return titan_web_domain_index.source_snapshot(root)
    path=pathlib.Path(root)/'flux/titan-next/taxonomy.json'
    try:
        if path.is_symlink() or not path.is_file() or not 0<path.stat().st_size<=16_000_000:return None
        h=hashlib.sha256();size=0
        with path.open('rb') as f:
            for block in iter(lambda:f.read(128*1024),b''):
                size+=len(block)
                if size>16_000_000:return None
                h.update(block)
        fingerprint=h.hexdigest()
        if fingerprint in (SOURCE_SHA,_VERIFIED_SOURCE_DIGEST):return fingerprint
        raw=path.read_bytes()
        if len(raw)>16_000_000 or hashlib.sha256(raw).hexdigest()!=fingerprint:return None
        doc=json.loads(raw)
        if doc.get('version')!=2 or not isinstance(doc.get('domains'),list):return None
        rows=[r for r in doc['domains'] if isinstance(r,dict) and r.get('id')=='fleuriste']
        if len(rows)!=1:return None
        digest=hashlib.sha256(json.dumps(rows[0],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
        if digest!=SOURCE_ROW_SHA:return None
        _VERIFIED_SOURCE_DIGEST=fingerprint
        return fingerprint
    except (OSError,ValueError,TypeError,KeyError):return None

def compile_spec(spec):
    if spec not in ({},CONTRACT):raise ValueError('invalid catalogue contract')
    return package_members()

def version(members=None):
    if members is None:members=compile_spec(CONTRACT)
    return hashlib.sha256(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in sorted(members.items())},sort_keys=True,separators=(',',':')).encode()).hexdigest()

def task_spec():
    return {'generator':GENERATOR,'generator_version':version(),'functional_contract':CANONICAL,'inputs':INPUTS,'outputs':OUTPUTS,'acceptance_tests':CHECKS}

def build(output,sku=SKU):
    if sku!=SKU:raise ValueError('invalid catalogue SKU')
    return build_zip(pathlib.Path(output)/(sku+'.zip'))

def review_context():
    return {'operation':DESCRIPTION,'inputs':INPUTS,'outputs':OUTPUTS,'workflow':'Fleuriste: composant consultation uniquement; les commandes restent hors contrat.'}

def admit(db,root):
    """One exact, source-bound capability. No inferred profession or demand."""
    import titan_innovation
    current_sha=source_snapshot(root)
    if current_sha is None:
        return {'status':'source_missing' if not (pathlib.Path(root)/'flux/titan-next/taxonomy.json').is_file() else 'source_review_required'}
    titan_innovation.init(db)
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS web_component_sources(domain_id TEXT PRIMARY KEY, source_web TEXT, source_sha256 TEXT, coverage TEXT, contract_id TEXT, row_sha256 TEXT)')
        existing=db.execute('SELECT * FROM web_component_sources WHERE domain_id=?',(SOURCE_ROW[0],)).fetchone()
        if existing and existing!=SOURCE_ROW:return {'status':'source_conflict'}
        db.execute('INSERT OR IGNORE INTO web_component_sources VALUES(?,?,?,?,?,?)',SOURCE_ROW)
    key=titan_innovation.intake(db,{'kind':KIND,'evidence':'Exact Fleuriste internal taxonomy snapshot; declared browse component only, no orders, no market demand or commercial approval.'})
    if key!=IDENTITY:raise ValueError('invalid catalogue identity')
    return {'status':'source_registered','coverage':'browse_component_only','market_demand_verified':False,'current_source_sha256':current_sha,'reviewed_source_sha256':SOURCE_SHA}

def source_verified(db,root=DEFAULT_ROOT):
    import sqlite3
    try:return db.execute('SELECT * FROM web_component_sources WHERE domain_id=?',(SOURCE_ROW[0],)).fetchone()==SOURCE_ROW and source_snapshot(root) is not None
    except sqlite3.Error:return False

def verified_identity(db):
    import titan_innovation
    row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(IDENTITY,)).fetchone()
    return bool(row and row[0]==CANONICAL and source_verified(db) and titan_innovation.capability_verified(db,IDENTITY,CONTRACT))

# Independent expected values, running the exact JS from the archived HTML.
# This is a Node fixture, not a local browser attestation (native browser CI is separate).
NODE_HARNESS=r'''
const assert=require('node:assert/strict'),vm=require('node:vm');
const {browse,editor,cfg}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
function make(){return{children:[],textContent:'',value:'',checked:false,hidden:false,disabled:false,events:{},append(...a){this.children.push(...a)},replaceChildren(){this.children=[]},addEventListener(k,f){this.events[k]=f},click(){this.events.click?.()}}}
const nodes={};const $=id=>nodes[id]??=make();const document={getElementById:$,createElement:()=>make()};
$('catalog').textContent=JSON.stringify(cfg);$('form').reset=()=>{for(const x of ['search','category','availability'])$(x).value=''};
vm.runInNewContext(browse,{document,JSON});
let cases=0;const check=(v)=>{assert.ok(v);cases++};
check($('status').textContent==='28 article(s) trouvé(s)'&&$('items').children.length===12);
$('next').click();check($('page').textContent==='Page 2 / 3');$('next').click();check($('items').children.length===4&&$('next').disabled);
$('search').value='echantillon bleu';$('search').events.input();check($('status').textContent==='1 article(s) trouvé(s)');
check($('items').children[0].children[0].children[2].children[1].textContent==='</script><img src=x onerror=alert(1)>');
$('category').value='Décoration';$('category').events.input();check(!$('empty').hidden);
$('reset-filters').click();check($('status').textContent==='28 article(s) trouvé(s)'&&$('page').textContent==='Page 1 / 3');
$('availability').value='available';$('availability').events.input();check($('status').textContent==='14 article(s) trouvé(s)');
$('search').value='objet 02';$('search').events.input();check($('items').children[0].children[0].children[0].textContent==='Objet de test 02');
$('example-data').textContent=JSON.stringify(cfg);vm.runInNewContext(editor,{document,JSON,TextEncoder,TextDecoder,Blob,URL,atob,setTimeout});
$('build-site').click();check($('status').textContent.startsWith('Invalide'));
$('config').value=JSON.stringify({...cfg,items:[...cfg.items,cfg.items[0]]});$('verify').click();check($('status').textContent.startsWith('Invalide'));
assert.equal(cases,11);console.log('PASS 11 independent catalogue scenarios');
'''

def verify(path,node=None):
    import shutil,subprocess,copy
    from standalone_format import audit_markup
    digest=verify_zip(path)
    if digest!='576d9d4da52fa47324b9a02db259b91cb13a9ab6b37dee487911cd1bbbcaa17a':raise ValueError('catalogue canonical archive mismatch')
    members=compile_spec(CONTRACT)
    for name in ('index.html','CONFIGURER.html'):audit_markup(members[name])
    scripts=[]
    for name in ('index.html','CONFIGURER.html'):
        m=re.findall(r'<script>(.*?)</script>',members[name].decode('utf8'),re.S)
        if len(m)!=1:raise ValueError('catalogue executable script mismatch')
        scripts.append(m[0])
    cfg=copy.deepcopy(DEF);cfg['brand']='Fleuriste de test';cfg['draft']=False
    cfg['items'] += [{'id':f'X{i:02}','name':f'Objet de test {i:02}','category':'Décoration','description':'Échantillon fictif','availability':'available' if i%2==0 else 'unknown'} for i in range(25)]
    cfg['items'][0]['description']='</script><img src=x onerror=alert(1)>'
    node=node or shutil.which('node')
    if not node:raise OSError('Node runtime unavailable')
    result=subprocess.run([node,'-e',NODE_HARNESS],input=json.dumps({'browse':scripts[0],'editor':scripts[1],'cfg':cfg}).encode(),capture_output=True,timeout=20,check=True)
    if result.stdout.strip()!=b'PASS 11 independent catalogue scenarios':raise ValueError('catalogue acceptance failed')
    return {'validator':VALIDATOR,'code_sha256':version(members),'fingerprint':hashlib.sha256(result.stdout.strip()).hexdigest(),'cases':CASES,'valid_cases':CASES}
