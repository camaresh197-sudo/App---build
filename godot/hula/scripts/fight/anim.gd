extends RefCounted
# Poses for the platform fight, shared by both fighters. A pose is a flat array of N numbers; a clip is a list of keys
# [frame, {channel: value}, ease] in 60ths of a second. A key only names what changes; the rest carries over from the key before it.
# Everything is in the fighter's own frame: +z = the way he faces, +y = up, x of a limb = outward from the body (so mirroring is a swap).
#  p  pelvis offset from standing (m)      pr pelvis turn  sp spine  ch chest  (deg: x forward bend, y turn to his left, z lean)
#  hd head: where he looks (deg), held level by hk (1 = eyes stay on the target whatever the body does, 0 = follows the chest)
#  fl whole body about his middle (deg): x flip forward, y spin, z cartwheel
#  lh rh  hand from the shoulder, 1 = arm straight      el er elbow: 0 tucked down, 1 flared out, 2 up     tl tr wrist: 0 thumb up, 1 palm down, -1 palm up
#  gl gr  fist (0 open, 1 closed)      lf rf foot (out, up, forward, m from its standing spot)   al ar toes down (deg)   yl yr toes out (deg)   sy stretch
const CH3 := {"p": 0, "pr": 3, "sp": 6, "ch": 9, "hd": 12, "fl": 15, "lh": 18, "rh": 21, "lf": 24, "rf": 27}
const CH1 := {"el": 30, "er": 31, "tl": 32, "tr": 33, "gl": 34, "gr": 35, "al": 36, "ar": 37, "yl": 38, "yr": 39, "hk": 40, "sy": 41, "dy": 42, "wl": 43, "wr": 44}
const N := 45
const DEG := [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 36, 37, 38, 39]

static func blank() -> PackedFloat32Array:
	var a := PackedFloat32Array(); a.resize(N); a.fill(0.0); a[41] = 1.0; a[40] = 1.0
	return a

static func put(base: PackedFloat32Array, d: Dictionary) -> PackedFloat32Array:
	var a := base.duplicate()
	for k in d:
		var v = d[k]
		if CH3.has(k):
			var i: int = CH3[k]; var w: Vector3 = v
			var r: bool = k in ["pr", "sp", "ch", "hd", "fl"]
			for c in 3: a[i + c] = deg_to_rad(w[c]) if r else w[c]
		elif CH1.has(k):
			var i1: int = CH1[k]
			a[i1] = deg_to_rad(float(v)) if i1 in DEG else float(v)
		else: push_error("anim: no channel " + str(k))
	return a

# -> {"t": [frames], "k": [poses], "e": [eases], "n": length, "loop": bool, "in": blend-in frames}
static func clip(stance: PackedFloat32Array, keys: Array, loop := false, blend := 4.0) -> Dictionary:
	var ts := PackedFloat32Array()
	var o := {"t": ts, "k": [], "e": [], "loop": loop, "in": blend, "n": 0.0}
	var cur := stance
	for q in keys:
		cur = put(cur, q[1])
		ts.append(float(q[0])); o.k.append(cur); o.e.append(q[2] if q.size() > 2 else "s")
	o.t = ts; o.n = float(keys[-1][0])
	return o

# Retime one whole move uniformly to `total` frames. A move entry in moves_*.gd sets "len": N and
# roster.clips() calls this before caching, so the pose clip, "end", hit windows "hb" and every
# frame-numbered event in the dict stay in step (frames_*.tres is generated from the retimed move).
const RT_FRAME := ["end", "hold", "iasa", "trap", "quake_at", "rainbow_beam", "pat_charge", "pat_geyser", "baby", "cut_cord", "call_baby", "diva_flash", "yell"]
const RT_RANGE := ["puke", "sick", "belly", "inv", "draw", "aim", "disco_jet", "chili_dog", "runs", "eat", "cry"]   # every entry is a frame
const RT_LIST := ["shots"]                                                                                   # [frame, ...]
static func retime(mv: Dictionary, total: float) -> void:
	var c: Dictionary = mv.clip
	var cur := float(mv.get("end", c.n))
	if cur <= 0.0 or total <= 0.0 or is_equal_approx(cur, total): return
	var k := total / cur
	var nt := PackedFloat32Array(); nt.resize(c.t.size())
	for i in c.t.size(): nt[i] = float(c.t[i]) * k
	c.t = nt; c.n = float(c.n) * k
	for key in RT_FRAME:
		if mv.has(key): mv[key] = roundi(float(mv[key]) * k)
	for key in RT_RANGE:
		if mv.has(key):
			var a: Array = (mv[key] as Array).duplicate()
			for i in a.size():
				if a[i] is String: continue
				a[i] = roundi(float(a[i]) * k)
			mv[key] = a
	for key in RT_LIST:
		if mv.has(key):
			var l: Array = []
			for v in mv[key]: l.append(roundi(float(v) * k))
			mv[key] = l
	for key in ["lunge", "warp"]:      # [from, to, last value is not a frame]
		if mv.has(key):
			var g: Array = (mv[key] as Array).duplicate()
			g[0] = roundi(float(g[0]) * k); g[1] = roundi(float(g[1]) * k); mv[key] = g
	if mv.has("proj"):                 # [frame, name]
		var pj: Array = (mv["proj"] as Array).duplicate()
		pj[0] = roundi(float(pj[0]) * k); mv.proj = pj
	if mv.has("hb"):
		for w in mv.hb:
			if w is Array and w.size() == 2:
				var on := maxi(0, roundi(float(w[0]) * k))
				w[0] = on; w[1] = maxi(on + 1, roundi(float(w[1]) * k))
	if mv.has("sfx"):
		for s in mv.sfx:
			if s is Array and s.size() > 0: s[0] = roundi(float(s[0]) * k)
	if mv.has("vel"):
		for v in mv.vel:
			if v is Array and v.size() > 0: v[0] = roundi(float(v[0]) * k)
	if mv.has("tr"):
		for t in mv.tr:
			if t is Array and t.size() >= 3:
				t[1] = roundi(float(t[1]) * k); t[2] = roundi(float(t[2]) * k)

static func ease_f(e: String, x: float) -> float:
	match e:
		"l": return x
		"i": return x * x * x                               # slow start, hits hard at the end
		"o": return 1.0 - pow(1.0 - x, 3.0)                 # snaps off, settles
		"x": return 1.0 - pow(1.0 - x, 5.0)                 # explodes
		"b": var s := 1.9; var f := x - 1.0; return f * f * ((s + 1.0) * f + s) + 1.0      # overshoots
		"h": return 0.0 if x < 1.0 else 1.0
	return x * x * (3.0 - 2.0 * x)

static func sample(c: Dictionary, f: float) -> PackedFloat32Array:
	var t: PackedFloat32Array = c.t; var n := t.size()
	if n == 1: return c.k[0]
	if c.loop: f = fposmod(f, float(c.n))
	if f <= t[0]: return c.k[0]
	if f >= t[n - 1]: return c.k[n - 1]
	var i := 1
	while t[i] < f: i += 1
	return mix(c.k[i - 1], c.k[i], ease_f(c.e[i], (f - t[i - 1]) / maxf(t[i] - t[i - 1], 0.001)))

static func mix(a: PackedFloat32Array, b: PackedFloat32Array, k: float) -> PackedFloat32Array:
	if k <= 0.0: return a
	if k == 1.0: return b
	var o := PackedFloat32Array(); o.resize(N)
	for i in N: o[i] = a[i] + (b[i] - a[i]) * k
	return o

static func mirror(a: PackedFloat32Array) -> PackedFloat32Array:
	var o := a.duplicate()
	for i in [0, 4, 5, 7, 8, 10, 11, 13, 14, 16, 17]: o[i] = -a[i]
	for i in 3:
		o[18 + i] = a[21 + i]; o[21 + i] = a[18 + i]; o[24 + i] = a[27 + i]; o[27 + i] = a[24 + i]
	for i in [30, 32, 34, 36, 38, 43]: o[i] = a[i + 1]; o[i + 1] = a[i]
	return o

static func v3(a: PackedFloat32Array, i: int) -> Vector3: return Vector3(a[i], a[i + 1], a[i + 2])
static func eul(a: PackedFloat32Array, i: int, k := 1.0) -> Basis: return Basis.from_euler(Vector3(a[i], a[i + 1], a[i + 2]) * k)

# two-bone reach. Returns [mid joint, end, dir 1, dir 2, hinge axis]
static func reach(a: Vector3, tgt: Vector3, l1: float, l2: float, pole: Vector3) -> Array:
	var v := tgt - a
	var d := clampf(v.length(), absf(l1 - l2) + 0.03, (l1 + l2) * 0.9985)
	var u := v.normalized() if v.length() > 0.0001 else Vector3.DOWN
	var pl := pole - u * pole.dot(u)
	pl = pl.normalized() if pl.length() > 0.001 else u.cross(Vector3.RIGHT).normalized()
	var ca := clampf((l1 * l1 + d * d - l2 * l2) / (2.0 * l1 * d), -1.0, 1.0)
	var mid := a + u * l1 * ca + pl * l1 * sqrt(1.0 - ca * ca)
	var e := a + u * d
	return [mid, e, (mid - a).normalized(), (e - mid).normalized(), u.cross(pl).normalized()]

# which way the elbow points
static func elbow(e: float, side: float) -> Vector3:
	var lo := Vector3(0.38 * side, -1.0, -0.55); var out := Vector3(1.0 * side, -0.12, -0.5); var up := Vector3(0.75 * side, 0.9, -0.2)
	return lo.lerp(out, clampf(e, -0.5, 1.0)) if e <= 1.0 else out.lerp(up, minf(e - 1.0, 1.0))
