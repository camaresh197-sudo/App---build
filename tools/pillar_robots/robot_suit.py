# THE HERO'S SUIT: a steel vaquero super-robot. usage: python3 robot_suit.py OUT.glb
# same node names and tree as the old suit (pillar.gd PART_NAMES); parts are modelled round their own pivot, front = +Z here, turned to -Z on export
import sys,json,struct,numpy as np
from shapes import *
R_='#ea1c30';RD='#8f0f1e';W='#fbf1df';G='#ffc233';K='#1b1a26';S='#b3bccf';C='#33e0ff';A_='#ff9d1c';B='#7a3d16';T='#3a2140';HR='#2a1c1a'
SR=['#ea1c30','#ff8a1f','#ffd92e','#28c46a','#1fa0ff']
PIV={'pelvis':(None,(0,1.43,0)),'groin':('pelvis',(0,-.02,.0)),'torso':('pelvis',(0,.16,0)),'chest_core':('torso',(0,.33,.255)),'beads':('torso',(0,.56,.01)),'backpack':('torso',(0,.36,-.27)),
 'neck':('torso',(0,.60,0)),'head':('neck',(0,.10,.01)),'visor':('head',(0,.17,.0)),'crest_V':('head',(0,.315,0)),
 'thruster_@':('backpack',(.20,-.06,-.09)),'ear_@':('head',(.178,.14,0)),'shoulder_@':('torso',(.455,.47,0)),'upperarm_@':('shoulder_@',(0,0,0)),'forearm_@':('upperarm_@',(.085,-.40,0)),'fist_@':('forearm_@',(.048,-.355,.0)),
 'thigh_@':('pelvis',(.185,-.06,0)),'shin_@':('thigh_@',(0,-.60,0)),'foot_@':('shin_@',(0,-.56,0)),'thruster_foot_@':('foot_@',(0,-.12,-.10))}
k=Kit()
SC={'fist_@':1.32,'foot_@':1.16,'thruster_foot_@':1.16}
def P(vf,col,node,gloss=.7,glow=0.):
    v,f=vf[0]*SC.get(node,1.),vf[1]
    if '@' in node: k.add(v,f,col,node.replace('@','R'),0,gloss,glow); k.add(v*[-1,1,1],f,col,node.replace('@','L'),0,gloss,glow,flip=True)
    else: k.add(v,f,col,node,0,gloss,glow)
def P2(vf,col,node,gloss=.7,glow=0.): P(vf,col,node,gloss,glow); k.add(vf[0]*[-1,1,1],vf[1],col,node,0,gloss,glow,flip=True)   # both sides of a middle part
def Y(prof,seg=48,n=2.6,**q): return loft(prof,seg=seg,n=n,p0=(0,0,0),p1=(0,1,0),**q)[:2]
def L(vf,d,R=None): return ((vf[0]@np.asarray(R).T if R is not None else vf[0])+np.array(d),vf[1])
H=np.array
# ------------------------------------------------ pelvis: dark hips, charro belt, sun buckle, side skirts
P(Y([(-.20,.06,.06),(-.19,.13,.12),(-.12,.21,.165),(-.02,.235,.180),(.06,.215,.165),(.075,.19,.14)],56,2.8),K,'pelvis',.5)
P(Y([(.022,.20,.15),(.026,.236,.183),(.04,.242,.189),(.094,.242,.189),(.108,.236,.183),(.112,.20,.15)],64,2.8),B,'pelvis',.55)
for y in (.030,.104): P(torus((0,y,0),.239,.186,.008,seg=64,k=8,n=2.8),G,'pelvis',1.)
for i in range(14):
    a=2*np.pi*(i+.5)/14; c,s=sup(H([a]),2.8); P(ell((c[0]*.243,.067,s[0]*.190),(.013,.013,.013),12,8),G if i%2 else S,'pelvis',1.)
P(plate(star(16,.80)*.082,.022,.006,c=(0,.067,.178),dome=.004),G,'pelvis',1.); P(L(ell((0,0,0),(.045,.045,.018),28,12),(0,.067,.203)),A_,'pelvis',.4,1.3); P(torus((0,.067,.203),.048,.048,.006,axis=(0,0,1),seg=36,k=8),W,'pelvis',.9)
sk=poly([(-.115,.055),(.115,.055),(.135,-.15),(.05,-.215),(-.05,-.215),(-.135,-.15)],7)
bw=lambda r:(lambda v:np.stack([np.sin(v[:,0]/r)*(r+v[:,2]),v[:,1],np.cos(v[:,0]/r)*(r+v[:,2])-r],1))
for q,col,t,g in ((1.,G,.018,1.),(.88,R_,.026,.9),(.50,W,.034,.8)): P2(L(plate(sk*q+[0,-.035*(1-q)*2],t,.005,warp=bw(.16)),(.232,.01,.0),rot('z',13)@rot('y',90)),col,'pelvis',g)
P2(L(plate(star(4,.42)*.038,.012,.003,dome=.004),(.302,-.075,0),rot('z',13)@rot('y',90)),G,'pelvis',1.)
# ------------------------------------------------ groin guard: its own armour piece; a shell between the legs, a flat shield in front, two hinges that lock on the belt
P(Y([(-.200,.03,.07),(-.185,.075,.118),(-.10,.112,.186),(.0,.122,.198),(.040,.112,.192),(.046,.07,.15)],48,3.),R_,'groin',.9)
gs=poly([(-.120,.030),(.120,.030),(.112,-.050),(.062,-.135),(0,-.172),(-.062,-.135),(-.112,-.050)],7)
for q,col,t,g in ((1.,G,.016,1.),(.88,R_,.024,.9),(.56,K,.030,.6)): P(L(plate(gs*q+[0,-.055*(1-q)],t,.005,warp=bw(.26)),(0,0,.192),rot('x',5)),col,'groin',g)
P(L(plate(star(4,.42)*.040,.012,.003,dome=.004),(0,-.055,.222),rot('x',5)),G,'groin',1.)
for y in (.004,-.052): P2(ell((.098,y,.198),(.010,.010,.010),12,8),S,'groin',1.)
P2(rbox((.128,.040,.176),(.040,.052,.034),.3),S,'groin',1.); P2(ell((.128,.040,.196),(.012,.012,.010),14,8),G,'groin',1.)
# ------------------------------------------------ torso: ribbed waist, big V chest, charro lapels
for i in range(4):
    y=-.055+.052*i; r=.165+.012*i
    P(Y([(y,r-.03,r*.80-.03),(y+.004,r-.004,r*.80-.004),(y+.012,r,r*.80),(y+.034,r,r*.80),(y+.042,r-.004,r*.80-.004),(y+.046,r-.03,r*.80-.03)],44,2.6),S if i%2==0 else K,'torso',1. if i%2==0 else .5)
ch=[(.140,.17,.17,.13,.12),(.146,.232,.232,.178,.155),(.165,.246,.246,.190,.165),(.23,.285,.285,.215,.185),(.32,.340,.340,.238,.205),(.42,.375,.375,.238,.21),(.50,.360,.360,.205,.20),(.565,.290,.290,.150,.165),(.60,.20,.20,.115,.125),(.605,.15,.15,.09,.10)]
def gr(rows,at,d=.007,w=.005):
    o=[]; b=None
    for i,r in enumerate(rows):
        o.append(r)
        if i+1<len(rows) and r[0]<at<rows[i+1][0]:
            q=(at-r[0])/(rows[i+1][0]-r[0]); m=[r[j]+(rows[i+1][j]-r[j])*q for j in range(1,len(r))]; o+=[(at-w,*m),(at-w*.8,*[x-d for x in m]),(at+w*.8,*[x-d for x in m]),(at+w,*m)]; b=len(o)-3
    return o,b
c2,b1=gr(ch,.20); c2,b2=gr(c2,.475); v,f,rw,sg=loft(c2,seg=72,n=3.,p0=(0,0,0),p1=(0,1,0)); cc=[R_]*len(f); gg=np.full(len(f),.9)
for b in (b1,b2):
    for i in range(b*sg,(b+1)*sg): cc[i]=K; gg[i]=.3
P((v,f),cc,'torso',gg)
P(torus((0,.146,.0),.236,.176,.013,seg=64,k=8,n=3.),G,'torso',1.)
yy=[r[0] for r in ch]; xx=[r[1] for r in ch]; zz=[r[3] for r in ch]
def cw(off=0.):   # bend a flat plate onto the chest front
    def w(v):
        rx=np.interp(v[:,1],yy,xx); rz=np.interp(v[:,1],yy,zz); u=np.clip(np.abs(v[:,0])/rx,0,.999); z=rz*(1-u**3)**(1/3.); return np.stack([v[:,0]*(1+.25*v[:,2]),v[:,1],z+v[:,2]+off],1)
    return w
bib=poly([(-.15,.585),(.15,.585),(.10,.40),(.045,.20),(-.045,.20),(-.10,.40)],8); P(plate(bib,.012,.004,warp=cw(-.002),rings=9),W,'torso',.75)
lp=poly([(.052,.165),(.120,.180),(.190,.36),(.262,.44),(.215,.545),(.135,.590),(.125,.42)],8)
P2(plate(lp,.026,.007,warp=cw(-.002),rings=7),RD,'torso',.85); 
P2(tube(cw(.026)(np.c_[spline([(.060,.172,0),(.128,.42,0),(.138,.585,0)],20)]),.0075,8),G,'torso',1.); P2(tube(cw(.022)(np.c_[spline([(.120,.182,0),(.190,.36,0),(.260,.44,0),(.215,.545,0),(.140,.588,0)],30)]),.0065,8),G,'torso',1.)
for pts in ([(.135,.24),(.165,.30),(.150,.345),(.128,.325),(.142,.300)],[(.170,.335),(.205,.40),(.190,.450),(.160,.435),(.172,.405)],[(.225,.45),(.205,.51),(.170,.535),(.155,.505),(.175,.490)]):
    P2(tube(cw(.028)(np.c_[spline([(*p,0) for p in pts],26)]),np.interp(np.linspace(0,1,26),[0,.5,1],[.0035,.0065,.004]),8),G,'torso',1.)
for y in (.25,.40+.09,.545): P(ell(cw(.016)(H([[0,y,0.]]))[0],(.013,.013,.010),14,8),S,'torso',1.)
P(Y([(.585,.13,.11),(.59,.155,.135),(.62,.165,.142),(.632,.158,.136),(.632,.12,.10)],48,2.4),G,'torso',1.)
P2(L(plate(poly([(0,0),(.12,-.02),(.165,.075),(.10,.125),(.0,.07)],6),.016,.005),(.075,.585,.085),rot('y',38)@rot('x',-14)),R_,'torso',.9)
P2(rbox((.19,.535,.20),(.10,.016,.012),.45,rot('z',-24)@rot('y',24)),C,'torso',.2,1.2)
# chest core: the sun
P(torus((0,0,0),.088,.088,.017,axis=(0,0,1),seg=56,k=10),G,'chest_core',1.); P(plate(star(18,.74)*.108,.010,.003,c=(0,0,-.012)),G,'chest_core',1.); P(ell((0,0,-.004),(.078,.078,.030),40,16),A_,'chest_core',.5,1.35)
P(plate(star(12,.50)*.052,.012,.003,c=(0,0,.016)),'#fff3b0','chest_core',.2,1.7)
for i in range(12): a=2*np.pi*i/12; P(ell((np.cos(a)*.088,np.sin(a)*.088,.018),(.008,)*3,10,6),W,'chest_core',.9)
# necklace: gold and cream beads that hang in a V on the chest
for i in range(26):
    a=2*np.pi*i/26; x=np.sin(a)*.205; q=(np.cos(a)+1)/2; y=.045-.115*q**1.6; z=np.cos(a)*(.165 if np.cos(a)>0 else .150)+ .050*q; big=1+.35*q
    P(ell((x,y,z),(.0205*big,)*3,16,10),W if i%2 else G,'beads',.9 if i%2 else 1.)
# backpack: jet pack with a rolled sarape on top
P(rbox((0,-.01,.0),(.46,.40,.20),.35,None,4),W,'backpack',.75); P(rbox((0,-.03,-.095),(.26,.26,.05),.4,None,3),RD,'backpack',.85); P(torus((0,-.03,-.118),.080,.080,.012,axis=(0,0,1),seg=40,k=8),G,'backpack',1.); P(ell((0,-.03,-.118),(.066,.066,.022),28,10),C,'backpack',.2,1.3)
v,f,rw,sg=loft([(t,r,r) for t in np.linspace(0,.62,26) for r in ([.03] if t==0 or t>=.62 else [.078+.004*np.sin(t*90)])],seg=28,p0=(-.31,.225,-.02),p1=(.69,.225,-.02),u=(0,0,1)); P((v,f),[SR[(i//sg)//2%5] if i<rw*sg else G for i in range(len(f))],'backpack',.45)
for x in (-.15,.15): P(torus((x,.225,-.02),.086,.086,.012,axis=(1,0,0),u=(0,1,0),seg=32,k=8),B,'backpack',.5); P(ell((x,.27,.055),(.016,)*3,12,8),G,'backpack',1.)
P(Y([(.13,.03,.03),(.12,.075,.075),(.08,.098,.098),(-.10,.104,.104),(-.13,.088,.088),(-.15,.090,.090),(-.24,.125,.125),(-.246,.115,.115),(-.17,.05,.05)],36,2.),S,'thruster_@',1.)
for y,c_ in ((.05,G),(-.06,R_),(-.24,G)): P(torus((0,y,0),.104 if y>-.2 else .122,.104 if y>-.2 else .122,.011,seg=36,k=8),c_,'thruster_@',1.)
P(ell((0,-.215,0),(.088,.02,.088),24,8),'#ff7a1c','thruster_@',.1,2.4)
P(plate(poly([(0,.08),(.13,.02),(.17,-.10),(.05,-.06),(0,-.10)],5),.014,.004,c=(.09,.0,-.007)),R_,'thruster_@',.9)
# ------------------------------------------------ neck + head
P(Y([(-.03,.082,.080),(.10,.074,.072)],28,2.),K,'neck',.5)
for i in range(3): P(torus((0,.012+.03*i,0),.082,.079,.009,seg=36,k=8),S if i%2==0 else G,'neck',1.)
P(Y([(.0,.075,.075,.085,.06),(.03,.125,.125,.120,.10),(.09,.158,.158,.122,.135),(.18,.168,.168,.120,.150),(.27,.160,.160,.110,.145),(.33,.13,.13,.09,.12),(.35,.07,.07,.05,.07)],56,2.3),HR,'head',.72)      # helmet shell = his dark hair colour
fp=[(-.030,.045,.045,.120,.02),(-.026,.062,.062,.138,.03),(.0,.086,.086,.157,.05),(.045,.112,.112,.168,.05),(.10,.132,.132,.171,.05),(.115,.134,.134,.169,.05)]
P(Y(fp,56,2.5),W,'head',.85)                                                                                        # jaw plate
P(Y([(.225,.150,.150,.166,.05),(.232,.156,.156,.172,.05),(.262,.156,.156,.170,.05),(.30,.146,.146,.156,.05),(.33,.12,.12,.12,.05)],56,2.5),R_,'head',.9)     # brow plate
P(torus((0,.229,.0),.156,.170,.0065,seg=64,k=8,n=2.5),G,'head',1.)
P2(plate(poly([(.0,.0),(.055,.012),(.040,.10),(.012,.13),(-.012,.05)],6),.016,.005,c=(.108,-.012,.095),R=rot('y',42),dome=.006),W,'head',.85)                      # cheek guards
P(plate(poly([(-.020,.052),(.020,.052),(.012,.108),(-.012,.108)],5),.020,.007,c=(0,0,.158)),W,'head',.85)                                                       # nose guard
P(plate(poly([(-.040,-.004),(.040,-.004),(.026,-.034),(-.026,-.034)],5),.016,.005,c=(0,.0,.134),R=rot('x',14)),G,'head',1.)
mu=spline([(.006,.052,.186),(.050,.046,.180),(.098,.034,.150),(.140,.062,.112),(.150,.108,.092),(.128,.122,.092)],34); rr=np.interp(np.linspace(0,1,34),[0,.22,.5,.8,1],[.012,.019,.014,.008,.003])
P2(tube(mu,rr,14),HR,'head',.95); P2(tube(mu[24:]*[1.0,1.0,1.0],rr[24:]*1.35,12),G,'head',1.)
# collar-length wavy hair as steel plates
for i,a in enumerate((78,108,140,180)):
    for sx in ((1,-1) if a!=180 else (1,)):
        d=H([np.sin(np.radians(a))*sx,0,np.cos(np.radians(a))]); base=H([0,.17,-.01])+d*[.160,0,.150]; Rr=rot('y',a*sx)
        for q,(x0,w_) in enumerate(((-.026,.020),(.0,.024),(.026,.020))):
            pts=[base+Rr@H([x0+.010*np.sin(t*5+q),-.24*t,.012*np.sin(t*7+q*1.3)+.045*t**2]) for t in np.linspace(0,1,14)]
            P(tube(pts,w_*np.interp(np.linspace(0,1,14),[0,.3,.8,1],[.8,1.05,.85,.2]),10),HR,'head',.95)
# ears
P(loft([(-.02,.03,.03),(-.012,.050,.050),(.012,.056,.056),(.020,.046,.046),(.022,.02,.02)],seg=32,p0=(0,0,0),p1=(1,0,0),u=(0,0,1))[:2],R_,'ear_@',.9); P(torus((.016,0,0),.046,.046,.007,axis=(1,0,0),u=(0,1,0),seg=32,k=8),G,'ear_@',1.); P(ell((.022,0,0),(.010,.026,.026),20,10),C,'ear_@',.2,1.4)
P(plate(poly([(-.018,0),(.018,0),(.006,.15),(-.004,.15)],5),.010,.003,c=(.012,.035,-.012),R=rot('x',-20)@rot('y',90)),G,'ear_@',1.)
# sombrero
th=np.linspace(0,2*np.pi,96,endpoint=False)
def br(q,off): r=.175+.375*q; y=.030-.060*np.sin(q*np.pi*.62)+.120*q**3+off; return np.stack([np.cos(th)*r,np.full(96,y),np.sin(th)*r*.98-.01],1)
B1=[br(q,0) for q in np.linspace(0,1,14)]; B2=[br(q,.016) for q in np.linspace(1,0,14)]; v,f,_=grid(H(B1+B2),cap0=False,cap1=False); f=orient(v,f)
cc=[]; 
for i in range(len(f)): r_=i//96; cc.append(R_ if (r_<27 and r_>13 and 2<=(r_-14)<4) else W)
P((v,f),cc,'crest_V',.62)
def ring(q,off,r,col,gl,gw=0.,amp=0.,fr=0):
    y=br(q,off)[0,1]; R0=.175+.375*q; t=np.linspace(0,2*np.pi,193)[:-1]; o=amp*np.abs(((t*fr/np.pi)%2)-1)
    v,f,_=grid(H([np.stack([np.cos(t)*(R0+o+np.cos(a)*r),y+np.sin(a)*r+0*t,np.sin(t)*(R0+o+np.cos(a)*r)*.98-.01],1) for a in np.linspace(0,2*np.pi,8)]),cap0=False,cap1=False); P((v,orient(v,f)),col,'crest_V',gl,gw)
ring(1.0,.008,.016,G,1.); ring(.80,.018,.0045,G,1.); ring(.90,.018,.0045,R_,.9,amp=.020,fr=36); ring(.30,.018,.0045,G,1.); ring(.62,-.005,.0055,C,.1,1.5)
for i in range(28): a=2*np.pi*i/28; p=br(.99,.028)[0]; P(ell((np.cos(a)*.546,p[1],np.sin(a)*.535-.01),(.0095,)*3,10,6),W,'crest_V',.9)
P(Y([(.02,.165,.165),(.03,.176,.174),(.085,.170,.166),(.15,.148,.142),(.215,.122,.114),(.255,.098,.088),(.275,.060,.050),(.268,.02,.016)],56,2.1),W,'crest_V',.62)
P(Y([(.034,.168,.166),(.038,.182,.180),(.088,.177,.174),(.092,.16,.16)],64,2.1),R_,'crest_V',.9)
for y in (.036,.091): P(torus((0,y,0),.181 if y<.05 else .176,.179 if y<.05 else .173,.0065,seg=64,k=8,n=2.1),G,'crest_V',1.)
for i in range(16): a=2*np.pi*i/16; P(L(plate(star(4,.45)*.019,.008,.002),(np.sin(a)*.176,.064,np.cos(a)*.174),rot('y',np.degrees(a))),G,'crest_V',1.)
P(L(plate(star(16,.72)*.046,.014,.004,dome=.004),(0,.075,.172),rot('x',-8)),G,'crest_V',1.); P(L(ell((0,0,0),(.022,.022,.010),20,8),(0,.077,.190)),A_,'crest_V',.4,1.4)
# ------------------------------------------------ arms
Rz=rot('z',-34)
def shell(c,r,t0,col,gl,node):
    ph=np.linspace(0,t0,12); t=np.linspace(0,2*np.pi,56,endpoint=False); Q=[np.stack([np.sin(p)*np.cos(t)*r[0],np.full(56,np.cos(p)*r[1]),np.sin(p)*np.sin(t)*r[2]],1) for p in ph]; Q+=[q*.91 for q in Q[::-1]]
    v,f,_=grid(H(Q[::-1]),cap0=False,cap1=False); P(((v@Rz.T)+c,orient(v,f)),col,node,gl); q=H([0,np.cos(t0)*r[1]*.955,0])@Rz.T+c
    P(torus(q,np.sin(t0)*r[0]*.96,np.sin(t0)*r[2]*.96,.012,axis=Rz@[0,1,0],u=Rz@[1,0,0],seg=56,k=8),G,node,1.)
P(ell((0,0,0),(.115,.115,.115),28,16),K,'shoulder_@',.5); shell(H([.075,-.055,0]),(.185,.165,.185),1.70,W,.8,'shoulder_@'); shell(H([.045,.012,0]),(.205,.170,.208),1.40,R_,.92,'shoulder_@')
tp=H([.045,.012,0])+H([0,.170,0])@Rz.T; P(L(plate(star(16,.78)*.072,.014,.004,dome=.005),tp-H([0,.006,0]),Rz@rot('x',-90)),G,'shoulder_@',1.); P(L(ell((0,0,0),(.036,.036,.014),24,10),tp+Rz@H([0,.012,0]),Rz@rot('x',-90)),A_,'shoulder_@',.4,1.3)
for i in range(3): P(L(plate(poly([(-.018,0),(.018,0),(.012,.030),(-.012,.030)],4),.012,.003),H([.045,.012,0])+Rz@H([np.sin(.9)*.200,np.cos(.9)*.168,(i-1)*.075]),Rz@rot('z',-52)@rot('x',-90)),G,'shoulder_@',1.)
ua=H([.085,-.40,0]); un=nrm(ua)
P(loft([(.05,.05,.05),(.07,.075,.075),(.26,.070,.070),(.30,.055,.055)],seg=32,p0=(0,0,0),p1=un,u=(0,0,1))[:2],S,'upperarm_@',1.)
for t,c_ in ((.16,G),(.195,R_),(.23,G)): P(torus(un*t,.077,.077,.010,axis=un,u=(0,0,1),seg=36,k=8),c_,'upperarm_@',1.)
P(ell((0,0,0),(.083,.083,.083),24,14),K,'forearm_@',.5); P(loft([(0,.03,.03),(.006,.064,.064),(.022,.068,.068),(.030,.05,.05)],seg=32,p0=(.0,0,.062),p1=(.0,0,1.062),u=(1,0,0))[:2],G,'forearm_@',1.); P(ell((0,0,.090),(.034,.034,.014),20,10),A_,'forearm_@',.4,1.2)
fa=H([.055,-.40,0]); fn=nrm(fa); FR=np.stack([np.cross(-fn,[0,0,1]),-fn,H([0,0,1.])],1)
fpr,b=gr([(.045,.07,.07),(.050,.092,.092),(.09,.112,.110),(.17,.134,.130),(.25,.140,.134),(.262,.128,.122),(.264,.10,.10)],.205)
v,f,rw,sg=loft(fpr,seg=52,n=3.,p0=(0,0,0),p1=fn,u=(0,0,1)); P((v,f),[K if b*sg<=i<(b+1)*sg else R_ for i in range(len(f))],'forearm_@',.9)
P(loft([(.262,.10,.10),(.266,.146,.140),(.285,.158,.152),(.318,.158,.152),(.334,.146,.140),(.336,.10,.10)],seg=52,n=3.,p0=(0,0,0),p1=fn,u=(0,0,1))[:2],W,'forearm_@',.8); P(torus(fn*.262,.143,.137,.010,axis=fn,u=(0,0,1),seg=52,k=8,n=3.),G,'forearm_@',1.); P(torus(fn*.336,.143,.137,.010,axis=fn,u=(0,0,1),seg=52,k=8,n=3.),G,'forearm_@',1.)
P(L(rbox((0,0,0),(.022,.15,.014),.45),fn*.165+H([0,0,.130]),FR@rot('x',-8)),C,'forearm_@',.2,1.3)
for i in range(4): P(ell(fn*(.09+.045*i)+FR[:,0]*(.108+.010*i),(.012,)*3,12,8),S,'forearm_@',1.)
P(L(plate(poly([(-.035,0),(.035,0),(.0,.17)],6),.014,.004),fn*.10+FR[:,0]*.128,FR@rot('y',90)@rot('x',-22)),G,'forearm_@',1.)
# fist: a real closed fist, knuckles forward/down
P(rbox((.010,-.095,.0),(.120,.150,.190),.38,None,4),W,'fist_@',.8); P(torus((0,-.012,0),.074,.080,.014,seg=36,k=8),S,'fist_@',1.)
for i in range(4):
    z=.070-.047*i; r=.026-.0015*abs(i-1.2)
    P(rbox((.012,-.176,z),(.105,.052,.044),.42,None,3),W,'fist_@',.8); P(rbox((-.052,-.150,z),(.046,.088,.043),.42,None,3),W,'fist_@',.8); P(rbox((-.045,-.100,z),(.050,.040,.040),.42,None,2),S,'fist_@',.95); P(ell((.052,-.186,z),(.015,.015,.017),14,8),G,'fist_@',1.)
P(rbox((-.040,-.095,.098),(.060,.095,.046),.45,rot('x',12)@rot('z',-20),3),W,'fist_@',.8); P(rbox((-.068,-.142,.078),(.044,.060,.044),.45,rot('x',30),3),W,'fist_@',.8)
P(L(plate(star(16,.78)*.044,.012,.003,dome=.004),(.066,-.090,0),rot('y',90)),G,'fist_@',1.); P(ell((.080,-.090,0),(.008,.022,.022),18,8),C,'fist_@',.2,1.3)
# ------------------------------------------------ legs: charro trousers with a row of silver buttons, flared boots
P(ell((0,0,0),(.118,.118,.118),24,14),K,'thigh_@',.5)
tpv,b=gr([(-.545,.08,.09),(-.54,.105,.118),(-.50,.118,.130),(-.36,.140,.152),(-.20,.146,.158),(-.08,.132,.146),(-.05,.105,.12),(-.048,.07,.08)],-.44)
v,f,rw,sg=loft(tpv,seg=52,n=2.7,p0=(0,0,0),p1=(0,1,0)); P((v,f),[G if b*sg<=i<(b+1)*sg else T for i in range(len(f))],'thigh_@',.88)
sp=poly([(-.040,0),(.040,0),(.030,-.44),(-.030,-.44)],10); xr=lambda y:np.interp(y,[-.545,-.50,-.36,-.20,-.08,-.05],[.105,.118,.140,.146,.132,.105])
for q,c_,t in ((1.,G,.010),(.74,R_,.016)): P(L(plate(sp*[q,.96]-[0,.03*(1-q)],t,.003,rings=4,warp=lambda v:np.c_[v[:,2]+xr(v[:,1]-.075)-.004,v[:,1]-.075,-v[:,0]]),(0,0,0)),c_,'thigh_@',.95)
for i in range(7): y=-.115-.058*i; P(ell((xr(y)+.012,y,0),(.012,.016,.016),14,8),S,'thigh_@',1.)
P(ell((0,0,0),(.098,.098,.104),24,14),K,'shin_@',.5)
P(L(plate(poly([(-.075,.075),(.075,.075),(.092,-.02),(0,-.115),(-.092,-.02)],6),.036,.012,dome=.018),(0,.0,.088)),G,'shin_@',1.); P(L(plate(star(16,.74)*.040,.012,.003),(0,.0,.138)),W,'shin_@',.8); P(L(ell((0,0,0),(.020,.020,.010),18,8),(0,.0,.152)),A_,'shin_@',.4,1.3)
shv=[(-.47,.08,.09),(-.465,.100,.108),(-.40,.108,.116),(-.28,.128,.142),(-.16,.146,.156),(-.085,.142,.150),(-.075,.125,.132),(-.074,.08,.09)]; v,f,rw,sg=loft(gr(shv,-.33)[0],seg=52,n=2.7,p0=(0,0,0),p1=(0,1,0)); b=gr(shv,-.33)[1]
P((v,f),[K if b*sg<=i<(b+1)*sg else R_ for i in range(len(f))],'shin_@',.92); P(torus((0,-.080,0),.140,.148,.013,seg=52,k=8,n=2.7),G,'shin_@',1.); P(torus((0,-.462,0),.104,.112,.013,seg=52,k=8,n=2.7),G,'shin_@',1.)
for pts in ([(.0,-.30),(.045,-.25),(.060,-.19),(.030,-.165),(.018,-.195),(.036,-.21)],):
    for sx in (1,-1): P(tube([(x*sx,y,np.interp(y,[-.40,-.28,-.16,-.085],[.116,.142,.156,.150])*(1-(abs(x)/.146)**2.7)**(1/2.7)+.004) for x,y,_ in spline([(*p,0) for p in pts],28)],np.interp(np.linspace(0,1,28),[0,.5,1],[.004,.0075,.005]),8),G,'shin_@',1.)
P(L(rbox((0,0,0),(.05,.010,.010),.45),(0,-.375,.121)),C,'shin_@',.2,1.4); P(L(rbox((0,0,0),(.05,.010,.010),.45),(0,-.400,.119)),C,'shin_@',.2,1.4)
P(plate(poly([(0,0),(.07,-.03),(.10,-.20),(.02,-.12)],5),.014,.004,c=(.128,-.12,-.03),R=rot('y',60)),G,'shin_@',1.)
P(Y([(-.10,.085,.095),(-.05,.098,.104),(.02,.092,.098),(.06,.10,.105),(.085,.112,.118),(.092,.10,.105)],44,2.6),B,'foot_@',.75); P(torus((0,.088,0),.109,.115,.010,seg=44,k=8,n=2.6),G,'foot_@',1.)
def shoe(z0,z1,y0,y1,g,seg=30,toe=.45):
    Q=[]
    for z in np.r_[np.linspace(z0,.06,8),np.linspace(.085,z1,11)]:
        q=np.clip((z-.04)/(z1-.04),0,1); e=np.clip((z-z0)/.035,0,1)**.5; w=(.096+.010*np.sin(np.clip((z+.02)/.14,0,1)*np.pi))*(1-.93*q**2.6)*(.6+.4*e)+g; h=(y1-y0)*(1-toe*q**1.15); t=np.linspace(0,2*np.pi,seg,endpoint=False); c,s=sup(t,3.2)
        Q.append(np.stack([c*w,y0+(s*.5+.5)*h,np.full(seg,z)],1))
    v,f,_=grid(H(Q)); return v,orient(v,f)
P(shoe(-.125,.285,-.185,-.060,0),B,'foot_@',.75); P(shoe(-.140,.300,-.215,-.183,.010,toe=0),G,'foot_@',1.); v,f=shoe(.150,.292,-.186,-.066,.004); P((v,f),G,'foot_@',1.)
P(rbox((0,-.195,-.095),(.16,.055,.10),.25,None,3),K,'foot_@',.4); P(L(plate(star(16,.78)*.036,.012,.003,dome=.003),(0,-.055,.075),rot('x',-62)),G,'foot_@',1.)
P(torus((0,-.095,-.01),.108,.118,.011,seg=40,k=8,n=2.6),G,'foot_@',1.); P(plate(star(8,.5)*.046,.012,.003,c=(-.006,-.095,-.165),R=rot('y',90)),S,'foot_@',1.); P(tube([(0,-.095,-.115),(0,-.095,-.165)],.010),G,'foot_@',1.)
P(Y([(-.10,.055,.045),(-.095,.062,.052),(-.06,.050,.042),(-.03,.04,.035)],24,2.),S,'thruster_foot_@',1.); P(ell((0,-.092,0),(.045,.010,.037),18,6),'#ff7a1c','thruster_foot_@',.1,2.)
# visor: curved glass band for the LED eyes (UV.x>=2 marks it, eyes 0..1) and the LED mouth under the mustache
def patch(x0,x1,y0,y1,mk,nx=40,ny=10,g=.004):
    v=[];uv=[];f=[]
    for j in range(ny+1):
        for i in range(nx+1):
            x=x0+(x1-x0)*i/nx; y=y0+(y1-y0)*j/ny; ry=.17+y; rx=np.interp(ry,[-.03,.0,.045,.10,.17,.24],[.062,.086,.112,.132,.150,.152]); rz=np.interp(ry,[-.03,.0,.045,.10,.17,.24],[.138,.157,.168,.171,.166,.168]); z=rz*(1-min(.999,abs(x)/(rx+.012))**2.5)**(1/2.5)+g
            v.append((x,y,z)); uv.append((mk+i/nx,j/ny))
    for j in range(ny):
        for i in range(nx): a=j*(nx+1)+i; f.append((a,a+1,a+nx+2,a+nx+1))
    return H(v),H(f),H(uv)
# ------------------------------------------------ write
def name(n,s): return n.replace('@',s)
nodes=[];ix={}
def addn(n,s):
    par,off=PIV[n]; nn=name(n,s); sx=1 if s in('R','') else -1
    off=H(off,float)*[sx,1,1]; o=off*[-1,1,-1]; ix[nn]=len(nodes); nodes.append(dict(name=nn,translation=o.tolist())); 
    if par: nodes[ix[name(par,s)]].setdefault('children',[]).append(ix[nn])
for n in PIV:
    for s in (('R','L') if '@' in n else ('',)): addn(n,s)
buf=bytearray();BV=[];AC=[]
def acc(a,ct,ty,tgt,mm=False,norm=False):
    while len(buf)%4: buf.append(0)
    BV.append(dict(buffer=0,byteOffset=len(buf),byteLength=a.nbytes,target=tgt)); buf.extend(a.tobytes()); d=dict(bufferView=len(BV)-1,componentType=ct,count=len(a),type=ty)
    if mm: d['min']=a.min(0).tolist(); d['max']=a.max(0).tolist()
    if norm: d['normalized']=True
    AC.append(d); return len(AC)-1
FL=H([-1,1,-1.]); meshes=[]; tot=0; by={}
for p in k.p: by.setdefault(p['bone'],[]).append(p)
for n,ps in by.items():
    V=np.concatenate([p['v'] for p in ps])*FL; N=np.concatenate([p['n'] for p in ps])*FL; Ac=np.concatenate([p['a'] for p in ps]); T=[];o=0
    for p in ps: T.append(p['t']+o); o+=len(p['v'])
    T=np.concatenate(T); tot+=len(T)
    at=dict(POSITION=acc(V.astype(np.float32),5126,'VEC3',34962,True),NORMAL=acc(N.astype(np.float32),5126,'VEC3',34962),TEXCOORD_0=acc(Ac[:,3:5].astype(np.float32),5126,'VEC2',34962),COLOR_0=acc((np.c_[Ac[:,:3],np.ones(len(V))]*65535).astype(np.uint16),5123,'VEC4',34962,norm=True))
    pr=[dict(attributes=at,indices=acc(T.astype(np.uint32).ravel(),5125,'SCALAR',34963),material=0)]
    meshes.append(dict(name=n,primitives=pr)); nodes[ix[n]]['mesh']=len(meshes)-1
pr=[]
VV=[];UU=[];FF=[];o=0
for (x0,x1,y0,y1,mk) in ((-.146,.146,-.050,.052,0.),(-.058,.058,-.168,-.128,2.)):
    v,f,uv=patch(x0,x1,y0,y1,mk); VV.append(v);UU.append(uv);FF.append(f+o);o+=len(v)
v=np.concatenate(VV)*FL; f=np.concatenate(FF); t=np.concatenate([f[:,[0,1,2]],f[:,[0,2,3]]]); nn=v*[1,0,1]; nn/=np.linalg.norm(nn,axis=1,keepdims=True)
meshes.append(dict(name='visor',primitives=[dict(attributes=dict(POSITION=acc(v.astype(np.float32),5126,'VEC3',34962,True),NORMAL=acc(nn.astype(np.float32),5126,'VEC3',34962),TEXCOORD_0=acc(np.concatenate(UU).astype(np.float32),5126,'VEC2',34962)),indices=acc(t.astype(np.uint32).ravel(),5125,'SCALAR',34963),material=1)])); nodes[ix['visor']]['mesh']=len(meshes)-1; tot+=len(t)
nodes.append(dict(name='Suit',children=[ix['pelvis']]))
js=dict(asset=dict(version='2.0',generator='pillar_robots'),scene=0,scenes=[dict(nodes=[len(nodes)-1])],nodes=nodes,meshes=meshes,materials=[dict(name='robot'),dict(name='led')],accessors=AC,bufferViews=BV,buffers=[dict(byteLength=len(buf))])
j=json.dumps(js,separators=(',',':')).encode(); j+=b' '*(-len(j)%4); buf+=b'\0'*(-len(buf)%4)
open(sys.argv[1],'wb').write(struct.pack('<III',0x46546C67,2,28+len(j)+len(buf))+struct.pack('<II',len(j),0x4E4F534A)+j+struct.pack('<II',len(buf),0x004E4942)+bytes(buf)); print('suit',tot,'tris',len(meshes),'meshes')
