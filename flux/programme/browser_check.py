"""Read-only local browser checks, no live payments or cloud services."""
import functools,http.server,pathlib,threading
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
