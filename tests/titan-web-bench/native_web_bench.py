"""One disposable browser proof of the lab capability, not a factory release."""
from pathlib import Path
import copy,os,sys,socket,tempfile,subprocess,json,zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'flux'/'factory'))
import browser_acceptance as b
import web_catalogue_contract as w
def main():
    if os.environ.get('GITHUB_ACTIONS')!='true':raise RuntimeError('Disposable CI only')
    path=b.driver_path()
    if not path:raise RuntimeError('Preinstalled ChromeDriver unavailable')
    cfg=copy.deepcopy(w.DEF);cfg['brand']='Fleuriste de test';cfg['draft']=False
    cfg['items'] += [{'id':f'X{i:02}','name':f'Objet de test {i:02}','category':'Décoration','description':'Échantillon fictif','availability':'available' if i%2==0 else 'unknown'} for i in range(25)]
    cfg['items'][0]['description']='</script><img src=x onerror=alert(1)>'
    with tempfile.TemporaryDirectory(prefix='titan-web-bench-') as name:
        root=Path(name).resolve();archive=w.build_zip(root/'catalogue.zip');digest=w.verify_zip(archive)
        assert digest=="576d9d4da52fa47324b9a02db259b91cb13a9ab6b37dee487911cd1bbbcaa17a",digest
        print('Exact bench ZIP sha256',digest,flush=True)
        extracted=root/'site';extracted.mkdir()
        with zipfile.ZipFile(archive) as z:
            assert sorted(z.namelist())==sorted(w.package_members());z.extractall(extracted)
        editor=extracted/'CONFIGURER.html';page=None
        from standalone_format import audit_markup
        assert audit_markup(editor.read_bytes());assert audit_markup(w.compile_site(w.DEF).encode('utf8'))
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        proc=subprocess.Popen([path,'--port='+str(port),'--allowed-ips=127.0.0.1'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        driver=b.Driver(f'http://127.0.0.1:{port}')
        def ready():
            try:return driver.call('GET','/status').get('ready')
            except OSError:return False
        def count():return driver.script('return document.getElementById("status").textContent')
        def cards():return driver.script('return document.querySelectorAll("#items article").length')
        def select(name,value):
            driver.script('const el=document.getElementById(arguments[0]);el.value=arguments[1];el.dispatchEvent(new Event("input",{bubbles:true}))',name,value)
        def search(value):
            driver.script('const el=document.getElementById("search");el.value=arguments[0];el.dispatchEvent(new Event("input",{bubbles:true}))',value)
        try:
            b.wait_for(ready,'ChromeDriver')
            for mobile in (False,True):
                d=root/('mobile' if mobile else 'desktop');d.mkdir()
                version=driver.start(d,mobile)
                try:
                    if not mobile:
                        driver.goto(editor.as_uri())
                        driver.click('build-site')
                        assert 'Invalide' in driver.script('return document.getElementById("status").textContent')
                        def put_config(value):
                            driver.script('const el=document.getElementById("config");el.value=arguments[0];el.dispatchEvent(new Event("input",{bubbles:true}))',value)
                        put_config(json.dumps(dict(cfg,items=cfg['items']+[cfg['items'][0]]),ensure_ascii=False))
                        driver.click('verify');assert 'Invalide' in driver.script('return document.getElementById("status").textContent')
                        put_config(json.dumps(cfg,ensure_ascii=False));driver.click('verify');assert '28 article(s)' in driver.script('return document.getElementById("status").textContent')
                        driver.click('confirm');driver.click('build-site')
                        page=d/'index.html';b.wait_for(lambda:page.is_file() and page.stat().st_size>0,'complete generated catalogue file')
                    assert page is not None
                    driver.goto(page.as_uri());b.wait_for(lambda:count()=='28 article(s) trouvé(s)','all cards')
                    assert cards()==12
                    driver.click('next');b.wait_for(lambda:'Page 2 / 3' in driver.script('return document.getElementById("page").textContent'),'page 2')
                    driver.click('next');assert cards()==4 and not driver.enabled('next')
                    driver.key('search','echantillon bleu');b.wait_for(lambda:count()=='1 article(s) trouvé(s)','text search')
                    assert cards()==1
                    driver.script('document.querySelector("#items summary").click()')
                    literal=driver.script('return document.querySelector("#items details p").textContent')
                    assert '</script><img' in literal
                    assert driver.script('return document.querySelectorAll("#items img").length')==0
                    select('category','Décoration');assert count()=='0 article(s) trouvé(s)' and driver.script('return !document.getElementById("empty").hidden')
                    driver.click('reset-filters');b.wait_for(lambda:count()=='28 article(s) trouvé(s)','reset restored all records')
                    select('availability','available');assert count()=='14 article(s) trouvé(s)'
                    search('objet 02');assert driver.script('return [...document.querySelectorAll("#items h2")].map(x=>x.textContent)')==['Objet de test 02']
                    view=driver.script('return {width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,height:document.getElementById("reset-filters").getBoundingClientRect().height,network:performance.getEntriesByType("resource").filter(x=>/^https?:/.test(x.name)).length}')
                    assert view['scroll']<=view['width']+1 and view['height']>=44 and view['network']==0
                    if mobile:assert 370<=view['width']<=410,view
                    print('Native catalogue bench',version,'mobile',mobile,view,flush=True)
                finally:driver.stop()
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
if __name__=='__main__':main()
