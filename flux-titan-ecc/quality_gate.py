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

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument("root")
    p.add_argument("manifest")
    a=p.parse_args()
    errors=audit(a.root,json.loads(Path(a.manifest).read_text(encoding="utf-8")))
    print(json.dumps({"errors":errors,"passed":not errors}))
    raise SystemExit(bool(errors))
