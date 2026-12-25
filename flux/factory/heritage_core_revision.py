"""Private revision of the shared logging helper in the original FLUX core stock.
Only the exact historical common member is amended. Tests, demos and original
archives are immutable; the new archive is qualified separately on Windows.
"""
import io,json,os,time,zipfile,subprocess
from pathlib import Path
import archive_key_windows as keys
import factory_control as control
import heritage_core as core
import heritage_baseline as baseline
import heritage_recovery as recovery
import heritage_failure as failure

REVISION='core-log2'
TZ_ID='CORE-F15'
TZ_REVISION='core-log2-tz1'
TZ_WHEEL='tzdata-2026.6-py2.py3-none-any.whl'
TZ_ORIGINAL='83111f7258710d51f1917da6e824a6e5891c2ee24bb3effcd895310ca42556ca'
TZ_REQUIREMENTS='2d838b37eda5306bd663f0cd4f43945fd4e1415cdb950f526775451660617b81'
TZ_SOURCE='0906fe14cdb2b5ee2675bb2fa81bbb6cae14d0e4db7fa132c9216c875aa79a27'
TZ_TEST='61aca45cb4aae1d86b6ade97c4a77d1ee6bc8f0fa78b397b758001a2946e7924'
TZ_PREFIX='produit/PYTHON/src/'

def revision_for(ident):
    return TZ_REVISION if ident==TZ_ID else REVISION

def candidate_path(stage,ident):
    return stage/'core-revisions'/(ident+'-'+revision_for(ident)+'.zip')

def timezone_members(members,expected,cache,inspect,privacy):
    # Windows commonly lacks the IANA database built into the host. Bundle the
    # exact first-party tzdata wheel, including both licence notices, only in F15.
    # No installation into the PC interpreter and no changes to original tests.
    if expected!=TZ_ORIGINAL or any(recovery.sha(members.get(name,b''))!=digest for name,digest in (
        ('produit/PYTHON/requirements.txt',TZ_REQUIREMENTS),
        (TZ_PREFIX+'relances.py',TZ_SOURCE),
        ('produit/PYTHON/tests/test_relances.py',TZ_TEST))):raise ValueError('F15 source integrity')
    if cache is None:raise ValueError('private dependency cache required')
    raw=baseline.verified_wheel(TZ_WHEEL,cache)
    _,size,digest=baseline.WHEEL_LOCK[TZ_WHEEL]
    if len(raw)!=size or recovery.sha(raw)!=digest:raise ValueError('dependency wheel checksum mismatch')
    package={};dist='tzdata-2026.6.dist-info/'
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inspect(z);privacy(z)
        if z.testzip() or len(z.infolist())>1000:raise ValueError('dependency wheel integrity')
        names=set(z.namelist())
        required={'tzdata/__init__.py','tzdata/zoneinfo/Europe/Paris',dist+'licenses/LICENSE',dist+'licenses/licenses/LICENSE_APACHE',dist+'METADATA'}
        if not required<=names:raise ValueError('dependency wheel incomplete')
        for entry in z.infolist():
            n=entry.filename
            if not (n.startswith('tzdata/') or n.startswith(dist)) or n.lower().endswith('.pth'):raise ValueError('unexpected dependency member')
            if not entry.is_dir():package[TZ_PREFIX+n]=z.read(entry)
    if set(package)&set(members):raise ValueError('dependency member collision')
    guide=('LEVIF FLUX – F15 — données de fuseaux horaires\n\n'
           'Le paquet officiel tzdata 2026.6 est fourni intact sous produit/PYTHON/src avec ses licences. '
           'Python utilise la base système IANA si elle existe, sinon cette base locale. '
           'Aucune installation globale ni connexion ne sont nécessaires. Le fuseau Europe/Paris conserve ses changements saisonniers ; '
           'un décalage fixe ne les remplace pas. Pour les évolutions futures des règles horaires, utiliser une nouvelle version qualifiée. '
           'Les fichiers et notices historiques sont conservés.\n').encode('utf8')
    if 'FLUX-DEPENDANCE-FR.txt' in members:raise ValueError('dependency member collision')
    package['FLUX-DEPENDANCE-FR.txt']=guide
    return package,digest

CORE_IDS=frozenset(json.loads(Path(core.__file__).with_name("heritage-core-profiles.json").read_text(encoding="utf8")))
COMMON_SHA='27e5667c42120cb5fa50d9c49f61cdf2def3719752fa254fe54df88c9d1c6a3a'
MARK=b'def get_logger(name: str, logfile: str | os.PathLike | None = None, verbose: bool = False) -> logging.Logger:'
HANDLER=b'''class _ClosingFileHandler(logging.FileHandler):
    """Append each log record without retaining a file lock between records."""
    def emit(self, record):
        self.acquire()
        try:
            super().emit(record)
        finally:
            try:
                if self.stream is not None:
                    stream = self.stream
                    try:
                        stream.flush()
                    finally:
                        self.stream = None
                        stream.close()
            finally:
                self.release()


'''
OLD_CLEAR=b'    logger.handlers.clear()'
NEW_CLEAR=b'    for handler in list(logger.handlers):\n        logger.removeHandler(handler)\n        handler.close()'
OLD_HANDLER=b'        fh = logging.FileHandler(logfile, encoding="utf-8")'
NEW_HANDLER=b'        fh = _ClosingFileHandler(logfile, encoding="utf-8", delay=True)'

def patch_common(data):
    if recovery.sha(data)!=COMMON_SHA:raise ValueError('common source integrity')
    for mark in (MARK,OLD_CLEAR,OLD_HANDLER):
        if data.count(mark)!=1:raise ValueError('common patch context')
    return data.replace(MARK,HANDLER+MARK).replace(OLD_CLEAR,NEW_CLEAR).replace(OLD_HANDLER,NEW_HANDLER)

def build(raw,ident,expected,inspect,privacy,dependency_cache=None):
    if ident not in CORE_IDS or recovery.sha(raw)!=expected:raise ValueError('original SHA mismatch')
    p=core.PROFILES[ident];members={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        inspect(z);privacy(z)
        if z.testzip() or z.read('PRODUIT.txt').decode('utf8').strip().lower()!=p['id']:raise ValueError('identity or CRC')
        for n in z.namelist():
            if not n.endswith('/'):members[n]=z.read(n)
    common=[n for n in members if n.endswith('/flux_common.py')]
    if len(common)!=1:raise ValueError('common member missing or ambiguous')
    name=common[0];changed=patch_common(members[name]);out=io.BytesIO()
    lineage={'revision':revision_for(ident),'id':ident,'original_sha256':expected,'changed_member':name,'original_member_sha256':COMMON_SHA,'candidate_member_sha256':recovery.sha(changed),'payment_enabled':False}
    if 'FLUX-ORIGINE-REVISION.json' in members:raise ValueError('candidate collision')
    extra={}
    if ident==TZ_ID:
        extra,digest=timezone_members(members,expected,dependency_cache,inspect,privacy)
        lineage['dependency']={'wheel':TZ_WHEEL,'sha256':digest,'licences_preserved':True}
    updated={**members,name:changed,**extra,'FLUX-ORIGINE-REVISION.json':recovery.canonical(lineage)}
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(updated.items()):
            info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
    result=out.getvalue()
    if len(result)>recovery.MAX:raise ValueError('candidate exceeds private archive bound')
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        inspect(z);privacy(z)
        if z.testzip() or any(z.read(n)!=b for n,b in updated.items()):raise ValueError('candidate integrity')
    return result

def qualify(raw,ident,expected,inspect,privacy,dependency_cache=None):
    candidate=build(raw,ident,expected,inspect,privacy,dependency_cache)
    sha=recovery.sha(candidate);p=core.qualify(candidate,ident,sha,inspect,privacy)
    if p['original_sha256']!=sha:raise ValueError('candidate integrity')
    return candidate,{**p,'original_sha256':expected,'candidate_sha256':sha,'revision':revision_for(ident)}

def records(state):
    p=Path(state)/'heritage-core-revision-status.json'
    try:
        if p.is_symlink() or p.stat().st_size>100_000:return {}
        doc=json.loads(p.read_bytes());return doc['products'] if doc.get('revision')==REVISION and isinstance(doc.get('products'),dict) else {}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {}

def tick(state,stage,approved,prior,inspect,privacy):
    """Use at most one existing extended stock qualification turn."""
    rows=records(state);now=int(time.time())
    diagnostic=failure.diagnostic_candidate(rows,CORE_IDS,now)
    def rank(ident):
        original=prior.get(ident,{})
        return (not (ident==TZ_ID and rows.get(ident,{}).get("revision")!=TZ_REVISION),ident!=diagnostic,ident in rows, original.get('error')!='PermissionError' and original.get('exception_kind')!='PermissionError',original.get('status')!='review_required',ident)
    for ident in sorted(CORE_IDS,key=rank):
        source=keys.private_path(stage/'originals'/(ident+'.zip'));destination=keys.private_path(candidate_path(stage,ident));digest=approved.get(ident);previous=rows.get(ident,{})
        if not digest or not source.is_file():continue
        tz_due=ident==TZ_ID and (previous.get('revision')!=TZ_REVISION or (type(previous.get('dependency_retry_at')) is int and now>=previous['dependency_retry_at']))
        if ident!=diagnostic and not tz_due and previous.get('status')=='review_required' and 0<=now-previous.get('updated_at',0)<86400:continue
        try:
            raw=keys.bounded(source,recovery.MAX)
            if recovery.sha(raw)!=digest:raise ValueError('original SHA mismatch')
            if previous.get('status')=='revision_passed' and previous.get('revision')==revision_for(ident) and previous.get('original_sha256')==digest and destination.is_file() and recovery.sha(keys.bounded(destination,recovery.MAX))==previous.get('candidate_sha256'):continue
            candidate,proof=qualify(raw,ident,digest,inspect,privacy,stage/'dependency-wheel-cache') if ident==TZ_ID else qualify(raw,ident,digest,inspect,privacy)
            if proof['windows'] is not True:raise ValueError('source or Windows proof')
            if not destination.exists():
                try:keys.secure_create(destination,candidate)
                except FileExistsError:pass
            if recovery.sha(keys.bounded(destination,recovery.MAX))!=proof['candidate_sha256'] or recovery.sha(keys.bounded(source,recovery.MAX))!=digest:raise ValueError('candidate revision conflict')
            rows[ident]={'status':'revision_passed','updated_at':now,**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            rows[ident]={'status':'review_required','revision':revision_for(ident),'original_sha256':digest,'updated_at':now,'error':type(e).__name__,'reason':failure.reason(e),**failure.detail(e)}
            if ident==TZ_ID and isinstance(e,baseline.DependencyUnavailable):rows[ident]['dependency_retry_at']=now+900
        diagnostic_time=now if ident==diagnostic else previous.get('diagnostic_rechecked_at')
        if type(diagnostic_time) is int:rows[ident]['diagnostic_rechecked_at']=diagnostic_time
        control.atomic_json(Path(state)/'heritage-core-revision-status.json',{'revision':REVISION,'products':rows});return True
    return False

def snapshot(state,now):
    rows=records(state)
    if not rows:return None
    stage=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'));proofs=[];tz_fixed=False
    for ident,r in sorted(rows.items()):
        if ident not in CORE_IDS or r.get('status')!='revision_passed' or r.get('revision')!=revision_for(ident) or r.get('windows') is not True or r.get('payment_enabled') is not False:continue
        p=core.PROFILES[ident]
        if (r.get('tests_run'),r.get('commands_run'),r.get('checks'),r.get('prototype'))!=(p['tests'],p['demo_commands'],5,p['prototype']) or r.get('original_sha256')!=approved.get(ident):continue
        try:
            raw=keys.bounded(stage/'originals'/(ident+'.zip'),recovery.MAX);candidate=keys.bounded(candidate_path(stage,ident),recovery.MAX)
            if recovery.sha(raw)!=r['original_sha256'] or recovery.sha(candidate)!=r['candidate_sha256']:continue
            if not all(type(r[k]) is int and 0<=r[k]<=1_000_000 for k in ('tests_ms','demo_ms')):continue
            proofs.append([ident,r['original_sha256'],r['candidate_sha256'],r['tests_run'],r['commands_run'],r['tests_ms'],r['demo_ms'],r['checks'],r['prototype']])
            if ident==TZ_ID:tz_fixed=True
        except (OSError,ValueError,KeyError,TypeError):continue
    return {'v':1,'kind':'heritage_core_revision','t':int(now),'passed':len(proofs),'tz':tz_fixed,'expected':len(CORE_IDS),'review':sum(x.get('status')=='review_required' for x in rows.values()),'receipt':proofs[int(now//900)%len(proofs)] if proofs else None}
