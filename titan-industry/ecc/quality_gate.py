"""Read-only manifest and ZIP integrity checks; no publication."""
import hashlib
import json
import zipfile
from pathlib import Path, PurePosixPath

def audit(root, manifest):
    root=Path(root).resolve()
    errors=[]
    ids=set()
    for item in manifest:
        ident=item["id"]
        if not isinstance(ident,str) or not ident.strip() or ident in ids:
            errors.append("invalid or duplicate ID: "+str(ident))
        ids.add(ident)
        path=(root/item["archive"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            errors.append("missing or external archive: "+str(ident))
            continue
        with path.open("rb") as stream:
            digest=hashlib.file_digest(stream,"sha256").hexdigest()
        if digest!=item["sha256"]:
            errors.append("hash mismatch: "+str(ident))
        try:
            with zipfile.ZipFile(path) as z:
                entries=z.infolist()
                names=set()
                total=0
                unsafe=False
                for e in entries:
                    n=e.filename.replace(chr(92),"/")
                    p=PurePosixPath(n)
                    total+=e.file_size
                    if p.is_absolute() or ".." in p.parts or ":" in n or n.casefold() in names or (e.external_attr>>16)&0o170000==0o120000:
                        unsafe=True
                    names.add(n.casefold())
                if unsafe or total>500_000_000 or len(entries)>10000:
                    errors.append("unsafe archive: "+str(ident))
                elif not entries or z.testzip() is not None:
                    errors.append("corrupt or empty archive: "+str(ident))
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile):
            errors.append("unreadable archive: "+str(ident))
    return errors

def verify_generated(out, lane, expected):
    """Adapt the real TITAN generator manifest; fail closed before staging."""
    out=Path(out)
    rows=json.loads((out/"manifest.json").read_text(encoding="utf-8"))
    if not isinstance(rows,list) or len(rows)!=expected or expected<1:
        raise ValueError("Unexpected manifest count")
    items=[]
    flag={"python":"sample_and_error_test","web":"browser"}[lane]
    for row in rows:
        name=row["file"]
        if not isinstance(name,str) or Path(name).name!=name or not name.endswith(".zip") or row.get(flag)!="passed":
            raise ValueError("Invalid generator receipt")
        items.append({"id":Path(name).stem.casefold(),"archive":name,"sha256":row["sha256"]})
    if {x["archive"] for x in items}!={p.name for p in out.glob("*.zip")}:
        raise ValueError("Manifest/archive mismatch")
    errors=audit(out,items)
    if errors: raise ValueError("; ".join(errors))
    return items

def stage_registered(root, destination, lot_id, lane, *, verify_only=False):
    """Execute only an existing registered generator, never an agent command."""
    import re, subprocess, sys, tempfile
    root=Path(root).resolve()
    destination=Path(destination).resolve()
    if not re.fullmatch(r"[0-9]{3,8}",lot_id) or lane not in ("python","web"):
        raise ValueError("Unsupported lot/lane")
    q=json.loads((root/"production-queue.json").read_text(encoding="utf-8"))
    lot=next(x for x in q["lots"] if x["id"]==lot_id)
    meta=lot["lanes"][lane]
    expected_script=("package" if lane=="python" else "sites")+lot_id+".py"
    if meta.get("script")!=expected_script or not (root/expected_script).is_file():
        raise ValueError("Generator not registered")
    if not verify_only and (meta.get("status",lot.get("status"))!="ready" or meta.get("artifact")):
        raise ValueError("Lane not approved for new production")
    expected=meta["count"]
    destination.mkdir(parents=True,exist_ok=True)
    final=destination/(lot_id+"-"+lane)
    if final.exists():
        verify_generated(final,lane,expected)
        return final
    with tempfile.TemporaryDirectory(prefix="titan-",dir=destination) as tmp:
        out=Path(tmp)/"output"
        out.mkdir()
        subprocess.run([sys.executable,str(root/expected_script),str(out)],cwd=tmp,check=True,timeout=900)
        items=verify_generated(out,lane,expected)
        # Technical staging is NOT commercial approval; preserve quarantine.
        (out/"ecc-receipt.json").write_text(json.dumps({"lot":lot_id,"lane":lane,"count":len(items),"technical":"passed","commercial":"not_approved"},indent=2),encoding="utf-8")
        out.rename(final)
    return final

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("manifest")
    a=p.parse_args()
    errors=audit(a.root,json.loads(Path(a.manifest).read_text(encoding="utf-8")))
    print(json.dumps({"errors":errors,"passed":not errors}))
    raise SystemExit(bool(errors))
