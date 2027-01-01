"""Scores every attack of our fighters against the same move on Melee's 26 (50 = a middling Melee move), with data/move_weights.csv."""
from mv import *
u=17.2/136.8; Q=['speed','recovery','range','power','follow-up','coverage']
W={x['move']:np.array([f(x[k]) for k in('speed','recovery','range','power','follow_up','coverage')])/100 for x in csv.DictReader(open(D+'move_weights.csv'))}
OR={}
for l in open(D+'ours_reach.txt'):
    p=l.split(); OR[p[1],p[2]]=[float(v)/u for v in p[3:7]]
ours={}
for x in csv.DictReader(open(D+'ours_moves.csv')):
    m=x['move']; 
    if (x['who'],m) not in OR: continue
    t={'dashatk':'dash_attack'}.get(m,m); fr,ae,end,d,b,g=[f(x[k]) for k in('first','last','end','dmg','bkb','kbg')]; ia=f(x['iasa'])
    if t in('fsmash','usmash','dsmash'): end=ia if ia==ia else max(20,end-24)
    fx,bk,up,rad=OR[x['who'],m]; lag=math.ceil(f(x['land'])/2) if t in AIR else 0
    e=end-ae if t not in AIR else lag*2+(end-ae)*.25
    kill=next((p for p in range(0,301,2) if KB(p,d,90,b,g)>=150),300); kb=KB(40,d,90,b,g)
    adv=math.floor(.4*kb)-((end-fr) if t not in AIR else lag+6)-max(0,kb-95)*.5
    ours[x['who'],t]=[-fr,-e,ae-fr,max(fx,bk),up,rad,d,-kill,adv]
def pos(v,ref):      # where v falls among Melee's: -1.6 worst .. 1.6 best (same spacing as the ranks the weights were fitted on)
    r=ref[~np.isnan(ref)]; n=len(r); k=(r<v).sum()+.5*(r==v).sum(); return (k-n/2)/(n*.2887)
def group(t,v,X):
    s=[pos(v[i],X[:,i]) for i in range(9)]
    rg=s[4]*.7+s[3]*.3 if t in('utilt','usmash','uair') else s[3]
    return np.array([s[0],s[1],rg,(s[7]+s[6])/2,s[8],(s[2]+s[5])/2])
TT=[t for t in T if t!='grab']; WHO=list(dict.fromkeys(k[0] for k in ours)); res={}
for t in TT:
    _,X=typ(t); ref=np.array([group(t,X[i],X)@W[t] for i in range(len(X)) if not np.isnan(X[i][:9]).any()])
    for w in WHO: gr=group(t,ours[w,t],X); res[w,t]=(100*((ref<gr@W[t]).mean()+.5*(ref==gr@W[t]).mean()),gr)
if __name__=='__main__':
    print(' '*12,' '.join(f'{t[:7]:>7}' for t in TT),'   mean')
    for w in sorted(WHO,key=lambda w:-np.mean([res[w,t][0] for t in TT])): print(f'{w:12}',' '.join(f'{res[w,t][0]:7.0f}' for t in TT),f'{np.mean([res[w,t][0] for t in TT]):7.0f}')
    print('cast mean   ',' '.join(f'{np.mean([res[w,t][0] for w in WHO]):7.0f}' for t in TT))
    for w in WHO:
        o=sorted(TT,key=lambda t:res[w,t][0]); print(f'\n{w}: best',', '.join(f'{t} {res[w,t][0]:.0f}' for t in o[::-1][:3]))
        for t in o[:3]:
            g=res[w,t][1]; c=W[t]*g; j=np.argsort(c)[:2]; v=ours[w,t]
            print(f'   weak {t:12} {res[w,t][0]:3.0f}  '+', '.join(f'{Q[i]} {g[i]:+.1f}' for i in j),f'| f{-v[0]:.0f} lag {-v[1]:.0f} reach {v[3]:.0f} up {v[4]:.0f} dmg {v[6]:.0f} kill {-v[7]:.0f}% adv {v[8]:.0f}')
    print('\nMelee medians'); 
    for t in TT: m=np.nanmedian(typ(t)[1],0); print(f'{t:12} f{-m[0]:.0f} lag {-m[1]:.0f} active {m[2]:.0f} reach {m[3]:.0f} up {m[4]:.0f} dmg {m[6]:.0f} kill {-m[7]:.0f}% adv {m[8]:.0f}  ours', np.median([ours[w,t] for w in WHO],0).round(0))
