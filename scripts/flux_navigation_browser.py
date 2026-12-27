"""Public route navigation regression: local checkout only; no payments or network."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlparse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import threading
ROOT=Path(__file__).resolve().parents[1]
ROUTES=['','recherche/','metiers/','studio/','marketplace/','produits/','offres/','sites/','programme/','telechargements/','relation-client/','machine/','titan-next/','titan-catalogue/','industrial/','marketplace/compte.html','marketplace/commande.html','marketplace/produit.html']
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{server.server_port}'
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(headless=True)
  for size in [(1280,900),(390,844),(320,720)]:
   ctx=browser.new_context(viewport=dict(zip(('width','height'),size)),reduced_motion='reduce')
   ctx.route('**/*',lambda route: route.continue_() if urlparse(route.request.url).netloc==urlparse(base).netloc else route.abort())
   for route in ROUTES:
    page=ctx.new_page()
    page.goto(base+'/flux/'+route,wait_until='domcontentloaded',timeout=20000)
    nav=page.locator('.flux-route-nav');nav.wait_for(timeout=5000)
    assert nav.locator('.frn-primary a').count()==4
    assert nav.locator('.frn-location').is_visible()
    summary=nav.locator('summary');summary.click()
    assert nav.get_by_role('link',name='Assistance',exact=True).is_visible()
    rect=nav.locator('.frn-panel').bounding_box(); assert rect['x']>=-1 and rect['x']+rect['width']<=size[0]+1,(route,size,rect)
    page.keyboard.press('Escape');assert not nav.locator('details').evaluate('(el)=>el.open')
    assert page.evaluate('document.activeElement.tagName')=='SUMMARY'
    rect=nav.bounding_box();assert rect['x']>=-1 and rect['x']+rect['width']<=size[0]+1,(route,size,rect)
    assert page.locator('a.levif-skip').count()==1
    if not route:
     assert page.locator('.flux-quick-paths a').count()==4
     assert page.locator('.flux-journey').first.evaluate("(el)=>Boolean(el.compareDocumentPosition(document.querySelector('[aria-labelledby=flux-vision-title]')) & Node.DOCUMENT_POSITION_FOLLOWING)")
     page.locator('.journey-form select[name=q]').select_option('stock')
     page.locator('.journey-form select[name=tech]').select_option('Python')
     page.locator('.journey-form button').click()
     page.wait_for_url('**/flux/recherche/?q=stock&tech=Python')
     page.locator('.flux-route-nav').wait_for()
    print('PASS',size,route or 'accueil', flush=True)
    page.close()
   ctx.close()
  # A fresh visit with ordinary motion should not be scrolled by the tour.
  page=browser.new_page(viewport={'width':390,'height':844})
  page.route('**/*',lambda route: route.continue_() if urlparse(route.request.url).netloc==urlparse(base).netloc else route.abort())
  page.goto(base+'/flux/',wait_until='domcontentloaded');page.locator('.fg-launch').wait_for()
  page.wait_for_timeout(5000)
  assert page.locator('.fg-panel').is_hidden()
  assert page.evaluate('scrollY') < 10
  page.locator('.fg-launch').click();assert page.locator('.fg-panel').is_visible()
  assert page.locator('.fg-pause').inner_text()=='Lecture'
  page.locator('.fg-next').click();assert page.locator('.fg-count').inner_text().startswith('2 / ')
  page.keyboard.press('Escape');assert page.locator('.fg-panel').is_hidden()
  browser.close()
finally: server.shutdown()
