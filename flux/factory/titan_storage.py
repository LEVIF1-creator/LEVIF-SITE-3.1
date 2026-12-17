"""Read-only archive inventory. No deletion, upload or extraction."""
import hashlib,zipfile,sqlite3
from pathlib import Path

def inventory(db,root,limit=100):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS storage_scan(path TEXT PRIMARY KEY,size INTEGER,mtime INTEGER);
    CREATE TABLE IF NOT EXISTS storage_members(path TEXT,name TEXT,digest TEXT,bytes INTEGER,PRIMARY KEY(path,name));
    CREATE INDEX IF NOT EXISTS storage_digest ON storage_members(digest);
    """)
    processed=0
    for p in Path(root).rglob("*.zip"):
        st=p.stat()
        key=str(p)
        if db.execute("SELECT 1 FROM storage_scan WHERE path=? AND size=? AND mtime=?",(key,st.st_size,st.st_mtime_ns)).fetchone():continue
        if processed>=limit:break
        try:
            with zipfile.ZipFile(p) as z:
                infos=[i for i in z.infolist() if not i.is_dir()]
                if len(infos)>10000 or sum(i.file_size for i in infos)>256*1024**2:continue
                if len({i.filename for i in infos})!=len(infos):continue
                rows=[]
                for i in infos:
                    with z.open(i) as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
                    rows.append((key,i.filename,digest,i.file_size))
            if p.stat().st_mtime_ns!=st.st_mtime_ns:continue
            with db:
                db.execute("DELETE FROM storage_members WHERE path=?",(key,))
                db.executemany("INSERT INTO storage_members VALUES(?,?,?,?)",rows)
                db.execute("INSERT OR REPLACE INTO storage_scan VALUES(?,?,?)",(key,st.st_size,st.st_mtime_ns))
            processed+=1
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile):continue
    total=db.execute("SELECT coalesce(sum(bytes),0) FROM storage_members").fetchone()[0]
    unique=db.execute("SELECT coalesce(sum(n),0) FROM (SELECT max(bytes) n FROM storage_members GROUP BY digest)").fetchone()[0]
    return {"scanned_archives":db.execute("SELECT count(*) FROM storage_scan").fetchone()[0],"newly_scanned":processed,"logical_member_bytes":total,"unique_member_bytes":unique,"theoretical_uncompressed_savings":total-unique,"deleted_bytes":0}
