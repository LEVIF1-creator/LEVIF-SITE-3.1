from pathlib import Path
from playwright.sync_api import sync_playwright
import json,math
R=Path(__file__).parent
expected=[2,20,85,25,6,2300,48,22.222,12,16,650,5,38.6,25,22.75,6000,250,10,4,450,6,13.333,6,100,325,3.2,30,12,40,2400]
results=[]
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=b.new_page();page.set_default_timeout(2000)
 for f in sorted(R.glob('demos/*/*/index.html')):
  errors=[]; handler=lambda e:errors.append(str(e));page.on('pageerror',handler);page.goto('about:blank');page.set_content(f.read_text());n=0
  for w in [390,1280]:
   page.set_viewport_size({'width':w,'height':800});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');n+=1
  i=int(f.parent.parent.name);assert abs(float(page.locator('#module-result').inner_text())-expected[i-1])<.0011,(i,page.locator('#module-result').inner_text());n+=1
  page.locator('#ma').fill('0');page.evaluate("document.querySelector('#special-form').dispatchEvent(new Event('submit',{cancelable:true}))");assert page.locator('#module-result').inner_text()=='Valeurs invalides';n+=1
  page.locator('#ma').fill('10');page.locator('#special-form button').click();assert float(page.locator('#module-result').inner_text())>=0;n+=1
  if f.parent.name!='essentiel':
   page.locator('#record-module').click();assert page.locator('#module-history li').count()==1;n+=1
   page.locator('#filter').fill('zzzz');assert page.locator('article:visible').count()==0;page.locator('#filter').fill('');assert page.locator('article:visible').count()==3;n+=2
  page.evaluate("window.payload=null;URL.createObjectURL=b=>{window.payload=b.text();return 'blob:fake'};HTMLAnchorElement.prototype.click=function(){}")
  if f.parent.name=='prestige':
   page.locator('#save-module').click();d=page.evaluate('async()=>JSON.parse(await window.payload)');assert d['a']==10 and abs(d['value']-float(page.locator('#module-result').inner_text()))<.001;n+=1
  page.locator('[name=nom]').fill('Test');page.locator('[name=email]').fill('test@example.com');page.locator('#contact button').click();d=page.evaluate('async()=>JSON.parse(await window.payload)');assert d['nom']=='Test';n+=1
  assert not errors,errors;n+=1;page.remove_listener('pageerror',handler);results.append({'file':str(f.relative_to(R)),'checks':n})
 b.close()
(R/'audit.json').write_text(json.dumps(results,indent=2));print(len(results),sum(x['checks'] for x in results))
