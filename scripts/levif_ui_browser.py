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
        ctx=context(390,844,"no-preference")
        page=ctx.new_page()
        page.goto(base+"/flux/",wait_until="domcontentloaded")
        page.locator('header.top > nav > a[href="/flux/offres/"]').click(no_wait_after=True)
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
