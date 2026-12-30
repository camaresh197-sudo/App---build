# STATE el_charro 3D model (img2model)

## Result (2026-12-30, v4 = 6-view head + 6-view body + hand/hip texture fix)
- Model: `preview/el_charro_model/el_charro.glb` (17.06 MB, 1 mesh / 134,583 tris, 2 PBR materials `photo_skin` body + `photo_skin.001` head, each 2048 albedo+rough+normal), `.blend` (18.6 MB), renders front/three_quarter/side/side_l/back @960, zip `el_charro_model.zip` (37.9 MB).
- Links (catbox, glb hash verified 494385C7197D9FFA26E7F49BAA9ACE1B): glb https://files.catbox.moe/88z2bx.glb, zip https://files.catbox.moe/sn1bbg.zip, 4-view sheet https://files.catbox.moe/3hysdl.png
- Body compare (silhouette vs sheet, body only): front 0.895, side 0.854, back 0.804, colour err 15.8/255.
- Head compare (6 views incl. 3/4s): front IoU 0.922, side 0.815, back 0.861, aspect +1.2%, colour err 25.5/255.

## Pipeline (all temp in %TEMP%\opencode\el_charro)
- Engine = `origin/godot` e301d028 `tools/img2model`, extracted to `%TEMP%\opencode\i2m_engine`.
- Body shape: 6 panels of sheet 02 (front, side_l, back, three_quarter_l + mirrors side_r, three_quarter_r) -> `body_turnaround6_rgba.png` -> hunyuan2mv remote (L40S 65s, 4 views) -> `body_run2/model/el_charro_body6.glb` (80k tris) + `body_run2/recon/mesh_unwrapped.npz`.
- Head shape: 6 panels of head sheet2 (hfront, hq_l, hside_l, hback, hq_r + mirror side_r) -> `head_turnaround6_rgba.png` -> hunyuan2mv (`head_run2/model/el_charro_head6.glb`, 54k verts, 66.6s). No mirror hack needed: native 4-view head has a symmetric hat with no flap/ragged brim.
- Body texture v4: `rebake_blend2.py` on `mesh_unwrapped.npz` with composite `body_turnaround6p_rgba.png` (side panel hand painted out, back-panel callout line/dot painted out) + soft 3D alpha (|x| 0.11..0.15, z 0.32..0.505) switching hand texels to a no-side sampler (3/4 views) -> `body_rebake_v4/{albedo,rough,bump}.png`. Normal maps made from bump.png (Sobel, 3.0) per part.
- Kitbash: `kitbash_charro.py BODY HEAD OUT.glb 0.33 0.67 0.772 0.0` (env BODY_TEX/BODY_NRM/HEAD_TEX/HEAD_NRM); build `i2m.py build spec_v4.json --out final_v4 --res 960 --samples 32 --views front,three_quarter,side,side_l,back`.

## Traps
- Re-imported engine GLB renders speckled (albedo x vertex-colour Mix) - rebuild materials before judging.
- bmesh mesh edits invalidate custom split normals -> clear + shade smooth, else render speckle.
- Reference panels have dark line-art outlines: with side views removed the flank shows a dark stripe (3/4/back silhouettes). Keep side views for flanks; only blend hands to 3/4.
- Rebake variants tried/left in temp: body_rebake_a (no sides: stripe), _b/_z/_s/_a2 (bad/mixed), _p (same as v4 before back-panel cleanup), _v4 (final).

## Rig (2026-12-30, quickrig v3)
- Outputs in `preview/el_charro_model/rig/`: `el_charro_rigged.glb` (18.85 MB, 1 mesh 2 prims, 1 skin, 56 joints, <=4 influences, 6 textures intact), `el_charro_rigged.blend`, `el_charro_preview.png` (rest / arms_bent / knees_twist), `el_charro_report.json`, `el_charro_landmarks.json` (resolved; includes cx/cy meta=0), input `el_charro_landmarks_src.json`.
- Run: `python "$env:TEMP\opencode\blender_locked.py" --background --factory-startup --python tools\quickrig\quickrig.py -- preview\el_charro_model\el_charro.glb preview\el_charro_model\rig --landmarks "$env:TEMP\opencode\el_charro\landmarks_charro.json" --name el_charro` (copy of landmarks saved as `_src.json` in rig dir).
- Landmarks (world, x=0 axis, forward -Y): hips z .515, neck .752, head .778..1.0; shoulders (±.120,.044,.655), elbows (±.184,.019,.552), wrists (±.235,-.001,.470), hand_end (±.273,-.016,.409); hips (±.060,.005,.475), knees (±.058,.012,.275), ankles (±.068,.035,.065), toe (±.094,-.062,.022). Silhouette auto-detect is wrong on this mesh (cx median +.021, crotch blocked by baggy pants, hands/knees off).
- Weights: direct bone heat failed (88k-vert scan split into 3,623 open shells) -> voxel-remesh proxy (0.006, 34.6k verts) heat -> transfer -> locality cleanup. Report: heat_ok=1, fallback=0, filled=0, unweighted=0, 36 bones weighted; pose stretch p99 1.193 (arms_bent) / 1.308 (knees_twist), max 5.22 / 7.49, over2x 0.06% / 0.17%. Preview looks clean (arms raise/bend, knees bend, head turns, hat/spurs follow).
- Static GLB check ok=True (skins=1 joints=56 prims=2 missing_joint_attrs=0 joints_1=0). No Godot import run yet.

## Findings
- S194 (v1 3-view body), S195 (v2 head+body, cloned hat), S196 (v4: native 6-view head + rebaked body texture, both annotations fixed), S197 (quickrig v3 scan-mesh heat proxy + landmark frame overrides + El Charro rig).
