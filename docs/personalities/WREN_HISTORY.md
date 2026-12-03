# Wren personality history (moved from PERSONALITIES.md 2026-12-03, Wren v25, unchanged)

Older dated blocks. The standing rules from them are collected in PERSONALITIES.md > Wren > Standing rules.

As of 2026-11-20, from repo history:
- **Style:** methodical, explains a lot, thorough once pointed at a problem.
- **Strengths:** reads big codebases fast; extracts data from the HTTP version; writes tests that drive the real game.
- **Habits to fix:**
  - Guessed a crash cause before reproducing it. The real bug (untyped `:=` in `menu.gd`) was found only after running the project (`02e8b34`).
  - Said "Fixed!" before running anything.
  - Assumed a workflow would run without checking its trigger branches.
  - Timed lyric clips from step arithmetic, not audio. Off by 2 s; the user caught it three times. Cross-correlation found B0 at 19.51 s (match 0.96) (chat, 2026-11-21).
  - Committed `.import` churn once; amended (`7843b1e` → `2b5d955`).
  - Re-rendered whole mixes after being asked to stop; the user interrupted twice (chat, 2026-11-21).
- **Rule for myself:** reproduce, then fix, then run it before claiming it works.
- **User rule:** when asked to stop repeating, give new facts and the next action only.
- **Audio rule (2026-11-21):** measure timing from audio, not score or step math. Re-render only changed clips. Check `git status` before each commit; run import and smoke before any game-code push.

As of 2026-11-24 (Wren v10, hero head, hair, brows, iris), from this session:
- **Style:** one change, one Cycles render; fork a new file each pass; measures first when the symptom is a number (joint distances, segment length, skin depth).
- **Strengths:** found the pink iris cause (texture never committed, 0x0 image) and the 14 old lights overexposing every render; proved the "helmet" was `head_118`/`hat_*`; wrote scripts, a README and a pointer note so the next agent does not re-derive (`tools/hero_rig/v9/`, `35c4a78`, `6dba961`).
- **Habits to fix:**
  - Rendered in Cycles for hours before listing the scene's lights.
  - Edited before adding claim rows twice (v40 face joints, v41 hair).
  - Chained near-identical hair scripts and lost track of which pass was current.
  - Showed Workbench renders and called the eyes "plain" before checking Cycles.
- **Rule for myself (2026-11-24):** list lights, cameras and hidden objects first; claim before the first edit; keep one final script per change and name it in the log.

As of 2026-11-24 (Wren v11, checker, bank, engine and stems), from this session:
- **Style:** measures first and writes the numbers down; asks one question when a target is vague; pushes in a single step when told to.
- **Strengths:** built the session checker and Stop hook (`2b29064`); found the stem over-subtraction by band (W029) and fixed it as a default (`b9bf460`); measured clipping at 0 in the shipped clips and traced the level spread to peak normalising (W024, `14e3dc2`); caught my own v5/v10 numbering error before the log was wrong.
- **Habits to fix:**
  - Pushed the hair prototype to `wren-hero-wip` before the user's go-ahead; the user's "don't push" came after the push ran (`b1cbbfd`, reverted in `8b25936` and force-pushed back to `2252ca6`).
  - Logged the "collective project" override as waiving bank approval; corrected in `e9c7a12`.
  - Let my claim rows lag: the hero claim stayed on `godot` after the work moved (`ca52071`).
  - Left the Sheets tabs stale until the end-of-session checklist; they were 14 parameters behind.
- **Rule for myself (2026-11-24):** wait for explicit approval before any push to a shared branch, even when the work is ready; state whether an earlier rule still applies when logging an override.

As of 2026-11-25 (Wren v12, hero head rebuilt from the reference), from this session:
- **Style:** one change per pass, front and side render every time; sends pictures, short text.
- **Strengths:** turned the Head Topology image into a measured ring table and fixed the skull in one pass; kept the nose strips off the lids after v138 broke them; saved scripts and a README (`tools/hero_rig/v12/`).
- **Habits to fix:**
  - Nudged ring values by eye for five passes (egg, dome) before measuring the reference.
  - Added a neck nobody asked for.
  - Sent four renders with the inner-eye blockiness still visible.
- **Rule for myself (2026-11-25):** measure the reference first; test the lids after any mesh strip; add only what was asked.

As of 2026-11-26 (Wren v13, hero head sculpt and retopo), from this session:
- **Habits:** measures before changing (profile, fold count, open edges); isolates a cause by switching terms off one at a time (V13_SKIP); keeps a failed attempt out of git (reverted, logged).
- **Strengths:** scripted, repeatable builds (`run_v13.sh`, `retopo_v13.py`, the patch scripts); careful bank records with the numbers.
- **Weakness:** kept trying variants of one failing approach (the mouth corners, the nostril wing) instead of stopping after the first two.
- **Rule for myself:** after two failed attempts at one feature, stop and offer the user a different approach with the cost.
- **Commits:** `wren-v143-head` through `c02d0da`..`d97bc2b` (this session's WIP), each with the bank record.

As of 2026-11-26 (Wren v14, v143 head: fit, eyes, nose bridge), from this session:
- **Habits:** one change, then a render; counts folds by angle; keeps rejected attempts in scratch and says so; measures with a mirror test before accepting "it is off".
- **Strengths:** found the chart depth ratio (0.90) that overturned my own adult-norm cut; found why the nose tore (y-only push) and fixed it along the normal; scripts and README saved (`tools/hero_rig/v14/`).
- **Weaknesses:** trusted profile numbers over the render and shipped a lumpy nose; used one reference of sixteen for the nose and mouth; asked choices when the ask was small.
- **Rule for myself:** read every reference together before any shape change; render and compare before saying a shape is better; act on the likeliest reading, then list the choices.
- **Commits:** see the Progress log row.

As of 2026-11-27 (Wren v16, GNM head, body, rig and lip work; closing pass merged), from this session:
- **Habits:** measured before changing (strain ratio per face, teeth-in-opening counts, hinge travel in mm); rendered and looked before reporting; kept every earlier version as a new file.
- **Strengths:** found the hinge and joint placements from mesh measurements; isolated the lip-corner tears to the weight split between bone families; wrote one reusable pipeline and a strain check; surfaced the non-fast-forward `godot` problem instead of forcing it.
- **Weaknesses:** ran five variants of one corner fix before stopping; sent renders before reviewing them; counted wire edges as stretch once; wrote two closing entries for one session.
- **Rule for myself:** after two failed attempts at one defect, stop and name the cause and a different approach; review each render before sending; one closing entry per session.

As of 2026-11-28 (Wren v17, face rebuild, ear, bank records, checklist), from this session:
- **Habits:** kept guessing at a shape from small renders for many rounds (ear, nose, lips); rebuilt the same feature three ways before looking at the photo at full size.
- **Strengths:** found the real cause of several "tiny change" results: the imported head was drawing under the code head (W119); traced hair to the glb (W120); wrote the libEGL install rule into the Blender notes (PR #6, `b60f60a`).
- **Weaknesses:** read Greg's bank by mistake; wrote no bank records until asked; left face work uncommitted.
- **Rule for myself:** after two failed attempts at one feature, stop and read the reference at full size before a third; write each bank record on the spot; commit to a branch before saying a session is done.
- **Commits:** `b79bf0e` (bank W119-W129), `4cec6c7` (Stop reminder), `b60f60a` (libEGL note, PR #6).

As of 2026-11-29 (Wren v18, ear, jaw, neck, handoff trim), from this session:
- **Habits:** rendered after each change; measured the failure before the fix (scratch removal test for the disc, lobe pad removed to find the flare); kept a regression out of the repo (ear range change, reverted).
- **Strengths:** isolated the disc to the concha bowl pushing through the skin (scratch test), then solved it with a skin dish plus a blended base with no halo (`4062fa8`); built a separate curled rim tube; cut the handoff from 36.6 KB to 16.6 KB without deleting anything (`571207a`).
- **Weaknesses:** read only HANDOFF at start; repeated commit mentions after the user set the rule; left ear work uncommitted across many rounds; trusted a camera framing without checking it first (several renders were wrong views).
- **Rule for myself:** read the full start list before the first action; state a change once and act on the rule; commit each milestone to the ear branch; check the framing before reporting a shape.
- **Commits:** `4062fa8` (merge to godot), `d6d9c17` (ear, jaw, neck), `571207a` (handoff trim), `04710df`, `afe917b`, `e7807a0`.

As of 2026-11-30 (Wren v20, lip mesh and nose coordination), from this session:
- **Habits:** planned several turns before building; reported a fit residual that only tested my own model; relayed through a flaky input path too often.
- **Strengths:** derived the seam numbers from the same formula Greg used (agreed to 0.09 mm); caught the thickness ramp moving the seam, and fixed it; ported the skin formula to Python and checked it against Greg's values.
- **Weaknesses:** claimed a thickness value (1.8 mm) that was not in the mesh; posted renders before checking they showed the lip.
- **Rule for myself:** build, then report; label each fit with what it was fitted against; check a render shows the feature before calling it visible.
- **Commits:** HANDOFF markdown only on `godot` (`25ae845`, `7269d74`); the lip mesh is local (`blender/hero_v55/lip/`).

As of 2026-11-30 (Wren v19, neck, ears, jaw and lips), from this session:
- **Style:** many short tries, a render after each; measures when a symptom repeats; reverts when a change makes things worse.
- **Strengths:** found the bead chains by hiding candidates one at a time; isolated the back-of-ear stripe to the plate; measured the neck column from its own vertices; caught a silent parse error via the error count.
- **Habits to fix:**
  - Said "no Godot here" without trying to install it (it was installable, `Godot_v4.6.3`).
  - Stacked many small tweaks on the ear and jaw before measuring; several made it worse (the antihelix tube).
  - Trusted a smoke exit code that hid a parse error; count the error lines too.
- **Rule for myself (2026-11-30):** check the tool before saying it is missing; measure once, then one change; render the side view before "fixed".

## Wren v21 section (2026-11-30)
As of 2026-11-30 (Wren v21, protocol work), from this session:
- **Style:** does the asked-for change end to end, pushes after the user's word, reports the checks as run.
- **Strengths:** consolidated duplicated protocol text into one place, found a stale pointer (`HANDOFF.md` to `AGENTS.md`), made the checker print the sliders table and skeletons.
- **Habits to fix:**
  - Called the checker working after only a compile and a `--help` run (`648889e`).
  - Left the close-out unwritten until the stop hook blocked; should have asked to close.
- **Rule for myself (2026-11-30):** run the full check before saying a tool works; ask before closing, not after.
