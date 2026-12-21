"""Read-only export of existing commercial product metadata, not technical candidates."""
import argparse, json, sqlite3
from pathlib import Path
from contextlib import closing

def export(database):
    uri=Path(database).resolve(strict=True).as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.row_factory=sqlite3.Row
        for row in db.execute("SELECT sku,title,description,family,occupation,tier,price_cents,currency,published FROM products ORDER BY sku"):
            item=dict(row)
            if item["published"] not in (0,1):raise ValueError("invalid publication flag")
            item["published"]=bool(item["published"])
            yield item

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("database")
    p.add_argument("output")
    a=p.parse_args()
    rows=list(export(a.database))
    # Never overwrite an existing export.
    with open(a.output,"x",encoding="utf-8") as f:
        for row in rows:f.write(json.dumps(row,ensure_ascii=False)+"\n")
    print(len(rows))
