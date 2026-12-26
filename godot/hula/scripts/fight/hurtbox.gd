extends Area3D
# Where he can be hit: capsules head to feet, laid on his bones as they are this step.
const BODY := [["HD", "CH", .27], ["CH", "PE", .34], ["PE", "LK", .21], ["PE", "RK", .21], ["LK", "LF", .17], ["RK", "RF", .17]]
var size := 1.0                      # Jake is a bigger target
var segments: Array = []             # [from, to, radius] on the fight plane

func refresh(pts: Dictionary) -> Array:
	segments = []
	for i in BODY.size():
		var q: Array = BODY[i]; var s := get_child(i) as CollisionShape3D
		s.disabled = not (pts.has(q[0]) and pts.has(q[1]))
		if s.disabled: continue
		var a := Vector2(pts[q[0]].x, pts[q[0]].y); var b := Vector2(pts[q[1]].x, pts[q[1]].y); var r: float = q[2] * size
		segments.append([a, b, r])
		var c := s.shape as CapsuleShape3D; c.radius = r; c.height = a.distance_to(b) + r * 2.0
		s.global_transform = Transform3D(Basis(Vector3.BACK, (b - a).angle() - PI * .5) if a != b else Basis(), Vector3((a.x + b.x) * .5, (a.y + b.y) * .5, 0))
	return segments

func depth(a: Vector2, b: Vector2, r: float) -> float:      # how far into him the line reaches
	var most := -1e9
	for s in segments:
		var q := Geometry2D.get_closest_points_between_segments(a, b, s[0], s[1])
		most = maxf(most, r + float(s[2]) - q[0].distance_to(q[1]))
	return most

func touch(a: Vector2, b: Vector2, r: float):      # where the line a-b, r thick, meets him, or null
	for s in segments:
		var q := Geometry2D.get_closest_points_between_segments(a, b, s[0], s[1])
		if q[0].distance_to(q[1]) < r + float(s[2]): return q[0].lerp(q[1], r / (r + float(s[2])))
	return null
