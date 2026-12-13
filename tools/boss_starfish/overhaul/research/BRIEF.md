# Boss rebuild brief (Jeff + Patrick) — read fully before starting

> Copied into the repo 2026-12-13 from the lost container scratchpad. Read "scratchpad/research/X.md" as `tools/boss_starfish/overhaul/research/X.md` and "scratchpad/rebuild/<name>/" as your own scratch folder. The `bstest` and `research/t/` test folders it names were not kept.

User's words: "Hybrid Rig 65–80 bones + 52 ARKit Blend Shapes — bones for jaw/tongue/eye arcs and 52 ARKit blend shapes for crisp
lip-sync and facial micro-expressions." "Massively increase their quality. Again, use lots of references. Your budget is 300k faces
each but you don't have to use all of that. Quality, and not smoothing, is the most important. Use as many meshes as you need to to
show more detail." The bosses are now shown 1.5x bigger in a first-person view; singing faces must read clearly.

Specs (read all three; they cite references and contain tested Blender 5.2 code):
- scratchpad/research/body_rig.md  (bone lists Jeff 78 / Patrick 79, weighting code, twist pass)
- scratchpad/research/face_rig.md  (52 ARKit shapes, how to build procedurally, face bones, viseme matrices)
- scratchpad/research/quality.md   (part-by-part upgrades, face construction, bake pipeline, budgets, pitfalls)
(scratchpad = /tmp/claude-0/s/737407623511/scratchpad)

## Hard constraints
1. KEEP every existing bone name and role, and keep proportions/landmarks: overall height, root/hips/foot/hand/head positions,
   butt/cheek positions, arm/leg lengths. Paired duet moves (spanks, hip bumps, gropes) are solved against these in
   tools/boss_duet/build_duet.py, foot IK in tools/boss_duet/plant.py, and game anchors (eye/mouth/butt heights) in
   godot/hula/scripts/boss.gd. If a landmark must move > 1 cm, report it with the new value.
2. Edit ONLY your own character's directory (Jeff: tools/boss_jeff/, Patrick: tools/boss_starfish/). Do NOT edit build_duet.py,
   plant.py, boss.gd or anything under godot/. Do NOT run build_duet.py (the other agent shares it). Do NOT git commit/push.
   Write outputs where your build script already writes its .blend (the duet build reads it); keep a backup copy of the old
   .blend + script first (e.g. *.v41bak) so we can roll back.
3. Face: jaw, tongue (3 bones), eye L/R (+ lids if useful) as bones; the 52 ARKit shapes with exact ARKit names, ON THE HEAD/FACE
   MESH ONLY (Godot stores morphs densely). Keep the character's non-ARKit special shapes under their old names (Jeff: blush,
   drool, stain — stain lives on its own mesh per W253; Patrick: tongue_out, derp, any others the game uses). The old viseme
   names (Jeff AI,E,O,U,MBP,FV,LN,smile,frown,brow_*,peek,blink,bite; Patrick open,wide,round,closed,fv,blink,look_*,smile,frown,
   surprised) will be mapped at runtime to ARKit weights by the supervisor — you do not need to keep them, but put your final
   old->ARKit(+jaw angle) mapping matrix in your report file (start from face_rig.md, tune it by rendering).
   Face bones must not be keyed by the existing BONES/key loops (they key every bone to identity) — leave them unkeyed in actions.
4. Budget <= 300k triangles; quality.md suggests ~216k Jeff / ~182k Patrick. Real geometric and material detail, not
   subdivision smoothing. Renderer is Godot gl_compatibility (mobile): no alpha-to-coverage, no SSS; prefer opaque geometry
   (mesh lashes, hair clumps), keep total surfaces (mesh x material) per character <= ~30, max 4 bone influences per vertex.
5. EARLY GATE (do first, report if it fails): export a small GLB from your pipeline with >= 30 shape keys on a skinned mesh and
   confirm in Godot (gl_compatibility, xvfb-run ... godot --rendering-driver opengl3) that a shape with index >= 16 visibly
   applies. Old finding W253 said only the first 16 apply; a procedural test now says all 52 do. If an imported GLB fails, split
   shapes across meshes of <= 16 each and say so.
6. Blender: /usr/local/bin/blender (5.2), headless. Long builds: run in background and poll; never pipe a long run into head.

## Verify before reporting
- Contact sheets (your existing render/preview scripts): full body front/3-4/back, face close-up neutral, face sheet of all 52
  shapes (small grid), and a few existing actions (idle, dance, sing) to show deformation (shoulders, hips, knees, butt).
  Save PNGs under scratchpad/rebuild/<name>/ and LOOK at them; fix what looks wrong.
- Print: triangle count per mesh and total, bone count, shape-key names, surfaces count, GLB size.
- Report file scratchpad/rebuild/<name>/REPORT.md: counts, files changed, landmark changes, mapping matrix, known issues.
- Final reply: <= 150 words + report path.
