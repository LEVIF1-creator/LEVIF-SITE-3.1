#!/usr/bin/env python3
"""Read-only public site regression checks. No external calls or payment actions."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CC = ["index-carickat", "a-propos", "animaux", "boutique", "caricatures", "commande", "contact", "expression-corporelle", "galerie", "heros", "originaux", "process", "projet-le-chat", "soutien"]
FLUX = ["flux/index.html", "flux/metiers/index.html", "flux/sites/index.html", "flux/offres/index.html", "flux/recherche/index.html", "flux/produits/index.html", "flux/relation-client/index.html", "flux/machine/index.html", "flux/marketplace/index.html", "flux/marketplace/produit.html", "flux/marketplace/compte.html", "flux/marketplace/commande.html", "flux/titan-catalogue/index.html", "flux/telechargements/index.html", "flux/industrial/index.html"]
YOSSY = ["yossi/outils/index.html", "yossi/sites/index.html", "yossi/relation-client/index.html"]
PAGES = ["index.html", "index-beb.html", "index-yossy.html", "catalogue-flux.html"] + [p+".html" for p in CC] + FLUX + YOSSY
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links=[]; self.images=[]; self.scripts=[]; self.styles=[]; self.lang=None; self.viewport=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="html": self.lang=a.get("lang")
        if tag=="meta" and a.get("name")=="viewport": self.viewport=True
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="img": self.images.append(a)
        if tag=="script" and a.get("src"): self.scripts.append(a["src"])
        if tag=="link" and a.get("rel")=="stylesheet": self.styles.append(a.get("href",""))
def read(path):
    p=Page(); p.feed((ROOT/path).read_text(encoding="utf-8")); return p
def local(path, href):
    u=urlsplit(href)
    if u.scheme or u.netloc or not u.path: return None
    target=ROOT/u.path.lstrip("/") if u.path.startswith("/") else ROOT/Path(path).parent/u.path
    if u.path.endswith("/") or target.is_dir(): target=target/"index.html"
    return target
missing=set()
for path in PAGES:
    p=read(path)
    assert p.lang and p.lang.startswith("fr"), path
    assert p.viewport, path
    assert all("alt" in i for i in p.images), path
    if path in FLUX or path=="catalogue-flux.html":
        assert not any(any(t in h.lower() for t in ("index-carickat", "index-beb", "index-yoss", "/yossi/", "/yossy/")) for h in p.links), path
        assert any("site-transition.js" in s for s in p.scripts), path
    if path in YOSSY:
        assert not any(any(t in h.lower() for t in ("/flux/", "catalogue-flux", "index-carickat")) for h in p.links), path
    for i in p.images:
        if not i.get("src"): continue
        target=local(path,i["src"])
        if target and not target.exists(): missing.add(str(target.resolve().relative_to(ROOT)))
    for h in p.scripts+p.styles:
        target=local(path,h)
        if target and not target.exists(): print("WARN missing resource:",path,h)
    print("OK",path)
for f in ["site-transition.js","flux/visitor-guide.js","carickat-sidebar.js","app.js"]:
    subprocess.run(["node","--check",str(ROOT/f)],check=True)
portal=(ROOT/"index.html").read_text()
assert "<header>LEVIF</header>" in portal
assert "index-carickat.html" in portal and "index-yossy.html" in portal
assert 'class="site-logo" aria-current="page">CariCkat</a>' in (ROOT/"index-carickat.html").read_text()
urls=[e.text for e in ET.parse(ROOT/"sitemap.xml").iter() if e.tag.endswith("}loc")]
assert len(urls)==len(set(urls))
assert "https://levif-art.fr/index-yossy.html" in urls
assert "https://levif-art.fr/flux/metiers/" in urls
for url in urls:
    target=local("index.html",urlsplit(url).path)
    assert target and target.exists(), url
print("Missing artwork files (reported, never substituted):", sorted(missing))
print(f"PASS {len(PAGES)} public pages, {len(urls)} sitemap URLs, 4 JavaScript syntax checks")

# Artwork source integrity: compare the stored Git blob IDs to the manifest.
import hashlib
import json
manifest=json.loads((ROOT/"images/carickat-mashup/manifest.json").read_text())
for name,expected in manifest["git_blob_sha"].items():
    raw=(ROOT/"images/carickat-mashup"/(name+".webp")).read_bytes()
    actual=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    assert actual==expected, name
subprocess.run(["node","--check",str(ROOT/"carickat-original-viewer.js")],check=True)
print("PASS 9 CariCkat artwork and motif blobs unchanged; original viewer syntax")
