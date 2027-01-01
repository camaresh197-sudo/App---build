# STATE Jake's Second Helping stage: body parts removed

User (2027-01-01): "No not in the chili run. The stage of jakes second helping (test) keeps the body parts. I don't want them there"

## Status: DONE (verified 2027-01-01, not pushed)

## Root cause
`godot/hula/scripts/fight/arena.gd` `_mess()` (called from `build()` right before `_bake(self)`): always put 20 permanent gut/chili/bun kit meshes (`GutsSausage`, `GutsCoil`, `GutsChunk`, `GutsBun`) plus 9 dark-red puddle planes onto the temple-roof stage. The arena is shared by every fight run through `scripts/fight/level.gd` (a2_4b story fight, a2_4 fight, a2_0 "test"/practice stage) so the debris was baked into the stage forever.

The intro cut (`cut.gd`) has its own 44 bits: spawned in `start()`, hidden at BORN=3.0 s, queue_freed in `done_now()` — that one already cleans up and was left alone.

## What changed
- `godot/hula/scripts/fight/arena.gd`: removed the `_mess()` call from `build()` and deleted the `_mess()` function.
- Reverted the previous (wrong-target) commit `0678d266` on `godot/hula/scripts/jake_level.gd` (Chili Run explosion cleanup was not asked for; file restored to `0678d266^` = de724acf state); deleted `docs/STATE_jake_guts.md`.

## Verification (heavy.lock held)
- Headless: `play` 133/0, `cannon` 6/0, `jakejab` 11/0, `mamababy` 18/0, smoke exit 0, 0 SCRIPT ERROR.
- Windowed `OUT 0 fight ui`: `E:\autori_work\jake_second_helping_stage\fight.jpg` shows the disco floor clean of gut/chili/bun meshes and red splat planes (compare old `%TEMP%\opencode\blob_frames\f00001.jpg` which showed them scattered across the floor).
