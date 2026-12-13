from pathlib import Path
import json,html,sys
R=Path(__file__).parent
src=Path(sys.argv[1]) if len(sys.argv)>1 else R.parent/'FLUX-Web-V3.3'
profiles=json.loads((R/'profiles.json').read_text());js=(R/'app.js').read_text()
for i,p in enumerate(profiles,1):
 for tier in ['essentiel','signature','prestige']:
  rel=Path('demos')/f'{i:02}'/tier/'index.html';dst=R/rel;dst.parent.mkdir(parents=True,exist_ok=True)
  extra='<p id="agenda"></p>' if tier!='essentiel' else ''
  if tier=='prestige':extra+='<button type="button" id="export-work">Exporter le registre</button>'
  block=f'''<section class="module" id="workspace" data-profile="{html.escape(json.dumps(p),quote=True)}" data-tier="{tier}" data-id="{i}-{tier}"><h2>{p[0]}</h2><p id="metrics"></p><form><label>Dossier<input name="label" required></label><label>{p[1]} ({p[2]})<input name="qty" type="number" min="1" step="any" required></label><label>Date {p[3]}<input name="date" type="date" required></label><button>Ajouter</button></form><p id="storage" role="status"></p><div style="overflow:auto"><table><thead><tr><th>Dossier</th><th>Quantité</th><th>Date</th><th>État</th><th>Actions</th></tr></thead><tbody></tbody></table></div>{extra}</section>'''
  dst.write_text((src/rel).read_text().replace('</main>',block+'</main>',1)+'<script>'+js+'</script>')
