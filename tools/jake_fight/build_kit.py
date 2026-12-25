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
NX, NY, SS = 80, 40, 6      # LED dots per eye screen, and how finely each is drawn before it is sampled
def ball(r, squish=1.0, tilt=0.0, dim=1.0):      # one eye: a red-over-white capture ball, its band and button dark
    R = int(r * SS); c = lambda v: tuple(int(x * dim) for x in v); im = Image.new("RGBA", (R * 2 + 4, R * 2 + 4)); d = ImageDraw.Draw(im); box = (2, 2, R * 2 + 1, R * 2 + 1); m = R + 2
    d.ellipse(box, fill=c((245, 245, 250))); d.pieslice(box, 180, 360, fill=c((240, 36, 30)))
    d.ellipse((m - R * .66, m - R * .72, m - R * .34, m - R * .44), fill=c((255, 190, 180)))
    d.rectangle((0, m - R * .11, R * 2 + 4, m + R * .11), fill=(0, 0, 0, 255))
    d.ellipse((m - R * .40, m - R * .40, m + R * .40, m + R * .40), fill=(0, 0, 0, 255)); d.ellipse((m - R * .24, m - R * .24, m + R * .24, m + R * .24), fill=c((255, 255, 255)))
    cut = Image.new("L", im.size, 0); ImageDraw.Draw(cut).ellipse(box, fill=255); im.putalpha(cut)
    if squish != 1.0: im = im.resize((im.width, max(1, int(im.height * squish))), Image.LANCZOS)
    if tilt: im = im.rotate(tilt, Image.BICUBIC, expand=True)
    return im
def faces():      # what the outside of the visor shows: 4 x 4 frames, LED dots
    W, H = NX * SS, NY * SS; EX = (22, 58)
    def P(*q): return [(x * SS, y * SS) for x, y in q]
    def put(im, k, cx, cy): im.paste(k, (int(cx * SS - k.width / 2), int(cy * SS - k.height / 2)), k)
    def eyes(im, r=14.5, cy=21, **kw):
        for x in EX: put(im, ball(r, **kw), x, cy)
    def lid(d, s, yo, yi, col=(255, 255, 255), w=2.6):      # cut the top off eye s along a line: yo = height at the outer side, yi = at the nose side
        x = EX[s]; ya, yb = (yo, yi) if s == 0 else (yi, yo); a, b = (x - 17, ya), (x + 17, yb)
        d.polygon(P((x - 17, -2), (x + 17, -2), b, a), fill=(0, 0, 0)); d.line(P(a, b), fill=col, width=int(w * SS))
    frames = []
    def frame(fn): im = Image.new("RGB", (W, H)); fn(im, ImageDraw.Draw(im)); frames.append(im)
    def boot(im, d): put(im, ball(12, tilt=30), 40, 15); d.rectangle(P((12, 32), (68, 37)), outline=(60, 230, 255), width=SS); d.rectangle(P((14, 33.5), (48, 35.5)), fill=(60, 230, 255))
    def angry(im, d): eyes(im); [lid(d, s, 8, 19, (255, 70, 40), 3.6) for s in (0, 1)]
    def hurt(im, d):
        for s, x in enumerate(EX): put(im, ball(15, .42, 24 if s else -24), x, 22)
        for x, k in ((3, 1), (77, -1)): [d.line(P((x, y), (x + 5 * k, y + 2)), fill=(255, 255, 255), width=int(1.6 * SS)) for y in (4, 10)]
    def happy(im, d):
        eyes(im, 15.5, 25)
        for x in EX: d.ellipse(P((x - 13, 22), (x + 13, 48)), fill=(0, 0, 0))
        d.rectangle(P((0, 28), (80, 40)), fill=(0, 0, 0))
    def aim(im, d):
        put(im, ball(13, .16), EX[0], 22); put(im, ball(12), EX[1], 20); x, y = EX[1], 20
        d.ellipse(P((x - 16, y - 16), (x + 16, y + 16)), outline=(120, 255, 90), width=int(1.4 * SS))
        for a, b in (((x - 20, y), (x - 13, y)), ((x + 13, y), (x + 20, y)), ((x, y - 20), (x, y - 13)), ((x, y + 13), (x, y + 20))): d.line(P(a, b), fill=(120, 255, 90), width=int(1.6 * SS))
    def gg(im, d):
        eyes(im, 13, 15); [lid(d, s, 14, 14) for s in (0, 1)]
        G5 = {"G": "01110/10000/10000/10111/10001/10001/01110", "E": "11111/10000/10000/11110/10000/10000/11111", "Z": "11111/00001/00010/00100/01000/10000/11111", " ": "000/000/000/000/000/000/000"}; x = (NX - 27) // 2      # lettered dot by dot
        for ch in "GG EZ":
            rows = G5[ch].split("/")
            for j, row in enumerate(rows):
                for i, bit in enumerate(row):
                    if bit == "1": d.rectangle(((x + i) * SS, (31 + j) * SS, (x + i + 1) * SS - 1, (32 + j) * SS - 1), fill=(120, 255, 90))
            x += len(rows[0]) + 1
    def fire(im, d):
        for x in EX:
            d.polygon(P((x - 16, 24), (x - 18, 6), (x - 9, 13), (x - 8, 0), (x - 1, 10), (x + 6, -1), (x + 9, 12), (x + 17, 5), (x + 16, 24)), fill=(255, 110, 20))
            d.polygon(P((x - 11, 22), (x - 10, 11), (x - 4, 16), (x, 6), (x + 5, 15), (x + 11, 11), (x + 11, 22)), fill=(255, 210, 40))
        eyes(im, 13, 25)
        for s in (0, 1): x = EX[s]; a, b = ((x - 15, 12), (x + 15, 22)) if s == 0 else ((x - 15, 22), (x + 15, 12)); d.line(P(a, b), fill=(0, 0, 0), width=4 * SS)
    def low(im, d):
        eyes(im, 13, 17, dim=.42); [lid(d, s, 13, 17, (90, 90, 100), 2) for s in (0, 1)]
        d.rectangle(P((31, 31), (47, 39)), outline=(255, 50, 40), width=int(1.4 * SS)); d.rectangle(P((47, 33), (50, 37)), fill=(255, 50, 40)); d.rectangle(P((33, 33), (36, 37)), fill=(255, 50, 40))
    def calm(im, d): eyes(im)
    def blink(im, d): eyes(im, 14.5, 23, squish=.14)
    def yell(im, d): eyes(im, 17, 22); [lid(d, s, 2, 13, (255, 70, 40), 4) for s in (0, 1)]
    def shock(im, d):
        eyes(im, 9, 24)
        for x in EX: d.ellipse(P((x - 14, 10), (x + 14, 38)), outline=(255, 255, 255), width=int(1.8 * SS)); d.arc(P((x - 13, 1), (x + 13, 17)), 210, 330, fill=(255, 255, 255), width=int(2.2 * SS))
    def sad(im, d):
        eyes(im, 14, 22); [lid(d, s, 25, 10, (255, 255, 255), 2.4) for s in (0, 1)]
        d.polygon(P((9, 29), (13, 36), (9, 39), (5, 36)), fill=(60, 200, 255))
    def smug(im, d):
        eyes(im, 14, 22); lid(d, 0, 19, 21); lid(d, 1, 13, 16); d.line(P((47, 6), (69, 2)), fill=(255, 255, 255), width=int(2.4 * SS))
    def dizzy(im, d):
        put(im, ball(14, tilt=140), EX[0], 23); put(im, ball(14, tilt=-105), EX[1], 19)
        for x, y in ((40, 7), (6, 6), (74, 34)): [d.line(P((x - a, y - b), (x + a, y + b)), fill=(255, 210, 40), width=int(1.3 * SS)) for a, b in ((4, 0), (0, 4), (2.6, 2.6), (2.6, -2.6))]
    for f in (boot, angry, hurt, happy, aim, gg, fire, low, calm, blink, yell, shock, sad, smug, dizzy, blink): frame(f)
    big = Image.new("RGB", (NX * 16, NY * 16))
    for i, im in enumerate(frames): big.paste(im.resize((NX, NY), Image.BOX).resize((NX * 4, NY * 4), Image.NEAREST), (i % 4 * NX * 4, i // 4 * NY * 4))
    px = big.load()
    for y in range(big.height):
        for x in range(big.width):
            if x % 4 == 3 or y % 4 == 3: px[x, y] = tuple(int(c * .4) for c in px[x, y])
    big.save(TEX + "/visor_faces.png")
def game():      # what Jake himself sees: the game, running
    im = Image.new("RGB", (512, 256)); d = ImageDraw.Draw(im); F = lambda n: ImageFont.truetype(FONT, n)
    for y in range(256): d.line((0, y, 511, y), fill=(int(20 + y * .5), int(60 + y * .35), int(200 - y * .2)))
    d.rectangle((0, 196, 511, 255), fill=(74, 38, 110)); d.line((0, 196, 511, 196), fill=(80, 255, 230), width=6)
    d.text((256, 36), "PRETENDO BITCH 2", font=F(44), fill=(255, 245, 220), anchor="mm", stroke_width=4, stroke_fill=(20, 10, 30))
    for x, c, w in ((24, (120, 255, 90), 170), (298, (255, 80, 50), 120)): d.rectangle((x, 66, x + 190, 88), fill=(20, 10, 30)); d.rectangle((x + 4, 70, x + 4 + w, 84), fill=c)
    d.rectangle((108, 140, 148, 196), fill=(214, 40, 34)); d.ellipse((110, 106, 146, 144), fill=(214, 160, 120)); d.ellipse((76, 104, 180, 124), fill=(246, 236, 200)); d.ellipse((106, 82, 150, 116), fill=(246, 236, 200))
    d.rectangle((362, 134, 412, 196), fill=(150, 96, 44)); d.ellipse((368, 98, 408, 140), fill=(230, 180, 140)); d.pieslice((364, 90, 412, 126), 180, 360, fill=(100, 62, 30)); d.rectangle((362, 112, 414, 124), fill=(20, 20, 24))
    d.text((256, 150), "VS", font=F(70), fill=(255, 196, 40), anchor="mm", stroke_width=5, stroke_fill=(120, 20, 20))
    d.text((256, 228), "PLAYER 1: JAKE", font=F(30), fill=(120, 255, 240), anchor="mm"); im.save(TEX + "/game.png")
def label():
    im = Image.new("RGB", (512, 256), (26, 24, 30)); d = ImageDraw.Draw(im); d.rounded_rectangle((14, 14, 497, 241), 26, outline=(255, 196, 40), width=6)
    d.text((256, 96), "PRETENDO", font=ImageFont.truetype(FONT, 92), fill=(255, 240, 210), anchor="mm"); d.text((256, 188), "BITCH 2", font=ImageFont.truetype(FONT, 70), fill=(232, 60, 40), anchor="mm"); im.save(TEX + "/label.png")
faces(); game(); label()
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
SCR = mat("kit_game", (255, 255, 255), .25, 0, 1.6, TEX + "/game.png")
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
    p.box((0, -h * .50, -.006), (.011, .012, .008), BLK, .002, 2); return p.done()      # the clasp; the strap itself runs to his wrist (rig_jake.gd)
def console():
    p = P("Console"); p.box((0, 0, 0), (.212, .118, .015), BLK, .005, 3); p.quad((0, 0, -.0078), .188, .100, SCR, back=True); p.quad((0, .004, .0078), .130, .065, LAB)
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
    p.box((0, .002, .068), (.226, .128, .022), GRY, .008, 4); p.box((0, .002, .072), (.212, .116, .018), BLK, .005, 3); p.quad((0, .002, .0815), .196, .098, LED); p.quad((0, .006, -.004), .168, .078, SCR, n=14, curve=.024, back=True)      # outside: the eyes. Inside: the game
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
