from pathlib import Path
import html
def build(root):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    designs={
    'atelier-vitrail':('Atelier de restauration de vitraux','body{background:#211c2c;color:#f7e8c9;font:20px Georgia;margin:0}header{padding:12vh 8vw;background:linear-gradient(125deg,#50375e,#211c2c)}main{padding:6vw}button{padding:12px;background:#d8b46b;color:#211c2c}', '<h2>Estimation de surface</h2><label>Largeur (cm) <input id="w" type="number" min="0" value="100"></label><label>Hauteur (cm) <input id="h" type="number" min="0" value="100"></label><button id="calc">Calculer</button><output id="result"></output><script>calc.onclick=()=>result.textContent=(Math.max(0,+w.value)*Math.max(0,+h.value)/10000).toFixed(2)+" m²"</script>'),
    'science-inventory':('Inventaire de matériel scientifique','body{background:#edf4f7;color:#12354a;font:17px system-ui;margin:0}header{padding:32px;background:#12354a;color:white}main{padding:24px}table{width:100%;border-collapse:collapse}td,th{padding:12px;border-bottom:1px solid #abc}', '<h2>Disponibilité du parc</h2><label>Équipement <input id="q"></label><table><thead><tr><th>Matériel</th><th>Stock</th></tr></thead><tbody><tr><td>Microscope</td><td>4</td></tr><tr><td>Balance</td><td>2</td></tr></tbody></table><script>q.oninput=()=>document.querySelectorAll("tbody tr").forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q.value.toLowerCase()))</script>'),
    'circular-textile':('Collecte textile circulaire','body{background:#f5f0df;color:#244a37;font:18px system-ui;margin:0}header{padding:8vw;background:#c9dcab;border-radius:0 0 48px 0}main{padding:6vw}fieldset{border:2px solid #244a37;border-radius:20px}button{background:#244a37;color:white;padding:12px}', '<h2>Préparer une collecte</h2><fieldset><legend>Quantités indicatives</legend><label>Coton (kg) <input id="cotton" type="number" min="0" value="0"></label><label>Laine (kg) <input id="wool" type="number" min="0" value="0"></label><button id="calc">Total</button><output id="result"></output></fieldset><script>calc.onclick=()=>result.textContent=(Math.max(0,+cotton.value)+Math.max(0,+wool.value))+" kg"</script>')}
    for key,(title,css,body) in designs.items():
        p=root/key;p.mkdir(exist_ok=True)
        (p/'index.html').write_text('<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><style>'+css+'label{display:block;margin:12px 0}input{max-width:100%;font:inherit}</style><header><h1>'+html.escape(title)+'</h1><p>Démonstration autonome</p></header><main>'+body+'</main></html>',encoding='utf-8')
        (p/'README.md').write_text('Ouvrir index.html. Prototype local, données fictives, aucune transmission.',encoding='utf-8')
if __name__=='__main__':
    import sys
    build(sys.argv[1])
