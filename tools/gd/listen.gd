extends SceneTree
# Frame-locked listening copy (Wren v29). Run under --write-movie: Godot then steps exactly 1/fps per frame and
# mixes exactly that much audio, so the sequencer and the mix share one clock. The real-time mix harness does not:
# headless, the sequencer clock and the dummy audio driver drift apart (16ths came out 111-158 ms, not 125).
# user args: <track> <seconds> [novox]  (novox mutes the Vox and VoxGrunt buses: a backing track for outside vocals)
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var snd = load("res://scripts/sound.gd").new()
	root.add_child(snd)
	await process_frame
	snd.set_volumes(8, 8)
	if a.size() > 2 and a[2] == "novox":
		for b in ["Vox", "VoxGrunt"]: AudioServer.set_bus_mute(AudioServer.get_bus_index(b), true)
	snd.start_music(a[0])
	for i in int(float(a[1]) * 60.0): await process_frame
	quit()
