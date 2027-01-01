from mv import *
from scipy.optimize import nnls
Q=['speed','recovery','range','power','follow-up','coverage']
mp=dict(startup='speed',safety='recovery',landing_lag='recovery',range_h='range',range_v='range',kill_power='power',damage='power',angle='follow-up',cancel='follow-up',coverage='coverage',duration='coverage')
P=collections.defaultdict(lambda:np.zeros(6))
nm={}
for x in csv.DictReader(open(D+'qualities.csv')):
    if x['quality'] in mp: P[x['move_type']][Q.index(mp[x['quality']])]+=f(x['weight_0_100'])
al=lambda t:{'jab1':['jab'],'ftilt':['forward_tilt','ftilt','forward tilt'],'utilt':['up_tilt','up tilt','utilt'],'dtilt':['down_tilt','down tilt','dtilt'],'dash_attack':['dash_attack','dash attack'],'fsmash':['forward_smash','forward smash','fsmash'],'usmash':['up_smash','up smash','usmash'],'dsmash':['down_smash','down smash','dsmash'],'nair':['neutral_air','neutral air','nair','neutral_aerial'],'fair':['forward_air','forward air','fair','forward_aerial'],'bair':['back_air','back air','bair','back_aerial'],'uair':['up_air','up air','uair','up_aerial'],'dair':['down_air','down air','dair','down_aerial'],'grab':['grab']}[t]
def prior(t):
    k=next((k for k in P if k.lower() in al(t)),None); assert k is not None,(t,list(P)); p=P[k]; return p/p.sum()
def xy(t):
    q,X=typ(t); S=lambda i:np.nan_to_num(rk(X[:,i]))
    rng_=(S(3)+S(4))/2 if t in('utilt','usmash','uair') else S(3); 
    if t in('utilt','usmash','uair'): rng_=S(4)*.7+S(3)*.3
    pw=(S(7)+S(6))/2; Z=np.c_[S(0),S(1),rng_,pw,S(8),(S(2)+S(5))/2]; Z=(Z-Z.mean(0))/np.where(Z.std(0)>0,Z.std(0),1)
    a=rk(np.array([x['rating'] for x in q],float)); b=rk(np.array([x['use'] for x in q],float)); y=np.nanmean([a,b],0); return q,Z,zc(y),a,b
def fit(Z,y,p,lam):
    s=np.std(Z@p) or 1; A=np.r_[Z,math.sqrt(lam)*np.eye(6)]; return nnls(A,np.r_[y,math.sqrt(lam)*p/s*.6])[0]
def loo(Z,y,p,lam):
    o=np.zeros(len(y))
    for i in range(len(y)): k=np.arange(len(y))!=i; o[i]=Z[i]@fit(Z[k],y[k],p,lam)
    return o
if __name__=='__main__':
    E={t:xy(t) for t in T}
    for lam in (5,15,30,60,200): print(lam,'mean held-out rho %.2f'%np.mean([sp(loo(E[t][1],E[t][2],prior(t),lam),E[t][2]) for t in T]))
    print('experts alone %.2f'%np.mean([sp(E[t][1]@prior(t),E[t][2]) for t in T]),' equal %.2f'%np.mean([sp(E[t][1].sum(1),E[t][2]) for t in T]))
    lam=30; print(' '*12,' '.join(f'{q:>9}' for q in Q),' heldout expert-only  p'); rs=np.random.default_rng(1); tot=[]
    for t in T:
        q,Z,y,a,b=E[t]; w=fit(Z,y,prior(t),lam); w=w/w.sum()*100; tot.append(w); h=sp(loo(Z,y,prior(t),lam),y); pe=sp(Z@prior(t),y)
        pv=np.mean([sp(loo(Z,yy,prior(t),lam),yy)>=h for yy in (rs.permutation(y) for _ in range(100))])
        print(f'{t:12}',' '.join(f'{v:9.0f}' for v in w),f' {h:6.2f} {pe:6.2f} {pv:.2f}   prior',(prior(t)*100).round(0).astype(int), ' best',', '.join(q[i]['name'] for i in np.argsort(-(Z@w))[:3]),'| real',', '.join(q[i]['name'] for i in np.argsort(-y)[:3]))
    print('average     ',' '.join(f'{v:9.0f}' for v in np.mean(tot,0)))
