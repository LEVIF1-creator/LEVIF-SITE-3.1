import ast,json,html,re
from pathlib import Path
ROOT=Path(__file__).parent
def literal(p,key):
    for n in ast.parse(p.read_text()).body:
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==key for t in n.targets):
            return ast.literal_eval(n.value)
    raise ValueError(str(p))
def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    q=json.loads((ROOT/'production-queue.json').read_text())
    quarantine=json.loads((ROOT/'functional-quarantine.json').read_text())
    blocked={x['duplicate'] for x in quarantine['exact_body_collisions']}
    rows=[];issues=[]
    for lot in q['lots']:
        for lane,meta in lot['lanes'].items():
            if not meta.get('artifact'):continue
            id=lot['id']
            try:
                if lane=='python':
                    items=[(x[0],x[0].replace('_',' ')) for x in literal(ROOT/f'automations{id}.py','SPECS')]
                elif lane=='web':
                    items=[(x[0]+'-'+k,x[1]+' — '+k) for x in literal(ROOT/f'sites{id}.py','SECTORS') for k in ('catalogue','planning','estimation')]
                else:continue
                if len(items)!=meta['count']:raise ValueError('count mismatch')
            except Exception as e:
                issues.append({'lot':id,'lane':lane,'reason':str(e)});continue
            for slug,title in items:
                if not re.fullmatch(r'[A-Za-z0-9_-]+',slug):raise ValueError(slug)
                key=f'titan-{lane}-{id}-{slug}'
                row={'id':key,'title':title,'lane':lane,'lot':id,'archive_name':slug+'.zip','artifact_id':meta['artifact'],'run':meta.get('run',lot.get('run')),'status':'collision_review' if slug in blocked else 'qualification_pending','published':False,'price':None,'download':None}
                rows.append(row)
                (out/(key+'.html')).write_text('<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="robots" content="noindex"><title>'+html.escape(title)+'</title><h1>'+html.escape(title)+'</h1><p>Fiche interne — qualification commerciale et archivage permanent requis.</p><p>'+html.escape(key)+'</p><p>'+html.escape(row['status'])+'</p></html>',encoding='utf-8')
    assert len({r['id'] for r in rows})==len(rows)
    (out/'catalogue.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    (out/'report.json').write_text(json.dumps({'draft_cards':len(rows),'published':0,'issues':issues,'collision_review':sum(r['status']=='collision_review' for r in rows)},indent=2))
    print((out/'report.json').read_text())
if __name__=='__main__':build(ROOT/'catalogue-staging')
