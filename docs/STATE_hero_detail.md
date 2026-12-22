# STATE: hero detail pass (user 2026-12-22: "Move on to the hero model. Add a massive amount more of detail without changing performance a ton")
Measured before (headless count, dance pose): 378,324 tris, 81 visible meshes, 78 surfaces, 23 materials.
- waste: head skin 95.7k, each ear 80.6k + 4.2k helix (code meshes in hero3d.gd), fingers = 1.3k capsules each (20 of them).
- suit_jacket 18k, suit_trousers 14k, almost no detail; boots = capsules + a gold ball; hat 4 parts; no normal maps anywhere.
- drawn in a 280x380 viewport (main.gd _hero ~118 field units tall), portrait 320x320, seat view in pillar.gd (do not touch the pillar level).
Constraints: CI re-exports character_skinned.glb from blender/character_rigged.blend, so new parts go in their OWN glb; suit parts are matched by name (spine_2..8);
hand-on-hip grips were solved against the current suit surface, so keep the body size; hat colour must stay recolourable (HAT_COL, rig_hat_mats).
Plan: cut the head/ear waste, spend it on a new outfit (charro suit, boots, sombrero, one-piece hands, hair) with baked normal/ORM maps, few draw calls, total under 378k.
- 2026-12-22 user: "You aren't doing any work to his face too?" -> YES: keep the shape and expressions, add skin pores/tone, stubble, brow + mustache hairs, eye detail, hair locks. After the outfit.
- Outfit builder: tools/hero_outfit/ (lib.py = parts as functions + glb writer, rest.json = joints of the author pose, build.py). Own glb, flat skeleton driven from hero3d joints.
- 2026-12-22 user (NEXT TASK, after the hero model): "After you rework the hero, smooth and fix his dance animations on, the main screen" -> hero3d.gd _move()/_muscle()/CYC (auto_dance on the title), main.gd title _hero.
- Outfit DONE in game (hero_outfit.glb 125.6k tris, 2 meshes 4 surfaces, hero3d.gd _load_outfit/_fit_sync, OUTFIT flag). Hip/clap grips still look right. Next: face (skin, stubble, brows, mustache, eyes, hair), cut ears 80k each.
- Face + hair DONE in game: painted skin (hero_face_*), brows/mustache as real hairs, eyes, 24k-tri hair locks. Head 208x152, ears 57x79. TOTAL 378k -> 278k tris, 81 -> 26 meshes. README in tools/hero_outfit. Not pushed. Left: check hat recolour, pillar seat, cutscenes; then the title dance.
- 2026-12-22 user: "I think you can make his eyes better" "And lips too" -> doing eyes/lids/lashes + lips. They pressed Stop on the title-dance work (measured only: /tmp/pw/hero/cyc.gd, cyc.py; worst = changes between moves, dance restart at the end of the cycle, disco/flex arm snaps); resume it only if they say so. Do not work on the thrust move or its prop.
- 2026-12-22 user: "You made him too old. He's supposed to be like 30" -> no wrinkles, bags, crow's feet, folds; light stubble; clear skin.
- FOUND: the drawn head skin is the copy head_12_skinned made by _build_neck_skin; the jaw blend shapes (_skin_jaw) are only on the hidden original, so the lower lip and chin never moved with the jaw and the mouth interior covered the lip (also in the pushed version).
- 2026-12-22 user: "Do his nose too". Eyes (LID_SHADER, lashes, lid shadow), lips (jaw on the drawn copy) and age done, tuning.
- HERO DONE, committed locally, NOT pushed (waiting for the user's go-ahead). 285k tris (was 378k), 33 meshes (was 81), pose 3.6 ms (was 9.3). Checked: title, run, pillar seat, hat recolour, 0 script errors.
- Next, only if the user says go on: smooth the title-screen dance (changes between moves are 0.2 s cuts through the hula, timed in seconds instead of bars; the restart of the cycle jumps; disco and flex arms snap). Leave the thrust move and its prop alone (sexual content), and say so.
- 2026-12-22 user: "Push it, then smooth the title screen dance" -> hero pushed; dance work GO.
- PUSHED 51e909f1 (merged 5 pillar-dancer commits from godot). DANCE plan (hero3d.gd): direct crossfade old move -> new move (gest_prev, _xk, feet step one after the other), CYC in beats on bar lines, hula phase locked to the beat, _give() instead of pow(1-bf) (jumped every beat), slower arm travel in flex/disco/power. "thrust" case and prop left as they are.
- 2026-12-22 title dance DONE locally (worst jolt outside thrust 1634 -> 165 m/s2, 0 arm-in-hat frames; clip frames /tmp/pw/hero/cl). User: "The face is way too smooth" -> bring back pores/tone variation/stubble in tools/hero_outfit/face.py, NO wrinkles (he must stay ~30).
