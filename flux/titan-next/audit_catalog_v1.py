"""Read-only audit of partition inventory; never changes catalog files."""
import argparse
import collections
import json
import pathlib
import unicodedata

def normalized(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if not unicodedata.combining(c)).split())

def audit(root):
    root = pathlib.Path(root).resolve()
    manifest = json.loads((root / "partition-manifest.json").read_text(encoding="utf-8"))
    ids, names, files = set(), collections.Counter(), set()
    errors = []
    total = sourced = 0
    for part in manifest["partitions"]:
        path = (root / part["file"]).resolve()
        if not path.is_relative_to(root) or path in files:
            errors.append("invalid or repeated partition: " + part["file"])
            continue
        files.add(path)
        rows = json.loads(path.read_text(encoding="utf-8"))
        if len(rows) != part["domains"]:
            errors.append("count mismatch: " + part["file"])
        for row in rows:
            total += 1
            ident, name = row["id"], normalized(row["name"])
            if not ident or not name or ident in ids:
                errors.append("empty or duplicate identity: " + str(ident))
            ids.add(ident)
            names[name] += 1
            if row.get("source") or row.get("sources") or row.get("source_url"):
                sourced += 1
    return {"partitions": len(files), "rows": total, "unique_ids": len(ids),
            "unique_normalized_names": len(names), "repeated_name_rows": sum(n-1 for n in names.values()),
            "rows_with_source_field": sourced, "planned_site_slots": len(ids)*3,
            "errors": errors, "source_verification": "not performed",
            "manufactured_products": None}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent)
    args = parser.parse_args()
    report = audit(args.root)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(1 if report["errors"] else 0)
