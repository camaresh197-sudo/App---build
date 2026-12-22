"""Jeff + Patrick song: every moment their arms run into each other outside the touches that are meant.

  python3 tools/boss_choreo_log.py LOG.json && python3 tools/boss_arm_bumps.py LOG.json"""
import json,sys,numpy as np
F=json.load(open(sys.argv[1]))['f']; TOUCH=('grope','spank','shit','punch','console','duo_pat','hipbump','blow')
def seg(p1,q1,p2,q2):
    d1,d2,r=q1-p1,q2-p2,p1-p2; a,e,f=d1@d1,d2@d2,d2@r; c,b=d1@r,d1@d2; dn=a*e-b*b
    s=np.clip((b*f-c*e)/dn,0,1) if dn>1e-9 else 0.; t=(b*s+f)/e
    if t<0: t=0.; s=np.clip(-c/a,0,1)
    elif t>1: t=1.; s=np.clip((b-c)/a,0,1)
    return np.linalg.norm(p1+d1*s-p2-d2*t)
def arms(k):
    o=[]
    for q in 'LR':
        u,f,h=(np.array(k[n+q])/2.8 for n in('upperarm.','forearm.','hand.')); o+=[(u,f),(f,h+(h-f)*.55)]            # the hand reaches past the wrist
    return o
ev=[]
for t,J,P in F:
    if not(J['v'] and P['v']): continue
    a,b=arms(J['k']),arms(P['k']); d=min(seg(*x,*y) for x in a for y in b); bj,bp=((np.array(c['k']['hips'])/2.8,np.array(c['k']['head'])/2.8) for c in(J,P)); e=min([seg(*x,*bp) for x in a]+[seg(*y,*bj) for y in b])
    bad=(d<.10 or e<.20); tch=any(w in J['s']+P['s'] for w in TOUCH); gap=np.linalg.norm(np.subtract(J['k']['hips'],P['k']['hips'])[[0,2]])/2.8
    if bad and ev and t-ev[-1][1]<.25 and ev[-1][2]==(J['s'] or J['b'],P['s'] or P['b']): ev[-1][1]=t; ev[-1][3]=min(ev[-1][3],d); ev[-1][4]=min(ev[-1][4],e); ev[-1][5]=min(ev[-1][5],gap)
    elif bad: ev.append([t,t,(J['s'] or J['b'],P['s'] or P['b']),d,e,gap,tch])
tot=0
for v in ev:
    if not v[6]: tot+=v[1]-v[0]+.017
    print('%6.2f-%6.2f beat %6.1f %-32s arm-arm %.2f arm-body %.2f gap %.2f %s'%(v[0],v[1],v[0]/.42,' / '.join(v[2]),v[3],v[4],v[5],'meant' if v[6] else 'BUMP'))
print('unplanned bumping %.1f s'%tot)
