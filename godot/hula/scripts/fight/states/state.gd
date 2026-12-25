extends RefCounted
# Base of one fighter state. While the fighter is in a state this script serves (me.st), the state machine calls
# step() every 1/60 s. Change state with me.act("name") or me.attack("move").
func step(_me) -> void: pass
