extends RefCounted
## Jake's beer gut: a "gut" blend shape (swelling) and a "sag" one (its weight: the level bounces it), computed at load for the body, clothes and things he carries.
## One field moves every layer, so the shirt, coat, fur and belt stay on top of each other.
## Rest space: metres, y up, +z is his front.

const GIRTH := 1.12                      # overall size of the gut at blend value 1
const SWAY := 0.6                         # side slosh, per metre of droop
const CELL := 0.03                        # grid for finding the cloth behind a carried thing

## Displacement of the point p. `torso` (0..1) is how much the point belongs to trunk or thighs.
static func field(p: Vector3, torso: float) -> Vector3:
	var u := (p.y - 1.06) / (0.33 if p.y < 1.06 else 0.44)      # tight under the belt, long soft slope up to the chest
	if absf(u) >= 1.0 or torso <= 0.0: return Vector3.ZERO
	var w := pow(1.0 - u * u, 1.35) * torso
	var flat := Vector2(p.x, p.z + 0.02)
	var r := flat.length()
	if r < 0.001: return Vector3.ZERO
	var d := flat / r
	var front := maxf(0.0, d.y)
	var amt := 0.085 + 0.235 * front * front + 0.015 * absf(d.x)   # mostly forward, some love handle, little back
	if d.y < 0.0: amt = lerpf(0.085, 0.03, -d.y)
	amt *= w * smoothstep(0.0, 0.11, r) * GIRTH
	return Vector3(d.x * amt, -0.11 * front * w * GIRTH * smoothstep(0.0, 0.11, r), d.y * amt)   # and it hangs

## The weight of it: the front of the gut droops over the belt. Its own shape, so it can grow late and bounce.
static func sag_field(p: Vector3, torso: float) -> Vector3:
	var u := (p.y - 1.02) / (0.27 if p.y < 1.02 else 0.42)
	if absf(u) >= 1.0 or torso <= 0.0: return Vector3.ZERO
	var flat := Vector2(p.x, p.z + 0.02)
	var r := flat.length()
	if r < 0.001: return Vector3.ZERO
	var front := maxf(0.0, flat.y / r)
	var w := pow(1.0 - u * u, 1.5) * torso * smoothstep(0.0, 0.11, r)
	return Vector3(0.0, -0.13 * (0.12 + 0.88 * front * front) * w, 0.025 * front * w)

## Legs and hips: thicker in step with the gut, less on the inside so the thighs don't run into each other.
static func _legs(p: Vector3, share: float, body: Dictionary) -> Vector3:
	if share <= 0.0: return Vector3.ZERO
	var side := "l" if p.x >= 0.0 else "r"
	var L: Array = body[side]                     # hip, knee, ankle
	var hip: Vector3 = L[0]; var knee: Vector3 = L[1]; var foot: Vector3 = L[2]
	hip.x = knee.x * 0.8                          # the joint can sit outside the trouser leg: push from the middle of the leg
	var a := hip if p.y >= knee.y else knee
	var b := knee if p.y >= knee.y else foot
	var off := p - a.lerp(b, clampf((p - a).dot(b - a) / (b - a).length_squared(), 0.0, 1.0))
	off.y = 0.0
	var r := off.length()
	if r < 0.001: return Vector3.ZERO
	var d := off / r
	var h := inverse_lerp(foot.y, hip.y, p.y)     # 0 ankle, 1 hip
	var amt := lerpf(0.012, 0.075, smoothstep(0.05, 0.85, h)) * smoothstep(0.0, 0.14, h) * (1.0 - smoothstep(1.0, 1.3, h))
	if d.x * a.x < 0.0: amt *= 1.0 - 0.7 * absf(d.x) * smoothstep(0.0, 0.05, absf(p.x))
	return d * amt * share * smoothstep(0.0, 0.05, r)

## Face: fuller cheeks and jaw and a double chin; nothing from the eyes up.
static func _face(p: Vector3, share: float, body: Dictionary) -> Vector3:
	if share <= 0.0 or not body.has("eye"): return Vector3.ZERO
	var eye: float = body["eye"]
	var w := smoothstep(eye - 0.21, eye - 0.085, p.y) * (1.0 - smoothstep(eye - 0.085, eye + 0.005, p.y)) * share
	if w <= 0.0: return Vector3.ZERO
	var c: Vector3 = body["head"]
	var flat := Vector2(p.x - c.x, p.z - c.z)
	var r := flat.length()
	if r < 0.001: return Vector3.ZERO
	var d := flat / r
	w *= smoothstep(0.015, 0.06, r)
	var out := Vector3(d.x, 0.0, d.y) * (0.022 * absf(d.x) + 0.006) * w
	var chin := maxf(0.0, d.y) * (1.0 - smoothstep(eye - 0.13, eye - 0.06, p.y)) * w
	return out + Vector3(0, -0.014, 0.012) * chin

## Everything that fills out at once: gut, legs, face.
static func _fat(p: Vector3, torso: float, leg: float, face: float, body: Dictionary) -> Vector3:
	return field(p, torso) + _legs(p, leg, body) + _face(p, face, body)

## A carried thing is carried by the cloth behind it: where that cloth goes, it goes, at its own size.
## Returns [its middle, move, tilt forward, turn sideways] fitted to the field at its anchor points.
static func _ride(box: AABB, cloth: Dictionary, body: Dictionary, sag: bool) -> Array:
	var mid := box.get_center()
	var top := {}                               # the outermost cloth under it, one point per 2 cm square
	var from := Vector3i((Vector3(box.position.x, box.position.y, box.position.z - 0.08) / CELL).floor())
	var to := Vector3i((box.end / CELL).floor())
	for x in range(from.x, to.x + 1):
		for y in range(from.y, to.y + 1):
			for z in range(from.z, to.z + 1):
				for e in cloth.get(Vector3i(x, y, z), []):
					var p: Vector3 = e[0]
					var k := Vector2i((Vector2(p.x, p.y) / 0.02).floor())
					if not top.has(k) or p.z > (top[k][0] as Vector3).z: top[k] = e
	var at_: Array = []; var mv: Array = []
	for e in top.values():
		var p: Vector3 = e[0]; var share: Vector2 = e[1]
		at_.append(p)
		mv.append(sag_field(p, share.x) if sag else _fat(p, share.x, share.y, 0.0, body))
	var move := Vector3.ZERO; var c := Vector3.ZERO
	for i in at_.size():
		move += (mv[i] as Vector3) / float(at_.size()); c += (at_[i] as Vector3) / float(at_.size())
	var yz := 0.0; var yy := 1e-6; var xz := 0.0; var xx := 1e-6
	for i in at_.size():
		var o: Vector3 = (at_[i] as Vector3) - c
		var dz: float = (mv[i] as Vector3).z - move.z
		yz += o.y * dz; yy += o.y * o.y; xz += o.x * dz; xx += o.x * o.x
	var tilt := clampf(atan(yz / yy), -0.9, 0.9); var turn := clampf(-atan(xz / xx), -0.5, 0.5)
	var q := Basis(Vector3.UP, turn) * Basis(Vector3.RIGHT, tilt)
	var full := 1.0 if sag else 1.3            # fitted at its biggest: nothing comes closer than it was at rest
	q = Basis(Vector3.UP, turn * full) * Basis(Vector3.RIGHT, tilt * full)
	var out_ := 0.0                             # the belly is round and a phone is flat: rest it on the highest spot
	for i in at_.size():
		var p: Vector3 = at_[i]
		var back: Vector3 = q.inverse() * (p + (mv[i] as Vector3) * full - mid - move * full) + mid
		out_ = maxf(out_, back.z - p.z)
	move += q * Vector3(0, 0, minf(out_, 0.09)) / full
	return [mid, move, tilt, turn]

## One prop bone can hold several things (three phones): one per joined piece of mesh.
static func _things(pts: PackedVector3Array, tris: PackedInt32Array) -> Array:
	var up: Array = []; up.resize(pts.size())        # union-find: joined by a triangle, or at the same place
	var at_ := {}
	for i in pts.size():
		var k := Vector3i((pts[i] / 0.001).round())
		up[i] = at_.get(k, i)
		at_[k] = up[i]
	var root_of := func(i: int) -> int:
		while up[i] != i: up[i] = up[up[i]]; i = up[i]
		return i
	for f in range(0, tris.size(), 3):
		for k in [1, 2]:
			var a: int = root_of.call(tris[f]); var b: int = root_of.call(tris[f + k])
			if a != b: up[a] = b
	var sets := {}
	for i in pts.size():
		var r: int = root_of.call(i)
		if not sets.has(r): sets[r] = PackedVector3Array()
		sets[r].append(pts[i])
	var out: Array = []
	for r in sets:
		var box := AABB(sets[r][0], Vector3.ZERO)
		for p in sets[r]: box = box.expand(p)
		out.append([box.grow(0.004), sets[r]])
	var i := 0
	while i < out.size():                       # a screen lying inside its phone's box is that phone
		var j := i + 1
		while j < out.size():
			var a: AABB = out[i][0]; var b: AABB = out[j][0]
			if a.intersection(b).get_volume() > 0.45 * minf(a.get_volume(), b.get_volume()):
				out[i][0] = a.merge(b); out[i][1] = out[i][1] + out[j][1]; out.remove_at(j); j = i + 1
			else: j += 1
		i += 1
	return out

static func _bind_name(skin: Skin, skel: Skeleton3D, b: int) -> String:
	var nm := String(skin.get_bind_name(b))
	return nm if nm != "" else skel.get_bone_name(skin.get_bind_bone(b))

static func _leg(bone: String) -> float:
	for k in ["thigh", "calf", "pelvis", "glute"]:
		if bone.begins_with(k): return 1.0
	return 0.0

static func _share(bone: String) -> float:
	for k in ["arm", "hand", "thumb", "index", "middle", "ring", "pinky", "finger", "head", "neck", "jaw", "eye", "hair", "chili", "clavicle", "shoulder"]:
		if bone.contains(k): return 0.0
	return 1.0

## Sets the swelling: the shapes on every mesh, and each carried thing to where the belly has taken it.
static func apply(gut_: Array, gut: float, sag: float, sway := 0.0) -> void:
	for g in gut_:
		if g[1] is int:
			(g[0] as MeshInstance3D).set_blend_shape_value(g[1], gut)
			(g[0] as MeshInstance3D).set_blend_shape_value(g[2], sag)
			(g[0] as MeshInstance3D).set_blend_shape_value(g[3], sway)
			continue
		var a: Array = g[2]; var b: Array = g[3]                   # [middle, move, tilt, turn] for gut and for sag
		var mid: Vector3 = a[0]
		var q := Basis(Vector3.UP, a[3] * gut + b[3] * sag) * Basis(Vector3.RIGHT, a[2] * gut + b[2] * sag)
		var move: Vector3 = (a[1] as Vector3) * gut + (b[1] as Vector3) * sag
		move.x -= (b[1] as Vector3).y * SWAY * sway
		(g[0] as MeshInstance3D).transform = (g[1] as Transform3D) * Transform3D(q, mid + move - q * mid)      # solid: never stretched

## Moves the triangles of carried things out of `mi` into solid meshes on their bones. Returns what is left (null: nothing).
static func _carve(mi: MeshInstance3D, src: ArrayMesh, skel: Skeleton3D, rigid: Dictionary, out: Array) -> ArrayMesh:
	if rigid.is_empty() or src.get_blend_shape_count() > 0: return src
	var made := {}                                  # [bone name, thing] -> ArrayMesh
	var left := ArrayMesh.new()
	var taken := false
	for s in src.get_surface_count():
		var a := src.surface_get_arrays(s)
		var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
		var bn: PackedInt32Array = a[Mesh.ARRAY_BONES]
		var wt: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
		var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
		var per := bn.size() / v.size()
		var whose: Array = []                        # per vertex: its thing, or null
		whose.resize(v.size())
		for i in v.size():
			for k in per:
				if wt[i * per + k] < 0.9: continue
				var nm := _bind_name(mi.skin, skel, bn[i * per + k])
				if not rigid.has(nm): continue
				for t in (rigid[nm] as Array).size():
					if (rigid[nm][t][0] as AABB).has_point(v[i]): whose[i] = [nm, t]; break
		var lists := {}; var rest := PackedInt32Array()
		for f in range(0, ix.size(), 3):
			var key = whose[ix[f]]
			if key == null: rest.append_array(ix.slice(f, f + 3)); continue
			if not lists.has(key): lists[key] = PackedInt32Array()
			lists[key].append_array(ix.slice(f, f + 3))
		var flags := Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS if bn.size() == 8 * v.size() else 0
		for key in lists:
			taken = true
			var one := a.duplicate()
			one[Mesh.ARRAY_BONES] = null; one[Mesh.ARRAY_WEIGHTS] = null; one[Mesh.ARRAY_INDEX] = lists[key]
			if not made.has(key): made[key] = ArrayMesh.new()
			var m: ArrayMesh = made[key]
			m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, one)
			m.surface_set_material(m.get_surface_count() - 1, mi.get_active_material(s))
		if not rest.is_empty():
			a[Mesh.ARRAY_INDEX] = rest
			left.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a, [], {}, flags)
			left.surface_set_material(left.get_surface_count() - 1, mi.get_active_material(s))
	if not taken: return src
	for key in made:
		var nm: String = key[0]
		var at_ := BoneAttachment3D.new()
		at_.bone_name = nm
		at_.name = "on_%s_%d" % [nm, key[1]]      # a readable name: a copy of the model is searched for it (rig_jake.gd)
		skel.add_child(at_, true)
		var n := MeshInstance3D.new()
		n.name = "carried_" + nm
		n.mesh = made[key]
		at_.add_child(n)
		var bind := Transform3D()
		for b in mi.skin.get_bind_count():
			if _bind_name(mi.skin, skel, b) == nm: bind = mi.skin.get_bind_pose(b)
		var thing: Array = rigid[nm][key[1]]
		n.transform = bind
		out.append([n, bind, thing[1], thing[2]])
	for s in src.get_surface_count(): mi.set_surface_override_material(s, null)
	mi.mesh = left
	return left if left.get_surface_count() > 0 else null

## Gives each mesh under `model` the shapes. Returns what apply() takes.
static func build(model: Node, skel: Skeleton3D) -> Array:
	var out: Array = []
	# gather what is carried (rigid prop_ bones) and the cloth it rests on
	var sum := {}
	var tris := {}
	var cloth := {}
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi0 := n as MeshInstance3D
		var src0 := mi0.mesh as ArrayMesh
		if src0 == null or mi0.skin == null: continue
		for s in src0.get_surface_count():
			var a0 := src0.surface_get_arrays(s)
			var v: PackedVector3Array = a0[Mesh.ARRAY_VERTEX]
			var bn: PackedInt32Array = a0[Mesh.ARRAY_BONES]
			var wt: PackedFloat32Array = a0[Mesh.ARRAY_WEIGHTS]
			var per := bn.size() / v.size()
			var mine := {}                           # vertex -> its place in sum[prop]
			for i in v.size():
				var torso := 0.0; var leg := 0.0; var prop := ""
				for k in per:
					var w := wt[i * per + k]
					if w <= 0.0: continue
					var nm := _bind_name(mi0.skin, skel, bn[i * per + k])
					torso += w * _share(nm)
					leg += w * _leg(nm)
					if w >= 0.9 and nm.begins_with("prop_") and _share(nm) > 0.0: prop = nm
				if prop != "":
					if not sum.has(prop): sum[prop] = PackedVector3Array(); tris[prop] = PackedInt32Array()
					mine[i] = [prop, sum[prop].size()]
					sum[prop].append(v[i])
				elif torso > 0.5 and String(mi0.name) != "Hair":
					var c := Vector3i((v[i] / CELL).floor())
					if not cloth.has(c): cloth[c] = []
					cloth[c].append([v[i], Vector2(torso, leg)])
			var ix: PackedInt32Array = a0[Mesh.ARRAY_INDEX]
			for f in range(0, ix.size(), 3):
				var a_ = mine.get(ix[f]); var b_ = mine.get(ix[f + 1]); var c_ = mine.get(ix[f + 2])
				if a_ != null and b_ != null and c_ != null and a_[0] == b_[0] and a_[0] == c_[0]:
					tris[a_[0]].append_array([a_[1], b_[1], c_[1]])
	var rigid := {}
	var at := func(n: String) -> Vector3: return skel.get_bone_global_rest(skel.find_bone(n)).origin
	var body := {"l": [at.call("thigh_l"), at.call("calf_l"), at.call("foot_l")], "r": [at.call("thigh_r"), at.call("calf_r"), at.call("foot_r")]}
	var old_head := model.find_child("Head", true, false) as MeshInstance3D      # the old model: its own "fat_face" is enough
	var own_face := old_head != null and old_head.find_blend_shape_by_name("fat_face") >= 0
	if not own_face:
		body["head"] = at.call("head")
		body["eye"] = (at.call("eye_l") as Vector3).y
	for nm in sum:
		var things: Array = []
		var found := _things(sum[nm], tris[nm])
		if nm != "prop_phones":                  # only that bone carries several separate things
			var box: AABB = found[0][0]
			for t_ in found: box = box.merge(t_[0])
			found = [[box, sum[nm]]]
		for t_ in found:
			things.append([t_[0], _ride(t_[0], cloth, body, false), _ride(t_[0], cloth, body, true)])
		rigid[nm] = things
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		var src := mi.mesh as ArrayMesh
		if src == null or mi.skin == null or String(mi.name) == "Hair": continue
		src = _carve(mi, src, skel, rigid, out)
		if src == null: continue
		var had := src.get_blend_shape_count()       # face shapes it came with: kept, the gut goes after them
		if had > 0 and own_face: continue             # the old model's head: left as it is
		var am := ArrayMesh.new()
		am.blend_shape_mode = src.blend_shape_mode if had > 0 else Mesh.BLEND_SHAPE_MODE_NORMALIZED      # normalized: whole positions
		for i in had: am.add_blend_shape(src.get_blend_shape_name(i))
		am.add_blend_shape("gut")
		am.add_blend_shape("sag")
		am.add_blend_shape("sway")
		for s in src.get_surface_count():
			var a := src.surface_get_arrays(s)
			var shapes: Array = src.surface_get_blend_shape_arrays(s) if had > 0 else []
			for sag in [false, true]:
				var shape := _shape(a, mi.skin, skel, body, sag)
				if am.blend_shape_mode == Mesh.BLEND_SHAPE_MODE_RELATIVE: _relative(shape, a)
				shapes.append(shape)
			shapes.append(_sway(shapes[-1], a, am.blend_shape_mode == Mesh.BLEND_SHAPE_MODE_RELATIVE))
			var flags := 0
			if (a[Mesh.ARRAY_BONES] as PackedInt32Array).size() == 8 * (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size():
				flags = Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS
			am.add_surface_from_arrays(src.surface_get_primitive_type(s), a, shapes, {}, flags)
			am.surface_set_material(am.get_surface_count() - 1, src.surface_get_material(s))
		var over: Array = []
		for s in src.get_surface_count(): over.append(mi.get_surface_override_material(s))
		var was: Array = []
		for i in had: was.append(mi.get_blend_shape_value(i))
		mi.mesh = am
		for i in had: mi.set_blend_shape_value(i, was[i])
		for s in over.size(): mi.set_surface_override_material(s, over[s])
		out.append([mi, had, had + 1, had + 2])
	return out

## The slosh to one side: as far across as the sag goes down, so it lives in the same soft part.
static func _sway(sag: Array, a: Array, relative: bool) -> Array:
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var d: PackedVector3Array = sag[Mesh.ARRAY_VERTEX].duplicate()
	var out := sag.duplicate()
	for i in d.size():
		var drop := d[i].y if relative else d[i].y - v[i].y
		d[i] = Vector3(-drop * SWAY, 0, 0) if relative else v[i] + Vector3(-drop * SWAY, 0, 0)
	out[Mesh.ARRAY_VERTEX] = d
	var n: PackedVector3Array = sag[Mesh.ARRAY_NORMAL].duplicate()
	var t = sag[Mesh.ARRAY_TANGENT].duplicate() if sag[Mesh.ARRAY_TANGENT] != null else null
	if relative:
		n.fill(Vector3.ZERO)
		if t != null: t.fill(0.0)
	else:
		n = (a[Mesh.ARRAY_NORMAL] as PackedVector3Array).duplicate()
		if t != null: t = a[Mesh.ARRAY_TANGENT].duplicate()
	out[Mesh.ARRAY_NORMAL] = n
	out[Mesh.ARRAY_TANGENT] = t
	return out

static func _relative(shape: Array, a: Array) -> void:      # whole positions -> offsets from the mesh
	for k in [Mesh.ARRAY_VERTEX, Mesh.ARRAY_NORMAL]:
		var d = shape[k]
		for i in d.size(): d[i] -= a[k][i]
		shape[k] = d
	if shape[Mesh.ARRAY_TANGENT] != null:
		var tg = shape[Mesh.ARRAY_TANGENT]
		for i in tg.size(): tg[i] -= a[Mesh.ARRAY_TANGENT][i]
		shape[Mesh.ARRAY_TANGENT] = tg

## The blend shape arrays of one surface: moved positions, with normals and tangents bent to match.
static func _shape(a: Array, skin: Skin, skel: Skeleton3D, body: Dictionary, sag: bool) -> Array:
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var nr: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
	var tg = a[Mesh.ARRAY_TANGENT]
	var bones: PackedInt32Array = a[Mesh.ARRAY_BONES]
	var wts: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
	var per := bones.size() / v.size()
	var share: Array = []                 # per bind: how much of the field its vertices take
	var names: Array = []
	for b in skin.get_bind_count():
		var nm := _bind_name(skin, skel, b)
		names.append(nm)
		share.append(_share(nm))
	var nv := v.duplicate()
	var nn := nr.duplicate()
	var nt = tg.duplicate() if tg != null else null
	for i in v.size():
		var torso := 0.0
		var leg := 0.0
		var face := 0.0
		for k in per:
			var w := wts[i * per + k]
			if w <= 0.0: continue
			var b := bones[i * per + k]
			torso += w * float(share[b])
			var bn := String(names[b])
			leg += w * _leg(bn)
			if bn == "head" or bn == "jaw" or bn.begins_with("neck") or bn.begins_with("tongue"): face += w
		var p := v[i]
		var move := func(x: Vector3) -> Vector3: return sag_field(x, torso) if sag else _fat(x, torso, leg, face, body)
		var d: Vector3 = move.call(p)
		if d == Vector3.ZERO: continue
		nv[i] = p + d
		# normal through the inverse transpose of the field's Jacobian
		const E := 0.004
		var j := Basis(Vector3.RIGHT + (move.call(p + Vector3(E, 0, 0)) - d) / E,
			Vector3.UP + (move.call(p + Vector3(0, E, 0)) - d) / E,
			Vector3.BACK + (move.call(p + Vector3(0, 0, E)) - d) / E)
		if absf(j.determinant()) < 0.05: continue
		nn[i] = (j.inverse().transposed() * nr[i]).normalized()
		if nt != null:
			var t := (j * Vector3(tg[i * 4], tg[i * 4 + 1], tg[i * 4 + 2])).normalized()
			nt[i * 4] = t.x; nt[i * 4 + 1] = t.y; nt[i * 4 + 2] = t.z
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = nv
	out[Mesh.ARRAY_NORMAL] = nn
	if nt != null: out[Mesh.ARRAY_TANGENT] = nt
	return out
