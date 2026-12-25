extends Area3D
# What he strikes with. One shape per hit of the current move. FrameData (the AnimationPlayer) keys each shape on and
# off; the level reads which are on and tests them in the same 1/60 s step (engine area signals would come a tick late).
var data: Array = []                 # AttackData for Hit0, Hit1...

func arm(hits: Array) -> void: data = hits; clear()
func clear() -> void:
	for s in get_children(): (s as CollisionShape3D).disabled = true
func live() -> Array:                # [shape index, AttackData] of every hit that is on
	var out := []
	for i in data.size():
		if not (get_child(i) as CollisionShape3D).disabled: out.append([i, data[i]])
	return out
func place(i: int, a: Vector2, b: Vector2, r: float) -> void:      # the capsule from a to b, so "Visible Collision Shapes" shows it
	var s := get_child(i) as CollisionShape3D; var c := s.shape as CapsuleShape3D
	c.radius = r; c.height = a.distance_to(b) + r * 2.0
	s.global_transform = Transform3D(Basis(Vector3.BACK, (b - a).angle() - PI * .5) if a != b else Basis(), Vector3((a.x + b.x) * .5, (a.y + b.y) * .5, 0))
