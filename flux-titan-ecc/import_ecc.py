"""Fetch pinned ECC source and inventory agent definitions without executing upstream code."""
import json
import subprocess
from pathlib import Path

SOURCE = "https://github.com/affaan-m/ECC.git"
REV = "9e53ecea6400ec3ded1c1dfeaff1a88ed7b50b79"

def main():
    root = Path(__file__).resolve().parent
    target = root / "vendor" / "ecc"
    if target.exists():
        raise SystemExit("ECC destination already exists; refusing overwrite.")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--no-checkout", SOURCE, str(target)], check=True)
    subprocess.run(["git", "-C", str(target), "checkout", "--detach", REV], check=True)
    actual = subprocess.check_output(["git", "-C", str(target), "rev-parse", "HEAD"], text=True).strip()
    if actual != REV:
        raise SystemExit("Unexpected revision")
    agents = sorted(str(p.relative_to(target)) for p in (target / "agents").rglob("*.md") if p.is_file() and not p.is_symlink())
    if not agents:
        raise SystemExit("No agent definitions found")
    manifest = {"source": SOURCE, "revision": actual, "count": len(agents), "agents": agents, "status": "imported_not_activated"}
    (root / "ecc-inventory.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
