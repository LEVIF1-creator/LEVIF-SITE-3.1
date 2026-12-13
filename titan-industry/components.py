import math, html, json

def capacity_ratio(measured,rated):
    measured,rated=float(measured),float(rated)
    if not all(map(math.isfinite,(measured,rated))) or measured<0 or rated<=0:
        raise ValueError('invalid capacity')
    return round(measured/rated,4)

def process_rows(rows):
    results=[]
    for row in rows:
        try: results.append({'asset':row['asset'],'ratio':capacity_ratio(row['measured'],row['rated'])})
        except (ValueError,TypeError,KeyError) as e: results.append({'asset':row.get('asset'),'error':str(e)})
    return results

def catalogue_cards(items):
    return ''.join('<article data-kind="'+html.escape(str(x['category']),quote=True)+'"><h2>'+html.escape(str(x['name']))+'</h2><p>'+html.escape(str(x['description']))+'</p></article>' for x in items)

def make_draft():
    # Offline draft; module identifiers and mapping must be verified in Make.
    return {'name':'TITAN variable capacity report','flow':[
      {'id':1,'module':'gateway:CustomWebHook','version':1,'parameters':{},'mapper':{},'metadata':{'designer':{'x':0,'y':0}}},
      {'id':2,'module':'util:SetVariable2','version':1,'parameters':{},'filter':{'name':'Positive rated capacity','conditions':[[{'a':'{{1.rated}}','b':'0','o':'number:greater'},{'a':'{{1.measured}}','b':'0','o':'number:greaterorequal'}]]},'mapper':{'name':'capacity_ratio','scope':'roundtrip','value':'{{1.measured / 1.rated}}'},'metadata':{'designer':{'x':300,'y':0}}}
    ],'metadata':{'version':1}}

def make_contract():
    return {'status':'draft_not_import_validated','inputs':{'asset':'string','measured':'finite number >= 0','rated':'finite number > 0'},'invalid_input':'reject and log before processing; error route requires Make configuration','secrets':[]}
