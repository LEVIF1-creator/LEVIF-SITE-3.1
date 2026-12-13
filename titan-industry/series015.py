import json,zipfile,hashlib,sys,subprocess,tempfile,inspect
from pathlib import Path
import automations015 as a
SPECS=[
('reorder',[10,8,5,20],18),('invoice_age',[[{'id':'A','due':'2026-12-01','paid':False}],'2026-12-13'],{'A':12}),
('batch_trace',[[['A','B'],['B','A'],['B','C']],'A'],['A','B','C']),('energy_cost',[[10,20],.2],6.0),
('expiry_queue',[[{'id':'A','expiry':'2026-12-01'}],'2026-12-13'],['A']),('quality_yield',[90,10],90.0),
('duplicate_orders',[[{'reference':'A'},{'reference':'A'}]],['A']),('cash_forecast',[100,[20,-30]],['120','90']),
('maintenance_due',[120,20,100],{'remaining':0,'due':True}),('capacity_plan',[[5,7],10],{'load':12,'overflow':2}),
('supplier_score',[[{'on_time':True,'accepted':True},{'on_time':False,'accepted':True}]],50.0),('document_check',[['A','B'],['A']],['B'])]
def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);manifest=[]
    for name,args,expected in SPECS:
        path=out/(name+'.zip')
        code='from datetime import date\nfrom collections import Counter\nfrom decimal import Decimal\n'+inspect.getsource(getattr(a,name))
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('engine.py',code)
            z.writestr('main.py','import json,sys\nfrom engine import '+name+'\nwith open(sys.argv[1],encoding="utf-8") as f:args=json.load(f)\nprint(json.dumps('+name+'(*args)))\n')
            z.writestr('sample.json',json.dumps(args,indent=2))
            z.writestr('README.md','Python 3.12. Fonction: '+name+'. Paramètres positionnels: '+str(inspect.signature(getattr(a,name)))+'. Extraire et exécuter python main.py sample.json. Exemple fictif; vérifier les données avant usage professionnel.')
            z.writestr('START.bat','@echo off\ncd /d "%~dp0"\npython main.py sample.json\npause\n')
        with tempfile.TemporaryDirectory() as d:
            with zipfile.ZipFile(path) as z:assert z.testzip() is None;z.extractall(d)
            result=json.loads(subprocess.check_output([sys.executable,str(Path(d)/'main.py'),str(Path(d)/'sample.json')]))
            assert result==expected,(name,result,expected)
        manifest.append({'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'sample_test':'passed'})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print('12 standalone ZIP execution tests passed')
if __name__=='__main__':build(sys.argv[1])
