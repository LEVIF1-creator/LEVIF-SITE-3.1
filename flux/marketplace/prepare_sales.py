"""Generate a sales preparation queue. Never creates or activates Stripe links."""
import argparse,hashlib,json,pathlib,sqlite3
def prepare(db,root):
    root=pathlib.Path(root).resolve()
    db.row_factory=sqlite3.Row
    result=[]
    for r in db.execute("""SELECT p.sku,p.title,p.price_cents,p.currency,r.version,r.object_key,r.sha256
        FROM products p JOIN releases r USING(sku) WHERE r.verified=1 ORDER BY p.sku,r.version"""):
        item={k:r[k] for k in ("sku","title","price_cents","currency","version","sha256")}
        p=(root/r["object_key"]).resolve()
        valid=False
        if p.is_relative_to(root) and p.is_file():
            with p.open("rb") as f:valid=hashlib.file_digest(f,"sha256").hexdigest()==r["sha256"]
        offers=db.execute("SELECT link_id,price_id,enabled FROM offers WHERE sku=? AND version=? AND amount=? AND currency=?",(r["sku"],r["version"],r["price_cents"],r["currency"])).fetchall()
        item["existing_offers"]=[dict(o) for o in offers]
        item["status"]="archive_invalid" if not valid else "existing_offer_review" if offers else "stripe_reconciliation_required"
        item["checkout_open"]=False
        result.append(item)
    return {"schema":1,"items":result,"payment_activation":False}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("database");p.add_argument("private_root");p.add_argument("output")
    a=p.parse_args()
    with sqlite3.connect(a.database) as db:report=prepare(db,a.private_root)
    out=pathlib.Path(a.output);tmp=out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(out)
