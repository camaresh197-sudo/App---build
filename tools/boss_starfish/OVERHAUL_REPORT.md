# PICK UP HERE (next agent)

**The user's ask** (Wren v39): "do the Patrick overhaul next"; "Hybrid Rig 65-80 bones + 52 ARKit Blend Shapes"; "Massively increase their quality... use lots of references. Your budget is 300k faces each... Quality, and not smoothing, is the most important"; a hybrid bone rig like Jeff's. Then the head notes: "The bottom teeth aren't in the mouth. The ring is not going through the mouth right" (plus ragged lid edge, thin head side).

**Read first:** `overhaul/research/BRIEF.md` (hard constraints: keep every bone name and landmark, ARKit shapes on the head mesh only, <=30 surfaces, 4 influences, the 16-shape early gate), then `body_rig.md` (Patrick 79-bone list), `face_rig.md`, `quality.md`. Findings: WREN.md W285 (rig research), W279/W280/W281 (fps 30, toe bones, plant.py), W253 (16 blend-shape limit, contradicted by W285: re-verify with `overhaul/make_gate.py` in a real Godot render).

**Files:** `patrick_geom.py` + `patrick_head.py` (head module, ~115k tris) are the new code; `build_patrick.py` still builds the OLD model and is untouched; `*.v41bak` (script, blend, glb) are the rollback copies, untracked; keep them.

**Next steps, in order:**
1. `cd tools/boss_starfish && OUTD=/your/scratch blender -b -P overhaul/t_head.py` (headless, ~1-2 min); look at `head_sheet.png`, `h_mouth.png`, `h_mouth34.png`. Check the 4 user notes below; `overhaul/xsec.py` draws a cross-section through the mouth (args: blend out x|z value zlo zhi ylo yhi) for teeth/ring depth.
2. Add jawOpen=1 close-ups (teeth must stay inside the lower lip, ring must pass through it) and show the user before the body.
3. Then the "Left" list below. Run Blender jobs one at a time: two Blender/Godot runs at once OOM this container.
4. Don't run build_duet.py until build_patrick.py is rewritten; it is ~20 min and must run alone. It also still needs a re-run for the double chorus slap (HANDOFF Wren v39).

# Status when the v39 session ended (unfinished)

## Done
- tools/boss_starfish/render_sheets.py (new): contact sheets (body/detail/face/shapes/visemes/poses) and face-bone posing that copies boss.gd.
- tools/boss_starfish/patrick_geom.py (new): mesh helpers (Part, prototypes, tubes, sharpen, orient_out).
- tools/boss_starfish/patrick_head.py (new): head module. It builds the star head (one grid of loops round the mouth, rim, back, mouth bag), eyes, lids, socket rims, teeth, tongue, lip ring, brow studs, mohawk, tape, tubercles and spots. About 115k triangles. Test harness and last render: `overhaul/t_head.py`, `overhaul/last_head_sheet.png` (render from BEFORE the fixes below).
- Fixes made after the last render, never built or rendered:
  - lower teeth moved deeper inside the mouth, behind the lower lip, with a deeper lower bag and gum;
  - lip ring rebuilt as a front-to-back hoop through the lower lip (x = M_X-0.022, centre 7.8 mm under the parting, R 8.6 mm, wire 1.35 mm);
  - socket-rim trace now starts inside the lid sphere (the last render showed stray loops above the eyes);
  - head given more depth (B_B 0.135, thicker arms, fuller profile; the eyes and mouth come about 1 cm forward);
  - rim/back seam step fixed (0.8 to 0.9);
  - no front tubercles beside the mouth or at grazing angles.

## Not touched
- build_patrick.py is unchanged and still builds the old model (*.v41bak kept). No model, GLB or PNG files were updated. The head scripts are committed (`3eb8d70`, `0320346`).

## Left
- Rebuild and check the head: close-ups of the lip ring and teeth, closed and with jawOpen=1.
- Body module: jeans with knee holes, boots, belt, tee with paper sheet, vest, choker, arms with tube feet, tail.
- Hands: CC0 hand with 30 finger bones.
- Face rig and shapes (patrick_face.py): face bones pointing +Z, the ARKit shapes plus teethDown and eyePop.
- Rewrite build_patrick.py, keeping the animation block word for word.
- Check in Godot, render the sheets, write this report in full.

## User's open notes
1. Bottom teeth inside the mouth (fix written, not yet checked).
2. Lip ring must pierce the lower lip (fix written, not yet checked).
3. Ragged lid/cheek edge under the eyes (socket rim added; trace bug fixed, not yet checked).
4. Head side view was a thin wedge (more depth added, a first render looked fuller).

## Findings
- Every old face name Patrick uses (lip-sync shapes and _face calls) is in boss.gd's AK_P map, so none are missing.
- build_duet.py loads only "PatrickRig" and "Patrick", so it won't see a separate Patrick_face mesh in its overlap checks.
- Tracked model/patrick.blend is out of date (the old 22-bone version).
