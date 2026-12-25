extends RefCounted
# The on-screen stick and buttons, drawn the same in the fight and in the CONTROLS screen.
const Pad = preload("res://scripts/fight/pad.gd")
const COL := {"attack": Color("ff5148"), "special": Color("4fc3ff"), "jump": Color("6fe06a"), "dodge": Color("c9a2ff"), "parry": Color("35f0c0"), "power": Color("ffcf3a")}
const TXT := {"attack": "HIT", "special": "SPECIAL", "jump": "JUMP", "dodge": "DODGE", "parry": "PARRY", "power": "POWER"}
static func paint(m, pad, R: float, edit: String, meter: float, font: Font) -> void:
	var op: float = pad.c.opt.op; if edit != "": op = maxf(op, .3)
	var q: Array = pad.place("stick", R); var at: Vector2 = pad.t_from if pad.t_id >= 0 and edit == "" else q[0]; var sr: float = Pad.SR * q[1]
	m.draw_circle(at, sr, Color(.05, .03, .12, op * .45)); m.draw_arc(at, sr, 0, TAU, 48, Color(1, 1, 1, op * .6) if edit != "stick" else Color.WHITE, 2.0, true)
	m.draw_arc(at, sr * .58, 0, TAU, 48, Color(1, .35, .3, op * .5), 1.2, true)      # past this ring a hit is a smash
	var th: Vector2 = Vector2(pad.t_stick.x, -pad.t_stick.y) * sr * .9 if edit == "" else Vector2.ZERO; m.draw_circle(at + th, sr * .40, Color(1, 1, 1, op * .55)); m.draw_arc(at + th, sr * .40, 0, TAU, 30, Color(1, 1, 1, op), 1.6, true)
	for a in COL:
		var b: Array = pad.place(a, R); var c: Color = COL[a]; var on: bool = pad.t_hold.has(a) and edit == ""; var r: float = Pad.BR * b[1]; var dim: bool = a == "power" and meter < 1.0
		m.draw_circle(b[0], r, Color(c, op * (.8 if on else (.18 if dim else .40)))); m.draw_arc(b[0], r, 0, TAU, 36, Color(c.lightened(.35), op * (1.0 if not dim else .6)) if edit != a else Color.WHITE, 2.2, true)
		if a == "power" and edit == "": m.draw_arc(b[0], r + 3.5, -PI * .5, -PI * .5 + TAU * meter, 40, Color(c, minf(1.0, op + .3)), 3.0, true)
		var z := int(r * (.50 if (TXT[a] as String).length() < 6 else .42)); var w := font.get_string_size(TXT[a], HORIZONTAL_ALIGNMENT_LEFT, -1, z).x; m.draw_string_outline(font, b[0] + Vector2(-w * .5, z * .38), TXT[a], HORIZONTAL_ALIGNMENT_LEFT, -1, z, 3, Color(.05, .02, .09, op)); m.draw_string(font, b[0] + Vector2(-w * .5, z * .38), TXT[a], HORIZONTAL_ALIGNMENT_LEFT, -1, z, Color(1, 1, 1, minf(1.0, op + .3)))
	if pad.t_hold.has("attack") and edit == "":
		var b: Array = pad.place("attack", R); var d := Vector2(pad.t_smash.x, -pad.t_smash.y)
		if d.length() > .1: m.draw_line(b[0], b[0] + d * 62.0, Color(1, .8, .3, .9), 4.0, true); m.draw_circle(b[0] + d * 62.0, 8.0, Color(1, .8, .3, .95)); m.draw_arc(b[0], 62.0, 0, TAU, 40, Color(1, .8, .3, .3), 1.2, true)
