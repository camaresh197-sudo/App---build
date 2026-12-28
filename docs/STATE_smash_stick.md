# STATE: mobile smash stick

## Done
- `pad.gd`: `TOUCH` has `sstick` [172, 156, 0.85] (right-anchored); touch state `t_ss`, `t_sid`, `t_sfrom`, `t_sat`; `_sstick()` in `touch()` press/drag/release; `feed()` uses `t_ss` as the right-stick vector when `opt.rstick != "off"` (smash = smash attack, aim/direction, never charges; attack = tilt); `clear()` resets it.
- `touch_art.gd`: draws the gold smash stick with inner trigger ring, knob, "SMASH" label; hidden when `opt.rstick == "off"` (dimmed in edit).
- `pad_ui.gd`: `_edit` selects/drags `sstick` like the left stick (right anchored).
- `level.gd`: touch HUD hint mentions the smash stick.
- `qa.gd`: 6 checks in `_play` touch block (right = fsmash, up = usmash, down = dsmash, drag left = fsmash flipped, held never charges, ATTACK mode = ftilt).
- Verified in worktree `%TEMP%\opencode\levels_wt`: `--import`, headless `-- --smoke` (no SCRIPT ERROR), `-- <out> 0 fight play` = 130 PASS / 0 FAIL.

## Next step
- Commit (done) and push to `godot` once user says go.
