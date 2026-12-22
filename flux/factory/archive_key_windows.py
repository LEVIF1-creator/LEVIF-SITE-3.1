"""Local DPAPI configuration; no generated secret, no secret in arguments or logs."""
import argparse
import ctypes
from ctypes import wintypes
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import warnings

FLAG = "FLUX_ENCRYPTED_STAGING_ENABLED"
MASTER = "FLUX_ARCHIVE_MASTER_HEX"

def private_path(p):
    p = Path(p).absolute()
    if p.resolve() != p or any((q / ".git").exists() for q in (p, *p.parents)):
        raise ValueError("unsafe path")
    for q in (p, *p.parents):
        if q.exists() and getattr(q.lstat(), "st_file_attributes", 0) & 0x400:
            raise ValueError("reparse point")
    return p

def paths(state):
    state = Path(state).resolve()
    root = os.environ.get("LOCALAPPDATA")
    if not root:
        raise ValueError("local profile unavailable")
    namespace = hashlib.sha256(os.path.normcase(str(state)).encode()).hexdigest()[:16]
    base = private_path(Path(root) / "LEVIF" / "TITAN-ARCHIVE" / namespace)
    return base / "master.dpapi", base / "enabled"

def bounded(path, limit):
    path = private_path(path)
    if not path.is_file() or path.stat().st_size > limit:
        raise ValueError("credential invalid")
    return path.read_bytes()

class Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

def dpapi(data, protect):
    if os.name != "nt":
        raise ValueError("Windows required")
    buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    source = Blob(len(data), buf)
    output = Blob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    fn.restype = wintypes.BOOL
    try:
        # CRYPTPROTECT_UI_FORBIDDEN, *not* LOCAL_MACHINE.
        if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
            raise ValueError("DPAPI unavailable")
        return ctypes.string_at(output.pbData, output.cbData)
    finally:
        ctypes.memset(buf, 0, len(data))
        if output.pbData:
            ctypes.memset(output.pbData, 0, output.cbData)
            kernel32.LocalFree(ctypes.cast(output.pbData, ctypes.c_void_p))

def target_from_state(state, checkout_root):
    state = Path(state).resolve()
    checkout = next((p for p in (state, *state.parents) if (p / ".git").exists()), None)
    if state.is_relative_to(Path(checkout_root).resolve()) or checkout is not None:
        checkout = checkout or Path(checkout_root).resolve()
        if state == checkout or state == Path(checkout_root).resolve():
            raise ValueError("unsafe state")
        namespace = hashlib.sha256(os.path.normcase(str(state)).encode("utf8")).hexdigest()[:16]
        return private_path(checkout.parent / (checkout.name+"-TITAN-PRIVATE") / namespace / "commerce-staging")
    return private_path(state / "commerce-staging")

def fingerprint(secret):
    return hashlib.sha256(bytes.fromhex(secret)).hexdigest()

def validate_binding(target, secret):
    binding = private_path(target / ".archive-master-id")
    if bounded(binding, 128).decode("ascii").strip() != fingerprint(secret):
        raise ValueError("archive key binding mismatch")

def explicitly_enabled(state):
    if os.environ.get(FLAG)=="true":return True
    if os.name!="nt":return False
    try:return paths(state)[1].exists()
    except (OSError,ValueError):return False

def resolve_key(state, target, env=None, windows=None):
    """Return status, secret; never mutate process-wide environment."""
    env = os.environ if env is None else env
    windows = (os.name == "nt") if windows is None else windows
    explicit = env.get(FLAG) == "true"
    if not windows: # preserve prior explicit CLI/test mode
        key = env.get(MASTER, "")
        return ("ready", key) if explicit and re.fullmatch(r"[a-fA-F0-9]{64}", key) else ("awaiting_master_key" if explicit else "disabled", None)
    try:
        key_path, marker = paths(state)
        if not marker.exists() and not explicit:
            return "disabled", None
        if not marker.exists():
            if key_path.exists() or (target/".archive-master-id").exists():
                return "awaiting_dpapi_activation",None
            # Preserve the previously supported explicit environment-only CLI use;
            # a local DPAPI configuration, once present, takes precedence.
            key=env.get(MASTER,"")
            return ("ready",key) if re.fullmatch(r"[a-fA-F0-9]{64}",key) else ("awaiting_master_key",None)
        if bounded(marker, 32) != b"enabled-v1\n":
            raise ValueError("bad activation marker")
        raw = dpapi(bounded(key_path, 8192), False)
        key = raw.decode("ascii")
        if not re.fullmatch(r"[a-f0-9]{64}", key):
            raise ValueError("bad master")
        if explicit and env.get(MASTER) and not hmac.compare_digest(env[MASTER].lower(), key):
            return "archive_key_conflict", None
        validate_binding(target, key)
        return "ready", key
    except (OSError, UnicodeError, ValueError):
        return "awaiting_dpapi_recovery", None

def crypto_child_env(master, temporary=None):
    """No GitHub/Stripe/storage credentials or Node preload flags in the encryptor."""
    allowed={"PATH","PATHEXT","SYSTEMROOT","WINDIR","COMSPEC","HOME","USERPROFILE","LOCALAPPDATA","LANG","LC_ALL"}
    child={k:v for k,v in os.environ.items() if k.upper() in allowed}
    child.update({FLAG:"true",MASTER:master})
    if temporary is not None:
        child.update(TEMP=str(temporary),TMP=str(temporary),TMPDIR=str(temporary))
    return child

def secure_create(path, data):
    """Atomic no-clobber; existing local credential or binding is never overwritten."""
    path = private_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    import tempfile
    fd, temp = tempfile.mkstemp(prefix=".key-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp,path)
    finally:
        Path(temp).unlink(missing_ok=True)

def configure(state, checkout_root):
    key_path, marker = paths(state)
    target = target_from_state(state, checkout_root)
    # No key creation while production is running. Existing runner respects runner.lock.
    if not Path(state).is_dir() or not target.is_dir():
        raise ValueError("existing stage not ready")
    lock_path = Path(state).resolve()/"runner.lock"
    with lock_path.open("a+b") as lock:
        import msvcrt
        # PowerShell runner opens lock with FileShare.None; opening already fails if active.
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        if not sys.stdin.isatty():
            raise ValueError("secure interactive session required")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = getpass.getpass("Clé 256 bits (hex), depuis le coffre hors PC : ").lower()
            recovered = getpass.getpass("Relire la même clé depuis sa sauvegarde hors PC : ").lower()
        if not re.fullmatch(r"[a-f0-9]{64}",key) or not hmac.compare_digest(key,recovered):
            raise ValueError("key or recovery confirmation invalid")
        binding = private_path(target/".archive-master-id")
        if binding.exists():
            validate_binding(target,key)
        # Verification read-only of every previous ciphertext. Fail closed on orphan/tamper.
        verifier=Path(checkout_root)/"flux/marketplace/vercel/verify_archive_key_v16.mjs"
        node=shutil.which("node")
        if not node or not verifier.is_file():
            raise ValueError("verifier unavailable")
        temporary=private_path(target/"archive-tmp")
        temporary.mkdir(mode=0o700,exist_ok=True)
        private_path(temporary)
        child_env=crypto_child_env(key,temporary)
        proc=subprocess.run([node,str(verifier),str(target/"encrypted")],env=child_env,
                            capture_output=True,timeout=600,check=True)
        proof=json.loads(proc.stdout)
        if proof.get("verified") is not True:
            raise ValueError("existing archives not verified")
        if key_path.exists():
            if not hmac.compare_digest(dpapi(bounded(key_path,8192),False),key.encode("ascii")):
                raise ValueError("existing credential differs; never overwrite")
        else:
            secure_create(key_path,dpapi(key.encode("ascii"),True))
        if not hmac.compare_digest(dpapi(bounded(key_path,8192),False),key.encode("ascii")):
            raise ValueError("local DPAPI readback failed")
        if not binding.exists():
            secure_create(binding,(fingerprint(key)+"\n").encode("ascii"))
        validate_binding(target,key)
        if marker.exists():
            if bounded(marker,32)!=b"enabled-v1\n":
                raise ValueError("bad activation marker")
        else:
            secure_create(marker,b"enabled-v1\n")
        print("Encrypted staging enabled locally; existing archives verified:",proof["count"])
        # No publication; no payment; no upload; no generation.

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Configure existing archive key privately. Stop TITAN and its watchdog first.")
    parser.add_argument("--state",required=True,type=Path)
    parser.add_argument("--enable",action="store_true",required=True)
    args=parser.parse_args()
    try:
        configure(args.state,Path(__file__).resolve().parents[2])
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,getpass.GetPassWarning):
        print("FLUX archive key configuration refused; prior key/archives kept. Check backup, same Windows account, stopped runner and existing archive integrity.",file=sys.stderr)
        raise SystemExit(1)
