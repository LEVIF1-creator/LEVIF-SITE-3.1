import json,pathlib,re,unittest
from html.parser import HTMLParser
ROOT=pathlib.Path(__file__).resolve().parents[2]
class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.links=[];self.ids=[];self.counts=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="a" and "href" in a:self.links.append(a["href"])
        if "id" in a:self.ids.append(a["id"])
        if "data-count" in a:self.counts.append(a["data-count"])
def parse(path):
    p=Links();p.feed(path.read_text(encoding="utf8"));return p
class Programme(unittest.TestCase):
    def test_links_and_no_commerce(self):
        path=ROOT/"flux/programme/index.html";p=parse(path)
        self.assertEqual(len(p.ids),len(set(p.ids)))
        self.assertEqual(len(p.counts),len(set(p.counts)))
        self.assertEqual(len(p.counts),9)
        self.assertNotIn('qualification',p.counts)
        self.assertNotIn('collision',p.counts)
        for href in p.links:
            target,_,fragment=href.partition("#")
            if not target:
                self.assertIn(fragment,p.ids);continue
            self.assertTrue(target.startswith("/flux/"),href)
            f=ROOT/target.lstrip("/")
            if f.is_dir():f=f/"index.html"
            self.assertTrue(f.is_file(),href)
            if fragment:self.assertIn(fragment,parse(f).ids,href)
        self.assertNotIn("buy.stripe.com",path.read_text(encoding="utf8"))
        self.assertRegex((ROOT/"assets/checkout-opening.js").read_text(),r"flux:\s*false")
    def test_public_demo_projection_and_private_report_routes(self):
        internal=json.loads((ROOT/'flux/industrial/inventory-current.json').read_text(encoding='utf8'))
        public=json.loads((ROOT/'flux/industrial/public-demos-index.json').read_text(encoding='utf8'))
        self.assertEqual(public,{'demos':[{'path':row['path']} for row in internal['demos']]})
        config=json.loads((ROOT/'vercel.json').read_text(encoding='utf8'))
        redirects={row['source']:row for row in config['redirects']}
        hidden=['/'+x for x in internal['localAuditReports']]+['/flux/industrial/inventory-current.json','/flux/marketplace/stripe-reconciliation-2026-12-17.json']
        for path in hidden:
            self.assertIn(path,redirects)
            self.assertFalse(redirects[path]['permanent'])
        self.assertIn('/flux/factory/:path*',redirects)
    def test_entry_points(self):
        self.assertIn('href="/flux/programme/"',(ROOT/"flux/visitor-guide.js").read_text(encoding="utf8"))
        self.assertIn('"/flux/programme/"',(ROOT/"site-transition.js").read_text(encoding="utf8"))
        for folder in ("","metiers","sites","offres","machine","marketplace","produits","titan-next","recherche"):
            p=ROOT/"flux"/folder/"index.html"
            self.assertTrue(any(x.startswith("/flux/programme/") for x in parse(p).links),str(p))
if __name__=="__main__":unittest.main()
