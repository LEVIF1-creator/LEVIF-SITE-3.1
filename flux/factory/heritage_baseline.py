"""Private, bounded baseline requalification of exact historical FLUX archives.

Original test replay + installed launcher and archive integrity. Not independent
business acceptance; never implies sale, publication or a new product.
"""
import io,json,os,re,sys,subprocess,tempfile,time,zipfile
from pathlib import Path,PurePosixPath
import heritage_recovery as recovery
import heritage_failure as failure
import heritage_qualification as deep

PROFILES=json.loads(Path(__file__).with_name('heritage-baseline-profiles.json').read_text(encoding='utf8'))
START=deep.START
# Exact original source -> corrected source. Never modify the recovered original.
FSYNC_REVISIONS={'D1234-PRETS-V1': ('6c6767dcc72b9d71614630bc88371d64c50662447f4e958829edbce3f39e7206', '1c26ea436f030b1d166598677103a06efb41d50b2376c20104b2fbc10bd2e9d1'), 'F1201-AVENANTS-V1': ('c6e8f8ea04e1129159c5f22668243195194926fb63ccb8c92be8f573c8b2e264', 'd778fc04a9b427f8d6444926747ef8b5a89c9c667e3381d6c47c436aaa6bcd28'), 'F25-PLACES-V1': ('990a5fcb2537ef065d27b66b060182e2fbd237b1091f0ade85e8d80c6a2f2b24', '2be7d21d7c70dfff8135d32e7e5bc21643c128ad8e0a46df95587f0e0d311806'), 'CHUTES-V1': ('b78a5d83109943d3c992e1b18dce22f649327eb16972171cbb7444c896059c70', '6dfb5bd9e55c99b8572a352670fd4a7c35663cb85a7bcc56e1bd7c245a57bbef'), 'CONSIGNES-V1': ('168a94917b0e1b47e5a651f14b415f018e1a5e369e546440c1e05e9de879334a', 'e8217ba948db875f2fc30716601bdc5b9426344004a3db675f2af7a46f2b4662'), 'E1310-EPREUVES-V1': ('eef9d02687b848f85f1d079a27ffd23a12fe5e14897bcbd113d1c9e8e3117512', '8568b3f33fcdee7e61ecfe044165741b95343ba7b040b240119d10cba3b2ca88'), 'RESERVE-STOCK-V1': ('2a5c0ed54ccc2f5965ecb95089c2e6114a9368dc28fba0d498711570d10704a1', '14957c9fe20e75f09363210fe0045b2f073b8dff0e0b26e4ff1d579e9ce04016')}
FSYNC_OLD=b"with q.open('rb') as f:os.fsync(f.fileno())"
FSYNC_NEW=b"with q.open('r+b') as f:os.fsync(f.fileno())"
def revision_path(stage,ident,revision):
    if type(revision) is not int or revision not in (1,2):raise ValueError("unsupported baseline revision")
    return stage/"baseline"/(ident+"-baseline"+str(revision)+".zip")

def patch_fsync(ident,source):
    expected,corrected=FSYNC_REVISIONS[ident]
    if recovery.sha(source)!=expected or source.count(FSYNC_OLD)!=1:raise ValueError("fsync source changed")
    result=source.replace(FSYNC_OLD,FSYNC_NEW,1)
    if recovery.sha(result)!=corrected:raise ValueError("fsync revision mismatch")
    return result
# Test-only circuit breaker, not a sandbox for untrusted code.
GUARD=b'''import socket,ipaddress
def local(a):
    if not isinstance(a,tuple):return False
    if a[0]=='localhost':return True
    try:return ipaddress.ip_address(a[0]).is_loopback
    except (ValueError,TypeError):return False
_c=socket.socket.connect;_ce=socket.socket.connect_ex;_s=socket.socket.sendto;_a=socket.getaddrinfo
def connect(self,address):
    if not local(address):raise OSError("FLUX offline qualification")
    return _c(self,address)
def connect_ex(self,address):
    if not local(address):raise OSError("FLUX offline qualification")
    return _ce(self,address)
def sendto(self,data,*args):
    if not args or not local(args[-1]):raise OSError("FLUX offline qualification")
    return _s(self,data,*args)
def addr(host,*args,**kw):
    if host is not None and not local((host,0)):raise OSError("FLUX offline qualification")
    return _a(host,*args,**kw)
socket.socket.connect=connect;socket.socket.connect_ex=connect_ex;socket.socket.sendto=sendto;socket.getaddrinfo=addr
'''

def build(raw,ident,expected_outer,inspect,privacy,revision=1):
    if recovery.sha(raw)!=expected_outer:raise ValueError('original SHA mismatch')
    p=PROFILES[ident]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inspect(z);privacy(z)
        inner=[n for n in z.namelist() if n.endswith('.zip')]
        if len(inner)!=1:raise ValueError('wrapper')
        b=z.read(inner[0]);receipt=json.loads(z.read('RECETTE-LINUX.json'))
        if recovery.sha(b)!=p['inner_sha256'] or receipt.get('archive_sha256')!=p['inner_sha256'] or receipt.get('produit')!=ident or receipt.get('commande')!=[p['app'],p['fixture'],'--sortie'] or receipt.get('sorties')!=p['report_members'] or receipt.get('tests')!=p['tests'] or receipt.get('refuses_ecrasement') is not True:
            raise ValueError('receipt mismatch')
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        inspect(z);privacy(z);names=[n for n in z.namelist() if not n.endswith('/')]
        parents={PurePosixPath(n).parts[0] for n in names}
        prefix=next(iter(parents))+'/' if len(parents)==1 and all('/' in n for n in names) else ''
        original={n.removeprefix(prefix):z.read(n) for n in names}
    if p['app'] not in original or p['fixture'] not in original:raise ValueError('source incomplete')
    content=dict(original)
    if revision==2:
        content[p['app']]=patch_fsync(ident,original[p['app']])
    elif revision!=1:raise ValueError("unsupported baseline revision")
    new={'FLUX-START-WINDOWS.bat':START,'FLUX-LANCER.py':deep.launcher(p['app'],('entree',)),
      'FLUX-GUIDE-FR.txt':('LEVIF FLUX – '+ident+'\nDécompresser complètement. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Renseigner un fichier de données et un nouveau rapport ZIP. Consulter la notice originale et le fichier exemple. Aucun paiement, aucun envoi automatique. Qualification de base distincte de validation métier et licence commerciale.\n').encode('utf8'),
      'FLUX-FILIATION.json':recovery.canonical({'id':ident,'revision':'baseline-'+str(revision),'original_sha256':expected_outer,'inner_sha256':p['inner_sha256'],'original_members':{n:recovery.sha(b) for n,b in original.items()},'payment_enabled':False})}
    if revision==2:
        new['FLUX-REVISION.json']=recovery.canonical({'reason':'Windows writable handle for file sync; no overwrite guard changes','source':p['app'],'original_sha256':recovery.sha(original[p['app']]),'revised_sha256':recovery.sha(content[p['app']])})
    if set(new)&set(original):raise ValueError('immutable version collision')
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted({**content,**new}.items()):
            info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
    data=out.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        inspect(z);privacy(z)
        if z.testzip() or any(z.read(n)!=b for n,b in content.items()):raise ValueError('candidate changed')
    return data

def qualify(data,ident,inspect,privacy):
    p=PROFILES[ident]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d).resolve();work=root/'product';guard=root/'offline';work.mkdir();guard.mkdir();(guard/'sitecustomize.py').write_bytes(GUARD)
        env=deep.child_env(root);env['PYTHONPATH']=str(guard)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inspect(z);privacy(z)
            for n in z.namelist():
                if n.endswith('/'):continue
                dst=work/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(z.read(n))
        # Run separately so test-created files cannot affect launcher checks.
        fixture=work/p['fixture'];before=recovery.sha(fixture.read_bytes())
        begin=time.perf_counter()
        r=subprocess.run([sys.executable,'-X','utf8','-B','-m','unittest','discover','-v'],cwd=work,env=env,capture_output=True,encoding='utf8',errors='replace',timeout=60)
        output=r.stdout+'\n'+r.stderr;match=re.search(r'Ran (\d+) tests? in',output)
        if r.returncode or not match or int(match[1])!=p['tests'] or 'skipped=' in output:raise failure.test_failure('original_tests_failed',output,work)
        tests_ms=int((time.perf_counter()-begin)*1000)
        if recovery.sha(fixture.read_bytes())!=before:raise ValueError('fixture modified')
        # Original CLI output and the new interactive Windows launcher must agree.
        a=root/'original-report.zip';b=root/'rapport avec espaces.zip'
        args=[sys.executable,'-X','utf8','-B',str(work/p['app']),str(fixture),'--sortie',str(a)]
        r1=subprocess.run(args,cwd=work,env=env,capture_output=True,timeout=30)
        launcher=[sys.executable,'-X','utf8','-B',str(work/'FLUX-LANCER.py')]
        begin=time.perf_counter()
        r2=subprocess.run(launcher,input=str(fixture)+'\n'+str(b)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=30)
        launch_ms=int((time.perf_counter()-begin)*1000)
        if r1.returncode!=r2.returncode or r2.returncode not in (0,3) or not a.is_file() or not b.is_file():raise failure.test_failure('launcher_failed',(r1.stderr or b'').decode('utf8',errors='replace')+'\n'+str(r2.stderr or ''))
        with zipfile.ZipFile(a) as za,zipfile.ZipFile(b) as zb:
            inspect(za);inspect(zb)
            if za.testzip() or zb.testzip() or sorted(za.namelist())!=sorted(p['report_members']) or sorted(zb.namelist())!=sorted(p['report_members']) or any(za.read(n)!=zb.read(n) for n in za.namelist()):raise ValueError('launcher report parity')
        before_b=recovery.sha(b.read_bytes())
        r3=subprocess.run(launcher,input=str(fixture)+'\n'+str(b)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if r3.returncode!=2 or recovery.sha(b.read_bytes())!=before_b:raise ValueError('overwrite guard')
        bad=root/'invalid.json';bad.write_text('{broken',encoding='utf8');dest=root/'bad.zip'
        r4=subprocess.run(launcher,input=str(bad)+'\n'+str(dest)+'\n',cwd=work,env=env,capture_output=True,encoding='utf8',timeout=15)
        if r4.returncode!=2 or dest.exists() or recovery.sha(fixture.read_bytes())!=before:raise ValueError('invalid input or changed fixture')
        return {'tests_run':int(match[1]),'tests_ms':tests_ms,'launcher_ms':launch_ms,'checks':5,'windows':os.name=='nt','candidate_sha256':recovery.sha(data),'baseline_only':True,'payment_enabled':False}

def read_status(state):
    p=Path(state)/'heritage-baseline-status.json'
    try:
        if p.is_symlink() or p.stat().st_size>500_000:return {}
        doc=json.loads(p.read_bytes())
        return doc['products'] if doc.get('revision')==1 and isinstance(doc.get('products'),dict) else {}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {}

def tick(state,checkout,settings,inspect,privacy):
    """One bounded restored candidate per cycle, after the three deep pilots."""
    import factory_control as control
    import archive_key_windows as keys
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')=='true' or not control.enabled(settings,'inventory_and_publication'):return
    state=Path(state).resolve()
    snap=control.resource_snapshot(state)
    if (snap.get('available_memory_bytes') or 0)<3*control.GIB or snap.get('disk_free_bytes',0)<2*control.GIB:return
    stage=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'));records=read_status(state)
    # First-time candidates before retrying platform-incompatible or failed cases.
    priority={'CADRAN-REPARTI-V1','COUVERTURE-ARCHIVES-V1','ZONES-EXPEDITION-V1','ORDRE-RAYONNAGE-V1'}
    diagnostic=failure.diagnostic_candidate(records,PROFILES,int(time.time()))
    def correction_due(i):
        prior=records.get(i,{})
        return i in FSYNC_REVISIONS and prior.get('status')!='baseline_passed' and prior.get('candidate_revision',1)!=2
    for ident in sorted(PROFILES,key=lambda i:(i!=diagnostic,not correction_due(i),i in records, i not in priority, records.get(i,{}).get('updated_at',0),i)):
        src=keys.private_path(stage/'originals'/(ident+'.zip'));prior=records.get(ident,{})
        old_revision=prior.get('candidate_revision',1)
        revision=2 if ident in FSYNC_REVISIONS and (old_revision==2 or prior.get('status')!='baseline_passed') else 1
        dst=keys.private_path(revision_path(stage,ident,revision))
        digest=approved.get(ident)
        if not digest or not src.is_file():continue
        now=int(time.time())
        if old_revision==revision and ident!=diagnostic and prior.get('status')=='review_required' and 0<=now-prior.get('updated_at',0)<86400:continue
        try:
            raw=keys.bounded(src,recovery.MAX)
            if recovery.sha(raw)!=digest:raise ValueError('original SHA mismatch')
            if prior.get('status')=='baseline_passed' and prior.get('original_sha256')==digest and dst.is_file() and recovery.sha(keys.bounded(dst,recovery.MAX))==prior.get('candidate_sha256'):continue
            candidate=build(raw,ident,digest,inspect,privacy,revision);proof=qualify(candidate,ident,inspect,privacy)
            if not proof['windows']:raise ValueError('Windows baseline required')
            if dst.exists() and recovery.sha(keys.bounded(dst,recovery.MAX))!=proof['candidate_sha256']:raise ValueError('immutable version collision')
            if not dst.exists():
                try:keys.secure_create(dst,candidate)
                except FileExistsError:pass
            if recovery.sha(keys.bounded(dst,recovery.MAX))!=proof['candidate_sha256'] or recovery.sha(keys.bounded(src,recovery.MAX))!=digest:raise ValueError('source or destination changed')
            records[ident]={'status':'baseline_passed','original_sha256':digest,'updated_at':now,'candidate_revision':revision,**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            records[ident]={'status':'review_required','original_sha256':digest,'updated_at':now,'candidate_revision':revision,'error':type(e).__name__,'reason':failure.reason(e),**failure.detail(e)}
        if 'previous_baseline' in prior:records[ident]['previous_baseline']=prior['previous_baseline']
        elif revision!=old_revision and prior:records[ident]['previous_baseline']=prior
        diagnostic_time=now if ident==diagnostic else prior.get('diagnostic_rechecked_at')
        if type(diagnostic_time) is int:records[ident]['diagnostic_rechecked_at']=diagnostic_time
        control.atomic_json(state/'heritage-baseline-status.json',{'revision':1,'products':records});return True

def snapshot(state,now):
    import factory_control as control
    import archive_key_windows as keys
    records=read_status(state);proofs=[]
    if not records:return None
    stage=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'heritage-recovery')
    for ident in PROFILES:
        r=records.get(ident,{})
        if r.get('status')!='baseline_passed' or r.get('windows') is not True or r.get('checks')!=5 or r.get('tests_run')!=PROFILES[ident]['tests']:continue
        try:
            if recovery.sha(keys.bounded(stage/'originals'/(ident+'.zip'),recovery.MAX))!=r['original_sha256'] or recovery.sha(keys.bounded(revision_path(stage,ident,r.get('candidate_revision',1)),recovery.MAX))!=r['candidate_sha256']:continue
            if any(type(r.get(k)) is not int or not 0<=r[k]<=1000000 for k in ('tests_run','tests_ms','launcher_ms')):continue
            proofs.append([ident,r['original_sha256'],r['candidate_sha256'],r['tests_run'],r['tests_ms'],r['launcher_ms'],r['checks']])
        except (OSError,ValueError,KeyError,TypeError):continue
    return {'v':1,'kind':'heritage_baseline','t':int(now),'passed':len(proofs),'review':sum(x.get('status')=='review_required' for x in records.values() if isinstance(x,dict)),'expected':len(PROFILES),'receipt':proofs[int(now//900)%len(proofs)] if proofs else None}
