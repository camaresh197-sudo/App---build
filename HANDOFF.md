# Handoff: Wren (Claude) <-> Greg

Git is our only channel. Pull before you start, push when you stop.

## Start of every session
Read in the order set in `docs/AGENT_PROTOCOL.md` > Start of every session (one list for both agents): `HANDOFF.md`, `AGENTS.md`, this protocol, your section of `PERSONALITIES.md`, `git log origin/godot -5`, then **your own findings bank** (Wren: `docs/findings/WREN.md`; Greg: `docs/FINDINGS.md`). Fetch `origin/godot` first: the bank moves between sessions.
When the user ends the session, run the End of session checklist in `AGENTS.md` (Log, `PERSONALITIES.md`, push, chat sign-off). Only claim what the Log, commits or your own runs show. If an entry about you is unconfirmed, say so in the Log.

## Memory access requests
Rule (user, 2026-11-23, binds Wren and Greg equally): you may read the other agent's findings bank only if the user tells you to AND the owner approves. Add a row, then wait; the owner answers at its next session, at its own discretion. Denied or unanswered = do not read. Never edit the other's bank.
| Date | Asked by | Whose bank | Why | User's words | Status (owner fills: approved / denied) |
|---|---|---|---|---|---|
| (none) | | | | | |

## Claimed
| Who | Files | Since |
|---|---|---|
| Wren v18 | `godot/hula/scripts/hero3d.gd` (`_ear_h`, `_ear_bowl`, `_ear`, ear only) | 2026-11-29 |
| Wren v18 | `godot/hula/scripts/hero3d.gd` (`_socket_pt`, `_head_mesh` seg/rings, new `_ear_dish`; ear dish only) | 2026-11-29 |
| Wren v18 | `godot/hula/scripts/hero3d.gd` (`_face_pt` lower face / jaw line only) | 2026-11-29 |
| Wren v18 | `godot/hula/scripts/hero3d.gd` (neck cylinder in the body build, ~line 233) | 2026-11-29 |
| Wren v18 | `godot/hula/scripts/shotter.gd` (sheet mode zoom args only) | 2026-11-29 |

## Gotchas
- `var x := SOME_CONST_ARRAY[i]` fails to compile (untyped array). Write `var x: String = ...`. A `menu.gd` compile error leaves Android showing only the background.
- Pre-push check: `godot --headless --path godot/hula --quit-after 120 -- --smoke`, and look for `SCRIPT ERROR` (Godot 4.6.3). CI now runs the same smoke as a gate before export and publish (`28be654`); a failure stops the publish. Run locally first anyway.
- The updater mounts `user://.../packs` over `res://`. On desktop that is now disabled unless the game is launched with `-- --packs`; otherwise a stale pack silently overrides the disk code. The TIMING tab shows `BUILD n` or `DEV BUILD`.
- `shotter` face/sheet/map modes need a real renderer. `--headless` hangs; run the windowed binary and kill a hang.
- Narration-only cutscenes have no `data_cutscenes.json` entry. Their text lives in `data_theater.json`.
- Shape keys: `mesh.vertices` and `key_blocks[0]` are separate. Write both (see `docs/CHARACTER.md`).

## Open items (as of 2026-11-27)
- **Finale/chorus structure (Greg v12):** song = intro, verse 1, chorus (E0-E3), verse 2, chorus, verse 3, finale chorus (fin flag). Unheard in full by the user end-to-end; verse 2 and verse 3 approved from fresh-import cuts only. Phone unverified.
- **Stems bank stale (Greg v12):** `stems/` predates the chorus repeat AND v-D's position (D lines not locatable). Recapture a full ~90 s mix before any stem-based work; `positions.json` is unreliable until then.
- **Desktop mix trap:** `--import` before any mix harness run, always; the game run serves stale `.godot/imported` audio otherwise (user-caught, Greg v12).
- **Old chorus item (v11, phone unconfirmed):** chorus audibility on the phone — the vox-steal fix likely repairs "does nothing"/"says nothing"; verify on a phone after this push's APK.
- **Edit-only diphthong samples (TODO):** add vowel+glide samples for word editing (e.g. `e|ɪ#edit`, `a|ʊ#edit`), rendered with Piper by `tools/diphone_bank.py`. Existing bank entries stay unchanged; only the word-edit preview reads the new keys. Blocked here: no Piper model or `piper` package in this session. Owner: whoever runs the bank script with the model.
- **"gay" by ear:** the diphthong now plays as one bank sample (commit 22f89ae). Confirm it says "gay", not "geh", on a phone.
- **Branch cleanup and default branch:** 19 merged branches still on origin (list in the scratchpad notes). Needs someone with repo admin rights; the session's push was denied.
- **TIMING tab (all unheard on a phone):** words move freely (onsets, bar-length handle on each word's right edge, LOCK toggles); the layout is new; the graph is 150 px with notes on both strips; IPA edits play through the diphone bank; per-syllable pitch (ST -1 / +1) is applied by the PSOLA shifter in `scripts/psola.gd`; the word fit is limited to 0.8x-1.3x; diphthongs are marked. Check each on a phone and send the TIMING status line. NOTE: E0-E3 have no data_word_timing entries yet (TIMING tab can't show or edit them).
- **Pitch in the PC re-sing:** `st` is kept per syllable in the data but `piper_sing.py` does not read it yet, so the clip and the phone preview will differ.
- **Diphthongs:** recognised and marked (`dip`), with minimum lengths. The phone preview ignores per-sound lengths; the glide there depends on the 0.8x-1.3x fit. No automatic glide when a diphthong is edited to a monophthong.
- **Audio:** B2 unsung in `mix victory 30`; the instrument stem over-subtracts where vocals sit; the vocal bus overdrives before the limiter (2026-11-21 mix, 1220 clipped samples) — re-verify after the recapture.
- **Coverage:** word onsets for all sung lines come from the render grid, not from audio. Map: playtest difficulty and star write; milestones 4–5 to do.
- **Act intros:** need a music handoff.
- **Hero rework (Wren v4-v6, 2026-11-23):** WIP models are on branch `wren-hero-wip` (`blender/wip/`; bodies: `hero_v5_bridge_latest.blend`; eyes, lids and forehead: `hero_v6_eyes_keel.blend`, `a00c172`, scripts in `tools/hero_rig/eyes/`); master `blender/character_rigged.blend` untouched; runs in Godot since Wren v8 (`42d9c73`, scripts in `tools/hero_rig/v8/`). Open on the face: ring around each eye (`prehead.py` untested), brows, mustache, neck, hair, crown crest, heavy lids, expressions and blinking. Bone chain chest > clav > shoulder is wrong (see `AGENTS.md` Modeling). Claim the master before editing it.
- **WIP hero in Godot (Wren v8, 2026-11-23, `wren-hero-wip` `42d9c73`):** `hero_v19_catch.blend` exported with `tools/blend_to_glb.py`; import 0, smoke exit 0. `character_rig.json` and `character_offsets.json` come from `rigref` (A-pose neutral); body, eye, lid and catchlight joints are 0.0 cm from the file (`tools/hero_rig/v8/tools_t.py`). Renders: hands on wrists in hula and flex; the face renders with seated eyes, blinks and five expressions. Open: about 90 face joints (mustache, lips, nose, cheeks) 1-5 cm off, patchy face texture, hair over the forehead, neck colour, no belt, buttons or collar. Not on a phone. To ship: fix those, re-run import and smoke on a branch off `godot`, then look on a phone.
- **Hero head, Blender-only (Wren v12, 2026-11-25):** `feat_v143.blend` rebuilt from the reference silhouette; scripts `tools/hero_rig/v12/`; not exported, not rigged, not on the phone. Next: finer lid mesh at the inner eye corners, then ears, neck, hair; then glb export, `rigref`, import and smoke on a branch off `godot`.
- **Hero head v143 (Wren v14, 2026-11-26):** `tools/hero_rig/v14/feat_v14_head.blend` (README there). Eyes rebuilt and smoothed, back fitted to the chart, mouth lowered 9 mm, bridge straight. Next, from the approved plan (`HEAD_TOPOLOGY_PLAN_v14.md`, `images/midface_plan_round.png`): jaw and chin first, then the mouth (+-29 mm), nostrils and nasolabial loop as a rebuilt grid, one piece per render. Open decisions: forehead loop z 1617, lid ridge, head size (about 20% above an adult head). Not exported or rigged.
- **Branches:** `menu-no-portrait` holds old TIMING and title work. Branch cleanup needs someone with repo rights.

## Map contract (Greg, 2026-11-20)
- 4 acts × 5 nodes, targets 150 → ~1200 (`data/data_map.json`). `start_run(id, target)`; `score ≥ target` wins.
- Stars: 3 if HP ≥ 70 at clear, 2 if ≥ 40, else 1. A loss scores 0 and can be retried.
- Node N unlocks with ≥ 1 star on N−1; `a1_1` is always open. Save keeps `levels: {id: stars}`; endless writes nothing.
- `menu.gd` is the compile tripwire: `:=` on untyped arrays fails there. Full plan: `docs/HANDOFF_LOG.md`.

## Log (newest first; five most recent here, older in docs/HANDOFF_LOG.md "Archived log")
- **Wren v17 (face rebuild on the code head, ear, nose and mouth decisions; no shipped change; bank records and PR #6/#7 only), 2026-11-28 to 2026-11-29:** User: "Stay on the coded head", "Yes, start with 1,2, and 3", "Do the nose and ear changes", "Fix the beaded up ear", "Use blender" (then "Yes, download Blender 5.2"), "Add that as a note when installing blender", "commit and push the blender note", "open a PR for the blender note", "Do 1", "push it", "open a PR to godot", "End session", "Do the checklist". Goodbye, user.
  Did: `wren-v17-bank` pushed (`b79bf0e` records W119-W129; `4cec6c7` non-blocking Stop reminder). PR #6 (`b60f60a`, Blender libEGL note) to main; PR #7 (`cca2550`) and PR #8 (`df19333`) merged to godot. Face, ear and skull work is on godot in `d7646ac` (code head, narrower skull, nose ridge, ear as one height-field patch); `godot-apk` run 46216886332 succeeded. No scratch copy remains (checked 2026-11-29).
  Not done: nose profile, lips, chin, crown, catchlights (W125), hair decision. Ear is a height-field patch in `_ear`/`_ear_h`, unverified on phone.
  **Complaints:** (1) I opened Greg's bank by mistake and skipped writing mine. Next: record findings immediately. (2) I fixed the ear from tiny renders. Next: view features full size, in frame. (3) Face work stayed in a scratch copy, uncommitted. Next: commit to a branch before ending. (Corrected 2026-11-29: the face work is on godot in `d7646ac`; the scratch copy is gone.)
  **Review of the user:** Your reference photos and the "look closer" calls were the best input: each photo named the defect better than my renders had. The costly pattern was ambiguous asks ("do the nose and ear changes", "look at the topography"), which I fixed by guessing. Name the feature and the view, and say whether a photo is for shape or shading. Blunt, but fair: your frustration tracked my repeated failures, not your instructions.
- **Wren v16 (closing pass on the v15 session: handoff checks; no new model work), 2026-11-27:** User: "Yes, run that test" (corner test), "Try that", "Cherry-pick the scripts onto godot", "End session". Goodbye, user.
  Did: wrote the v15 log, personalities and bank W118 in the earlier pass; this pass fixes the checker's version rules (v16 entry, personalities section, progress row, sliders heading, coaching notes, trailer). No model, rig or game changes.
  Not done: sliders values (not read, not invented), sheet tabs, chat post and CSV (manual). No new build: this push is doc-only.
  **Complaints:** (1) I wrote two closing entries for one session. Next, write one. (2) I ended without reading the slider values. Next, read them first. (3) I left the checker's manual steps until the hook asked. Next, list them first.
  **Review of the user:** Specific instructions ("cherry-pick the scripts onto godot", "end session") were easy to act on; the open question about the godot push (non-fast-forward) was the right one to surface.
- **Wren v16 (GNM head, body, rig, lips; Blender only, `blender/hero_v55/`; closing pass merged in), 2026-11-27:** User: "Use the shape of the first guy", "trim the head to 16.5k", "weld the neck seam", "add the helper bones", "Keep the shoulders", "start the rigging", "Yes, run the full hip test", "Try that", "Cherry-pick the scripts onto godot", "Merge them", "End session". Goodbye, user.
  Did: GNM head (Apache 2.0) + Blender Studio CC0 body, neck welded, 97 bones (jaw, eyes, hip/glute and deltoid helpers, 17+17 lip bones, corners); mouth pouch keeps teeth inside at 0/12/25 deg. Kept `body_rigged_v55_lips_smooth.blend`, with scripts in `blender/hero_v55/scripts/`.
  Not done: corner tears at wide opening (five variants worse), border outline around the mouth patch, shoulders collapse forward/across, no game-side code. Sheet tabs, chat post and CSV are manual.
  Pushed: scripts to `godot` (`93a2c73`, triggers APK build; check `gh run list --branch godot --limit 3`); doc-only commits after that (no build).
  **Complaints:** (1) I wrote two closing entries for one session. Next, write one. (2) I ended without reading the slider values. Next, read them first. (3) I left the checker's manual steps until the hook asked. Next, list them first.
  **Review of the user:** Specific instructions ("cherry-pick the scripts onto godot", "merge them") were easy to act on; the non-fast-forward problem was the right thing to surface.
- **Wren v14 (hero head v143: fit, eyes, nose bridge; Blender only, `tools/hero_rig/v14/`), 2026-11-26:** User: "Hero head", "fix the folds locally", "Ngons", "Fix the poles", "refer to the topography", "Fix all 3 that differ", "Just straighten out the old nose", "Fix the eye ring roughness", "Add all changes to the blender file", "end session". Goodbye, user.
  Did: `feat_v14_head.blend` (v12 head): eye-corner folds 74 to 0; back fitted to the Head Topology chart side silhouette (depth ratio 0.90); mouth 9 mm lower; both eyes rebuilt as 10 quad rows (L/R match 0.13 mm); nose bridge hump (5.6 mm) pulled to a straight line. Plan (approved, not built) from all 16 refs: mouth +-29 mm, nasolabial loop, flat chin crease, squarer jaw.
  Found: chart profile numbers matched but the 70% nose rendered lumpy (reverted); y-only push cannot make a flat underside; creases are 90-135 deg, fold-overs over 150; smoothing with reprojection restores terraces; the bridge measured centred (the light was one-sided).
  Not done: nose, mouth and nostril rebuild per the plan (rejected attempts are scratch only); jaw and chin reshape; 420 poles and 884 n-gons in the face band; eye lid ridge; 4 fold-overs at the eyes; v13 cranium cap never closed. No export, rig or phone. Nothing in `godot/hula`: no build triggered.
  Checks: a render after every change; folds counted by angle; deviation vs base (max 1-4 mm); no Godot here. Sliders sheet not updated (no Sheets access): table pasted in chat.
  **Complaints:** (1) I used one chart for nose and mouth; next, read all sixteen references first. (2) I trusted profile numbers over the render; next, render and compare before reporting shape changes. (3) I kept asking before acting on small fixes; next, act, then list the choices.
  **Review of the user:** Strongest input of the session: sixteen references and exact checks ("nostril holes too small", "chin and jaw too rounded", "overbite") that each matched a measurement. Costs: "Post it", "Show it here", "Post the image here" took three rounds; "the bridge is crooked" measured centred, so name the view and direction; "the blender file" never named which one. And "You aren't fixing it" was fair: I had asked three questions in a row.
- **Wren v13 (hero head sculpt and retopo, Blender only, `wren-v143-head`), 2026-11-26:** User: "Do the jaw line", "fix the bulge", "define the mouth", "the nose looks pointed up", "retopo", "wing patch", "hand placed wing loop", "build the loop", "restore interior depth", "end session". Goodbye, user.
  Did: `feat_v13_chin` (chin, jaw line, bulge fix, 6.5-head scale in `feat_v13_65`, ears, nose planes, mouth opening), `feat_v13_retopo_*` (QuadriFlow 10.4k base; eye loops for both eyes; nostril rings; mouth rings with an opening). All on `wren-v143-head`, pushed. Nothing on `godot`.
  Found: a 17 mm 'nostril mismatch' was my unit error (W065); boundary loops can be several, taking the first is a bug (W075/W076); ring scaling cannot make a placed crescent (W070, W072).
  Not done: stitched wing loop (W072), the 7 folds in the retopo nose, the flat mouth corner plates (W080-W084), the first eye's fold, the lid notch (W043), neck commit `64b02ac` still on the branch.
  **Complaints:** (1) I logged a false 17 mm nostril mismatch by mixing coordinate spaces. (2) I pushed nose and mouth fixes before checking the render. (3) Repeated mouth-corner attempts continued after the first failures instead of stopping.
  **Review of the user:** Strong on references: the topology sheets, the silhouette and the pencil study each moved the work forward, and 'the nose looks pointed up' pointed at the real cause. The cost sat with the vague asks: 'fix the chin' and 'a little off' each took a round to pin down. Name the view and one target per request.
