"""Validate original V2 archives without extraction or commercial publication."""
import argparse, pathlib, hashlib, json, zipfile, re
def audit(folder, reports):
    expected={x['lot']:x for x in reports['reports']}
    results=[]; seen={}
    for p in sorted(pathlib.Path(folder).glob('FLUX-sites-V2-*.zip')):
        m=re.fullmatch(r'FLUX-sites-(V2-\d{3})\.zip',p.name)
        if not m: continue
        lot=m[1]; sha=hashlib.sha256(p.read_bytes()).hexdigest()
        row=dict(lot=lot,file=p.name,sha256=sha,expected_sha256=expected.get(lot,{}).get('archive_sha256'),status='unverified')
        try:
            with zipfile.ZipFile(p) as z:
                names=z.namelist()
                if any(n.startswith(('/','\\')) or '..' in pathlib.PurePosixPath(n.replace('\\','/')).parts or ':' in n for n in names): raise ValueError('unsafe path')
                if len(names)!=len(set(names)): raise ValueError('duplicate archive entries')
                if z.testzip() is not None: raise ValueError('CRC error')
                row['html_entries']=sum(n.lower().endswith('.html') for n in names)
            row['status']='hash_verified' if row['expected_sha256']==sha else ('hash_mismatch' if row['expected_sha256'] else 'crc_only')
            if sha in seen: row['duplicate_of']=seen[sha]
            else: seen[sha]=lot
        except (ValueError,zipfile.BadZipFile) as e: row.update(status='rejected',error=str(e))
        results.append(row)
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('--output',required=True);a=p.parse_args()
    reports=json.loads(pathlib.Path(__file__).with_name('recovery-v2-all.json').read_text())
    pathlib.Path(a.output).write_text(json.dumps(audit(a.folder,reports),indent=2))
