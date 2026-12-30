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
	# a carried thing moves as one piece, by the field at its own middle, so it rides the belly without stretching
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
	for nm in sum:
		rigid[nm] = field((sum[nm][0] as Vector3) / float(sum[nm][1]), _share(nm))
		(rigid)[nm] = (rigid[nm] as Vector3) * Vector3(1.0, 0.0, 1.0)      # they rest on top of the gut instead of dropping under it
	for n in model.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		var src := mi.mesh as ArrayMesh
		var nm_s := String(mi.name)
		if src == null or mi.skin == null or nm_s in ["Hair", "Jake_Mouth", "Jake_Eyelids"]: continue
		var prev_count := src.get_blend_shape_count()
		var is_rel := prev_count > 0 and src.blend_shape_mode == Mesh.BLEND_SHAPE_MODE_RELATIVE
		var am := ArrayMesh.new()
		am.blend_shape_mode = src.blend_shape_mode if prev_count > 0 else Mesh.BLEND_SHAPE_MODE_NORMALIZED
		for b in prev_count:
			am.add_blend_shape(src.get_blend_shape_name(b))
		var gut_idx := prev_count
		am.add_blend_shape("gut")
		for s in src.get_surface_count():
			var a := src.surface_get_arrays(s)
			var bs_arrs: Array = src.surface_get_blend_shape_arrays(s) if prev_count > 0 else []
			var shape := _shape(a, mi.skin, skel, rigid, is_rel)
			bs_arrs.append(shape)
			var flags := 0
			if (a[Mesh.ARRAY_BONES] as PackedInt32Array).size() == 8 * (a[Mesh.ARRAY_VERTEX] as PackedVector3Array).size():
				flags = Mesh.ARRAY_FLAG_USE_8_BONE_WEIGHTS
			am.add_surface_from_arrays(src.surface_get_primitive_type(s), a, bs_arrs, {}, flags)
			am.surface_set_material(am.get_surface_count() - 1, src.surface_get_material(s))
		var over: Array = []
		for s in src.get_surface_count(): over.append(mi.get_surface_override_material(s))
		var prev_vals: Array[float] = []
		for b in prev_count: prev_vals.append(mi.get_blend_shape_value(b))
		mi.mesh = am
		for s in over.size(): mi.set_surface_override_material(s, over[s])
		for b in prev_count: mi.set_blend_shape_value(b, prev_vals[b])
		out.append([mi, gut_idx])
	return out

## The blend shape arrays of one surface: moved positions, with normals and tangents bent to match.
## When is_rel is true (BLEND_SHAPE_MODE_RELATIVE), stores deltas relative to the base surface.
static func _shape(a: Array, skin: Skin, skel: Skeleton3D, rigid: Dictionary, is_rel := false) -> Array:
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
		var piece := ""
		for k in per:
			var w := wts[i * per + k]
			if w <= 0.0: continue
			var b := bones[i * per + k]
			torso += w * float(share[b])
			if w >= 0.9 and rigid.has(names[b]): piece = names[b]
		if piece != "":
			nv[i] = v[i] + (rigid[piece] as Vector3)
			continue
		var p := v[i]
		var d := field(p, torso)
		if d == Vector3.ZERO: continue
		nv[i] = p + d
		# normal through the inverse transpose of the field's Jacobian
		const E := 0.004
		var j := Basis(Vector3.RIGHT + (field(p + Vector3(E, 0, 0), torso) - d) / E,
			Vector3.UP + (field(p + Vector3(0, E, 0), torso) - d) / E,
			Vector3.BACK + (field(p + Vector3(0, 0, E), torso) - d) / E)
		if absf(j.determinant()) < 0.05: continue
		nn[i] = (j.inverse().transposed() * nr[i]).normalized()
		if nt != null:
			var t := (j * Vector3(tg[i * 4], tg[i * 4 + 1], tg[i * 4 + 2])).normalized()
			nt[i * 4] = t.x; nt[i * 4 + 1] = t.y; nt[i * 4 + 2] = t.z
	if is_rel:
		for i in v.size():
			nv[i] -= v[i]
			nn[i] -= nr[i]
			if nt != null:
				nt[i * 4] -= tg[i * 4]
				nt[i * 4 + 1] -= tg[i * 4 + 1]
				nt[i * 4 + 2] -= tg[i * 4 + 2]
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = nv
	out[Mesh.ARRAY_NORMAL] = nn
	if nt != null: out[Mesh.ARRAY_TANGENT] = nt
	return out
