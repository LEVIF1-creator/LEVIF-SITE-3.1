"""One private qualification step per cycle, original FLUX core and independent workloads."""
import json,os,time,zipfile,subprocess
from pathlib import Path
import factory_control as control
import archive_key_windows as keys
import heritage_recovery as recovery
import heritage_failure as failure
import heritage_baseline as baseline
import heritage_core as core
import heritage_independent_workloads as independent

def read_status(state):
    p=Path(state)/'heritage-extended-status.json'
    try:
        if p.is_symlink() or p.stat().st_size>100_000:return {}
        x=json.loads(p.read_bytes())
        return x['products'] if x.get('revision')==1 and isinstance(x.get('products'),dict) else {}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return {}

def tick(state,checkout,settings,inspect,privacy):
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')=='true' or not control.enabled(settings,'inventory_and_publication'):return False
    state=Path(state).resolve()
    snap=control.resource_snapshot(state)
    if (snap.get('available_memory_bytes') or 0)<3*control.GIB or snap.get('disk_free_bytes',0)<2*control.GIB:return False
    stage=keys.private_path(control.private_staging_root(state,checkout)[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'));records=read_status(state)
    import heritage_core_revision as revised
    # The original 39 products share an exact logging helper; recover the
    # corrected stock in the same slot instead of repeating opaque refusals.
    if revised.tick(state,stage,approved,records,inspect,privacy):return True
    revised_records=revised.records(state)
    base_records=baseline.read_status(state)
    candidates=[*independent.NAMES,*(i for i in core.PROFILES if revised_records.get(i,{}).get("status") not in ("revision_passed","review_required"))]
    diagnostic=failure.diagnostic_candidate(records,candidates,int(time.time()))
    for ident in sorted(candidates,key=lambda i:(i!=diagnostic,i in records, records.get(i,{}).get('updated_at',0),candidates.index(i))):
        source=keys.private_path(stage/'originals'/(ident+'.zip'));prior=records.get(ident,{})
        digest=approved.get(ident)
        if not digest or not source.is_file():continue
        if ident in core.PROFILES and revised_records.get(ident,{}).get("status")=="revision_passed":continue
        is_core=ident in core.PROFILES
        candidate=None
        if not is_core:
            bd=base_records.get(ident,{})
            if bd.get('status')!='baseline_passed' or bd.get('windows') is not True or bd.get('original_sha256')!=digest:continue
            revision=bd.get('candidate_revision',1)
            if revision!=baseline.expected_revision(ident):continue
            candidate=keys.private_path(baseline.revision_path(stage,ident,revision))
            if not candidate.is_file():continue
        now=int(time.time())
        if ident!=diagnostic and prior.get('status')=='review_required' and 0<=now-prior.get('updated_at',0)<86400:continue
        try:
            raw=keys.bounded(source,recovery.MAX)
            if recovery.sha(raw)!=digest:raise ValueError('original SHA mismatch')
            if is_core:
                if prior.get('status')=='core_baseline_passed' and prior.get('original_sha256')==digest and prior.get('windows') is True:continue
                proof=core.qualify(raw,ident,digest,inspect,privacy);status='core_baseline_passed'
                if proof['original_sha256']!=digest:raise ValueError('core receipt mismatch')
            else:
                data=keys.bounded(candidate,recovery.MAX)
                sha=recovery.sha(data)
                if sha!=bd.get('candidate_sha256') or sha!=recovery.sha(baseline.build(raw,ident,digest,inspect,privacy,revision,dependency_cache=stage/'dependency-wheel-cache')):raise ValueError('baseline candidate mismatch')
                if prior.get('status')=='independent_passed' and prior.get('original_sha256')==digest and prior.get('candidate_sha256')==sha and prior.get('windows') is True:continue
                proof=independent.qualify(data,ident,inspect,privacy);status='independent_passed'
                proof['candidate_revision']=revision
                if proof.get('candidate_sha256')!=sha or recovery.sha(keys.bounded(candidate,recovery.MAX))!=sha:raise ValueError('candidate changed')
            if proof.get('windows') is not True or recovery.sha(keys.bounded(source,recovery.MAX))!=digest:raise ValueError('source or Windows proof')
            records[ident]={'status':status,'original_sha256':digest,'updated_at':now,**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            records[ident]={'status':'review_required','original_sha256':digest,'updated_at':now,'error':type(e).__name__,'reason':failure.reason(e),**failure.detail(e)}
        diagnostic_time=now if ident==diagnostic else prior.get('diagnostic_rechecked_at')
        if type(diagnostic_time) is int:records[ident]['diagnostic_rechecked_at']=diagnostic_time
        control.atomic_json(state/'heritage-extended-status.json',{'revision':1,'products':records});return True
    return False

def run_fair(state,checkout,settings,inspect,privacy):
    """Alternate the queues. A blocked or empty queue never prevents the other."""
    state=Path(state).resolve();p=state/'heritage-quality-turn.json'
    try:
        if p.is_symlink() or p.stat().st_size>1024:raise ValueError('invalid cursor')
        last=json.loads(p.read_bytes()).get('last')
    except (OSError,ValueError,TypeError,AttributeError):last=None
    import metier_deep
    # Reuse the same qualification slot: rotate the three existing-stock queues.
    actions=(('extended',tick),('baseline',baseline.tick),('metier_deep',metier_deep.tick))
    labels=tuple(x[0] for x in actions)
    offset=(labels.index(last)+1)%len(labels) if last in labels else 0
    order=actions[offset:]+actions[:offset]
    for label,action in order:
        if action(state,checkout,settings,inspect,privacy):
            control.atomic_json(p,{'last':label});return True
    return False

def snapshot(state,now):
    records=read_status(state)
    if not records:return None
    stage=keys.private_path(control.private_staging_root(state,Path(__file__).resolve().parents[2])[0].parent/'heritage-recovery')
    approved=recovery.registry(Path(recovery.__file__).with_name('heritage-register.json'))
    base_records=baseline.read_status(state)
    cores=[];deep=[]
    for ident,rec in records.items():
        try:
            if rec.get('windows') is not True or rec.get('payment_enabled') is not False or approved.get(ident)!=rec.get('original_sha256'):continue
            src=stage/'originals'/(ident+'.zip')
            if recovery.sha(keys.bounded(src,recovery.MAX))!=rec['original_sha256']:continue
            if ident in core.PROFILES and rec['status']=='core_baseline_passed':
                profile=core.PROFILES[ident]
                if rec['tests_run']!=profile['tests'] or rec['commands_run']!=profile['demo_commands'] or rec['checks']!=5 or rec['prototype'] is not profile['prototype']:continue
                cores.append([ident,rec['original_sha256'],rec['tests_run'],rec['commands_run'],rec['tests_ms'],rec['demo_ms'],rec['checks'],rec['prototype']])
            elif ident in independent.NAMES and rec['status']=='independent_passed':
                revision=rec.get('candidate_revision',1);bd=base_records.get(ident,{})
                if revision!=baseline.expected_revision(ident) or bd.get('status')!='baseline_passed' or bd.get('windows') is not True or bd.get('candidate_revision',1)!=revision or bd.get('candidate_sha256')!=rec.get('candidate_sha256') or bd.get('original_sha256')!=rec.get('original_sha256'):continue
                dst=baseline.revision_path(stage,ident,revision)
                if recovery.sha(keys.bounded(dst,recovery.MAX))!=rec['candidate_sha256'] or rec['checks']!=6 or tuple(rec[k] for k in ('input_rows','output_rows','alert_rows'))!=independent.EXPECTED_COUNTS[ident]:continue
                deep.append([ident,rec['original_sha256'],rec['candidate_sha256'],rec['input_rows'],rec['output_rows'],rec['alert_rows'],rec['runtime_ms'],rec['checks']])
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
    report={'v':1,'kind':'heritage_extended','t':int(now),'core_passed':len(cores),'core_expected':len(core.PROFILES),'deep_passed':len(deep),'deep_expected':len(independent.NAMES),'review':sum(isinstance(x,dict) and x.get('status')=='review_required' for x in records.values())}
    # Single rotating exact receipt; independent and core counts remain separate.
    allr=[['core',x] for x in cores]+[['deep',x] for x in deep]
    report['deep_ids']=sorted(row[0] for row in deep)
    report['receipt']=allr[int(now//900)%len(allr)] if allr else None
    return report
