extends RefCounted
# Dance engine of the pillar cutscene: one set of key poses for the hero's suit AND the backup crew, so they can dance in unison.
# A key is where the pelvis, hands and feet are (metres of the suit); two-bone IK bends the arms and legs, so a foot that does not
# move between two keys stays planted. Keys land ON the beat with a small overshoot (a damped spring, started LEAD beats early).
# View frame: the dancer faces +Z (the camera), "l" is the viewer's left (-x). Angles in degrees; +pitch leans forward, +yaw turns
# toward the viewer's right, +roll tips toward the viewer's left. Mirrored key: "~name"; with a full turn on the way in: "*name".
const LEAD := 0.30
#        pelvis offset        pelvis rot      torso rot        head rot         hand l                hand r               foot l              foot r
const K := {
"sit": [Vector3(0,-.62,-.06), Vector3(-6,0,0), Vector3(-10,0,0), Vector3(-6,0,0), Vector3(-.60,-.30,.30), Vector3(.60,-.30,.30), Vector3(-.30,.06,.70), Vector3(.30,.06,.70)],
"sitow": [Vector3(0,-.56,-.06), Vector3(-10,0,4), Vector3(-16,0,6), Vector3(-26,0,8), Vector3(-.80,.55,.10), Vector3(.34,-.55,-.05), Vector3(-.36,.22,.72), Vector3(.30,.06,.70)],
"sitlook": [Vector3(0,-.62,-.06), Vector3(-6,0,0), Vector3(-14,0,0), Vector3(-34,0,0), Vector3(-.60,-.30,.30), Vector3(.60,.10,.45), Vector3(-.30,.06,.70), Vector3(.30,.06,.70)],
"rest": [Vector3(0,-.03,0), Vector3.ZERO, Vector3.ZERO, Vector3.ZERO, Vector3(-.62,-.50,.16), Vector3(.62,-.50,.16), Vector3(-.27,0,0), Vector3(.27,0,0)],
"hips": [Vector3(0,-.05,0), Vector3.ZERO, Vector3(-5,0,0), Vector3(-4,0,0), Vector3(-.36,-.42,.14), Vector3(.36,-.42,.14), Vector3(-.36,0,0), Vector3(.36,0,0)],
"step": [Vector3(-.24,-.10,0), Vector3(0,10,4), Vector3(5,12,-8), Vector3(0,-10,5), Vector3(-1.02,.14,.25), Vector3(-.10,-.10,.56), Vector3(-.58,0,.02), Vector3(.18,0,-.04)],
"clap": [Vector3(-.14,-.02,0), Vector3.ZERO, Vector3(-3,0,3), Vector3(-6,0,-4), Vector3(-.09,-.20,.64), Vector3(.09,-.20,.64), Vector3(-.40,0,0), Vector3(.02,0,.02)],
"stepup": [Vector3(-.24,-.08,0), Vector3(0,8,5), Vector3(-6,12,-10), Vector3(-12,-14,5), Vector3(-.90,.58,.2), Vector3(-.12,.74,.25), Vector3(-.58,0,.02), Vector3(.18,0,-.04)],
"clapup": [Vector3(-.14,.0,0), Vector3.ZERO, Vector3(-6,0,0), Vector3(-16,0,0), Vector3(-.09,.86,.12), Vector3(.09,.86,.12), Vector3(-.40,0,0), Vector3(.02,0,.02)],
"ptup": [Vector3(.14,-.06,0), Vector3(0,-12,-7), Vector3(-4,-10,8), Vector3(-12,24,0), Vector3(-.36,-.42,.14), Vector3(1.02,.64,.15), Vector3(-.40,0,.06), Vector3(.44,0,-.02)],
"ptdn": [Vector3(-.12,-.14,0), Vector3(0,14,6), Vector3(12,14,-5), Vector3(10,-18,0), Vector3(-.36,-.42,.14), Vector3(-.36,-.40,.44), Vector3(-.40,0,.06), Vector3(.44,0,-.02)],
"roof": [Vector3(-.20,-.06,0), Vector3(0,0,7), Vector3(-4,0,9), Vector3(-12,0,6), Vector3(-.70,.66,.22), Vector3(.10,.76,.25), Vector3(-.44,0,0), Vector3(.36,.09,0)],
"crouch": [Vector3(0,-.36,-.06), Vector3(6,0,0), Vector3(26,0,0), Vector3(-14,0,0), Vector3(-.58,-.30,.36), Vector3(.58,-.30,.36), Vector3(-.42,0,0), Vector3(.42,0,0)],
"jump": [Vector3(0,.26,0), Vector3.ZERO, Vector3(-8,0,0), Vector3(-14,0,0), Vector3(-.52,.72,.1), Vector3(.52,.72,.1), Vector3(-.50,.34,-.10), Vector3(.50,.34,-.10)],
"boxa": [Vector3(-.10,-.06,0), Vector3(0,-12,4), Vector3(0,-14,4), Vector3(0,26,6), Vector3(-.60,.26,.34), Vector3(.14,.62,.26), Vector3(-.40,0,0), Vector3(.30,0,.10)],
"boxb": [Vector3(0,-.12,0), Vector3.ZERO, Vector3(-4,0,0), Vector3(-4,0,0), Vector3(-.86,.40,.05), Vector3(.86,.40,.05), Vector3(-.48,0,0), Vector3(.48,0,0)],
"boxc": [Vector3(.18,-.20,0), Vector3(0,0,-4), Vector3(0,0,8), Vector3(-6,30,0), Vector3(-.40,.76,0), Vector3(1.18,.02,.05), Vector3(-.42,0,-.04), Vector3(.74,0,.06)],
"boxd": [Vector3(0,-.16,0), Vector3(4,0,0), Vector3(14,0,0), Vector3(12,0,0), Vector3(.16,-.30,.48), Vector3(-.16,-.24,.54), Vector3(-.36,0,0), Vector3(.36,0,0)],
"flex": [Vector3(0,-.18,0), Vector3.ZERO, Vector3(-6,0,0), Vector3(-2,0,0), Vector3(-.82,.42,.02), Vector3(.82,.42,.02), Vector3(-.54,0,0), Vector3(.54,0,0)],
"flexs": [Vector3(-.10,-.16,0), Vector3(0,16,3), Vector3(0,18,4), Vector3(0,-34,0), Vector3(-.82,.42,.02), Vector3(.10,-.46,.36), Vector3(-.54,0,0), Vector3(.40,0,.06)],
"knee": [Vector3(.10,0,0), Vector3(0,-8,-3), Vector3(-2,-14,0), Vector3(-4,10,0), Vector3(-.60,-.30,-.12), Vector3(.40,.20,.54), Vector3(-.24,.56,.32), Vector3(.18,0,0)],
"stomp": [Vector3(-.06,-.24,0), Vector3(4,8,0), Vector3(14,8,0), Vector3(-8,-8,0), Vector3(-.76,-.34,.30), Vector3(.76,-.28,.30), Vector3(-.62,0,.06), Vector3(.50,0,0)],
"lift": [Vector3(.12,-.06,0), Vector3(0,0,-6), Vector3(0,0,6), Vector3(0,0,4), Vector3(-1.02,.26,.12), Vector3(1.02,.30,.10), Vector3(-.74,.50,.05), Vector3(.30,0,0)],
"roba": [Vector3(0,-.04,0), Vector3(0,8,0), Vector3(0,10,0), Vector3(0,-34,0), Vector3(-.84,.38,.05), Vector3(.84,-.34,.05), Vector3(-.32,0,0), Vector3(.32,0,0), Vector2(1,1)],
"robb": [Vector3(0,-.04,0), Vector3.ZERO, Vector3(24,0,0), Vector3(6,0,0), Vector3(-.60,-.36,.44), Vector3(.60,-.36,.44), Vector3(-.32,0,0), Vector3(.32,0,0), Vector2(1,1)],
"bow": [Vector3(0,-.10,-.14), Vector3(18,0,0), Vector3(52,0,0), Vector3(18,0,0), Vector3(-1.05,-.06,.0), Vector3(-.04,-.40,.46), Vector3(-.20,0,.24), Vector3(.30,0,-.20)],
"ptfwd": [Vector3(.04,-.16,.10), Vector3(2,-14,0), Vector3(6,-14,0), Vector3(-2,10,0), Vector3(-.36,-.42,.14), Vector3(.30,.12,.80), Vector3(-.40,0,-.20), Vector3(.36,0,.34)],
"wag": [Vector3(-.08,-.05,0), Vector3(0,0,4), Vector3(-3,0,3), Vector3(0,0,10), Vector3(-.36,-.42,.14), Vector3(.34,.36,.50), Vector3(-.36,0,0), Vector3(.36,0,0)],
"wag2": [Vector3(.08,-.05,0), Vector3(0,0,-4), Vector3(-3,0,-3), Vector3(0,0,-10), Vector3(-.36,-.42,.14), Vector3(.74,.34,.42), Vector3(-.36,0,0), Vector3(.36,0,0)],
"dust": [Vector3(.04,-.05,0), Vector3(0,-8,0), Vector3(0,-8,-3), Vector3(8,-38,4), Vector3(-.50,-.46,.16), Vector3(-.36,.10,.34), Vector3(-.36,0,0), Vector3(.36,0,0)],
"dust2": [Vector3(.04,-.05,0), Vector3(0,-8,0), Vector3(0,-8,-3), Vector3(4,-30,8), Vector3(-.50,-.46,.16), Vector3(-.14,.22,.60), Vector3(-.36,0,0), Vector3(.36,0,0)],
"crownup": [Vector3(0,0,0), Vector3.ZERO, Vector3(-8,0,0), Vector3(-22,0,0), Vector3(-.40,.76,.10), Vector3(.40,.76,.10), Vector3(-.40,0,0), Vector3(.40,0,0)],
"crownon": [Vector3(0,-.12,0), Vector3.ZERO, Vector3(-4,0,0), Vector3(6,0,0), Vector3(-.40,.52,.06), Vector3(.40,.52,.06), Vector3(-.48,0,0), Vector3(.48,0,0)],
"sky": [Vector3(.06,-.06,0), Vector3(0,-6,0), Vector3(-10,-6,0), Vector3(-30,8,0), Vector3(-.36,-.42,.14), Vector3(.52,.80,.05), Vector3(-.42,0,0), Vector3(.46,0,.04)],
"look": [Vector3(0,-.04,0), Vector3.ZERO, Vector3(-8,0,0), Vector3(-34,0,0), Vector3(-.36,-.42,.14), Vector3(.36,-.42,.14), Vector3(-.36,0,0), Vector3(.36,0,0)],
"hands": [Vector3(0,-.05,0), Vector3.ZERO, Vector3(10,0,0), Vector3(26,0,0), Vector3(-.26,-.12,.52), Vector3(.26,-.12,.52), Vector3(-.30,0,0), Vector3(.30,0,0)],
"shrug": [Vector3(0,-.06,0), Vector3.ZERO, Vector3(-4,0,0), Vector3(0,0,14), Vector3(-.84,-.04,.36), Vector3(.84,-.04,.36), Vector3(-.32,0,0), Vector3(.32,0,0), Vector2(0,0)],
"salute": [Vector3(0,0,0), Vector3.ZERO, Vector3(-4,0,0), Vector3(-2,0,0), Vector3(-.52,-.66,.0), Vector3(.26,.32,.24), Vector3(-.18,0,0), Vector3(.18,0,0)],
"fist": [Vector3(0,-.20,0), Vector3(2,-8,0), Vector3(6,-20,0), Vector3(-4,20,0), Vector3(-.50,-.12,.30), Vector3(.24,.04,.86), Vector3(-.50,0,.10), Vector3(.50,0,-.10)],
"land": [Vector3(.02,-.66,-.06), Vector3(10,8,0), Vector3(36,10,0), Vector3(-24,-10,0), Vector3(-1.0,.30,-.35), Vector3(.30,-.74,.24), Vector3(-.64,0,-.10), Vector3(.30,0,.30)],
"charge": [Vector3(0,-.44,-.06), Vector3(8,0,0), Vector3(34,0,0), Vector3(-34,0,0), Vector3(-.80,-.32,-.44), Vector3(.80,-.32,-.44), Vector3(-.42,0,0), Vector3(.42,0,0)],
"fly": [Vector3(0,.04,0), Vector3.ZERO, Vector3(-6,0,0), Vector3(-18,0,0), Vector3(-.62,-.62,-.10), Vector3(.62,-.62,-.10), Vector3(-.16,.0,-.08), Vector3(.16,.0,-.08)],
"flyfist": [Vector3(0,.04,0), Vector3(0,-10,0), Vector3(-8,-14,0), Vector3(-16,10,0), Vector3(-.60,-.60,-.10), Vector3(.40,.80,.10), Vector3(-.16,.0,-.08), Vector3(.18,.22,-.24)],
"hover": [Vector3(0,.04,0), Vector3(-4,0,0), Vector3(2,0,0), Vector3(2,0,0), Vector3(-.88,-.36,.10), Vector3(.88,-.36,.10), Vector3(-.26,.02,.02), Vector3(.20,.24,-.28)],
"wind": [Vector3(-.06,.04,0), Vector3(0,30,0), Vector3(-4,26,0), Vector3(2,-44,0), Vector3(-.30,.10,.62), Vector3(.86,-.08,-.42), Vector3(-.24,.06,.16), Vector3(.24,.20,-.30)],
"tum": [Vector3(0,0,0), Vector3(-14,0,0), Vector3(-22,14,0), Vector3(-24,20,14), Vector3(-.96,.52,.30), Vector3(1.05,.10,.32), Vector3(-.46,.62,.46), Vector3(.40,.26,.36)],
"tum2": [Vector3(0,0,0), Vector3(16,0,0), Vector3(20,-14,0), Vector3(10,-20,-14), Vector3(-.80,-.10,.60), Vector3(.70,.66,.10), Vector3(-.36,.20,-.40), Vector3(.42,.60,.40)],
}
const MOVES := {   # one key per beat, 8 beats
"idle": "rest - ~rest - rest - ~rest -",
"groove": "step clap ~step ~clap stepup clap ~stepup ~clap",
"disco": "ptup ptdn ptup ptdn ~ptup ~ptdn ~ptup *flex",
"vogue": "boxa boxb ~boxa boxc boxd boxb ~boxc flexs",
"hype": "crouch jump crouch jump stomp ~stomp crouch jump",
"robot": "roba ~roba boxb robb ~roba roba robb boxc",
"run": "knee ~knee knee ~knee lift stomp ~lift ~stomp",
"sway": "roof ~roof roof ~roof stepup clapup ~stepup ~clapup",
"cheer": "crouch crownup crouch crownup roof ~roof crouch jump",
"point": "ptfwd - ~ptfwd - step ~step ptup ~ptup",
"guns": "flex flexs flex ~flexs stomp flex flexs ~flexs",
"bows": "bow - - - bow - - -",
}

static var _progs := {}

# an 8-beat move, or any longer space-separated list of keys ("-" holds the last one)
static func keys_of(prog: String) -> PackedStringArray:
	if not _progs.has(prog):
		var out := PackedStringArray()
		for w in (String(MOVES[prog]) if MOVES.has(prog) else prog).split(" ", false):
			if MOVES.has(w): out.append_array(keys_of(w))
			else: out.append(w)
		_progs[prog] = out
	return _progs[prog]

static func _mir(v: Vector3) -> Vector3: return Vector3(-v.x, v.y, v.z)
static func _mrot(v: Vector3) -> Vector3: return Vector3(v.x, -v.y, -v.z)
static func _out(h: Vector3) -> float: return smoothstep(-0.12, 0.30, h.y)

# key -> [pelvis, pelvis rot, torso rot, head rot, hl, hr, fl, fr, (elbow out l, r)]
static func key(nm: String) -> Array:
	var flip := nm.begins_with("~")
	var n := nm.trim_prefix("~").trim_prefix("*")
	var k: Array = K.get(n, K["rest"])
	var o: Vector2 = k[8] if k.size() > 8 else Vector2(_out(k[4]), _out(k[5]))
	if flip: return [_mir(k[0]), _mrot(k[1]), _mrot(k[2]), _mrot(k[3]), _mir(k[5]), _mir(k[4]), _mir(k[7]), _mir(k[6]), Vector2(o.y, o.x)]
	return [k[0], k[1], k[2], k[3], k[4], k[5], k[6], k[7], o]

static func spring(s: float) -> float:           # damped step response: reaches 1 a third of a beat after the start, 6% over, settled by 1
	if s <= 0.0: return 0.0
	return 1.0 - exp(-6.4 * s) * (cos(7.0 * s) + 0.914 * sin(7.0 * s))

# hands swing round the shoulder instead of cutting through the body; a straight up-to-down swap goes round the front
static func _reach(a: Vector3, b: Vector3, e: float, sh: Vector3) -> Vector3:
	var u := a - sh; var v := b - sh
	var ln := maxf(lerpf(u.length(), v.length(), e), 0.12)
	if u.length() < 0.01 or v.length() < 0.01: return sh + u.lerp(v, e)
	u = u.normalized(); v = v.normalized()
	if u.angle_to(v) < 2.2: return sh + _arc(u, v, e) * ln
	var m := (u + v + Vector3(0, 0, 0.9) + Vector3(signf(sh.x) * 0.5, 0, 0)).normalized()
	return sh + (_arc(u, m, e * 2.0) if e < 0.5 else _arc(m, v, e * 2.0 - 1.0)) * ln

static func _arc(u: Vector3, v: Vector3, e: float) -> Vector3:
	var ax := u.cross(v)
	return u.rotated(ax.normalized(), u.angle_to(v) * e) if ax.length() > 1e-4 else v

# the pose of a program at a beat (counted from its first key); loop = repeat it
static func at(prog: String, beat: float, loop := true) -> Array:
	var ks := keys_of(prog)
	var n := ks.size()
	var i := int(floor(beat + LEAD))
	if not loop: i = clampi(i, 0, n - 1)
	var c := i
	var g := 0
	while ks[posmod(c, n)] == "-" and g < n: c -= 1; g += 1
	var p := c - 1
	g = 0
	while ks[posmod(p, n)] == "-" and g < n: p -= 1; g += 1
	if not loop and c <= 0: p = c
	var kc := key(ks[posmod(c, n)]); var kp := key(ks[posmod(p, n)])
	var s := beat - (float(c) - LEAD)
	var e := spring(s)
	var o: Array = []
	for j in 4: o.append((kp[j] as Vector3).lerp(kc[j], e))
	o.append(_reach(kp[4], kc[4], e, Vector3(-.455, 0, 0)))
	o.append(_reach(kp[5], kc[5], e, Vector3(.455, 0, 0)))
	for j in [6, 7]:
		var a: Vector3 = kp[j]; var b: Vector3 = kc[j]
		var ef := clampf(e, 0.0, 1.0)
		var f := a.lerp(b, ef)
		if Vector2(a.x - b.x, a.z - b.z).length() > 0.03: f.y += 0.13 * sin(PI * clampf(s / 0.36, 0.0, 1.0))   # a step
		f.y = maxf(f.y, 0.0)
		o.append(f)
	o.append((kp[8] as Vector2).lerp(kc[8], clampf(e, 0.0, 1.0)))
	# the groove under every move: down on the beat, head nods with it
	var air := minf((o[6] as Vector3).y, (o[7] as Vector3).y)
	var bn := (0.5 + 0.5 * cos(TAU * beat)) * (1.0 - smoothstep(0.0, 0.15, air))
	o[0] += Vector3(0, -0.055 * bn, 0)
	o[3] += Vector3(5.0 * bn, 0, 0)
	o.append(TAU * smoothstep(0.0, 1.0, s) if ks[posmod(c, n)].begins_with("*") else 0.0)       # 9: whole turn
	return o

static func mix(a: Array, b: Array, w: float) -> Array:
	if w <= 0.0: return a
	if w >= 1.0: return b
	var o: Array = []
	for j in 8: o.append((a[j] as Vector3).lerp(b[j], w))
	o.append((a[8] as Vector2).lerp(b[8], w)); o.append(lerp_angle(a[9], b[9], w))
	return o

static func mirror(k: Array) -> Array:
	return [_mir(k[0]), _mrot(k[1]), _mrot(k[2]), _mrot(k[3]), _mir(k[5]), _mir(k[4]), _mir(k[7]), _mir(k[6]), Vector2((k[8] as Vector2).y, (k[8] as Vector2).x), -float(k[9])]

# ---- inverse kinematics
const SUIT := {"s": 1.0, "h": 1.43, "tor": 0.16, "sh": Vector2(.455, .47), "ua": Vector2(.085, -.40), "fa": Vector2(.048, -.355), "hip": Vector2(.185, -.06), "th": .60, "sn": .56, "ank": .21}
const CREW := {"s": 0.75, "h": 0.92, "tor": 0.20, "sh": Vector2(.245, .40), "ua": Vector2(0, -.30), "fa": Vector2(0, -.29), "hip": Vector2(.12, 0), "th": .46, "sn": .40, "ank": .06}

static func _eu(d: Vector3) -> Basis: return Basis.from_euler(d * (PI / 180.0))

static func _frame(dir: Vector3, zax: Vector3) -> Basis:         # -Y along dir, Z as near to zax as it gets
	var y := -dir.normalized()
	var z := zax - y * y.dot(zax)
	if z.length_squared() < 1e-5: z = Vector3(0, 0, 1) - y * y.z + Vector3(0.001, 0, 0)
	z = z.normalized()
	return Basis(y.cross(z), y, z)

static func _ik(a: Vector3, t: Vector3, l1: float, l2: float, pole: Vector3) -> Array:   # -> [middle joint, end]
	var d := t - a
	var ln := clampf(d.length(), absf(l1 - l2) + 0.02, (l1 + l2) * 0.995)
	d = d.normalized() if d.length() > 1e-4 else Vector3.DOWN
	var x := (l1 * l1 - l2 * l2 + ln * ln) / (2.0 * ln)
	var h := sqrt(maxf(l1 * l1 - x * x, 0.0))
	var p := pole - d * d.dot(pole)
	p = p.normalized() if p.length() > 1e-4 else Vector3(0, 0, 1)
	return [a + d * x + p * h, a + d * ln]

# pose -> joint rotations (each in its parent's frame) for a body of the given size
static func solve(k: Array, D: Dictionary) -> Dictionary:
	var s: float = D["s"]
	var r := {}
	var P: Vector3 = Vector3(0, D["h"], 0) + (k[0] as Vector3) * s
	var Bp := _eu(k[1])
	var L1: float = D["th"]; var L2: float = D["sn"]
	var hipo: Vector2 = D["hip"]
	var ft: Array = []
	for i in 2:
		var f: Vector3 = k[6 + i]
		ft.append(Vector3(f.x * s, float(D["ank"]) + f.y * s, f.z * s))
	for it in 2:                                                  # the hips come down until every planted foot can reach the floor
		for i in 2:
			if (k[6 + i] as Vector3).y > 0.06: continue
			var hp := P + Bp * Vector3((-1.0 if i == 0 else 1.0) * hipo.x, hipo.y, 0)
			var dd: Vector3 = hp - (ft[i] as Vector3)
			var hor := Vector2(dd.x, dd.z).length()
			var mx := sqrt(maxf(pow((L1 + L2) * 0.992, 2.0) - hor * hor, 0.01))
			if dd.y > mx: P.y -= dd.y - mx
	r["p"] = P; r["pelvis"] = Bp
	var Bt := Bp * _eu(k[2])
	r["torso"] = Bp.inverse() * Bt
	var Bh := Basis(Quaternion.IDENTITY.slerp(Bt.get_rotation_quaternion(), 0.35)) * _eu(k[3])
	r["head"] = Bt.inverse() * Bh
	var T := P + Bp * Vector3(0, D["tor"], 0)
	var sh: Vector2 = D["sh"]; var ua: Vector2 = D["ua"]; var fa: Vector2 = D["fa"]
	var C := T + Bt * Vector3(0, sh.y, 0)
	for i in 2:
		var g := -1.0 if i == 0 else 1.0
		var nm := "l" if i == 0 else "r"
		var S := T + Bt * Vector3(g * sh.x, sh.y, 0)
		var hnd: Vector3 = k[4 + i]
		# measure the hand from the shoulder so a small body reaches as far for its size as the suit does
		var W := S + Bt * ((hnd - Vector3(g * .455, 0, 0)) * ((ua.length() + fa.length()) / 0.767))
		var o: float = (k[8] as Vector2)[i]
		var pole := Bt * Vector3(g * 0.55, -0.75, -0.55).lerp(Vector3(g * 1.0, -0.12, -0.10), o)
		var a := _ik(S, W, ua.length(), fa.length(), pole)
		var rz := Vector3(0, 0, 1)
		var Bu := _frame((a[0] as Vector3) - S, -pole) * _frame(Vector3(g * ua.x, ua.y, 0), rz).inverse()
		var Bf := _frame((a[1] as Vector3) - (a[0] as Vector3), -pole) * _frame(Vector3(g * fa.x, fa.y, 0), rz).inverse()
		r["arm_" + nm] = Bt.inverse() * Bu
		r["elbow_" + nm] = Bu.inverse() * Bf
		var H := P + Bp * Vector3(g * hipo.x, hipo.y, 0)
		var lift: float = (k[6 + i] as Vector3).y
		var lp := Bp * Vector3(g * 0.28, 0, 1)
		var q := _ik(H, ft[i], L1, L2, lp)
		var Bth := _frame((q[0] as Vector3) - H, lp)
		var Bsn := _frame((q[1] as Vector3) - (q[0] as Vector3), lp)
		var Bft := _eu(Vector3(minf(lift, 0.3) * 110.0, (k[1] as Vector3).y * 0.4 + g * 12.0, 0))
		r["leg_" + nm] = Bth
		r["knee_" + nm] = Bth.inverse() * Bsn
		r["ankle_" + nm] = Bsn.inverse() * Bft
		r["hip_" + nm] = H
	return r

# ---- the hero himself (hero3d.gd's control rig, root space, facing +Z): same keys, his own size
const HERO := {"s": 0.62, "h": 0.82, "tor": 0.07, "sh": Vector2(.22, .42), "ua": Vector2(0, -.30), "fa": Vector2(0, -.30), "hip": Vector2(.10, -.04), "th": .36, "sn": .34, "ank": .08}

# -> {"loc": joint -> basis in its parent, "p": pelvis position, "at": joint -> transform in root space}
static func hero_joints(k0: Array) -> Dictionary:
	var k := k0.duplicate()
	for i in 2:                                                   # raised hands stay outside his hat's brim
		var hd: Vector3 = k[4 + i]; var q := -1.0 if i == 0 else 1.0
		hd.x = q * maxf(hd.x * q, lerpf(hd.x * q, 1.02, smoothstep(0.15, 0.42, hd.y)))
		k[4 + i] = hd
	var r := solve(k, HERO)
	var half := Basis(Quaternion.IDENTITY.slerp((r["torso"] as Basis).get_rotation_quaternion(), 0.5))      # the back bends at the waist and the chest
	var bp: Basis = r["pelvis"]
	var loc := {"pelvis": bp, "spine": half, "spine2": Basis.IDENTITY, "chest": half, "neck": Basis.IDENTITY, "neck2": Basis.IDENTITY, "head": r["head"]}
	var at := {}
	at["pelvis"] = Transform3D(bp, r["p"])
	var sp: Transform3D = at["pelvis"] * Transform3D(half, Vector3(0, .07, 0))
	at["chest"] = sp * Transform3D(half, Vector3(0, .30, 0))
	at["head"] = at["chest"] * Transform3D(r["head"], Vector3(0, .43, .04))
	for s in ["l", "r"]:
		var g := -1.0 if s == "l" else 1.0
		var arm: Basis = r["arm_" + s]
		loc["clav_" + s] = Basis.IDENTITY; loc["shoulder_" + s] = arm; loc["elbow_" + s] = r["elbow_" + s]
		var sh := Vector3(.22 * g, .12, 0)
		at["pad_" + s] = at["chest"] * Transform3D(Basis(Quaternion.IDENTITY.slerp(arm.get_rotation_quaternion(), 0.5)), sh)
		at["shoulder_" + s] = at["chest"] * Transform3D(arm, sh)
		at["elbow_" + s] = at["shoulder_" + s] * Transform3D(r["elbow_" + s], Vector3(0, -.30, 0))
		at["hand_" + s] = at["elbow_" + s] * Transform3D(Basis.IDENTITY, Vector3(0, -.30, 0))
		loc["hip_" + s] = bp.inverse() * (r["leg_" + s] as Basis); loc["knee_" + s] = r["knee_" + s]; loc["ankle_" + s] = r["ankle_" + s]
		at["hip_" + s] = at["pelvis"] * Transform3D(loc["hip_" + s], Vector3(.10 * g, -.04, 0))
		at["knee_" + s] = at["hip_" + s] * Transform3D(r["knee_" + s], Vector3(0, -.36, 0))
		at["ankle_" + s] = at["knee_" + s] * Transform3D(r["ankle_" + s], Vector3(0, -.34, 0))
	return {"loc": loc, "p": r["p"], "at": at}

# suit part -> [hero joint, scale, offset in the joint's frame]: every part sits on HIS limb, at his size
const WEAR := {
	"pelvis": ["pelvis", Vector3(.70, .68, .84), Vector3(0, 0, 0)], "torso": ["chest", Vector3(.70, .76, .84), Vector3(0, -.30, 0)],
	"head": ["head", Vector3(.66, .66, .66), Vector3(0, -.13, 0)],
	"shoulder": ["pad", Vector3(.72, .72, .72), Vector3.ZERO], "upperarm": ["shoulder", Vector3(.95, .74, .95), Vector3.ZERO],
	"forearm": ["elbow", Vector3(.72, .82, .72), Vector3.ZERO], "fist": ["hand", Vector3(.78, .78, .78), Vector3.ZERO],
	"thigh": ["hip", Vector3(.76, .60, .78), Vector3.ZERO], "shin": ["knee", Vector3(.72, .61, .72), Vector3.ZERO], "foot": ["ankle", Vector3(.68, .60, .68), Vector3.ZERO],
}

# the same pose, worn: part name -> transform in the suit's own space (raw, front = -Z)
static func worn_globals(k: Array, rest: Dictionary, par: Dictionary, order: Array) -> Dictionary:
	var at: Dictionary = hero_joints(k)["at"]
	var half := Basis(Vector3.UP, PI)
	var out := {}
	for nm in order:
		if not rest.has(nm): continue
		var bare: String = nm.left(-2) if nm.ends_with("_L") or nm.ends_with("_R") else nm
		if WEAR.has(bare):
			var w: Array = WEAR[bare]
			var jn: String = w[0] if bare == nm else str(w[0]) + ("_l" if nm.ends_with("_L") else "_r")
			var b := Basis.from_scale(w[1])
			if bare == "upperarm" or bare == "forearm":              # the suit's arms splay outward at rest, his hang straight
				var a: Vector2 = SUIT["ua"] if bare == "upperarm" else SUIT["fa"]
				b = Basis(Quaternion(Vector3(a.x * (1.0 if nm.ends_with("_L") else -1.0), a.y, 0).normalized(), Vector3.DOWN)) * b
			var t: Transform3D = at[jn]
			out[nm] = Transform3D(half, Vector3.ZERO) * t * Transform3D(half * b, w[2])
		else:
			var pn := str(par.get(nm, ""))
			out[nm] = (out[pn] as Transform3D) * (rest[nm] as Transform3D) if out.has(pn) else rest[nm]
	return out

# ---- crew: onto the control joints of a DancerScript dancer (thighs hang on the root there, so they follow the hips by position)
static func crew_apply(dd: Dictionary, k: Array) -> void:
	if str(dd.get("kind", "")) == "taquito": dd["key"] = k; return      # solved for his own proportions in pillar_taquito.gd
	var r := solve(k, CREW)
	(dd["pelvis"] as Node3D).position = r["p"]
	for nm in ["pelvis", "torso", "head", "arm_l", "arm_r", "elbow_l", "elbow_r", "leg_l", "leg_r", "knee_l", "knee_r", "ankle_l", "ankle_r"]:
		(dd[nm] as Node3D).basis = (r[nm] as Basis).orthonormalized()
	for nm in ["l", "r"]: (dd["hand_" + nm] as Node3D).rotation = Vector3(-0.15, 0, 0)
	dd["hipl"] = r["hip_l"]; dd["hipr"] = r["hip_r"]

# after DancerScript.sync: move the thigh bones with the hips
static func crew_hips(dd: Dictionary) -> void:
	if str(dd.get("kind", "")) != "proc" or not dd.has("hipl"): return
	var sk: Skeleton3D = dd["sk"]; var bi: Dictionary = dd["bi"]
	sk.set_bone_pose_position(int(bi["thigh_l"]), dd["hipl"]); sk.set_bone_pose_position(int(bi["thigh_r"]), dd["hipr"])

# ---- suit: part name -> transform in the suit's own space (raw suit front = -Z, so the view frame is turned half round)
static func _raw(b: Basis) -> Basis:
	var q := b.orthonormalized().get_rotation_quaternion()
	return Basis(Quaternion(-q.x, q.y, -q.z, q.w))

static func suit_globals(k0: Array, rest: Dictionary, par: Dictionary, order: Array) -> Dictionary:
	var k := k0.duplicate()
	for i in 2:                                                   # raised fists stay outside the sombrero's brim
		var h: Vector3 = k[4 + i]; var g := -1.0 if i == 0 else 1.0
		h.x = g * maxf(h.x * g, lerpf(h.x * g, 0.80, smoothstep(0.22, 0.50, h.y)))
		k[4 + i] = h
	var r := solve(k, SUIT)
	var loc := {}
	loc["pelvis"] = _raw(r["pelvis"]); loc["torso"] = _raw(r["torso"]); loc["head"] = _raw(r["head"])
	for pr in [["_L", "l"], ["_R", "r"]]:
		var arm: Basis = r["arm_" + pr[1]]
		var pad := Basis(Quaternion.IDENTITY.slerp(arm.get_rotation_quaternion(), 0.5))
		loc["shoulder" + pr[0]] = _raw(pad)
		loc["upperarm" + pr[0]] = _raw(pad.inverse() * arm)
		loc["forearm" + pr[0]] = _raw(r["elbow_" + pr[1]])
		loc["thigh" + pr[0]] = _raw((r["pelvis"] as Basis).inverse() * (r["leg_" + pr[1]] as Basis))
		loc["shin" + pr[0]] = _raw(r["knee_" + pr[1]])
		loc["foot" + pr[0]] = _raw(r["ankle_" + pr[1]])
	var p: Vector3 = r["p"]
	var out := {}
	for nm in order:
		if not rest.has(nm): continue
		var t: Transform3D = rest[nm]
		if loc.has(nm): t.basis = t.basis * (loc[nm] as Basis)
		if nm == "pelvis": t.origin = Vector3(-p.x, p.y, -p.z)
		var pn := str(par.get(nm, ""))
		out[nm] = (out[pn] as Transform3D) * t if out.has(pn) else t
	return out
