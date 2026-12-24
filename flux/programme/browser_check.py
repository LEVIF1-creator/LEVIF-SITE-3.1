"""Read-only local browser checks, no live payments or cloud services."""
import functools,http.server,json,pathlib,threading
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[2]
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as p:
        browser=p.chromium.launch()
        for width in (390,1280):
            page=browser.new_page(viewport={"width":width,"height":844})
            page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base+"/") else route.abort())
            page.goto(base+"/flux/programme/",wait_until="domcontentloaded")
            assert page.locator("h1").count()==1
            assert page.locator("main").evaluate("(e)=>e.scrollWidth<=e.clientWidth+1")
            assert page.locator('a[href*="buy.stripe.com"]').count()==0
            page.locator("#fp-refresh").click()
            page.wait_for_function("document.querySelector('#fp-refresh-status').textContent==='Inventaires publics actualisés.'",timeout=30000)
            page.close()
        # Studio FLUX: use the actual checked-out candidate catalogue, not fabricated offers.
        feed=json.loads((ROOT/"flux/marketplace/public-catalog.json").read_text(encoding="utf-8"))
        assert feed["schema"]==1
        candidates={}
        for product in feed["products"]:
            if (isinstance(product.get("sku"),str) and isinstance(product.get("title"),str)
                and product.get("status") in ("fixture_tested","technical_candidate")):
                candidates.setdefault(product["sku"],product)
        assert len(candidates)>=2
        for width in (320,390,1280):
            page=browser.new_page(viewport={"width":width,"height":844},is_mobile=width<400,has_touch=width<400)
            errors=[]
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base+"/") else route.abort())
            page.goto(base+"/flux/studio/",wait_until="domcontentloaded")
            page.wait_for_function("(count)=>document.querySelector('#status').textContent.includes(count+' référence(s)')",arg=str(len(candidates)),timeout=30000)
            assert page.locator("#results article").count()==min(len(candidates),12)
            if len(candidates)>12:
                page.locator("#more").click()
                assert page.locator("#results article").count()==min(len(candidates),24)
            page.locator("#query").fill("stock")
            page.locator("#search button").click()
            assert page.locator("#results article").count()>=2
            page.locator("#results article button").first.click()
            page.locator("#results article button").nth(1).click()
            assert page.locator("#comparison article").count()==2
            # SKU and link must refer to the current catalogue; there are no checkout links.
            from urllib.parse import urlparse,parse_qs
            for href in page.locator("#comparison article a").evaluate_all("(links)=>links.map(a=>a.getAttribute('href'))"):
                destination=urlparse(href)
                assert destination.path=="/flux/marketplace/produit.html"
                assert parse_qs(destination.query)["sku"][0] in candidates
            page.locator("#demo button").click()
            assert "4 unités" in page.locator("#demoResult").inner_text()
            page.locator("#roi button").click()
            assert "2,5 h/semaine" in page.locator("#roiResult").inner_text()
            assert "62,5 €" in page.locator("#roiResult").inner_text()
            page.locator("#diagnose input").first.check()
            page.locator("#diagnose button").click()
            assert "stock" in page.locator("#diagnosis").inner_text()
            page.locator("#academy summary").first.click()
            assert page.locator("#academy details[open]").count()==1
            assert page.locator("section").count()==7
            assert "références consultables" in page.locator("#quality").inner_text()
            assert "offres ouvertes à l’achat" in page.locator("#quality").inner_text()
            assert "Empreinte :" not in page.locator("#comparison").inner_text()
            assert "Tests sur jeux de données" not in page.locator("#results").inner_text()
            assert page.locator('a[href*="buy.stripe.com"]').count()==0
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
            assert page.evaluate("window.innerWidth")<=width+1
            assert not errors,errors
            print(f"PASS Studio FLUX 7 modules, viewport {width}px")
            page.close()
        page=browser.new_page()
        page.route("**/*",lambda route:route.continue_() if route.request.url.startswith(base+"/") else route.abort())
        page.goto(base+"/flux/titan-next/",wait_until="domcontentloaded")
        page.locator("#recherche-metiers").wait_for()
        page.wait_for_function("!document.querySelector('#recherche-metiers').disabled",timeout=30000)
        page.locator("#q").fill("plombier")
        page.locator("#recherche-metiers").click()
        page.wait_for_function("document.querySelector('#scope').textContent.includes('Métiers correspondants')",timeout=30000)
        assert page.locator("#cards").inner_text().strip()
        browser.close()
finally:server.shutdown()
