"""Private revision of the shared logging helper in the original FLUX core stock.
Only the exact historical common member is amended. Tests, demos and original
archives are immutable; the new archive is qualified separately on Windows.
"""
import io,json,os,time,zipfile,subprocess
from pathlib import Path
import archive_key_windows as keys
import factory_control as control
import heritage_core as core
import heritage_recovery as recovery
import heritage_failure as failure

REVISION='core-log2'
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

def build(raw,ident,expected,inspect,privacy):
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
    lineage={'revision':REVISION,'id':ident,'original_sha256':expected,'changed_member':name,'original_member_sha256':COMMON_SHA,'candidate_member_sha256':recovery.sha(changed),'payment_enabled':False}
    if 'FLUX-ORIGINE-REVISION.json' in members:raise ValueError('candidate collision')
    updated={**members,name:changed,'FLUX-ORIGINE-REVISION.json':recovery.canonical(lineage)}
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(updated.items()):
            info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
    result=out.getvalue()
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        inspect(z);privacy(z)
        if z.testzip() or any(z.read(n)!=b for n,b in updated.items()):raise ValueError('candidate integrity')
    return result

def qualify(raw,ident,expected,inspect,privacy):
    candidate=build(raw,ident,expected,inspect,privacy)
    sha=recovery.sha(candidate);p=core.qualify(candidate,ident,sha,inspect,privacy)
    if p['original_sha256']!=sha:raise ValueError('candidate integrity')
    return candidate,{**p,'original_sha256':expected,'candidate_sha256':sha,'revision':REVISION}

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
        return (ident!=diagnostic,ident in rows, original.get('error')!='PermissionError' and original.get('exception_kind')!='PermissionError',original.get('status')!='review_required',ident)
    for ident in sorted(CORE_IDS,key=rank):
        source=keys.private_path(stage/'originals'/(ident+'.zip'));destination=keys.private_path(stage/'core-revisions'/(ident+'-'+REVISION+'.zip'));digest=approved.get(ident);previous=rows.get(ident,{})
        if not digest or not source.is_file():continue
        if ident!=diagnostic and previous.get('status')=='review_required' and 0<=now-previous.get('updated_at',0)<86400:continue
        try:
            raw=keys.bounded(source,recovery.MAX)
            if recovery.sha(raw)!=digest:raise ValueError('original SHA mismatch')
            if previous.get('status')=='revision_passed' and previous.get('original_sha256')==digest and destination.is_file() and recovery.sha(keys.bounded(destination,recovery.MAX))==previous.get('candidate_sha256'):continue
            candidate,proof=qualify(raw,ident,digest,inspect,privacy)
            if proof['windows'] is not True:raise ValueError('source or Windows proof')
            if not destination.exists():
                try:keys.secure_create(destination,candidate)
                except FileExistsError:pass
            if recovery.sha(keys.bounded(destination,recovery.MAX))!=proof['candidate_sha256'] or recovery.sha(keys.bounded(source,recovery.MAX))!=digest:raise ValueError('candidate revision conflict')
            rows[ident]={'status':'revision_passed','updated_at':now,**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            rows[ident]={'status':'review_required','original_sha256':digest,'updated_at':now,'error':type(e).__name__,'reason':failure.reason(e),**failure.detail(e)}
        diagnostic_time=now if ident==diagnostic else previous.get('diagnostic_rechecked_at')
        if type(diagnostic_time) is int:rows[ident]['diagnostic_rechecked_at']=diagnostic_time
        control.atomic_json(Path(state)/'heritage-core-revision-status.json',{'revision':REVISION,'products':rows});return True
    return False

def snapshot(state,now):
    rows=records(state)
    if not rows:return None
    stage=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'));proofs=[]
    for ident,r in sorted(rows.items()):
        if ident not in CORE_IDS or r.get('status')!='revision_passed' or r.get('windows') is not True or r.get('payment_enabled') is not False:continue
        p=core.PROFILES[ident]
        if (r.get('tests_run'),r.get('commands_run'),r.get('checks'),r.get('prototype'))!=(p['tests'],p['demo_commands'],5,p['prototype']) or r.get('original_sha256')!=approved.get(ident):continue
        try:
            raw=keys.bounded(stage/'originals'/(ident+'.zip'),recovery.MAX);candidate=keys.bounded(stage/'core-revisions'/(ident+'-'+REVISION+'.zip'),recovery.MAX)
            if recovery.sha(raw)!=r['original_sha256'] or recovery.sha(candidate)!=r['candidate_sha256']:continue
            if not all(type(r[k]) is int and 0<=r[k]<=1_000_000 for k in ('tests_ms','demo_ms')):continue
            proofs.append([ident,r['original_sha256'],r['candidate_sha256'],r['tests_run'],r['commands_run'],r['tests_ms'],r['demo_ms'],r['checks'],r['prototype']])
        except (OSError,ValueError,KeyError,TypeError):continue
    return {'v':1,'kind':'heritage_core_revision','t':int(now),'passed':len(proofs),'expected':len(CORE_IDS),'review':sum(x.get('status')=='review_required' for x in rows.values()),'receipt':proofs[int(now//900)%len(proofs)] if proofs else None}
