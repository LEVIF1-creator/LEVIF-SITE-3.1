"""Independent technical acceptance of restored legacy FLUX originals.
New private delivery candidate preserves exact original code and lineage, not a second product.
"""
import csv,hashlib,io,json,os,shutil,subprocess,sys,tempfile,time,zipfile
from pathlib import Path,PurePosixPath
import factory_control as control
import archive_key_windows as keys
import heritage_recovery as recovery

PROFILES={
 'DUREES-LOCATION-V1':('durees.py','Durees.json',('entree',), '917284ea582fc5b14100af4b603b7091cf6fc85237d0a3d9492cf3cdd66863a8'),
 'DEVIS-LIGNES-V1':('devis.py','Devis.json',('entree',),'9eb635cd0e2394926b69db8b571f05013f91be6812fc3bb4dc233afbf5afa2c5'),
 'RETOURS-RAPPROCHER-V1':('retours.py','Retours.json',('commandes','retours','remboursements'),'21d5f408257c601b3fd8d1f07a5434d04d078dfa2636dfc0b4d50184058690ca'),
}
REVISION=1
RETOURS_SOURCE_SHA="2b113d5391cee0127ce10bbecfa2858903fe3ad17d1ff6dee59cfa693ba85860"
START=b'@echo off\r\ncd /d "%~dp0"\r\npy -3.12 FLUX-LANCER.py\r\npause\r\n'

def launcher(app,fields):
 return ('import sys,subprocess\nfrom pathlib import Path\nROOT=Path(__file__).resolve().parent\nFIELDS='+repr(fields)+'\nAPP='+repr(app)+'\n'
   'def main():\n    paths=[]\n    for key in FIELDS:\n        p=Path(input("Fichier "+key+" : ").strip()).resolve()\n        if not p.is_file(): return 2\n        paths.append(str(p))\n    requested=Path(input("Nouveau rapport ZIP : ").strip())\n    if requested.is_symlink():return 2\n    out=requested.resolve()\n    if out.exists() or out.suffix.lower()!=".zip" or not out.parent.is_dir():return 2\n    args=paths if FIELDS==("entree",) else [v for k,p in zip(FIELDS,paths) for v in ("--"+k,p)]\n    return subprocess.run([sys.executable,"-X","utf8",str(ROOT/APP),*args,"--sortie",str(out)],cwd=ROOT).returncode\nif __name__=="__main__":sys.exit(main())\n').encode()

def original_members(raw,ident,inspect,privacy):
 app,_,fields,inner_expected=PROFILES[ident]
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  inspect(z);privacy(z);inner=[n for n in z.namelist() if n.endswith('.zip')]
  if len(inner)!=1:raise ValueError('legacy wrapper')
  b=z.read(inner[0]);receipt=json.loads(z.read('RECETTE-LINUX.json'))
  if recovery.sha(b)!=inner_expected or receipt.get('archive_sha256')!=inner_expected or receipt.get('produit')!=ident:raise ValueError('legacy source mismatch')
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  inspect(z);privacy(z)
  names=[n for n in z.namelist() if not n.endswith('/')];parents={PurePosixPath(n).parts[0] for n in names};prefix=next(iter(parents))+'/' if len(parents)==1 and all('/' in n for n in names) else ''
  members={n.removeprefix(prefix):z.read(n) for n in names}
  if app not in members or not any(PurePosixPath(n).name.startswith('test_') for n in members):raise ValueError('actual executable or tests absent')
  if any(k in members for k in ('FLUX-START-WINDOWS.bat','FLUX-LANCER.py','FLUX-GUIDE-FR.txt','FLUX-FILIATION.json')):raise ValueError('package conflict')
  return members,receipt

def package_revision(ident):
 return "rev3" if ident=="RETOURS-RAPPROCHER-V1" else "rev2"

def corrected_members(ident,original):
 """Exact source-scoped migration: Windows FlushFileBuffers needs write rights."""
 members=dict(original)
 if ident=="RETOURS-RAPPROCHER-V1":
  app="retours.py";source=members[app]
  if recovery.sha(source)!=RETOURS_SOURCE_SHA:
   raise ValueError("legacy source mismatch")
  before=b"with tmp.open('rb') as f:";after=b"with tmp.open('r+b') as f:"
  if source.count(before)!=1:raise ValueError("legacy source mismatch")
  members[app]=source.replace(before,after,1)
 return members

def upgraded(raw,ident,inspect,privacy):
 original,receipt=original_members(raw,ident,inspect,privacy);app,_,fields,inner=PROFILES[ident];members=corrected_members(ident,original)
 members['FLUX-START-WINDOWS.bat']=START;members['FLUX-LANCER.py']=launcher(app,fields)
 members['FLUX-GUIDE-FR.txt']=(ident+' — LEVIF FLUX\nPython 3.12, aucun paquet externe.\nDécompresser l’archive en entier et ouvrir FLUX-START-WINDOWS.bat.\nRenseigner les chemins des fichiers sources : '+', '.join(fields)+'.\nChoisir un nouveau rapport .zip. Code 3 : rapport créé avec alertes, pas un échec.\nLes fichiers sources restent inchangés. Consulter la documentation d’origine et les exemples.\nAucun paiement ni envoi automatique. Licence et qualification commerciale encore requises.\n').encode('utf8')
 lineage={'id':ident,'revision':REVISION,'original_sha256':recovery.sha(raw),'inner_sha256':inner,'original_members':{n:recovery.sha(b) for n,b in original.items()},'payment_enabled':False}
 if package_revision(ident)=="rev3":
  lineage.update({'package_revision':'rev3','changed_members':{app:{'original_sha256':recovery.sha(original[app]),'candidate_sha256':recovery.sha(members[app]),'reason':'windows_writable_flush_handle'}}})
 members['FLUX-FILIATION.json']=recovery.canonical(lineage)
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for n,b in sorted(members.items()):
   info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
 data=out.getvalue()
 with zipfile.ZipFile(io.BytesIO(data)) as z:
  inspect(z);privacy(z)
  if any(z.read(n)!=b for n,b in corrected_members(ident,original).items()):raise ValueError('original code changed')
 return data

def stamp(hour):return f'2026-12-24T{hour:02d}:00:00Z'
def write_json(path,x):path.write_text(json.dumps(x,ensure_ascii=False),encoding='utf8')
def write_csv(path,columns,rows):
 with path.open('w',encoding='utf8',newline='') as f:
  w=csv.writer(f,delimiter=';');w.writerow(columns);w.writerows(rows)

def workload(ident,root):
 if ident=='DUREES-LOCATION-V1':
  data={'locations':[],'arrets':[]};results=[];anomalies=[]
  for i in range(1000):
   k=f'L{i:04d}';s='S'+k;proved=i%2==0;pa='R'+k if proved else None;pb='T'+k
   data['locations'].append({'id':k,'serie':s,'remise':{'date':stamp(8),'preuve':pa},'restitution':{'date':stamp(18),'preuve':pb}})
   sources=[]
   for name,a,b,proof in (('A',9,11,'PA'),('B',10,12,'PB'),('C',17,19,'PC'),('D',12,13,None)):
    sid=k+name;data['arrets'].append({'id':sid,'location':k,'serie':s,'debut':stamp(a),'fin':stamp(b),'preuve':proof})
    if not proved or proof is None:anomalies.append({'id':sid,'location':k,'statut':'fenetre_non_attestee' if not proved else 'arret_non_atteste'})
    else:sources.append({'id':sid,'preuve':proof,'borne':b>18,'début':stamp(a).replace('Z','+00:00'),'fin':stamp(min(b,18)).replace('Z','+00:00')})
   intervals=[{'debut':stamp(9).replace('Z','+00:00'),'fin':stamp(12).replace('Z','+00:00'),'sources':sources[:2]},{'debut':stamp(17).replace('Z','+00:00'),'fin':stamp(18).replace('Z','+00:00'),'sources':sources[2:]}] if proved else []
   results.append({'location':k,'serie':s,'preuve_remise':pa,'preuve_restitution':pb,'statut':'calcule' if proved else 'fenetre_non_attestee','brut_secondes':36000 if proved else None,'neutralise_secondes':14400 if proved else None,'utile_secondes':21600 if proved else None,'intervalles':intervals})
  p=root/'entree.json';write_json(p,data);return [p],{'locations':results,'arrets_a_examiner':anomalies},1000,2500
 if ident=='DEVIS-LIGNES-V1':
  data={'versions':[],'accords':[],'engagements':[]};results=[]
  for i in range(1000):
   k=f'D{i:04d}';proof='P'+k
   data['versions'].append({'devis':k,'version':'V1','emission':'2026-12-20T08:00:00Z','fin':'2026-12-31T08:00:00Z','lignes':[{'id':'L','reference':'REF','unite':'UN','prix_ht':'12.35','plafond':'3'}]})
   data['accords'].append({'preuve':proof,'devis':k,'version':'V1','ligne':'L','date':'2026-12-21T08:00:00Z','plafond':'2'})
   for j in range(3):
    eid=f'{k}E{j}';v='12.34' if j==1 else '12.35';d=f'2026-12-{22+j}T08:00:00Z'
    data['engagements'].append({'id':eid,'devis':k,'version':'V1','ligne':'L','reference':'REF','unite':'UN','date':d,'quantite':'1','montant_ht':v,'preuve':proof})
    results.append((j,eid,{'engagement':eid,'devis':k,'version':'V1','version_applicable':'V1','ligne':'L','preuve':proof,'attendu_centimes':1235,'declare_centimes':1234 if j==1 else 1235,'alertes':['montant_divergent'] if j==1 else ['plafond_accord_depasse'] if j==2 else []}))
  p=root/'entree.json';write_json(p,data);return [p],{'engagements':[v for _,_,v in sorted(results)]},3000,2000
 orders=[];receipts=[];refunds=[];rows=[]
 for i in range(1000):
  k=f'L{i:04d}';full=i%2==0;orders.append([k,4,1000]);receipts.extend([['A'+k,k,2,200],['B'+k,k,1,100]]);refunds.extend([['X'+k,k,100],['Y'+k,k,200 if full else 100]])
  rows.append({'ligne':k,'etat':'rapproche' if full else 'a_traiter','motifs':[] if full else ['avoir_partiellement_rembourse'],'quantite_vendue':4,'quantite_recue':3,'paye_centimes':1000,'avoir_centimes':300,'rembourse_centimes':300 if full else 200,'ecart_avoir_centimes':0 if full else 100,'sources':{'commandes':[i+2],'retours':[[2*i+2,'A'+k],[2*i+3,'B'+k]],'remboursements':[[2*i+2,'X'+k],[2*i+3,'Y'+k]]}})
 files=[root/(x+'.csv') for x in ('commandes','retours','remboursements')];write_csv(files[0],['ligne','quantite_vendue','paye_centimes'],orders);write_csv(files[1],['reception','ligne','quantite_recue','avoir_centimes'],receipts);write_csv(files[2],['transaction','ligne','rembourse_centimes'],refunds)
 return files,{'schema':1,'totaux':{'a_traiter':500,'rapproche':500},'lignes':sorted(rows,key=lambda x:(x['etat']!='a_traiter',x['ligne']))},1000,500

def child_env(tmp):
 allowed={'PATH','SYSTEMROOT','WINDIR','COMSPEC','PATHEXT','LANG','LC_ALL'}
 env={k:v for k,v in os.environ.items() if k.upper() in allowed};env.update({'HOME':str(tmp),'USERPROFILE':str(tmp),'TEMP':str(tmp),'TMP':str(tmp),'TMPDIR':str(tmp),'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'})
 return env

def qualify(data,ident,inspect,privacy):
 app,report,fields,_=PROFILES[ident]
 with tempfile.TemporaryDirectory() as d:
  root=Path(d).resolve();work=root/'product';work.mkdir();env=child_env(root)
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   inspect(z);privacy(z)
   for n in z.namelist():
    if n.endswith('/'):continue
    p=work/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
  files,expected,outputs,alerts=workload(ident,root);source_hashes=[recovery.sha(p.read_bytes()) for p in files];dst=root/'rapport avec espaces.zip';stdin='\n'.join(str(p) for p in files+[dst])+'\n'
  start=time.perf_counter();result=subprocess.run([sys.executable,'-X','utf8','-I',str(work/'FLUX-LANCER.py')],input=stdin,encoding='utf8',cwd=work,env=env,capture_output=True,timeout=60);ms=round((time.perf_counter()-start)*1000)
  if result.returncode!=3 or not dst.is_file():raise ValueError('qualification launcher failed')
  with zipfile.ZipFile(dst) as z:
   if z.testzip() or json.loads(z.read(report))!=expected:raise ValueError('independent oracle mismatch')
  if [recovery.sha(p.read_bytes()) for p in files]!=source_hashes:raise ValueError('input modified')
  sha=recovery.sha(dst.read_bytes());result=subprocess.run([sys.executable,'-X','utf8','-I',str(work/'FLUX-LANCER.py')],input=stdin,encoding='utf8',cwd=work,env=env,capture_output=True,timeout=20)
  if result.returncode!=2 or recovery.sha(dst.read_bytes())!=sha:raise ValueError('overwrite guard')
  if fields==('entree',):files[0].write_text('{"invalid":true}',encoding='utf8')
  else:files[0].write_text('invalid',encoding='utf8')
  bad=root/'invalid.zip';r=subprocess.run([sys.executable,'-X','utf8','-I',str(work/'FLUX-LANCER.py')],input='\n'.join(str(p) for p in files+[bad])+'\n',encoding='utf8',cwd=work,env=env,capture_output=True,timeout=20)
  if r.returncode!=2 or bad.exists():raise ValueError('invalid input accepted')
  return {'input_rows':5000,'output_rows':outputs,'alert_rows':alerts,'runtime_ms':ms,'windows':os.name=='nt','checks':6,'candidate_sha256':recovery.sha(data),'technical_only':True,'payment_enabled':False}

def status_path(state):return Path(state)/'heritage-qualification.json'
def read_status(state):
 p=status_path(state)
 try:
  if p.is_symlink() or p.stat().st_size>32768:return {}
  d=json.loads(p.read_bytes());return d.get('products',{}) if d.get('revision')==REVISION and isinstance(d.get('products'),dict) else {}
 except (OSError,ValueError,TypeError,AttributeError):return {}

def tick(state,checkout,settings,inspect,privacy):
    """One restored archive per cycle, private immutable candidate and exact proof."""
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')=='true' or not control.enabled(settings,'inventory_and_publication'):return
    state=Path(state).resolve();snap=control.resource_snapshot(state)
    if (snap.get('available_memory_bytes') or 0)<3*control.GIB or snap.get('disk_free_bytes',0)<2*control.GIB:return
    stage=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery');approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'));records=read_status(state)
    for ident in PROFILES:
        src=keys.private_path(stage/'originals'/(ident+'.zip'));dst=keys.private_path(stage/'qualified'/(ident+'-'+package_revision(ident)+'.zip'));prior=records.get(ident,{})
        if not src.is_file():continue
        digest=approved.get(ident)
        if not digest:continue
        now=int(time.time())
        if prior.get('status')=='deferred' and (ident!='RETOURS-RAPPROCHER-V1' or prior.get('package_revision')=='rev3') and 0<=now-prior.get('updated_at',0)<3600:continue
        try:
            raw=keys.bounded(src,recovery.MAX)
            if recovery.sha(raw)!=digest:raise ValueError('original SHA mismatch')
            if prior.get('status')=='technical_passed' and prior.get('original_sha256')==digest and dst.is_file() and recovery.sha(keys.bounded(dst,recovery.MAX))==prior.get('candidate_sha256'):continue
            package=upgraded(raw,ident,inspect,privacy);proof=qualify(package,ident,inspect,privacy)
            if not proof['windows']:raise ValueError('Windows qualification required')
            if dst.exists() and recovery.sha(keys.bounded(dst,recovery.MAX))!=proof['candidate_sha256']:raise ValueError('immutable version collision')
            if not dst.exists():
                try:keys.secure_create(dst,package)
                except FileExistsError:pass
            if recovery.sha(keys.bounded(dst,recovery.MAX))!=proof['candidate_sha256'] or recovery.sha(keys.bounded(src,recovery.MAX))!=digest:raise ValueError('source or destination changed')
            records[ident]={'status':'technical_passed','original_sha256':digest,'updated_at':now,'package_revision':package_revision(ident),**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            known={'original SHA mismatch':'source_sha','Windows qualification required':'windows_required','immutable version collision':'version_collision','source or destination changed':'source_or_dest_changed','qualification launcher failed':'launcher_failed','independent oracle mismatch':'oracle_mismatch','input modified':'input_modified','overwrite guard':'overwrite_guard','invalid input accepted':'invalid_input','legacy wrapper':'wrapper','legacy source mismatch':'source_mismatch','actual executable or tests absent':'source_incomplete','package conflict':'package_conflict','original code changed':'source_changed'}
            records[ident]={'status':'deferred','original_sha256':digest,'updated_at':now,'error':type(e).__name__,'reason':known.get(str(e),'other'),'package_revision':package_revision(ident)}
        control.atomic_json(status_path(state),{'revision':REVISION,'products':records})
        return True

def snapshot(state,now):
    records=read_status(state);proofs=[]
    stage=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'heritage-recovery')
    for ident in PROFILES:
        r=records.get(ident,{})
        if r.get('status')=='technical_passed' and r.get('windows') is True and r.get('checks')==6 and isinstance(r.get('candidate_sha256'),str) and recovery.SHA.fullmatch(r['candidate_sha256']) and isinstance(r.get('original_sha256'),str) and recovery.SHA.fullmatch(r['original_sha256']) and all(type(r.get(k)) is int and 0<=r[k]<=1000000 for k in ('input_rows','output_rows','alert_rows','runtime_ms')):
            try:
                if recovery.sha(keys.bounded(stage/'originals'/(ident+'.zip'),recovery.MAX))!=r['original_sha256'] or recovery.sha(keys.bounded(stage/'qualified'/(ident+'-'+package_revision(ident)+'.zip'),recovery.MAX))!=r['candidate_sha256']:continue
            except (OSError,ValueError):continue
            proofs.append([ident,r['original_sha256'],r['candidate_sha256'],r['input_rows'],r['output_rows'],r['alert_rows'],r['runtime_ms'],r['checks']])
    # RSA report is size bounded; rotate exact receipts, never delete local proofs.
    if not proofs:return None
    n=int(now//900)%len(proofs)
    deferred=[[i,records[i].get('error','unknown'),records[i].get('reason','unknown')] for i in PROFILES if i in records and records[i].get('status')=='deferred']
    return {'v':1,'kind':'heritage_quality','t':int(now),'qualified':len(proofs),'receipt':proofs[n],'deferred':deferred}
