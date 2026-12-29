"""Stage and recognize the exact FLUX headless action; no scheduler writes."""
import ctypes,hashlib,json,os,subprocess,sys,tempfile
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
        return {'execute':receipt['gui'],'arguments':arguments,'gui_sha':receipt['gui_sha'],'launcher':str(launcher),
                'launcher_sha':receipt['entry_sha'],'receipt':str(rec),'receipt_sha':rec_sha,
                'runner':str(state/'run-factory.ps1'),'runner_sha':receipt['runner_sha'],'python':receipt['python'],'python_sha':receipt['python_sha']}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return None

# Included in existing PowerShell inspection commands only when a fully verified
# staged identity exists. Hash/readback checks remain independent of task state.
PS_GUARD=r'''
function Test-FluxHeadlessAction($task,$h) {
 if (!$h -or @($task).Count -ne 1 -or @($task.Actions).Count -ne 1 -or [string]$task.Settings.MultipleInstances -ne 'IgnoreNew') {return $false}
 try {
  $me=[System.Security.Principal.WindowsIdentity]::GetCurrent().User.Value
  $u=[string]$task.Principal.UserId; $sid=if($u -match '^S-1-'){$u}else{([System.Security.Principal.NTAccount]::new($u)).Translate([System.Security.Principal.SecurityIdentifier]).Value}
  if ($sid -ne $me -or [string]$task.Principal.LogonType -ne 'Interactive' -or ![string]::IsNullOrWhiteSpace([string]$task.Actions[0].WorkingDirectory) -or [string]$task.Actions[0].Execute -ine $h.execute -or ([string]$task.Actions[0].Arguments).Trim() -cne $h.arguments) {return $false}
  foreach($check in @(@{p=$h.execute;s=$h.gui_sha;n=33554432},@{p=$h.launcher;s=$h.launcher_sha;n=65536},@{p=$h.receipt;s=$h.receipt_sha;n=16384},@{p=$h.runner;s=$h.runner_sha;n=65536},@{p=$h.python;s=$h.python_sha;n=33554432})) {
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
