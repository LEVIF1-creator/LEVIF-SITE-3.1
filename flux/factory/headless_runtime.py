"""Stage and recognize the exact FLUX headless action; no scheduler writes."""
import base64,ctypes,hashlib,json,os,re,subprocess,sys,tempfile
from pathlib import Path
import headless_entry as entry


def _hash(path,limit=65536):return entry.digest(path,limit)
def _write_once(path,data):
    if path.exists():
        if entry.local_file(path,len(data)).read_bytes()!=data:raise ValueError('headless file conflict')
        return
    fd,tmp=tempfile.mkstemp(prefix='.flux-headless-stage-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        if os.name=='nt':
            # Same-directory durable move, no replacement of existing target.
            # https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-movefileexw
            move=ctypes.WinDLL('kernel32',use_last_error=True).MoveFileExW
            move.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p,ctypes.c_ulong];move.restype=ctypes.c_int
            if not move(str(tmp),str(path),8):raise ctypes.WinError(ctypes.get_last_error())
        else:
            # Local Linux tests: no-overwrite publication, durable directory entry.
            os.link(tmp,path)
            dfd=os.open(path.parent,os.O_RDONLY)
            try:os.fsync(dfd)
            finally:os.close(dfd)
        if entry.local_file(path,len(data)).read_bytes()!=data:raise ValueError('headless stage readback mismatch')
    finally:Path(tmp).unlink(missing_ok=True)


def _data(state,exe):
    import python_runtime as p
    state=Path(state).resolve();exe=Path(exe).resolve().with_name('python.exe')
    gui=exe.with_name('pythonw.exe');arch=p.architecture()
    if arch not in p.ASSETS or 'flux-python-' not in str(exe).lower() or p.foreign(exe) or not p.valid_core(exe.parent.parent,arch):raise ValueError('unverified private runtime')
    candidate=p.cadence_candidate(state,exe)
    if candidate is None or Path(candidate[0])!=state/'run-factory.ps1':raise ValueError('unverified main runner')
    source=entry.local_file(Path(entry.__file__).resolve(),65536).read_bytes()
    receipt={'schema':1,'state':str(state),'runner_sha':candidate[1],'entry_sha':hashlib.sha256(source).hexdigest(),
             'gui':str(gui),'gui_sha':_hash(gui,32*1024**2),'python':str(exe),'python_sha':_hash(exe,32*1024**2)}
    data=json.dumps(receipt,sort_keys=True,separators=(',',':')).encode('utf-8')
    return state,source,data,receipt


def expected(state,exe,prepare=False):
    """Only an exact known runner/runtime and unchanged staged receipt are accepted."""
    try:
        state=Path(state).resolve()
        if not prepare and not (state/"flux-headless-receipt.json").is_file():return None
        state,source,data,receipt=_data(state,exe)
        launcher=state/'flux-headless-entry.py';rec=state/'flux-headless-receipt.json'
        if prepare:
            _write_once(launcher,source);_write_once(rec,data)
        if entry.local_file(launcher,len(source)).read_bytes()!=source or entry.local_file(rec,len(data)).read_bytes()!=data:return None
        rec_sha=hashlib.sha256(data).hexdigest()
        if '"' in str(launcher):return None
        arguments='-E -s -S -B "'+str(launcher)+'" '+rec_sha
        target={'execute':receipt['gui'],'arguments':arguments,'gui_sha':receipt['gui_sha'],'launcher':str(launcher),
                'launcher_sha':receipt['entry_sha'],'receipt':str(rec),'receipt_sha':rec_sha,
                'runner':str(state/'run-factory.ps1'),'runner_sha':receipt['runner_sha'],'python':receipt['python'],'python_sha':receipt['python_sha']}
        recovery=state/'flux-headless-recovery.json'
        if recovery.exists():
            raw=entry.local_file(recovery,65536).read_bytes();r=json.loads(raw);recovery_sha=hashlib.sha256(raw).hexdigest()
            if r.get('schema')!=1 or r.get('state')!=str(state) or r.get('task')!='LEVIF FLUX TITAN':return None
            if r.get('first')!={'execute':target['execute'],'arguments':target['arguments'],'work':''}:return None
            for key,expected_value in {'gui':target['execute'],'gui_sha':target['gui_sha'],'python':target['python'],'python_sha':target['python_sha'],'runner_sha':target['runner_sha'],'entry_sha':target['launcher_sha'],'receipt_sha':target['receipt_sha']}.items():
                if r.get(key)!=expected_value:return None
            old=r['old'];old_args='-NoProfile -ExecutionPolicy Bypass -File "'+target['runner']+'"'
            if Path(old['execute']).name.lower()!='powershell.exe' or old['arguments'].lower()!=old_args.lower() or old['work']!='':return None
            backup=Path(r['backup']);template=Path(__file__).resolve().with_name('headless_rollback.ps1')
            if backup.parent!=state or not re.fullmatch(r'flux-headless-action-backup-[a-f0-9]{32}\.xml',backup.name) or _hash(backup,1048576)!=r['backup_sha']:return None
            if _hash(template)!=r['rollback_template_sha'] or not re.fullmatch(r'S-1-(?:[0-9]+-)*[0-9]+',r['owner_sid']) or not re.fullmatch(r'[a-f0-9]{64}',r['stable_sha']):return None
            config={'state':str(state),'task':'LEVIF FLUX TITAN','recovery_sha':recovery_sha}
            encoded=base64.b64encode(json.dumps(config,ensure_ascii=False,separators=(',',':')).encode('utf-8')).decode('ascii')
            body=template.read_bytes().decode('utf-8-sig').replace('__RECOVERY_CONFIG__',encoded)
            second='-NoProfile -NonInteractive -EncodedCommand '+base64.b64encode(body.encode('utf-16le')).decode('ascii')
            if len(second)>32000:return None
            system=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
            if not system.is_file():return None
            target.update(second_execute=str(system),second_args_sha=hashlib.sha256(second.encode("utf-8")).hexdigest(),recovery=str(recovery),recovery_sha=recovery_sha,backup=str(backup),backup_sha=r['backup_sha'],owner_sid=r['owner_sid'],stable_sha=r['stable_sha'])
        return target
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return None

# Included in existing PowerShell inspection commands only when a fully verified
# staged identity exists. Hash/readback checks remain independent of task state.
PS_GUARD=r'''
function Test-FluxHeadlessAction($task,$h) {
 if (!$h -or !$h.second_args_sha -or @($task).Count -ne 1 -or @($task.Actions).Count -ne 2 -or [string]$task.Settings.MultipleInstances -ne 'IgnoreNew') {return $false}
 try {
  $me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
  $u=[string]$task.Principal.UserId; $sid=if($u -match '^S-1-'){$u}else{([System.Security.Principal.NTAccount]::new($u)).Translate([System.Security.Principal.SecurityIdentifier]).Value}
  if ($sid -ne $me -or $sid -cne $h.owner_sid -or [string]$task.Principal.LogonType -ne 'Interactive' -or ![string]::IsNullOrWhiteSpace([string]$task.Actions[0].WorkingDirectory) -or [string]$task.Actions[0].Execute -ine $h.execute -or ([string]$task.Actions[0].Arguments).Trim() -cne $h.arguments -or [string]$task.Actions[1].Execute -ine $h.second_execute -or ([string]$task.Actions[1].Arguments).Length -gt 32000 -or ![string]::IsNullOrWhiteSpace([string]$task.Actions[1].WorkingDirectory)) {return $false}
  $argSha=[Security.Cryptography.SHA256]::Create();try{$secondHash=[BitConverter]::ToString($argSha.ComputeHash([Text.Encoding]::UTF8.GetBytes([string]$task.Actions[1].Arguments))).Replace('-','').ToLowerInvariant()}finally{$argSha.Dispose()}
  if ($secondHash -cne $h.second_args_sha){return $false}
  $xml=[xml](Export-ScheduledTask -TaskName 'LEVIF FLUX TITAN' -TaskPath '\' -ErrorAction Stop)
  $stable=@($xml.Task.Principals.OuterXml,$xml.Task.Settings.OuterXml,$xml.Task.Triggers.OuterXml)-join "`n"
  $sha=[Security.Cryptography.SHA256]::Create();try{$stableHash=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($stable))).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}
  if ($stableHash -cne $h.stable_sha){return $false}
  foreach($check in @(@{p=$h.execute;s=$h.gui_sha;n=33554432},@{p=$h.launcher;s=$h.launcher_sha;n=65536},@{p=$h.receipt;s=$h.receipt_sha;n=16384},@{p=$h.runner;s=$h.runner_sha;n=65536},@{p=$h.python;s=$h.python_sha;n=33554432},@{p=$h.recovery;s=$h.recovery_sha;n=65536},@{p=$h.backup;s=$h.backup_sha;n=1048576})) {
   $item=Get-Item -LiteralPath $check.p -ErrorAction Stop
   if ($item.PSIsContainer -or $item.FullName -ine $check.p -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Length -gt $check.n) {return $false}
   $dir=$item.Directory
   while($dir){if($dir.Attributes -band [IO.FileAttributes]::ReparsePoint){return $false};$dir=$dir.Parent}
   $stream=[IO.File]::Open($check.p,[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::Read)
   try {$sha=[Security.Cryptography.SHA256]::Create();try{$actual=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','').ToLowerInvariant()}finally{$sha.Dispose()}}finally{$stream.Dispose()}
   if ($actual -cne $check.s){return $false}
  }
  return $true
 } catch {return $false}
}
'''
