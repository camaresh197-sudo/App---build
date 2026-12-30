"""All parts cut to size, weights, light directions, written into the old file's skeleton and clips"""
from whole import *
import assemble as AS, glb, paint_body as PB, hair as HR, time, sys
names=list(old['joints'][0]); t0=time.time(); slit=pickle.load(open('slit.pkl','rb')); pr=pickle.load(open('props.pkl','rb'))
hz,back=AS.zip_up(h,slit); comp=np.r_[l,l[back[len(l):]]]; hz['hem']=h['hem']; T=int(sys.argv[1]) if len(sys.argv)>1 else 8000
hd=AS.cut_head(hz,comp,T,ec); hd['UV']=hd['uv2']; hd=AS.meet(hd,SK[2]); hd=AS.shape_normals(hd); AS.mouth_bones(hd,names); hd['T']=PB.tangents(hd)
print({int(c):int((hd['comp'][hd['F'][:,0]]==c).sum()) for c in np.unique(hd['comp'])})
hr['W']=AS.hair_weights(hr,names)
for x in SK: x['T']=PB.tangents(x)
pr['T']=PB.tangents(pr); lo['T']=PB.tangents(lo) if 'T' not in lo else lo['T']; import kit; n2=SK[2]; cb=np.isin(np.arange(len(lo['P'])),np.unique(lo['F'][(lo['mat'][lo['F']]==3).all(1)])); nb=Bvh(n2['P'],n2['F']); t,w,d=nb.near(lo['P'][cb]); k=.55*np.clip(1-d/.034,0,1)[:,None]; nn=nb.at(n2['N'],t,w)*k+lo['N'][cb]*(1-k); lo['N'][cb]=nn/np.linalg.norm(nn,axis=1,keepdims=True); lo['T']=PB.tangents(lo); hands=kit.join([dict((k,x[k]) for k in ('P','N','T','UV','W','F','S')) for x in SK]) 
ok=np.zeros(sk.shape[:2],bool)
for m,u in [(h,'uv2')]+[(x,'UV') for x in SK]: ok|=PB.texels(dict(P=m['P'],F=m['F'],UV=m[u]),sk.shape[0])[0]
import paint_head as PH; rgh=np.clip(sr*.62+.33,0,1); n_=sk.shape[0]; 
for q in ('cav','sock','tongue'): x0,y0,w_,h_=[int(v*n_) for v in PH.RECT[q][:4]]; rgh[y0:y0+h_,x0:x0+w_]=1
rs=np.dstack([np.ones_like(sr),rgh,np.zeros_like(sr)]); S=lambda im,n: AS.small(im,n)
mats={'jake_cloth':dict(albedo=a,normal=nm,orm=orm,double=True),'jake_skin':dict(albedo=sk*.92,normal=S(AS.relief(sk,sr,ok),1024),orm=S(rs,512)),'jake_hair':dict(albedo=hc_,normal=hn_,rough=.95,mask=.5,double=True),'jake_props':dict(albedo=tex('old_acc_albedo.jpg'),normal=S(tex('old_acc_normal.png'),1024),orm=S(tex('old_acc_orm.png'),1024),emit=S(tex('old_acc_emit.png'),512),double=True)}
shapes=list(old['mesh']['Head'][0]['S']); assert shapes==list(hd['S'])
O=os.path.join(SRC,'jake_old.glb'); glb.write('jake_new.glb',O,[('Body',[(lo,'jake_cloth'),(hands,'jake_skin')],[]),('Head',[(hd,'jake_skin')],shapes),('Hair',[(hr,'jake_hair')],[]),('Acc',[(pr,'jake_props')],[])],mats,{'eye_l':ec[1],'eye_r':ec[-1]})
print('MB',os.path.getsize('jake_new.glb')/1e6,'tris',sum(len(x['F']) for x in (lo,hands,hd,hr,pr)),'corners',sum(len(x['P']) for x in (lo,hands,hd,hr,pr))); print('clips differ by',glb.compare(O,'jake_new.glb')); pickle.dump(hd,open('hd.pkl','wb')); print(time.time()-t0)
cv2.imwrite(KEEP,(AS.coat_mask(lo)*255).astype(np.uint8))
import shutil; shutil.copy('jake_new.glb',OUT)
