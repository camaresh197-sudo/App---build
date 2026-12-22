# GIANT ROBOT JEFF: a candy-pink super-robot cowboy. usage: python3 robot_jeff.py jeff_boss.glb OUT.glb
# groups (fly-in order in pillar.gd): 0 torso core, 1 jacket + heart, 2 arms, 3 hips + legs, 4 head + hat + rainbow wings
import sys,numpy as np
from shapes import *
from glbout import write
P='#ff35bd';PD='#b8126a';W='#f4efff';G='#ffc93a';GD='#c98a1a';K='#221a34';S='#a9b2d6';R='#ff2d55';C='#35d8ff';HP='#ff8fdc'
RB=['#ff2f4f','#ff8a1f','#ffd92e','#3ddc5b','#3b8dff','#9a4dff']
k=Kit(); MID={'hips','spine','chest','chest_up','neck','head','hat','jaw','shades'}
def A(vf,col,bone,grp,gloss=.6,glow=0.): k.add(vf[0],vf[1],col,bone,grp,gloss,glow)
def M(vf,col,bone,grp,gloss=.6,glow=0.):   # his left side + mirrored right side (bone given without .L)
    v,f=vf; mid=bone in MID; k.add(v,f,col,bone if mid else bone+'.L',grp,gloss,glow); k.add(v*[-1,1,1],f,col,bone if mid else bone+'.R',grp,gloss,glow,flip=True)
def lo(prof,col,bone,grp,gloss=.6,glow=None,mir=False,bands=None,**q):
    # loft with a colour (and glow) per ring band: bands = {band index: (colour, gloss, glow)}
    v,f,rows,seg=loft(prof,**q); n=len(f); cc=[col]*n; gg=np.full(n,gloss); gw=np.zeros(n)
    for b,(c2,g2,w2) in (bands or {}).items():
        for i in range(b*seg,(b+1)*seg): cc[i]=c2; gg[i]=g2; gw[i]=w2
    (M if mir else A)((v,f),cc,bone,grp,gg,gw)
def groove(rows,at,d=.006,w=.004):
    # adds a panel line (narrow ditch) to a profile at the given t; returns rows and the ditch band index
    ts=[r[0] for r in rows]; out=[]; band=None
    for i,r in enumerate(rows):
        out.append(r)
        if i+1<len(rows) and r[0]<at<rows[i+1][0]:
            q=(at-r[0])/(rows[i+1][0]-r[0]); m=[r[j]+(rows[i+1][j]-r[j])*q for j in range(1,len(r))]
            out+= [(at-w,*m),(at-w*.8,*[x-d for x in m]),(at+w*.8,*[x-d for x in m]),(at+w,*m)]; band=len(out)-3
    return out,band
# ---------------------------------------------------------------- grp 0: torso core
lo([(0,.10,.09),(.03,.135,.115),(.05,.135,.115)],K,'spine',0,.35,p0=(0,1.0,.0),p1=(0,2.0,0),seg=32)
for i,(y,rx,rz) in enumerate([(1.045,.150,.122),(1.092,.163,.128),(1.139,.180,.134)]):      # three belly rings, robot midriff
    lo([(0,rx-.02,rz-.02),(.004,rx-.004,rz-.004),(.012,rx,rz),(.030,rx,rz),(.038,rx-.004,rz-.004),(.042,rx-.02,rz-.02)],S,'spine',0,.95,p0=(0,y-.021,.004),p1=(0,y+.979,.004),seg=44,n=2.6)
    A(torus((0,y+.0235,.004),rx-.016,rz-.016,.0055,seg=44,k=6,n=2.6),C,'spine',0,.1,1.5)
prof=[(1.165,.150,.150,.115,.105),(1.170,.176,.176,.137,.125),(1.185,.186,.186,.148,.135),(1.23,.206,.206,.162,.150),(1.31,.246,.246,.183,.172),(1.385,.272,.272,.186,.180),(1.45,.266,.266,.160,.168),(1.50,.225,.225,.118,.140),(1.525,.17,.17,.09,.11),(1.53,.13,.13,.07,.09)]
pr,b=groove(prof,1.262); pr,b2=groove(pr,1.475)
lo([(r[0],*r[1:]) for r in pr],P,'chest',0,.85,p0=(0,0,.0),p1=(0,1,0),seg=64,n=2.9,bands={b:(K,.2,0.),b2:(K,.2,0.)})
A(torus((0,1.170,.004),.178,.138,.013,seg=64,k=8,n=2.9),G,'chest',0,.95)
lo([(0,.075,.07),(.012,.082,.077),(.10,.066,.064)],K,'neck',0,.4,p0=(0,1.50,0),p1=(0,2.5,0),seg=28)
for y in (1.545,1.575,1.605): A(torus((0,y,0),.074,.071,.008,seg=32,k=6),G if y==1.575 else S,'neck',0,.95)
# back: reactor pack + two big rockets
A(rbox((0,1.36,-.235),(.30,.27,.15),.35),W,'chest',0,.7); A(rbox((0,1.36,-.315),(.20,.17,.03),.4),K,'chest',0,.4)
for i in range(4): A(rbox((0,1.30+.04*i,-.334),(.15,.014,.014),.45),C,'chest',0,.1,1.4)
M(loft([(0,.034,.034),(.02,.062,.062),(.06,.078,.078),(.20,.082,.082),(.24,.07,.07),(.265,.072,.072),(.33,.098,.098),(.336,.09,.09),(.29,.05,.05)],seg=32,p0=(.155,1.52,-.27),p1=(.175,.525,-.30))[:2],S,'chest',0,1.)
M(torus((.162,1.27,-.277),.083,.083,.010,seg=32,k=8),G,'chest',0,.95); M(torus((.162,1.42,-.273),.080,.080,.008,seg=32,k=8),P,'chest',0,.8)
M(ell((.1655,1.195,-.282),(.066,.02,.066),24,8),'#ff8a1f','chest',0,.1,2.2)
# ---------------------------------------------------------------- grp 1: jacket, lapels, heart reactor
def chestwarp(z0=.0):   # bends a flat plate round the chest barrel
    def w(v):
        v=v.copy(); a=v[:,0]/.235; r=v[:,2]; y=v[:,1]
        rad=np.interp(y,[1.17,1.23,1.31,1.385,1.45,1.50],[.140,.160,.182,.186,.160,.12])+z0
        return np.stack([np.sin(a)*(.262+r+z0),y,np.cos(a)*(rad+r)],1)
    return w
lap=poly([(.028,1.20),(.060,1.19),(.118,1.215),(.205,1.40),(.190,1.468),(.120,1.500),(.078,1.485),(.110,1.40)],6)
M(plate(lap,.020,.006,warp=chestwarp(-.004)),W,'chest',1,.75)
lap2=poly([(.040,1.212),(.058,1.205),(.103,1.226),(.182,1.40),(.170,1.452),(.120,1.478),(.106,1.470),(.132,1.402)],6)
M(plate(lap2,.026,.004,warp=chestwarp(-.004)),HP,'chest',1,.8)
for (x,y) in ((.075,1.235),(.112,1.29),(.148,1.36),(.158,1.43)):
    q=chestwarp(-.004)(np.array([[x,y,.028]]))[0]; M(ell(q,(.010,.010,.010),14,8),G,'chest',1,1.)
H=heart(); Hc=(0,1.352,.176)
A(plate(H*.108,.034,.012,c=Hc,dome=.006),G,'chest',1,1.)
A(plate(H*.088,.040,.006,c=Hc,dome=.0),K,'chest',1,.3)
A(plate(H*.078,.044,.010,c=Hc,dome=.026,rings=8),R,'chest',1,.55,1.25)
A(ell((-.030,1.383,.236),(.014,.009,.006),14,8,R=rot('z',30)),'#ffffff','chest',1,.2,1.6)
A(plate(star(5,.45)*.03,.012,.003,c=(0,1.47,.140),R=rot('x',-32),dome=.004),G,'chest',1,1.)
# popped collar
col=poly([(0,0),(.10,.0),(.125,.075),(.085,.115),(.012,.06)],6)
M(plate(col,.012,.004,c=(.060,1.495,.075),R=rot('y',42)@rot('x',-8)@rot('z',-6)),P,'chest_up',1,.8)
M(plate(col*.8+[.012,.006],.016,.003,c=(.060,1.495,.075),R=rot('y',42)@rot('x',-8)@rot('z',-6)),G,'chest_up',1,.95)
# ---------------------------------------------------------------- grp 2: arms
SH=np.array([.27,1.5,0]);EL=np.array([.47,1.22,0]);HA=np.array([.64,.97,.03]); da=nrm(EL-SH); db=nrm(HA-EL); out=nrm(np.array([da[1]*-1,da[0],0])*-1); out=np.array([.814,.581,0.])
M(ell(SH,(.088,.088,.088),28,16),K,'upperarm',2,.5)
# pauldron: three stacked shells, flat enough to leave the face free
def shell(c,r,th0,col,gl,R,edge=G):
    ph=np.linspace(0,th0,12); th=np.linspace(0,2*np.pi,48,endpoint=False); Pt=[]
    for p in ph: Pt.append(np.stack([np.sin(p)*np.cos(th)*r[0],np.full(48,np.cos(p)*r[1]),np.sin(p)*np.sin(th)*r[2]],1))
    ri=.90; 
    for p in ph[::-1]: Pt.append(np.stack([np.sin(p)*np.cos(th)*r[0]*ri,np.full(48,np.cos(p)*r[1]*ri),np.sin(p)*np.sin(th)*r[2]*ri],1))
    v,f,_=grid(np.array(Pt[::-1]),cap0=False,cap1=False); f=orient(v,f); v=v@R.T+c; M((v,f),col,'upperarm',2,gl)
    q=np.array([0,np.cos(th0)*r[1]*.955,0])@R.T+c; M(torus(q,np.sin(th0)*r[0]*.96,np.sin(th0)*r[2]*.96,.0115,axis=R@np.array([0,1,0]),u=R@np.array([1,0,0]),seg=48,k=8),edge,'upperarm',2,1.)
Rz=rot('z',-38); shell(SH+[.078,-.050,0],(.138,.122,.138),1.85,W,.75,Rz); shell(SH+[.050,.004,0],(.170,.140,.172),1.42,P,.9,Rz)
top=SH+np.array([.050,.002,0])+np.array([0,.142,0])@Rz.T
M(plate(H*.050,.016,.005,c=top+[-.002,-.004,0],R=Rz@rot('x',-90),dome=.008),G,'upperarm',2,1.); M(plate(H*.036,.024,.004,c=top+[-.002,-.004,0],R=Rz@rot('x',-90),dome=.010),R,'upperarm',2,.5,1.0)
for i in range(3):   # swept gold fins on the shoulder
    b0=SH+np.array([.14+.018*i,.075-.05*i,-.055]); fin=poly([(0,0),(.055,.0),(.15-.02*i,.12-.02*i),(.075,.07)],5)
    M(plate(fin,.014,.004,c=b0,R=rot('y',28)@rot('z',4-22*i)),G,'upperarm',2,1.)
u0=SH+da*.09
lo([(0,.05,.05),(.02,.060,.060),(.15,.056,.056),(.17,.045,.045)],S,'upperarm',2,1.,mir=True,p0=u0,p1=u0+da,u=(0,0,1),seg=28)
for t in (.05,.085,.12): M(torus(u0+da*t,.061,.061,.008,axis=da,u=(0,0,1),seg=32,k=8),P if t==.085 else G,'upperarm',2,.95)
M(ell(EL,(.064,.064,.064),24,14),K,'forearm',2,.5)
M(loft([(0,.02,.02),(.004,.05,.05),(.018,.054,.054),(.024,.046,.046)],seg=28,p0=EL+[0,0,.05],p1=EL+[0,0,1.05],u=(1,0,0))[:2],G,'forearm',2,1.); M(ell(EL+[0,0,.074],(.028,.028,.012),20,10),R,'forearm',2,.5,1.)
f0=EL+db*.035; pf=[(0,.055,.055),(.004,.070,.070),(.03,.084,.084),(.09,.102,.100),(.16,.110,.106),(.205,.106,.102),(.215,.098,.095),(.217,.08,.08)]
pf,b=groove(pf,.125,.007,.004); lo(pf,P,'forearm',2,.9,mir=True,p0=f0,p1=f0+db,u=(0,0,1),seg=48,n=2.8,bands={b:(K,.2,0)})
for sgn,cc in ((1,'#3b8dff'),(-1,G)):   # his two wristbands: blue left, gold right
    v,f=torus(f0+db*.200,.112,.108,.017,axis=db,u=(0,0,1),seg=48,k=10,n=2.8)
    k.add(v*[sgn,1,1],f,cc,'forearm.L' if sgn>0 else 'forearm.R',2,1.,flip=sgn<0)
oa=nrm(np.cross(db,[0,0,1])); oa=oa if oa[0]>0 else -oa
fr=np.stack([oa,db*-1,np.cross(oa,-db)],1)
for i in range(7):   # metal cowboy fringe down the outside of the forearm
    L=.085-.004*abs(i-3); c0=f0+db*(.035+.024*i)+oa*(.083+.0035*min(i,4)); fn=poly([(-.0,.010),(-.0,-.010),(L*.6,-.034),(L,-.052),(L*.62,-.012)],4)
    M(plate(fn,.008,.003,c=c0-fr[:,2]*.004,R=fr),W if i%2 else HP,'forearm',2,.8)
M(plate(H*.040,.016,.005,c=f0+db*.075+[0,0,.090],R=np.stack([np.cross(-db,[0,0,1]),-db,np.array([0,0,1.])],1),dome=.006),G,'forearm',2,1.)
M(plate(H*.028,.024,.004,c=f0+db*.075+[0,0,.090],R=np.stack([np.cross(-db,[0,0,1]),-db,np.array([0,0,1.])],1),dome=.006),R,'forearm',2,.5,1.)
# hand: palm + jointed fingers on Jeff's finger bones
FJ={'index':[(.702,.838,.079),(.700,.802,.081),(.688,.797,.076)],'middle':[(.715,.844,.048),(.706,.799,.044),(.695,.795,.037)],'ring':[(.720,.842,.022),(.714,.810,.014),(.697,.810,.008)],'pinky':[(.715,.851,-.004),(.726,.810,-.027),(.711,.820,-.021)],'thumb':[(.630,.929,.055),(.633,.889,.083),(.634,.849,.091)]}
pc=(HA+np.array([.71,.845,.034]))/2; pd=nrm(np.array([.71,.845,.034])-HA); pn=nrm(np.cross(pd,[0,0,1])); pn=pn if pn[0]>0 else -pn; HR=np.stack([pn,-pd,np.cross(pn,-pd)],1)
M(rbox(pc,(.084,.160,.140),.45,HR,4),W,'hand',2,.8); M(rbox(pc+pn*.043,(.024,.115,.108),.45,HR,3),P,'hand',2,.9); M(plate(H*.030,.010,.004,c=pc+pn*.054,R=np.stack([np.cross(-pd,pn),-pd,pn],1),dome=.004),G,'hand',2,1.)
M(torus(HA-db*.012,.066,.066,.013,axis=db,u=(0,0,1),seg=36,k=8),S,'hand',2,1.)
for nme,js in FJ.items():
    js=np.array(js); tip=js[2]+nrm(js[2]-js[1]+[-.004,-.001,0])*.026; r0=.0215 if nme!='pinky' else .0180
    if nme=='thumb': r0=.023; tip=js[2]+nrm(js[2]-js[1])*.022
    ends=[(js[0],js[1]),(js[1],js[2]),(js[2],tip)]
    for i,(a,b) in enumerate(ends):
        d=nrm(b-a); L=np.linalg.norm(b-a); r=r0*(1-.09*i)
        M(loft([(-.006,r*.6,r*.6),(0,r*.95,r*.95),(.004,r,r),(max(L-.004,.006),r,r),(max(L,.010),r*.94,r*.94),(max(L,.010)+.006,r*.55,r*.55)],seg=16,p0=a,p1=a+d,u=(0,0,1),n=2.6)[:2],W if i<2 else G,f'{nme}.{i+1}',2,.85)
        M(ell(a,(r*1.10,)*3,14,8),K if i else G,f'{nme}.{i+1}',2,.6)
# ---------------------------------------------------------------- grp 3: gold shorts, belt, boots
lo([(.835,.09,.09,.075,.075),(.845,.14,.14,.105,.12),(.87,.178,.178,.130,.150),(.93,.196,.196,.142,.160),(.985,.186,.186,.136,.146),(1.015,.168,.168,.126,.130),(1.02,.15,.15,.11,.11)],G,'hips',3,1.,p0=(0,0,0),p1=(0,1,0),seg=56,n=2.7)
A(torus((0,1.012,0),.178,.136,.020,seg=64,k=10,n=2.7),K,'hips',3,.5); 
for i in range(12):
    a=2*np.pi*(i+.5)/12; c,s=sup(np.array([a]),2.7); A(ell((c[0]*.199,1.012,s[0]*.157),(.010,.010,.010),12,8),G,'hips',3,1.)
A(plate(H*.066,.022,.007,c=(0,1.010,.145),dome=.008),G,'hips',3,1.); A(plate(H*.046,.030,.005,c=(0,1.010,.145),dome=.008),R,'hips',3,.5,1.1)
hipp=poly([(-.075,.05),(.075,.05),(.092,-.085),(.0,-.150),(-.092,-.085)],7)
def hipw(v): v=v.copy(); a=v[:,0]/.13; return np.stack([np.cos(a)*(.135+v[:,2])-.135+0,v[:,1],np.sin(a)*(.135+v[:,2])],1)
M(plate(hipp,.024,.007,c=(.196,.945,0),R=rot('z',12),warp=lambda v:hipw(v)@np.diag([1,1,1])),P,'hips',3,.9)
M(plate(hipp*.74,.032,.004,c=(.196,.945,0),R=rot('z',12),warp=hipw),W,'hips',3,.8); M(plate(star(5,.45)*.030,.010,.003,c=(.229,.930,0),R=rot('z',12)@rot('y',90),dome=.004),G,'hips',3,1.)
M(ell((.12,.90,0),(.082,.082,.082),24,14),K,'thigh',3,.5)
lo([(.835,.05,.05),(.83,.078,.086),(.80,.102,.114),(.71,.113,.128),(.61,.102,.116),(.565,.092,.102),(.56,.06,.07)],P,'thigh',3,.9,mir=True,p0=(.125,0,.004),p1=(.125,1,.004),seg=44,n=2.5)
M(torus((.125,.822,.004),.092,.102,.015,seg=44,k=8,n=2.5),W,'thigh',3,.8); M(torus((.125,.792,.004),.104,.116,.007,seg=44,k=6,n=2.5),'#ff9ad2','thigh',3,.2,.9)
M(ell((.12,.52,.0),(.078,.078,.078),24,12),K,'shin',3,.5)
kn=poly([(-.050,.045),(.050,.045),(.062,-.01),(.0,-.075),(-.062,-.01)],6)
M(plate(kn*1.2,.030,.010,c=(.12,.532,.076),dome=.016),G,'shin',3,1.); M(plate(H*.026,.012,.004,c=(.12,.534,.118),dome=.005),R,'shin',3,.5,1.)
shp=[(.492,.05,.055),(.488,.082,.090),(.470,.094,.104),(.40,.108,.120),(.33,.106,.116),(.25,.090,.096),(.215,.084,.090)]
shp,b=groove(shp[::-1],.29,.006,.004); lo(shp,P,'shin',3,.9,mir=True,p0=(.12,0,.0),p1=(.12,1,0),seg=44,n=2.6,bands={b:(K,.2,0)})
M(torus((.12,.478,0),.094,.104,.014,seg=44,k=8,n=2.6),W,'shin',3,.8)
M(plate(H*.060,.016,.005,c=(.12,.375,.110),R=rot('x',4),dome=.006),W,'shin',3,.85)
# boots: white cowboy boots, gold toe + sole + spur
lo([(.075,.070,.085),(.10,.083,.098),(.14,.087,.097),(.20,.092,.100),(.275,.106,.114),(.283,.102,.108),(.283,.07,.07)],W,'foot',3,.8,mir=True,p0=(.12,0,-.004),p1=(.12,1,-.004),seg=40,n=2.5)
M(torus((.12,.279,-.004),.105,.113,.010,seg=40,k=8,n=2.5),G,'foot',3,1.); M(plate(star(5,.45)*.030,.010,.003,c=(.12,.205,.094),dome=.004),G,'foot',3,1.)
def shoe(y0,y1,g,z0=-.098,z1=.250,toe=.35):
    zz=np.r_[np.linspace(z0,.10,9),np.linspace(.125,z1,9)]; rows=[]
    for i,z in enumerate(zz):
        q=np.clip((z-.07)/(z1-.07),0,1); w=(.083+.009*np.sin(np.clip((z+.02)/.12,0,1)*np.pi))*(1-q**2.4*(1-.18))+g; h=y1-(y1-y0)*(.0+toe*q**1.2); e=np.clip((z-z0)/.03,0,1)**.5; w*=.55+.45*e
        rows.append((z,w,w,h-y0+0,0.0)); 
    return rows
def shoeloft(rows,y0,col,bone,gl,seg=28):
    P=[]
    for z,w,_,h,_2 in rows:
        th=np.linspace(0,2*np.pi,seg,endpoint=False); c,s=sup(th,3.2); P.append(np.stack([.12+c*w,y0+(s*.5+.5)*h,np.full(seg,z)],1))
    v,f,_=grid(np.array(P)); M((v,orient(v,f)),col,bone,3,gl)
shoeloft(shoe(.028,.125,0,z1=.12),.028,W,'foot',.8); shoeloft([r for r in shoe(.028,.125,.001)if r[0]>=.085],.028,G,'toe',1.)
shoeloft([(z,w+.010,0,.024,0) for z,w,_,h,_2 in shoe(.0,.1,0,z0=-.112,z1=.13)],.004,GD,'foot',1.); shoeloft([(z,w+.010,0,.024,0) for z,w,_,h,_2 in shoe(.0,.1,0,z1=.262)if z>=.085],.004,GD,'toe',1.)
M(torus((.12,.090,-.02),.095,.098,.009,axis=(0,1,.12),seg=36,k=8),G,'foot',3,1.)
M(plate(star(8,.55)*.036,.010,.003,c=(.125,.085,-.145),R=rot('y',90)),G,'foot',3,1.); M(tube([(.12,.085,-.105),(.12,.085,-.145)],.009),S,'foot',3,1.)
# ---------------------------------------------------------------- grp 4: head, hat, rainbow wings
HS=1.34; hc=np.array([0,1.700,0.]); hz=lambda v:(np.asarray(v,float)-hc)*HS+hc+np.array([0,.0,.012])
def HA_(vf,col,bone,gloss=.6,glow=0.): A((hz(vf[0]),vf[1]),col,bone,4,gloss,glow)
def HM(vf,col,bone,gloss=.6,glow=0.):
    v,f=hz(vf[0]),vf[1]; k.add(v,f,col,bone,4,gloss,glow); k.add(v*[-1,1,1],f,col,bone,4,gloss,glow,flip=True)
def hl(prof,col,bone,gl,n=2.3,seg=48,glow=0.,bands=None):
    v,f,rows,sg=loft(prof,seg=seg,n=n,p0=(0,0,0),p1=(0,1,0)); cc=[col]*len(f); HA_((v,f),cc,bone,gl,glow)
hl([(1.757,.050,.050,.070,.060),(1.760,.070,.070,.088,.080),(1.775,.080,.080,.100,.088),(1.805,.086,.086,.103,.094),(1.85,.088,.088,.098,.098),(1.90,.084,.084,.094,.096),(1.95,.070,.070,.080,.082),(1.965,.05,.05,.06,.06)],W,'head',.8)
hl([(1.70,.045,.045,.030,.075),(1.72,.062,.062,.035,.090),(1.775,.0915,.0915,.040,.101),(1.85,.0935,.0935,.045,.106),(1.92,.088,.088,.040,.102),(1.955,.07,.07,.03,.085)],P,'head',.9)      # pink helmet back half
hl([(1.690,.030,.030,.075,.020),(1.693,.040,.040,.090,.03),(1.705,.052,.052,.101,.04),(1.735,.066,.066,.100,.05),(1.752,.070,.070,.094,.05),(1.754,.060,.060,.084,.05)],W,'jaw',.8)             # jaw
HA_(rbox((0,1.755,.064),(.086,.030,.050),.4),'#12081c','head',.1)       # mouth cave
HA_(rbox((0,1.764,.083),(.070,.013,.022),.35),'#ffffff','head',.3,.9); HA_(rbox((0,1.748,.080),(.064,.013,.022),.35),'#ffffff','jaw',.3,.9)
for i in range(-3,4):
    if i%2: continue
for x in (-.021,0,.021): HA_(rbox((x,1.764,.0935),(.0022,.014,.003),.3),K,'head',.1); HA_(rbox((x,1.748,.0905),(.0022,.014,.003),.3),K,'jaw',.1)
HA_(plate(poly([(-.016,0),(.016,0),(.010,-.018),(-.010,-.018)],4),.010,.004,c=(0,1.722,.094),R=rot('x',8)),G,'jaw',1.)      # chin tab
HM(plate(poly([(.034,1.800),(.074,1.812),(.080,1.785),(.058,1.768),(.036,1.779)],5)-[0,0],.007,.003,c=(0,0,.085),R=np.eye(3),warp=lambda v:np.c_[v[:,0],v[:,1],v[:,2]-7.0*np.maximum(v[:,0]-.028,0)**2]),HP,'head',.9)
HA_(plate(poly([(-.011,1.785),(.011,1.785),(.0065,1.835),(-.0065,1.835)],5),.017,.006,c=(0,0,.094)),W,'head',.8)                    # nose
mu=spline([(.004,1.776,.115),(.030,1.774,.114),(.058,1.763,.100),(.080,1.772,.082),(.088,1.795,.070),(.078,1.806,.066)],30); rr=np.interp(np.linspace(0,1,30),[0,.2,.5,.8,1],[.008,.0115,.0085,.005,.002])
HM(tube(mu,rr,12),G,'head',1.)
# his pink butt-cheek glasses, now two glowing lamps in gold rims
for sx in (1,-1):
    c0=np.array([.0455*sx,1.838,.098]); Rg=rot('y',14*sx)
    k.add(*[hz(torus(c0,.040,.034,.0052,axis=Rg@[0,0,1],u=Rg@[1,0,0],seg=48,k=8)[0]),torus(c0,.040,.034,.0052,axis=Rg@[0,0,1],u=Rg@[1,0,0],seg=48,k=8)[1]],G,'shades',4,1.)
    for cx in (-.0165,.0165):
        v,f=ell((0,0,0),(.0215,.0300,.0170),24,16); v=(v+[cx,-.001,.001])@Rg.T+c0; k.add(hz(v),f,'#ff5fb0','shades',4,.75,.55)
HA_(tube([(-.012,1.846,.110),(0,1.850,.113),(.012,1.846,.110)],.0045),G,'shades',1.); HM(tube([(.084,1.842,.086),(.096,1.840,.03),(.097,1.836,-.01)],.0045),G,'shades',1.)
HM(tube(spline([(.018,1.880,.110),(.045,1.892,.106),(.078,1.880,.088)],12),np.interp(np.linspace(0,1,12),[0,.4,1],[.004,.0065,.003]),8),G,'head',1.)  # brows
HM(loft([(0,.012,.012),(.003,.026,.026),(.014,.028,.028),(.018,.020,.020)],seg=28,p0=(.088,1.815,-.008),p1=(1.088,1.815,-.008),u=(0,0,1))[:2],G,'head',1.); HM(ell((.107,1.815,-.008),(.006,.014,.014),18,10),C,'head',.2,1.5)
HM(tube([(.100,1.83,-.012),(.118,1.90,-.030),(.126,1.955,-.045)],[.006,.0035,.002],8),S,'head',1.); HM(ell((.126,1.96,-.046),(.009,)*3,14,8),C,'head',.2,1.8)
# platinum mullet: overlapping metal plates
for i,a in enumerate((-62,-31,0,31,62)):
    st=poly([(-.030,.02),(.030,.02),(.027,-.055),(.012,-.075),(-.012,-.075),(-.027,-.055)],5); Ra=rot('y',180+a)
    d=np.array([np.sin(np.radians(180+a)),0,np.cos(np.radians(180+a))]); 
    HA_(plate(st,.012,.004,c=np.array([0,1.765,-.012])+d*[.088,0,.092],R=Ra@rot('x',10),dome=.004),'#fff0c0','mullet.1',1.)
    HA_(plate(st*[.92,1.],.012,.004,c=np.array([0,1.712,-.012])+d*[.094,0,.100],R=Ra@rot('x',16),dome=.004),'#ffe08a','mullet.2',1.)
# the hat
hx=lambda v:hz(v); th=np.linspace(0,2*np.pi,72,endpoint=False)
def brim(q,off):  # q 0 at the crown, 1 at the edge
    x=np.cos(th)*(.080+.140*q); z=np.sin(th)*(.092+.120*q); y=np.full(72,1.930)+.085*q**2*np.abs(np.cos(th))**3-.026*q**2*np.abs(np.sin(th))**2+off; return np.stack([x,y,z-.014],1)
Pb=[brim(q,.0) for q in np.linspace(0,1,9)]+[brim(1.02,.005)]+[brim(q,.010) for q in np.linspace(1,0,9)]
v,f,_=grid(np.array(Pb),cap0=False,cap1=False); f=orient(v,f); A((hx(v),f),P,'hat',4,.95)
v,f,_=grid(np.array([brim(1.02,.005)+np.stack([np.cos(th)*np.cos(a)*.0055,np.full(72,np.sin(a)*.0055),np.sin(th)*np.cos(a)*.0055],1) for a in np.linspace(0,2*np.pi,9)]),cap0=False,cap1=False); A((hx(v),orient(v,f)),G,'hat',4,1.)
v,f,_=grid(np.array([brim(.90,.0125)+np.stack([np.cos(th)*np.cos(a)*.0028,np.full(72,np.sin(a)*.0028),np.sin(th)*np.cos(a)*.0028],1) for a in np.linspace(0,2*np.pi,7)]),cap0=False,cap1=False); A((hx(v),orient(v,f)),'#ff9ad2','hat',4,.1,1.3)
cr=[]
for t,s_ in ((0,1.06),(.02,1.04),(.05,.99),(.09,.95),(.118,.90),(.132,.80),(.136,.60),(.128,.30),(.122,.05)):
    c,s=np.cos(th),np.sin(th); pin=1-.16*np.exp(-((s-.75)/.35)**2)*np.clip(t/.1,0,1); x=c*.082*s_*pin; z=s*.094*s_; y=1.934+t+.018*(s_<.95)*(np.abs(s)**2)*s_-(.0 if s_>.5 else .006); cr.append(np.stack([x,np.full(72,0)+y,z-.014],1))
v,f,_=grid(np.array(cr),cap0=False); A((hx(v),orient(v,f)),P,'hat',4,.95)
A((lambda q:(hx(q[0]),q[1]))(torus((0,1.952,-.014),.0865,.0985,.0105,seg=72,k=8)),G,'hat',4,1.)
for i in range(16):
    a=2*np.pi*i/16; A((lambda q:(hx(q[0]),q[1]))(ell((np.cos(a)*.097,1.952,np.sin(a)*.109-.014),(.0045,)*3,10,6)),W,'hat',4,.9)
A((lambda q:(hx(q[0]),q[1]))(plate(H*.030,.010,.004,c=(0,1.958,.090),R=rot('x',-6),dome=.005)),G,'hat',4,1.); A((lambda q:(hx(q[0]),q[1]))(plate(H*.021,.016,.003,c=(0,1.958,.090),R=rot('x',-6),dome=.005)),R,'hat',4,.5,1.2)
for i,(cc,dx) in enumerate(((C,0),('#ff9ad2',.012),(G,.024))):   # neon plume
    pl=spline([(.088,1.955,-.02+dx),(.112,2.02,-.05+dx),(.118,2.10,-.10+dx*2),(.100,2.17-.03*i,-.17+dx*2)],16); A((hx(tube(pl,np.interp(np.linspace(0,1,16),[0,.5,1],[.003,.0065,.001]),8)[0]),tube(pl,.004,8)[1]),cc,'plume',4,.2,1.3)
# rainbow wings: six blades a side, gold spines
for i,cc in enumerate(RB):
    a=26+17*i; L=.68-.050*i; R0=rot('z',-a); bl=poly([(-.020,0),(.020,0),(.062,L*.50),(.046,L*.84),(.0,L),(-.042,L*.58)],8)
    c0=np.array([.115+.012*i,1.445-.022*i,-.300-.010*i]); Rw=rot('y',-16)@R0
    M(plate(bl,.012,.004,c=c0,R=Rw,dome=.006),cc,'chest_up' if 0 else 'wing',4,.75,.34)
    M(tube([c0+Rw@[0,.0,.020],c0+Rw@[.008,L*.5,.022],c0+Rw@[.002,L*.90,.018]],[.007,.0055,.002],8),G,'wing',4,1.)
M(ell((.125,1.41,-.300),(.060,.060,.030),24,12),G,'wing',4,1.); M(ell((.125,1.41,-.330),(.036,.036,.014),20,10),C,'wing',4,.2,1.4)
g={i:[p for p in k.p if p['grp']==i] for i in range(5)}
write(sys.argv[2],sys.argv[1],g,{0:'grp0_core',1:'grp1_heart',2:'grp2_arms',3:'grp3_legs',4:'grp4_head'})
