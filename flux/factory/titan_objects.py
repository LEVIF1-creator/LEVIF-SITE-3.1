"""Private content-addressed storage. Original archives are never deleted."""
import hashlib,json,os,tempfile,zipfile
from pathlib import Path,PurePosixPath

def digest(data):return hashlib.sha256(data).hexdigest()

def store(archive,root):
    root=Path(root)
    objects=root/"objects"
    objects.mkdir(parents=True,exist_ok=True)
    members=[]
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        if len(infos)>10000 or sum(i.file_size for i in infos)>256*1024*1024:raise ValueError("archive limit")
        seen=set()
        for i in infos:
            name=i.filename
            p=PurePosixPath(name)
            if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name or name.casefold() in seen or (i.external_attr>>16)&0o170000==0o120000:raise ValueError("unsafe member")
            seen.add(name.casefold())
            data=z.read(i)
            key=digest(data)
            dest=objects/key
            if not dest.exists():
                with tempfile.TemporaryDirectory(dir=objects) as d:
                    staged=Path(d)/key
                    staged.write_bytes(data)
                    try:os.link(staged,dest)
                    except FileExistsError:pass
            if digest(dest.read_bytes())!=key:raise ValueError("object corruption")
            members.append({"name":name,"sha256":key})
    return {"schema":1,"members":members}

def restore(manifest,root,destination):
    destination=Path(destination)
    if destination.exists():raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=destination.parent) as d:
        staged=Path(d)/"archive.zip"
        with zipfile.ZipFile(staged,"w",zipfile.ZIP_DEFLATED) as z:
            seen=set()
            for item in manifest["members"]:
                key=item["sha256"]
                name=item["name"]
                p=PurePosixPath(name)
                if len(key)!=64 or any(c not in "0123456789abcdef" for c in key):raise ValueError("invalid digest")
                if p.is_absolute() or ".." in p.parts or "\\" in name or ":" in name or name.casefold() in seen:raise ValueError("unsafe member")
                seen.add(name.casefold())
                data=(Path(root)/"objects"/key).read_bytes()
                if digest(data)!=key:raise ValueError("object corruption")
                z.writestr(name,data)
        os.link(staged,destination)
    return digest(destination.read_bytes())
