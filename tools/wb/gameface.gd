# Capture the face the game draws from code (scripts/hero3d.gd) as a .glb, for the Blender master's
# reference collection. Settles the hero like `rigref` (neutral expression, pose(0.0)), where the skeleton
# is near the file's rest pose, carries every visible code-drawn mesh from the head bone's pose onto its rest, and writes every visible code-drawn mesh in skeleton space, so Blender's
# glTF import lands it on the file's armature. Skinned and shape-keyed meshes are baked as drawn.
#   GAMEFACE=/abs/out.glb xvfb-run -a godot --path godot/hula --rendering-driver opengl3 -s /abs/path/tools/wb/gameface.gd
extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var out := OS.get_environment("GAMEFACE")
	if out == "": out = "/tmp/gameface.glb"
	var m = load("res://main.tscn").instantiate()
	root.add_child(m)
	for i in 10: await process_frame
	var h = m.hero3d
	m.set_process(false)
	h.auto_blink = false
	h.fixed_dt = 1.0 / 60.0
	h.set_expr("neutral", true)
	for i in 6:
		h.pose(0.0)
		await process_frame
	var skel: Skeleton3D = h.rig_skel
	var hi := skel.find_bone("head")
	var dpos := (skel.get_bone_global_pose(hi).origin - skel.get_bone_global_rest(hi).origin).length()
	print("gameface: head bone %.1f mm from its rest" % (dpos * 1000.0))
	var sk_inv := skel.global_transform.affine_inverse()
	var to_rest := skel.get_bone_global_rest(hi) * skel.get_bone_global_pose(hi).affine_inverse()
	var scene := Node3D.new(); scene.name = "game_face"
	var n := 0
	for nd in h.vp.find_children("*", "MeshInstance3D", true, false):
		var mi := nd as MeshInstance3D
		if skel.get_parent().is_ancestor_of(mi) or not mi.is_visible_in_tree() or mi.layers == 0 or mi.mesh == null:
			continue
		if not _in_head(mi, h): continue
		var mesh: Mesh = mi.mesh
		if mi.skin != null and mi.get_node_or_null(mi.skeleton) != null:
			mesh = mi.bake_mesh_from_current_skeleton_pose()
		elif mesh is ArrayMesh and (mesh as ArrayMesh).get_blend_shape_count() > 0:
			mesh = mi.bake_mesh_from_current_blend_shape_mix()
		if mesh == null or mesh.get_surface_count() == 0: continue
		var c := MeshInstance3D.new()
		c.name = "game_" + String(mi.name).replace("@", "") + "_" + str(n)
		c.mesh = mesh
		for s in mesh.get_surface_count():
			var mat: Material = mi.get_active_material(s)
			if mat != null: c.set_surface_override_material(s, mat)
		c.transform = to_rest * sk_inv * mi.global_transform   # carried from the head's current pose onto its rest
		scene.add_child(c); c.owner = scene
		n += 1
	var doc := GLTFDocument.new(); var st := GLTFState.new()
	doc.append_from_scene(scene, st)
	doc.write_to_filesystem(st, out)
	print("gameface: wrote %d meshes to %s" % [n, out])
	quit(0)

# code-drawn face parts: under the control head, the eye/lid bones, or the neck skin
func _in_head(mi: MeshInstance3D, h) -> bool:
	var p: Node = mi
	while p != null and p != h.vp:
		var pn := String(p.name)
		if pn == "head" or pn == "neck_skin_skel" or pn.begins_with("white_") or pn.begins_with("iris_") \
				or pn.begins_with("pupil_") or pn.begins_with("lidu_") or pn.begins_with("lidl_"):
			return true
		p = p.get_parent()
	return false
