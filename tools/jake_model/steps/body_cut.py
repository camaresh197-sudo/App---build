"""14 000 triangles, a lining behind the open edges, texture layout"""
from common import *; import body, kit, time, hair
hi,views=pickle.load(open('hi.pkl','rb')); P=hi['P']; y=hi['P0'][:,1]
imp=np.ones(len(P),np.float32); imp[hi['mat']==5]=1.6; imp[(y>1.25)&(hi['mat']!=0)]=1.5; imp[hi['mat']==2]=.8
rm=[l for l in body.rims(hi['F']) if len(l)>12]; print('openings',[(len(l),hi['P'][l].mean(0).round(2).tolist()) for l in rm]); imp[np.concatenate(rm)]=3
m=kit.mend(kit.decimate(hi,14000,imp)); rl=[l for l in body.rims(m['F']) if len(l)>8]; print([len(l) for l in rl])
q=[body.lining(m,m['F'],l,.085 if m['P'][l].mean(0)[1]>1.35 else .035,.0025) for l in rl]; m['S']={}; m['back']=np.zeros(len(m['P']),np.float32)
for x in q:      # none behind the open collar: skin and shirt are one piece there
    c=x['P'][x['F']].mean(1); k=~((c[:,1]>1.34)&(np.abs(c[:,0])<.060)&(c[:,2]>.035)); x['F']=x['F'][k]
for x in q: x['back']=np.ones(len(x['P']),np.float32)
for x in q:
    b_=len(m['P'])
    for a in ('P','N','P0','N0','W','mat','wall','back'): m[a]=np.concatenate([m[a],x[a]])
    m['F']=np.concatenate([m['F'],x['F']+b_])
print(len(m['F']),len(m['P'])); t=time.time(); m,at=body.unwrap(m,None); print('unwrap',time.time()-t,at.chart_count,at.utilization,len(m['P']),at.width,at.height); pickle.dump(m,open('lo.pkl','wb'))
