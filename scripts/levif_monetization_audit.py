#!/usr/bin/env python3
"""Read-only inventory of LEVIF's public monetization wiring. No ad requests."""
import json
import re
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, parse_qs

ROOT = Path(__file__).resolve().parents[1]
BRANDS = ("carickat", "flux", "yossy", "beb")
PUBLISHER = "ca-pub-7615927970609037"
class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.slots = []
        self.loaders = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "data-levif-trust" in a:
            self.slots.append((a["data-levif-trust"], a.get("data-levif-context"), "hidden" in a))
        if tag == "script" and a.get("src"):
            u = urlsplit(a["src"])
            if u.hostname == "pagead2.googlesyndication.com" and u.path == "/pagead/js/adsbygoogle.js":
                self.loaders.append((parse_qs(u.query).get("client", [""])[0], a.get("type", "")))
cfg = json.loads((ROOT / "credibilite/config.js").read_text().split("window.LEVIF_TRUST_CONFIG = ",1)[1].strip().rstrip(";"))
assert set(cfg["universes"]) == set(BRANDS)
summary = {b: {"pages": [], "adsense_pages": [], "contexts": {}, "google_configured": False, "approved_records": {}, "contextual_enabled": False} for b in BRANDS}
for b, data in cfg["universes"].items():
    s = summary[b]
    s["google_configured"] = bool(data.get("google") and data["google"].get("approved"))
    s["contextual_enabled"] = bool(cfg.get("publicationEnabled") and cfg.get("advertisingEnabled") and data.get("enabled") and data.get("advertising", {}).get("enabled"))
    for k in ("testimonials","partners","certifications","references","press","advertising"):
        records = data.get(k, []) if k != "advertising" else data.get(k, {}).get("placements", [])
        s["approved_records"][k] = sum(r.get("approved") is True and r.get("brand") == b for r in records)
# Explicit public surface only; never traverse industrial catalogues or private archives.
paths = sorted(set(ROOT.glob("*.html")) | set(ROOT.glob("flux/*/index.html")) | {ROOT/"flux/index.html"} | set(ROOT.glob("yossi/*/index.html")))
unassigned = []
for p in paths:
    if not p.is_file(): continue
    page = Page()
    page.feed(p.read_text(encoding="utf-8"))
    rel = p.relative_to(ROOT).as_posix()
    if rel == "index.html":
        assert not page.slots and not page.loaders, "Portal must remain free of advertising"
    if not page.slots:
        if page.loaders: unassigned.append(rel)
        continue
    assert len(page.slots) == 1, rel
    b, context, hidden = page.slots[0]
    assert b in BRANDS and hidden and context, rel
    s = summary[b]
    s["pages"].append(rel)
    s["contexts"][context] = s["contexts"].get(context, 0) + 1
    assert len(page.loaders) <= 1, rel
    if page.loaders:
        assert page.loaders[0][0] == PUBLISHER and page.loaders[0][1] in ("","text/javascript","application/javascript","module"), rel
        s["adsense_pages"].append(rel)
assert all(s["pages"] and s["adsense_pages"] for s in summary.values())
assert "google.com, pub-7615927970609037, DIRECT, f08c47fec0942fa0" in (ROOT/"ads.txt").read_text()
print(json.dumps({"universes":summary,"unassigned_adsense_pages":unassigned,"publisher":PUBLISHER,"scope":"static wiring only; no impressions, revenue, account approval or CMP verification"},ensure_ascii=False,indent=2))
