"""Private business-needs intake. Ideas never count as manufactured products."""
import hashlib,json,re,sqlite3
import standalone_format as standalone
import format_registry as formats
from titan_intelligence import compile_rule,compile_aggregate,compile_integrity,compile_allocation,compile_pipeline,pipeline_stages,compile_audit,audit_checks,compile_reconcile,reconcile_checks,compile_formula,canonical_formula,FORMULA_LABELS,compile_group_formula,GROUP_LABELS,compile_histogram,compile_sequence_gap,compile_terminology,compile_capacity_assignment,compile_error_budget,compile_restore_evidence,compile_ticket_classifier,compile_price_grid,compile_complaint_queue,compile_channel_contribution,compile_rental_rotation,compile_recipe_cost
from titan_dataflow import compile_dataflow,canonical_program
import titan_typed_ratio as typed_ratio

def compile_curated(spec):
    from build_utilities import CURATED_WORKFLOWS
    name=spec["workflow"]
    if not isinstance(name,str) or name not in CURATED_WORKFLOWS:raise ValueError("unknown curated workflow")
    return CURATED_WORKFLOWS[name]

COMPILERS={'typed_ratio':typed_ratio.compile_typed_ratio,'dataflow':compile_dataflow,'recipe_cost':compile_recipe_cost,'rental_rotation':compile_rental_rotation,'channel_contribution':compile_channel_contribution,'complaint_queue':compile_complaint_queue,'price_grid':compile_price_grid,'ticket_classifier':compile_ticket_classifier,'restore_evidence':compile_restore_evidence,'error_budget':compile_error_budget,'capacity_assignment':compile_capacity_assignment,'terminology':compile_terminology,'sequence_gap':compile_sequence_gap,'histogram':compile_histogram,'curated':compile_curated,'rule':compile_rule,'aggregate':compile_aggregate,'integrity':compile_integrity,'allocation':compile_allocation,'pipeline':compile_pipeline,'audit':compile_audit,'reconcile':compile_reconcile,'formula':compile_formula,'group_formula':compile_group_formula}
FIELDS={**{kind:() for kind in formats.KINDS},'dataflow':('program',),'typed_ratio':('program',),'recipe_cost':(),'rental_rotation':(),'channel_contribution':(),'complaint_queue':(),'price_grid':(),'ticket_classifier':(),'restore_evidence':(),'error_budget':(),'capacity_assignment':(),'terminology':(),'sequence_gap':(),'histogram':(),'group_formula':('expression','reduction'),'formula':('expression',),'reconcile':('checks',),'audit':('checks',),'pipeline':('stages',),'curated':('workflow',),'rule':('identifier','actual','threshold','operator'),'aggregate':('identifier','actual','threshold'),'integrity':('identifier','required','quantity','unit','declared'),'allocation':('identifier','resource','available','requested','priority')}

def compiler_for(kind):
    return formats.compiler(kind) if kind in formats.KINDS else COMPILERS[kind]

def init(db):
    db.execute("""CREATE TABLE IF NOT EXISTS innovation_needs(
    id TEXT PRIMARY KEY, contract TEXT NOT NULL, evidence TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'review_required')""")
    db.execute("""CREATE TABLE IF NOT EXISTS discovery_contract_links(
        need_id TEXT NOT NULL, contract_id TEXT NOT NULL, PRIMARY KEY(need_id,contract_id))""")
    db.execute("CREATE INDEX IF NOT EXISTS discovery_contract_reverse ON discovery_contract_links(contract_id,need_id)")
    db.execute("""CREATE TABLE IF NOT EXISTS capability_reviews(
        id TEXT PRIMARY KEY, validator TEXT NOT NULL, code_sha256 TEXT NOT NULL,
        fingerprint TEXT NOT NULL, cases INTEGER NOT NULL, valid_cases INTEGER NOT NULL)""")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS capability_fingerprint ON capability_reviews(validator,fingerprint)")
    db.execute("""CREATE TABLE IF NOT EXISTS capability_feedback(
        id TEXT PRIMARY KEY, reason TEXT NOT NULL, recorded_at REAL NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS capability_compositions(
        contract_id TEXT NOT NULL, need_id TEXT NOT NULL, trace_sha256 TEXT NOT NULL,
        trace TEXT NOT NULL, PRIMARY KEY(contract_id,need_id,trace_sha256))""")
    db.execute("""CREATE TABLE IF NOT EXISTS ecc_design_reviews(
        need_id TEXT NOT NULL, proposal_sha256 TEXT NOT NULL, contract TEXT NOT NULL,
        trace TEXT NOT NULL, context TEXT NOT NULL, status TEXT NOT NULL,
        reason TEXT NOT NULL DEFAULT '', attempts INTEGER NOT NULL DEFAULT 0,
        retry_after REAL NOT NULL DEFAULT 0, reviewer_model TEXT NOT NULL DEFAULT '',
        role_revision TEXT NOT NULL, PRIMARY KEY(need_id,proposal_sha256))""")
    db.execute("CREATE INDEX IF NOT EXISTS ecc_review_pending ON ecc_design_reviews(status,retry_after,need_id)")
    db.execute("""CREATE TABLE IF NOT EXISTS innovation_eval_retry(
        id TEXT PRIMARY KEY, attempts INTEGER NOT NULL, retry_after REAL NOT NULL, error TEXT NOT NULL)""")
    db.commit()

def intake(db,need):
    init(db)
    kind=need["kind"]
    if kind not in FIELDS:raise ValueError("unsupported design family")
    if (kind in formats.KINDS or kind in ("sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost")) and set(need)!={"kind","evidence"}:raise ValueError("unexpected standalone contract fields")
    evidence=need["evidence"]
    if not isinstance(evidence,str) or not evidence.strip() or len(evidence)>500:raise ValueError("evidence required")
    fields={k:need[k] for k in FIELDS[kind]}
    compiler=compiler_for(kind)
    if kind in ("formula","group_formula"):fields["expression"]=canonical_formula(fields)
    if kind=="dataflow":fields["program"]=canonical_program(fields["program"])
    if kind=="typed_ratio":fields["program"]=typed_ratio.canonical_program(fields["program"])
    compiler(fields)
    canonical=json.dumps({"kind":kind,**fields},sort_keys=True,separators=(",",":"))
    key=hashlib.sha256(canonical.encode()).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO innovation_needs(id,contract,evidence) VALUES(?,?,?)",(key,canonical,evidence))
    return key

def metrics(db,state=None,programs=None):
    """Count verified new innovation archives, never curated duplicates or prototypes."""
    from pathlib import Path
    init(db)
    result={"needs":dict(db.execute("SELECT status,count(*) FROM innovation_needs GROUP BY status")),
            "manufactured_products":0,"manufactured_standalone_apps":0,"manufactured_standalone_sites":0,"manufactured_distinct_total":0,"verified_experimental_archives":0,"composed_workflows":0}
    result["verified_new_capabilities"]=sum(capability_verified(db,key,json.loads(raw)) for key,raw in db.execute("SELECT i.id,i.contract FROM capability_reviews r JOIN innovation_needs i ON i.id=r.id WHERE i.status='design_approved'"))
    result["verified_composed_capabilities"]=sum(capability_verified(db,key,json.loads(raw)) for key,raw in db.execute("""SELECT DISTINCT i.id,i.contract FROM innovation_needs i
        JOIN capability_compositions c ON c.contract_id=i.id WHERE i.status='design_approved'"""))
    result["verified_grouped_capabilities"]=sum(capability_verified(db,key,json.loads(raw)) for key,raw in db.execute("""SELECT i.id,i.contract FROM capability_reviews r JOIN innovation_needs i ON i.id=r.id WHERE i.status='design_approved' AND i.contract LIKE '%"kind":"group_formula"%'"""))
    if state is None:
        return result
    import titan_queue
    titan_queue.init(db)
    root=Path(state)
    # Count only actual immutable archive evidence paired with its own code version.
    # A format, duplicate marketing label, or unrelated built digest is not a product.
    from build_utilities import source
    from collections import defaultdict
    built=defaultdict(set)
    for raw,digest in db.execute("SELECT spec,artifact_sha256 FROM titan_tasks WHERE state='built'"):
        spec=json.loads(raw)
        if spec.get("generator")=="utility" and digest:
            built[spec.get("generator_version")].add(digest)
    proved=set()
    for sku,definition in (programs or {}).items():
        if not re.fullmatch(r"FLUX-PY-INNOV-[A-F0-9]{64}",sku):
            continue
        contract_id=sku.removeprefix("FLUX-PY-INNOV-").lower()
        row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(contract_id,)).fetchone()
        if not row:continue
        header,columns,fixture,expected,body=definition
        version=hashlib.sha256(source(header,columns,body).encode()).hexdigest()
        path=root/"output"/"utilities"/(sku+".zip")
        if path.is_file() and not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() in built.get(version,()):
            proved.add(contract_id)
            if json.loads(row[0]).get("kind")=="pipeline":result["composed_workflows"]+=1
    result["manufactured_products"]=len(proved)
    for format_module in formats.MODULES.values():
        if not format_module.verified_identity(db):continue
        artifact=root/"output"/format_module.DIRECTORY/(format_module.SKU+".zip")
        try:digest=standalone.current_digest(artifact)
        except (OSError,ValueError,RuntimeError):digest=None
        if digest is not None:
            for raw,built_digest in db.execute("SELECT spec,artifact_sha256 FROM titan_tasks WHERE state='built' AND artifact_sha256=?",(digest,)):
                if built_digest==digest and json.loads(raw)==format_module.task_spec():
                    counter="manufactured_standalone_apps" if format_module.GENERATOR=="standalone_app" else "manufactured_standalone_sites"
                    result[counter]+=1
                    proved.add(format_module.IDENTITY)
                    break
    result["manufactured_distinct_total"]=len(proved)
    # A single contract linked to multiple jobs covers a need in each, but counts
    # only once globally. No prototypes, sites generated from it, or formats.
    columns={r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}
    if "occupation" in columns:
        db.execute("CREATE TEMP TABLE IF NOT EXISTS verified_manufactured_contracts(id TEXT PRIMARY KEY)")
        db.execute("DELETE FROM temp.verified_manufactured_contracts")
        db.executemany("INSERT INTO temp.verified_manufactured_contracts VALUES(?)",((key,) for key in proved))
        row=db.execute("""SELECT count(*),coalesce(sum(CASE WHEN functions>=2 THEN 1 ELSE 0 END),0),coalesce(max(functions),0)
          FROM (SELECT n.occupation,count(DISTINCT l.contract_id) AS functions
            FROM discovery_needs n JOIN discovery_contract_links l ON l.need_id=n.id
            JOIN temp.verified_manufactured_contracts v ON v.id=l.contract_id
            WHERE n.occupation IS NOT NULL AND n.occupation!='' GROUP BY n.occupation)""").fetchone()
        result["manufactured_occupation_coverage"]={"occupations":row[0],"occupations_with_multiple_distinct":row[1],"max_distinct_for_one_occupation":row[2]}
        db.execute("DELETE FROM temp.verified_manufactured_contracts")
        db.commit()
    db.execute("CREATE TABLE IF NOT EXISTS experimental_builds(sku TEXT PRIMARY KEY,digest TEXT NOT NULL)")
    for sku,digest in db.execute("SELECT sku,digest FROM experimental_builds"):
        if not re.fullmatch(r"FLUX-EXPERIMENT-[A-F0-9]{64}",sku):
            continue
        path=root/"experimental"/(sku+".zip")
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest:
            result["verified_experimental_archives"]+=1
    return result

def import_needs(db,path,limit=100):
    """Bounded ingestion of private JSONL observations; never auto-approve designs."""
    from pathlib import Path
    path=Path(path)
    if not path.is_file():return {"accepted":0,"rejected":0}
    init(db)
    db.execute("CREATE TABLE IF NOT EXISTS innovation_cursor(path TEXT PRIMARY KEY, offset INTEGER NOT NULL)")
    key=str(path.resolve())
    row=db.execute("SELECT offset FROM innovation_cursor WHERE path=?",(key,)).fetchone()
    offset=row[0] if row else 0
    accepted=rejected=0
    with path.open("rb") as f:
        if path.stat().st_size<offset:raise ValueError("append-only intake truncated")
        f.seek(offset)
        for _ in range(min(1000,max(1,limit))):
            line=f.readline(65537)
            if not line:break
            if len(line)>65536:raise ValueError("oversized intake record")
            if not line.endswith(b"\n"):break
            try:
                intake(db,json.loads(line))
                accepted+=1
            except (ValueError,TypeError,KeyError):
                rejected+=1
            with db:
                db.execute("INSERT OR REPLACE INTO innovation_cursor VALUES(?,?)",(key,f.tell()))
    return {"accepted":accepted,"rejected":rejected}

def capability_verified(db,key,spec,definition=None):
    if spec.get("kind")=="typed_ratio":
        from titan_unique import digest_source
        from titan_typed_ratio_source import verified_source_contexts,possible_duplicate
        try:
            if key!=hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(",",":")).encode()).hexdigest() or not verified_source_contexts(db,key,spec):return False
            status=db.execute("SELECT status FROM innovation_needs WHERE id=?",(key,)).fetchone()
            if status!=("design_approved",) and possible_duplicate(db,key):return False
            row=db.execute("SELECT validator,code_sha256,cases,valid_cases FROM capability_reviews WHERE id=?",(key,)).fetchone()
            return bool(row and row[0]==typed_ratio.VALIDATOR and row[1]==digest_source(definition or typed_ratio.compile_typed_ratio(spec)) and row[2:]==(128,128))
        except (ValueError,TypeError,KeyError,OSError,sqlite3.Error):return False
    if spec.get("kind")=="dataflow":
        from titan_dataflow import DATAFLOW_VALIDATOR
        from titan_unique import digest_source
        from titan_dataflow_source import approved_source
        try:
            if key!=hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(",",":")).encode()).hexdigest() or not approved_source(db,key,spec):return False
            row=db.execute("SELECT validator,code_sha256,cases,valid_cases FROM capability_reviews WHERE id=?",(key,)).fetchone()
            return bool(row and row[0]==DATAFLOW_VALIDATOR and row[1]==digest_source(definition or compile_dataflow(spec)) and row[2]>=100 and row[3]==row[2])
        except (ValueError,TypeError,KeyError,sqlite3.Error):return False
    if spec.get("kind") in formats.KINDS:
        kind=spec["kind"];format_module=formats.module(kind)
        if spec!=format_module.CONTRACT or key!=format_module.IDENTITY:return False
        if kind in formats.SOURCE_ONLY_KINDS and not format_module.source_verified(db):return False
        row=db.execute("SELECT validator,code_sha256,cases,valid_cases FROM capability_reviews WHERE id=?",(key,)).fetchone()
        cases=formats.CASES[kind]
        return bool(row and row[0]==format_module.VALIDATOR and row[1]==format_module.version() and row[2:]==(cases,cases))
    if spec.get("kind") not in ("formula","group_formula","histogram","sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost"):return True
    from titan_unique import VALIDATOR_VERSION,GROUP_VALIDATOR_VERSION,HISTOGRAM_VALIDATOR_VERSION,SEQUENCE_VALIDATOR_VERSION,TERMINOLOGY_VALIDATOR_VERSION,CAPACITY_ASSIGNMENT_VALIDATOR_VERSION,ERROR_BUDGET_VALIDATOR_VERSION,RESTORE_EVIDENCE_VALIDATOR_VERSION,TICKET_CLASSIFIER_VALIDATOR_VERSION,PRICE_GRID_VALIDATOR_VERSION,COMPLAINT_QUEUE_VALIDATOR_VERSION,CHANNEL_CONTRIBUTION_VALIDATOR_VERSION,RENTAL_ROTATION_VALIDATOR_VERSION,RECIPE_COST_VALIDATOR_VERSION,digest_source
    if spec["kind"] in ("sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost") and (spec!={"kind":spec["kind"]} or key!=hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(",",":")).encode()).hexdigest()):return False
    grouped=spec["kind"]=="group_formula"
    histogram=spec["kind"]=="histogram"
    version=RECIPE_COST_VALIDATOR_VERSION if spec["kind"]=="recipe_cost" else RENTAL_ROTATION_VALIDATOR_VERSION if spec["kind"]=="rental_rotation" else CHANNEL_CONTRIBUTION_VALIDATOR_VERSION if spec["kind"]=="channel_contribution" else COMPLAINT_QUEUE_VALIDATOR_VERSION if spec["kind"]=="complaint_queue" else PRICE_GRID_VALIDATOR_VERSION if spec["kind"]=="price_grid" else TICKET_CLASSIFIER_VALIDATOR_VERSION if spec["kind"]=="ticket_classifier" else RESTORE_EVIDENCE_VALIDATOR_VERSION if spec["kind"]=="restore_evidence" else ERROR_BUDGET_VALIDATOR_VERSION if spec["kind"]=="error_budget" else CAPACITY_ASSIGNMENT_VALIDATOR_VERSION if spec["kind"]=="capacity_assignment" else TERMINOLOGY_VALIDATOR_VERSION if spec["kind"]=="terminology" else SEQUENCE_VALIDATOR_VERSION if spec["kind"]=="sequence_gap" else HISTOGRAM_VALIDATOR_VERSION if histogram else GROUP_VALIDATOR_VERSION if grouped else VALIDATOR_VERSION
    definition=definition or COMPILERS[spec["kind"]](spec)
    row=db.execute("SELECT validator,code_sha256,cases,valid_cases FROM capability_reviews WHERE id=?",(key,)).fetchone()
    return bool(row and row[0]==version and row[1]==digest_source(definition) and row[2]>=100 and row[3]>=(100 if grouped or histogram or spec["kind"] in ("sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost") else 16))

def approve(db,key):
    """Explicit local review decision; no commercial approval."""
    init(db)
    row=db.execute("SELECT contract FROM innovation_needs WHERE id=?",(key,)).fetchone()
    if not row or not capability_verified(db,key,json.loads(row[0])):return False
    with db:
        return db.execute("UPDATE innovation_needs SET status='design_approved' WHERE id=? AND status='fixture_passed'",(key,)).rowcount==1

def load_approved(db,programs):
    init(db)
    added=0
    # Revoke only active registrations whose capability proof is missing or stale.
    # Preserve the SQLite history, built ZIPs and published records.
    for key,raw,status in db.execute("SELECT id,contract,status FROM innovation_needs WHERE (contract LIKE '%\"kind\":\"formula\"%' OR contract LIKE '%\"kind\":\"group_formula\"%' OR contract LIKE '%\"kind\":\"dataflow\"%' OR contract LIKE '%\"kind\":\"typed_ratio\"%' OR contract LIKE '%\"kind\":\"histogram\"%' OR contract LIKE '%\"kind\":\"sequence_gap\"%' OR contract LIKE '%\"kind\":\"terminology\"%' OR contract LIKE '%\"kind\":\"capacity_assignment\"%' OR contract LIKE '%\"kind\":\"error_budget\"%' OR contract LIKE '%\"kind\":\"restore_evidence\"%' OR contract LIKE '%\"kind\":\"ticket_classifier\"%' OR contract LIKE '%\"kind\":\"price_grid\"%' OR contract LIKE '%\"kind\":\"complaint_queue\"%' OR contract LIKE '%\"kind\":\"channel_contribution\"%' OR contract LIKE '%\"kind\":\"rental_rotation\"%' OR contract LIKE '%\"kind\":\"recipe_cost\"%')"):
        sku="FLUX-PY-INNOV-"+key.upper()
        if sku in programs and (status!="design_approved" or not capability_verified(db,key,json.loads(raw))):
            programs.pop(sku)
    # Canonical definitions in a set avoid quadratic comparisons as stock grows.
    def signature(definition):
        return json.dumps(definition,ensure_ascii=False,separators=(",",":"),sort_keys=True)
    known={signature(definition) for definition in programs.values()}
    for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved' ORDER BY id"):
        spec=json.loads(raw)
        if spec.get("kind") in formats.KINDS:continue
        compiler=COMPILERS[spec["kind"]]
        definition=compiler(spec)
        if not capability_verified(db,key,spec,definition):continue
        sig=signature(definition)
        if sig in known:continue
        sku="FLUX-PY-INNOV-"+key.upper()
        if sku not in programs:
            programs[sku]=definition
            known.add(sig)
            added+=1
    return added

def evaluate_pending(db,state,limit=10,priority_keys=()):
    """Technical acceptance only; evidence and business review remain independent."""
    import tempfile,time,subprocess
    from pathlib import Path
    from build_utilities import build_one
    init(db)
    limit=min(100,max(1,limit))
    now=time.time()
    # Existing certificates are immutable evidence. Revalidate a stale proof
    # rather than leaving its design silently approved but impossible to build.
    stale=[]
    for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved' AND (contract LIKE '%\"kind\":\"formula\"%' OR contract LIKE '%\"kind\":\"group_formula\"%' OR contract LIKE '%\"kind\":\"dataflow\"%' OR contract LIKE '%\"kind\":\"typed_ratio\"%' OR contract LIKE '%\"kind\":\"histogram\"%' OR contract LIKE '%\"kind\":\"sequence_gap\"%' OR contract LIKE '%\"kind\":\"terminology\"%' OR contract LIKE '%\"kind\":\"capacity_assignment\"%' OR contract LIKE '%\"kind\":\"error_budget\"%' OR contract LIKE '%\"kind\":\"restore_evidence\"%' OR contract LIKE '%\"kind\":\"ticket_classifier\"%' OR contract LIKE '%\"kind\":\"price_grid\"%' OR contract LIKE '%\"kind\":\"complaint_queue\"%' OR contract LIKE '%\"kind\":\"channel_contribution\"%' OR contract LIKE '%\"kind\":\"rental_rotation\"%' OR contract LIKE '%\"kind\":\"recipe_cost\"%' OR contract LIKE '%\"kind\":\"handover_app\"%' OR contract LIKE '%\"kind\":\"quote_site\"%' OR contract LIKE '%\"kind\":\"catalogue_browse\"%' OR contract LIKE '%\"kind\":\"photo_portfolio\"%') ORDER BY id"):
        if not capability_verified(db,key,json.loads(raw)):
            stale.append(key)
            if len(stale)>=limit:break
    with db:
        db.executemany("UPDATE innovation_needs SET status='review_required' WHERE id=? AND status='design_approved'",[(key,) for key in stale])
    eligible="status='review_required' AND NOT EXISTS (SELECT 1 FROM innovation_eval_retry r WHERE r.id=innovation_needs.id AND r.retry_after>?)"
    import shutil
    if not shutil.which("node"):
        eligible+=" AND contract NOT LIKE '%\"kind\":\"handover_app\"%' AND contract NOT LIKE '%\"kind\":\"quote_site\"%' AND contract NOT LIKE '%\"kind\":\"catalogue_browse\"%' AND contract NOT LIKE '%\"kind\":\"photo_portfolio\"%'"
    # Trusted registry IDs get technical evaluation first, not automatic approval.
    rows=[]
    for key in dict.fromkeys(priority_keys):
        row=db.execute("SELECT id,contract FROM innovation_needs WHERE "+eligible+" AND id=?",(now,key)).fetchone()
        if row:rows.append(row)
        if len(rows)>=limit:break
    if len(rows)<limit:
        chosen={r[0] for r in rows}
        pending=db.execute("SELECT id,contract FROM innovation_needs WHERE "+eligible+" ORDER BY id LIMIT ?",(now,limit)).fetchall()
        rows.extend(r for r in pending if r[0] not in chosen)
        rows=rows[:limit]
    results={"fixture_passed":0,"fixture_failed":0}
    for key,raw in rows:
        spec=json.loads(raw)
        reason=None
        try:
            definition=compiler_for(spec["kind"])(spec)
            with tempfile.TemporaryDirectory(dir=state) as d:
                if spec["kind"] in formats.KINDS:
                    format_module=formats.module(spec["kind"])
                    product=format_module.build(Path(d));proof=format_module.verify(product)
                    with db:
                        db.execute("INSERT OR REPLACE INTO capability_reviews VALUES(?,?,?,?,?,?)",(key,proof["validator"],proof["code_sha256"],proof["fingerprint"],proof["cases"],proof["valid_cases"]))
                else:
                    result=build_one(Path(d),"TEST-INNOVATION",definition)
                    if result.get("tests",0)<6:raise ValueError("incomplete acceptance")
            if spec["kind"] in ("dataflow","typed_ratio"):
                from titan_dataflow import verify_dataflow
                proof=(typed_ratio.verify_typed_ratio if spec["kind"]=="typed_ratio" else verify_dataflow)(spec,definition)
                with db:
                    duplicate=db.execute("SELECT id FROM capability_reviews WHERE validator=? AND fingerprint=? AND id!=?",(proof["validator"],proof["fingerprint"],key)).fetchone()
                    if duplicate:raise ValueError("sampled functional duplicate")
                    db.execute("INSERT OR REPLACE INTO capability_reviews VALUES(?,?,?,?,?,?)",(key,proof["validator"],proof["code_sha256"],proof["fingerprint"],proof["cases"],proof["valid_cases"]))
            if spec["kind"] in ("formula","group_formula","histogram","sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost"):
                from titan_unique import verify,verify_group_formula,verify_histogram,verify_sequence_gap,verify_terminology,verify_capacity_assignment,verify_error_budget,verify_restore_evidence,verify_ticket_classifier,verify_price_grid,verify_complaint_queue,verify_channel_contribution,verify_rental_rotation,verify_recipe_cost
                proof={"formula":verify,"group_formula":verify_group_formula,"histogram":verify_histogram,"sequence_gap":verify_sequence_gap,"terminology":verify_terminology,"capacity_assignment":verify_capacity_assignment,"error_budget":verify_error_budget,"restore_evidence":verify_restore_evidence,"ticket_classifier":verify_ticket_classifier,"price_grid":verify_price_grid,"complaint_queue":verify_complaint_queue,"channel_contribution":verify_channel_contribution,"rental_rotation":verify_rental_rotation,"recipe_cost":verify_recipe_cost}[spec["kind"]](spec,definition)
                with db:
                    duplicate=db.execute("SELECT id FROM capability_reviews WHERE validator=? AND fingerprint=? AND id!=?",(proof["validator"],proof["fingerprint"],key)).fetchone()
                    if duplicate:raise ValueError("sampled functional duplicate")
                    db.execute("INSERT OR REPLACE INTO capability_reviews VALUES(?,?,?,?,?,?)",(key,proof["validator"],proof["code_sha256"],proof["fingerprint"],proof["cases"],proof["valid_cases"]))
            status="fixture_passed"
        except (OSError,subprocess.TimeoutExpired) as exc:
            previous=db.execute("SELECT attempts FROM innovation_eval_retry WHERE id=?",(key,)).fetchone()
            attempts=(previous[0] if previous else 0)+1
            with db:
                db.execute("INSERT OR REPLACE INTO innovation_eval_retry VALUES(?,?,?,?)",(key,attempts,time.time()+min(3600,60*2**min(attempts,6)),type(exc).__name__))
                if attempts>=5:
                    db.execute("UPDATE innovation_needs SET status='fixture_failed' WHERE id=?",(key,))
                    if spec["kind"] in ("formula","group_formula"):
                        db.execute("INSERT OR REPLACE INTO capability_feedback VALUES(?,?,?)",(key,"runtime_retry_exhausted",time.time()))
            category="fixture_failed" if attempts>=5 else "deferred"
            results[category]=results.get(category,0)+1
            continue
        except Exception as exc:
            status="fixture_failed"
            # Only fixed diagnostic codes are shared with the designer.
            reason={"input role has no demonstrated effect":"unused_input_role",
                    "insufficient valid and varied outputs":"insufficient_output_variation",
                    "sampled functional duplicate":"sampled_duplicate",
                    "independent result mismatch":"independent_result_mismatch",
                    "independent execution failed":"independent_execution_failed",
                    "invalid input accepted":"invalid_input_accepted"}.get(str(exc),"fixture_or_contract_failed")
        with db:
            db.execute("UPDATE innovation_needs SET status=? WHERE id=? AND status='review_required'",(status,key))
            db.execute("DELETE FROM innovation_eval_retry WHERE id=?",(key,))
            if spec["kind"] in ("formula","group_formula") and reason:
                db.execute("INSERT OR REPLACE INTO capability_feedback VALUES(?,?,?)",(key,reason,time.time()))
            elif spec["kind"] in ("formula","group_formula"):
                db.execute("DELETE FROM capability_feedback WHERE id=?",(key,))
        results[status]+=1
    return results

def auto_review(db,curated_rules,curated_aggregates,limit=100,curated_integrity=None,curated_allocation=None,curated_workflows=None):
    """Admit fixture-tested designs matching the trusted curated registry.
    Unknown needs remain isolated, not commercially qualified.
    """
    init(db)
    trusted=set()
    for kind,registry in (("rule",curated_rules),("aggregate",curated_aggregates),("integrity",curated_integrity or {}),("allocation",curated_allocation or {}),("curated",curated_workflows or {})):
        for spec in registry.values():
            fields={k:spec[k] for k in FIELDS[kind]}
            trusted.add(json.dumps({"kind":kind,**fields},sort_keys=True,separators=(",",":")))
    with db:
        db.execute("CREATE INDEX IF NOT EXISTS innovation_status ON innovation_needs(status,id)")
        db.execute("CREATE INDEX IF NOT EXISTS innovation_contract ON innovation_needs(contract,status)")
        for raw in trusted:
            db.execute("UPDATE innovation_needs SET status='fixture_passed' WHERE status='business_review_pending' AND contract=?",(raw,))
    # Only the closed, deterministic composition grammar can be admitted
    # automatically from an actual discovered need. Unknown legacy proposals
    # remain private prototypes; technical approval is never business approval.
    has_discovery=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='discovery_needs'").fetchone()
    def linked_pipeline(key,raw):
        spec=json.loads(raw)
        if spec.get("kind") in formats.SOURCE_ONLY_KINDS:
            module=formats.module(spec["kind"])
            return key==module.IDENTITY and module.source_verified(db) and capability_verified(db,key,spec)
        if not has_discovery:return False
        if spec.get("kind") in ("dataflow","typed_ratio"):return capability_verified(db,key,spec)
        if spec.get("kind") not in ("pipeline","audit","reconcile","formula","group_formula","histogram","sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost",*formats.KINDS):return False
        try:
            if spec["kind"] in ("formula","group_formula","histogram","sequence_gap","terminology","capacity_assignment","error_budget","restore_evidence","ticket_classifier","price_grid","complaint_queue","channel_contribution","rental_rotation","recipe_cost",*formats.KINDS):
                if not capability_verified(db,key,spec):return False
            else:{"pipeline":pipeline_stages,"audit":audit_checks,"reconcile":reconcile_checks}[spec["kind"]](spec)
        except (ValueError,TypeError,KeyError):return False
        if spec["kind"]=="complaint_queue":
            from titan_discovery import PUBLIC_COMPLAINT_QUEUE_ID,exact_complaint_queue_source
            return bool(exact_complaint_queue_source(db,PUBLIC_COMPLAINT_QUEUE_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_COMPLAINT_QUEUE_ID,raw)).fetchone())
        if spec["kind"]=="recipe_cost":
            from titan_discovery import PUBLIC_RECIPE_COST_ID,exact_recipe_cost_source
            return bool(exact_recipe_cost_source(db,PUBLIC_RECIPE_COST_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_RECIPE_COST_ID,raw)).fetchone())
        if spec["kind"]=="rental_rotation":
            from titan_discovery import PUBLIC_RENTAL_ROTATION_ID,exact_rental_rotation_source
            return bool(exact_rental_rotation_source(db,PUBLIC_RENTAL_ROTATION_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_RENTAL_ROTATION_ID,raw)).fetchone())
        if spec["kind"]=="channel_contribution":
            from titan_discovery import PUBLIC_CHANNEL_CONTRIBUTION_ID,exact_channel_contribution_source
            return bool(exact_channel_contribution_source(db,PUBLIC_CHANNEL_CONTRIBUTION_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_CHANNEL_CONTRIBUTION_ID,raw)).fetchone())
        if spec["kind"]=="price_grid":
            from titan_discovery import PUBLIC_PRICE_GRID_ID,exact_price_grid_source
            return bool(exact_price_grid_source(db,PUBLIC_PRICE_GRID_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_PRICE_GRID_ID,raw)).fetchone())
        if spec["kind"]=="ticket_classifier":
            from titan_discovery import PUBLIC_TICKET_CLASSIFIER_ID,exact_ticket_classifier_source
            return bool(exact_ticket_classifier_source(db,PUBLIC_TICKET_CLASSIFIER_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_TICKET_CLASSIFIER_ID,raw)).fetchone())
        if spec["kind"]=="restore_evidence":
            from titan_discovery import PUBLIC_RESTORE_EVIDENCE_ID,exact_restore_evidence_source
            return bool(exact_restore_evidence_source(db,PUBLIC_RESTORE_EVIDENCE_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_RESTORE_EVIDENCE_ID,raw)).fetchone())
        if spec["kind"]=="error_budget":
            from titan_discovery import PUBLIC_ERROR_BUDGET_ID,exact_error_budget_source
            return bool(exact_error_budget_source(db,PUBLIC_ERROR_BUDGET_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_ERROR_BUDGET_ID,raw)).fetchone())
        if spec["kind"]=="capacity_assignment":
            from titan_discovery import PUBLIC_CAPACITY_ID,exact_capacity_source
            return bool(exact_capacity_source(db,PUBLIC_CAPACITY_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_CAPACITY_ID,raw)).fetchone())
        if spec["kind"]=="terminology":
            from titan_discovery import PUBLIC_TERMINOLOGY_ID,exact_terminology_source
            return bool(exact_terminology_source(db,PUBLIC_TERMINOLOGY_ID) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,PUBLIC_TERMINOLOGY_ID,raw)).fetchone())
        if spec["kind"]=="sequence_gap":
            from titan_discovery import PUBLIC_SEQUENCE_IDS,exact_sequence_source
            return any(exact_sequence_source(db,need) and db.execute("""SELECT 1 FROM discovery_contract_links l JOIN ecc_design_reviews r ON r.need_id=l.need_id
                WHERE l.contract_id=? AND l.need_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",
                (key,need,raw)).fetchone() for need in PUBLIC_SEQUENCE_IDS)
        if spec["kind"] in ("histogram",*formats.KINDS):
            # Advisory fit is meaningful only for an explicitly described class
            # distribution, never a generic AI-invented use or a marketing variant.
            from titan_local_design import need_supported_kinds
            return any(spec["kind"] in need_supported_kinds(title,benefit)
                for title,benefit in db.execute("""SELECT n.title,n.benefit FROM discovery_contract_links l
                JOIN discovery_needs n ON n.id=l.need_id JOIN ecc_design_reviews r ON r.need_id=n.id
                WHERE l.contract_id=? AND r.contract=? AND r.status='accept' AND r.reason='fit'""",(key,raw)))
        return bool(db.execute("""SELECT 1 FROM discovery_contract_links l
            JOIN discovery_needs n ON n.id=l.need_id WHERE l.contract_id=? LIMIT 1""",(key,)).fetchone())
    if has_discovery:
        with db:
            for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='business_review_pending' AND (contract LIKE '%\"kind\":\"pipeline\"%' OR contract LIKE '%\"kind\":\"audit\"%' OR contract LIKE '%\"kind\":\"reconcile\"%' OR (contract LIKE '%\"kind\":\"formula\"%' OR contract LIKE '%\"kind\":\"group_formula\"%' OR contract LIKE '%\"kind\":\"dataflow\"%' OR contract LIKE '%\"kind\":\"typed_ratio\"%' OR contract LIKE '%\"kind\":\"histogram\"%' OR contract LIKE '%\"kind\":\"sequence_gap\"%' OR contract LIKE '%\"kind\":\"terminology\"%' OR contract LIKE '%\"kind\":\"capacity_assignment\"%' OR contract LIKE '%\"kind\":\"error_budget\"%' OR contract LIKE '%\"kind\":\"restore_evidence\"%' OR contract LIKE '%\"kind\":\"ticket_classifier\"%' OR contract LIKE '%\"kind\":\"price_grid\"%' OR contract LIKE '%\"kind\":\"complaint_queue\"%' OR contract LIKE '%\"kind\":\"channel_contribution\"%' OR contract LIKE '%\"kind\":\"rental_rotation\"%' OR contract LIKE '%\"kind\":\"recipe_cost\"%' OR contract LIKE '%\"kind\":\"handover_app\"%' OR contract LIKE '%\"kind\":\"quote_site\"%' OR contract LIKE '%\"kind\":\"catalogue_browse\"%' OR contract LIKE '%\"kind\":\"photo_portfolio\"%'))").fetchall():
                if linked_pipeline(key,raw):
                    db.execute("UPDATE innovation_needs SET status='fixture_passed' WHERE id=?",(key,))
    rows=db.execute("SELECT id,contract FROM innovation_needs WHERE status='fixture_passed' ORDER BY id LIMIT ?",(min(1000,max(1,limit)),)).fetchall()
    result={"approved":0,"business_review_pending":0}
    for key,raw in rows:
        if (raw in trusted or linked_pipeline(key,raw)) and approve(db,key):
            result["approved"]+=1
        else:
            with db:
                db.execute("UPDATE innovation_needs SET status='business_review_pending' WHERE id=? AND status='fixture_passed'",(key,))
            result["business_review_pending"]+=1
    return result

def experimental_programs(db,limit=20):
    """Technical prototypes only; never grant business or commercial approval."""
    init(db)
    db.execute("CREATE TABLE IF NOT EXISTS experimental_builds(sku TEXT PRIMARY KEY,digest TEXT NOT NULL)")
    db.execute("""CREATE TABLE IF NOT EXISTS experimental_retry(
        sku TEXT PRIMARY KEY, attempts INTEGER NOT NULL, retry_after REAL NOT NULL, error TEXT NOT NULL)""")
    db.commit()
    programs={}
    signatures=set()
    import time
    rows=db.execute("""SELECT id,contract FROM innovation_needs
        WHERE status IN ('fixture_passed','business_review_pending')
        AND evidence LIKE 'Local model proposal from catalogue need %'
        AND NOT EXISTS (SELECT 1 FROM experimental_builds b WHERE b.sku='FLUX-EXPERIMENT-'||upper(innovation_needs.id))
        AND NOT EXISTS (SELECT 1 FROM experimental_retry r WHERE r.sku='FLUX-EXPERIMENT-'||upper(innovation_needs.id)
                        AND (r.attempts>=5 OR r.retry_after>?))
        ORDER BY id LIMIT ?""",(time.time(),min(100,max(1,limit)))).fetchall()
    for key,raw in rows:
        spec=json.loads(raw)
        if spec.get("kind") in formats.KINDS:continue
        definition=COMPILERS[spec["kind"]](spec)
        if not capability_verified(db,key,spec,definition):continue
        signature=hashlib.sha256(json.dumps(definition,sort_keys=True).encode()).hexdigest()
        if signature in signatures:continue
        signatures.add(signature)
        programs["FLUX-EXPERIMENT-"+key.upper()]=definition
    return programs

def public_titles(db):
    """Titles are derived from trusted contract definitions, never raw model text."""
    from titan_intelligence import PIPELINE_LABELS,AUDIT_LABELS,RECONCILE_LABELS
    labels={"REGISTER-VERSION-CHECK":"Contrôle des versions de registres",
      "AMOUNT-TOLERANCE-RECONCILIATION":"Rapprochement de montants avec tolérance",
      "CONDITIONAL-TRACE-CHECK":"Contrôle conditionnel des justificatifs",
      "OPEN-REVIEW-DEADLINE":"Suivi des revues en retard",
      "REGISTER-MEMBERSHIP-RECONCILIATION":"Rapprochement des références de deux registres",
      "DECLARED-REFERENCE-CONFLICT":"Détection des déclarations contradictoires",
      "PURCHASE-THREE-WAY-MATCH":"Rapprochement commandes, réceptions et factures",
      "MULTILEVEL-BOM-EXPLOSION":"Calcul des besoins de nomenclature multiniveau",
      "FIFO-STOCK-ISSUE-COST":"Valorisation FIFO des sorties de stock",
      "SHIPMENT-WEIGHT-BINNING":"Répartition des colis par poids",
      "RECURRING-SERVICE-CALENDAR":"Calendrier des interventions récurrentes",
      "CUSTOMER-REPEAT-ORDER-COHORT":"Analyse des commandes répétées par cohorte",
      "ECOM-PAID-ORDER-PREPARATION":"E-commerce — Suivi des commandes payées non préparées",
      "ECOM-BASKET-LINE-RECONCILIATION":"E-commerce — Contrôle des totaux de panier et des remises",
      "ECOM-SELLABLE-STOCK-RECONCILIATION":"E-commerce — Rapprochement du stock vendable multi-entrepôts",
      "LOGISTICS-NET-REPLENISHMENT":"Logistique — Calcul de réapprovisionnement net avec délai et multiple de lot",
      "TRANSLATION-PLACEHOLDER-PARITY":"Contrôle de parité des variables de traduction",
      "TRANSLATION-NUMBER-PARITY":"Contrôle des occurrences numériques de traduction",
      "TRANSLATION-REPETITION-CONSISTENCY":"Cohérence des répétitions dans un lot de traduction",
      "RETAIL-COMPARABLE-WEEKDAY-MEDIAN":"Référence de vente par jour comparable sur 16 semaines",
      "TRANSLATION-REVERSE-WORKDAY-SCHEDULE":"Planning inverse des phases de traduction",
      "RETAIL-SHELF-FACING-CAPACITY":"Audit de capacité linéaire et facings",
      "LOGISTICS-PICK-WAVE-CAPACITY":"Planification des vagues de préparation",
      "PRINT-EFFECTIVE-IMAGE-DENSITY":"Contrôle de densité effective d’images à imprimer",
      "SALES-QUOTE-LINE-VERSION-DIFF":"Comparatif ligne à ligne des versions de devis",
      "SERVICE-WAITLIST-SLOT-MATCH":"Recherche de créneau compatible avec liste d’attente",
      "SALES-SECTOR-PORTFOLIO-ALLOCATION":"Proposition d’affectation des demandes par secteur et capacité",
      "SERVICE-CABIN-BUFFER-AUDIT":"Audit des temps tampons entre prestations en cabine",
      "SALES-FOLLOWUP-DRAFT-SCHEDULE":"Préparation locale des relances de devis"}
    init(db)
    titles={}
    for key,raw in db.execute("SELECT id,contract FROM innovation_needs WHERE status='design_approved'"):
        spec=json.loads(raw)
        kind=spec.get("kind")
        if kind=="curated":
            workflow=spec["workflow"]
            title=labels.get(workflow,workflow.replace("-"," ").capitalize())
        elif kind in formats.KINDS:
            format_module=formats.module(kind)
            if capability_verified(db,key,spec):titles[format_module.SKU]=format_module.TITLE
            continue
        elif kind=="complaint_queue":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import COMPLAINT_QUEUE_TITLE
            title=COMPLAINT_QUEUE_TITLE
        elif kind=="recipe_cost":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import RECIPE_COST_TITLE
            title=RECIPE_COST_TITLE
        elif kind=="rental_rotation":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import RENTAL_ROTATION_TITLE
            title=RENTAL_ROTATION_TITLE
        elif kind=="channel_contribution":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import CHANNEL_CONTRIBUTION_TITLE
            title=CHANNEL_CONTRIBUTION_TITLE
        elif kind=="price_grid":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import PRICE_GRID_TITLE
            title=PRICE_GRID_TITLE
        elif kind=="ticket_classifier":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import TICKET_CLASSIFIER_TITLE
            title=TICKET_CLASSIFIER_TITLE
        elif kind=="restore_evidence":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import RESTORE_EVIDENCE_TITLE
            title=RESTORE_EVIDENCE_TITLE
        elif kind=="error_budget":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import ERROR_BUDGET_TITLE
            title=ERROR_BUDGET_TITLE
        elif kind=="capacity_assignment":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import CAPACITY_ASSIGNMENT_TITLE
            title=CAPACITY_ASSIGNMENT_TITLE
        elif kind=="terminology":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import TERMINOLOGY_TITLE
            title=TERMINOLOGY_TITLE
        elif kind=="sequence_gap":
            if not capability_verified(db,key,spec):continue
            from titan_intelligence import SEQUENCE_TITLE
            title=SEQUENCE_TITLE
        elif kind=="histogram":
            if not capability_verified(db,key,spec):continue
            title="Distribution exacte des fréquences par classes"
        elif kind=="pipeline":
            title="Analyse CSV — "+", ".join(PIPELINE_LABELS[s] for s in pipeline_stages(spec))
        elif kind=="audit":
            title="Audit CSV — "+", ".join(AUDIT_LABELS[c] for c in audit_checks(spec))
        elif kind=="reconcile":
            title="Rapprochement de sources — "+", ".join(RECONCILE_LABELS[c] for c in reconcile_checks(spec))
        elif kind=="typed_ratio":
            if not capability_verified(db,key,spec):continue
            title=typed_ratio.TITLE
        elif kind=="dataflow":
            if not capability_verified(db,key,spec):continue
            p=spec['program'];title="Agrégation des valeurs tracées par groupe et unité" if len(p['fields'])==1 else "Calcul composé des quantités tracées par groupe et unité"
        elif kind in ("formula","group_formula"):
            if not capability_verified(db,key,spec):continue
            title=("Analyse groupée — "+GROUP_LABELS[spec["reduction"]]+" — " if kind=="group_formula" else "Calcul composé — ")+", ".join(FORMULA_LABELS[t] for t in spec["expression"] if t in FORMULA_LABELS)
        elif kind in ("rule","aggregate","integrity","allocation"):
            prefix={"rule":"Contrôle de seuil","aggregate":"Agrégation et dépassement","integrity":"Contrôle d’intégrité","allocation":"Allocation de ressources"}[kind]
            title=prefix+" — "+spec["identifier"].replace("_"," ")
        else:continue
        titles["FLUX-PY-INNOV-"+key.upper()]=title[:180]
    return titles


def capability_memory(db,need_id,occupation="",allow_transfer=False):
    """Read-only bounded context: certified calculations and prior rejection codes."""
    init(db)
    rejected=[]
    for raw,reason in db.execute("""SELECT i.contract,f.reason FROM discovery_contract_links l
        JOIN innovation_needs i ON i.id=l.contract_id JOIN capability_feedback f ON f.id=i.id
        WHERE l.need_id=? AND i.status='fixture_failed'
        ORDER BY f.recorded_at DESC,i.id LIMIT 3""",(need_id,)):
        failed=json.loads(raw)
        item={"expression":failed["expression"],"reason":reason}
        if failed.get("kind")=="group_formula":item["reduction"]=failed["reduction"]
        rejected.append(item)
    known=[]
    columns={r[1] for r in db.execute("PRAGMA table_info(discovery_needs)")}
    if occupation and "occupation" in columns:
        rows=db.execute("""SELECT DISTINCT i.id,i.contract FROM discovery_needs n
            JOIN discovery_contract_links l ON l.need_id=n.id
            JOIN innovation_needs i ON i.id=l.contract_id
            JOIN capability_reviews r ON r.id=i.id
            WHERE n.occupation=? AND i.status='design_approved' AND i.contract LIKE '%"kind":"formula"%'
            ORDER BY i.id LIMIT 12""",(occupation,))
        for key,raw in rows:
            spec=json.loads(raw)
            if spec.get("kind")=="formula" and capability_verified(db,key,spec):
                known.append({"expression":spec["expression"],"handle":"c"+str(len(known)+1),"contract_id":key})
            if len(known)>=3:break
    memory={"previous_rejections":rejected,"certified_calculations_same_occupation":known}
    # Arithmetic is reusable across professions, not the original business
    # meaning. Transfer only in reviewed mode, cap the combined menu at three,
    # and keep provenance distinct. A current certificate is required again
    # during expansion, and the flattened result gets its own full validation.
    if allow_transfer and occupation and len(known)<3:
        transferred=[]
        seen={x["contract_id"] for x in known}
        for key,raw in db.execute("""SELECT i.id,i.contract FROM innovation_needs i
              JOIN capability_reviews r ON r.id=i.id
              WHERE i.status='design_approved' AND i.contract LIKE '%"kind":"formula"%'
              ORDER BY i.id LIMIT 24"""):
            if key in seen:continue
            spec=json.loads(raw)
            if spec.get("kind")!="formula" or not capability_verified(db,key,spec):continue
            transferred.append({"expression":spec["expression"],"handle":"c"+str(len(known)+len(transferred)+1),"contract_id":key})
            if len(known)+len(transferred)>=3:break
        if transferred:memory["certified_transferable_arithmetic"]=transferred
    return memory


def offered_calculations(memory):
    return [*memory.get("certified_calculations_same_occupation",[]),*memory.get("certified_transferable_arithmetic",[])]


def compose_capabilities(db,proposal,memory):
    """Expand a bounded chain of certified arithmetic expressions, never source code.

    Intermediate values are arithmetic subexpressions, not calls to the original
    CSV tools. The resulting formula requires its own independent proof.
    """
    from titan_intelligence import FORMULA_INPUTS,FORMULA_CONSTANTS,formula_tree,canonical_formula
    init(db)
    if not isinstance(proposal,dict) or set(proposal)!={"kind","composition"} or proposal["kind"]!="compose":
        raise ValueError("invalid composition proposal")
    stages=proposal["composition"]
    if not isinstance(stages,list) or not 2<=len(stages)<=3:raise ValueError("invalid composition length")
    available={item["handle"]:item["contract_id"] for item in offered_calculations(memory)}
    expanded={}
    trace=[]
    used=set()
    for index,stage in enumerate(stages,1):
        if not isinstance(stage,dict) or set(stage)!={"capability","arguments"}:raise ValueError("invalid composition stage")
        handle=stage["capability"]
        args=stage["arguments"]
        if not isinstance(handle,str) or handle not in available:raise ValueError("unknown capability")
        key=available[handle]
        row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(key,)).fetchone()
        if not row:raise ValueError("unapproved capability")
        spec=json.loads(row[0])
        if spec.get("kind")!="formula" or not capability_verified(db,key,spec):
            raise ValueError("uncertified capability")
        _,roles=formula_tree(spec)
        if not isinstance(args,list) or len(args)!=len(roles) or any(type(a) is not str for a in args):
            raise ValueError("incorrect capability arity")
        if index>1 and "s"+str(index-1) not in args:raise ValueError("disconnected composition")
        mapped={}
        for role,arg in zip(roles,args):
            if arg in FORMULA_INPUTS or arg in FORMULA_CONSTANTS:mapped[role]=[arg]
            elif arg in expanded:mapped[role]=expanded[arg]
            else:raise ValueError("unknown input or forward reference")
        tokens=[]
        for token in spec["expression"]:
            tokens.extend(mapped.get(token,[token]))
            if len(tokens)>31:raise ValueError("expanded expression too large")
        expanded["s"+str(index)]=tokens
        proof=db.execute("SELECT validator,code_sha256 FROM capability_reviews WHERE id=?",(key,)).fetchone()
        trace.append({"source_contract":key,"source_validator":proof[0],"source_code_sha256":proof[1],"arguments":args})
        used.add(key)
    if len(used)<2:raise ValueError("composition requires distinct capabilities")
    result={"kind":"formula","expression":canonical_formula({"expression":expanded["s"+str(len(stages))]})}
    return result,trace

def record_composition(db,key,need_id,trace):
    raw=json.dumps(trace,sort_keys=True,separators=(",",":"))
    digest=hashlib.sha256(raw.encode("utf8")).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO capability_compositions VALUES(?,?,?,?)",(key,need_id,digest,raw))


def group_capability(db,proposal,memory):
    """Use a current certified scalar capability as the map phase."""
    if not isinstance(proposal,dict) or set(proposal)!={"kind","capability","reduction"} or proposal["kind"]!="group":
        raise ValueError("invalid grouped proposal")
    handle=proposal["capability"]
    if not isinstance(handle,str):raise ValueError("invalid capability handle")
    available={item["handle"]:item["contract_id"] for item in offered_calculations(memory)}
    if handle not in available:raise ValueError("unknown capability")
    key=available[handle]
    row=db.execute("SELECT contract FROM innovation_needs WHERE id=? AND status='design_approved'",(key,)).fetchone()
    if not row:raise ValueError("unapproved capability")
    spec=json.loads(row[0])
    if spec.get("kind")!="formula" or not capability_verified(db,key,spec):
        raise ValueError("uncertified capability")
    result={"kind":"group_formula","expression":spec["expression"],"reduction":proposal["reduction"]}
    compile_group_formula(result)
    proof=db.execute("SELECT validator,code_sha256 FROM capability_reviews WHERE id=?",(key,)).fetchone()
    return result,[{"source_contract":key,"source_validator":proof[0],"source_code_sha256":proof[1],"reduction":proposal["reduction"]}]
