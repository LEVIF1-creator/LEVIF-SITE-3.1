"""Browser acceptance with isolated fixture catalogue; never calls payment or Make."""
import hashlib
import json
import shutil
import threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[2]
# Bind fixture identities to the actual catalog, not a copied hash.
real_products = json.loads((ROOT / "flux/marketplace/public-catalog.json").read_text(encoding="utf-8"))["products"]
def standalone_sku(prefix, title):
    matches = [p["sku"] for p in real_products if p["sku"].startswith(prefix) and p["title"] == title]
    assert len(matches) == 1, (prefix, title)
    return matches[0]
WEB_SKU = standalone_sku("FLUX-WEB-INNOV-", "Site configurable d’estimation de prestations")
APP_SKU = standalone_sku("FLUX-APP-INNOV-", "Dossier de clôture et passation : liste de contrôle interactive")
products = [
    dict(sku=WEB_SKU, title="Site configurable d’estimation de prestations", family="Web",
         description="Estimation de prix pour les visiteurs", occupation_codes=["D1401"],
         status="technical_candidate", payment_enabled=False),
    dict(sku=APP_SKU, title="Dossier de clôture et passation : liste de contrôle interactive",
         family="Application", description="Liste de contrôles, export local", occupation_codes=["M1402"],
         status="technical_candidate", payment_enabled=False),
] + [
    dict(sku=f"TEST-PY-{i:02}", title=f"Contrôle de stock {i}", family="Python",
         description="Inventaire de produits", occupation_codes=["D1401"],
         status="fixture_tested", payment_enabled=False) for i in range(24)
]
def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()

parts = {}
for item in products:
    prefix = hashlib.sha256(item["sku"].encode()).hexdigest()[0]
    parts.setdefault(prefix, []).append(item)
manifest = {"schema": 2, "split": [], "count": len(products), "shards": {}}
files = {}
for prefix, items in parts.items():
    path = f"public-catalog-parts/{prefix}.json"
    raw = encode({"schema": 1, "products": items})
    files[path] = raw
    manifest["shards"][prefix] = {"file": path, "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw), "count": len(items),
        "codes": sorted({c for p in items for c in p["occupation_codes"]}),
        "families": sorted({p["family"] for p in items})}

server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(ROOT)))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}"
try:
    with sync_playwright() as pw:
        exe = shutil.which("google-chrome") or shutil.which("chromium")
        browser = pw.chromium.launch(executable_path=exe, headless=True, args=["--no-sandbox"])
        for partitioned, width, height in [(False, 1280, 900), (True, 390, 844)]:
            context = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
            def route_request(route):
                url = route.request.url
                if not url.startswith(base + "/") or "/api/" in url:
                    return route.abort()
                if url.endswith("/public-catalog-manifest.json"):
                    return route.fulfill(status=200, content_type="application/json", body=encode(manifest)) if partitioned else route.fulfill(status=404, body="")
                if url.endswith("/public-catalog.json"):
                    return route.fulfill(content_type="application/json", body=encode({"schema":1,"products":products}))
                relative = url.split("/flux/marketplace/", 1)[-1]
                if relative in files:
                    return route.fulfill(content_type="application/json", body=files[relative])
                if url.endswith("/data/public-index.json"):
                    return route.fulfill(content_type="application/json", body=encode({
                        "occupations":{"D1401":"Commerce", "M1402":"Gestion"}, "sites":[], "demos":[], "segments":[]}))
                return route.continue_()
            context.route("**/*",route_request)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(base+"/flux/recherche/?q=devis&tech=Web&state=catalogued")
            expect(page.locator("#live-results h3")).to_have_text("Site configurable d’estimation de prestations")
            expect(page.locator("#live-results")).to_contain_text("achat non ouvert")
            expect(page.locator("#legacy-catalogue")).not_to_be_visible()
            expect(page.locator("#live-results a")).to_have_attribute("href", "/flux/marketplace/produit.html?sku="+WEB_SKU)
            page.locator("#live-results button").click()
            expect(page.locator("#shortlist")).to_contain_text("Site configurable")
            expect(page.locator("#live-results button")).to_have_attribute("aria-pressed","true")
            page.reload()
            expect(page.locator("#live-results button")).to_have_attribute("aria-pressed","true")
            expect(page.locator("#shortlist")).to_contain_text("Site configurable")
            page.locator("#clear-shortlist").click()
            expect(page.locator("#live-results button")).to_have_attribute("aria-pressed","false")
            page.locator("#q").fill("passation")
            page.locator("#tech").select_option("Application")
            page.locator("#filters button[type=submit]").click()
            expect(page.locator("#live-results h3")).to_contain_text("passation")
            page.locator("#state").select_option("available")
            page.locator("#filters button[type=submit]").click()
            expect(page.locator("#live-results")).to_contain_text("Aucun produit publié")
            page.locator("#reset-filters").click()
            expect(page.locator("#live-results article")).to_have_count(12)
            expect(page.locator("#live-next")).to_be_visible()
            page.locator("#live-next").click()
            expect(page.locator("#live-status")).to_contain_text("page 2")
            page.locator("#live-prev").click()
            expect(page.locator("#live-status")).to_contain_text("page 1")
            # Four simultaneous comparison choices maximum.
            for i in range(4):
                page.locator("#live-results button").nth(i).click()
            expect(page.locator("#short-count")).to_have_text("4 / 4 solutions")
            expect(page.locator("#live-results button").nth(4)).to_be_disabled()
            page.locator("#clear-shortlist").click()
            expect(page.locator("#live-results button").nth(4)).to_be_enabled()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            for item in products[:2]:
                page.goto(base+"/flux/marketplace/produit.html?sku="+item["sku"])
                expect(page.locator("#title")).to_have_text(item["title"])
                expect(page.locator("#product-content")).to_be_visible()
                expect(page.locator("#steps li")).to_have_count(3)
                expect(page.locator("#status")).to_contain_text("achat et livraison non ouverts")
                expect(page.locator("#buy")).not_to_be_visible()
                expect(page.locator("#example")).to_be_visible()
                if item["family"]=="Web":
                    page.locator("#example-controls input").fill("3")
                    expect(page.locator("#example-output")).to_contain_text("75,00")
                    page.locator("#example-controls input").fill("-1")
                    expect(page.locator("#example-output")).to_contain_text("Saisissez")
                else:
                    for control in page.locator("#example-controls input").all():
                        control.check()
                    expect(page.locator("#example-output")).to_contain_text("3 / 3")
                expect(page.locator("#similar")).to_have_attribute("href","../recherche/?state=catalogued&tech="+item["family"])
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            page.goto(base+"/flux/marketplace/produit.html?sku=TEST-PY-00")
            expect(page.locator("#product-content")).to_be_visible()
            expect(page.locator("#example")).not_to_be_visible()
            expect(page.locator("#requirements")).to_contain_text("Python")
            page.goto(base+"/flux/marketplace/produit.html?sku=NOT-FOUND")
            expect(page.locator("#status")).to_have_text("Fiche indisponible actuellement.")
            expect(page.locator("#product-content")).not_to_be_visible()
            assert not errors, errors
            print(f"PASS {width}x{height}, {'partitioned' if partitioned else 'legacy'}: discovery, filters, links, comparison, pagination and closed payments")
            context.close()
        browser.close()
finally:
    server.shutdown()
