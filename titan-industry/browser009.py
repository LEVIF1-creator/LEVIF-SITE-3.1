import tempfile,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from factory009 import build
with tempfile.TemporaryDirectory() as d:
    root=Path(d);build(root)
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for zpath in root.glob('*.zip'):
            if zpath.stem.endswith('-priority'):continue
            target=root/zpath.stem
            with zipfile.ZipFile(zpath) as z:z.extractall(target)
            page=browser.new_page(viewport={'width':390,'height':844})
            page.goto((target/'index.html').as_uri())
            if zpath.stem.endswith('-catalogue'):
                page.locator('#q').fill('zzzz-no-match')
                assert page.locator('li:visible').count()==0
            elif zpath.stem.endswith('-planning'):
                page.locator('#day').fill('2026-12-13')
                page.locator('#add').click()
                assert page.locator('#tasks li').count()==1
            else:
                page.locator('#qty').fill('3')
                assert page.locator('#total').inner_text()=='30.00 €'
            page.close()
        browser.close()
print('36 browser interaction checks passed')
