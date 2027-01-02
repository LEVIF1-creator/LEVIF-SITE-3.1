"""Create a deterministic, attributed snapshot of the actual public ROME 4.0 edition 63."""
import collections,hashlib,json,pathlib,re,zipfile
ROOT=pathlib.Path(__file__).resolve().parent
ARCHIVE=ROOT/'rome-open-data.zip';expected='bc6e114ee411cd80d158aec9de2b31897cb752a1c4d71ca0aa8e75c54ee7eb9e'
assert hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()==expected
with zipfile.ZipFile(ARCHIVE) as z:
 assert z.testzip() is None
 files={x.filename:x for x in z.infolist()};assert sum(x.file_size for x in files.values())<50_000_000
 v=z.read('version.txt').decode('utf8');assert 'Numero de version : 63' in v and '10/12/2026' in v
 fiche_raw=z.read('unix_fiche_emploi_metier_v463.json');ref_raw=z.read('unix_referentiel_competence_v463.json');fiches=json.loads(fiche_raw.decode('cp1252'));ref=json.loads(ref_raw.decode('cp1252'))['item_referentiel_competence']
# Preserve official text; normalize whitespace only, never infer a requirement.
def clean(x):
 if not isinstance(x,str):raise ValueError('bad source text')
 return ' '.join(x.split())
refs={x['code_ogr']:x for x in ref};assert len(refs)==len(ref)
occupations={};skills={};links=[];seen=set()
for f in fiches:
 occ=f['rome']['code_rome'];assert re.fullmatch('[A-Z][0-9]{4}',occ) and occ not in occupations
 occupations[occ]={'name':clean(f['rome']['intitule']),'definition':clean(f['definition'])}
 for g in f['competences']['savoir_faire']['enjeux']:
  group=clean(g['libelle'])
  for item in g['items']:
   k=item['code_ogr'];r=refs[k];label=clean(item['libelle']);assert label==clean(r['libelle']);assert (occ,k) not in seen;seen.add((occ,k))
   skills[str(k)]={'label':label,'definition':clean(r.get('definition_comp') or ''),'digital':r.get('transition_num')=='O'}
   links.append([occ,k,group,item.get('coeur_metier')=='Principale'])
assert len(occupations)==1923 and len(links)==60517 and len(skills)==18538
snapshot={'schema':1,'provenance':{'publisher':'France Travail','dataset':'ROME 4.0','edition':63,'published':'2026-12-10','license':'Licence Ouverte','source_url':'https://api.francetravail.fr/api-nomenclatureemploi/v1/open-data/json','catalogue_url':'https://www.data.gouv.fr/datasets/repertoire-operationnel-des-metiers-et-des-emplois-rome','archive_sha256':expected,'fiche_sha256':hashlib.sha256(fiche_raw).hexdigest(),'competence_sha256':hashlib.sha256(ref_raw).hexdigest(),'normalization':'Decode CP1252, normalize whitespace; no generated requirements.'},'occupations':occupations,'skills':skills,'links':sorted(links)}
p=ROOT/'rome63-activities.json';p.write_text(json.dumps(snapshot,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n',encoding='utf-8');print('snapshot',p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest());print('occupation',len(occupations),'skills',len(skills),'links',len(links));print('max lengths',max(len(x['name']) for x in occupations.values()),max(len(x['definition']) for x in occupations.values()),max(len(x['label']) for x in skills.values()),max(len(x['definition']) for x in skills.values()))
