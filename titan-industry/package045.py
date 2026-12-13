import json,inspect,zipfile,hashlib,subprocess,tempfile,sys
from pathlib import Path
import automations045 as a
CLI='''import json,logging,sys
from pathlib import Path
from engine import execute
def main():
    try:
        config=json.loads(Path(__file__).with_name("config.json").read_text())
        logging.basicConfig(filename=Path(__file__).with_name("run.log"),level=getattr(logging,config["log_level"]),format="%(asctime)s %(levelname)s %(message)s")
        args=json.loads(Path(sys.argv[1]).read_text())
        if not isinstance(args,list):raise ValueError("Expected JSON array")
        result=execute(*args)
        print(json.dumps(result,allow_nan=False))
        logging.info("Completed")
        return 0
    except Exception as e:
        logging.error("Execution failed: %s",type(e).__name__)
        print(json.dumps({"error":type(e).__name__}),file=sys.stderr)
        return 1
if __name__=="__main__":sys.exit(main())
'''
def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);manifest=[]
    for name,args,expected in a.SPECS:
        fn=getattr(a,name);path=out/(name+'.zip')
        code='from datetime import date,datetime\nfrom collections import Counter\nimport math\n'+inspect.getsource(fn)+'\nexecute='+name+'\n'
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('engine.py',code);z.writestr('main.py',CLI)
            z.writestr('config.json',json.dumps({'log_level':'INFO'}))
            z.writestr('sample.json',json.dumps(args))
            z.writestr('README.md',f'Prototype Python 3.12 sans dépendance. Fonction {name}{inspect.signature(fn)}. Extraire puis lancer python main.py sample.json. Modifier le tableau JSON selon la signature. Journal run.log. Code retour 1 en cas d’erreur. Données fictives; validation métier requise.')
            z.writestr('START.bat','@echo off\ncd /d "%~dp0"\npython main.py sample.json\npause\n')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with zipfile.ZipFile(path) as z:assert z.testzip() is None;z.extractall(p)
            cmd=[sys.executable,str(p/'main.py')]
            assert json.loads(subprocess.check_output(cmd+[str(p/'sample.json')]))==expected,name
            (p/'invalid.json').write_text('{}')
            bad=subprocess.run(cmd+[str(p/'invalid.json')],capture_output=True)
            assert bad.returncode==1 and 'ERROR' in (p/'run.log').read_text(),name
        manifest.append({'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'sample_and_error_test':'passed'})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print('48 ZIPs; 96 execution checks passed')
if __name__=='__main__':build(sys.argv[1])
