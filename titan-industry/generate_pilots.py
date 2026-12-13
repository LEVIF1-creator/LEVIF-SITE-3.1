import csv, json, html, re
from pathlib import Path
from bootstrap import bootstrap, review, ROOT

def generate(output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    e=bootstrap(output/'registry.sqlite')
    candidates=json.loads((ROOT/'candidates-001.json').read_text())
    report=[review(e,'job',x) for x in candidates['jobs']]+[review(e,'web',x['label']) for x in candidates['web']]
    (output/'review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    e.db.close()
    # Prototype only: no release until source review and functional qualification.
    p=output/'battery-diagnostics'
    p.mkdir(exist_ok=True)
    (p/'main.py').write_text("""import csv, json, argparse
def analyze(path):
    with open(path, newline='', encoding='utf-8') as f:
        rows=list(csv.DictReader(f))
    result=[]
    for row in rows:
        try:
            measured=float(row['measured_capacity_ah'])
            rated=float(row['rated_capacity_ah'])
            if rated<=0 or measured<0: raise ValueError('invalid capacity')
            result.append({'asset':row['asset'],'capacity_ratio':round(measured/rated,4)})
        except (ValueError, KeyError) as exc:
            result.append({'asset':row.get('asset',''),'error':str(exc)})
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('csv')
    a=p.parse_args()
    print(json.dumps(analyze(a.csv),indent=2))
""")
    (p/'sample.csv').write_text('asset,measured_capacity_ah,rated_capacity_ah\nB01,80,100\nB02,10,0\n')
    (p/'README.md').write_text('# Battery capacity report prototype\nRun python main.py sample.csv. Ratio is informational, not a safety diagnosis. No external dependencies.\n')
    w=output/'materials-catalogue'
    w.mkdir(exist_ok=True)
    items=[('Bois de réemploi','Bois',12),('Briques récupérées','Maçonnerie',80),('Portes déposées','Menuiserie',4)]
    cards=''.join(f'<article data-kind="{html.escape(k)}"><h2>{html.escape(n)}</h2><p>Quantité indicative : {q}</p></article>' for n,k,q in items)
    (w/'index.html').write_text('<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Matériaux de réemploi</title><style>body{font:18px system-ui;max-width:960px;margin:auto;padding:24px;background:#f4f3ec;color:#243b30}article{padding:20px;margin:12px 0;background:white;border-radius:12px}select{font:inherit}</style><h1>Catalogue de matériaux de réemploi</h1><p>Démonstration — stocks fictifs</p><label>Catégorie <select id="filter"><option value="">Toutes</option><option>Bois</option><option>Maçonnerie</option><option>Menuiserie</option></select></label><main>'+cards+'</main><script>document.querySelector("#filter").addEventListener("change",e=>document.querySelectorAll("article").forEach(a=>a.hidden=!!e.target.value&&a.dataset.kind!==e.target.value))</script></html>')
    (w/'README.md').write_text('# Catalogue statique de démonstration\nOuvrir index.html dans un navigateur. Filtre local, sans serveur ni réservation réelle.\n')
    return report
if __name__=='__main__':
    import sys
    print(json.dumps(generate(sys.argv[1]),ensure_ascii=False))
