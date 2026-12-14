import json,sys,math,statistics,itertools
def run(mode,v):
 if not isinstance(v,list) or not v or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in v): raise ValueError('Valeurs invalides')
 return {'cout-total':lambda:sum(v),'cout-moyen':lambda:sum(v)/len(v),'pic-charge':lambda:max(v),'minimum':lambda:min(v),'amplitude':lambda:max(v)-min(v),'mediane':lambda:statistics.median(v),'variance':lambda:statistics.pvariance(v),'ecart-type':lambda:statistics.pstdev(v),'cumul':lambda:list(itertools.accumulate(v)),'classement':lambda:sorted(v,reverse=True)}[mode]()
if __name__=='__main__':
 with open(sys.argv[2],encoding='utf8') as f: print(json.dumps(run(sys.argv[1],json.load(f))))
