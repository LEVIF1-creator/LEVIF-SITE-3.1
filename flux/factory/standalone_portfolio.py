"""Independent, accessible local photo portfolio. No catalogue, estimate or network."""
import base64,hashlib,html,json,pathlib,shutil,struct,subprocess,zipfile,zlib
from standalone_format import audit_markup
import titan_web_domain_index as source_index

KIND='photo_portfolio'
GENERATOR='standalone_portfolio'
DIRECTORY='standalone-sites'
CONTRACT={'kind':KIND}
CANONICAL=json.dumps(CONTRACT,sort_keys=True,separators=(',',':'))
IDENTITY=hashlib.sha256(CANONICAL.encode()).hexdigest()
SKU='FLUX-WEB-INNOV-'+IDENTITY.upper()
VALIDATOR='photo-portfolio-v1-node-exact-1'
TITLE='Site de portfolio photographique accessible'
DESCRIPTION='Importer vos photos localement, renseigner des textes alternatifs et des légendes, puis exporter une galerie autonome. Navigation visuelle et clavier, aperçu agrandi, sans réseau, commande ni paiement.'
INPUTS=['local_raster_photo','brand','photo_title','photo_alt','photo_caption','declared_publication_rights']
OUTPUTS=['configured_index_html','embedded_reencoded_photo','accessible_photo_viewer']
CHECKS=['exact_archive','local_csp','static_control_labels','required_alt','raster_only','bounded_images','no_duplicate_photo','rights_confirmation','navigation_boundary','keyboard_navigation','image_expansion','literal_caption']
CASES=12
SOURCE_SHA=source_index.TAXONOMY_SHA
DEFAULT_ROOT=pathlib.Path(__file__).resolve().parents[2]
COVERAGE='portfolio_component_only'

def compatible(row):
    # A parent explicitly describing a portfolio is evidence for presenting
    # images only. No inference from job name, no booking/prestation coverage.
    return row.get('source')!='derived-web-use-case' and isinstance(row.get('web'),str) and row['web'].casefold().startswith('portfolio')

def candidate_links(root=DEFAULT_ROOT):
    path,m=source_index.manifest(root)
    for part in m['parts']:
        for row in source_index.rows(path,part):
            if compatible(row):
                yield (KIND,row['id'],source_index.MANIFEST_SHA,part['file'],source_index.digest(source_index.canonical(row)),row['web'],COVERAGE,IDENTITY)

def source_verified(db,root=DEFAULT_ROOT):
    import sqlite3
    try:
        path,m=source_index.manifest(root)
        parts={part['file']:part for part in m['parts']}
        links=db.execute('SELECT kind,domain_id,manifest_sha,shard,row_sha,source_web,coverage,contract_id FROM web_capability_links WHERE kind=?',(KIND,)).fetchall()
        if not links:return False
        for kind,domain,manifest_sha,shard,row_sha,description,coverage,contract in links:
            if manifest_sha!=source_index.MANIFEST_SHA or coverage!=COVERAGE or contract!=IDENTITY or shard not in parts:return False
            matches=[r for r in source_index.rows(path,parts[shard]) if r.get('id')==domain]
            if len(matches)!=1 or not compatible(matches[0]) or description!=matches[0]['web'] or source_index.digest(source_index.canonical(matches[0]))!=row_sha:return False
        return True
    except (sqlite3.Error,OSError,ValueError,TypeError,KeyError):return False

def admit(db,root):
    import titan_innovation
    titan_innovation.init(db)
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS web_capability_links(kind TEXT NOT NULL,domain_id TEXT NOT NULL,manifest_sha TEXT NOT NULL,shard TEXT NOT NULL,row_sha TEXT NOT NULL,source_web TEXT NOT NULL,coverage TEXT NOT NULL,contract_id TEXT NOT NULL,PRIMARY KEY(kind,domain_id))')
        db.execute('CREATE TABLE IF NOT EXISTS web_capability_scan(kind TEXT PRIMARY KEY,manifest_sha TEXT NOT NULL)')
    try:
        scan=db.execute('select manifest_sha from web_capability_scan where kind=?',(KIND,)).fetchone()
        if scan!=(source_index.MANIFEST_SHA,):
            with db:
                links=list(candidate_links(root))
                if not links:return {'status':'no_explicit_portfolio_need'}
                for link in links:
                    existing=db.execute('select * from web_capability_links where kind=? and domain_id=?',link[:2]).fetchone()
                    if existing and existing!=link:raise ValueError('source link conflict')
                    db.execute('insert or ignore into web_capability_links values(?,?,?,?,?,?,?,?)',link)
                db.execute('insert or replace into web_capability_scan values(?,?)',(KIND,source_index.MANIFEST_SHA))
        if not source_verified(db,root):return {'status':'source_review_required'}
    except (OSError,ValueError,TypeError,KeyError):return {'status':'source_review_required'}
    key=titan_innovation.intake(db,{'kind':KIND,'evidence':'Explicit portfolio wording of reviewed parent source records; reusable image presentation only; no reservations, prices or market demand verified.'})
    if key!=IDENTITY:raise ValueError('portfolio identity')
    count=db.execute('select count(*) from web_capability_links where kind=?',(KIND,)).fetchone()[0]
    return {'status':'source_registered','coverage':COVERAGE,'linked_domains':count,'independent_contracts':1,'market_demand_verified':False}

def stored_zlib(raw):
    # Deterministic stored DEFLATE block, independent of zlib compressor version.
    if len(raw)>65535:raise ValueError('sample too large')
    return b'\x78\x01\x01'+struct.pack('<HH',len(raw),65535-len(raw))+raw+struct.pack('>I',zlib.adler32(raw)&0xffffffff)

def draw_png(rgb):
    """Small geometric sample created here, not a third-party photograph."""
    def part(tag,raw):
        return struct.pack('>I',len(raw))+tag+raw+struct.pack('>I',zlib.crc32(tag+raw)&0xffffffff)
    width,height=32,24
    return b'\x89PNG\r\n\x1a\n'+part(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+part(b'IDAT',stored_zlib((b'\x00'+bytes(rgb)*width)*height))+part(b'IEND',b'')

def sample_image(title,alt,caption,rgb):
    return {'title':title,'alt':alt,'caption':caption,'src':'data:image/png;base64,'+base64.b64encode(draw_png(rgb)).decode()}

SAMPLE={'schema':1,'draft':True,'brand':'EXEMPLE FICTIF – portfolio','images':[sample_image('Couleur bleue','Rectangle bleu','Motif fictif, non photographique.',(20,90,160)),sample_image('Couleur ocre','Rectangle ocre','Second motif fictif.',(200,130,30))]}
STYLE="""*{box-sizing:border-box}body{max-width:920px;margin:auto;padding:16px;background:#fff;color:#152338;font:16px/1.5 system-ui}button,input,textarea{font:inherit;min-height:44px;padding:8px;max-width:100%}button{cursor:pointer}button:disabled{opacity:.5}button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid #995500}label{display:block;margin:10px 0}label input:not([type=checkbox]){display:block;width:100%}figure{margin:0}img{display:block;width:100%;height:auto;max-height:62vh;object-fit:contain;background:#edf1f5}img.expanded{max-height:none}nav,.actions{display:flex;flex-wrap:wrap;gap:8px;align-items:center}#draft{background:#ffefb0;padding:10px}#status{overflow-wrap:anywhere}#photos{padding:10px}textarea{width:100%}h1,h2,figcaption{overflow-wrap:anywhere}"""
ENGINE=r"""'use strict';
const FP=(()=>{
 const keys=(o,k)=>o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).length===k.length&&k.every(x=>Object.hasOwn(o,x));
 const text=(s,n,empty=false)=>typeof s==='string'&&s.trim()===s&&s.length<=n&&(empty||s.length>0)&&!/[\u0000-\u001f\u007f]/.test(s);
 function photo(p){
  if(!keys(p,['title','alt','caption','src'])||!text(p.title,100)||!text(p.alt,180)||!text(p.caption,500,true)||typeof p.src!=='string'||p.src.length>1200000)throw Error('Photo, titre ou texte alternatif invalide.');
  const m=/^data:image\/(png|jpeg);base64,([A-Za-z0-9+/]+={0,2})$/.exec(p.src);
  if(!m||m[2].length%4!==0)throw Error('Image raster locale invalide.');
  const bytes=atob(m[2]);
  if(btoa(bytes)!==m[2]||bytes.length>900000)throw Error('Image trop lourde ou invalide.');
  if(m[1]==='png'&&!(bytes.startsWith('\x89PNG\r\n\x1a\n')&&bytes.slice(-8,-4)==='IEND')||m[1]==='jpeg'&&!(bytes.startsWith('\xff\xd8\xff')&&bytes.endsWith('\xff\xd9')))throw Error('Signature image invalide.');
  return p;
 }
 function config(c){
  if(!keys(c,['schema','draft','brand','images'])||c.schema!==1||typeof c.draft!=='boolean'||!text(c.brand,80)||(!c.draft&&/^exemple fictif/i.test(c.brand))||!Array.isArray(c.images)||c.images.length<1||c.images.length>8)throw Error('Configuration invalide.');
  const seen=new Set();let total=0;for(const p of c.images){photo(p);if(seen.has(p.src))throw Error('Photo identique déjà présente.');seen.add(p.src);total+=p.src.length;if(total>1500000)throw Error('Portfolio trop lourd.');}
  return c;
 }
 function publish(brand,images,rights){if(rights!==true)throw Error('Confirmez les droits de présentation.');return config({schema:1,draft:false,brand,images});}
 function move(i,delta,length){if(!Number.isInteger(i)||!Number.isInteger(delta)||!Number.isInteger(length)||length<1)throw Error('Navigation invalide.');return Math.max(0,Math.min(length-1,i+delta));}
 return Object.freeze({photo,config,publish,move});
})();
"""
VIEWER=ENGINE+r"""
const $=id=>document.getElementById(id);
const cfg=FP.config(JSON.parse($('data').textContent));
let pos=0,expanded=false;
$('brand').textContent=cfg.brand;$('draft').hidden=!cfg.draft;
function render(){const p=cfg.images[pos];const img=$('photo');img.src=p.src;img.alt=p.alt;img.classList.toggle('expanded',expanded);$('title').textContent=p.title;$('caption').textContent=p.caption;$('status').textContent='Photo '+(pos+1)+' / '+cfg.images.length;$('prev').disabled=pos===0;$('next').disabled=pos===cfg.images.length-1;$('expand').setAttribute('aria-pressed',String(expanded));$('expand').textContent=expanded?'Réduire':'Agrandir';}
function navigate(delta){pos=FP.move(pos,delta,cfg.images.length);render();}
$('prev').addEventListener('click',()=>navigate(-1));$('next').addEventListener('click',()=>navigate(1));$('expand').addEventListener('click',()=>{expanded=!expanded;render();});
$('viewer').addEventListener('keydown',e=>{if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();navigate(e.key==='ArrowRight'?1:-1);}});
render();
"""
VIEW_HTML='<main id="viewer" tabindex="0" aria-label="Portfolio photographique"><p id="draft" hidden>Exemple fictif : aucune photographie réelle.</p><h1 id="brand"></h1><h2 id="title"></h2><figure><img id="photo" alt=""><figcaption id="caption"></figcaption></figure><nav aria-label="Navigation des photos"><button type="button" id="prev">Précédente</button><button type="button" id="next">Suivante</button><button type="button" id="expand" aria-pressed="false">Agrandir</button></nav><p id="status" role="status" aria-live="polite"></p><p>Présentation uniquement : aucun envoi, réservation ou paiement.</p></main>'
EDITOR=ENGINE+r"""
const $=id=>document.getElementById(id);let photos=[],busy=false;
function status(s){$('status').textContent=s;}
function list(){$('photos').replaceChildren();photos.forEach(p=>{const li=document.createElement('li');li.textContent=p.title+' — '+p.alt;$('photos').append(li)});$('remove').disabled=photos.length===0||busy;$('export').disabled=photos.length===0||busy;$('add').disabled=busy||photos.length>=8;}
function download(name,data){const u=URL.createObjectURL(new Blob([data],{type:'text/html;charset=utf-8'})),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
$('add').addEventListener('click',async()=>{
 if(busy)return;busy=true;list();let bitmap;
 try{const file=$('file').files[0];
  if(!file||!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>8000000)throw Error('Sélectionnez une image PNG, JPEG ou WebP de moins de 8 Mo.');
  bitmap=await createImageBitmap(file);
  if(bitmap.width<1||bitmap.height<1||bitmap.width*bitmap.height>40000000)throw Error('Dimensions photo trop grandes.');
  const scale=Math.min(1,800/Math.max(bitmap.width,bitmap.height)),canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  const ctx=canvas.getContext('2d',{alpha:false});ctx.fillStyle='#ffffff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
  const p=FP.photo({title:$('photo-title').value.trim(),alt:$('photo-alt').value.trim(),caption:$('photo-caption').value.trim(),src:canvas.toDataURL('image/jpeg',0.84)});
  FP.config({schema:1,draft:true,brand:'Brouillon',images:[...photos,p]});photos.push(p);
  $('file').value='';$('photo-title').value='';$('photo-alt').value='';$('photo-caption').value='';$('rights').checked=false;status('Photo ajoutée localement. Les métadonnées ne sont pas conservées par le réencodage.');
 }catch(e){status('Invalide : '+e.message)}finally{bitmap?.close();busy=false;list();}
});
$('remove').addEventListener('click',()=>{if(busy)return;photos.pop();$('rights').checked=false;list();status('Dernière photo retirée.');});
$('export').addEventListener('click',()=>{if(busy)return;try{
 const c=FP.publish($('brand').value.trim(),photos,$('rights').checked),marker='__FLUX_'+'PORTFOLIO_DATA__';
 const base=new TextDecoder().decode(Uint8Array.from(atob('__TEMPLATE_BASE64__'),x=>x.charCodeAt(0)));
 if(base.split(marker).length!==2)throw Error('Modèle invalide.');
 const raw=JSON.stringify(c).replace(/</g,'\\u003c').replace(/>/g,'\\u003e').replace(/&/g,'\\u0026');
 download('index.html',base.replace(marker,()=>raw));status('Site exporté. Vérifiez le contenu et les droits avant hébergement.');
 }catch(e){status('Invalide : '+e.message)}});
$('brand').addEventListener('input',()=>{$('rights').checked=false;});list();
"""
EDITOR_HTML='<main><h1>Créer mon portfolio local</h1><p>Chaque photo reste sur cet appareil. Le réencodage réduit la taille et retire les métadonnées habituelles. Chaque texte alternatif décrit la photo pour les personnes qui ne peuvent pas la voir.</p><label for="brand">Identité du portfolio</label><input id="brand" maxlength="80"><label for="file">Photo locale PNG, JPEG ou WebP</label><input id="file" type="file" accept="image/png,image/jpeg,image/webp"><label for="photo-title">Titre</label><input id="photo-title" maxlength="100"><label for="photo-alt">Texte alternatif obligatoire</label><input id="photo-alt" maxlength="180"><label for="photo-caption">Légende facultative</label><textarea id="photo-caption" maxlength="500"></textarea><div class="actions"><button type="button" id="add">Ajouter la photo</button><button type="button" id="remove" disabled>Retirer la dernière photo</button></div><ol id="photos"></ol><label><input id="rights" type="checkbox">Je confirme que les photos peuvent être présentées et que les descriptions sont exactes.</label><button type="button" id="export" disabled>Exporter mon index.html autonome</button><p id="status" role="status" aria-live="polite"></p><p>Maximum huit images ; aucun hébergement, formulaire, paiement ni réservation.</p></main>'

def page(body,script,data=''):
    csp="default-src 'none'; script-src 'sha256-"+base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()+"'; style-src 'sha256-"+base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()+"'; img-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'; object-src 'none'"
    return '<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="'+html.escape(csp,quote=False)+'"><title>Portfolio local</title><style>'+STYLE+'</style></head><body>'+body+data+'<script>'+script+'</script></body></html>'

def viewer_template():
    return page(VIEW_HTML,VIEWER,'<script type="application/json" id="data">__FLUX_PORTFOLIO_DATA__</script>')

def embed(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')

def compile_spec(spec):
    if spec not in ({},CONTRACT):raise ValueError('portfolio contract')
    template=viewer_template()
    editor=EDITOR.replace('__TEMPLATE_BASE64__',base64.b64encode(template.encode()).decode())
    guide='LEVIF FLUX – portfolio photographique local. Décompressez l’archive, ouvrez CONFIGURER.html. Ajoutez vos photos avec titre, texte alternatif et légende. Confirmez les droits et exportez index.html. Vérifiez le site avant hébergement. Aucun envoi, paiement, formulaire ou réservation. Les exemples sont de simples aplats fictifs. Maximum 8 images.\n'
    return {'index.html':template.replace('__FLUX_PORTFOLIO_DATA__',embed(SAMPLE)).encode('utf-8'),'CONFIGURER.html':page(EDITOR_HTML,editor).encode('utf-8'),'GUIDE-FR.txt':guide.encode('utf-8'),'START.bat':b'@echo off\r\nstart "" "%~dp0CONFIGURER.html"\r\n'}

def version(members=None):
    if members is None:members=compile_spec(CONTRACT)
    return hashlib.sha256(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in sorted(members.items())},sort_keys=True,separators=(',',':')).encode()).hexdigest()

def task_spec():
    return {'generator':GENERATOR,'generator_version':version(),'functional_contract':CANONICAL,'inputs':INPUTS,'outputs':OUTPUTS,'acceptance_tests':CHECKS}

def review_context():
    return {'operation':DESCRIPTION,'inputs':INPUTS,'outputs':OUTPUTS,'workflow':'Photographe : portfolio seulement, pas les réservations ou prestations.'}

def build(output,sku=SKU):
    if sku!=SKU:raise ValueError('portfolio SKU')
    path=pathlib.Path(output)/(sku+'.zip')
    with zipfile.ZipFile(path,'x',zipfile.ZIP_STORED) as z:
        for name,data in sorted(compile_spec(CONTRACT).items()):
            info=zipfile.ZipInfo(name,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED;info.create_system=0;info.external_attr=0x20;z.writestr(info,data)
    return path

NODE_HARNESS=r"""
const assert=require('node:assert/strict'),vm=require('node:vm');
const {engine,viewer,cfg}=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const c={atob,btoa};vm.runInNewContext(engine+'\nglobalThis.fp=FP;',c);const f=c.fp;
let count=0;const check=x=>{assert.ok(x);count++;};
check(f.config(cfg).images.length===2);
for(const value of [{...cfg.images[0],alt:''},{...cfg.images[0],src:'https://example.invalid/x.png'},{...cfg.images[0],src:'data:image/svg+xml;base64,AAAA'}]){assert.throws(()=>f.photo(value));count++;}
assert.throws(()=>f.config({...cfg,images:[cfg.images[0],cfg.images[0]]}));count++;
assert.throws(()=>f.publish('Actual',cfg.images,false));count++;
assert.throws(()=>f.publish('EXEMPLE FICTIF',cfg.images,true));count++;
check(f.publish('Actual',cfg.images,true).draft===false);
check(f.move(0,-1,2)===0&&f.move(1,1,2)===1);
function el(){return{textContent:'',disabled:false,hidden:false,alt:'',src:'',events:{},classList:{toggle(_,v){this.value=v;}},addEventListener(k,f){this.events[k]=f;},setAttribute(k,v){this[k]=v;}}}
const ids={};const $=id=>ids[id]??=el();$('data').textContent=JSON.stringify({...cfg,images:[{...cfg.images[0],caption:'<img onerror=alert(1)>'},cfg.images[1]]});
vm.runInNewContext(viewer,{document:{getElementById:$},atob,btoa});
check($('photo').alt==='Rectangle bleu'&&$('caption').textContent==='<img onerror=alert(1)>'&&$('prev').disabled);
$('viewer').events.keydown({key:'ArrowRight',preventDefault(){}});check($('photo').alt==='Rectangle ocre'&&$('next').disabled);
$('expand').events.click();check($('photo').classList.value===true&&$('expand')['aria-pressed']==='true');
assert.equal(count,12);console.log('PASS 12 independent portfolio scenarios');
"""

def verify(path,node=None):
    members=compile_spec(CONTRACT)
    for name in ('index.html','CONFIGURER.html'):audit_markup(members[name])
    with zipfile.ZipFile(path) as z:
        if sorted(z.namelist())!=sorted(members) or any(z.read(k)!=v for k,v in members.items()) or z.testzip():raise ValueError('portfolio archive mismatch')
    node=node or shutil.which('node')
    if not node:raise OSError('Node runtime unavailable')
    result=subprocess.run([node,'-e',NODE_HARNESS],input=json.dumps({'engine':ENGINE,'viewer':VIEWER,'cfg':SAMPLE}).encode(),capture_output=True,timeout=20,check=True)
    if result.stdout.strip()!=b'PASS 12 independent portfolio scenarios':raise ValueError('portfolio acceptance failed')
    return {'validator':VALIDATOR,'code_sha256':version(members),'fingerprint':hashlib.sha256(result.stdout.strip()).hexdigest(),'cases':CASES,'valid_cases':CASES}

def verified_identity(db):
    import titan_innovation
    row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(IDENTITY,)).fetchone()
    return bool(row and row[0]==CANONICAL and source_verified(db) and titan_innovation.capability_verified(db,IDENTITY,CONTRACT))
