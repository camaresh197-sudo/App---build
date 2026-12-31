# STATE: smash stick + special (Patrick T-Shirt Cannon)

## Confirmed
- User: "Patrick doesnt seem to have his t shirt cannon when you do a smash special".
- moves_patrick.gd: side B (`o.sspec`) = T-Shirt Cannon (`proj [14, "tshirt"]`); neutral B = chargeable shit throw (since 589ef630). Updated stale header comment.
- Before fix: left stick right + X = `sspec` + tshirt bullet (10% on Jake); right stick (smash stick) right + X same frame = `fsmash`; smash stick held then X = `neutral`; touch gold smash stick + SPECIAL same = `fsmash` / held = `neutral`. Nobody got side B.

## Fix
- `fighter.gd` `_special()`: if left stick < 0.35, `s = cmd.smash` when >= 0.35.
- `_ground_actions()` / `_air_actions()`: `cmd.take("special") and _special()` now runs before `cmd.take("smash")`, and consumes the smash buffer; smash-stick + special = directional special (side/up/down), smash alone unchanged.

## Next step
- Run import + qa `play`, `party`; commit and push to `godot` when the user says go.
