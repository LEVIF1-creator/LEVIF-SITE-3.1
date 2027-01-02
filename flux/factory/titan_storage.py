"""Read-only archive inventory. No deletion, upload or extraction."""
import hashlib,zipfile,sqlite3,time
from pathlib import Path


def _mark_presence(db,key,status,checked):
    db.execute("INSERT OR REPLACE INTO storage_presence VALUES(?,?,?)",(key,status,checked))


def _presence_window(db,limit,checked):
    # Rotate through indexed paths without rescanning or deleting historic members.
    row=db.execute("SELECT last_path FROM storage_presence_cursor WHERE slot=1").fetchone()
    cursor=row[0] if row else ""
    rows=db.execute("SELECT path,size,mtime FROM storage_scan WHERE path>? ORDER BY path LIMIT ?",(cursor,limit)).fetchall()
    if not rows and cursor:
        rows=db.execute("SELECT path,size,mtime FROM storage_scan ORDER BY path LIMIT ?",(limit,)).fetchall()
    for key,size,mtime in rows:
        try:
            st=Path(key).stat()
            status="present" if (st.st_size,st.st_mtime_ns)==(size,mtime) else "changed"
        except FileNotFoundError:status="absent"
        except OSError:status="unknown"
        _mark_presence(db,key,status,checked)
    db.execute("INSERT OR REPLACE INTO storage_presence_cursor VALUES(1,?)",(rows[-1][0] if rows else "",))
    return len(rows)


def inventory(db,root,limit=100):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS storage_scan(path TEXT PRIMARY KEY,size INTEGER,mtime INTEGER);
    CREATE TABLE IF NOT EXISTS storage_members(path TEXT,name TEXT,digest TEXT,bytes INTEGER,PRIMARY KEY(path,name));
    CREATE INDEX IF NOT EXISTS storage_digest ON storage_members(digest);
    CREATE TABLE IF NOT EXISTS storage_presence(path TEXT PRIMARY KEY,status TEXT NOT NULL,checked_at REAL NOT NULL);
    CREATE TABLE IF NOT EXISTS storage_presence_cursor(slot INTEGER PRIMARY KEY,last_path TEXT NOT NULL);
    """)
    processed=0
    unavailable=0
    checked=time.time()
    limit=max(1,min(1000,int(limit)))
    # An interrupted walk is visible, but cannot stop all other storage stages.
    try:
        for p in Path(root).rglob("*.zip"):
            if processed>=limit:break
            key=str(p)
            try:
                st=p.stat()
                if db.execute("SELECT 1 FROM storage_scan WHERE path=? AND size=? AND mtime=?",(key,st.st_size,st.st_mtime_ns)).fetchone():continue
                with zipfile.ZipFile(p) as z:
                    infos=[i for i in z.infolist() if not i.is_dir()]
                    if len(infos)>10000 or sum(i.file_size for i in infos)>256*1024**2:continue
                    if len({i.filename for i in infos})!=len(infos):continue
                    rows=[]
                    for i in infos:
                        with z.open(i) as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
                        rows.append((key,i.filename,digest,i.file_size))
                verify=p.stat()
                if (verify.st_size,verify.st_mtime_ns)!=(st.st_size,st.st_mtime_ns):continue
                with db:
                    db.execute("DELETE FROM storage_members WHERE path=?",(key,))
                    db.executemany("INSERT INTO storage_members VALUES(?,?,?,?)",rows)
                    db.execute("INSERT OR REPLACE INTO storage_scan VALUES(?,?,?)",(key,st.st_size,st.st_mtime_ns))
                    _mark_presence(db,key,"present",checked)
                processed+=1
            except (OSError,ValueError,RuntimeError,zipfile.BadZipFile):
                unavailable+=1
    except OSError:
        unavailable+=1
    with db:
        observed=_presence_window(db,limit,checked)
    total=db.execute("SELECT coalesce(sum(bytes),0) FROM storage_members").fetchone()[0]
    unique=db.execute("SELECT coalesce(sum(n),0) FROM (SELECT max(bytes) n FROM storage_members GROUP BY digest)").fetchone()[0]
    indexed=db.execute("SELECT count(*) FROM storage_scan").fetchone()[0]
    # Historical counters remain compatible. Latest observations are not a
    # census of the current disk; every report explicitly states the window.
    counts=dict(db.execute("SELECT coalesce(p.status,'unchecked'),count(*) FROM storage_scan s LEFT JOIN storage_presence p ON s.path=p.path GROUP BY 1"))
    return {"scanned_archives":indexed,"newly_scanned":processed,"logical_member_bytes":total,"unique_member_bytes":unique,
            "theoretical_uncompressed_savings":total-unique,"deleted_bytes":0,"scan_unavailable":unavailable,
            "presence_last_observed":counts,"presence_checked_this_cycle":observed,
            "presence_complete_this_cycle":observed==indexed,"presence_checked_at":checked}
