#!/usr/bin/env python3
"""Read-only inventory of every tracked HTML file. Heuristics are not Google approval criteria."""
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import hashlib, json, posixpath, re, subprocess, xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
files = set(subprocess.check_output(["git","ls-files","-z"], cwd=ROOT).decode().split("\0"))
pages = sorted(p for p in files if p.lower().endswith((".html",".htm")))
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.words=[]; self.skip=0; self.links=[]; self.images=[]; self.title=[]; self.in_title=False
        self.noindex=False; self.canonical=None; self.description=False; self.ads=False; self.h1=0; self.lang=None; self.redirect=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag in ("script","style","template"): self.skip+=1
        if tag=="title": self.in_title=True
        if tag=="html": self.lang=a.get("lang")
        if tag=="h1": self.h1+=1
        if tag=="meta":
            if a.get("name","").lower() in ("robots","googlebot") and "noindex" in a.get("content","").lower(): self.noindex=True
            if a.get("name","").lower()=="description" and a.get("content","").strip(): self.description=True
            if a.get("http-equiv","").lower()=="refresh": self.redirect=True
        if tag=="link" and "canonical" in a.get("rel","").lower(): self.canonical=a.get("href")
        if tag=="a" and a.get("href"): self.links.append(a["href"])
        if tag=="img" and a.get("src"): self.images.append(a["src"])
        if tag=="script" and "pagead2.googlesyndication.com/pagead/js/adsbygoogle.js" in a.get("src","") and a.get("type","") in ("","text/javascript","application/javascript","module"): self.ads=True
    def handle_endtag(self, tag):
        if tag in ("script","style","template"): self.skip=max(0,self.skip-1)
        if tag=="title": self.in_title=False
    def handle_data(self,data):
        if self.in_title: self.title.append(data)
        if not self.skip: self.words.append(data)
def target(page,href):
    try: u=urlsplit(href)
    except ValueError: return None
    if u.scheme and u.scheme not in ("http","https"): return None
    if u.netloc and u.netloc.lower() not in ("levif-art.fr","www.levif-art.fr"): return None
    if not u.path: return None
    raw=unquote(u.path)
    path=posixpath.normpath(raw.lstrip("/") if raw.startswith("/") else posixpath.join(posixpath.dirname(page),raw))
    if path==".": path="index.html"
    if path in files: return path
    if path+"/index.html" in files: return path+"/index.html"
    if path+".html" in files: return path+".html"
    if path.startswith("api/"): return None
    return path
def bucket(path):
    if path.startswith("flux/titan-catalogue/"): return "titan-catalogue"
    if path.startswith("flux/metiers/fiches/"): return "metiers-fiches"
    if path.startswith("flux/web-library/"): return "web-library"
    if path.startswith("flux/"): return "flux-other"
    if path.startswith(("yossi/","yossy/")): return "yossy"
    if path.startswith("guides/"): return "guides"
    if "/" not in path: return "root"
    return path.split("/")[0]
sitemap=ET.parse(ROOT/"sitemap.xml")
urls=[e.text for e in sitemap.iter() if e.tag.endswith("}loc")]
sitemap_paths={target("index.html",u) for u in urls}
header_rules=json.loads((ROOT/"vercel.json").read_text()).get("headers",[])
header_prefixes=[r["source"].removeprefix("/").removesuffix(":path*") for r in header_rules if r["source"].endswith(":path*") and any(h["key"].lower()=="x-robots-tag" and "noindex" in h["value"] for h in r["headers"])]
counts=defaultdict(Counter); issues=defaultdict(list); issue_counts=Counter(); hashes=defaultdict(list); titles=defaultdict(list); summary={}
def issue(kind,detail):
    issue_counts[kind]+=1
    if len(issues[kind])<100: issues[kind].append(detail)
for path in pages:
    p=Page()
    try: p.feed((ROOT/path).read_text(encoding="utf-8",errors="replace"))
    except Exception as e:
        issue("parse_error",[path,str(e)]);continue
    body=" ".join(" ".join(p.words).split())
    n=len(re.findall(r"\b[\wÀ-ÿ]+\b",body))
    title=" ".join(" ".join(p.title).split())
    group=counts[bucket(path)];group["html"]+=1
    header_noindex=any(path.startswith(prefix) for prefix in header_prefixes)
    if header_noindex: group["configured_header_noindex"]+=1
    p.noindex=p.noindex or header_noindex
    if p.noindex: group["noindex"]+=1
    if p.ads: group["adsense"]+=1
    if n<120: group["short_text_heuristic"]+=1
    pending=bool(re.search(r"qualification_pending|collision_review|Fiche interne — qualification commerciale",body,re.I))
    if pending: group["qualification_marker"]+=1
    if p.ads and (n<120 or p.noindex or pending or p.redirect): issue("adsense_review",[path,n,p.noindex,pending,p.redirect])
    if pending and not p.noindex: issue("qualification_indexable",path)
    if not p.noindex and not p.redirect:
        if n<120: issue("short_indexable",[path,n])
        if not title: issue("missing_title",path)
        if not p.description: group["missing_description"]+=1
        if not p.canonical: group["missing_canonical"]+=1
        if title: titles[title.casefold()].append(path)
        if body: hashes[hashlib.sha256(body.casefold().encode()).hexdigest()].append(path)
    if path in sitemap_paths:
        summary[path]={"words_heuristic":n,"noindex":p.noindex,"canonical":p.canonical,"adsense":p.ads,"h1":p.h1,"links":len(p.links)}
        if p.noindex or p.redirect: issue("sitemap_noindex_or_redirect",path)
    for kind,values in (("broken_local_link",p.links),("missing_local_image",p.images)):
        for href in set(values):
            t=target(path,href)
            if t and t not in files: issue(kind,[path,href,t])
for kind,groups in (("duplicate_visible_text",hashes),("duplicate_title",titles)):
    for key,paths in groups.items():
        if len(paths)>1: issue(kind,{"count":len(paths),"paths":paths[:15]})
for path in sitemap_paths:
    if path not in summary: issue("sitemap_missing",path)
report={"tracked_html":len(pages),"scope":"All tracked HTML, including internal archives and generated files; not a crawl or Google index. Configured X-Robots-Tag is counted as noindex and verified separately on deployment. Word counts include navigation and are diagnostic only.","groups":{k:dict(v) for k,v in sorted(counts.items())},"issue_counts":dict(issue_counts),"issue_samples":dict(issues),"sitemap":summary}
(ROOT/"editorial-audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({"tracked_html":len(pages),"groups":report["groups"],"issue_counts":report["issue_counts"],"remaining_short_indexable":issues["short_indexable"],"adsense_review":issues["adsense_review"]},ensure_ascii=False,indent=2))
# Hard checks for this release only; legacy findings are reported, not silently deleted.
for slug,home in (("carickat","index-carickat.html"),("flux","flux/index.html"),("yossy","index-yossy.html"),("beb","index-beb.html")):
    path="guides/"+slug+".html"
    assert path in summary and not summary[path]["noindex"] and summary[path]["words_heuristic"]>=220, path
    assert "/"+path in (ROOT/home).read_text(), home
    assert summary[path]["canonical"]=="https://levif-art.fr/"+path, path
    for kind in ("broken_local_link","missing_local_image"):
        # Independently validate all links/images in each new guide, not just report samples.
        p=Page();p.feed((ROOT/path).read_text())
        for href in (p.links if kind=="broken_local_link" else p.images):
            t=target(path,href)
            assert not t or t in files,(path,href)
assert "decouvrir.html" in summary and "/decouvrir.html" in (ROOT/"index.html").read_text()
assert len(urls)==len(set(urls))
assert "google.com, pub-7615927970609037, DIRECT, f08c47fec0942fa0" in (ROOT/"ads.txt").read_text()
print("PASS editorial guides, sitemap, navigation, local assets and preserved ads.txt")

# Technical route classification is deliberate; preserve availability and exclude generic shells.
for path in ["flux/marketplace/commande.html","flux/marketplace/produit.html","flux/marketplace/web-9000.html","flux/recherche/cockpit.html","flux/titan-next/index.html"]:
    p=Page();p.feed((ROOT/path).read_text())
    assert p.noindex and not p.ads and path not in sitemap_paths, path
for slug in ["bio-liens","kit-media","lancement-serie","portfolio-video"]:
    path="yossi/sites/"+slug+"/index.html"
    raw=(ROOT/path).read_text()
    p=Page();p.feed(raw)
    assert 'id="mode-emploi"' in raw and p.canonical=="https://levif-art.fr/yossi/sites/"+slug+"/", path
    assert p.description and not p.noindex, path
assert 'id="levif-orientation"' in (ROOT/"index.html").read_text()
assert 'id="lecture-inventaire"' in (ROOT/"flux/industrial/index.html").read_text()
print("PASS orientation, four YOSSY practical demo guides and technical route isolation")
