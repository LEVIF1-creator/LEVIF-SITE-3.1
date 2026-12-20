#!/usr/bin/env python3
"""Read-only regression. Synthetic fixtures exist only in the intercepted test response."""
import copy
import json
import re
import shutil
import subprocess
from datetime import date
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
CC=["index-carickat","a-propos","animaux","boutique","caricatures","commande","contact","expression-corporelle","galerie","heros","originaux","process","projet-le-chat","soutien"]
PAGES={**{p+".html":"carickat" for p in CC},"index-beb.html":"beb","index-yossy.html":"yossy","flux/index.html":"flux","flux/offres/index.html":"flux","flux/relation-client/index.html":"flux","flux/programme/index.html":"flux","flux/sites/index.html":"flux","yossi/relation-client/index.html":"yossy","yossi/outils/index.html":"yossy","yossi/sites/index.html":"yossy"}
raw=(ROOT/"credibilite/config.js").read_text()
cfg=json.loads(raw.split("window.LEVIF_TRUST_CONFIG = ",1)[1].strip().rstrip(";"))
assert cfg["publicationEnabled"] is True and cfg["advertisingEnabled"] is True
assert set(cfg["universes"])=={"carickat","flux","yossy","beb"}
for v in cfg["universes"].values():
    assert v["enabled"] is True
    assert all(v[k]==[] for k in ["testimonials","partners","certifications","references","press"])
    assert v["advertising"]=={"enabled":True,"placements":[]}
assert cfg["universes"]["carickat"]["google"]["profileName"] == "LEVIF Art"
assert cfg["universes"]["carickat"]["google"]["reviewUrl"].startswith("https://search.google.com/local/writereview?placeid=")
assert all(cfg["universes"][b]["google"] is None for b in ("flux","yossy","beb"))
for p,brand in PAGES.items():
    html=(ROOT/p).read_text()
    assert f'<section hidden data-levif-trust="{brand}"' in html,p
    assert html.count('src="/credibilite/trust.js?v=1"')==1,p
    expected_ad = brand=="carickat" or p in {"flux/index.html","index-yossy.html","index-beb.html"}
    assert (html.count('src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-7615927970609037"')==1) == expected_ad,p
    assert 'data-levif-legacy-ad="disabled"' not in html,p
assert "data-levif-trust" not in (ROOT/"index.html").read_text()
assert "adsbygoogle.js" not in (ROOT/"index.html").read_text()
assert "pub-7615927970609037" in (ROOT/"ads.txt").read_text()
for p in ["credibilite/config.js","credibilite/trust.js","flux/relation-client/relation.js"]:
    subprocess.run(["node","--check",str(ROOT/p)],check=True)
print("PASS",len(PAGES),"empty trust slots; four isolated monetization configs; 17 AdSense loaders; portal unchanged")
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as pw:
        chrome=shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        browser=pw.chromium.launch(executable_path=chrome,headless=True,args=["--no-sandbox"])
        def context(fixture=None,width=390):
            ctx=browser.new_context(viewport={"width":width,"height":844},reduced_motion="reduce")
            def route(r):
                u=r.request.url
                if fixture is not None and u.startswith(base+"/credibilite/config.js"):
                    r.fulfill(content_type="application/javascript",body="window.LEVIF_TRUST_CONFIG="+json.dumps(fixture)+";")
                elif u.startswith(base+"/") and "/api/" not in u:
                    r.continue_()
                else:
                    r.abort()
            ctx.route("**/*",route)
            return ctx
        ctx=context()
        page=ctx.new_page()
        for p in PAGES:
            page.goto(base+"/"+p,wait_until="domcontentloaded")
            slot=page.locator("[data-levif-trust]")
            expect(slot).to_have_count(1)
            if PAGES[p]=="carickat":
                expect(slot).to_be_visible()
                expect(slot).to_contain_text("Fiche Google : LEVIF Art")
                expect(slot.get_by_role("link",name="Donner votre avis sur Google")).to_have_attribute("href",cfg["universes"]["carickat"]["google"]["reviewUrl"])
                expect(slot.get_by_role("link",name="Consulter les avis Google")).to_have_attribute("href",cfg["universes"]["carickat"]["google"]["profileUrl"])
                expect(slot.locator(".lt-rating")).to_have_count(0)
            else:
                expect(slot).to_be_hidden()
                assert slot.evaluate("(e)=>e.getBoundingClientRect().height===0 && e.children.length===0"),p
        page.goto(base+"/flux/relation-client/",wait_until="domcontentloaded")
        expect(page.locator("#avis")).to_be_hidden()
        expect(page.locator("#retour")).to_be_visible()
        expect(page.locator("#submit")).to_be_enabled()
        page.goto(base+"/",wait_until="domcontentloaded")
        expect(page.locator("[data-levif-trust]")).to_have_count(0)
        ctx.close()
        print("PASS actual LEVIF Art review links, zero empty slot layout elsewhere, private support intact")
        fixture=copy.deepcopy(cfg)
        fixture["publicationEnabled"]=True
        fixture["advertisingEnabled"]=False
        d=fixture["universes"]["carickat"]
        d["enabled"]=True
        now=date.today().isoformat()
        d["google"]={"approved":True,"brand":"carickat","verifiedOn":now,"profileUrl":"https://www.google.com/maps/place/TEST_ONLY","reviewUrl":"https://search.google.com/local/writereview?placeid=TEST_ONLY","rating":4.3,"reviewCount":7,"ratingAsOf":now}
        rec={"approved":True,"brand":"carickat","verifiedOn":now,"title":"TEST ONLY","sourceUrl":"https://example.invalid/proof","publicationConsent":True}
        d["testimonials"]=[dict(rec,quote="SYNTHETIC TEST ONLY",author="TEST"),dict(rec,brand="flux",quote="WRONG BRAND",author="TEST"),dict(rec,publicationConsent=False,quote="NO CONSENT",author="TEST")]
        d["partners"]=[dict(rec,title="VALID TEST PARTNER"),dict(rec,title="UNAPPROVED",approved=False)]
        d["certifications"]=[dict(rec,title="EXPIRED",expiresOn="2000-01-01"),dict(rec,title="BAD URL",sourceUrl="javascript:alert(1)")]
        d["advertising"]={"enabled":True,"placements":[dict(rec,title="TEST SPONSOR",kind="sponsor",advertiser="TEST",destinationUrl="https://example.invalid/offer",contexts=["home"]),dict(rec,title="WRONG CONTEXT",kind="affiliate",advertiser="TEST",destinationUrl="https://example.invalid/offer",contexts=["gallery"])]}
        for width in [390,1280]:
            ctx=context(fixture,width)
            page=ctx.new_page()
            page.goto(base+"/index-carickat.html",wait_until="domcontentloaded")
            slot=page.locator("[data-levif-trust]")
            expect(slot).to_be_visible()
            expect(slot).to_contain_text("4,3 / 5")
            expect(slot).to_contain_text("7 avis Google")
            expect(slot).to_contain_text("SYNTHETIC TEST ONLY")
            expect(slot).to_contain_text("VALID TEST PARTNER")
            for bad in ["WRONG BRAND","NO CONSENT","UNAPPROVED","EXPIRED","BAD URL","TEST SPONSOR"]:
                expect(slot).not_to_contain_text(bad)
            expect(slot.get_by_role("link",name="Donner votre avis sur Google")).to_have_attribute("href",d["google"]["reviewUrl"])
            assert slot.evaluate("(e)=>{const r=e.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1}")
            for p in ["index-beb.html","index-yossy.html","flux/index.html"]:
                page.goto(base+"/"+p,wait_until="domcontentloaded")
                expect(page.locator("[data-levif-trust]")).to_be_hidden()
            ctx.close()
        fixture["advertisingEnabled"]=True
        ctx=context(fixture)
        page=ctx.new_page()
        page.goto(base+"/index-carickat.html",wait_until="domcontentloaded")
        slot=page.locator("[data-levif-trust]")
        expect(slot).to_contain_text("TEST SPONSOR")
        expect(slot).not_to_contain_text("WRONG CONTEXT")
        expect(slot.locator('a[rel~="sponsored"]')).to_have_count(1)
        page.goto(base+"/galerie.html",wait_until="domcontentloaded")
        expect(page.locator("[data-levif-trust]")).to_contain_text("WRONG CONTEXT")
        expect(page.locator("[data-levif-trust]")).not_to_contain_text("TEST SPONSOR")
        ctx.close()
        fixture["universes"]["carickat"]["google"]["reviewUrl"]="https://google.com.evil.invalid/local/writereview?placeid=TEST"
        fixture["universes"]["carickat"]["advertising"]["enabled"]=False
        ctx=context(fixture)
        page=ctx.new_page()
        page.goto(base+"/index-carickat.html",wait_until="domcontentloaded")
        slot=page.locator("[data-levif-trust]")
        expect(slot.get_by_role("link",name="Donner votre avis sur Google")).to_have_count(0)
        expect(slot).not_to_contain_text("TEST SPONSOR")
        ctx.close()
        print("PASS synthetic-only approval, consent, expiry, URL validation, brand isolation, mobile and desktop, advertising gates and context")
        browser.close()
finally:
    server.shutdown()
