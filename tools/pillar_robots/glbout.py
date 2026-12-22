# writes parts as skinned meshes on a copy of a character's skeleton (names, rests and bind matrices taken from its GLB)
import json,struct,numpy as np
def read(p):
    f=open(p,'rb').read(); n=struct.unpack('<I',f[12:16])[0]; return json.loads(f[20:20+n]),f[20+n+8:]
def write(path,src,groups,names):
    g,b=read(src); sk=g['skins'][0]; J=sk['joints']; A=g['accessors'][sk['inverseBindMatrices']]; bv=g['bufferViews'][A['bufferView']]
    ibm=np.frombuffer(b,np.float32,A['count']*16,bv.get('byteOffset',0)+A.get('byteOffset',0)).copy()
    idx={j:i for i,j in enumerate(J)}; nodes=[]
    for j in J:
        q=g['nodes'][j]; d={k:q[k] for k in ('name','translation','rotation','scale','matrix') if k in q}
        ch=[idx[c] for c in q.get('children',[]) if c in idx]
        if ch: d['children']=ch
        nodes.append(d)
    kids={c for d in nodes for c in d.get('children',[])}; roots=[i for i in range(len(nodes)) if i not in kids]
    bidx={d['name']:i for i,d in enumerate(nodes)}
    buf=bytearray(); BV=[]; AC=[]
    def acc(a,ct,ty,tgt=None,mm=False,norm=False):
        while len(buf)%4: buf.append(0)
        o=len(buf); raw=a.tobytes(); buf.extend(raw); v=dict(buffer=0,byteOffset=o,byteLength=len(raw))
        if tgt: v['target']=tgt
        BV.append(v); d=dict(bufferView=len(BV)-1,componentType=ct,count=len(a),type=ty)
        if mm: d['min']=a.min(0).tolist(); d['max']=a.max(0).tolist()
        if norm: d['normalized']=True
        AC.append(d); return len(AC)-1
    ib=acc(ibm.reshape(-1,16),5126,'MAT4'); meshes=[]; mn=[]; tot=0
    for gi in sorted(groups):
        ps=groups[gi]; V=[];N=[];C=[];U=[];U2=[];JN=[];T=[];o=0
        for p in ps:
            n=len(p['v']); V.append(p['v']);N.append(p['n']);C.append(np.c_[p['a'][:,:3],np.ones(n)]);U.append(p['a'][:,3:5]);T.append(p['t']+o); o+=n
            h=(p['pid']*0.61803)%1.; U2.append(np.c_[np.full(n,h),np.full(n,np.sign(p['c'][0]) if abs(p['c'][0])>.02 else 0.)])
            j=np.zeros((n,4),np.uint16); j[:,0]=bidx[p['bone']]; JN.append(j)
        V=np.concatenate(V).astype(np.float32); W=np.zeros((len(V),4),np.float32); W[:,0]=1; T=np.concatenate(T)
        at=dict(POSITION=acc(V,5126,'VEC3',34962,True),NORMAL=acc(np.concatenate(N).astype(np.float32),5126,'VEC3',34962),
          TEXCOORD_0=acc(np.concatenate(U).astype(np.float32),5126,'VEC2',34962),TEXCOORD_1=acc(np.concatenate(U2).astype(np.float32),5126,'VEC2',34962),
          COLOR_0=acc((np.clip(np.concatenate(C),0,1)*65535).astype(np.uint16),5123,'VEC4',34962,norm=True),
          JOINTS_0=acc(np.concatenate(JN),5123,'VEC4',34962),WEIGHTS_0=acc(W,5126,'VEC4',34962))
        meshes.append(dict(name=names[gi],primitives=[dict(attributes=at,indices=acc(T.astype(np.uint32).ravel(),5125,'SCALAR',34963),material=0)]))
        nodes.append(dict(name=names[gi],mesh=len(meshes)-1,skin=0)); mn.append(len(nodes)-1); tot+=len(T); print(names[gi],len(T),'tris',len(V),'verts')
    nodes.append(dict(name='RobotRig',children=roots+mn))
    js=dict(asset=dict(version='2.0',generator='pillar_robots'),scene=0,scenes=[dict(nodes=[len(nodes)-1])],nodes=nodes,meshes=meshes,materials=[dict(name='robot',pbrMetallicRoughness=dict(baseColorFactor=[1,1,1,1],metallicFactor=0,roughnessFactor=.5))],
      skins=[dict(joints=list(range(len(J))),inverseBindMatrices=ib)],accessors=AC,bufferViews=BV,buffers=[dict(byteLength=len(buf))])
    j=json.dumps(js,separators=(',',':')).encode(); j+=b' '*(-len(j)%4); buf+=b'\0'*(-len(buf)%4)
    open(path,'wb').write(struct.pack('<III',0x46546C67,2,28+len(j)+len(buf))+struct.pack('<II',len(j),0x4E4F534A)+j+struct.pack('<II',len(buf),0x004E4942)+bytes(buf)); print('total',tot,path)
