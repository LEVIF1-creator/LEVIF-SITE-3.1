"""Inventory every tracked ECC file at the pinned revision without executing upstream code."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
SOURCE="https://github.com/affaan-m/ECC.git"
REV="9e53ecea6400ec3ded1c1dfeaff1a88ed7b50b79"
def main():
    root=Path(__file__).resolve().parent
    target=root/"vendor"/"ecc"
    target.parent.mkdir(parents=True,exist_ok=True)
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            p=Path(tmp)/"source"
            subprocess.run(["git","clone","--no-checkout",SOURCE,str(p)],check=True)
            subprocess.run(["git","-C",str(p),"checkout","--detach",REV],check=True)
            p.rename(target)
    def git(*args):
        return subprocess.check_output(["git","-C",str(target),*args])
    if git("rev-parse","HEAD").decode().strip()!=REV or git("status","--porcelain"):
        raise RuntimeError("Unexpected revision or modified checkout")
    files=[]
    for entry in git("ls-tree","-r","-z","HEAD").split(b"\0"):
        if not entry: continue
        meta,path=entry.split(b"\t",1)
        mode,kind,oid=meta.decode().split()
        files.append({"path":path.decode(),"mode":mode,"kind":kind,"git_oid":oid})
    agents=[x["path"] for x in files if x["path"].startswith("agents/") and x["path"].endswith(".md") and x["mode"] in ("100644","100755")]
    if not agents: raise RuntimeError("No agents")
    manifest={"revision":REV,"source":SOURCE,"file_count":len(files),"agent_count":len(agents),"agents":agents,"files":files}
    out=root/"ecc-full-inventory.json"
    tmp=out.with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    tmp.replace(out)
    print(json.dumps({"files":len(files),"agents":len(agents),"revision":REV}))
if __name__=="__main__": main()
