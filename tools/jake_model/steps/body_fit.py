"""Jacket, shirt and jeans of the scan put on the old skeleton, with weights; the neck"""
from common import *; import body, kit
m=new['mesh']['Jake_APose'][0]; P,F=m['P'],m['F']; t=tex('new_albedo.png'); jn,_,G=old['joints']; jo={n:G[i][:3,3] for i,n in enumerate(jn)}; nn=new['joints'][0]
kill=body.not_body(P)[F].any(1); m2=kit.keep({'P':P,'F':F,'N':m['N'],'UV':m['UV'],'W':m['W'],'S':{}},F[~kill])
w,n=kit.weld(m2['P']); fst=np.zeros(n,int); fst[w[::-1]]=np.arange(len(w))[::-1]; Fw=w[m2['F']]; Fw=Fw[(Fw[:,0]!=Fw[:,1])&(Fw[:,1]!=Fw[:,2])&(Fw[:,0]!=Fw[:,2])]; Pw=m2['P'][fst].astype(np.float64); A,dg=body.graph(Fw,n); Nw=kit.normals(Pw,Fw)
Pw=body.trim(Pw,Fw); Nw=kit.normals(Pw,Fw); arm=[i for i,x in enumerate(nn) if any(k in x for k in ('upperarm','lowerarm','forearm','hand_','index','middle','ring','pinky','thumb'))]; a=body.smear(A,dg,m2['W'][fst][:,arm].sum(1).astype(float),25)
X=body.refit(Pw,a,jo); NX=kit.normals(X,Fw); views=body.flats(m,t); mat,under,wall=body.materials(Pw,Nw,Fw,views,A,dg); print(np.bincount(mat))
_h=pickle.load(open('h2.pkl','rb')); Wp=_h[4]; bd=old['mesh']['Body'][0]; lb=comps(bd); nk=kit.keep(bd,bd['F'][lb[bd['F'][:,0]]==17]); nk['P']=Wp(nk['P']); nk['P'],X=body.seat_neck(nk,X,NX,Fw,mat); NX=kit.normals(X,Fw); nk['N']=kit.normals(nk['P'],nk['F']); pickle.dump(nk,open('neck.pkl','wb'))
W=body.carry(X,NX,mat,old,comps,A,dg); print('weights per vertex',(W>.02).sum(1).max(),(W>.02).sum(1).mean())
hi=dict(P0=Pw.astype(np.float32),N0=Nw.astype(np.float32),P=X.astype(np.float32),N=NX.astype(np.float32),F=Fw,W=W.astype(np.float32),mat=mat,wall=wall.astype(np.float32),S={}); pickle.dump((hi,views),open('hi.pkl','wb'))
