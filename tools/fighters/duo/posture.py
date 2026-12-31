# pulls the man's head and neck back in the rest shape (all clips). Run ONCE on a build: blender -b Cam.blend --python posture.py
import bpy
from mathutils import Vector
S=bpy.context.scene
A=[o for o in S.objects if o.type=='ARMATURE'][0]; D=A.data
A.animation_data_create(); keep=A.animation_data.action; A.animation_data.action=None
for pb in A.pose.bones: pb.matrix_basis.identity()
HEAD=Vector((0,.047,.006)); BASE=Vector((0,.012,0))
head_tree={'head'}|{b.name for b in D.bones['head'].children_recursive}
z0=D.bones['neck_01'].head_local.z; z1=D.bones['head'].head_local.z
def delta(group,p):
    if group in head_tree: return HEAD
    if group=='neck_01': return BASE.lerp(HEAD,min(1,max(0,(p.z-z0)/(z1-z0))))
    return Vector()
done={}
for o in S.objects:
    if o.type!='MESH' or o.parent_type=='BONE' or not o.vertex_groups: continue
    if o.data.name in done: continue
    done[o.data.name]=1
    names=[g.name for g in o.vertex_groups]; M=o.matrix_world; Mi=M.to_3x3().inverted()
    off=[]
    for v in o.data.vertices:
        tot=sum(g.weight for g in v.groups if names[g.group] in D.bones) or 1.0; d=Vector(); p=M@v.co
        for g in v.groups:
            if names[g.group] in D.bones: d+=delta(names[g.group],p)*(g.weight/tot)
        off.append(Mi@d)
    if o.data.shape_keys:
        for k in o.data.shape_keys.key_blocks:
            for i,o_ in enumerate(off): k.data[i].co+=o_
    for i,v in enumerate(o.data.vertices): v.co+=off[i]
    n=sum(1 for d in off if d.length>1e-4)
    if n: print('MOVED',o.name,n)
bpy.context.view_layer.objects.active=A; A.hide_set(False); bpy.ops.object.mode_set(mode='EDIT')
E=D.edit_bones
for b in E: b.use_connect=False
moves={b:(HEAD,HEAD) for b in head_tree}; moves['neck_01']=(BASE,HEAD)
for n,(dh,dt) in moves.items():
    b=E[n]; r=b.roll; b.head=b.head+dh; b.tail=b.tail+dt; b.roll=r
bpy.ops.object.mode_set(mode='OBJECT')
A.animation_data.action=keep
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
