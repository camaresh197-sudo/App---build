"""Meshes, joints and pictures out of the two source models"""
from common import *
import kit
for tag,f in (('old','jake_old.glb'),('new','jake_i2m_apose.glb')):
    g=kit.Glb(os.path.join(SRC,f)); names=[n['name'] for n in g.j['nodes'] if 'mesh' in n]; d=dict(joints=g.joints(),mesh={n:g.mesh(n) for n in names}); pickle.dump(d,open(tag+'.pkl','wb'))
    for i,im in enumerate(g.j['images']): open('%s_%s.%s'%(tag,im['name'],im['mimeType'].split('/')[1].replace('jpeg','jpg')),'wb').write(g.image(i))
    if tag=='old': bd=d['mesh']['Body'][0]; lb=comps(bd); pickle.dump(kit.keep(bd,bd['F'][lb[bd['F'][:,0]]==17]),open('neck.pkl','wb'))      # the old neck, until body_fit seats it
