import csv,sys,math,collections,numpy as np; sys.path.insert(0,__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..'))
from model import KB,f,D
from scipy.stats import spearmanr,rankdata
np.set_printoptions(precision=2,suppress=True,linewidth=200)
B=D
T=['jab1','ftilt','utilt','dtilt','dash_attack','fsmash','usmash','dsmash','nair','fair','bair','uair','dair','grab']
AIR=('nair','fair','bair','uair','dair')
R={(x['name'],x['move']):x for x in csv.DictReader(open(D+'reach.csv'))}; U={(x['name'],x['move']):x for x in csv.DictReader(open(D+'usage.csv'))}
J={(x['character'],x['move']):x for x in csv.DictReader(open(D+'move_ratings.csv'))}
FN=['startup','recovery','active','reach','height','hitbox','damage','kill','combo','low angle','disjoint']
rows=[]
for x in csv.DictReader(open(B+'melee_moves.csv')):
    k=(x['name'],x['move']); mv=x['move']; r=R.get(k,{})
    fr=f(x['startup']); ae=f(x['active_end']); ia=f(x['iasa']); tot=ia if ia==ia and ia>0 else f(x['total_frames']); d=f(x['damage']); b,g=f(x['bkb']),f(x['kbg']); a=f(x['angle']); w=f(x['wbk']) or 0; lc=f(x['lcancel_lag'])
    if w!=w: w=0
    end=(tot-ae) if mv not in AIR else lc*2+ (tot-ae)*.25
    kill=next((p for p in range(0,301,2) if KB(p,d,90,b,g)>=150),300) if mv!='grab' and not w else 300
    kb=KB(40,d,90,b,g,w) if mv!='grab' else 0; adv=math.floor(.4*kb)-((tot-fr) if mv not in AIR else lc+6)
    combo=adv-max(0,kb-95)*.5
    la=1.0 if (a==361 or 0<=a<=38) else 0.0
    rows.append(dict(name=x['name'],move=mv,v=[-fr,-end,f(x['active_frames']),max(f(r.get('reach_x_front')),f(r.get('reach_x_back'))) if r else np.nan,f(r.get('reach_up')) if r else np.nan,f(r.get('max_radius')) if r else np.nan,d,-kill,combo,la,1.0 if r.get('disjoint') in('yes','1','True','true') else 0.0],
      rating=f(J[k]['rating']) if k in J else np.nan,src=J.get(k,{}).get('basis'),use=math.log(f(U[k]['uses_per_min'])+.02) if k in U else np.nan,land=f(U[k]['land_rate']) if k in U else np.nan,ks=f(U[k]['kill_share']) if k in U else np.nan,kpu=f(U[k]['kills'])/max(1,f(U[k]['uses'])) if k in U else np.nan))
def zc(a): return (a-np.nanmean(a))/(np.nanstd(a) or 1)
def rk(a): 
    o=np.full(len(a),np.nan); ok=~np.isnan(a); o[ok]=rankdata(a[ok]); return zc(o)
def typ(t):
    q=[x for x in rows if x['move']==t]; X=np.array([x['v'] for x in q],float); return q,X
def sp(a,b):
    ok=~(np.isnan(a)|np.isnan(b)); 
    return spearmanr(a[ok],b[ok])[0] if ok.sum()>5 and np.ptp(a[ok])>0 else np.nan
if __name__=='__main__':
    for lab in ('rating','use','land','kpu'):
        print('\n',lab,' '*6,' '.join(f'{n[:8]:>8}' for n in FN),'  n')
        acc=[]
        for t in T:
            q,X=typ(t); y=np.array([x[lab] for x in q],float); c=[sp(X[:,i],y) for i in range(len(FN))]; acc.append(c)
            print(f'{t:12}',' '.join(f'{v:8.2f}' for v in c),(~np.isnan(y)).sum())
        print('mean        ',' '.join(f'{v:8.2f}' for v in np.nanmean(acc,0)))
    print('rating vs use:',{t:round(sp(np.array([x['rating'] for x in typ(t)[0]]),np.array([x['use'] for x in typ(t)[0]])),2) for t in T})
