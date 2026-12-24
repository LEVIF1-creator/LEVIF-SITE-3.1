"""Recover reviewed historical FLUX archives using a separate private recipient key.
Only exact registered originals are admitted. No execution, publication or sale.
"""
import base64, hashlib, io, json, os, re, shutil, subprocess, time, urllib.request, urllib.error, zipfile
from pathlib import Path
import archive_key_windows as keys
import factory_control as control

MAX=900_000
MAX_ORIGINALS=600
MAX_BATCHES=32
BRANCH='flux-titan-diagnostics'
BASE_URL='https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/contents/'
URL=BASE_URL+'heritage-intake.json?ref='+BRANCH
AAD=b'LEVIF-FLUX-HERITAGE-V1'
SHA=re.compile(r'[a-f0-9]{64}')
IDENT=re.compile(r'[A-Z0-9][A-Z0-9-]{0,80}')
KEYGEN="const c=require('crypto');const k=c.generateKeyPairSync('rsa',{modulusLength:2048,publicExponent:65537});process.stdout.write(k.privateKey.export({type:'pkcs8',format:'pem'}));"
PUBLIC="const c=require('crypto'),fs=require('fs');const k=c.createPublicKey(fs.readFileSync(0));process.stdout.write(JSON.stringify(k.export({format:'jwk'})));"
DECRYPT="""const c=require('crypto'),fs=require('fs');const o=JSON.parse(fs.readFileSync(0,'utf8'));const e=o.envelope;const D=s=>Buffer.from(s,'base64');const a=c.privateDecrypt({key:o.private,oaepHash:'sha256',padding:c.constants.RSA_PKCS1_OAEP_PADDING},D(e.wrapped));if(a.length!==32)throw Error('key');const d=c.createDecipheriv('aes-256-gcm',a,D(e.iv));d.setAAD(Buffer.from('LEVIF-FLUX-HERITAGE-V1'));d.setAuthTag(D(e.tag));process.stdout.write(Buffer.concat([d.update(D(e.ciphertext)),d.final()]));"""

def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
def pub_id(pub):
    if not isinstance(pub,dict) or set(pub)!={'kty','n','e'} or pub['kty']!='RSA' or pub['e']!='AQAB' or not isinstance(pub['n'],str) or not re.fullmatch(r'[A-Za-z0-9_-]{342}',pub['n']):raise ValueError('invalid recipient')
    mod=base64.urlsafe_b64decode(pub['n']+'==')
    if len(mod)!=256 or not mod[0]&128:raise ValueError('invalid modulus')
    return sha(canonical(pub))
def node(js,raw=b''):
    import node_runtime
    exe=shutil.which('node')
    if not exe or not node_runtime.verified_node(Path(exe),node_runtime.architecture()):raise ValueError('verified FLUX Node required')
    env={k:v for k,v in os.environ.items() if k.upper() in {'PATH','PATHEXT','SYSTEMROOT','WINDIR','COMSPEC','HOME','USERPROFILE','LOCALAPPDATA','TEMP','TMP'}}
    result=subprocess.run([exe,'-e',js],input=raw,env=env,capture_output=True,timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if result.returncode or len(result.stdout)>MAX:raise ValueError('recipient crypto deferred')
    return result.stdout

def recipient_path(state):return keys.private_path(keys.paths(state)[0].parent/'heritage-recipient.dpapi')
def recipient(state,create=False):
    path=recipient_path(state)
    if not path.exists():
        if not create:return None,None
        raw=node(KEYGEN)
        if not raw.startswith(b'-----BEGIN PRIVATE KEY-----') or len(raw)>4096:raise ValueError('invalid recipient generation')
        try:keys.secure_create(path,keys.dpapi(raw,True))
        except FileExistsError:pass
    private=keys.dpapi(keys.bounded(path,8192),False)
    public=json.loads(node(PUBLIC,private));pub_id(public)
    return private,public

def public_snapshot(state,now):
    if os.name!='nt':return None
    _,pub=recipient(state)
    if pub is None:return None
    status=control_snapshot(state)
    received,expected=status.get('received',0),status.get('expected',0)
    if not 0<=received<=expected<=MAX_ORIGINALS:raise ValueError('invalid intake counters')
    return {'v':1,'kind':'heritage_recipient','t':int(now),'n':pub['n'],'e':pub['e'],'received':received,'expected':expected}

def control_snapshot(state):
    p=Path(state)/'heritage-recovery-status.json'
    try:
        if p.is_symlink() or p.stat().st_size>4096:return {}
        doc=json.loads(p.read_bytes())
        if not isinstance(doc,dict):return {}
        return {k:v for k,v in doc.items() if k in ('last_attempt','received','expected','status','error','progress','batch') and (type(v) is int or (k=='status' and v in ('waiting','complete','deferred')) or (k=='error' and v in ('OSError','ValueError','TypeError','KeyError','BadZipFile','TimeoutExpired','HTTPError','URLError','PermissionError','FileNotFoundError')))}
    except (OSError,ValueError,TypeError):return {}

def registry(path):
    raw=Path(path).read_bytes()
    if len(raw)>100_000:raise ValueError('invalid registry size')
    doc=json.loads(raw)
    if not isinstance(doc,dict) or doc.get('schema')!=1 or not isinstance(doc.get('archives'),dict) or not 1<=len(doc['archives'])<=MAX_ORIGINALS:raise ValueError('invalid registry')
    rows=doc['archives']
    if any(not isinstance(i,str) or not IDENT.fullmatch(i) or not isinstance(h,str) or not SHA.fullmatch(h) for i,h in rows.items()) or len(set(rows.values()))!=len(rows):raise ValueError('invalid registry identity')
    return rows

def batches(path,approved):
    doc=json.loads(Path(path).read_bytes());b=doc.get('batches',{'1':list(approved)})
    if not isinstance(b,dict) or not 1<=len(b)<=MAX_BATCHES or set(b)!={str(i) for i in range(1,len(b)+1)}:raise ValueError('invalid batch schedule')
    seen=set();result=[]
    for i in range(1,len(b)+1):
        ids=b[str(i)]
        if not isinstance(ids,list) or not 1<=len(ids)<=200 or len(set(ids))!=len(ids) or any(x not in approved or x in seen for x in ids):raise ValueError('invalid batch members')
        seen.update(ids);result.append((i,{x:approved[x] for x in ids}))
    if seen!=set(approved):raise ValueError('incomplete batch schedule')
    return result

def batch_file(batch):
    if type(batch) is not int or not 1<=batch<=MAX_BATCHES:raise ValueError('invalid batch')
    return 'heritage-intake.json' if batch==1 else f'heritage-intake-{batch:02d}.json'

def read_envelope(token,batch=1):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*a,**kw):return None
    headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','User-Agent':'LEVIF-FLUX-Heritage'}
    try:
        with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(BASE_URL+batch_file(batch)+'?ref='+BRANCH,headers=headers),timeout=10) as r:data=r.read(1_300_001)
    except urllib.error.HTTPError as e:
        if e.code==404:return None
        raise
    if len(data)>1_300_000:raise ValueError('transfer response too large')
    item=json.loads(data)
    if item.get('path')!=batch_file(batch) or item.get('encoding')!='base64' or type(item.get('size')) is not int or not 0<item['size']<=MAX:raise ValueError('invalid transfer')
    raw=base64.b64decode(item['content'])
    if len(raw)!=item['size']:raise ValueError('transfer size mismatch')
    return raw

def unpack(raw,private,public,approved,target,inspect_members,privacy_gate):
    if len(raw)>MAX:raise ValueError('transfer too large')
    env=json.loads(raw)
    if not isinstance(env,dict) or set(env)!={'v','recipient','wrapped','iv','tag','ciphertext'} or env['v']!=1 or env['recipient']!=pub_id(public):raise ValueError('wrong recipient')
    for key,size in (('wrapped',256),('iv',12),('tag',16),('ciphertext',None)):
        value=base64.b64decode(env[key],validate=True)
        if not value or (size is not None and len(value)!=size):raise ValueError('invalid envelope')
    plain=node(DECRYPT,canonical({'private':private.decode('ascii'),'envelope':env}))
    target=keys.private_path(target)
    # Full batch validated before committing any original. Never extract paths from bytes.
    checked=[]
    with zipfile.ZipFile(io.BytesIO(plain)) as z:
        names=inspect_members(z,max_members=200,max_uncompressed=2_000_000)
        if z.testzip() or not names:raise ValueError('transfer integrity')
        for name in names:
            if not name.endswith('.zip') or name[:-4] not in approved:raise ValueError('unknown archive')
            ident=name[:-4];b=z.read(name)
            if sha(b)!=approved[ident]:raise ValueError('unapproved original')
            with zipfile.ZipFile(io.BytesIO(b)) as archive:
                inspect_members(archive)
                if archive.testzip():raise ValueError('archive CRC')
                privacy_gate(archive)
            path=keys.private_path(target/name)
            if path.exists() and sha(keys.bounded(path,MAX))!=approved[ident]:raise ValueError('existing original differs')
            checked.append((path,b,approved[ident]))
    for path,b,digest in checked:
        if not path.exists():
            try:keys.secure_create(path,b)
            except FileExistsError:pass
        if sha(keys.bounded(path,MAX))!=digest:raise ValueError('original write verification failed')
    return len(checked)

def count_exact(target,approved):
    total=0
    for ident,digest in approved.items():
        try:
            if sha(keys.bounded(target/(ident+'.zip'),MAX))==digest:total+=1
        except (OSError,ValueError):pass
    return total

def tick(state,checkout,settings,inspect_members,privacy_gate):
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')=='true' or not control.enabled(settings,'inventory_and_publication'):return
    token=os.environ.get('FLUX_CATALOG_TOKEN')
    if not token:return
    state=Path(state).resolve();now=int(time.time());prior=control_snapshot(state)
    if shutil.disk_usage(state).free<2*1024**3:return
    manifest=Path(__file__).with_name('heritage-register.json')
    result={'last_attempt':now,'received':0,'expected':0,'status':'deferred','batch':0,'progress':0}
    try:
        approved=registry(manifest);result['expected']=len(approved)
        plan=batches(manifest,approved)
        # A successful bounded batch can be followed at the next useful cycle;
        # a missing file, network failure or idle check retains the safety wait.
        if prior.get('expected')==len(approved) and prior.get('progress',0)==0 and 0<=now-prior.get('last_attempt',0)<900:return
        target=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery'/'originals')
        before=count_exact(target,approved);result['received']=before
        if before==len(approved):result['status']='complete'
        else:
            index,subset=next((i,b) for i,b in plan if count_exact(target,b)<len(b));result['batch']=index
            private,public=recipient(state,create=True);raw=read_envelope(token,index)
            if raw is not None:unpack(raw,private,public,subset,target,inspect_members,privacy_gate)
            result['received']=count_exact(target,approved);result['progress']=max(0,result['received']-before)
            result['status']='complete' if result['received']==len(approved) else 'waiting'
    except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:result['error']=type(exc).__name__
    control.atomic_json(state/'heritage-recovery-status.json',result)


def intake_snapshot(state,now):
    d=control_snapshot(state);r,e,t=d.get('received'),d.get('expected'),d.get('last_attempt')
    if type(r) is not int or type(e) is not int or type(t) is not int or not 0<=r<=e<=MAX_ORIGINALS or not 0<t<=now:return None
    batch,progress=d.get('batch',0),d.get('progress',0)
    if type(batch) is not int or type(progress) is not int or not 0<=batch<=MAX_BATCHES or not 0<=progress<=e:return None
    return {'v':1,'kind':'heritage_status','t':int(now),'attempt':t,'received':r,'expected':e,'status':d.get('status'),'error':d.get('error'),'batch':batch,'progress':progress}
