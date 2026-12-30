"""The old head drawn into the new face; hair cut from the scan as a shell; the lower edge of the head"""
from common import *
import head, paint_head as PH, body, hair as HR, time
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components as cc
m=old['mesh']['Head'][0]; l=comps(m); M=new['mesh']['Jake_APose'][0]; T=tex('new_albedo.png'); fl=head.flat(M,T)
h,ec,W,Tz=head.build(m,l,M,fl); fl['Tz']=Tz; f=m['F']; n=len(m['P']); isl=cc(coo_matrix((np.ones(len(f)*3),(np.r_[f[:,0],f[:,1],f[:,2]],np.r_[f[:,1],f[:,2],f[:,0]])),(n,n)),False)[1]
h['F']=f[~np.isin(l[f[:,0]],(1,7))]; h['N']=HR.normals_split(h)
to=lambda P: np.c_[head.T2(P[:,:2]),Tz(P[:,2])]
# the scan's skin: face, jaw and throat without hair and clothes
P=M['P']; x,y,z=np.abs(P[:,0]),P[:,1],P[:,2]; hairy=HR.inside(HR.SIDE,z,y)&~((z>.055)&(x<.0835)&(y<1.60)); skin=(y>1.392)&~hairy&(z>-.005)&(y<1.612)&~((y<1.45)&(x>np.interp(y,[1.39,1.45],[.050,.062]))); QF=M['F'][skin[M['F']].all(1)]; Q=to(P)
def use(p,comp=None):
    a=np.abs(p[:,0]); u=PH.smooth(.022,.040,p[:,2])*PH.smooth(1.742,1.728,p[:,1])*PH.smooth(1.505,1.525,p[:,1])
    for k in (-1,1): u=u*PH.smooth(.027,.037,np.linalg.norm(p-ec[k],axis=1))
    ear=PH.smooth(.073,.082,a)*PH.smooth(.088,.070,p[:,2])*PH.smooth(1.612,1.632,p[:,1]); return u*(1-ear)
p=h['P'].copy(); sk=(l==0); lipz=np.zeros(3); F0=h['F'][l[h['F'][:,0]]==0]; cav=isl==1
kz=PH.smooth(.45,.75,h['N'][:,2])*PH.smooth(1.545,1.560,p[:,1]); u=use(p); lips=((p[:,0]/.060)**2+((p[:,1]-1.604)/.021)**2<1)&(p[:,2]>.09); u[cav]=1; u[lips]=1; u[~sk]=0; u[np.isin(isl,(2,3))]=0
D=head.mould(p,F0,u,Q,QF,kz,cav|lips); D[~sk]=0; el=np.sqrt((p[:,0]/.060)**2+((p[:,1]-1.604)/.021)**2); D[:,:2]*=np.where(p[:,2]>.05,1-PH.smooth(1.7,1.05,el),1)[:,None]
# lining of the mouth, teeth and tongue go with the lips
lip=sk&(isl==0)&(np.abs(p[:,0])<.02)&(np.abs(p[:,1]-1.604)<.010)&(p[:,2]>.16); mv=np.median(D[lip],axis=0); print('mouth moves',(1000*mv).round(1),'mm; most',(1000*np.linalg.norm(D,axis=1).max()).round(1)); D[np.isin(l,(3,4,5))]=[0,0,mv[2]]
h['P']=p+D; Pe,flatP=head.ear(h['P']); Pe[~sk]=h['P'][~sk]; D=D+(Pe-h['P']); h['P']=Pe.astype(np.float32); sl=head.slit(m['P'],F0); low=[x for x in sl[3] if (m['P'][sl[1][x]][:,1]<1.62).all() and (m['P'][sl[1][x]][:,2]<.125).all()]; print('points on longer edges',len(sl[2]),'lower rim',len(low)); sk1=np.where(isl[F0[:,0]]==0)[0]; h['P']=head.unfold(h['P'],F0[sk1],ec); h['P']=head.ease(h['P'],F0[sk1],ec); h['P']=head.stitch(h['P'],sl); D=h['P']-p; h['S']={k:head.stitch(v,sl) for k,v in h['S'].items()}; h['N']=head.stitch(HR.normals_split(h),sl); h['N']/=np.maximum(np.linalg.norm(h['N'],axis=1,keepdims=True),1e-6)
sf=h['F'][(l[h['F'][:,0]]==0)&(isl[h['F'][:,0]]==0)]
h['S'].update({k:h['S'][k]*1.04 for k in ('blink_L','blink_R')}); h=head.bite(h,l)
shell,vv=HR.cut(M,T,to,HR.pile([(flatP,sf),(lambda q:(q['P'],q['F'][q['P'][q['F']][:,:,2].max(1)<.03]))(pickle.load(open('neck.pkl','rb')))]))
h['uv2']=PH.layout(h,l,isl,ec); a=r=base=None; h,l,isl=head.skirt(h,sf,l,isl,sl[0],low); D=np.r_[D,np.zeros((len(h['P'])-len(D),3))]; pickle.dump((h,l,isl,ec,W,a,r,base),open('h2.pkl','wb')); pickle.dump(sl,open('slit.pkl','wb')); z_i=float(Tz(0.)); fl.pop('Tz'); pickle.dump((fl,z_i),open('fl.pkl','wb')); pickle.dump((shell,vv,D,Q,QF,kz),open('shell.pkl','wb'))
