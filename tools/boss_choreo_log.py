"""Record the Jeff + Patrick song frame by frame (no drawing) for a choreography audit, about 20 s.

  python3 tools/boss_choreo_log.py OUT.json [--fps 60] [--end 112]

OUT.json: {"rows": row times, "words": [[text, t0, t1, who]], "tl": .., "f": [[t, {J}, {P}], ..]}; per singer: anim, pos (s in clip), shot, base, yaw, x, y, z of the node, vis,
and world metres of hips, head, hands, feet, toes, arms. analyse with tools/boss_choreo_audit.py."""
import argparse, json, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_boss as rb, render_anthem as ra

GD = '''extends Node
var out := []
var b = null
const BN := ["hips", "head", "hand.L", "hand.R", "foot.L", "foot.R", "toe.L", "toe.R", "chest", "upperarm.L", "upperarm.R", "forearm.L", "forearm.R"]
func _ready() -> void: process_priority = 1000
func _find(n: Node):
	if n.get("boss") != null and n.boss != null and n.boss.get("rows_t") != null: return n.boss
	for c in n.get_children():
		var r = _find(c)
		if r: return r
	return null
func _c(c: Dictionary) -> Dictionary:
	var sk: Skeleton3D = c.sk; var ap: AnimationPlayer = c.ap; var d := {"a": String(ap.current_animation), "p": ap.current_animation_position if ap.current_animation != "" else 0.0, "s": c.shot, "b": c.base, "yaw": c.node.rotation.y, "n": [c.node.global_position.x, c.node.global_position.y, c.node.global_position.z], "v": c.node.visible, "mv": c.mv.size(), "spx": float(c.get("spx", 0.0)), "k": {}}
	for q in BN:
		var i := sk.find_bone(q)
		if i < 0: i = sk.find_bone(q.replace(".", "_"))
		if i >= 0: var o: Vector3 = (sk.global_transform * sk.get_bone_global_pose(i)).origin; d.k[q] = [snappedf(o.x, .0001), snappedf(o.y, .0001), snappedf(o.z, .0001)]
	return d
func _process(_d: float) -> void:
	if b == null or not is_instance_valid(b):
		b = _find(get_tree().root); return
	if not (b.J is Dictionary) or b.J.is_empty() or b.P.is_empty() or b.rows_t.is_empty(): return
	out.append([b.t, _c(b.J), _c(b.P)])
func _exit_tree() -> void:
	if b == null or out.is_empty(): return
	var w := []
	for r in b.rows_t.size():
		var k: String = b.clip_of(r)
		if k == "": continue
		for q in b.lips[k].words: w.append([q[0], b.clip_t0(r) + float(q[1]), b.clip_t0(r) + float(q[2]), "J" if b.lips[k].c.who == "jeff" else "P", r])
	var f := FileAccess.open(OS.get_environment("CHOREO_OUT"), FileAccess.WRITE); f.store_string(JSON.stringify({"rows": b.rows_t, "words": w, "f": out})); f.close()
'''
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--fps", type=int, default=60); ap.add_argument("--end", type=float, default=112); a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="choreo_"); p = rb.make_project(tmp, "p", 192, 90, False)
    s = open(p + "/project.godot").read(); s = s.replace('Updater="*res://scripts/updater.gd"', 'Updater="*res://scripts/updater.gd"\nChoreoLog="*res://_choreo_log.gd"', 1); open(p + "/project.godot", "w").write(s); open(p + "/_choreo_log.gd", "w").write(GD)
    env = dict(os.environ, BOSS_AUDIO_ONLY="1", BOSS_SKIP_HERO="1", CHOREO_OUT=os.path.abspath(a.out)); lg = tmp + "/log"
    r = subprocess.run(rb.gcmd(ra.find_godot(), p, ["--fixed-fps", str(a.fps), "--disable-vsync", "--quit-after", str(int(a.end * a.fps))], tmp + "/qa"), stdout=open(lg, "wb"), stderr=subprocess.STDOUT, env=env)
    e = [l for l in open(lg, errors="replace") if "SCRIPT ERROR" in l or "Parse Error" in l]
    print("frames", len(json.load(open(a.out))["f"]) if os.path.exists(a.out) else "NONE", "script errors", len(e), *e[:3]); shutil.rmtree(tmp) if not e and os.path.exists(a.out) else print("kept", tmp)
