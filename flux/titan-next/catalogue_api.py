"""Read-only WSGI catalogue API. Standard library only; deploy behind HTTPS."""
import json, os, re, sqlite3
from urllib.parse import parse_qs
DB=os.environ.get("FLUX_INDEX","titan.sqlite")
def application(environ,start_response):
    def respond(status,data):
        body=json.dumps(data,ensure_ascii=False).encode()
        start_response(status,[("Content-Type","application/json; charset=utf-8"),("Content-Length",str(len(body))),("X-Content-Type-Options","nosniff"),("Cache-Control","no-store")])
        return [body]
    if environ.get("REQUEST_METHOD")!="GET":return respond("405 Method Not Allowed",{"error":"GET required"})
    path=environ.get("PATH_INFO","")
    raw=environ.get("QUERY_STRING","")
    if len(raw)>2048:return respond("400 Bad Request",{"error":"query too long"})
    try:
        args=parse_qs(raw,max_num_fields=8)
        get=lambda k,default="":args.get(k,[default])[0]
        with sqlite3.connect("file:"+os.path.abspath(DB)+"?mode=ro",uri=True) as db:
            db.row_factory=sqlite3.Row
            db.execute("pragma query_only=ON")
            if path=="/product":
                row=db.execute("select * from products where id=?",(get("id"),)).fetchone()
                return respond("200 OK",dict(row)) if row else respond("404 Not Found",{"error":"unknown product"})
            if path!="/search":return respond("404 Not Found",{"error":"unknown route"})
            limit=int(get("limit","24"))
            lane=get("lane");after=get("after");q=get("q")
            if not 1<=limit<=100 or lane not in ("","web","python","make") or len(q)>160 or len(after)>256:raise ValueError()
            tokens=re.findall(r"[^\W_]+",q,re.UNICODE)
            if len(tokens)>12:raise ValueError()
            where=["p.id>?"];params=[after]
            source="products p"
            if tokens:
                source="search join products p on p.id=search.id"
                where.append("search match ?");params.append(" AND ".join('"'+t+'"' for t in tokens))
            if lane:where.append("p.lane=?");params.append(lane)
            rows=db.execute("select p.* from "+source+" where "+" and ".join(where)+" order by p.id limit ?",params+[limit+1]).fetchall()
            return respond("200 OK",{"items":[dict(r) for r in rows[:limit]],"next":rows[limit-1]["id"] if len(rows)>limit else None})
    except ValueError:return respond("400 Bad Request",{"error":"invalid parameters"})
    except sqlite3.Error:return respond("503 Service Unavailable",{"error":"index unavailable"})
