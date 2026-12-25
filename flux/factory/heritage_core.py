"""Private qualification of exact original 39 FLUX core packs.
Existing customer-facing offline demonstration and test suite are both exercised.
Never activate external connectors, modify product identity or claim commercial release.
"""
import io,json,os,re,sys,subprocess,tempfile,time,zipfile
from pathlib import Path
import heritage_baseline as base
import heritage_recovery as recovery
import heritage_failure as failure
PROFILES=json.loads(Path(__file__).with_name('heritage-core-profiles.json').read_text(encoding='utf8'))

def qualify(raw,ident,expected,inspect,privacy):
    p=PROFILES[ident]
    if recovery.sha(raw)!=expected:raise ValueError('origin changed')
    with tempfile.TemporaryDirectory() as td:
        root=Path(td).resolve();work=root/'product';guard=root/'offline';work.mkdir();guard.mkdir();(guard/'sitecustomize.py').write_bytes(base.GUARD)
        env=base.deep.child_env(root);env['PYTHONPATH']=str(guard)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            inspect(z);privacy(z)
            if z.testzip():raise ValueError('archive CRC')
            if z.read('PRODUIT.txt').decode('utf8').strip().lower()!=p['id']:raise ValueError('identity')
            if not {'demo_pro.py','DEMO-WINDOWS.bat','COMMENCER-ICI.md'}.issubset(z.namelist()):raise ValueError('missing user entry point')
            originals={}
            for n in z.namelist():
                if n.endswith('/'):continue
                dst=work/n;dst.parent.mkdir(parents=True,exist_ok=True);data=z.read(n);dst.write_bytes(data);originals[n]=recovery.sha(data)
        suite=work/p['suite']
        # Prove the fallback in the actual F15 candidate, including on Linux.
        # No global pip packages or host IANA data may satisfy this check.
        if ident=='CORE-F15' and (suite/'src'/'tzdata'/'__init__.py').is_file():
            env['PYTHONTZPATH']='';env['PYTHONNOUSERSITE']='1'
            probe=('import sys,pathlib,importlib.metadata as m; from datetime import datetime; '
                   'from zoneinfo import ZoneInfo; root=pathlib.Path(sys.argv[1]).resolve(); sys.path.insert(0,str(root)); '
                   'import tzdata; assert pathlib.Path(tzdata.__file__).resolve().is_relative_to(root); '
                   'd=m.distribution("tzdata"); assert d.version=="2026.6" and pathlib.Path(d.locate_file("")).resolve()==root; '
                   'z=ZoneInfo("Europe/Paris"); assert datetime(2026,1,1,tzinfo=z).utcoffset().total_seconds()==3600; '
                   'assert datetime(2026,7,1,tzinfo=z).utcoffset().total_seconds()==7200')
            check=subprocess.run([sys.executable,'-X','utf8','-B','-c',probe,str(suite/'src')],cwd=suite,env=env,capture_output=True,timeout=20)
            if check.returncode:raise ValueError('verified timezone fallback failed')
        start=time.perf_counter()
        q=subprocess.run([sys.executable,'-X','utf8','-W','error::DeprecationWarning','-B','-m','unittest','discover','-s','tests'],cwd=suite,env=env,capture_output=True,encoding='utf8',errors='replace',timeout=90)
        msg=q.stdout+'\n'+q.stderr;m=re.search(r'Ran (\d+) tests? in',msg)
        if q.returncode or not m or int(m[1])!=p['tests'] or 'skipped=' in msg:raise failure.test_failure('original_tests_failed',msg,suite/'tests')
        tests_ms=round((time.perf_counter()-start)*1000)
        start=time.perf_counter()
        q=subprocess.run([sys.executable,'-X','utf8','-B',str(work/'demo_pro.py'),'--json'],cwd=work,env=env,capture_output=True,encoding='utf8',errors='replace',timeout=120)
        demo_ms=round((time.perf_counter()-start)*1000)
        if q.returncode:raise failure.test_failure('demo_exit_failed',q.stdout+'\n'+q.stderr)
        result=json.loads(q.stdout);commands=result.get(p['id'])
        if set(result)!={p['id']} or not isinstance(commands,list) or len(commands)!=p['demo_commands'] or any(type(x.get('code')) is not int or x['code']!=0 for x in commands):raise ValueError('demo incomplete')
        if any(not (work/n).is_file() or recovery.sha((work/n).read_bytes())!=h for n,h in originals.items()):raise ValueError('original member modified')
        return {'tests_run':int(m[1]),'commands_run':len(commands),'tests_ms':tests_ms,'demo_ms':demo_ms,'original_sha256':expected,'windows':os.name=='nt','prototype':p['prototype'],'baseline_only':True,'payment_enabled':False,'checks':5}
