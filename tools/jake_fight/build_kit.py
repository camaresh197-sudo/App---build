"""Props for Jake's platform fight: visor, Pretendo Bitch 2 (own look: mustard and ketchup), its two controllers, chili-dog pistol, visor face atlas.
blender -b -P tools/jake_fight/build_kit.py -- OUT.glb TEXDIR      Metres; +Z front, +Y up in the game (built Z up / -Y front here, the exporter turns it)."""
import bpy, sys, math, os
from mathutils import Vector
OUT, TEX = sys.argv[sys.argv.index("--") + 1:][:2]; os.makedirs(TEX, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); SC = bpy.context.scene.collection
from PIL import Image, ImageDraw, ImageFont, ImageFilter
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../godot/hula/fonts/"); FONT += [f for f in os.listdir(FONT) if f.lower().endswith(".ttf")][0]
G = lambda x, y, z: Vector((x, -z, y))      # game axes -> blender
# ---------------- pictures
def faces():      # what the outside of the visor shows: 4 x 2 frames of 256 x 128, LED dots
    W, H = 64, 32; A = Image.new("RGB", (W * 4, H * 2)); amber, red, cy, gr = (255, 196, 40), (255, 60, 40), (60, 230, 255), (120, 255, 90)
    def fr(i): im = Image.new("RGB", (W, H)); return im, ImageDraw.Draw(im), (i % 4 * W, i // 4 * H)
    im, d, o = fr(0); d.rectangle((8, 13, 55, 19), outline=cy); d.rectangle((10, 15, 40, 17), fill=cy); A.paste(im, o)      # booting
    im, d, o = fr(1)      # angry
    for s in (0, 1): f = lambda x: x if s == 0 else 63 - x; d.polygon([(f(9), 7), (f(28), 16), (f(27), 24), (f(12), 24), (f(8), 18)], fill=amber); d.rectangle((min(f(19), f(23)), 17, max(f(19), f(23)), 22), fill=(40, 10, 0))
    A.paste(im, o); im, d, o = fr(2)      # hurt: X X
    for x in (18, 46): d.line((x - 7, 8, x + 7, 23), fill=red, width=4); d.line((x - 7, 23, x + 7, 8), fill=red, width=4)
    A.paste(im, o); im, d, o = fr(3)      # pleased: ^ ^
    for x in (18, 46): d.line((x - 9, 21, x, 10, x + 9, 21), fill=gr, width=4)
    A.paste(im, o); im, d, o = fr(4)      # taking aim
    d.ellipse((20, 4, 43, 27), outline=red, width=2); d.line((31, 0, 31, 31), fill=red); d.line((14, 15, 49, 15), fill=red); d.rectangle((30, 14, 33, 17), fill=(255, 255, 255)); A.paste(im, o)
    im, d, o = fr(5); d.fontmode = "1"; d.text((32, 16), "GG EZ", font=ImageFont.truetype(FONT, 20), fill=gr, anchor="mm"); A.paste(im, o)
    im, d, o = fr(6)      # powered up: burning eyes
    for x in (18, 46): d.polygon([(x - 10, 26), (x - 12, 14), (x - 6, 18), (x - 5, 5), (x, 14), (x + 6, 2), (x + 6, 15), (x + 12, 10), (x + 9, 26)], fill=red); d.ellipse((x - 5, 14, x + 5, 25), fill=(255, 235, 90))
    A.paste(im, o); im, d, o = fr(7); d.rectangle((14, 9, 46, 23), outline=red, width=2); d.rectangle((47, 13, 49, 19), fill=red); d.rectangle((17, 12, 21, 20), fill=red); A.paste(im, o)      # low battery
    big = A.resize((1024, 256), Image.NEAREST); px = big.load()
    for y in range(256):
        for x in range(1024):
            if x % 4 == 3 or y % 4 == 3: px[x, y] = tuple(int(c * .35) for c in px[x, y])
    big.save(TEX + "/visor_faces.png")
def label():
    im = Image.new("RGB", (512, 256), (26, 24, 30)); d = ImageDraw.Draw(im); d.rounded_rectangle((14, 14, 497, 241), 26, outline=(255, 196, 40), width=6)
    d.text((256, 96), "PRETENDO", font=ImageFont.truetype(FONT, 92), fill=(255, 240, 210), anchor="mm"); d.text((256, 188), "BITCH 2", font=ImageFont.truetype(FONT, 70), fill=(232, 60, 40), anchor="mm"); im.save(TEX + "/label.png")
faces(); label()
# ---------------- materials
def mat(n, c, r=.45, m=0., e=0., tex=None):
    q = bpy.data.materials.new(n); q.use_nodes = True; b = q.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*[(x / 255) ** 2.2 for x in c], 1); b.inputs["Roughness"].default_value = r; b.inputs["Metallic"].default_value = m
    if e: b.inputs["Emission Color"].default_value = b.inputs["Base Color"].default_value; b.inputs["Emission Strength"].default_value = e
    if tex:
        t = q.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.abspath(tex)); q.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
        if e: q.node_tree.links.new(t.outputs[0], b.inputs["Emission Color"])
    return q
BLK = mat("kit_black", (28, 27, 33), .5); GRY = mat("kit_grey", (78, 78, 90), .42, .2); RUB = mat("kit_rubber", (16, 16, 19), .85); MUS = mat("kit_mustard", (240, 176, 20), .34); KET = mat("kit_ketchup", (205, 38, 26), .32); CRM = mat("kit_cream", (238, 226, 200), .5)
STR = mat("kit_strap", (120, 30, 36), .9); STL = mat("kit_steel", (150, 150, 158), .28, .9); BUN = mat("kit_bun", (214, 146, 66), .6); SAU = mat("kit_sausage", (176, 62, 34), .25); CHI = mat("kit_chili", (110, 34, 14), .35); GLW = mat("kit_glow", (60, 230, 255), .3, 0, 3.); LAB = mat("kit_label", (255, 255, 255), .4, 0, 0, TEX + "/label.png"); LED = mat("kit_led", (255, 255, 255), .3, 0, 2.2, TEX + "/visor_faces.png")
# ---------------- shapes (game axes)
class P:
    def __init__(s, n): s.n = n; s.o = []
    def add(s, o, m): o.data.materials.append(m); s.o.append(o); return o
    def box(s, c, d, m, bev=.004, seg=3, rot=(0, 0, 0), taper=None):
        bpy.ops.mesh.primitive_cube_add(size=1, location=G(*c)); o = bpy.context.object; o.scale = (d[0], d[2], d[1]); o.rotation_euler = (rot[0], -rot[2] if rot[2] else 0, rot[1]); bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        if taper:
            for v in o.data.vertices: k = taper(v.co.x, v.co.z, -v.co.y); v.co = Vector((k[0], -k[2], k[1]))
        b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = seg; b.limit_method = "ANGLE"; b.angle_limit = .5; return s.add(o, m)
    def cyl(s, c, r, h, m, ax="z", bev=.0015, n=20, r2=None):
        bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r, radius2=r if r2 is None else r2, depth=h, location=G(*c)); o = bpy.context.object; o.rotation_euler = {"z": (math.pi / 2, 0, 0), "y": (0, 0, 0), "x": (0, math.pi / 2, 0)}[ax]
        if bev: b = o.modifiers.new("b", "BEVEL"); b.width = bev; b.segments = 2; b.limit_method = "ANGLE"
        return s.add(o, m)
    def ball(s, c, d, m, n=18): bpy.ops.mesh.primitive_uv_sphere_add(segments=n, ring_count=n // 2, radius=1, location=G(*c)); o = bpy.context.object; o.scale = (d[0], d[2], d[1]); return s.add(o, m)
    def tube(s, pts, r, m, res=2, cyc=False, flat=None):
        cu = bpy.data.curves.new("c", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = res; cu.use_fill_caps = True; sp = cu.splines.new("NURBS" if len(pts) > 3 else "POLY"); sp.points.add(len(pts) - 1)
        for q, p in zip(sp.points, pts): q.co = (*G(*p), 1)
        sp.use_cyclic_u = cyc; sp.use_endpoint_u = not cyc; sp.resolution_u = 4; o = bpy.data.objects.new("t", cu); SC.objects.link(o); bpy.context.view_layer.objects.active = o; bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.ops.object.convert(target="MESH"); return s.add(bpy.context.object, m)
    def quad(s, c, w, h, m, uv=(0, 0, 1, 1), n=1, curve=0., back=False):      # a picture facing +Z (or -Z), bent round Y by `curve`
        V, F, U = [], [], []
        for i in range(n + 1):
            x = (i / n - .5) * w; z = -curve * (2 * x / w) ** 2
            for y, v in ((-h / 2, uv[1]), (h / 2, uv[3])): V.append(G(c[0] + (-x if back else x), c[1] + y, c[2] + z)); U.append((uv[0] + (uv[2] - uv[0]) * i / n, v))
        for i in range(n): F.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
        me = bpy.data.meshes.new("q"); me.from_pydata(V, [], F); l = me.uv_layers.new(name="UVMap")
        for f in me.polygons:
            for li in f.loop_indices: l.data[li].uv = U[me.loops[li].vertex_index]
        o = bpy.data.objects.new("q", me); SC.objects.link(o); return s.add(o, m)
    def done(s):
        bpy.ops.object.select_all(action="DESELECT")
        for o in s.o:
            if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
            o.data.uv_layers[0].name = "UVMap"; o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.shade_smooth()
            for md in list(o.modifiers): bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier=md.name)
        bpy.context.view_layer.objects.active = s.o[0]; bpy.ops.object.join(); o = bpy.context.object; o.name = o.data.name = s.n; bpy.ops.object.transform_apply(location=False, rotation=True, scale=True); SC2 = o.location.copy(); o.data.transform(__import__("mathutils").Matrix.Translation(SC2)); o.location = (0, 0, 0)
        bpy.ops.object.shade_smooth_by_angle(angle=.7); return o
def pad(name, side):      # side -1 = his left hand (mustard), +1 = right (ketchup). Held upright, face to +Z, rail towards the console
    p = P(name); C = MUS if side < 0 else KET; w, h, d = .046, .138, .034
    def sh(x, y, z): k = .5 + .5 * (-1 if side < 0 else 1) * x / (w / 2); return x, y * (1 - .10 * k), z * (1 + .10 * math.cos(y / h * 3)) + (-.006 * (1 - math.cos(y / h * 5)))
    p.box((0, 0, 0), (w, h, d), C, .015, 5, taper=sh); p.box((-side * w * .47, 0, 0), (.006, h * .80, .016), GRY, .002, 2)
    sy = .034 if side < 0 else -.012; by = -.012 if side < 0 else .034
    p.cyl((0, sy, .0185), .0135, .003, RUB); p.cyl((0, sy, .024), .0060, .010, RUB); p.cyl((0, sy, .0305), .0105, .0055, RUB, r2=.0088)
    for a in range(4): q = a * math.pi / 2; p.cyl((.0105 * math.cos(q), by + .0105 * math.sin(q), .0200), .0052, .006, (BLK if side < 0 else CRM))
    p.box((0, -.046 if side < 0 else -.045, .0185), (.011, .011, .004), CRM if side < 0 else GLW, .002, 2); p.box((side * .004, h * .47, -.004), (w * .74, .013, .020), BLK, .005, 3); p.box((side * .004, h * .435, -.0165), (w * .60, .022, .012), BLK, .005, 3)
    for i in range(4): p.box((-side * w * .49, -.03 + i * .02, 0), (.0035, .006, .005), GLW, .0008, 1)
    L = [(0, -h * .47, -.006), (.004 * side, -h * .62, -.012), (.014 * side, -h * .86, -.010), (.008 * side, -h * 1.12, .004), (-.010 * side, -h * 1.10, .008), (-.012 * side, -h * .84, 0), (-.003 * side, -h * .62, -.010)]
    p.tube(L, .0022, STR); p.box((0, -h * .60, -.011), (.010, .012, .007), BLK, .002, 2); return p.done()
def console():
    p = P("Console"); p.box((0, 0, 0), (.212, .118, .015), BLK, .005, 3); p.quad((0, 0, .0077), .186, .098, LED, (0, .5, .25, 1)); p.quad((0, .004, -.0077), .130, .065, LAB, back=True)
    for s in (-1, 1): p.box((s * .1065, 0, 0), (.004, .104, .010), STL, .001, 1)
    for i in range(6): p.box((-.03 + i * .012, .0592, 0), (.007, .002, .006), RUB, .0005, 1)
    return p.done()
def visor():      # origin between the eyes. The console sits in the cradle, screen to his face; the outside carries an LED face
    p = P("Visor")
    def shell(x, y, z): k = (2 * x / .200) ** 2; return x, y * (1 - .16 * k), z - .034 * k
    n = 14; o = p.box((0, .004, .028), (.200, .112, .058), BLK, .012, 4)
    bpy.context.view_layer.objects.active = o; m = o.modifiers; b = m[0]; o.modifiers.remove(b); s = o.modifiers.new("s", "SUBSURF"); s.subdivision_type = "SIMPLE"; s.levels = 4; bpy.ops.object.modifier_apply(modifier="s")
    for v in o.data.vertices:
        x, y, z = shell(v.co.x, v.co.z, -v.co.y); e = (abs(x) / .100) ** 6 + (abs(y) / .056) ** 6; k = 1 / max(1, e) ** (1 / 6); v.co = Vector((x * k, -z, y * k))
    # face pad: dark foam ring that follows the brow, open at the nose
    p.tube([(-.088, .030, -.028), (-.060, .052, -.006), (0, .056, .004), (.060, .052, -.006), (.088, .030, -.028), (.090, -.012, -.032), (.066, -.040, -.012), (.026, -.040, .004), (0, -.020, .010), (-.026, -.040, .004), (-.066, -.040, -.012), (-.090, -.012, -.032)], .013, RUB, 3, cyc=True)
    p.box((0, .002, .068), (.226, .128, .022), GRY, .008, 4); p.box((0, .002, .072), (.212, .116, .018), BLK, .005, 3); p.quad((0, .002, .0815), .196, .098, LED, (.25, .5, .5, 1))
    for s in (-1, 1): p.box((s * .112, .002, .066), (.012, .070, .030), MUS if s > 0 else KET, .005, 3); p.cyl((s * .098, .004, -.008), .017, .012, GRY, "x"); p.box((s * .060, .067, .066), (.020, .007, .016), KET if s > 0 else MUS, .002, 2)
    p.cyl((.085, .070, .052), .0022, .060, STL, "y"); p.ball((.085, .102, .052), (.006, .006, .006), GLW)      # a stupid little antenna
    R = [(-.100, .004, -.010), (-.104, .012, -.060), (-.098, .022, -.120), (-.066, .030, -.178), (0, .034, -.200), (.066, .030, -.178), (.098, .022, -.120), (.104, .012, -.060), (.100, .004, -.010)]
    for dy in (-.010, 0, .010): p.tube([(x * 1.0, y + dy, z) for x, y, z in R], .0062, STR)
    for dx in (-.009, .009): p.tube([(dx, .060, .020), (dx, .112, -.020), (dx, .132, -.080), (dx, .112, -.150), (dx, .040, -.198)], .0056, STR)
    p.box((0, .034, -.202), (.044, .036, .014), BLK, .005, 3); return p.done()
def gun():      # muzzle +Z, grip -Y, origin where the hand holds it
    p = P("Gun"); y = .048
    for s in (-1, 1): p.tube([(s * .013, y, -.02), (s * .015, y, .03), (s * .015, y, .10), (s * .013, y, .15)], .021, BUN, 4); [p.ball((s * .0135, y, z), (.021, .021, .020), BUN) for z in (-.02, .15)]
    p.tube([(0, y + .012, -.035), (0, y + .012, .05), (0, y + .012, .12), (0, y + .012, .178)], .0165, SAU, 4); p.ball((0, y + .012, .180), (.0168, .0168, .014), SAU); p.cyl((0, y + .012, .193), .0078, .006, RUB)
    p.tube([(.007 * math.sin(i * 1.55), y + .0285, -.02 + i * .0135) for i in range(14)], .0040, MUS, 2)
    import random; r = random.Random(4); [p.ball((r.uniform(-.017, .017), y + .021 + r.uniform(0, .004), r.uniform(-.01, .14)), (.007, .005, .008), CHI, 8) for _ in range(20)]
    p.box((0, y - .020, .035), (.028, .022, .110), STL, .005, 3); p.cyl((0, y - .012, .052), .024, .044, STL, "z", .003, 12); [p.cyl((.0155 * math.cos(a), y - .012 + .0155 * math.sin(a), .0755), .0045, .004, RUB, "z", 0, 8) for a in [i * math.pi / 3 for i in range(6)]]
    p.box((0, -.006, -.018), (.030, .094, .040), KET, .012, 4, rot=(.24, 0, 0));
    p.tube([(0, .030, .004), (0, .010, .010), (0, .004, .030), (0, .012, .048), (0, .030, .050)], .0035, STL); p.tube([(0, .030, .022), (0, .020, .026), (0, .012, .024)], .0032, BLK); p.box((0, y - .004, -.046), (.010, .046, .014), STL, .003, 2, rot=(-.45, 0, 0)); return p.done()
objs = [pad("PadL", -1), pad("PadR", 1), console(), visor(), gun()]
for o in objs: print(o.name, len(o.data.polygons), [round(v, 3) for v in o.dimensions], len(o.data.materials))
bpy.ops.object.select_all(action="SELECT"); bpy.ops.export_scene.gltf(filepath=os.path.abspath(OUT), export_format="GLB", use_selection=True, export_apply=True, export_yup=True, export_image_format="AUTO")
