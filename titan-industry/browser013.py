import json,zipfile,hashlib,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from design012 import build
def run(root):
    root=Path(root).resolve();build(root)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width in (390,1280):
            page=browser.new_page(viewport={'width':width,'height':844})
            page.goto((root/'atelier-vitrail/index.html').as_uri())
            page.locator('#w').fill('200');page.locator('#h').fill('150');page.locator('#calc').click()
            assert page.locator('#result').inner_text()=='3.00 m²'
            page.goto((root/'science-inventory/index.html').as_uri())
            page.locator('#q').fill('balance')
            assert page.locator('tbody tr:visible').count()==1
            page.goto((root/'circular-textile/index.html').as_uri())
            page.locator('#cotton').fill('12');page.locator('#wool').fill('8');page.locator('#calc').click()
            assert page.locator('#result').inner_text()=='20 kg'
            page.close()
        browser.close()
    manifest=[]
    for name in ('atelier-vitrail','science-inventory','circular-textile'):
        target=root/(name+'.zip')
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for f in (root/name).iterdir():z.write(f,f.name)
        with zipfile.ZipFile(target) as z:assert z.testzip() is None
        manifest.append({'file':target.name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'status':'prototype_browser_tested'})
    (root/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print('6 browser checks passed; 3 ZIP packages verified')
if __name__=='__main__':run(sys.argv[1])
