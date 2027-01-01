import csv,json,math,os,numpy as np,collections
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'data','')
from scipy.stats import spearmanr
np.set_printoptions(precision=2,suppress=True,linewidth=170)
def f(x):
    try: return float(x)
    except: return float('nan')
G=['jab1','ftilt','dtilt','utilt','dash_attack']; A=['nair','fair','bair','uair','dair']; S=['fsmash','usmash','dsmash']
def KB(p,d,w,b,g,wbk=0):
    if wbk: return ((wbk*10/20+1)*1.4*200/(w+100)+18)*g*.01+b
    P=p+d; return b+g*.01*((P*.1+P*d*.05)*200/(w+100)*1.4+18)
def feats(a):
    """a: dict(run,dash,air,acc,fall,weight,sq, mv={move:(first,total,dmg,bkb,kbg,angle,lag,wbk)},range,proj)"""
    m=a['mv']; o={}
    o['ground speed']=(a['run']/2.0+a['dash']/1.6)/2
    o['air speed']=a['air']/.9+a['acc']/.07*.5
    o['ground quickness']=-np.mean([m[k][0] for k in G]); o['air quickness']=-np.mean([m[k][0] for k in A])
    o['quickness']=-np.mean([m[k][0] for k in G+A])
    o['smash quickness']=-np.mean([m[k][0] for k in S])
    o['recovery frames']=-np.mean([m[k][1]-m[k][0] for k in G+S])
    o['landing lag']=-np.mean([m[k][6] for k in A])
    # combo: frames ahead after a hit at 40% on a middleweight, best four non-smash moves that do not launch him out of reach
    adv=[]
    for k in G+A:
        fr,tot,d,b,g,ang,lag,w=m[k]; kb=KB(40,d,90,b,g,w); hs=math.floor(.4*kb)
        rest=(tot-fr) if k in G else lag+6
        reach=1 if kb<95 else max(0,1-(kb-95)/60)
        adv.append((hs-rest)*reach if hs-rest>0 else hs-rest)
    o['combo']=np.mean(sorted(adv)[-4:])
    # kill: percent where the move reaches kb 150 on a middleweight; a slow one counts 4% worse per frame after 6
    ko=[]
    for k in G+A+S:
        fr,tot,d,b,g,ang,lag,w=m[k]
        if w: continue
        if ang!=361 and (ang>200 or ang<0): continue
        p=next((p for p in range(0,301,2) if KB(p,d,90,b,g)>=150),300); ko.append((p+4*max(0,fr-6),p))
    o['quick kill']=-np.mean(sorted(x[0] for x in ko)[:3]); o['raw power']=-np.mean(sorted(x[1] for x in ko)[:3])
    o['damage']=np.mean([m[k][2] for k in G+A+S])
    o['weight']=a['weight']; o['fall']=a['fall']; o['jumpsquat']=-a['sq']
    o['range']=a['range']; o['projectile']=a['proj']
    return o
def melee():
    J={r['character']:r for r in csv.DictReader(open(D+'melee_judged.csv'))}
    M=collections.defaultdict(dict)
    for x in csv.DictReader(open(D+'melee_moves.csv')):
        tot=f(x['iasa']); tot=tot if tot==tot and tot>0 else f(x['total_frames'])
        M[x['name']][x['move']]=(f(x['startup']),tot,f(x['damage']),f(x['bkb']),f(x['kbg']),f(x['angle']),f(x['lcancel_lag']),f(x['wbk']) or 0)
    o=[]
    for r in csv.DictReader(open(D+'melee.csv')):
        n=r['name']; j=J.get(n) or next((J[k] for k in J if k.replace('&','and').lower()[:6]==n.replace('&','and').lower()[:6]),None)
        if j is None: print('no judged',n); continue
        o.append((n,-f(r['tier_score']),feats(dict(run=f(r['run_speed']),dash=f(r['initial_dash']),air=f(r['air_speed']),acc=f(r['air_accel']),fall=f(r['fall_speed']),weight=f(r['weight']),sq=f(r['jumpsquat']),mv=M[n],range=f(j['range']),proj=f(j['projectile']))),j))
    return o
if __name__=='__main__':
    o=melee(); t=np.array([x[1] for x in o]); K=list(o[0][2]); X=np.array([[x[2][k] for k in K] for x in o]); print(len(o),'nan',np.isnan(X).sum(0))
    for i,k in enumerate(K): print(f'{k:18} rho {spearmanr(X[:,i],t)[0]:+.2f}')
    for k in ['combo','kill_confirm','oos','recovery','edgeguard','disadvantage','gimmick']:
        jj=np.array([f(x[3][k]) for x in o]); print('judged',k,'%.2f'%spearmanr(jj,t)[0], ' vs my combo %.2f kill %.2f'%(spearmanr(jj,X[:,K.index('combo')])[0],spearmanr(jj,X[:,K.index('quick kill')])[0]))
