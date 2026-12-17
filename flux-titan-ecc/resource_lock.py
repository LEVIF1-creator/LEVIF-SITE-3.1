"""Cooperative cross-factory lock; both factories must use the same local DB."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

@contextmanager
def reservation(path, factory):
    if factory not in ("FLUX","RIKO"):
        raise ValueError("Unknown factory")
    path=Path(path).resolve()
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(path,timeout=0)
    try:
        try:
            db.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc).lower():
                raise
            yield False
            return
        yield True
    finally:
        db.close()
