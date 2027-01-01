extends Node3D
# The camera: it frames the box round every fighter still in play, zooming with the distance between them, and stops at
# the stage so a fighter launched past it goes off the screen.
const LO := Vector2(-11.0, -3.5)      # it follows no further than this
const HI := Vector2(11.0, 9.0)
const MAX_HEIGHT := 15.0              # metres of height on screen at its widest
var L                                 # the level
var cam: Camera3D
var at := Vector3(0, 2.6, 22)
var look := Vector2(0, 2.0)
var look_z := 0.0
var view := Rect2(-12, -4, 24, 12)    # what is on screen of the fight plane

func setup(level, camera: Camera3D) -> void: L = level; cam = camera

func track(dt: float, now := false) -> void:
	L.shake = maxf(0.0, L.shake - dt * 2.6)
	var p := Vector3.ZERO; var to := Vector3.ZERO; var fov := 30.0; var k := 5.5
	var cut = L.cut
	if cut.on and cut.cam: p = cut.cam_p; to = cut.cam_l; fov = cut.cam_f; k = cut.cam_k
	elif L.lobby: p = Vector3(0, 1.9, 14.0); to = Vector3(0, 1.15, 0)
	else:
		var a := []; for b in L.fighters: if b.st != "dead" and not b.hidden: a.append(b.pos + Vector2(0, 1.0) + (b.vel + b.push) * .07)
		if a.is_empty(): a = [Vector2(0, 2)]
		var lo: Vector2 = a[0]; var hi: Vector2 = a[0]
		for q in a: lo = lo.min(q); hi = hi.max(q)
		var clo: Vector2 = L.cam_lo if L != null else LO; var chi: Vector2 = L.cam_hi if L != null else HI
		lo = lo.clamp(clo, chi); hi = hi.clamp(clo, chi)
		var asp := maxf(float(L.vp.size.x) / L.vp.size.y, 1.2); var need := maxf((hi.x - lo.x + 6.2) / asp, hi.y - lo.y + 5.0); need = clampf(need, 5.3, MAX_HEIGHT)
		if L.final_ko and L.slow < .5: need = 4.6
		var mid := (lo + hi) * .5; mid.y = lo.y - 1.0 + need * .5 - 1.0 - need * .10 if hi.y - lo.y < 3.0 else maxf(mid.y - need * .06, lo.y + need * .5 - 2.4 - need * .06); mid.x *= .97
		if L.phase == "end" and not cut.on and L.end_t > 1.9: var w = L.hero if L.result == "win" else L.jake; mid = w.pos + Vector2(.35 if w == L.hero else 1.5, 1.35); need = 3.3; k = 3.0; if L.mode == "coop" and w == L.hero and not L.solo: mid.x = -.4; need = 3.7 + .35 * L.fighters.size()
		if L.phase == "end" and not cut.on and L.end_t > 1.9 and L.mode != "coop": mid = Vector2(0, 1.45); need = 3.3 + .45 * (L.winners.size() - 1)
		view = Rect2(mid.x - need * asp * .5, mid.y - need * .5, need * asp, need)
		var z := need * .5 / tan(deg_to_rad(15.0)); p = Vector3(mid.x * .96, mid.y + .55 + need * .05, z); to = Vector3(mid.x, mid.y, 0)
	var e := 1.0 if now else 1.0 - exp(-dt * k)
	if now or (cut.on and cut.snap): at = p; look = Vector2(to.x, to.y); cut.snap = false; cam.fov = fov; look_z = to.z
	else: at = at.lerp(p, e); look = look.lerp(Vector2(to.x, to.y), e); cam.fov = lerpf(cam.fov, fov, e); look_z = lerpf(look_z, to.z, e)
	var s: float = L.shake * L.shake; var off := Vector3(randf_range(-1, 1), randf_range(-1, 1), 0) * s * .45
	cam.look_at_from_position(at + off, Vector3(look.x, look.y, look_z) + off * .6)
