#!/usr/bin/env python3
"""Build the Trashy Mama side B (Cry for Ice Cream) QA video, sound mix, stills and contact sheet.

Input: the folder written by
    godot --path godot/hula --rendering-method gl_compatibility -- <QA_DIR> 0 fight mamass
  -> <QA_DIR>/a%05d.jpg (30 fps frames) + <QA_DIR>/audio_events.json
Output (--out): mama_side_b.mp4 (frames + replayed sound mix), mix.wav,
  stills/*.jpg (cry / rush with cone / hand over / yell / knockback for each in-range scene) and mama_side_b_sheet.jpg.

The sound mix replays every sfx the level actually fired (build_autori_qa.build_mix),
so what you hear matches the in-game run.
"""
import argparse
import bisect
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_autori_qa as B
from PIL import Image

SR = B.SR


def nearest_frame(clocks, t):
    return min(len(clocks) - 1, max(0, bisect.bisect_left(clocks, t)))


def grab_stills(qa, clocks, events, out):
    """Per in-range scene: the tears, the rush with the cone, the hand-over, the yell, the knockback.
    Plus one still for the out-of-range scene where she just cries and nobody comes."""
    stills = os.path.join(out, "stills")
    os.makedirs(stills, exist_ok=True)
    for f in os.listdir(stills):
        if f.lower().endswith(".jpg"):
            os.remove(os.path.join(stills, f))
    clicks = [float(e[0]) for e in events if e[1] == "click"]
    yells = [float(e[0]) for e in events if e[1] == "mama_yell"]
    cries = [float(e[0]) for e in events if e[1] == "mama_cry"]
    # out-of-range cry: a mama_cry with no click/yell around it
    lonely = [c for c in cries if not any(abs(c - y) < 0.9 or abs(c - k) < 0.35 for y in yells for k in clicks)]
    made = []
    labels = ["cries for ice cream", "runs over with the cone", "holds out the cone", "she yells - knocked back", "sent flying"]
    # voice: SoulX-Singer mama_cry*.ogg (sobbing demand for ice cream), mama_yell*.ogg ("Wrong flavor, bitch!")
    # she yells as soon as Jake reaches her and holds the cone out: the cry/run gap is short, the pose only ~0.1 s
    for i in range(len(yells)):
        yt = yells[i]
        ct = max([c for c in clicks if c <= yt], default=yt - 0.6)
        picks = [
            (ct + 0.02, labels[0]),
            (ct + (yt - ct) * 0.5, labels[1]),
            (yt - 0.05, labels[2]),
            (yt + 0.05, labels[3]),
            (yt + 0.55, labels[4]),
        ]
        for k, (t, label) in enumerate(picks):
            fi = nearest_frame(clocks, t)
            src = os.path.join(qa, "a%05d.jpg" % fi)
            if not os.path.isfile(src):
                continue
            dst = os.path.join(stills, "%02d_scene%d_%s.jpg" % (len(made) + 1, i + 1, label.replace(" ", "_")))
            Image.open(src).convert("RGB").save(dst, quality=92)
            made.append((dst, "SCENE %d  %s" % (i + 1, label.upper())))
    if lonely:
        fi = nearest_frame(clocks, lonely[0] + 0.10)
        src = os.path.join(qa, "a%05d.jpg" % fi)
        if os.path.isfile(src):
            dst = os.path.join(stills, "%02d_out_of_range_cry.jpg" % (len(made) + 1))
            Image.open(src).convert("RGB").save(dst, quality=92)
            made.append((dst, "OUT OF RANGE  CRIES ALONE"))
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default=r"E:\autori_work\qa_mamass_cry")
    ap.add_argument("--out", default=r"E:\autori_work")
    ap.add_argument("--name", default="mama_side_b")
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = json.load(open(os.path.join(a.qa, "audio_events.json")))
    fps = d["fps"]; frames = d["frames"]; clocks = d["clocks"]; events = d["events"]
    for i in range(1, len(clocks)):
        if clocks[i] <= clocks[i - 1]:
            raise SystemExit("clocks reset at frame %d - re-run the capture" % i)
    vt = frames / fps
    tail = 1.2
    mix_wav = os.path.join(a.out, "mix.wav")
    placed, missing, peak = B.build_mix(events, clocks, fps, vt + tail, mix_wav)
    last_end = 0.0
    for p in placed:
        last_end = max(last_end, p["t"] + len(p["x"]) / SR)
    print("QA frames %d (%.2fs) events %d placed %d missing %s peak %.2f audio_end %.2fs" % (frames, vt, len(events), len(placed), sorted(missing), peak, last_end))
    if not a.no_video:
        mp4 = os.path.join(a.out, a.name + ".mp4")
        pad = max(0.0, last_end - vt + 0.15)
        vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
        if pad > 0.0:
            vf += ",tpad=stop_mode=clone:stop_duration=%.3f" % pad
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps),
               "-i", os.path.join(a.qa, "a%05d.jpg"), "-i", mix_wav,
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-vf", vf, "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4]
        subprocess.run(cmd, check=True)
        print("wrote", mp4, "%.2f MB" % (os.path.getsize(mp4) / 1e6))
    made = grab_stills(a.qa, clocks, events, a.out)
    sheet = os.path.join(a.out, a.name + "_sheet.jpg")
    B.make_sheet(made, sheet, cols=4)
    print("stills", len(made), "->", os.path.join(a.out, "stills"))
    print("sheet ->", sheet)


if __name__ == "__main__":
    main()
