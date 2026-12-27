"""Public route navigation regression: local checkout only; no payments or network."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.parse import urlparse
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
import threading,json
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
    if route=='studio/':
     # A private, fixed synthetic catalogue proves functional paths without
     # tying the test to today's production stock or opening checkout.
     sample=[('PY-A','Quantité de stock','Python'),('PY-B','Inventaire en rayon','Python'),('PY-C','Échéances de facture','Python'),('PY-D','Conflits de rendez-vous','Python'),('PY-E','Restauration et sauvegarde','Python'),('APP-F','Planning des interventions','Application')]
     page.route('**/flux/marketplace/public-catalog.json',lambda route:route.fulfill(status=200,content_type='application/json',body=json.dumps({'products':[{'sku':sku,'title':title,'family':family,'payment_enabled':False} for sku,title,family in sample]})))
     page.reload(wait_until='domcontentloaded')
     page.wait_for_function("document.querySelector('#status').textContent.startsWith('6 référence')")
     assert page.locator('#quality').inner_text().endswith('0 offres ouvertes à l’achat.')
     for value,query,expected in [('invoice','facture','Échéances de facture'),('appointment','planning','Conflits de rendez-vous'),('backup','sauvegarde','Restauration et sauvegarde')]:
      for checkbox in page.locator('#diagnose input').all():checkbox.uncheck()
      page.locator('#family').select_option('Make')
      page.locator(f'#diagnose input[value={value}]').check()
      page.locator('#diagnose button').click()
      assert page.locator('#query').input_value()==query
      assert page.locator('#family').input_value()==''
      assert expected in page.locator('#results h3').all_text_contents()
     page.locator('#query').fill('stock');page.locator('#search button').click()
     assert page.locator('#results h3').count()==2
     page.locator('#results button').first.click()
     page.locator('#results button').nth(1).click()
     assert page.locator('#comparison article').count()==2
     assert page.locator('#compare-count').inner_text().startswith('2 / 2')
     page.locator('#query').fill('facture');page.locator('#search button').click()
     assert page.locator('#results h3').all_text_contents()==['Échéances de facture']
     page.locator('#results button').first.click()
     assert 'Deux références' in page.locator('#comp-status').inner_text()
     page.locator('#compare-jump').click()
     page.locator('#comparison button').first.click()
     assert page.locator('#comparison article').count()==1
     assert page.evaluate('document.activeElement.tagName')=='BUTTON'
     page.locator('#results button').first.click()
     assert 'Échéances de facture' in page.locator('#comparison h3').all_text_contents()
     page.locator('#compare-clear').click()
     assert page.locator('#comparison article').count()==0
     assert page.locator('#compare-empty').is_visible()
     assert page.locator('#results button').first.get_attribute('aria-pressed')=='false'
     assert page.evaluate('document.activeElement.id')=='compare-heading'
     page.locator('#demo button').click();assert '4 unités' in page.locator('#demoResult').inner_text()
     page.locator('#roi button').click();assert '2,5 h/semaine' in page.locator('#roiResult').inner_text()
     assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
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
