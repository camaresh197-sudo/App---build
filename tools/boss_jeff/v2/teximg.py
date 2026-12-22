"""python3 teximg.py GLB PREFIX [w]: compare the GLB images with godot/hula/art/PREFIX_*.png; w = write the new ones. Godot does NOT refresh extracted textures when a GLB is replaced, so run it with w before the import. From the repo root."""
import json,struct,sys,os,io,numpy as np
from PIL import Image
glb,pre,write=sys.argv[1],sys.argv[2],len(sys.argv)>3
d=open(glb,'rb').read(); n=struct.unpack('<I',d[12:16])[0]; G=json.loads(d[20:20+n]); B=d[28+n:]
for im in G['images']:
    bv=G['bufferViews'][im['bufferView']]; o=bv.get('byteOffset',0); raw=B[o:o+bv['byteLength']]
    p=f"godot/hula/art/{pre}_{im['name']}.png"; a=Image.open(io.BytesIO(raw))
    if os.path.exists(p):
        b=Image.open(p); same=a.size==b.size and np.abs(np.asarray(a.convert('RGBA'),int)-np.asarray(b.convert('RGBA'),int)).max()<=2
    else: same='MISSING'
    print(im['name'],im.get('mimeType'),a.size,'same' if same is True else 'DIFFERENT' if same is False else same)
    if write and same != True: a.save(p)
