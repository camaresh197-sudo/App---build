from model import *
from scipy.optimize import nnls
rng=np.random.default_rng(0)
NM=['quickness','safety','ground speed','air speed','combo','quick kill','range','projectile','weight']
PRI=np.array([16,12,14,8,20,12,10,6,2.]); PRI/=PRI.sum()
def z(v,m,s): return 2*np.tanh((v-m)/s/2)
def build(F,ref=None):
    cols=['ground quickness','air quickness','recovery frames','landing lag','ground speed','air speed','combo','quick kill','range','projectile','weight']
    V=np.array([[x[c] for c in cols] for x in F]); m,s=(V.mean(0),V.std(0)) if ref is None else ref; Z=z(V,m,s)
    return np.c_[(Z[:,0]+Z[:,1])/2,(Z[:,2]+Z[:,3])/2,Z[:,4:]],(m,s)
def ridge(X,y,lam):      # non-negative, pulled toward the experts' weights
    sc=np.std(X@PRI); b0=PRI*np.std(y)/sc*.6
    A=np.r_[X-X.mean(0),math.sqrt(lam)*np.eye(X.shape[1])]; b=np.r_[y-y.mean(),math.sqrt(lam)*b0]; w=nnls(A,b)[0]; return w
def loo(X,y,lam):
    p=np.zeros(len(y))
    for i in range(len(y)):
        k=np.arange(len(y))!=i; w=ridge(X[k],y[k],lam); p[i]=(X[i]-X[k].mean(0))@w+y[k].mean()
    return p
def r(a,b): return spearmanr(a,b)[0]
if __name__=='__main__':
    o=melee(); F=[x[2] for x in o]; y=np.array([x[1] for x in o]); X,ref=build(F)
    for i,n in enumerate(NM): print(f'{n:14} rho {r(X[:,i],y):+.2f}')
    print('expert weights only %.2f'%r(X@PRI,y),' equal %.2f'%r(X.sum(1),y))
    for lam in (1,3,10,30,100,300): 
        w=ridge(X,y,lam); print(lam,'in %.2f'%r(X@w,y),'LOO %.2f'%r(loo(X,y,lam),y),w/w.sum()*100)
    # nested: choose lam inside, and permutation
    def nested(X,y):
        p=np.zeros(len(y))
        for i in range(len(y)):
            k=np.arange(len(y))!=i; best=max((3,10,30,100,300),key=lambda l:-np.mean((loo(X[k],y[k],l)-y[k])**2)); w=ridge(X[k],y[k],best); p[i]=(X[i]-X[k].mean(0))@w+y[k].mean()
        return p
    pn=nested(X,y); print('nested LOO rho %.2f'%r(pn,y)); print('expert+perm p', np.mean([r(X@PRI,rng.permutation(y))>=r(X@PRI,y) for _ in range(5000)]))
    wb=[]
    for _ in range(300):
        k=rng.integers(0,len(y),len(y)); w=ridge(X[k],y[k],30); wb.append(w/w.sum()*100)
    print('boot 10-90%',np.percentile(wb,[10,90],axis=0))
    w=ridge(X,y,30); s=X@w; 
    for i in np.argsort(-s): print(f'{o[i][0]:16} {s[i]:+.2f} actual {(-y).argsort().argsort()[i]+1:2d}', X[i])
    # Ultimate: same factors where the data has them
    U=list(csv.DictReader(open(D+'ultimate.csv'))); g=lambda q,*k: np.nanmean([f(q[a]) for a in k])
    Y=np.array([f(u['tier_score']) for u in U])
    fu=dict(quickness=[-g(u,'jab_startup','ftilt_startup','dtilt_startup','utilt_startup','dash_attack_startup','nair_startup','fair_startup','bair_startup','uair_startup','dair_startup') for u in U],
     safety=[-g(u,*[a+'_landing_lag' for a in A]) for u in U],ground=[f(u['run_speed'])/2+f(u['initial_dash'])/2 for u in U],air=[f(u['air_speed'])/1.1+f(u['air_accel'])*5*.5 for u in U],
     range=[f(u['is_sword_or_disjoint']) for u in U],proj=[f(u['has_projectile']) for u in U],weight=[f(u['weight']) for u in U],damage=[g(u,*[a+'_dmg' for a in A+G[1:4]+S]) for u in U],oos=[-f(u['fastest_oos_startup']) for u in U])
    XU=np.array(list(fu.values())).T; XU=np.where(np.isnan(XU),np.nanmean(XU,0),XU)
    print('\nULTIMATE',len(U)); 
    for i,k in enumerate(fu): print(f'{k:10} {r(XU[:,i],Y):+.2f}',end='  ')
    Zu=z(XU,XU.mean(0),XU.std(0)); ix=[0,1,2,3,4,5,6]; wm=w[[0,1,2,3,6,7,8]]; wp=PRI[[0,1,2,3,6,7,8]]
    print('\nmelee weights on Ultimate rho %.2f  expert weights %.2f'%(r(Zu[:,ix]@wm,Y),r(Zu[:,ix]@wp,Y)))
    b=np.linalg.lstsq(np.c_[Zu,np.ones(len(U))],Y,rcond=None)[0]; print('OLS ultimate',dict(zip(fu,b.round(2))))
