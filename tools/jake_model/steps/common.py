"""What every step of the build shares. The steps run one after the other in a work folder (see build.py) and hand on .pkl files there."""
import os, sys; HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,HERE)
SRC=os.path.join(HERE,"src"); OUT=os.path.join(HERE,"../../godot/hula/art/jake_model.glb"); KEEP=os.path.join(HERE,"../jake_fight/keep/jake_coat.png")
from kit import *; import pickle, cv2
def tex(p): return cv2.imread(p)[...,::-1].astype(np.float32)/255
from texture import samp
def ortho(parts, c, half, px, yaw=0., shade=0., aspect=1.):
    """parts: (P,F,UV,tex) ; c centre, half height"""
    H=px; W=int(px*aspect); ca,sa=np.cos(yaw),np.sin(yaw); img=np.full((H,W,3),.5,np.float32); zb=np.full((H,W),-1e9,np.float32); pos=np.zeros((H,W,3),np.float32)
    for P,F,UV,T in parts:
        q=P-c; x=q[:,0]*ca-q[:,2]*sa; z=q[:,0]*sa+q[:,2]*ca; s=H/2/half; p=np.stack([x*s+W/2, H/2-q[:,1]*s, z],1)
        zz,i,w=raster(p,F,W,H); m=(i>=0)&(zz>zb); zb[m]=zz[m]; fi=F[i[m]]; ww=w[m][...,None]
        if not m.any(): continue
        pos[m]=(P[fi]*ww).sum(1)
        col=samp(T,(UV[fi]*ww).sum(1)[None])[0] if isinstance(T,np.ndarray) and T.ndim==3 else np.broadcast_to(np.asarray(T,np.float32),(m.sum(),3))
        if shade:
            n=np.cross(P[F[:,1]]-P[F[:,0]],P[F[:,2]]-P[F[:,0]]); n=normals(P,F); n=(n[fi]*ww).sum(1); L_=np.array([.35*ca+.5*sa,.55,-.35*sa+.7*ca]); L_/=np.linalg.norm(L_); col=col*(1-shade+shade*np.clip(n@L_*.8+.35,0,1.3)[:,None])
        img[m]=col
    return img,zb,pos
def save(p,im): cv2.imwrite(p,(np.clip(im,0,1)*255).astype(np.uint8)[...,::-1])
if os.path.exists('old.pkl'): old=pickle.load(open('old.pkl','rb')); new=pickle.load(open('new.pkl','rb'))
def part(D,n,t,k=0): m=D['mesh'][n][k]; return (m['P'],m['F'],m['UV'],t)
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components as cc
def comps(m):      # by position-welded connectivity
    k,inv=np.unique(np.round(m['P'],5),axis=0,return_inverse=True); inv=inv.ravel(); f=inv[m['F']]; n=len(k)
    g=coo_matrix((np.ones(len(f)*3),(np.r_[f[:,0],f[:,1],f[:,2]],np.r_[f[:,1],f[:,2],f[:,0]])),(n,n)); c,l=cc(g,False); return l[inv]
