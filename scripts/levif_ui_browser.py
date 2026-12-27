#!/usr/bin/env python3
"""Local browser smoke test; all non-local requests and /api requests are blocked."""
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
import shutil
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=str(ROOT)))
Thread(target=server.serve_forever,daemon=True).start()
base=f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as pw:
        chrome=shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        browser=pw.chromium.launch(executable_path=chrome,headless=True,args=["--no-sandbox"])
        def context(width,height,motion):
            ctx=browser.new_context(viewport={"width":width,"height":height},reduced_motion=motion,has_touch=width<700)
            ctx.route("**/*",lambda route: route.continue_() if route.request.url.startswith(base+"/") and "/api/" not in route.request.url else route.abort())
            return ctx
        for width,height in [(390,844),(1280,800)]:
            ctx=context(width,height,"reduce")
            page=ctx.new_page()
            page.goto(base+"/",wait_until="domcontentloaded")
            expect(page.locator("header")).to_have_text("LEVIF")
            expect(page.locator(".choice")).to_have_count(2)
            page.keyboard.press("Tab")
            expect(page.locator(".levif-skip")).to_be_focused()
            page.locator(".choice.artistic").click()
            expect(page).to_have_url(base+"/index-carickat.html")
            expect(page.locator("header .site-logo")).to_have_text("CariCkat")
            expect(page.locator(".levif-cinematic-v5")).to_have_count(0)
            page.goto(base+"/flux/",wait_until="domcontentloaded")
            trigger=page.locator(".fd-trigger")
            expect(trigger).to_be_visible()
            if width<700:
                logo=page.locator("header.top .logo").bounding_box()
                menu=trigger.bounding_box()
                assert menu["y"]>=logo["y"]+logo["height"]-1,(logo,menu)
            if width<700: trigger.tap()
            else:
                trigger.focus()
                page.keyboard.press("Enter")
            expect(trigger).to_have_attribute("aria-expanded","true")
            expect(page.locator(".fd-close")).to_be_focused()
            page.keyboard.press("Escape")
            expect(trigger).to_have_attribute("aria-expanded","false")
            expect(trigger).to_be_focused()
            page.goto(base+"/index-yossy.html",wait_until="domcontentloaded")
            assert page.locator("#visual-stage video").evaluate("(v)=>v.paused")
            print("PASS viewport",width,height)
            ctx.close()
        for width,height in [(360,800),(844,390),(1280,800)]:
            ctx=context(width,height,"reduce")
            page=ctx.new_page()
            for route in ["/index-carickat.html","/galerie.html"]:
                page.goto(base+route,wait_until="domcontentloaded")
                # V5: the artist requested background-only photos and the taped original sketch.
                links=page.locator('a[data-cc-art-viewer="carnet"]')
                expect(links).to_have_count(1)
                expect(page.locator('a[data-cc-art-viewer="fragments"]')).to_have_count(0)
                expect(links.first).to_have_attribute("href","images/carickat-carnet-001.webp")
                links.first.scroll_into_view_if_needed()
                links.first.click()
                dialog=page.locator(".cc-original-dialog")
                expect(dialog).to_be_visible()
                expect(dialog.locator(".cc-original-close")).to_be_focused()
                expect(dialog.locator(".cc-original-count")).to_have_text("1 / 1")
                expect(dialog.locator(".cc-original-image")).to_have_attribute("src",base+"/images/carickat-carnet-001.webp")
                image=dialog.locator(".cc-original-image")
                expect(image).to_be_visible()
                page.wait_for_function("document.querySelector('.cc-original-image').naturalWidth > 0")
                assert image.evaluate("(i)=>getComputedStyle(i).objectFit==='contain' && getComputedStyle(i).filter==='none' && getComputedStyle(i).transform==='none'")
                expect(dialog.locator(".cc-original-prev")).not_to_be_visible()
                expect(dialog.locator(".cc-original-next")).not_to_be_visible()
                expect(dialog.locator(".cc-original-file")).to_have_attribute("href",base+"/images/carickat-carnet-001.webp")
                assert dialog.evaluate("(d)=>{const r=d.getBoundingClientRect();return r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1}")
                page.keyboard.press("Escape")
                expect(dialog).not_to_be_visible()
                expect(links.first).to_be_focused()
            print("PASS original sketch viewer and responsive dialog",width,height)
            ctx.close()
        ctx=context(390,844,"no-preference")
        page=ctx.new_page()
        page.goto(base+"/flux/",wait_until="domcontentloaded")
        page.locator('.frn-menu summary').click()
        page.locator('.frn-panel a[href="/flux/offres/"]').click(no_wait_after=True)
        expect(page.locator(".levif-cinematic-v5")).to_be_attached(timeout=2000)
        expect(page).to_have_url(base+"/flux/offres/",timeout=10000)
        expect(page.locator(".levif-cinematic-v5")).to_have_count(0,timeout=5000)
        print("PASS binary transition and navigation")
        page.goto(base+"/index-carickat.html",wait_until="domcontentloaded")
        page.locator('header .site-menu a[href="galerie.html"]').click(no_wait_after=True)
        expect(page.locator(".levif-cinematic-v5")).to_be_attached(timeout=2000)
        expect(page).to_have_url(base+"/galerie.html",timeout=10000)
        expect(page.locator(".levif-cinematic-v5")).to_have_count(0,timeout=5000)
        print("PASS ink transition and navigation")
        ctx.close()
        browser.close()
finally:
    server.shutdown()
