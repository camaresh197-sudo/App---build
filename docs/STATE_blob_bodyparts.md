# STATE toon blob shadow + body parts cleanup (fight)

Requests (user 2027-01-01): "Blob shadow under feet of characters" -> answered "Make it a toon blob shadow"; "Remove the body parts from the stage after".

## Status: DONE (verified 2027-01-01, not pushed)

## What changed
- `godot/hula/scripts/fight/level.gd`:
  - toon contact blob: `BLOB_COL := Color(0.11, 0.08, 0.20)`, `BLOB_ALPHA := 0.62`; `_blob_tex()` builds a cached 128x128 `ImageTexture`: solid disc inside d<=0.885, smoothstep AA rim to 0 at d=0.93 (d = 0 centre .. 1 rim), mipmaps. Replaces the old radial `GradientTexture2D` soft blob (black alpha .30 -> .17 -> 0). Same 1.1 x 0.8 plane at `fy + .045`; alpha = `BLOB_ALPHA * gfade^2`, grows .45 as the fighter rises (existing logic). Blob is hidden in st `scene`/`dead`/`float` (so the ready countdown and win pose have none).
  - `fx.clear()` added at the two win-pose cleanups (`_ending_vs` at the bow, end_t 1.9; `_ending` coop at end_t 1.9) beside bullets/puke/item/gift/baby cleanup.
- `godot/hula/scripts/fight/fx.gd`:
  - `clear()`: empties G/H particle arrays, zeroes multimesh visible counts, frees goos, clears ribbons.
  - `gibs()` lifetimes shortened so the burst clears right after: puddle splat 4.2 -> 1.1 s, 4 spatter puddles 2.4-3.4 -> .7-1.0, mist .5-1.05 -> .45-.8, meat/bone/cloth lumps .9-1.9 -> .55-1.0, gut ropes 1.0-1.9 -> .6-1.05. Droplets unchanged (.4-.9).
- `godot/hula/scripts/fight/qa.gd` `_cannon`: palette check unwraps the toon ShaderMaterial (`mt.get_meta("was")`) before reading the BaseMaterial3D albedo texture (the toon wrapper from 95d062cd had broken it: 5 PASS / 1 FAIL).

## Verification
- Headless: `cannon` 6/0, `mamababy` 18/0, `jakejab` 11/0, `play` 133/0; smoke exit 0, 0 SCRIPT ERROR.
- Windowed `fight cannon`: 6/0; shots `%TEMP%\opencode\qa_cannon_toon\cannon_{shot,launch,boom,floor}.jpg` show the burst and its gibs; feet crop `E:\autori_work\arena_look\blob_cannon_feet.png`.
- Clip 4.0-6.0 bots seed 1 re-rendered with toon blob + dimmed toon: `E:\autori_work\arena_look\toon_halfspeed.mp4` (4.0 s half speed, labelled), `toon_clip_sheet.jpg`; blob compare crop `blob_old_vs_new.png`, frame `%TEMP%\opencode\blob_frames\f00001.jpg`.

## Next
1. Commit; push only on user go-ahead.
2. If the toon blob reads too big/small: plane size `Vector2(1.1, .8)` in `level.gd` `_props()` and `BLOB_ALPHA` / `BLOB_COL`.
