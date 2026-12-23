"""Isolated Windows Node runtime for FLUX; no MSI, registry or system PATH edits."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import stat
import subprocess
import tempfile
import time
import urllib.request
import zipfile

import factory_control as control
from archive_key_windows import private_path

# Official Node LTS release; the archive and extracted executable must both
# match the published signed SHA256 list before execution.
# https://nodejs.org/en/blog/release/v22.24.0/
VERSION="v22.24.0"
RELEASES={
    "x64":("4263b6f719b291ceec663d4416100e745429f3981e76eb97d362409e635e3366",
           "f691be7921d1e32d13307f3ed4ef16958d2ea36b69586c5a51043cbd220ca825"),
    "arm64":("05f458a6f16a9f035b1ee8e007416892b081fc3e3ce89f8f60feba99a8efae61",
             "9f698fb1ce34f5441dda74f36bc1cc3a8ccc0b602117db17fc6c96544d6ed0ac"),
    "x86":("84d57b85e8e4feb8331359194863713979278f5d27e1c50a2cd9a83aacfb532d",
           "028b5b7034737b404997f65a9f594100d8cd39e0f138e0aaa56f2c991d16909d")
}
MAX_ZIP=50*1024**2
MAX_EXE=150*1024**2
RETRY=3600

def architecture():
    machine=(os.environ.get("PROCESSOR_ARCHITEW6432") or platform.machine()).lower()
    return {"amd64":"x64","x86_64":"x64","arm64":"arm64","aarch64":"arm64","x86":"x86","i386":"x86","i686":"x86"}.get(machine)

def digest(path,limit):
    p=private_path(path)
    if not p.is_file() or p.stat().st_size>limit:raise ValueError("invalid runtime file")
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def verified_node(path,arch):
    try:return digest(path,MAX_EXE)==RELEASES[arch][1]
    except (OSError,ValueError,KeyError):return False

def private_install_root(state,checkout):
    stage,_=control.private_staging_root(state,checkout)
    return private_path(stage.parent/"runtime")

def install_directory(root,arch):
    if arch not in RELEASES:raise ValueError("unsupported architecture")
    return private_path(Path(root)/("node-"+VERSION+"-win-"+arch))

def activate(path):
    # A pinned executable is checked locally; never inherit Node preload options
    # or publication credentials for the version probe.
    allowed={"PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC","HOME","USERPROFILE","LOCALAPPDATA","TEMP","TMP"}
    env={k:v for k,v in os.environ.items() if k.upper() in allowed}
    p=subprocess.run([str(path),"--version"],env=env,stdin=subprocess.DEVNULL,
                     capture_output=True,text=True,timeout=10,check=True,
                     creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    if p.stdout.strip()!=VERSION:raise ValueError("runtime version mismatch")
    os.environ["PATH"]=str(Path(path).parent)+os.pathsep+os.environ.get("PATH","")

def extract_verified(archive,root,arch):
    """No extractall, no overwrite: copy only exact verified executable/license."""
    dest=install_directory(root,arch)
    if digest(archive,MAX_ZIP)!=RELEASES[arch][0]:raise ValueError("archive checksum mismatch")
    if dest.exists():
        if verified_node(dest/"node.exe",arch):return dest
        raise ValueError("existing runtime conflict")
    prefix="node-"+VERSION+"-win-"+arch+"/"
    root=private_path(root)
    root.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(prefix=".node-",dir=root))
    try:
        with zipfile.ZipFile(archive) as z:
            names=z.namelist()
            for filename,limit in (("node.exe",MAX_EXE),("LICENSE",2*1024**2)):
                name=prefix+filename
                if names.count(name)!=1:raise ValueError("runtime archive entry missing")
                info=z.getinfo(name)
                if info.is_dir() or stat.S_ISLNK(info.external_attr>>16) or not 0<info.file_size<=limit:
                    raise ValueError("invalid runtime entry")
                with z.open(info) as inp,(tmp/filename).open("xb") as out:
                    remaining=limit
                    while True:
                        block=inp.read(1024*1024)
                        if not block: break
                        remaining-=len(block)
                        if remaining<0:raise ValueError("runtime entry too large")
                        out.write(block)
                    out.flush()
                    os.fsync(out.fileno())
        if not verified_node(tmp/"node.exe",arch):raise ValueError("executable checksum mismatch")
        if dest.exists():raise ValueError("runtime destination appeared")
        # On Windows rename will not replace an existing directory.
        os.rename(tmp,dest)
        return dest
    finally:
        if tmp.exists():shutil.rmtree(tmp)

def download(archive,arch):
    # Fixed official hostname and version, no authorization headers or redirects.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(NoRedirect())
    url="https://nodejs.org/dist/"+VERSION+"/node-"+VERSION+"-win-"+arch+".zip"
    started=time.monotonic()
    size=0
    with opener.open(urllib.request.Request(url,headers={"User-Agent":"LEVIF-FLUX-TITAN-runtime"}),timeout=15) as response,Path(archive).open("xb") as f:
        while True:
            if time.monotonic()-started>180:raise TimeoutError("runtime download deadline")
            block=response.read(1024*1024)
            if not block:break
            size+=len(block)
            if size>MAX_ZIP:raise ValueError("runtime size limit")
            f.write(block)
        f.flush()
        os.fsync(f.fileno())

def report(state,status,**kw):
    control.atomic_json(Path(state)/"node-runtime-status.json",{"status":status,"updated_at":time.time(),**kw})

def previous_attempt(state):
    try:
        p=Path(state)/"node-runtime-status.json"
        if p.stat().st_size>4096:return 0
        value=json.loads(p.read_text(encoding="utf8")).get("attempt_at")
        return value if type(value) in (int,float) and 0<=value<=time.time() else 0
    except (OSError,ValueError,TypeError,AttributeError):return 0

def provision(state,root,arch,attempt):
    tmp=None
    try:
        root=private_path(root)
        root.mkdir(parents=True,exist_ok=True)
        if shutil.disk_usage(root).free<2*1024**3+512*1024**2:
            report(state,"runtime_low_disk",attempt_at=attempt);return
        # Reuse a complete interrupted download, never overwrite unrelated files.
        tmp=private_path(root/(".download-"+VERSION+"-"+arch))
        marker=tmp/".flux-runtime-download"
        archive=tmp/"node.zip"
        if tmp.exists():
            if not tmp.is_dir() or not marker.is_file() or marker.is_symlink() or marker.stat().st_size>100 or marker.read_text(encoding="ascii")!=VERSION+" "+arch:
                raise ValueError("unrecognized download directory")
            if set(p.name for p in tmp.iterdir())-{"node.zip",".flux-runtime-download"}:raise ValueError("unexpected download files")
            if archive.exists() and digest(archive,MAX_ZIP)!=RELEASES[arch][0]:
                private_path(archive).unlink()  # only this installer's own partial file
        else:
            tmp.mkdir()
            marker.write_text(VERSION+" "+arch,encoding="ascii")
        if not archive.exists():download(archive,arch)
        extract_verified(archive,root,arch)
        report(state,"runtime_verified",attempt_at=attempt)
    except (OSError,ValueError,KeyError,zipfile.BadZipFile):
        report(state,"runtime_deferred",attempt_at=attempt)
    finally:
        # Do not delete unknown directories/files, and leave an interrupted verified
        # download available for resumption. Clean up only the two owned files on success.
        if tmp is not None and tmp.exists():
            try:
                marker=private_path(tmp/".flux-runtime-download")
                if marker.is_file() and marker.stat().st_size<=100 and marker.read_text(encoding="ascii")==VERSION+" "+arch and set(p.name for p in tmp.iterdir())<={"node.zip",".flux-runtime-download"} and verified_node(install_directory(root,arch)/"node.exe",arch):
                    private_path(tmp/"node.zip").unlink(missing_ok=True)
                    marker.unlink();tmp.rmdir()
            except (OSError,ValueError):pass

def prepare(state,checkout,settings,windows=None):
    """Use existing PATH first. Otherwise verify isolated runtime or schedule one bounded download.
    Existing production starts immediately; download is performed only after the cycle.
    """
    if (os.name=="nt" if windows is None else windows) is False:return "not_windows"
    if shutil.which("node"):
        report(state,"runtime_path_available")
        return "runtime_path_available"
    arch=architecture()
    if arch not in RELEASES:
        report(state,"runtime_unsupported_arch");return "runtime_unsupported_arch"
    root=private_install_root(state,checkout)
    dest=install_directory(root,arch)
    if dest.exists():
        if verified_node(dest/"node.exe",arch):
            try:activate(dest/"node.exe")
            except (OSError,ValueError,subprocess.SubprocessError):
                report(state,"runtime_activation_deferred");return "runtime_activation_deferred"
            report(state,"runtime_private_active")
            return "runtime_private_active"
        report(state,"runtime_existing_conflict");return "runtime_existing_conflict"
    # Check standard installation locations, but execute only the exact pinned
    # official binary. Existing arbitrary PATH resolution is unchanged.
    for variable in ("ProgramW6432","ProgramFiles","ProgramFiles(x86)"):
        base=os.environ.get(variable)
        if not base:continue
        path=Path(base)/"nodejs"/"node.exe"
        if verified_node(path,arch):
            try:activate(path)
            except (OSError,ValueError,subprocess.SubprocessError):continue
            report(state,"runtime_standard_active");return "runtime_standard_active"
    if os.environ.get("GITHUB_ACTIONS")=="true" or os.environ.get("FLUX_NODE_AUTO_PROVISION_DISABLED")=="1" or settings["paused"] or not (
            control.enabled(settings,"web") or control.enabled(settings,"sales_preparation")):
        report(state,"runtime_disabled");return "runtime_disabled"
    now=time.time()
    if now-previous_attempt(state)<RETRY:return "runtime_retry_pending"
    return "runtime_pending"

def finish_preparation(state,checkout,settings,status):
    if status!="runtime_pending" or settings["paused"] or os.environ.get("GITHUB_ACTIONS")=="true" or os.environ.get("FLUX_NODE_AUTO_PROVISION_DISABLED")=="1":return
    if not (control.enabled(settings,"web") or control.enabled(settings,"sales_preparation")):return
    now=time.time()
    if now-previous_attempt(state)<RETRY:return
    arch=architecture()
    if arch not in RELEASES:return
    root=private_install_root(state,checkout)
    report(state,"runtime_downloading",attempt_at=now)
    provision(state,root,arch,now)
