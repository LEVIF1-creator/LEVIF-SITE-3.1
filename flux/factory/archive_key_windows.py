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

def confirmed_key(key,recovered):
    """Validate two private inputs; never echo or persist raw values."""
    if not isinstance(key,str) or not isinstance(recovered,str):
        raise ValueError("key or recovery confirmation invalid")
    key=key.lower();recovered=recovered.lower()
    if not re.fullmatch(r"[a-f0-9]{64}",key) or not hmac.compare_digest(key,recovered):
        raise ValueError("key or recovery confirmation invalid")
    return key

def read_backed_up_key():
    if not sys.stdin.isatty():
        raise ValueError("secure interactive session required")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("Clé 256 bits (hex), depuis le coffre hors PC : ")
        recovered = getpass.getpass("Relire la même clé depuis sa sauvegarde hors PC : ")
    return confirmed_key(key,recovered)

def commit_key(state,checkout_root,target,key):
    """Caller holds factory or maintenance lock. No network, no key overwrite."""
    if not isinstance(key,str) or not re.fullmatch(r"[a-f0-9]{64}",key):raise ValueError("invalid archive key")
    explicit=os.environ.get(MASTER)
    if explicit and not hmac.compare_digest(explicit.lower(),key):raise ValueError("explicit archive key conflict")
    key_path,marker=paths(state)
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

    return proof["count"]

def configure(state, checkout_root):
    target = target_from_state(state, checkout_root)
    # Legacy maintenance route retained, with existing runner lock.
    if not Path(state).is_dir() or not target.is_dir():
        raise ValueError("existing stage not ready")
    lock_path = Path(state).resolve()/"runner.lock"
    with lock_path.open("a+b") as lock:
        import msvcrt
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        key=read_backed_up_key()
        count=commit_key(state,checkout_root,target,key)
        print("Encrypted staging enabled locally; existing archives verified:",count)

def pending_path(state):
    key_path,_=paths(state)
    return private_path(key_path.with_name("pending-enrollment.dpapi"))

def enrollment_context(state,checkout_root):
    if os.name!="nt" or not Path(state).is_dir():raise ValueError("existing Windows state required")
    target=target_from_state(state,checkout_root)
    if not target.is_dir():raise ValueError("existing stage not ready")
    key_path,marker=paths(state)
    if marker.exists():raise ValueError("existing active key is not replaced")
    return target,key_path

def _seal_pending(state,target,key_path,key):
    if not isinstance(key,str) or not re.fullmatch(r"[a-f0-9]{64}",key):raise ValueError("invalid archive key")
    if (target/".archive-master-id").exists():validate_binding(target,key)
    if key_path.exists() and not hmac.compare_digest(dpapi(bounded(key_path,8192),False),key.encode("ascii")):
        raise ValueError("existing credential differs; never overwrite")
    pending=pending_path(state)
    if not pending.exists():secure_create(pending,dpapi(key.encode("ascii"),True))
    if not hmac.compare_digest(dpapi(bounded(pending,8192),False),key.encode("ascii")):
        raise ValueError("existing pending credential differs; never overwrite")
    return "pending_enrollment"

def stage_enable_confirmed(state,checkout_root,key,recovered):
    """FLUX UI: masked input already collected in-process, DPAPI only."""
    target,key_path=enrollment_context(state,checkout_root)
    return _seal_pending(state,target,key_path,confirmed_key(key,recovered))

def stage_enable(state,checkout_root):
    """Historical console path, retained for explicitly invoked maintenance."""
    target,key_path=enrollment_context(state,checkout_root)
    _seal_pending(state,target,key_path,read_backed_up_key())
    print("Configuration locale en attente du prochain cycle TITAN. Aucun transfert, aucun paiement.")

def apply_pending(state,checkout_root):
    """Run only inside the existing locked production cycle, before encryption."""
    if os.name!="nt":return "not_windows"
    try:
        pending=pending_path(state)
        if not pending.exists():return "no_pending_enrollment"
        target=target_from_state(state,checkout_root)
        if not target.is_dir():return "awaiting_staging"
        key=dpapi(bounded(pending,8192),False).decode("ascii")
        if not re.fullmatch(r"[a-f0-9]{64}",key):raise ValueError("invalid pending credential")
        key_path,marker=paths(state)
        if marker.exists():
            status,active=resolve_key(state,target)
            if status!="ready" or not hmac.compare_digest(key,active):
                return "archive_key_conflict"
        else:
            commit_key(state,checkout_root,target,key)
        # Activation marker, binding and DPAPI readback have succeeded. Remove
        # only our redundant temporary sealed copy, not the recovery backup.
        if not hmac.compare_digest(dpapi(bounded(pending,8192),False),key.encode("ascii")):
            return "archive_key_conflict"
        pending.unlink()
        return "archive_key_enrolled"
    except (OSError,ValueError,TypeError,KeyError,UnicodeError,subprocess.SubprocessError):
        return "archive_key_enrollment_deferred"

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Configure an independently backed-up archive key privately.")
    parser.add_argument("--state",required=True,type=Path)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--enable",action="store_true",help="legacy maintenance; stop runner first")
    group.add_argument("--stage-enable",action="store_true",help="queue a DPAPI-sealed enrollment for next cycle")
    args=parser.parse_args()
    try:
        (stage_enable if args.stage_enable else configure)(args.state,Path(__file__).resolve().parents[2])
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,getpass.GetPassWarning):
        print("FLUX archive key configuration refused; prior key/archives kept. Check backup, same Windows account, and existing archive integrity.",file=sys.stderr)
        raise SystemExit(1)
