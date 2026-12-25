"""Private requalification of 70 historical JSON mode representatives.

Called by the existing heritage baseline lane, never a new manufacturing job.
A passed prototype is not a new product, catalogue entry or commercial approval.
"""
import io,json,os,re,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
import heritage_recovery as recovery
import heritage_qualification as deep
import heritage_failure as failure

PROFILES=json.loads(Path(__file__).with_name('heritage-json-profiles.json').read_text(encoding='utf8'))
REVISION=1
START=deep.START

def candidate_path(stage,ident):return stage/'json-prototypes'/(ident+'-json1.zip')

def launcher(family):
    return ('''import subprocess,sys\nfrom pathlib import Path\nroot=Path(__file__).resolve().parent\ntry:\n    source=input('Fichier JSON (Entrée = exemple) : ').strip().strip('"')\n    source=str(Path(source).resolve()) if source else str(root/'exemple.json')\n    args=[sys.executable,'-X','utf8','-B',str(root/'app.py'),source]\n'''+('''    dest=input('Nouveau résultat JSON : ').strip().strip('"')\n    if not dest:raise ValueError('Destination requise')\n    args.append(str(Path(dest).resolve()))\n''' if family=='group' else '')+'''    raise SystemExit(subprocess.run(args,cwd=root).returncode)\nexcept (OSError,ValueError,EOFError):\n    print('Entrée ou destination invalide.',file=sys.stderr)\n    raise SystemExit(2)\n''').encode('utf8')

def build(raw,ident,inspect,privacy):
    p=PROFILES[ident]
    if recovery.sha(raw)!=p['archive_sha256']:raise ValueError('original SHA mismatch')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=inspect(z);privacy(z)
        if z.testzip() or not {'app.py','test_app.py','exemple.json','README.md'}<=set(names) or not set(names)<={'app.py','test_app.py','exemple.json','README.md','START.bat'}:raise ValueError('unexpected prototype structure')
        original={n:z.read(n) for n in names}
    source=original['app.py']
    if recovery.sha(source)!=p['source_sha256']:raise ValueError('prototype source SHA mismatch')
    content=dict(original)
    family=p['family']
    if family not in ('formula','group','series','inventory','invoice'):raise ValueError('unknown prototype family')
    if p['guard_required']:
        if family=='formula':raise ValueError('unexpected formula revision')
        parts=re.split(rb'(?m)^if __name__\s*==\s*[\'\"]__main__[\'\"]\s*:',source)
        if len(parts)!=2:raise ValueError('exact entrypoint not found')
        call=f"\nif __name__=='__main__':\n    from FLUX_JSON_GUARD import main\n    raise SystemExit(main(run,mode={p['mode'] if family=='group' else None!r},sku={p['sku']!r},output_file={family=='group'!r},raw_result={family=='inventory'!r}))\n"
        content['app.py']=parts[0]+call.encode('utf8')
        content['FLUX_JSON_GUARD.py']=Path(__file__).with_name('heritage_json_guard.py').read_bytes()
    elif family!='formula':raise ValueError('missing guard')
    content.update({'FLUX-LANCER.py':launcher(family),'FLUX-START-WINDOWS.bat':START,'FLUX-FILIATION.json':recovery.canonical({'id':ident,'revision':'json1','original_sha256':p['archive_sha256'],'original_members':{n:recovery.sha(b) for n,b in original.items()},'prototype':True,'payment_enabled':False}),
        'FLUX-GUIDE-FR.txt':('LEVIF FLUX – reprise d’un prototype historique\nDécompresser complètement. Ouvrir FLUX-START-WINDOWS.bat avec Python 3.12. Consulter README.md et exemple.json. '+('Le résultat JSON est enregistré dans un nouveau fichier, jamais écrasé. ' if family=='group' else 'Le résultat JSON est affiché dans la console. ')+'Traitement local. Limites numériques et de taille explicites dans le code. Les seuils métier anciens restent à vérifier et ne constituent pas une recommandation professionnelle. Prototype non commercial.\n').encode('utf8')})
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in sorted(content.items()):
            info=zipfile.ZipInfo(n,(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
    data=out.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        inspect(z);privacy(z)
        if z.testzip() or any(z.read(n)!=b for n,b in content.items()):raise ValueError('candidate integrity')
    return data

def invalid_cases(p):
    family=p['family'];expected=p['oracle_input']
    if family=='formula':return ['{"a":10,"a":11,"b":4,"c":3,"d":20}','{"a":1e308,"b":1e308,"c":3,"d":20}','{"a":NaN,"b":4,"c":3,"d":20}','{"a":true,"b":4,"c":3,"d":20}']
    if family=='series':return ['[1e308,1e308]','[NaN,2]','[true,2]',json.dumps([1]*100001)]
    datum=expected[0];key=next(k for k in datum if type(datum[k]) is int);normal=json.dumps(datum)
    return ['['+normal[:-1]+',"'+key+'":1}]',json.dumps([{**datum,key:10**300}]),json.dumps([{**datum,key:float('inf')}]),json.dumps([datum,datum]),json.dumps([{**datum,'id':'x\x7f'}])]

def check_count(p):
    return 2+(4 if p['family'] in ('formula','series') else 5)+int(p['family']=='group')

def qualify(data,ident,inspect,privacy,guard):
    p=PROFILES[ident];family=p['family'];group=family=='group'
    with tempfile.TemporaryDirectory() as td:
        root=Path(td).resolve();work=root/'Logiciel FLUX é';work.mkdir();offline=root/'offline';offline.mkdir();(offline/'sitecustomize.py').write_bytes(guard);env=deep.child_env(root);env['PYTHONPATH']=str(offline)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inspect(z);privacy(z)
            if z.testzip():raise ValueError('candidate CRC')
            for n in z.namelist():(work/n).write_bytes(z.read(n))
        example=work/'exemple.json';before=recovery.sha(example.read_bytes());start=time.perf_counter()
        original_tests=subprocess.run([sys.executable,'-X','utf8','-B',str(work/'test_app.py')],cwd=work,env=env,capture_output=True,timeout=20)
        if original_tests.returncode:raise failure.test_failure('original_tests_failed',original_tests.stdout.decode('utf8','replace')+'\n'+original_tests.stderr.decode('utf8','replace'),work)
        # Independent oracle through the customer launcher. Original fixtures must also remain unmodified.
        fixture=root/'données de contrôle.json';fixture.write_text(json.dumps(p['oracle_input'],ensure_ascii=False),encoding='utf8');dest=root/'résultat contrôle.json'
        args=[sys.executable,'-X','utf8','-B',str(work/'app.py'),str(fixture)]+([str(dest)] if group else [])
        def invoke(interactive=False):
            command=[sys.executable,'-X','utf8','-B',str(work/'FLUX-LANCER.py')] if interactive else args
            response=(str(fixture)+'\n'+(str(dest)+'\n' if group else '')).encode('utf8') if interactive else None
            q=subprocess.run(command,cwd=root,input=response,env=env,capture_output=True,timeout=20)
            result=dest.read_bytes() if dest.exists() else q.stdout
            if interactive and not group:result=result.split(b': ',1)[-1]
            return q,result
        q,result=invoke(True)
        if q.returncode or json.loads(result)!=p['oracle_output']:raise ValueError('independent oracle mismatch')
        if group:
            old=dest.read_bytes();q,_=invoke()
            if q.returncode!=2 or dest.read_bytes()!=old:raise ValueError('overwrite guard')
            dest.unlink()
        for invalid in invalid_cases(p):
            fixture.write_text(invalid,encoding='utf8');q,result=invoke()
            if q.returncode!=2 or result or dest.exists():raise ValueError('invalid input or partial result')
        if recovery.sha(example.read_bytes())!=before:raise ValueError('original example changed')
        return {'candidate_sha256':recovery.sha(data),'checks':check_count(p),'runtime_ms':round((time.perf_counter()-start)*1000),'windows':os.name=='nt','prototype':True,'payment_enabled':False}

def read_status(state):
    p=Path(state)/'heritage-json-prototype-status.json'
    try:
        if p.is_symlink() or p.stat().st_size>100_000:return {}
        d=json.loads(p.read_bytes());return d['records'] if d.get('revision')==REVISION and isinstance(d.get('records'),dict) else {}
    except (OSError,ValueError,KeyError,AttributeError):return {}

def tick(state,stage,approved,inspect,privacy,guard):
    """Existing baseline resource and Windows gates apply before entering here."""
    import archive_key_windows as keys
    import factory_control as control
    records=read_status(state)
    for ident,p in sorted(PROFILES.items(),key=lambda x:(x[0] in records,records.get(x[0],{}).get('updated_at',0),x[0])):
        src=keys.private_path(stage/'originals'/(ident+'.zip'));dst=keys.private_path(candidate_path(stage,ident));prior=records.get(ident,{});now=int(time.time())
        if approved.get(ident)!=p['archive_sha256'] or not src.is_file():continue
        if prior.get('status')=='review_required' and 0<=now-prior.get('updated_at',0)<86400:continue
        try:
            raw=keys.bounded(src,recovery.MAX)
            if recovery.sha(raw)!=p['archive_sha256']:raise ValueError('original mismatch')
            if prior.get('status')=='prototype_passed' and prior.get('original_sha256')==p['archive_sha256'] and dst.is_file() and recovery.sha(keys.bounded(dst,recovery.MAX))==prior.get('candidate_sha256'):continue
            candidate=build(raw,ident,inspect,privacy);proof=qualify(candidate,ident,inspect,privacy,guard)
            if not proof['windows']:raise ValueError('Windows proof required')
            if not dst.exists():
                try:keys.secure_create(dst,candidate)
                except FileExistsError:pass
            if recovery.sha(keys.bounded(dst,recovery.MAX))!=proof['candidate_sha256'] or recovery.sha(keys.bounded(src,recovery.MAX))!=p['archive_sha256']:raise ValueError('source or destination changed')
            records[ident]={'status':'prototype_passed','original_sha256':p['archive_sha256'],'updated_at':now,**proof}
        except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
            records[ident]={'status':'review_required','original_sha256':p['archive_sha256'],'updated_at':now,'error':type(e).__name__}
        control.atomic_json(Path(state)/'heritage-json-prototype-status.json',{'revision':REVISION,'records':records});return True

def snapshot(state,now,stage):
    import archive_key_windows as keys
    records=read_status(state);proofs=[]
    if not records:return None
    for ident,p in PROFILES.items():
        r=records.get(ident,{})
        try:
            if r.get('status')!='prototype_passed' or r.get('original_sha256')!=p['archive_sha256'] or r.get('windows') is not True or r.get('prototype') is not True or r.get('payment_enabled') is not False or r.get('checks')!=check_count(p):continue
            if recovery.sha(keys.bounded(stage/'originals'/(ident+'.zip'),recovery.MAX))!=r['original_sha256'] or recovery.sha(keys.bounded(candidate_path(stage,ident),recovery.MAX))!=r['candidate_sha256']:continue
            if type(r.get('runtime_ms')) is not int or not 0<=r['runtime_ms']<=1000000:continue
            proofs.append([ident,r['original_sha256'],r['candidate_sha256'],r['checks'],r['runtime_ms']])
        except (OSError,ValueError,KeyError,TypeError):continue
    return {'v':1,'kind':'heritage_json_prototypes','t':int(now),'passed':len(proofs),'expected':len(PROFILES),'review':sum(isinstance(x,dict) and x.get('status')=='review_required' for x in records.values()),'receipt':proofs[int(now//900)%len(proofs)] if proofs else None}
