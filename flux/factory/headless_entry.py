"""Private GUI launcher for the existing FLUX PowerShell runner. No scheduler writes."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

MAX_LOG=16*1024**2
MAX_AUX_LOG_TOTAL=64*1024**2


def local_file(path, limit):
    path=Path(path).absolute()
    if path.resolve()!=path or not path.is_file() or path.stat().st_size>limit:
        raise ValueError('invalid private launcher file')
    for p in (path,*path.parents):
        if getattr(p.lstat(),'st_file_attributes',0)&0x400:
            raise ValueError('reparse point')
    return path


def digest(path,limit):
    with local_file(path,limit).open('rb') as src:
        return hashlib.file_digest(src,'sha256').hexdigest()


def checked_launch(receipt_hash):
    if os.name!='nt' or len(receipt_hash)!=64 or any(c not in 'abcdef0123456789' for c in receipt_hash):
        raise ValueError('Windows launcher receipt required')
    script=local_file(__file__,65536)
    state=script.parent
    if script.name!='flux-headless-entry.py':raise ValueError('unexpected launcher name')
    receipt=local_file(state/'flux-headless-receipt.json',16384)
    data=receipt.read_bytes()
    if hashlib.sha256(data).hexdigest()!=receipt_hash:raise ValueError('receipt mismatch')
    r=json.loads(data)
    if set(r)!={'schema','state','runner_sha','entry_sha','gui','gui_sha','python','python_sha'} or r['schema']!=1 or Path(r['state'])!=state:
        raise ValueError('invalid receipt fields')
    if digest(script,65536)!=r['entry_sha']:raise ValueError('launcher mismatch')
    gui=local_file(sys.executable,32*1024**2)
    python=gui.with_name('python.exe')
    if gui.name.lower()!='pythonw.exe' or 'flux-python-' not in str(gui).lower() or gui!=Path(r['gui']) or python!=Path(r['python']):raise ValueError('unexpected private runtime')
    if digest(gui,32*1024**2)!=r['gui_sha'] or digest(python,32*1024**2)!=r['python_sha']:raise ValueError('private runtime changed')
    runner=local_file(state/'run-factory.ps1',65536)
    if digest(runner,65536)!=r['runner_sha']:raise ValueError('runner mismatch')
    get_console=ctypes.windll.kernel32.GetConsoleWindow
    get_console.argtypes=[];get_console.restype=ctypes.c_void_p
    if get_console():raise ValueError('GUI wrapper unexpectedly attached to console')
    powershell=local_file(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe',32*1024**2)
    return state,[str(powershell),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(runner)]


def relay_output(proc,state):
    """Append bounded per-segment journals without retaining output in RAM.
    Existing runner.log transcript remains authoritative. Never kill a running worker.
    """
    out=None;size=0;index=0;disabled=False;used=0
    try:
        files=list(state.glob('runner-headless-*.log'))
        if len(files)>128:disabled=True
        else:
            for f in files:
                if f.is_symlink() or f.resolve()!=f:disabled=True;break
                used+=f.stat().st_size
                if used>=MAX_AUX_LOG_TOTAL:disabled=True;break
    except OSError:disabled=True
    stamp=f'{time.time_ns()}-{os.getpid()}'
    def close_log(f):
        if f is not None:
            try:f.close()
            except OSError:pass
    try:
        while True:
            block=proc.stdout.read(65536)
            if not block:break
            offset=0
            while offset<len(block):
                if not disabled and (out is None or size>=MAX_LOG):
                    if out is not None:close_log(out)
                    out=None;size=0;index+=1
                    try:out=(state/f'runner-headless-{stamp}-{index}.log').open('xb')
                    except OSError:disabled=True # keep draining; native transcript still operates
                if not disabled and used>=MAX_AUX_LOG_TOTAL:
                    disabled=True
                    if out is not None:close_log(out);out=None
                n=len(block)-offset if disabled else min(len(block)-offset,MAX_LOG-size,MAX_AUX_LOG_TOTAL-used)
                if out is not None:
                    try:out.write(block[offset:offset+n]);out.flush();used+=n
                    except OSError:close_log(out);out=None;disabled=True
                size+=n;offset+=n
    except OSError:
        # Do not terminate an active runner. The transcript is written by the runner itself.
        pass
    finally:
        if out is not None:close_log(out)
    return proc.wait()


def startup_status(state,receipt_sha,status):
    """Fixed local marker; absence or normal exit never authorizes rollback."""
    path=state/'headless-start-status.json';tmp=None
    try:
        if path.exists() and (path.is_symlink() or path.resolve()!=path):return
        data=json.dumps({'status':status,'receipt_sha':receipt_sha,'t':time.time()},separators=(',',':')).encode('utf-8')
        fd,tmp=tempfile.mkstemp(prefix='.headless-status-',dir=state)
        with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    except OSError:pass
    finally:
        if tmp is not None:
            try:Path(tmp).unlink(missing_ok=True)
            except OSError:pass


def main():
    if len(sys.argv)!=2:return 90
    try:state,args=checked_launch(sys.argv[1])
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return 91
    startup_status(state,sys.argv[1],"starting")
    try:
        proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError:
        startup_status(state,sys.argv[1],"start_failed")
        return 92
    startup_status(state,sys.argv[1],"child_started")
    # No timeout, terminate or kill on a real production process.
    result=relay_output(proc,state)
    startup_status(state,sys.argv[1],"child_exited")
    return result

if __name__=='__main__':raise SystemExit(main())
