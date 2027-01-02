"""Independent exact-source theorem: count known binary events / count known records.
No title-based product variants and no model/business authority. This proof uses
separate source tokens, AST pattern and role obligations, not the synthesizer.
"""
import hashlib,json,re,unicodedata
VERSION='formal-source-typed-ratio-v1'
def tokens(s):
 if not isinstance(s,str) or not 1<=len(s)<=500:raise ValueError('bad source tokens')
 return re.findall(r'[a-zà-ÿ]+',unicodedata.normalize('NFC',s.casefold()))
def prove(raw,context):
 if not isinstance(context,dict) or set(context)!={'occupation','title','benefit','role_mapping'}:raise ValueError('proof context')
 job=context['occupation'];title=tokens(context['title']);benefit=tokens(context['benefit'])
 if job=='D1502' and title==['bilan','rayons','vides'] and benefit==['après','campagne','de','relevés','datés','compte','observations','par','créneau','et','proportion','de','vides']:
  group,event='créneau de relevé daté','rayon déclaré vide'
 elif job=='D1414' and title==['taux','de','revues','clôturées','par','zone'] and benefit==['calculer','le','taux','de','clôture','des','dossiers','de','revue','par','zone']:
  group,event='zone de revue','dossier de revue déclaré clôturé'
 elif job=='I1325' and title==['proportion','de','dossiers','classés','par','portefeuille'] and benefit==['calculer','le','taux','de','statuts','administratifs','déclarés','classés','sans','valider','le','contenu']:
  group,event='portefeuille administratif déclaré','dossier déclaré classé'
 else:
  # Independent token proof, no job identifiers or call to admission parser.
  # Preserve earlier certificates above, then prove a full literal grammatical
  # clause and a mutually consistent aggregation group and classification event.
  if len(title)<6 or title[:3]!=['proportion','de','dossiers'] or title.count('classés')!=1:raise ValueError('unknown classified measure')
  at=title.index('classés');qualifier=title[3:at];group_words=title[at+2:]
  if not 1<=len(group_words)<=5 or title[at+1:at+2]!=['par'] or qualifier and (qualifier[0]!='de' or not 2<=len(qualifier)<=6):raise ValueError('unknown group or dossier role')
  if benefit[:7] not in (['calculer','la','part','des','statuts','déclarés','classés'],['calcule','la','part','des','statuts','déclarés','classés']):raise ValueError('unknown benefit literal')
  tails=([],['sans','agir','sur','un','dossier'],['sans','agir','sur','les','dossiers'],['sans','modifier','ni','valider','un','dossier'],['sans','créer','ni','modifier','de','statut'],['aucun','contrôle','de','contenu','ni','modification','de','statut'],['aucun','suivi','individuel','ni','modification'],['sans','interagir','avec','des','équipements'])
  if benefit[7:] not in tails:raise ValueError('ambiguous condition')
  group='groupe déclaré : '+' '.join(group_words);event='dossier'+(' '+' '.join(qualifier) if qualifier else '')+' déclaré classé'
  if max(len(group),len(event))>80:raise ValueError('unbounded role')
 expected_mapping={'input_roles':[event],'result_role':'proportion exacte des statuts déclarés connus','group_role':group,'unit_role':'unité identique déclarée','trace_role':'statut explicitement observé'}
 x=json.loads(raw);p=x.get('program',{})
 if set(x)!={'kind','program'} or x['kind']!='typed_ratio' or set(p)!={'schema','algebra','domains'} or p['schema']!=1 or p['domains']!={'a':'binary_declared'}:raise ValueError('typed proof schema')
 a=p['algebra'];expected={'schema':2,'fields':['a'],'policy':'observed','numerator':['agg','sum',['field','a']],'denominator':['agg','sum',['const',1]]}
 if a!=expected or context['role_mapping']!=expected_mapping:raise ValueError('wrong measure or roles')
 return {'version':VERSION,'source_row_sha256':hashlib.sha256(json.dumps([job,context['title'],context['benefit']],ensure_ascii=False).encode()).hexdigest(),'contract_sha256':hashlib.sha256(raw.encode()).hexdigest(),'roles_sha256':hashlib.sha256(json.dumps(expected_mapping,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest(),'theorem':'sum binary 0/1 known / count known rows, exact reduced fraction; no observations -> unknown; duplicate identity rejected; unknown count separate; exact declared group and unit','commercial_approval':False}
def record(db,need,digest,raw,context):
 cert=prove(raw,context);body=json.dumps(cert,sort_keys=True,separators=(',',':'),ensure_ascii=False);checksum=hashlib.sha256(body.encode()).hexdigest()
 db.execute('CREATE TABLE IF NOT EXISTS ecc_typed_ratio_reviews(need_id TEXT NOT NULL,proposal_sha256 TEXT NOT NULL,version TEXT NOT NULL,proof_sha256 TEXT NOT NULL,certificate TEXT NOT NULL,PRIMARY KEY(need_id,proposal_sha256))')
 db.execute('INSERT OR IGNORE INTO ecc_typed_ratio_reviews VALUES(?,?,?,?,?)',(need,digest,VERSION,checksum,body))
 if not verified(db,need,digest,raw,context):raise ValueError('typed ratio certificate mismatch')
 return cert
def verified(db,need,digest,raw,context):
 if not db.execute("SELECT 1 FROM sqlite_master WHERE name='ecc_typed_ratio_reviews'").fetchone():return False
 row=db.execute('SELECT version,proof_sha256,certificate FROM ecc_typed_ratio_reviews WHERE need_id=? AND proposal_sha256=?',(need,digest)).fetchone()
 if row is None:return False
 try:
  cert=prove(raw,context);body=json.dumps(cert,sort_keys=True,separators=(',',':'),ensure_ascii=False)
  return row==(VERSION,hashlib.sha256(body.encode()).hexdigest(),body)
 except (ValueError,TypeError,KeyError):return False
