# numpy shape helpers for the pillar robots: every part is (verts, faces) with a colour per face; Y up, +Z front, +X = his left
import numpy as np
def srgb(h):
    h=h.lstrip('#'); c=np.array([int(h[i:i+2],16) for i in (0,2,4)])/255.
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
def nrm(v): v=np.asarray(v,float); return v/max(1e-9,np.linalg.norm(v))
def rot(ax,deg):
    a=np.radians(deg);c,s=np.cos(a),np.sin(a)
    return {'x':np.array([[1,0,0],[0,c,-s],[0,s,c]]),'y':np.array([[c,0,s],[0,1,0],[-s,0,c]]),'z':np.array([[c,-s,0],[s,c,0],[0,0,1]])}[ax]

class Kit:
    def __init__(s): s.p=[]; s.pid=0
    # col: hex or list of hex per face; gloss 0..1 = how much studio reflection; glow 0..3 = self light
    def add(s,v,f,col,bone,grp,gloss=.6,glow=0.,flip=False):
        v=np.asarray(v,float); f=np.asarray(f,int)
        if flip: f=f[:,::-1]
        k=f[:,0]!=f[:,2]; 
        tri=[]; src=[]
        for i,q in enumerate(f):
            if len(set(q.tolist()))<3: continue
            tri.append((q[0],q[1],q[2])); src.append(i)
            if len(q)==4 and q[3]!=q[2] and q[3]!=q[0]: tri.append((q[0],q[2],q[3])); src.append(i)
        tri=np.array(tri); src=np.array(src)
        fn=np.cross(v[tri[:,1]]-v[tri[:,0]],v[tri[:,2]]-v[tri[:,0]])
        # weld for normals
        key=np.round(v*20000).astype(np.int64); _,inv=np.unique(key,axis=0,return_inverse=True); inv=inv.ravel()
        N=np.zeros((inv.max()+1,3))
        for k in range(3): np.add.at(N,inv[tri[:,k]],fn)
        N/=np.maximum(np.linalg.norm(N,axis=1,keepdims=True),1e-12); n=N[inv]
        if isinstance(col,str): fc=np.tile(srgb(col),(len(f),1))
        else:
            u={c:srgb(c) for c in set(col)}; fc=np.array([u[c] for c in col])
        gl=np.broadcast_to(np.asarray(gloss,float),(len(f),)); gw=np.broadcast_to(np.asarray(glow,float),(len(f),))
        # split by (vertex, face colour)
        att=np.concatenate([fc,gl[:,None],gw[:,None]],1)[src]
        au,ai=np.unique(np.round(att,5),axis=0,return_inverse=True); ai=ai.ravel()
        code=tri.astype(np.int64)*len(au)+ai[:,None]
        cu,ci=np.unique(code,return_inverse=True); ci=ci.reshape(-1,3)
        vi=cu//len(au); at=au[cu%len(au)]
        s.pid+=1
        s.p.append(dict(v=v[vi],n=n[vi],a=at,t=ci,bone=bone,grp=grp,pid=s.pid,c=v.mean(0)))
        return s
def grid(P,close_u=True,cap0=True,cap1=True):
    # P: rows x cols x 3. rows along the axis, cols around. returns verts, quads (outward if cols run counter-clockwise seen from the +axis end)
    P=np.asarray(P); r,c=P.shape[:2]; v=P.reshape(-1,3); f=[]
    for i in range(r-1):
        for j in range(c if close_u else c-1):
            k=(j+1)%c; f.append((i*c+j,(i+1)*c+j,(i+1)*c+k,i*c+k))
    nq=len(f); v=list(v)
    if cap0:
        v.append(P[0].mean(0)); m=len(v)-1
        for j in range(c): f.append((m,j,(j+1)%c,(j+1)%c))
    if cap1:
        v.append(P[-1].mean(0)); m=len(v)-1
        for j in range(c): f.append((m,(r-1)*c+(j+1)%c,(r-1)*c+j,(r-1)*c+j))
    return np.array(v),np.array(f),nq
def orient(v,f):
    # make faces point away from the part's centre of volume (fix sign by signed volume)
    t=np.concatenate([f[:,[0,1,2]],f[:,[0,2,3]]]); vol=np.einsum('ij,ij->i',v[t[:,0]],np.cross(v[t[:,1]],v[t[:,2]])).sum()
    return f if vol>0 else f[:,::-1]
def sup(th,n):  # superellipse unit circle
    c,s=np.cos(th),np.sin(th); return np.sign(c)*np.abs(c)**(2/n),np.sign(s)*np.abs(s)**(2/n)
def loft(prof,seg=40,n=2.4,p0=(0,0,0),p1=(0,1,0),u=(1,0,0),bend=None,ang=None):
    # prof rows: (t, ru_plus, ru_minus, rv_plus, rv_minus) or (t, ru, rv) ; t along p0->p1, u = first cross axis, v = axis x u
    p0,p1=np.array(p0,float),np.array(p1,float); ax=p1-p0; a=nrm(ax); u=nrm(np.array(u,float)-a*np.dot(u,a)); w=np.cross(u,a)
    th=np.linspace(0,2*np.pi,seg,endpoint=False) if ang is None else np.asarray(ang)
    rows=[]
    for q in prof:
        nn=n; off=np.zeros(3)
        if isinstance(q,dict): nn=q.get('n',n); off=np.array(q.get('o',(0,0,0)),float); q=q['r']
        t=q[0]; r=q[1:]
        if len(r)==2: r=(r[0],r[0],r[1],r[1])
        c,s=sup(th,nn); x=np.where(c>=0,c*r[0],c*r[1]); y=np.where(s>=0,s*r[2],s*r[3])
        P=p0+ax*t+off+np.outer(x,u)+np.outer(y,w)
        if bend is not None: P=bend(P,t)
        rows.append(P)
    v,f,nq=grid(np.array(rows)); return v,orient(v,f),len(rows)-1,len(th)
def step(*rows,e=.004):
    # crisp profile: doubles every row so edges get a tight bevel
    out=[]
    for i,q in enumerate(rows): out.append(q)
    return out
def ell(c,r,seg=28,rows=16,n=2.,R=None):
    ph=np.linspace(-np.pi/2,np.pi/2,rows); th=np.linspace(0,2*np.pi,seg,endpoint=False); P=[]
    for p in ph:
        cc,ss=sup(th,n); y=np.sign(np.sin(p))*abs(np.sin(p))**(2/n); k=abs(np.cos(p))**(2/n)
        P.append(np.stack([cc*k*r[0],np.full_like(th,y*r[1]),ss*k*r[2]],1))
    v,f,_=grid(np.array(P),cap0=False,cap1=False); f=orient(v,f)
    if R is not None: v=v@np.asarray(R).T
    return v+np.array(c),f
def rbox(c,s,r=.3,R=None,k=3):
    # rounded box: superellipsoid-free, flat faces and round edges; r = edge radius as part of the smallest half size
    h=np.array(s)/2; b=h.min()*r; m=[]
    a=np.linspace(0,np.pi/2,k+1); xs=[]
    def line(H): return np.concatenate([-(H-b)-b*np.cos(a),(H-b)+b*np.sin(a)])
    v=[];f=[]
    for ax in range(3):
        u,w=(ax+1)%3,(ax+2)%3
        for sg in (1,-1):
            U,W=np.meshgrid(np.sort(np.unique(np.round(line(h[u]),7))),np.sort(np.unique(np.round(line(h[w]),7))),indexing='ij')
            P=np.zeros(U.shape+(3,)); P[...,ax]=sg*h[ax]; P[...,u]=U; P[...,w]=W
            I=np.clip(P,-(h-b),h-b); D=P-I; P=I+D/np.maximum(np.linalg.norm(D,axis=-1,keepdims=True),1e-9)*b
            o=len(v); v+=P.reshape(-1,3).tolist(); r0,c0=U.shape
            for i in range(r0-1):
                for j in range(c0-1):
                    q=(o+i*c0+j,o+(i+1)*c0+j,o+(i+1)*c0+j+1,o+i*c0+j+1); f.append(q if sg>0 else q[::-1])
    v=np.array(v); f=np.array(f)
    if R is not None: v=v@np.asarray(R).T
    return v+np.array(c),f
def torus(c,ra,rb,r,axis=(0,1,0),u=(1,0,0),seg=48,k=10,sq=2.,n=2.):
    a=nrm(axis);u=nrm(np.array(u,float)-a*np.dot(u,a));w=np.cross(a,u); P=[]
    th=np.linspace(0,2*np.pi,seg,endpoint=False); cc,ss=sup(th,n)
    C=np.outer(cc*ra,u)+np.outer(ss*rb,w); T=np.roll(C,-1,0)-np.roll(C,1,0); T/=np.linalg.norm(T,axis=1,keepdims=True); O=np.cross(T,a)
    ph=np.linspace(0,2*np.pi,k,endpoint=False); pc,ps=sup(ph,sq)
    P=C[None]+pc[:,None,None]*r*O[None]+ps[:,None,None]*(r if np.isscalar(r) else r)*a
    P=np.concatenate([P,P[:1]]); v,f,_=grid(P,cap0=False,cap1=False); return v+np.array(c),orient(v,f)
def tube(pts,r,k=10,cap=True):
    # smooth tube through points; r scalar or per point
    pts=np.array(pts,float); m=len(pts); r=np.broadcast_to(r,(m,))
    T=np.gradient(pts,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); N=nrm(np.cross(T[0],[0.3,1,.2])); P=[]
    th=np.linspace(0,2*np.pi,k,endpoint=False)
    for i in range(m):
        N=nrm(N-T[i]*np.dot(N,T[i])); B=np.cross(T[i],N); P.append(pts[i]+r[i]*(np.outer(np.cos(th),N)+np.outer(np.sin(th),B)))
    v,f,_=grid(np.array(P)); return v,orient(v,f)
def spline(P,m=24):
    P=np.array(P,float); from scipy.interpolate import CubicSpline
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))]; return CubicSpline(d,P)(np.linspace(0,d[-1],m))
def heart(m=56):
    t=np.linspace(0,2*np.pi,m,endpoint=False); x=16*np.sin(t)**3; y=13*np.cos(t)-5*np.cos(2*t)-2*np.cos(3*t)-np.cos(4*t)
    return np.stack([-x/16,(y+2.2)/16],1)
def star(n=5,r=.45,k=1):
    a=np.linspace(0,2*np.pi,2*n,endpoint=False)+np.pi/2; R=np.where(np.arange(2*n)%2==0,1,r); return np.stack([np.cos(a)*R,np.sin(a)*R],1)
def poly(pts,sub=6):
    # polygon outline with extra points on each side
    pts=np.array(pts,float); o=[]
    for i in range(len(pts)):
        a,b=pts[i],pts[(i+1)%len(pts)]
        for k in range(sub): o.append(a+(b-a)*k/sub)
    return np.array(o)
def plate(out,thick,bev,c=(0,0,0),R=None,dome=0.,warp=None,ctr=None,rings=5):
    # solid plate from a 2D outline: flat back, bevelled edge, domed front; local x,y in the outline plane, z = front. warp(P)->P bends it
    out=np.asarray(out,float); ce=out.mean(0) if ctr is None else np.array(ctr,float); L=np.linalg.norm(out-ce,axis=1).max(); P=[]
    prof=[(0.,0.),(0.,thick-bev),(bev*.3,thick-bev*.3),(bev,thick)]
    for ins,z in prof: P.append(np.c_[ce+(out-ce)*(1-ins/L),np.full(len(out),z)])
    k0=1-bev/L
    for q in np.linspace(1,0,rings+1)[1:-1]:
        P.append(np.c_[ce+(out-ce)*k0*q,np.full(len(out),thick+dome*(1-q*q))])
    P=np.array(P); v,f,nq=grid(P); v[-1]=[ce[0],ce[1],thick+dome]
    f=orient(v,f)
    if warp is not None: v=warp(v)
    if R is not None: v=v@np.asarray(R).T
    return v+np.array(c),f
