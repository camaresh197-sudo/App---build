# jeff_hands.py (v46): Jeff's hands, exec'd into build_jeff.py's globals inside the arm loop (s, sx, wr, el set), in place
# of the old icosphere palm and tube fingers (user: "Massively increase their quality", the hybrid rig's finger bones).
# The skin is Blender Studio's CC0 "Hand - Realistic" (base/human_base_parts.blend; wrist up, palm +Y, thumb +X), cut just above the wrist so its stub hides inside the arm tube, scaled to Jeff
# and turned so it hangs along the hand bone, palm to the thigh, thumb forward. Its finger joints are found from the
# mesh itself (below the webbing each finger is its own piece: slices give its centre line, the knuckle sits ~2 cm
# above the web, the joints at 45% and 73% from knuckle to tip; the thumb from its own piece). Three bones per digit
# (thumb/index/middle/ring/pinky .1 .2 .3, 30 in all) and a relaxed curl baked into the rest pose (the actions key
# every body bone at rest, so rest is how the hand looks unless an action says otherwise). Pink nails.
# Exports per side: HAND_BONES[s] {name: (head, tail, parent)}, HAND_W[s] (per-vertex weights), HAND_PALM[s].
if "HAND_BONES" not in globals():
    HAND_BONES, HAND_W, HAND_PALM = {}, {}, {}
    NAIL = mat("nail", "ff3fa4", 0.2)
    _hl = bpy.data.libraries.load(os.path.join(JEFF_DIR, "base", "human_base_parts.blend"), link=False)
    with _hl as (_hs, _hd):
        _hd.meshes = ["hand"]
    _HAND_SRC = _hd.meshes[0]
    def _hand_rig_asset():
        """finger chains in asset space: {digit: [p0 (knuckle/CMC), p1, p2, tip]} and the wrist centre"""
        bm = bmesh.new(); bm.from_mesh(_HAND_SRC); bm.verts.ensure_lookup_table()
        def comps(pred):
            S = {v.index for v in bm.verts if pred(v.co)}
            seen, out = set(), []
            for i in S:
                if i in seen: continue
                st, c = [i], []; seen.add(i)
                while st:
                    u = st.pop(); c.append(u)
                    for e in bm.verts[u].link_edges:
                        w = e.other_vert(bm.verts[u]).index
                        if w in S and w not in seen: seen.add(w); st.append(w)
                out.append(c)
            return out
        fingers = sorted([c for c in comps(lambda p: p.z < 0.218) if len(c) > 50],
                         key=lambda c: sum(bm.verts[i].co.x for i in c) / len(c))
        assert len(fingers) == 4, "expected 4 fingers below the web, got %d" % len(fingers)
        chains = {}
        for name, c, ext in zip(("pinky", "ring", "middle", "index"), fingers, (0.018, 0.022, 0.024, 0.022)):
            pts = [bm.verts[i].co for i in c]
            tip = min(pts, key=lambda p: p.z)
            zt = tip.z
            def cen(z, pts=pts):
                sl = [p for p in pts if abs(p.z - z) < 0.004]
                return sum(sl, Vector()) / len(sl)
            a = cen(0.212); b = cen(zt + 0.018)
            dirn = (a - b).normalized()                          # tip -> web, up the finger
            mcp = a + dirn * ext
            tipc = b - dirn * ((b - tip).dot(-dirn))
            L = (tipc - mcp)
            chains[name] = [mcp, mcp + L * 0.45, mcp + L * 0.73, tipc]
        th = [bm.verts[i].co for c in comps(lambda p: p.x > 1.462 and p.z > 0.232) for i in c]
        ttip = min(th, key=lambda p: p.z)
        tm = [p for p in th if p.z > 0.295]
        tmcp = sum(tm, Vector()) / len(tm)
        cmc = Vector((1.44, tmcp.y, 0.336))
        chains["thumb"] = [cmc, tmcp, tmcp + (ttip - tmcp) * 0.55, ttip]
        sl = [v.co for v in bm.verts if abs(v.co.z - 0.355) < 0.003]
        wrist = sum(sl, Vector()) / len(sl)
        bm.free()
        return chains, wrist
    HAND_CHAINS_A, HAND_WRIST_A = _hand_rig_asset()
    # relaxed curl, degrees at the three joints of each digit (index straightest, pinky most curled)
    CURL0 = {"thumb": (6, 10, 12), "index": (10, 18, 10), "middle": (14, 26, 14), "ring": (18, 32, 16), "pinky": (22, 36, 18)}
    DIGITS = ("thumb", "index", "middle", "ring", "pinky")
    CURL = {d: (0, 0, 0) for d in DIGITS} if os.environ.get("JEFF_NOCURL") else CURL0

def _smf(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def _seg_d(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared)); return (p - (a + ab * t)).length

def build_hand(s, sx, wr):
    wr = Vector(wr)
    tip_end = Vector((0.7 * sx, -0.04, 0.85))
    A = (tip_end - wr).normalized()                                # wrist -> fingers
    N = Vector((-0.9 * sx, 0.35, 0.0)); N = (N - A * N.dot(A)).normalized()   # the palm faces the thigh, a touch back
    T = -(A.cross(N)) if sx > 0 else A.cross(N)
    # asset frame: long axis -Z, palm +Y, thumb +X (a right hand's chirality: the left one is its mirror)
    Ra = Matrix(((0, 0, -1), (0, 1, 0), (1, 0, 0))).transposed()   # columns: A_a, N_a (palm +Y), T_a (thumb +X)
    Rj = Matrix((A, N, T)).transposed()
    K = 1.12
    def to_j(p):
        q = Ra.transposed() @ (p - HAND_WRIST_A)                    # asset -> (along, palm, thumb) coordinates
        return wr + A * 0.012 + Rj @ (q * K)
    chains = {d: [to_j(p) for p in HAND_CHAINS_A[d]] for d in DIGITS}
    me = _HAND_SRC.copy(); me.name = "hand_" + s
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.385], context="VERTS")   # the forearm stub
    for v in bm.verts: v.co = to_j(v.co)
    if sx > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.normal_update()
    # weights: the hand bone and each digit's three segments, by distance (^6, top 4)
    segs = [("hand." + s, wr, (chains["middle"][0] + chains["index"][0]) * 0.5)]
    for d in DIGITS:
        c = chains[d]
        for k in range(3): segs.append(("%s.%d.%s" % (d, k + 1, s), c[k], c[k + 1]))
    # each vertex belongs to one digit (the nearest chain); its weights blend only the hand bone and that digit's
    # three segments (blending in a neighbour finger's bones shredded the fingers when they curled)
    W = []
    for v in bm.verts:
        dd = min(DIGITS, key=lambda d: min(_seg_d(v.co, chains[d][k], chains[d][k + 1]) for k in range(3)))
        cand = [segs[0]] + [x for x in segs if x[0].startswith(dd + ".")]
        ws = [(1.0 / (_seg_d(v.co, a, b) ** 4 + 1e-12), n) for n, a, b in cand]
        # the hand bone takes everything behind the knuckle (thumb: behind its CMC joint)
        c0, c1 = chains[dd][0], chains[dd][1]
        t = (v.co - c0).dot((c1 - c0).normalized())
        back = _smf(-t / 0.012 + 0.5) if dd != "thumb" else _smf(-t / 0.01 + 0.5)
        tot = sum(w for w, _ in ws)
        out = {n: (w / tot) * (1 - back) for w, n in ws}
        out["hand." + s] = out.get("hand." + s, 0.0) + back
        W.append({n: x for n, x in out.items() if x > 0.01})
    # smooth the weights over the surface (a hard digit split tore the palm and the webs when the fingers curled)
    bm.verts.ensure_lookup_table()
    nb = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    for _ in range(8):
        W2 = []
        for i, ws in enumerate(W):
            acc = {n: x * 0.5 for n, x in ws.items()}
            for j in nb[i]:
                for n, x in W[j].items(): acc[n] = acc.get(n, 0.0) + 0.5 * x / len(nb[i])
            W2.append(acc)
        W = W2
    W = [dict(sorted(ws.items(), key=lambda kv: -kv[1])[:4]) for ws in W]
    W = [{n: x / sum(ws.values()) for n, x in ws.items() if x / sum(ws.values()) > 0.01} for ws in W]
    # relaxed curl, linear blend: each digit's segments rotate about their joints toward the palm (-N)
    def seg_mat(d, k):
        c = chains[d]
        M = Matrix.Identity(4)
        for j in range(k + 1):
            dirn = (c[j + 1] - c[j]).normalized()
            ax = dirn.cross(N).normalized()                            # flexion: the tip swings toward the palm
            if d == "thumb": ax = dirn.cross((N * 0.7 - T * 0.3).normalized()).normalized()
            piv = M @ c[j]
            M = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(CURL[d][j]), 4, ax) @ Matrix.Translation(-piv) @ M
        return M
    mats = {"hand." + s: Matrix.Identity(4)}
    for d in DIGITS:
        for k in range(3): mats["%s.%d.%s" % (d, k + 1, s)] = seg_mat(d, k)
    for v, ws in zip(bm.verts, W):
        p = v.co.copy()
        tw = sum(ws.values())                      # offsets, not positions: weights a hair short of 1 pulled verts to the origin
        v.co = p + sum(((mats[n] @ p - p) * (w / tw) for n, w in ws.items()), Vector())
    for d in DIGITS:                                                   # the joints, curled the same way
        c = chains[d]
        new = [c[0]] + [mats["%s.%d.%s" % (d, k + 1, s)] @ c[k + 1] for k in range(3)]
        chains[d] = new
    # nails: the back of the last 45% of each distal segment
    bm.normal_update()
    nails = 0
    for f in bm.faces:
        cc = f.calc_center_median()
        for d in DIGITS:
            a, b = chains[d][2], chains[d][3]
            ab = b - a; t = (cc - a).dot(ab) / ab.length_squared
            if 0.5 < t < 1.02 and _seg_d(cc, a, b) < 0.012 and f.normal.dot(N) < -0.45:
                f.material_index = 1; nails += 1; break
    bm.to_mesh(me); bm.free()
    # the asset carries custom split normals: once the hand is turned they light it as if unturned (lumps everywhere)
    ca = me.attributes.get("custom_normal")
    if ca: me.attributes.remove(ca)
    if me.has_custom_normals: me.normals_split_custom_set([(0.0, 0.0, 0.0)] * len(me.loops))
    o = bpy.data.objects.new("hand_" + s, me); scn.collection.objects.link(o)
    me.materials.clear(); me.materials.append(SKIN); me.materials.append(NAIL)
    for pg in me.polygons: pg.use_smooth = True
    HAND_BONES[s] = {}
    for d in DIGITS:
        c = chains[d]
        for k in range(3):
            HAND_BONES[s]["%s.%d.%s" % (d, k + 1, s)] = (tuple(c[k]), tuple(c[k + 1]), "hand." + s if k == 0 else "%s.%d.%s" % (d, k, s))
    HAND_W[s] = W
    HAND_PALM[s] = (wr + (chains["middle"][0] - wr) * 0.6 - N * 0.012)
    print("HAND %s: %d faces, %d nail faces, palm %s" % (s, len(me.polygons), nails, tuple(round(c, 3) for c in HAND_PALM[s])))

build_hand(s, sx, wr)
