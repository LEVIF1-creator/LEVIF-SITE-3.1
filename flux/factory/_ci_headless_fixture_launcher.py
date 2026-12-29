"""Disposable integration fixture only -- never use to start production FLUX."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(root, digest):
    if os.name != 'nt':
        raise RuntimeError('Native Windows fixture required')
    root = Path(root).resolve(strict=True)
    if not root.name.startswith('flux-headless-fixture-'):
        raise RuntimeError('Fixture root required')
    marker = root / 'fixture.marker'
    if marker.read_text(encoding='ascii') != 'DISPOSABLE-FLUX-FIXTURE':
        raise RuntimeError('Not a disposable fixture')
    runner = root / 'fixture-runner.ps1'
    if runner.is_symlink() or runner.resolve(strict=True) != runner or runner.stat().st_size>65536 or sha(runner)!=digest:
        raise RuntimeError('Invalid fixture script')
    powershell = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    if not powershell.is_file():
        raise RuntimeError('PowerShell missing')
    log = root / 'fixture-output.log'
    env = dict(os.environ, FLUX_HEADLESS_FIXTURE=str(root))
    # Do not open a shared console, do not stop anything, and preserve the child return code.
    get_console=ctypes.windll.kernel32.GetConsoleWindow
    get_console.argtypes=[]
    get_console.restype=ctypes.c_void_p
    if get_console():
        raise RuntimeError('Fixture Python GUI launcher has a console')
    with log.open('ab') as out:
        proc = subprocess.run([str(powershell),'-NoProfile','-ExecutionPolicy','Bypass','-File',str(runner)],
            env=env,cwd=str(root),stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,timeout=45)
    return proc.returncode

if __name__ == '__main__':
    if len(sys.argv)!=3:raise SystemExit(90)
    raise SystemExit(run(sys.argv[1],sys.argv[2]))
