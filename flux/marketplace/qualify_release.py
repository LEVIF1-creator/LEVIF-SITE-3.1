"""Register a reviewed release, without enabling payment or publishing a product."""
import argparse, hashlib, json, pathlib, re, sqlite3, stat, zipfile

def qualify(db, root, evidence):
    required=("runtime_test","business_review","privacy_review","license_review","documentation_review")
    if any(evidence.get(k) is not True for k in required):
        raise ValueError("all reviews must pass")
    sku,version,key,digest=(evidence[k] for k in ("sku","version","object_key","sha256"))
    if not re.fullmatch(r"[a-f0-9]{64}",digest):
        raise ValueError("invalid digest")
    root=pathlib.Path(root).resolve()
    p=(root/key).resolve()
    if not p.is_relative_to(root) or not p.is_file() or p.suffix.lower()!=".zip":
        raise ValueError("invalid private archive")
    with p.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
            raise ValueError("digest mismatch")
    with zipfile.ZipFile(p) as z:
        names=z.namelist()
        if len(set(n.casefold() for n in names))!=len(names) or any(
            pathlib.PurePosixPath(n).is_absolute() or ".." in pathlib.PurePosixPath(n).parts
            or "\\" in n or ":" in n for n in names):
            raise ValueError("unsafe archive paths")
        if any(stat.S_ISLNK(i.external_attr>>16) for i in z.infolist()):
            raise ValueError("unsafe symlink")
        if sum(i.file_size for i in z.infolist())>100_000_000 or z.testzip():
            raise ValueError("invalid archive")
    db.execute("PRAGMA foreign_keys=ON")
    with db:
        if not db.execute("SELECT 1 FROM products WHERE sku=?",(sku,)).fetchone():
            raise ValueError("unknown SKU")
        old=db.execute("SELECT object_key,sha256 FROM releases WHERE sku=? AND version=?",(sku,version)).fetchone()
        if old and tuple(old)!=(key,digest):
            raise ValueError("immutable release conflict")
        db.execute("INSERT OR IGNORE INTO releases(sku,version,object_key,sha256,verified) VALUES(?,?,?,?,0)",(sku,version,key,digest))
        db.execute("UPDATE releases SET verified=1 WHERE sku=? AND version=?",(sku,version))
    return {"sku":sku,"version":version,"verified":True,"payment_enabled_by_this_operation":False}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("database");p.add_argument("private_root");p.add_argument("review_json")
    a=p.parse_args()
    with sqlite3.connect(a.database) as db:
        print(json.dumps(qualify(db,a.private_root,json.loads(pathlib.Path(a.review_json).read_text(encoding="utf-8")))))
