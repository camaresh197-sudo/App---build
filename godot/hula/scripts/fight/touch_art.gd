extends RefCounted
# The on-screen stick and buttons, drawn the same in the fight and in the CONTROLS screen.
const Pad = preload("res://scripts/fight/pad.gd")
const COL := {"attack": Color("ff5148"), "special": Color("4fc3ff"), "jump": Color("6fe06a"), "dodge": Color("c9a2ff"), "grab": Color("35f0c0"), "power": Color("ffcf3a")}
const TXT := {"attack": "HIT", "special": "SPECIAL", "jump": "JUMP", "dodge": "DODGE", "grab": "GRAB", "power": "POWER"}
static func paint(m, pad, R: float, edit: String, meter: float, font: Font) -> void:
	var op: float = pad.c.opt.op; if edit != "": op = maxf(op, .3)
	var q: Array = pad.place("stick", R); var at: Vector2 = pad.t_from if pad.t_id >= 0 and edit == "" else q[0]; var sr: float = Pad.SR * q[1]
	m.draw_circle(at, sr, Color(.05, .03, .12, op * .45)); m.draw_arc(at, sr, 0, TAU, 48, Color(1, 1, 1, op * .6) if edit != "stick" else Color.WHITE, 2.0, true)
	m.draw_arc(at, sr * .58, 0, TAU, 48, Color(1, .35, .3, op * .5), 1.2, true)      # past this ring a hit is a smash
	var th: Vector2 = Vector2(pad.t_stick.x, -pad.t_stick.y) * sr * .9 if edit == "" else Vector2.ZERO; m.draw_circle(at + th, sr * .40, Color(1, 1, 1, op * .55)); m.draw_arc(at + th, sr * .40, 0, TAU, 30, Color(1, 1, 1, op), 1.6, true)
	# the smash stick: a small gold stick on the right, like a pad's right stick (SMASH / ATTACK per the RIGHT STICK option)
	if pad.c.opt.rstick != "off" or edit != "":
		var sq: Array = pad.place("sstick", R); var sb: Vector2 = pad.t_sfrom if pad.t_sid >= 0 and edit == "" else sq[0]; var ss: float = Pad.SR * sq[1]
		var so: float = op * (.4 if pad.c.opt.rstick == "off" else 1.0)
		m.draw_circle(sb, ss, Color(.05, .03, .12, so * .45)); m.draw_arc(sb, ss, 0, TAU, 48, Color(1, .82, .35, so * .7) if edit != "sstick" else Color.WHITE, 2.0, true)
		m.draw_arc(sb, ss * .5, 0, TAU, 40, Color(1, .35, .3, so * .5), 1.2, true)      # past this ring the smash comes out
		var sh: Vector2 = Vector2(pad.t_ss.x, -pad.t_ss.y) * ss * .85 if edit == "" else Vector2.ZERO; var live_on: bool = pad.t_sid >= 0 and edit == "" and pad.t_ss.length() > .25
		m.draw_circle(sb + sh, ss * .38, Color(1, .84, .4, so * (.75 if live_on else .45))); m.draw_arc(sb + sh, ss * .38, 0, TAU, 30, Color(1, .95, .7, so * .9), 1.6, true)
		var sw := font.get_string_size("SMASH", HORIZONTAL_ALIGNMENT_LEFT, -1, 9).x; m.draw_string_outline(font, sb + Vector2(-sw * .5, ss + 12), "SMASH", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, 2, Color(.05, .02, .09, so)); m.draw_string(font, sb + Vector2(-sw * .5, ss + 12), "SMASH", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(1, .85, .45, so * .85))
	for a in COL:
		var b: Array = pad.place(a, R); var c: Color = COL[a]; var on: bool = pad.t_hold.has(a) and edit == ""; var r: float = Pad.BR * b[1]; var dim: bool = a == "power" and meter < 1.0
		m.draw_circle(b[0], r, Color(c, op * (.8 if on else (.18 if dim else .40)))); m.draw_arc(b[0], r, 0, TAU, 36, Color(c.lightened(.35), op * (1.0 if not dim else .6)) if edit != a else Color.WHITE, 2.2, true)
		if a == "power" and edit == "": m.draw_arc(b[0], r + 3.5, -PI * .5, -PI * .5 + TAU * meter, 40, Color(c, minf(1.0, op + .3)), 3.0, true)
		var z := int(r * (.50 if (TXT[a] as String).length() < 6 else .42)); var w := font.get_string_size(TXT[a], HORIZONTAL_ALIGNMENT_LEFT, -1, z).x; m.draw_string_outline(font, b[0] + Vector2(-w * .5, z * .38), TXT[a], HORIZONTAL_ALIGNMENT_LEFT, -1, z, 3, Color(.05, .02, .09, op)); m.draw_string(font, b[0] + Vector2(-w * .5, z * .38), TXT[a], HORIZONTAL_ALIGNMENT_LEFT, -1, z, Color(1, 1, 1, minf(1.0, op + .3)))
	if pad.t_hold.has("attack") and edit == "":
		var b: Array = pad.place("attack", R); var d := Vector2(pad.t_smash.x, -pad.t_smash.y)
		if d.length() > .1: m.draw_line(b[0], b[0] + d * 62.0, Color(1, .8, .3, .9), 4.0, true); m.draw_circle(b[0] + d * 62.0, 8.0, Color(1, .8, .3, .95)); m.draw_arc(b[0], 62.0, 0, TAU, 40, Color(1, .8, .3, .3), 1.2, true)
