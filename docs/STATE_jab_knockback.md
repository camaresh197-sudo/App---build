# STATE jab knockback / jab deaths

Task (user 12-31): "Jabs shouldn't be able to finish except at really high damage. I'm seeing too many jab deaths."
Follow-up (user): "Look at knockback in smash. Use agents to investigate."
Scope clarified (user): "As in... All attacks that aren't smash attacks. Saw quite a few up a kills too."
=> ALL non-smash attacks (jabs, tilts, dashatk, all aerials incl. uair, specials, projectiles) only KO at really high
damage; smash attacks remain the normal KO moves. User allowed another agent.

## Confirmed so far
- Worktree `E:\wt_autori_push`, branch `greg-autori-smash`; HEAD `f34cf19e` (freshtoast2 moveset + glide).
- `fighter.gd` `hurt()` ~line 713-751: kb = base + growth * 0.01 * ((pct*0.1 + pct*d*0.05) *
  (200/(weight+100)) * 1.4 + 18); push = dir_vec * kb * 0.238 * (1 + 0.3*clamp((kb-90)/60)); tumble if kb > 78.
- `level.gd` BLAST = Rect2(-19.56, -13.68, 39.12, 38.83) (side lines at +-19.56; stage is +-8.6).
- Common jab3 values (~weight-100 victims): hero 6 dmg bkb 34 kbg 62 ang 38; jake 8/44/62/40;
  patrick 9.12/46.64/65.72/40; mama 7.68/44/60.76/40; freshtoast2 6.5/42/60/38; jeff jab3/4 are tiny
  (2.13 dmg bkb 7 kbg 9). jake/mama/patrick jab3 hit kb>78 already near 60-80% and travel >=11 m from the ledge
  by ~150% (python estimate; in-engine test still needed).
- No edits yet for this task.

## Agents
- Smash knockback research (general) launched: session ses_d34cd32fbffeZdB6JIxP59SU1z
- Repo jab/knockback audit (explore) launched: session ses_d34cd32f6ffeUUKyEubifn5885
- Non-smash attack KO audit incl. uair/up-B/down-B/side-B/projectiles (general) launched:
  session ses_d34cc1892ffe5Gc3O9MSDQwGnR

## Agent reports
### Repo jab audit (explore, done)
- KB pipeline: fighter.gd hurt() 713-751; kb = base + growth*0.01*((pct*0.1 + pct*d*0.05)*(200/(w+100))*1.4 + 18)/tough;
  push = dir*kb*0.238*(1+0.3*clamp((kb-90)/60)); decay 27/s; tumble kb>78; DI_MAX 0.26 rad only when not `string`
  (jab3 is NOT string -> DI applies). we know `_dies()` in level.gd 442-448 (integrates stun+8 frames, cap 100).
- KO bands (no DI, victim on ground): from ledge x=8.5 needs kb ~106-108; mid-stage needs kb ~129.
- Current jab3 (dmg / bkb / kbg / ang): hero+autori(hero files) 6.0/34/62/38; jake 8.0/44/62/40;
  patrick 9.12/46.64/65.72/40; mama+cannon 7.68/44/60.76/40; freshtoast2 6.5/42/60/38; jeff jab3/4 2.13/7/9/65
  (rapid flurry + shove[5,13], harmless); autori cjab 2.6/12/18/60 harmless.
- autori uses attacks/hero/jab*.tres (attacks/autori/jab*.tres unused); cannon uses attacks/mama/jab*.tres.
- Measured KO% at ledge x=8.5 vs hero/jake/ft2: hero 177/192/151, jake 110/120/93, patrick 82/89/69,
  mama 118/128/100, freshtoast2 158/171/135. Mid-stage hero: hero 248, jake 164, patrick 126, mama 174, ft2 231.
- QA constraints: qa.gd 247-258 needs jab1/2 min_stun=16 and jab total dmg >= 12.0 hero / 11.0 jake (keep damage);
  qa.gd 459 needs push>=2 at 30% (ok); qa.gd 1208 needs jab1 string true / jab3 false. No existing jab KO QA.
- Proposed (file -> new bkb/kbg) landing ~228-233% ledge (hero victim) / ~247-253 jake / ~194-199 ft2, mid ~317-329:
  hero jab3 34/50; jake 40/36 (or 44/34); patrick 42/30 (or 44/29.7); mama 40/37 (or 44/35); freshtoast2 40/45 (42/44).

### Smash knockback research (general, done)
- Formula in game matches Melee kb formula (SmashWiki): KB = (((p/10 + p*d/20)*(200/(w+100))*1.4)+18)*s + b), p after hit.
- Melee launch = KB*0.03 u/frame, decay 0.051 u/frame; game uses push = kb*0.238 m/s, decay 27 m/s^2 (same ~Melee scale).
- Melee Battlefield side 224 u, ledge ~156 u from blast (game BLAST +-19.56 m / stage 8.6 m = same ratio 156/224).
- Melee jabs: Fox/Falco rapid 1% no finisher; Marth/Roy strongest 6% 30/60 need ~340% ledge / ~430% centre vs Mario.
- Ultimate standard jab3 finishers: dmg 3-7, bkb 50-75 (median 60), growth 70-125 (median 80); KO ~170-300%* from centre FD
  (e.g. Bowser 7% 50/100 -> 170%, Ike 7% 60/100 -> 170%, Mario 4% 60/80 -> 307%); strong rapid finishers ~147-190% centre,
  ~100-150% ledge. Weak tilts also only KO high; smash attacks 15-25% dmg KO ~70-100% near ledge.
- Implication: our jab3 base 34-47 & growth 60-66 with 6-9% dmg is too hot for Melee-like (should be ~250-350% ledge /
  320-430% centre, or at least 220%+ ledge); also check all non-smash: tilts/aerials/specials/uair.

## Done (12-31, uncommitted in E:\wt_autori_push)
- Split all attacks into KO tiers by role (script `%TEMP%\opencode\retune_ko.py --apply`), solving `knockback_growth` (and
  `base_knockback` for throws) so the average weight-100 grounded victim (no DI) dies at: SMASH centre 125% (ledge ~84-154%),
  T1 strong 185% (ledge ~123-185), T2 medium 255% (ledge ~150-411), T3 weak 350% (ledge ~245-718).
  Hero victim (weight 96): smash 121-122 centre / 82-151 ledge; floors in qa_ko.gd are smash 115/75, T1 170/110, T2 240/140, T3 330/230.
- 222 tiered `.tres`: changed only knockback_growth (212 files) + base_knockback on 39 throw files; 13 new projectile `.tres`
  (shared/proj_default, jeff/kiss, jeff_turd, diva_flash, rainbow_beam, jeff_confetti, patrick/tshirt, pat_turd, pat_turd_full,
  pat_geyser, mama/swaddle, warp_pop, freshtoast2/toast_crumb) wired from level.gd `_proj_atk`.
- `qa_ko.gd` nonsmash now tests smashes + nonsmashes (TIERS table per attacker folder; raw-name set includes throw*/airthrow* and
  projectiles; throws treat victim weight 100 and spike adjustment applies because `_dies_from` leaves ground=true).
- Model traps found: throw kb uses 200/(100+100)=1 (not the 2.0 weight factor), and qa.gd reads j.push before any `_move()` decay
  tick; down throw (ground/air) is the slam: push = (push.x + 1.5, -21), QA checks its |x|.
- `qa.gd` tech check "forward air throw off the edge" band widened 70..170 -> 70..200 (now 180% after T2 retune).
- Engine QA (Godot 4.6.3 headless, `--headless --path godot/hula -- <out> 0 fight <mode>`):
  nonsmash: 222 moves, 0 below tier (8/8 PASS); play: 133 PASS / 0 FAIL; tech: 140 PASS / 0 FAIL.
- Findings entry added: docs/FINDINGS.md S247.

## Next
- Commit the fight retune (attacks/*.tres, level.gd, qa.gd, qa_ko.gd, views/docs) when the user asks; push only with go-ahead.
- Optional: run remaining fight QA modes (autori, mamass, jeffb, party, kopct) if the user wants a full sweep.
- Note: `git status` also shows unrelated modified `.import` files, art skins and `docs/CODEMAP_PY.md` in this worktree — not touched by this task.
