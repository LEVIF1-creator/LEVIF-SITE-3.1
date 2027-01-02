"""Private content-addressed storage. Original archives are never deleted."""
import hashlib,json,os,tempfile,zipfile
from pathlib import Path,PurePosixPath

def digest(data):return hashlib.sha256(data).hexdigest()

def store(archive,root):
    root=Path(root)
    objects=root/"objects"
    objects.mkdir(parents=True,exist_ok=True)
    members=[]
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        if len(infos)>10000 or sum(i.file_size for i in infos)>256*1024*1024:raise ValueError("archive limit")
        seen=set()
        for i in infos:
            name=i.filename
            p=PurePosixPath(name)
            if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name or name.casefold() in seen or (i.external_attr>>16)&0o170000==0o120000:raise ValueError("unsafe member")
            seen.add(name.casefold())
            data=z.read(i)
            key=digest(data)
            dest=objects/key
            if not dest.exists():
                with tempfile.TemporaryDirectory(dir=objects) as d:
                    staged=Path(d)/key
                    staged.write_bytes(data)
                    try:os.link(staged,dest)
                    except FileExistsError:pass
            if digest(dest.read_bytes())!=key:raise ValueError("object corruption")
            members.append({"name":name,"sha256":key})
    return {"schema":1,"members":members}

def restore(manifest,root,destination):
    destination=Path(destination)
    if destination.exists():raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as d:
        staged=Path(d)/"archive.zip"
        with zipfile.ZipFile(staged,"w",zipfile.ZIP_DEFLATED) as z:
            seen=set()
            for item in manifest["members"]:
                key=item["sha256"]
                name=item["name"]
                p=PurePosixPath(name)
                if len(key)!=64 or any(c not in "0123456789abcdef" for c in key):raise ValueError("invalid digest")
                if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name or name.casefold() in seen:raise ValueError("unsafe member")
                seen.add(name.casefold())
                data=(Path(root)/"objects"/key).read_bytes()
                if digest(data)!=key:raise ValueError("object corruption")
                z.writestr(name,data)
        os.link(staged,destination)
    return digest(destination.read_bytes())

def archive_digest(path):
    """Bounded-memory archive identity; reject a changing input."""
    before=path.stat()
    if before.st_size>256*1024*1024:raise ValueError("archive limit")
    hasher=hashlib.sha256();count=0
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            count+=len(chunk)
            if count>256*1024*1024:raise ValueError("archive limit")
            hasher.update(chunk)
    actual=hasher.hexdigest()
    after=path.stat()
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
        raise ValueError("archive changed during hash")
    return actual


def ingest(db,archives,root,limit=20):
    db.execute("CREATE TABLE IF NOT EXISTS object_archives(digest TEXT PRIMARY KEY, manifest TEXT NOT NULL)")
    result={"stored":0,"failed":0,"existing":0}
    for archive in archives:
        if result["stored"]+result["failed"]>=limit:break
        try:
            archive=Path(archive)
            key=archive_digest(archive)
            if db.execute("SELECT 1 FROM object_archives WHERE digest=?",(key,)).fetchone():
                result["existing"]+=1
                continue
            manifest=store(archive,root)
            with tempfile.TemporaryDirectory(dir=root) as d:
                rebuilt=Path(d)/"restored.zip"
                restore(manifest,root,rebuilt)
                with zipfile.ZipFile(rebuilt) as z:
                    if [(i.filename,digest(z.read(i))) for i in z.infolist()]!=[(m["name"],m["sha256"]) for m in manifest["members"]]:raise ValueError("restore mismatch")
            # A changed source never acquires an object manifest under the
            # earlier archive identity. The original ZIP is never modified.
            if archive_digest(archive)!=key:raise ValueError("archive changed during ingestion")
            with db:
                db.execute("INSERT OR IGNORE INTO object_archives VALUES(?,?)",(key,json.dumps(manifest)))
            result["stored"]+=1
        except (OSError,ValueError,zipfile.BadZipFile,RuntimeError):
            result["failed"]+=1
    return result


def ingest_window(db,source_root,root,privacy_gate,limit=20,should_continue=lambda:True):
    """Bound expensive checks using the existing inventory index.

    Observations prioritize unseen/changed paths only; they are not trust
    receipts. Every selected ZIP still undergoes privacy and exact digest
    verification. A rotating historical quota prevents starvation, including
    for same-size rewrites and prior refusals. No archive/object is deleted.
    """
    limit=max(1,min(100,int(limit)))
    source_root=Path(source_root).resolve()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS object_path_observations(path TEXT PRIMARY KEY,size INTEGER,mtime INTEGER,status TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS object_scan_cursor(slot INTEGER PRIMARY KEY,last_path TEXT NOT NULL);
    """)
    # At least one rotating slot even at limit=1. New priority uses
    # inventory metadata only for scheduling, never to skip a selected hash.
    new=db.execute("""SELECT s.path,s.size,s.mtime FROM storage_scan s
      LEFT JOIN object_path_observations o ON s.path=o.path
      WHERE o.path IS NULL OR o.size<>s.size OR o.mtime<>s.mtime
      ORDER BY s.path LIMIT ?""",(limit*3//4,)).fetchall()
    cursor=db.execute("SELECT last_path FROM object_scan_cursor WHERE slot=1").fetchone()
    cursor=cursor[0] if cursor else ""
    excluded=[row[0] for row in new]
    omit=(" AND path NOT IN ("+",".join("?" for _ in excluded)+")") if excluded else ""
    slots=limit-len(new)
    after=db.execute("SELECT path,size,mtime FROM storage_scan WHERE path>?"+omit+" ORDER BY path LIMIT ?",(cursor,*excluded,slots)).fetchall()
    before=db.execute("SELECT path,size,mtime FROM storage_scan WHERE path<=?"+omit+" ORDER BY path LIMIT ?",(cursor,*excluded,slots-len(after))).fetchall()
    window=[(row,False) for row in new]+[(row,True) for row in after+before]
    result={"stored":0,"failed":0,"existing":0,"privacy_rejected":0,
            "attempted":0,"selected":len(window),"stop_reason":"completed"}
    for (key,size,mtime),rotating in window:
        try:
            if not should_continue():result["stop_reason"]="resource_or_operator_gate";break
        except (OSError,ValueError,TypeError):
            result["stop_reason"]="resource_guard_unavailable";break
        result["attempted"]+=1
        p=Path(key).absolute()
        try:
            if p.is_symlink() or p.resolve()!=p or not p.is_relative_to(source_root):
                raise ValueError("unsafe archive location")
            with zipfile.ZipFile(p) as z:privacy_gate(z)
        except Exception:
            result["privacy_rejected"]+=1
            status="rejected"
        else:
            outcome=ingest(db,[p],root,limit=1)
            for k,v in outcome.items():result[k]+=v
            status=next((k for k,v in outcome.items() if v),"failed")
        with db:
            db.execute("INSERT OR REPLACE INTO object_path_observations VALUES(?,?,?,?)",(key,size,mtime,status))
            if rotating:
                db.execute("INSERT OR REPLACE INTO object_scan_cursor VALUES(1,?)",(key,))
    return result
