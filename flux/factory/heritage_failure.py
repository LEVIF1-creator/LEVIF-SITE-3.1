"""Private enum-only diagnostic for old FLUX archives awaiting review.
Never sends exception text, paths, fixtures or external identifiers.
"""
import ast,re,subprocess,zipfile
from pathlib import Path

# Exact constant messages raised by FLUX's existing baseline and core gates.
REASONS={
  'original SHA mismatch':'original_integrity','origin changed':'original_integrity','source or destination changed':'source_changed',
  'source or Windows proof':'source_or_platform','Windows baseline required':'platform_required','archive CRC':'archive_crc',
  'wrapper':'archive_wrapper','receipt mismatch':'receipt_mismatch','core receipt mismatch':'receipt_mismatch',
  'baseline candidate mismatch':'candidate_integrity','candidate changed':'candidate_integrity','immutable version collision':'candidate_collision',
  'source incomplete':'entry_missing','identity':'identity_mismatch','missing user entry point':'entry_missing',
  'original tests not all passed':'original_tests_failed','demo failed':'demo_exit_failed','demo incomplete':'demo_report_invalid',
  'original member modified':'source_changed','fixture modified':'fixture_changed','origin changed':'original_integrity',
  'launcher result':'launcher_failed','launcher report parity':'report_difference','overwrite guard':'overwrite_guard_failed',
  'invalid input or changed fixture':'invalid_input_guard_failed',
  'member SHA mismatch':'source_changed','original not registered':'original_integrity','original ZIP corrupt':'archive_crc',
  'source invalid':'source_changed','unexpected path':'invalid_structure','launcher failed':'launcher_failed',
  'independent report mismatch':'report_difference','invalid input':'invalid_input_guard_failed',
  'source input changed':'fixture_changed','Windows proof mismatch':'source_or_platform',
  'candidate revision conflict':'candidate_collision','original or candidate changed':'candidate_integrity',
  'member collision':'candidate_collision','candidate collision':'candidate_collision',
}

CODES=frozenset((*REASONS.values(),'timeout','archive_crc','io_error','invalid_structure','subprocess_error','other_validation'))


EXCEPTIONS=frozenset(('PermissionError','FileNotFoundError','UnicodeEncodeError','UnicodeDecodeError','ImportError','ModuleNotFoundError','AssertionError','OSError','TimeoutExpired','DeprecationWarning','RuntimeError','ValueError','TypeError','KeyError','AttributeError','NotImplementedError','IsADirectoryError','NotADirectoryError','FileExistsError','CalledProcessError','ConnectionError','TimeoutError'))
# Fixed operating-system evidence, not the exception message or any path.
WINDOWS_CODES={2:'WinError2',3:'WinError3',5:'WinError5',32:'WinError32',33:'WinError33',50:'WinError50',1314:'WinError1314'}
EXCEPTIONS=EXCEPTIONS|frozenset(WINDOWS_CODES.values())
DIAGNOSTIC_REVISION=2


class QualificationFailure(ValueError):
    def __init__(self,code,exception=None,test=None):
        super().__init__(code)
        self.code=code;self.exception=exception;self.test=test

def test_failure(code,message,test_root=None):
    """Known exception type and exact function names from the immutable test sources."""
    exception=None;test=None
    # Pair an exception with its own unittest failure block. Previously the
    # first test name could be combined with the last exception in the suite.
    blocks=list(re.finditer(r'(?m)^(?:FAIL|ERROR): (test_[A-Za-z0-9_]{1,60}) \(',message))
    section=message
    if blocks:
        section=message[blocks[0].start():blocks[1].start() if len(blocks)>1 else len(message)]
    for line in section.splitlines()[-200:]:
        found=re.fullmatch(r'([A-Za-z]+):.*',line)
        if found and found.group(1) in EXCEPTIONS:
            exception=found.group(1)
            os_code=re.match(r'(?:OSError|PermissionError|FileNotFoundError|FileExistsError): \[WinError ([0-9]{1,5})\](?: |:|$)',line)
            if os_code:exception=WINDOWS_CODES.get(int(os_code.group(1)),exception)
    if test_root is not None and blocks:
        name=blocks[0].group(1);root=Path(test_root)
        # Do not export arbitrary output strings: require exact test definition.
        for path in list(root.rglob('test*.py'))[:200]:
            try:
                if path.is_symlink() or path.stat().st_size>500_000:continue
                tree=ast.parse(path.read_text(encoding='utf-8-sig'))
                if any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name for n in ast.walk(tree)):
                    test=name;break
            except (OSError,ValueError,SyntaxError):continue
    return QualificationFailure(code,exception,test)

def detail(exc):
    if not isinstance(exc,QualificationFailure):return {}
    result={'diagnostic_revision':DIAGNOSTIC_REVISION}
    if exc.exception in EXCEPTIONS:result['exception_kind']=exc.exception
    if isinstance(exc.test,str) and re.fullmatch(r'test_[A-Za-z0-9_]{1,60}',exc.test):result['test_id']=exc.test
    return result

def reason(exc):
    if isinstance(exc,QualificationFailure) and exc.code in CODES:return exc.code
    if isinstance(exc,subprocess.TimeoutExpired):return 'timeout'
    if isinstance(exc,zipfile.BadZipFile):return 'archive_crc'
    if isinstance(exc,OSError):return 'io_error'
    if isinstance(exc,(TypeError,KeyError,AttributeError)):return 'invalid_structure'
    if isinstance(exc,subprocess.SubprocessError):return 'subprocess_error'
    # Never emit raw exceptions or dynamically constructed messages.
    return REASONS.get(str(exc),'other_validation')

def diagnostic_candidate(records,identities,now):
    """Recheck at most one opaque/old test failure per 15 minutes."""
    known=set(identities)
    previous=max((r.get('diagnostic_rechecked_at',0) for r in records.values() if isinstance(r,dict) and type(r.get('diagnostic_rechecked_at',0)) is int),default=0)
    if 0<=now-previous<900:return None
    eligible=[]
    for ident,r in records.items():
        if ident not in known or not isinstance(r,dict) or r.get('status')!='review_required':continue
        outdated=r.get('reason')=='original_tests_failed' and r.get('diagnostic_revision')!=DIAGNOSTIC_REVISION
        if r.get('reason') in CODES and not outdated:continue
        timestamp=r.get('updated_at')
        if type(timestamp) is int and 900<=now-timestamp:eligible.append((timestamp,ident))
    return min(eligible)[1] if eligible else None

def snapshot(state,now):
    import heritage_baseline as baseline
    import heritage_extended as extended
    import metier_deep as metier
    import heritage_core_revision as revised
    revised_rows=revised.records(state)
    historical={k:v for k,v in extended.read_status(state).items() if revised_rows.get(k,{}).get("status") not in ("revision_passed","review_required")}
    groups=(('baseline',baseline.read_status(state),set(baseline.PROFILES)),
            ('extended',historical,set(extended.core.PROFILES)|set(extended.independent.NAMES)),
            ('core_revision',revised_rows,revised.CORE_IDS),
            ('metier',metier.records(state),set(metier.PROFILES)))
    result={'v':1,'kind':'heritage_failure_diagnostics','t':int(now)}
    total=[]
    unknown=0
    for label,rows,ids in groups:
        for ident,r in rows.items():
            if ident not in ids or not isinstance(r,dict) or r.get('status')!='review_required':continue
            if r.get('reason') not in CODES:unknown+=1;continue
            kind=r.get('exception_kind') or r.get('error');test=r.get('test_id')
            total.append([label,ident,r['reason'],kind if kind in EXCEPTIONS else None,test if isinstance(test,str) and re.fullmatch(r'test_[A-Za-z0-9_]{1,60}',test) else None])
    if not total and not unknown:return None
    total.sort()
    result.update(known=len(total),unknown=unknown,receipt=total[int(now//900)%len(total)] if total else None)
    return result
