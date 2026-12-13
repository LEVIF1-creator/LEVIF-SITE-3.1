from pathlib import Path
from playwright.sync_api import sync_playwright
import json
R=Path(__file__).parent;results=[]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page();page.set_default_timeout(2500)
 for f in sorted(R.glob('demos/*/*/index.html')):
  page.goto('about:blank');page.evaluate('''()=>{let m={};Object.defineProperty(window,'localStorage',{value:{getItem:k=>m[k]||null,setItem:(k,v)=>m[k]=v}})}''');page.set_content(f.read_text());w=page.locator('#workspace');n=0
  for width in [390,1280]:
   page.set_viewport_size({'width':width,'height':800});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');n+=1
  w.locator('[name=label]').fill('Test dossier');w.locator('[name=qty]').fill('3');w.locator('[name=date]').fill('2026-12-15');w.locator('form button').click();assert w.locator('tbody tr').count()==1;n+=1
  assert '3 ' in w.locator('#metrics').inner_text();n+=1
  assert page.evaluate('JSON.parse(localStorage.getItem("flux34:"+document.querySelector("#workspace").dataset.id))[0].qty')==3;n+=1
  w.get_by_text('Terminer',exact=True).click();assert '1 terminés' in w.locator('#metrics').inner_text();n+=1
  if f.parent.name!='essentiel':assert '2026-12-15' in w.locator('#agenda').inner_text();n+=1
  if f.parent.name=='prestige':
   page.evaluate("URL.createObjectURL=b=>{window.payload=b.text();return 'blob:fake'};HTMLAnchorElement.prototype.click=function(){}");w.locator('#export-work').click();assert page.evaluate('async()=>JSON.parse(await window.payload).state[0].done');n+=1
  w.get_by_text('Supprimer',exact=True).click();assert w.locator('tbody tr').count()==0;n+=1
  results.append({'file':str(f.relative_to(R)),'checks':n})
 b.close()
(R/'audit.json').write_text(json.dumps(results,indent=2));print(len(results),sum(r['checks'] for r in results))
