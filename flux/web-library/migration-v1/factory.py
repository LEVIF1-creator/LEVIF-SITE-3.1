"""Non-destructive FLUX migration staging factory."""
import argparse, hashlib, json, zipfile, pathlib, re, io, unicodedata
from collections import Counter
def sha(b): return hashlib.sha256(b).hexdigest()
def norm(s): return re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()).strip('-')
def inventory(root):
 rows=[]
 for f in sorted(root.glob('*.zip')):
  with zipfile.ZipFile(f) as z:
   if z.testzip(): raise ValueError(f'Corrupt archive: {f}')
   for name in sorted(z.namelist()):
    if not name.lower().endswith('.zip'): continue
    raw=z.read(name)
    with zipfile.ZipFile(io.BytesIO(raw)) as inner:
     if inner.testzip(): raise ValueError(name)
     pages=[n for n in inner.namelist() if n.endswith('index.html')]
     if len(pages)!=1: raise ValueError(f'Expected one index: {name}')
     html=inner.read(pages[0])
    rows.append(dict(archive=f.name,member=name,source_sha=sha(raw),html_sha=sha(html),key=norm(pathlib.PurePosixPath(name).stem)))
 return rows
def plan(rows,mapping):
 keys=Counter(r['key'] for r in rows); hashes=Counter(r['html_sha'] for r in rows)
 for r in rows:
  r['status']='duplicate_review' if keys[r['key']]>1 or hashes[r['html_sha']]>1 else 'mapping_review'
  if r['status']=='mapping_review' and r['key'] in mapping: r['status']='mapped';r['target']=mapping[r['key']]
 return rows
def stage(root,out,rows,library):
 for r in rows:
  if r['status']!='mapped': continue
  with zipfile.ZipFile(root/r['archive']) as z: raw=z.read(r['member'])
  if sha(raw)!=r['source_sha']: raise ValueError('Source changed')
  target=(library/r['target']).resolve()
  if not target.is_relative_to(library.resolve()) or not target.is_file(): raise ValueError('Invalid target')
  # Prototype is a reference, never a replacement for the source.
  dest=out/r['source_sha'];dest.mkdir(parents=True,exist_ok=True)
  for name,data in [('original.zip',raw),('reference.html',target.read_bytes())]:
   f=dest/name
   if f.exists() and f.read_bytes()!=data: raise ValueError('Immutable staging conflict')
   if not f.exists(): f.write_bytes(data)
  r['reference_sha']=sha(target.read_bytes());r['status']='staged_reference_not_migrated'
def main():
 p=argparse.ArgumentParser();p.add_argument('archives',type=pathlib.Path);p.add_argument('output',type=pathlib.Path);p.add_argument('--mapping',type=pathlib.Path);p.add_argument('--library',type=pathlib.Path);p.add_argument('--stage',action='store_true');a=p.parse_args()
 if a.output.resolve().is_relative_to(a.archives.resolve()): raise ValueError('Output must be outside source')
 rows=plan(inventory(a.archives),json.loads(a.mapping.read_text()) if a.mapping else {})
 a.output.mkdir(parents=True,exist_ok=True)
 if a.stage:
  if not a.library: p.error('--library required')
  stage(a.archives,a.output,rows,a.library)
 report=dict(target=3000,inventory=len(rows),statuses=dict(Counter(r['status'] for r in rows)),rows=rows)
 payload=json.dumps(report,ensure_ascii=False,indent=2).encode()
 f=a.output/('manifest-'+sha(payload)+'.json');f.write_bytes(payload)
 print(json.dumps({k:v for k,v in report.items() if k!='rows'}))
if __name__=='__main__': main()
