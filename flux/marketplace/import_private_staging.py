"""Import exact TITAN ZIPs from a private transfer inbox. No database or Stripe writes."""
import argparse, hashlib, json, os, re, shutil, stat, tempfile, zipfile
from pathlib import Path, PurePosixPath

MAX_ZIP=100_000_000
MAX_MEMBERS=10000

def private_path(path, webroot):
    path=Path(path).absolute()
    root=path.resolve()
    public=Path(webroot).resolve(strict=True)
    if not public.is_dir() or root!=path or root.is_relative_to(public) or public.is_relative_to(root):
        raise ValueError("private path must be separate from public webroot and not redirected")
    if any((p/".git").exists() for p in (root,*root.parents)):
        raise ValueError("private path inside Git checkout")
    if not root.is_dir():
        raise ValueError("private directory must be provisioned first")
    return root

def digest(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_ZIP:
        raise ValueError("invalid archive file")
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def validate_archive(path, expected):
    if digest(path)!=expected:raise ValueError("digest mismatch")
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if not infos or len(infos)>MAX_MEMBERS or sum(i.file_size for i in infos)>MAX_ZIP:
            raise ValueError("archive limit")
        seen=set()
        for i in infos:
            n=i.filename
            p=PurePosixPath(n)
            if not n or p.is_absolute() or ".." in p.parts or "\\" in n or ":" in n or n.casefold() in seen or stat.S_ISLNK(i.external_attr>>16):
                raise ValueError("unsafe ZIP entry")
            seen.add(n.casefold())
        if z.testzip():raise ValueError("CRC failure")

def import_staging(inbox,private_root,webroot,apply=False):
    inbox=private_path(inbox,webroot)
    root=private_path(private_root,webroot)
    if inbox.is_relative_to(root) or root.is_relative_to(inbox):
        raise ValueError("inbox and delivery storage must be separate")
    manifest=inbox/"delivery-staging.json"
    if manifest.is_symlink() or manifest.stat().st_size>16_000_000:
        raise ValueError("invalid manifest")
    data=json.loads(manifest.read_text(encoding="utf8"))
    if data.get("schema")!=1 or data.get("commercial_release") is not False or data.get("payment_activation") is not False or not isinstance(data.get("items"),list):
        raise ValueError("invalid staging report")
    entries=[]
    seen=set()
    for item in data["items"]:
        if not isinstance(item,dict):raise ValueError("invalid item")
        if item.get("status")!="staged_exact_zip":continue
        sku=item.get("sku","")
        key=item.get("sha256","")
        if not isinstance(sku,str) or not re.fullmatch(r"FLUX-[A-Z0-9-]{1,122}",sku) or sku in seen or not isinstance(key,str) or not re.fullmatch(r"[a-f0-9]{64}",key) or item.get("object_key")!="objects/"+key+".zip" or item.get("sale_enabled") is not False or item.get("commercial_review_required") is not True:
            raise ValueError("invalid or duplicate candidate")
        seen.add(sku)
        entries.append((sku,key))
    objects=root/"objects"
    source_objects=inbox/"objects"
    if objects.resolve()!=objects or source_objects.resolve()!=source_objects:
        raise ValueError("redirected objects directory")
    if apply:objects.mkdir(mode=0o750,exist_ok=True)
    results=[]
    for sku,key in entries:
        name=key+".zip"
        src=source_objects/name
        dst=objects/name
        item={"sku":sku,"sha256":key,"object_key":"objects/"+name,"commercial_review_required":True,"sale_enabled":False}
        results.append(item)
        try:
            if dst.is_symlink() or dst.resolve()!=dst:raise ValueError("unsafe destination")
            if dst.exists():
                try:validate_archive(dst,key)
                except (OSError,ValueError,zipfile.BadZipFile,RuntimeError):
                    item["status"]="destination_conflict";continue
                item["status"]="already_imported";continue
            if src.resolve()!=src:raise ValueError("unsafe source")
            validate_archive(src,key)
            if not apply:
                item["status"]="ready_to_import";continue
            with tempfile.TemporaryDirectory(dir=objects) as temp:
                staged=Path(temp)/name
                shutil.copyfile(src,staged)
                validate_archive(staged,key)
                if os.name!="nt":staged.chmod(0o640)
                try:os.link(staged,dst)
                except FileExistsError:pass
                if dst.is_symlink() or dst.resolve()!=dst:raise ValueError("unsafe destination")
                validate_archive(dst,key)
            item["status"]="imported_exact_zip"
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError):
            item["status"]="rejected_or_deferred"
    from collections import Counter
    return {"schema":1,"applied":apply,"counts":dict(Counter(i["status"] for i in results)),"items":results,"commercial_release":False,"payment_activation":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inbox",required=True)
    p.add_argument("--private-root",required=True)
    p.add_argument("--webroot",required=True)
    p.add_argument("--apply",action="store_true",help="Copy verified files; default is read-only dry run")
    a=p.parse_args()
    report=import_staging(a.inbox,a.private_root,a.webroot,a.apply)
    print(json.dumps(report,indent=2))
    raise SystemExit(1 if any(i["status"] in ("destination_conflict","rejected_or_deferred") for i in report["items"]) else 0)
