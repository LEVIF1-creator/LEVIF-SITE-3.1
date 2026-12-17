from contextlib import closing
"""Initialize persistent marketplace database without replacing existing data."""
import os,sqlite3,pathlib
def initialize(path):
    p=pathlib.Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(p)) as db, db:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(pathlib.Path(__file__).with_name('schema.sql').read_text())
        if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise RuntimeError('database integrity failure')
if __name__=='__main__':initialize(os.environ['FLUX_MARKET_DB'])
