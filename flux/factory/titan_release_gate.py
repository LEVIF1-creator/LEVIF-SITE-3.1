"""Read-only acceptance gate. Missing evidence never becomes a pass."""
import json
from pathlib import Path
from datetime import datetime,timezone

REQUIRED={
 "design":("independent_contract_generation","functional_uniqueness","business_validation"),
 "manufacturing":("python_runtime","make_import","desktop_runtime","web_runtime","measured_capacity"),
 "quality":("privacy","license","documentation","recovery","archive_restore"),
 "commerce":("private_delivery","checkout_test","price_reconciliation","customer_access"),
 "handover":("clean_install","credential_rotation","backup_restore","operator_documentation","ownership_inventory")
}
def evaluate(evidence):
    checks={}
    for family,items in REQUIRED.items():
        for item in items:
            record=evidence.get(item,{})
            checks[item]={"family":family,"passed":isinstance(record,dict) and record.get("passed") is True and isinstance(record.get("proof"),str) and bool(record["proof"].strip())}
    return {"target":3500000,"checks":checks,"passed":sum(v["passed"] for v in checks.values()),"required":len(checks),"handover_ready":all(v["passed"] for v in checks.values()),"commercial_activation":False,"generated_at":datetime.now(timezone.utc).isoformat()}

def report(state):
    state=Path(state)
    source=state/"handover-evidence.json"
    evidence=json.loads(source.read_text(encoding="utf8")) if source.exists() else {}
    result=evaluate(evidence)
    tmp=state/"handover-status.tmp"
    tmp.write_text(json.dumps(result,indent=2),encoding="utf8")
    tmp.replace(state/"handover-status.json")
    return result
