"""Disposable native browser recipe: local images, export, accessible viewer."""
import hashlib,os,pathlib,socket,subprocess,tempfile,zipfile
import browser_acceptance as b
import standalone_portfolio as p

def main():
    if os.environ.get('GITHUB_ACTIONS')!='true':raise RuntimeError('Disposable CI only')
    driver_path=b.driver_path()
    if not driver_path:raise RuntimeError('ChromeDriver unavailable')
    with tempfile.TemporaryDirectory(prefix='titan-photo-portfolio-') as name:
        root=pathlib.Path(name).resolve();archive=p.build(root)
        proof=p.verify(archive)
        print('Portfolio ZIP',hashlib.sha256(archive.read_bytes()).hexdigest(),proof,flush=True)
        site=root/'site';site.mkdir()
        with zipfile.ZipFile(archive) as z:
            assert set(z.namelist())==set(p.compile_spec(p.CONTRACT));z.extractall(site)
        photos=[]
        for i,rgb in enumerate(((20,90,160),(200,130,30))):
            file=root/('sample'+str(i)+'.png');file.write_bytes(p.draw_png(rgb));photos.append(file)
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        proc=subprocess.Popen([driver_path,'--port='+str(port),'--allowed-ips=127.0.0.1'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        driver=b.Driver(f'http://127.0.0.1:{port}');page=None
        def ready():
            try:return driver.call('GET','/status').get('ready')
            except OSError:return False
        def status():return driver.script('return document.getElementById("status").textContent')
        def set_value(name,value):driver.script('const el=document.getElementById(arguments[0]);el.value=arguments[1];el.dispatchEvent(new Event("input",{bubbles:true}))',name,value)
        try:
            b.wait_for(ready,'ChromeDriver')
            for mobile in (False,True):
                downloads=root/('mobile' if mobile else 'desktop');downloads.mkdir();version=driver.start(downloads,mobile)
                try:
                    if not mobile:
                        driver.goto((site/'CONFIGURER.html').as_uri())
                        assert not driver.enabled('export')
                        set_value('brand','Portfolio test')
                        driver.key('file',str(photos[0]));set_value('photo-title','Bleue');driver.click('add')
                        b.wait_for(lambda:'Invalide' in status(),'missing alt rejected')
                        assert not driver.enabled('export')
                        set_value('photo-alt','Rectangle bleu de test');set_value('photo-caption','<img onerror=alert(1)>');driver.click('add')
                        b.wait_for(lambda:'Photo ajoutée' in status(),'first photo added')
                        driver.key('file',str(photos[1]));set_value('photo-title','Ocre');set_value('photo-alt','Rectangle ocre de test');driver.click('add')
                        b.wait_for(lambda:driver.script('return document.querySelectorAll("#photos li").length')==2,'second photo added')
                        driver.click('export');assert 'Invalide' in status()
                        driver.click('rights');driver.click('export')
                        page=downloads/'index.html';b.wait_for(lambda:page.is_file() and page.stat().st_size>0,'portable portfolio site')
                    assert page is not None
                    driver.goto(page.as_uri())
                    b.wait_for(lambda:driver.script('const p=document.getElementById("photo");return p.complete&&p.naturalWidth===32'),'first decoded raster')
                    assert driver.script('return document.getElementById("photo").alt')=='Rectangle bleu de test'
                    assert driver.script('return document.getElementById("caption").textContent')=='<img onerror=alert(1)>'
                    assert driver.script('return document.querySelectorAll("img").length')==1
                    assert not driver.enabled('prev');driver.click('next')
                    b.wait_for(lambda:driver.script('return document.getElementById("photo").alt')=='Rectangle ocre de test','second photo')
                    assert not driver.enabled('next')
                    driver.script('document.getElementById("viewer").dispatchEvent(new KeyboardEvent("keydown",{key:"ArrowLeft",bubbles:true}))')
                    assert driver.script('return document.getElementById("photo").alt')=='Rectangle bleu de test'
                    driver.click('expand')
                    assert driver.script('return document.getElementById("photo").classList.contains("expanded")&&document.getElementById("expand").getAttribute("aria-pressed")==="true"')
                    view=driver.script('return {width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth,height:document.getElementById("expand").getBoundingClientRect().height,network:performance.getEntriesByType("resource").filter(x=>/^https?:/.test(x.name)).length}')
                    assert view['scroll']<=view['width']+1 and view['height']>=44 and view['network']==0
                    if mobile:assert 370<=view['width']<=410,view
                    print('Native photo portfolio',version,'mobile',mobile,view,flush=True)
                finally:driver.stop()
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)

if __name__=='__main__':main()
