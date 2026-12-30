extends RefCounted
## Jake's beer gut: one "gut" blend shape, computed at load for the body, clothes and things he carries.
## One field moves every layer, so the shirt, coat, fur and belt stay on top of each other.
## Rest space: metres, y up, +z is his front.

const GIRTH := 1.12                      # overall size of the gut at blend value 1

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

## The push of the cloth that ends up at this x and height: the gut hangs and spreads, so it is cloth from higher up and further in.
static func _under(p: Vector3, torso: float) -> Vector3:
	var q := p
	for i in 12:
		var d := field(q, torso)
		q = Vector3(lerpf(q.x, p.x - d.x, 0.5), lerpf(q.y, p.y - d.y, 0.5), p.z)
	return field(q, torso)

## Legs: thicker round each leg's own bones, less on the inside so the thighs don't run into each other.
static func _legs(p: Vector3, share: float, body: Dictionary) -> Vector3:
	if share <= 0.0: return Vector3.ZERO
	var side := "l" if p.x >= 0.0 else "r"
	var L: Array = body[side]                     # hip, knee, ankle
	var k := 0 if p.y >= (L[1] as Vector3).y else 1
	var a: Vector3 = L[k]; var b: Vector3 = L[k + 1]
	var off := p - a.lerp(b, clampf((p - a).dot(b - a) / (b - a).length_squared(), 0.0, 1.0))
	off.y = 0.0
	var r := off.length()
	if r < 0.001: return Vector3.ZERO
	var d := off / r
	var h := clampf(inverse_lerp((L[2] as Vector3).y, (L[0] as Vector3).y, p.y), 0.0, 1.0)      # 0 ankle, 1 hip
	var amt := 0.04 * smoothstep(0.35, 0.75, h) + 0.022 * smoothstep(0.02, 0.2, h) * (1.0 - smoothstep(0.55, 0.8, h))
	if d.x * a.x < 0.0: amt *= 1.0 - 0.65 * absf(d.x)
	return d * amt * share * smoothstep(0.0, 0.04, r)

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

static func _bind_name(skin: Skin, skel: Skeleton3D, b: int) -> String:
	var nm := String(skin.get_bind_name(b))
	return nm if nm != "" else skel.get_bone_name(skin.get_bind_bone(b))

static func _share(bone: String) -> float:
	for k in ["arm", "hand", "thumb", "index", "middle", "ring", "pinky", "finger", "head", "neck", "jaw", "eye", "hair", "chili", "clavicle", "shoulder"]:
		if bone.contains(k): return 0.0
	return 1.0

## Gives each mesh under `model` a "gut" blend shape. Returns [[MeshInstance3D, shape index]].
static func build(model: Node, skel: Skeleton3D) -> Array:
	var out: Array = []
	# a carried thing stays on top: each point goes forward as far as the cloth that ends up behind it, at its own depth
	var sum := {}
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
			for i in v.size():
				for k in per:
					if wt[i * per + k] < 0.9: continue
					var nm := _bind_name(mi0.skin, skel, bn[i * per + k])
					if not nm.begins_with("prop_"): continue
					var e: Array = sum.get(nm, [Vector3.ZERO, 0])
					sum[nm] = [(e[0] as Vector3) + v[i], int(e[1]) + 1]
	var rigid := {}
	var at := func(n: String) -> Vector3: return skel.get_bone_global_rest(skel.find_bone(n)).origin
	var body := {"l": [at.call("thigh_l"), at.call("calf_l"), at.call("foot_l")], "r": [at.call("thigh_r"), at.call("calf_r"), at.call("foot_r")]}
	var old_head := model.find_child("Head", true, false) as MeshInstance3D      # the old model: its own "fat_face" is enough
	var own_face := old_head != null and old_head.find_blend_shape_by_name("fat_face") >= 0
	if not own_face:
		body["head"] = at.call("head")
		body["eye"] = (at.call("eye_l") as Vector3).y
	for nm in sum:
		rigid[nm] = [((sum[nm][0] as Vector3) / float(sum[nm][1])).z, _share(nm)]
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		var src := mi.mesh as ArrayMesh
		if src == null or mi.skin == null or String(mi.name) == "Hair": continue
		var had := src.get_blend_shape_count()       # face shapes it came with: kept, the gut goes after them
		if had > 0 and own_face: continue             # the old model's head: left as it is
		var am := ArrayMesh.new()
		am.blend_shape_mode = src.blend_shape_mode if had > 0 else Mesh.BLEND_SHAPE_MODE_NORMALIZED      # normalized: whole positions
		for i in had: am.add_blend_shape(src.get_blend_shape_name(i))
		am.add_blend_shape("gut")
		for s in src.get_surface_count():
			var a := src.surface_get_arrays(s)
			var shape := _shape(a, mi.skin, skel, rigid, body)
			if am.blend_shape_mode == Mesh.BLEND_SHAPE_MODE_RELATIVE: _relative(shape, a)
			var shapes: Array = src.surface_get_blend_shape_arrays(s) if had > 0 else []
			shapes.append(shape)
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
		out.append([mi, had])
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
static func _shape(a: Array, skin: Skin, skel: Skeleton3D, rigid: Dictionary, body: Dictionary) -> Array:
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
		var piece := ""
		for k in per:
			var w := wts[i * per + k]
			if w <= 0.0: continue
			var b := bones[i * per + k]
			torso += w * float(share[b])
			var bn := String(names[b])
			if bn.begins_with("thigh") or bn.begins_with("calf"): leg += w
			elif bn == "head" or bn == "jaw" or bn.begins_with("neck") or bn.begins_with("tongue"): face += w
			if w >= 0.9 and rigid.has(names[b]): piece = names[b]
		if piece != "":
			var r: Array = rigid[piece]
			nv[i] = v[i] + Vector3(0, 0, _under(Vector3(v[i].x, v[i].y, r[0]), r[1]).z)
			continue
		var p := v[i]
		var d := _fat(p, torso, leg, face, body)
		if d == Vector3.ZERO: continue
		nv[i] = p + d
		# normal through the inverse transpose of the field's Jacobian
		const E := 0.004
		var j := Basis(Vector3.RIGHT + (_fat(p + Vector3(E, 0, 0), torso, leg, face, body) - d) / E,
			Vector3.UP + (_fat(p + Vector3(0, E, 0), torso, leg, face, body) - d) / E,
			Vector3.BACK + (_fat(p + Vector3(0, 0, E), torso, leg, face, body) - d) / E)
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
