from fit import *
U=17.2/136.8; V=U*60     # metres per Melee unit, m/s per unit/frame
S=json.load(open(D+'ours_stats.json')); M=collections.defaultdict(dict)
REACH=dict(jeff=1.55,jake=1.47,hero=1.38,patrick=1.36,mama=1.30,cannon=1.30,autori=1.27,cam=1.26,freshtoast2=1.06)
PROJ=dict(hero=6,autori=6,jake=5,patrick=6,jeff=7,mama=2,cannon=7,freshtoast2=6,cam=5)      # judged by hand, 0-10
CPU=dict(cannon=70,patrick=68,freshtoast2=65,jeff=50,mama=49,hero=48,cam=40,autori=38,jake=29)
for x in csv.DictReader(open(D+'ours_moves.csv')):
    k={'dashatk':'dash_attack'}.get(x['move'],x['move']); tot=f(x['end']); ia=f(x['iasa']); ll=f(x['land'])
    if k in ('fsmash','usmash','dsmash'): tot=ia if ia==ia else max(20,tot-24)
    M[x['who']][k]=(f(x['first']),tot,f(x['dmg']),f(x['bkb']),f(x['kbg']),f(x['angle'])%360,math.ceil(ll/2) if ll==ll else 0,0)
def ours(mod=None):
    F=[];N=list(CPU); rm=np.mean(list(REACH.values())); rs=np.std(list(REACH.values()))
    for w in N:
        s=S[w]; F.append(feats(dict(run=s['run']/V,dash=s['dash']/V,air=s['air']/V,acc=s['air_acc']/V/60,fall=s['fall']/V,weight=s['weight'],sq=s['squat'],mv=M[w],range=(REACH[w]-rm)/rs,proj=PROJ[w])))
    return N,F
o=melee(); y=np.array([x[1] for x in o]); FM=[x[2] for x in o]; X,ref=build(FM); m,sd=ref
W=np.array([16,12,14,9,19,12,10,6,2.])/100
mm=X@W; print('final weights on Melee rho %.2f'%r(mm,y)); wb=[]
N,F=ours(); cols=8
for g in F: g['range']=m[8]+g['range']*sd[8]      # reach: against our own cast, Melee has no published reach
Z,_=build(F,ref); own,_=build(F)
sc=lambda s:50+ (s-mm.mean())/mm.std()*15
print('Melee best/worst',sc(mm).round(0).max(),sc(mm).round(0).min())
print(' '*12,' '.join(f'{n[:9]:>9}' for n in NM))
for i in np.argsort(-(Z@W)): print(f'{N[i]:12}',' '.join(f'{v:9.2f}' for v in Z[i]),f' score {sc(Z[i]@W):.0f}  melee rank ~{(mm>Z[i]@W).sum()+1}  within-cast {own[i]@W:+.2f} CPU {CPU[N[i]]}')
c=np.array([CPU[n] for n in N]); print('rho vs CPU: melee ruler %.2f, own ruler %.2f'%(r(Z@W,c),r(own@W,c)))
for i,n in enumerate(NM): print(n,'%.2f'%r(own[:,i],c),end='; ')
print(); 
for n,g in zip(N,F): print(n,{k:round(float(v),2) for k,v in g.items()})
