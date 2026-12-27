"""Bounded additive public metadata publication using existing GitHub repository.

Legacy feed stays intact. A manifest and exact partitions are committed in one
non-force Git data transaction only when the legacy capacity is reached.
No archives, payment activation, credentials, or commercial approvals.
"""
from pathlib import Path
import base64, hashlib, json, re
from urllib import request, error

PREFIX=re.compile(r"[0-9a-f]{1,4}")
SHA=re.compile(r"[a-f0-9]{64}")
SKU=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,184}")
CODE=re.compile(r"[A-Z][0-9]{4}")
ROOT="flux/marketplace/"
MANIFEST=ROOT+"public-catalog-manifest.json"
LEGACY=ROOT+"public-catalog.json"
MAX=900_000
LEAF=650_000
MAX_WRITE=12_000_000
MAX_BATCH=64
FAMILIES={"Python","Make","Web","Application"}
class PartitionError(RuntimeError): pass

def encode(doc):
    return json.dumps(doc,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf8")
def digest(raw):return hashlib.sha256(raw).hexdigest()
def route(sku,split):
    h=digest(sku.encode("utf8"));i=1
    while h[:i] in split:
        i+=1
        if i>4:raise PartitionError("partition capacity")
    return h[:i]

PRIVATE_EVIDENCE_FIELDS=frozenset(("technical_evidence","qualified_revision"))
def public_product(product):
    """Keep the established commercial identity; all qualification proofs stay local."""
    return {k:v for k,v in product.items() if k not in PRIVATE_EVIDENCE_FIELDS}

def index_products(rows):
    if not isinstance(rows,list):raise PartitionError("invalid feed")
    out={}
    for p in rows:
        if not isinstance(p,dict) or not isinstance(p.get("sku"),str) or not SKU.fullmatch(p["sku"]) or p["sku"] in out:
            raise PartitionError("invalid or duplicate SKU")
        out[p["sku"]]=p
    return out

def leaf_data(prefix,rows,limit):
    raw=encode({"schema":1,"products":sorted(rows,key=lambda x:x["sku"])})
    if len(raw)>limit: return None
    codes=sorted({c for p in rows for c in (p.get("occupation_codes",[]) if isinstance(p.get("occupation_codes",[]),list) else []) if isinstance(c,str) and CODE.fullmatch(c)})
    families=sorted({p["family"] for p in rows if isinstance(p.get("family"),str) and p["family"] in FAMILIES})
    return {"file":"public-catalog-parts/"+prefix+".json","bytes":len(raw),"sha256":digest(raw),"count":len(rows),"codes":codes,"families":families},raw

def subdivide(prefix,rows,split,limit):
    item=leaf_data(prefix,rows,limit)
    if item is not None:return {prefix:item}
    if len(prefix)>=4:raise PartitionError("partition capacity")
    split.add(prefix);groups={}
    for p in rows:groups.setdefault(route(p["sku"],split),[]).append(p)
    out={}
    for k,v in sorted(groups.items()):out.update(subdivide(k,v,split,limit))
    return out

def read_manifest(raw):
    try:d=json.loads(raw)
    except (ValueError,TypeError):raise PartitionError("invalid manifest")
    if len(raw)>MAX or not isinstance(d,dict) or d.get("schema")!=2 or not isinstance(d.get("split"),list) or not isinstance(d.get("shards"),dict):raise PartitionError("invalid manifest")
    split=set(d["split"])
    if len(split)!=len(d["split"]) or any(not isinstance(p,str) or not PREFIX.fullmatch(p) or len(p)>=4 or any(p[:i] not in split for i in range(1,len(p))) for p in split):raise PartitionError("invalid partition tree")
    total=0
    for p,entry in d["shards"].items():
        if not PREFIX.fullmatch(p) or p in split or any(p[:i] not in split for i in range(1,len(p))) or not isinstance(entry,dict):raise PartitionError("invalid leaf")
        if entry.get("file")!="public-catalog-parts/"+p+".json" or type(entry.get("bytes")) is not int or not 1<=entry["bytes"]<=MAX or not isinstance(entry.get("sha256"),str) or not SHA.fullmatch(entry["sha256"]) or type(entry.get("count")) is not int or entry["count"]<=0:raise PartitionError("invalid leaf descriptor")
        for field,check in (("codes",lambda x:isinstance(x,str) and CODE.fullmatch(x)),("families",lambda x:isinstance(x,str) and x in FAMILIES)):
            if not isinstance(entry.get(field),list) or not all(check(x) for x in entry[field]) or len(set(entry[field]))!=len(entry[field]):raise PartitionError("invalid filter descriptor")
        total+=entry["count"]
    if d.get("count")!=total:raise PartitionError("invalid count")
    return d

def read_leaf(prefix,entry,raw,split):
    if len(raw)!=entry["bytes"] or digest(raw)!=entry["sha256"]:raise PartitionError("partition digest mismatch")
    d=json.loads(raw)
    if not isinstance(d,dict) or d.get("schema")!=1:raise PartitionError("invalid partition schema")
    rows=list(index_products(d.get("products")).values())
    if len(rows)!=entry["count"] or any(route(p["sku"],split)!=prefix for p in rows):raise PartitionError("partition identity mismatch")
    return rows

class Github:
    def __init__(self,token):
        if not token:raise PartitionError("catalog token missing")
        self.base="https://api.github.com/repos/LEVIF1-creator/LEVIF-SITE-3.1/"
        self.headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","User-Agent":"LEVIF-FLUX-TITAN","X-GitHub-Api-Version":"2022-11-28"}
    def call(self,path,method="GET",payload=None,optional=False):
        data=None if payload is None else encode(payload)
        if data and len(data)>MAX_WRITE:raise PartitionError("publication transaction too large")
        try:
            with request.urlopen(request.Request(self.base+path,data=data,headers={**self.headers,"Content-Type":"application/json"},method=method),timeout=30) as r:
                bounded=r.read(3_000_001)
            if len(bounded)>3_000_000:raise PartitionError("GitHub response too large")
            return json.loads(bounded)
        except error.HTTPError as e:
            if optional and e.code==404:return None
            raise
    def head(self):
        sha=self.call("git/ref/heads/main")["object"]["sha"]
        if not re.fullmatch(r"[a-f0-9]{40}",sha):raise PartitionError("invalid head")
        return sha
    def read(self,path,ref,optional=False):
        item=self.call("contents/"+path+"?ref="+ref,optional=optional)
        if item is None:return None
        if item.get("size",MAX+1)>MAX or item.get("encoding")!="base64" or not isinstance(item.get("content"),str):raise PartitionError("metadata file exceeds safe read")
        raw=base64.b64decode(item["content"])
        if len(raw)!=item.get("size") or len(raw)>MAX:raise PartitionError("invalid metadata size")
        return raw
    def commit(self,head,files):
        tree=self.call("git/commits/"+head)["tree"]["sha"]
        payload={"base_tree":tree,"tree":[{"path":path,"mode":"100644","type":"blob","content":raw.decode("utf8")} for path,raw in sorted(files.items())]}
        new=self.call("git/trees","POST",payload)["sha"]
        commit=self.call("git/commits","POST",{"message":"FLUX: publish partitioned production metadata","tree":new,"parents":[head]})["sha"]
        result=self.call("git/refs/heads/main","PATCH",{"sha":commit,"force":False})
        if result.get("object",{}).get("sha")!=commit:raise PartitionError("publication not confirmed")

def load_checkpoint(path):
    if path is None or path.is_symlink():return {}
    try:
        v=json.loads(path.read_text(encoding="utf8"))
        return v if isinstance(v,dict) else {}
    except (OSError,ValueError,TypeError):return {}
def save_checkpoint(path,data):
    if path is None or path.is_symlink():return
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        tmp=path.with_suffix(".tmp")
        if tmp.is_symlink():return
        tmp.write_bytes(encode(data));tmp.replace(path)
    except OSError:pass

def valid_historical_evidence(product):
    """Allow only the narrowly defined, source-bound historical proof schema."""
    from heritage_publication import PROFILES,expected_revision
    from heritage_recovery import registry
    proof=product.get("technical_evidence")
    if not isinstance(proof,dict) or set(proof)!={"kind","checks","input_rows","output_rows","alert_rows","runtime_ms","original_sha256","historical_revision"}:
        return False
    profile=next(((ident,data) for ident,data in PROFILES.items() if data[0]==product.get("sku")),None)
    if profile is None:return False
    ident,(_,title,n,rows,alerts,group)=profile
    orig=registry(Path(__file__).with_name("heritage-register.json")).get(ident)
    if group=="metier_deep":
        import metier_deep
        name=next(k for k,p in metier_deep.PROFILES.items() if p["id"]==ident)
        if product.get("occupation_codes")!=[metier_deep.PROFILES[name]["metier"]]:return False
        # Prior published independent proofs remain valid and immutable; the
        # corrected candidate gets its own revision only after a new replay.
        revision=proof["historical_revision"]
        if revision not in (metier_deep.REV,metier_deep.revision(name)):return False
    else:revision=expected_revision(ident,group)
    return (product.get("family")=="Python" and product.get("status")=="fixture_tested"
            and product.get("title")==title and proof["kind"]=="independent_windows_fixture"
            and all(type(proof[k]) is int for k in ("checks","input_rows","output_rows","alert_rows","runtime_ms"))
            and (proof["checks"],proof["input_rows"],proof["output_rows"],proof["alert_rows"])==(6,n,rows,alerts)
            and 0<=proof["runtime_ms"]<=1000000 and isinstance(orig,str) and SHA.fullmatch(orig) is not None
            and proof["original_sha256"]==orig and product.get("sha256")!=orig
            and proof["historical_revision"]==revision)

def publish_partitioned(remote,export,merge,checkpoint=None,limit=LEAF):
    # All reads use one committed snapshot and the final ref move is fast-forward.
    # An ambiguous write is never retried blindly: next cycle re-reads main.
    head=remote.head()
    raw=remote.read(MANIFEST,head,optional=True)
    legacy=remote.read(LEGACY,head,optional=True)
    old=json.loads(legacy) if legacy is not None else {"schema":1,"products":[]}
    if not isinstance(old,dict) or old.get("schema")!=1:raise PartitionError("invalid legacy schema")
    legacy_index=index_products(old.get("products"))
    legacy_rows=list(legacy_index.values())
    incoming=index_products(export["products"])
    allowed={"sku","title","brand","family","status","payment_enabled","sha256","occupation_codes","technical_evidence","qualified_revision","description"}
    from profession_next_workflows import exact_metadata,exact_make_metadata,MAKE_LEGACY_COPY
    from heritage_publication import DESCRIPTIONS as OLD_COPY
    from metier_deep import DESCRIPTIONS as METIER_COPY,SKUS
    HISTORICAL_COPY={**OLD_COPY,**{SKUS[k]:v for k,v in METIER_COPY.items()}}
    copy=exact_metadata()
    make_copy=exact_make_metadata(copy)
    from format_registry import SKUS as STANDALONE
    for p in incoming.values():
        if set(p)-allowed or p.get("payment_enabled") is not False or p.get("status") not in {"fixture_tested","technical_candidate"} or p.get("family") not in FAMILIES or not isinstance(p.get("sha256"),str) or not SHA.fullmatch(p["sha256"]) or not isinstance(p.get("title"),str) or p.get("brand")!="LEVIF FLUX" or not isinstance(p.get("occupation_codes",[]),list) or any(not isinstance(c,str) or not CODE.fullmatch(c) for c in p.get("occupation_codes",[])):raise PartitionError("unsafe public candidate")
        if "description" in p:
            info=copy.get(p["sku"])
            historical=HISTORICAL_COPY.get(p["sku"])
            if historical is not None:
                # Exact, already-public legacy metadata may be replayed as a
                # no-op. No proof is required to preserve that existing row.
                # Any new or changed row still requires physical evidence.
                unchanged=("technical_evidence" not in p and "qualified_revision" not in p
                           and p==public_product(legacy_index.get(p["sku"],{})))
                if p["description"]!=historical or not (unchanged or valid_historical_evidence(p)):
                    raise PartitionError("unsafe historical description")
            elif p["sku"] in STANDALONE:
                # The standalone products are independent contracts, not Python
                # editions. Accept only their registered customer copy and
                # candidate identity; never accept arbitrary descriptions.
                module=STANDALONE[p["sku"]]
                family="Application" if module.GENERATOR=="standalone_app" else "Web"
                if p["family"]!=family or p["status"]!="technical_candidate" or p["title"]!=module.TITLE or p["description"]!=module.DESCRIPTION:
                    raise PartitionError("unsafe standalone candidate description")
            elif p["family"]=="Make":
                edition=make_copy.get(p["sku"])
                if not edition or p["status"]!="technical_candidate" or p["description"] not in (edition[1],MAKE_LEGACY_COPY):
                    raise PartitionError("unsafe Make candidate description")
            elif not info or p["family"]!="Python" or p["status"]!="fixture_tested" or p["description"]!=info[1] or (len(info)==4 and p["sha256"]!=info[3]):
                raise PartitionError("unsafe candidate description")
        if "technical_evidence" in p and not valid_historical_evidence(p):
            raise PartitionError("invalid historical evidence")
        if "qualified_revision" in p:
            from legacy_titan_qualification import valid_revision
            if p.get("status")!="fixture_tested" or p.get("family")!="Python" or not valid_revision(p["sku"],p["sha256"],p["qualified_revision"]):
                raise PartitionError("invalid qualified revision")
    files={};added=0;conflicts=[];dirty=False;pending=0
    # A legacy deployment can contain old private proof summaries. Sanitize its
    # exact rows without changing IDs, payment settings or price fields.
    clean_legacy=[public_product(p) for p in legacy_rows]
    if clean_legacy!=legacy_rows:
        files[LEGACY]=encode({**old,"products":clean_legacy});dirty=True
    legacy_rows=clean_legacy
    if raw is None:
        # Keep customer fields intact; remove internal proof summaries only.
        feed,result=merge(old,{"schema":1,"products":list(incoming.values())})
        split=set();groups={}
        for p in feed["products"]:groups.setdefault(route(p["sku"],split),[]).append(p)
        shards={}
        for prefix,rows in sorted(groups.items()):
            for p,(entry,body) in subdivide(prefix,rows,split,limit).items():
                shards[p]=entry;files[ROOT+entry["file"]]=body
        added=result["added_metadata"];conflicts=result["version_conflicts"];dirty=True
        cache={}
    else:
        manifest=read_manifest(raw)
        split=set(manifest["split"]);shards=dict(manifest["shards"])
        # Legacy feed is preserved. Reconcile any metadata an older runner
        # appended after migration, without replacing an existing version.
        for p in legacy_rows:incoming.setdefault(p["sku"],p)
        groups={}
        for p in incoming.values():groups.setdefault(route(p["sku"],split),[]).append(p)
        # Also process an old shard with no current local export: its customer rows
        # are preserved, but stale proof fields must not survive the migration.
        for prefix in shards:groups.setdefault(prefix,[])
        cache=load_checkpoint(checkpoint);processed=0
        for position,(prefix,rows) in enumerate(sorted(groups.items())):
            old_entry=shards.get(prefix);source=digest(encode({"privacy":1,"rows":sorted((public_product(p) for p in rows),key=lambda p:p["sku"])}))
            remote_hash=old_entry["sha256"] if old_entry else None
            prior=cache.get(prefix)
            if isinstance(prior,dict) and prior.get("source")==source and prior.get("remote")==remote_hash and isinstance(prior.get("conflicts"),list):
                conflicts.extend(x for x in prior["conflicts"] if isinstance(x,str) and SKU.fullmatch(x))
                continue
            if processed>=MAX_BATCH:
                pending=len(groups)-position;break
            processed+=1
            prev=read_leaf(prefix,old_entry,remote.read(ROOT+old_entry["file"],head),split) if old_entry else []
            feed,result=merge({"schema":1,"products":prev},{"schema":1,"products":rows})
            conflicts.extend(result["version_conflicts"])
            if feed["products"]!=prev:
                candidate_split=set(split)
                new_parts=subdivide(prefix,feed["products"],candidate_split,limit)
                proposed={ROOT+entry["file"]:body for entry,body in new_parts.values()}
                if sum(len(x) for x in files.values())+sum(len(x) for x in proposed.values())>MAX_WRITE//2:
                    if not files:raise PartitionError("partition update exceeds safe transaction")
                    pending=len(groups)-position;break
                split=candidate_split
                shards.pop(prefix,None);shards.update({p:entry for p,(entry,_) in new_parts.items()});files.update(proposed)
                dirty=True;added+=result["added_metadata"]
                if prefix in new_parts:cache[prefix]={"source":source,"remote":new_parts[prefix][0]["sha256"],"conflicts":result["version_conflicts"]}
                else:cache.pop(prefix,None)
            else:cache[prefix]={"source":source,"remote":remote_hash,"conflicts":result["version_conflicts"]}
    doc={"schema":2,"count":sum(x["count"] for x in shards.values()),"split":sorted(split),"shards":shards}
    new_raw=encode(doc);read_manifest(new_raw)
    if dirty:
        files[MANIFEST]=new_raw
        remote.commit(head,files)
    save_checkpoint(checkpoint,cache)
    return {"remote_count":doc["count"],"added_metadata":added,"version_conflicts":sorted(set(conflicts)),"attempts":1,"partitioned":True,"pending_partitions":pending}
