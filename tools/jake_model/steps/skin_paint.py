"""Face, neck and hands on one sheet; neck and head meet"""
# full skin sheet
from common import *
import head, paint_head as PH, skin, hair as HR, body, paint_body as PB
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components as cc
m=old['mesh']['Head'][0]; l=comps(m); fl,z_i=pickle.load(open('fl.pkl','rb')); fl['Tz']=lambda z: z*head.S+z_i; h,l,isl,ec,W,_,_,_=pickle.load(open('h2.pkl','rb')); hr,hc_,hn_=pickle.load(open('hair.pkl','rb')); lo=pickle.load(open('lo.pkl','rb'))
bd=old['mesh']['Body'][0]; lb=comps(bd); oa=tex('old_body_albedo.jpg'); R=skin.hand(bd,lb,0,1500,skin.HR_); L=skin.hand(bd,lb,36,1500,skin.HL); nk=pickle.load(open('neck.pkl','rb')); nk['S']={}; shell,vv,D,Q,QF,kz=pickle.load(open('shell.pkl','rb')); import texture as TX; NP=nk['P'].copy()
from scipy.spatial import cKDTree
tr=cKDTree(h['P'][l==0]-D[l==0]); dd,ii=tr.query(NP,k=6); ww=1/(dd+1e-4)**2; fall=TX.smooth(.05,.004,dd[:,0])[:,None]; rimD=(D[l==0][ii]*ww[...,None]).sum(1)/ww.sum(1)[:,None]*fall
un=TX.smooth(.0,.03,NP[:,2])*TX.smooth(1.485,1.50,NP[:,1])*TX.smooth(.008,.03,dd[:,0]); nk['P']=NP+rimD; nk['P']=nk['P']+head.mould(nk['P'],nk['F'],un,Q,QF,np.zeros(len(NP)),np.zeros(len(NP),bool)); print('neck moves',(1000*np.linalg.norm(nk['P']-NP,axis=1)).max().round(1),'mm'); nk=skin.neck_uv(nk,skin.NK)
# the lower edge of the head laid onto the neck, so there is no step or crack
hem=h['hem']; nh=len(h['P'])-len(hem); bn=Bvh(nk['P'],nk['F']); t,w,d=bn.near(h['P'][hem]); hit=bn.at(nk['P'],t,w); nn=bn.at(nk['N'],t,w); mvh=hit+nn*.0004-h['P'][hem]; g=np.linalg.norm(mvh,axis=1); print('hem off the neck mm: median %.1f max %.1f'%(1000*np.median(g),1000*g.max())); mvh*=np.minimum(1,.012/np.maximum(g,1e-6))[:,None]
sk0=np.where(isl[:nh]==0)[0]; dd,ii=cKDTree(h['P'][hem]).query(h['P'][sk0],k=5); ww=1/(dd+1e-4)**2; fall=TX.smooth(.024,.0,dd[:,0])[:,None]; h['P'][sk0]+=((mvh[ii]*ww[...,None]).sum(1)/ww.sum(1)[:,None]*fall).astype(np.float32); t,w,_=bn.near(h['P'][hem]); h['P'][nh:]=h['P'][hem]-[0,.0025,0]-bn.at(nk['N'],t,w)*.0035
sl=pickle.load(open('slit.pkl','rb')); st=lambda X: np.r_[head.stitch(X[:nh],sl),X[nh:]]; h['P']=st(h['P']); hn=HR.normals_split(h); hn[nh:]=hn[hem]; hn=st(hn); h['N']=(hn/np.maximum(np.linalg.norm(hn,axis=1,keepdims=True),1e-6)).astype(np.float32)
# neck normals run into the head's
sk=isl[h['F'][:,0]]==0; hb=Bvh(h['P'],h['F'][sk]); t,w,d=hb.near(nk['P']); k=TX.smooth(.034,.002,d)[:,None]; n=hb.at(h['N'],t,w)*k+nk['N']*(1-k); nk['N']=(n/np.linalg.norm(n,axis=1,keepdims=True)).astype(np.float32)
# and at its foot into the chest's, where it comes out of the open collar
sk2=lo['F'][(lo['mat'][lo['F']]==body.SKIN).all(1)]; cb=Bvh(lo['P'],sk2); t,w,d=cb.near(nk['P']); k=(.5*TX.smooth(.034,.003,d)*TX.smooth(-.01,.02,nk['P'][:,2]))[:,None]; n=cb.at(lo['N'],t,w)*k+nk['N']*(1-k); nk['N']=(n/np.linalg.norm(n,axis=1,keepdims=True)).astype(np.float32)
cover=HR.pile([(hr['P'],hr['F']),(nk['P'],nk['F']),(lo['P'],lo['F'])])
a0,r0,base=PH.paint(h,l,isl,ec,fl,tex('old_head_albedo.jpg'),cover=(shell['P'],shell['F'],shell['P'][shell['rim']]))
allm=HR.pile([(h['P'],h['F']),(nk['P'],nk['F']),(lo['P'],lo['F']),(hr['P'],hr['F'])]); hands=HR.pile([(x['P'],x['F']) for x in (R,L,lo)]); ab=cv2.GaussianBlur(a0,(0,0),5)
def add(x,fn):
    ok,p,n_,_,_=PH.bake(x['P'],x['N'],x['UV'],x['F']); c,r=fn(p,n_,base); q=np.zeros_like(a0); q[ok]=c; q=PH.bleed(q,ok,8); g=cv2.dilate(ok.astype(np.uint8),np.ones((13,13),np.uint8))>0; a0[g]=q[g]; r0[g]=.58
for x,fn in ((R,skin.painter(R,oa,hands)),(L,skin.painter(L,oa,hands)),(nk,skin.painter(nk,oa,allm,(cKDTree(h['P'][hem]),skin.edge_tone(h['P'][hem],h['uv2'][hem],ab)),fl))): add(x,fn)
pickle.dump((h,l,isl,ec,W,a0,r0,base),open('h2.pkl','wb')); pickle.dump((R,L,nk),open('skin.pkl','wb'))
