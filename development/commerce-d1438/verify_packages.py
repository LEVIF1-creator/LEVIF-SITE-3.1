import hashlib,json,zipfile
from pathlib import Path
def main():
    files=list(Path("dist").glob("*.zip"))
    if len(files)!=20:raise ValueError(f"Expected 20 archives, got {len(files)}")
    for f in files:
        with zipfile.ZipFile(f) as z:
            if z.testzip() is not None:raise ValueError(f"Corrupt archive: {f}")
            m=json.loads(z.read("manifest.json"))
            for k,v in m["sha256"].items():
                if hashlib.sha256(z.read(k)).hexdigest()!=v:raise ValueError(f"Hash mismatch: {f}/{k}")
    print("20 archives verified")
if __name__=="__main__":main()
