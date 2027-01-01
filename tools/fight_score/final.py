import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from ours import *
m,sd=ref; cols=['ground quickness','air quickness','recovery frames','landing lag','ground speed','air speed','combo','quick kill','range','projectile','weight']
V=np.array([[g[c] for c in cols] for g in F]); Z=z(V,V.mean(0),sd); Zg=np.c_[(Z[:,0]+Z[:,1])/2,(Z[:,2]+Z[:,3])/2,Z[:,4:]]
k=15/mm.std(); s=50+Zg@W*k; c=np.array([CPU[n] for n in N])
# ranks when the weights are redrawn: each factor x lognormal(0.4), 4000 times
RK=[]
for _ in range(4000):
    w=W*np.exp(rng.normal(0,.4,9)); w/=w.sum(); RK.append((-(Zg@w)).argsort().argsort()+1)
RK=np.array(RK); print(' '*12,' '.join(f'{n[:9]:>9}' for n in NM),'points')
for i in np.argsort(-s): print(f'{N[i]:12}',' '.join(f'{v:9.1f}' for v in Zg[i]*W*k),f' {s[i]:.0f} rank 80% {np.percentile(RK[:,i],10):.0f}-{np.percentile(RK[:,i],90):.0f} CPU {c[i]}')
print('rho vs CPU %.2f'%r(s,c))
# Melee cast
sm=50+(mm-mm.mean())/mm.std()*15; a=(-y).argsort().argsort()+1; p=(-mm).argsort().argsort()+1
print('; '.join(f'{o[i][0]} {sm[i]:.0f} (real {a[i]})' for i in np.argsort(-mm)))
print('mean abs rank miss %.1f'%np.abs(a-p).mean(), 'top8 hit',len(set(np.where(a<=8)[0])&set(np.where(p<=8)[0])),'bottom8',len(set(np.where(a>18)[0])&set(np.where(p>18)[0])))
