import json, warnings
warnings.filterwarnings("ignore")
import pandas as pd
from pathlib import Path
DATA=Path(__file__).resolve().parent.parent/'data'
d=json.load(open(DATA/'data.json')); sp=json.load(open(DATA/'spells.json'))
AA="C:/Users/manur/Repos/wm-AA/AA/tests/T15/evidence/headline/"
out={}
KEEP=['hold_parent','50-orig','50-half','50-liq','50-idx','80-orig','80-half','80-liq','80-idx']
SK=['spell_no','first_decision','weeks','B','k','parent_return','goldbees_return','cash_return','Nifty100_return','MC100_return','SC100_return','ret_50-orig','ret_50-half','ret_50-liq','ret_50-idx','ret_80-orig','ret_80-half','ret_80-liq','ret_80-idx']
for w in ['w1','w2']:
    dec=pd.read_csv(AA+w+'/decisions.csv'); c={k:int(v) for k,v in dec[dec.book=='SCMO_0003'].regime.value_counts().items()}
    o={'start':d[w]['start'],'end':d[w]['end'],'decisions':c,'books':{}}
    for bk,b in d[w]['books'].items():
        s={k:v for k,v in b['series'].items() if k in ['dates','hold_parent','50-orig','50-half','80-orig','80-half']}
        st={k:{'cagr':round(v['cagr']*100,2),'dd':round(v['dd']*100,2),'calmar':round(v['calmar'],3),'trades':v['trades']} for k,v in b['stats'].items() if k in KEEP}
        reg={k:{kk:(round(vv,5) if isinstance(vv,float) else vv) for kk,vv in v.items()} for k,v in b['reg'].items()}
        o['books'][bk]={'reg':reg,'series':s,'bands':b['bands'],'stats':st,
           'spells':[{k:(round(v,5) if isinstance(v,float) else v) for k,v in r.items() if k in SK} for r in sp[w][bk]]}
    out[w]=o
js="const D="+json.dumps(out,separators=(',',':'))+";"
open(DATA/'data.js','w').write(js); print(len(js))
print(out['w1']['decisions'],out['w2']['decisions'])
for w in ['w1','w2']:
    n=0;t=0
    for bk,b in out[w]['books'].items():
        for s in b['spells']:
            t+=1; n+= s['parent_return']>s['goldbees_return']
    print(w,'parent>gold in',n,'of',t)
for base in ['50','80']:
  for w in ['w1','w2']:
    B=out[w]['books']
    print(base,w,[round(B[b]['stats'][base+'-half']['cagr']-B[b]['stats'][base+'-orig']['cagr'],2) for b in B],
     [round(B[b]['stats'][base+'-half']['dd']-B[b]['stats'][base+'-orig']['dd'],2) for b in B],
     'idx-half',[round(B[b]['stats'][base+'-idx']['cagr']-B[b]['stats'][base+'-half']['cagr'],2) for b in B],
     'liq',[round(B[b]['stats'][base+'-liq']['cagr']-B[b]['stats'][base+'-orig']['cagr'],2) for b in B])
