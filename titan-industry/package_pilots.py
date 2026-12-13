import json, zipfile, hashlib
from pathlib import Path
from generate_pilots import generate

def package(root):
    root=Path(root)
    generate(root)
    m=root/'make-capacity-report'
    m.mkdir(exist_ok=True)
    blueprint={'name':'TITAN capacity ratio draft','flow':[{'id':1,'module':'util:SetVariable2','version':1,'parameters':{},'mapper':{'name':'capacity_ratio','scope':'roundtrip','value':'{{80 / 100}}'},'metadata':{'designer':{'x':0,'y':0}}}],'metadata':{'version':1}}
    (m/'blueprint.json').write_text(json.dumps(blueprint,indent=2))
    (m/'README.md').write_text('Draft only. Import into a separate Make account and verify module compatibility. Fixed sample values; not a production workflow. No credentials or execution included.')
    manifest=[]
    for name in ('battery-diagnostics','materials-catalogue','make-capacity-report'):
        target=root/(name+'.zip')
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for f in sorted((root/name).iterdir()):
                if f.is_file():z.write(f,f.name)
        with zipfile.ZipFile(target) as z:
            if z.testzip() is not None:raise ValueError('corrupt archive')
        manifest.append({'file':target.name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'status':'prototype'})
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
if __name__=='__main__':
    import sys
    print(json.dumps(package(sys.argv[1])))
