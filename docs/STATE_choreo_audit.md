# Choreography audit, Jeff + Patrick song (boss level)
User 2026-12-22: "Do a full audit and do any fixes of the choreography and dances. I'm just going to let you cook and make any changes you feel like doing" / "Of the [Jeff] and patrick song" (typed "need"). Pillar level is out of scope.
Tools: `tools/boss_choreo_log.py OUT.json` (25 s) then `tools/boss_choreo_audit.py OUT.json`.
Confirmed (before): beat .42 s, rows sit on beats; only dance/sing/duo_groove lock to it. duo_pop lands at 4 different beat phases, duo_line half a beat off, floss/twerk/disco/thrust/grapevine at hand-typed times. 10-26 m/s hand whip at nearly every clip start (.12 s blend) + .04-.2 s slivers of duo_groove between moves. Patrick idles 15.9 s (all of verse 1), run_man 18.2 s. Jeff hat_tip twice in verse 1.
Plan (user 2026-12-22: "Ignore the pillar dances right now" = do not use or touch pillar_* clips): inertial blending; beat-locked starts; fill the dead spots. KEEP: duo_shit identical in every chorus (user), daydream feet planted, gag timings on their words, Patrick never in front of Jeff.
Done 2026-12-22 in boss.gd: _blend_* momentum blending, STEPS/_step beat scheduler, BEAT_LOOPS for travelling steps, timeline by beat numbers. Log re-check: pops/lines/flosses now on the beat, whips down.
User 2026-12-22: "His twerk needs some work and if you can improve his butt jiggle awesome" -> new authored twerk (tools/boss_jeff/v2/twerk.py via fluid.py), runtime jiggle springs on glute.L/R (and Patrick's butt.L/R), impulse on every spank.
Twerk done: beats 80-84, own-cheek slap on 84 (_self_slap). Jiggle done: _jiggle / JIGGLE_J / JIGGLE_P in boss.gd, kicked by _slap_fx. Contacts re-measured against the old log: within 1 cm except duo_punch #2 (hands 1.4 m away, no touch).
Shorts: user liked the version with the straight hem (2026-12-22), but it left bare skin at the crotch. Hem is straight again on the cheeks, crotch stays covered (sh_h in atlas.py AND h1 in tex.py must match). A big-screen close-up of his bottom was tried and removed: do not bring it back.
Left as is: a few clip starts at 9-17 m/s (vogue, blow_kiss, duo_hipbump P, disco P) and feet 4-5 cm under the floor in throw, duo_console, duo_punch, spin_drop.
Next: user's push go-ahead.
User 2026-12-22: "His hands are clipping through his leg" -> twerk.py PALM/BACK/... constants place the palm flat over the knee (wrist was aimed at the joint itself). User asked again for the open crotch: declined, stays covered.
User 2026-12-22: "What is he supposed to be smacking? It looks like his hip" -> palm (not wrist) aimed at the right cheek (twerk.py SN/SF/SO/SD).
User 2026-12-22: "several points where they are too close and their arms bump into each other awkwardly" -> _personal_space in boss.gd: outside real touches no arm crosses the plane halfway between them. tools/boss_arm_bumps.py: 3.8 s of clipping -> 0.3 s (stray frames). Real touches unchanged (<1.5 cm).
Only the twerk is a new move; the other clips are the old ones, eased and retimed.
User 2026-12-22: "Rebuild those three first, then push" = rebuild vogue (Jeff), duo_hipbump (both), disco_point (Patrick) from scratch like the twerk, then push to godot (go-ahead given for everything unpushed).
User 2026-12-22, on the three rebuilds: "They should look like professional dancers. If you need to do research, use a sonnet subagent".
DONE: tools/boss_duet/moves.py has the three moves (weight first, hits a touch early, overshoot, breathing holds); research in docs/research/pro_dance.md. Jeff's finger joints and weights fixed for every clip (hands.py). Start whips of all three gone; bumps at .60 1.02 1.44 s, hips 0-1 cm apart; vogue accent .69.
Still quick to start (not rebuilt): run_man, grapevine_l, blow_kiss, duo_pat_pj, thrust. Next: whatever the user asks.
ACTIVE (user, 2026-12-22): "Yes, rebuild those the same way, then push" = run_man, grapevine_l/r, blow_kiss, thrust, duo_pat_pj in tools/boss_duet/moves.py; this message is the push go-ahead once checked.
User 2026-12-22: "No keep the sexual gaga" -> thrust and duo_pat_pj keep their ORIGINAL clips and cues, untouched; do not replace them. Rebuilt: run_man, grapevine_l/r, blow_kiss only.
User 2026-12-22: "A lot of the reworks you did don't have movement sync between Jeff and Patrick" -> measure sync per shared clip (lag between J and P) and across the show, fix, then finish run_man/grapevine/blow_kiss, check, push.
Sync, measured 2026-12-22 (NOT fixed yet, user asked to be shown a clip before any push):
- floss (choruses 1 and 2) and disco_point (chorus 2): J and P about .81-.86 s (2 beats) apart; J starts the loop at 0 through _shot, P is locked to the song by _play. Lock both the same way.
- arms J vs P (1 = same): duo_groove .70 -> .40, duo_pop .96 -> .77, duo_line .80 -> .66 since the smoothing (fluid.py desnap runs on Jeff only).
- intro: J vogue / blow_kiss while P does whip / floss.
- turns in duo_spank_pj (J 87 deg) and duo_shit (J 135, P 63 deg) are the same in the original clips; they read as spins.
- user: "the grope is way off now": cause not checked; told the user it will not be re-aimed, offered to leave it or swap the gag.
- boss.gd blow_kiss timing is back at .92 / -0.65 to match the clip in the game; set .80 / -0.80 when the rebuilt clip (release at .80 s) goes in.
- 2026-12-22 user: "Move on to the hero model. Add a massive amount more of detail without changing performance a ton" -> dance sync/rebuild work is PARKED here; see docs/STATE_hero_detail.md.
