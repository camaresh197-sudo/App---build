#!/usr/bin/env python3
"""Build the AUTORI SMASH fight-audio QA video, audio mix, stills and contact sheet.

Input: the folder written by
    godot --path godot/hula --rendering-method gl_compatibility -- <QA_DIR> 0 fight autori
  -> <QA_DIR>/a%05d.jpg (30 fps frames) + <QA_DIR>/audio_events.json
Output (--out): autori_smash_qa.mp4 (frames + replayed sound mix), mix.wav,
  stills/*.jpg (one key frame per scene) and autori_qa_sheet.jpg.

The sound mix replays every sfx the level actually fired (the logged
[clock, name, vol, take, pitch] events) with the same take, volume, pitch and
voice-line interruption, so what you hear matches the in-game run.
"""
import argparse
import bisect
import json
import math
import os
import subprocess

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
AUDIO = os.path.join(REPO, "godot", "hula", "audio")
FIGHT = os.path.join(AUDIO, "fight")
SR = 44100

EXTRAS = {
    "slap": ["sfx_slap.ogg"], "fart": ["sfx_fart.ogg"], "plop": ["sfx_plop.ogg"],
    "cannon": ["sfx_cannon.ogg"], "baby_die": ["sfx_baby_die.ogg"], "bonk": ["sfx_bonk.ogg"],
    "moan": ["sfx_moan.ogg"],
    "jeff_slap": ["pillar/vox_jeff_rude.ogg", "pillar/vox_jeff_taunt_3.ogg"],
    "jeff_shit": ["pillar/vox_jeff_shit_call.ogg"],
    "jeff_taunt": ["pillar/vox_jeff_taunt_4.ogg", "pillar/vox_jeff_taunt_6.ogg", "pillar/vox_jeff_taunt_8.ogg"],
    "jeff_smash": ["vox/D6.ogg", "vox/E3.ogg"],
}


def takes_for(name):
    if name in EXTRAS:
        return [os.path.join(AUDIO, p) for p in EXTRAS[name] if os.path.isfile(os.path.join(AUDIO, p))]
    out = []
    for suf in ("", "_2", "_3"):
        p = os.path.join(FIGHT, name + suf + ".ogg")
        if os.path.isfile(p):
            out.append(p)
    return out


def voice_prefix(name):
    for p in ("jeff_", "pat_", "autori_v_"):
        if name.startswith(p):
            return p
    return ""


def event_video_time(clock, clocks, fps):
    """Map an L.clock stamp to video time: the capture skips the seat/reset ticks,
    so video time is the frame index interpolation over the recorded clocks."""
    if clock < clocks[0] - 1e-6:
        return None      # before the first captured frame (countdown / GO)
    if clock >= clocks[-1]:
        return (len(clocks) - 1) / fps + (clock - clocks[-1])
    return float(np.interp(clock, clocks, np.arange(len(clocks)) / fps))


def build_mix(events, clocks, fps, dur, out_wav):
    placed = []
    missing = set()
    for ev in events:
        clock, name, vol, take, pitch = (list(ev) + [0, 1.0])[:5]
        ts = takes_for(name)
        if not ts:
            missing.add(name)
            continue
        t = event_video_time(float(clock), clocks, fps)
        if t is None:
            continue
        path = ts[int(take) % len(ts)]
        x, sr = sf.read(path, dtype="float32", always_2d=False)
        if x.ndim > 1:
            x = x.mean(axis=1)
        if sr != SR:
            n = int(round(len(x) * SR / sr))
            x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
        pitch = float(pitch or 1.0)
        if abs(pitch - 1.0) > 0.002:
            n = max(1, int(round(len(x) / pitch)))
            x = np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
        x = x * float(vol)
        pref = voice_prefix(name)
        if pref:      # a new voice line stops the previous one from that fighter
            for p in placed:
                if p["pref"] == pref and p["t"] + len(p["x"]) / SR > t:
                    cut = max(0, int(round((t - p["t"]) * SR)))
                    p["x"] = p["x"][:cut]
        placed.append({"t": t, "x": x, "pref": pref, "name": name})
    mix = np.zeros(int(dur * SR) + 1, dtype=np.float32)
    for p in placed:
        if len(p["x"]) == 0:
            continue
        i = max(0, int(round(p["t"] * SR)))
        j = min(len(mix), i + len(p["x"]))
        if j > i:
            mix[i:j] += p["x"][: j - i]
    peak = float(np.max(np.abs(mix))) if len(mix) else 0.0
    if peak > 0.97:
        mix *= 0.97 / peak
    nf = int(0.25 * SR)
    if len(mix) > nf:
        mix[-nf:] *= np.linspace(1.0, 0.0, nf, dtype=np.float32)
    sf.write(out_wav, mix, SR, subtype="PCM_16")
    return placed, missing, peak


# when (seconds after the event) to grab the still for each event name
STILL_DELAY = {
    "autori_v_taunt": 0.55, "autori_flash": 0.10, "autori_kiss": 0.12, "autori_cannon": 0.16,
    "autori_turd": 0.16, "autori_hip": 0.10, "autori_kick": 0.08, "autori_stomp": 0.10,
    "autori_slap": 0.08, "autori_v_aguas": 0.30, "autori_v_ay": 0.12, "autori_v_ko": 0.20,
    "autori_lose": 0.70, "autori_win": 0.70,
}
STILL_LABEL = {
    "autori_v_taunt": "TAUNT", "autori_flash": "NEUTRAL X: SPOTLIGHT FLASH",
    "autori_kiss": "SIDE X: HEART KISS", "autori_cannon": "UP X: CONFETTI CANNON",
    "autori_turd": "DOWN X: TURD DROP", "autori_hip": "FSMASH: HIP BUMP",
    "autori_kick": "USMASH: HIGH KICK", "autori_stomp": "DSMASH: STILETTO STOMP",
    "autori_slap": "DASH: RUNWAY SLAP", "autori_v_aguas": "POWER UP",
    "autori_v_ay": "HURT VOICE", "autori_v_ko": "KO VOICE",
    "autori_lose": "LOSE STING", "autori_win": "WIN STING",
}


def grab_stills(qa, clocks, events, out):
    stills = os.path.join(out, "stills")
    os.makedirs(stills, exist_ok=True)
    for f in os.listdir(stills):
        if f.lower().endswith(".jpg"):
            os.remove(os.path.join(stills, f))
    picks = []
    counts = {}
    for ev in events:
        name = ev[1]
        if name not in STILL_DELAY:
            continue
        if name == "autori_win" and counts.get(name, 0) >= 1:
            continue        # one win still is enough (the versus repeat is the same shot)
        counts[name] = counts.get(name, 0) + 1
        want = float(ev[0]) + STILL_DELAY[name]
        fi = min(len(clocks) - 1, bisect.bisect_left(clocks, want))
        picks.append((fi, name, counts[name]))
    made = []
    for k, (fi, name, cn) in enumerate(picks):
        src = os.path.join(qa, "a%05d.jpg" % fi)
        if not os.path.isfile(src):
            continue
        label = STILL_LABEL.get(name, name.upper())
        if name == "autori_v_taunt":
            label += " %d" % cn
        dst = os.path.join(stills, "%02d_%s_%d.jpg" % (k + 1, name, cn))
        Image.open(src).convert("RGB").save(dst, quality=92)
        made.append((dst, label))
    return made


def make_sheet(made, out_png, cols=3, tw=640):
    if not made:
        return
    ims = []
    for p, label in made:
        im = Image.open(p).convert("RGB")
        im = im.resize((tw, round(im.height * tw / im.width)), Image.LANCZOS)
        ims.append((im, label))
    th = ims[0][0].height
    bar = 26
    rows = math.ceil(len(ims) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * (th + bar)), (18, 18, 18))
    d = ImageDraw.Draw(sheet)
    for k, (im, label) in enumerate(ims):
        x = (k % cols) * tw
        y = (k // cols) * (th + bar)
        d.text((x + 8, y + 6), "%02d  %s" % (k + 1, label), fill=(245, 235, 200))
        sheet.paste(im, (x, y + bar))
    max_edge = 1800
    if max(sheet.size) > max_edge:
        sc = max_edge / max(sheet.size)
        sheet = sheet.resize((round(sheet.width * sc), round(sheet.height * sc)), Image.LANCZOS)
    sheet.save(out_png, quality=90)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default=r"E:\autori_work\qa_audio")
    ap.add_argument("--out", default=r"E:\autori_work")
    ap.add_argument("--name", default="autori_smash_qa")
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    d = json.load(open(os.path.join(a.qa, "audio_events.json")))
    fps = d["fps"]
    frames = d["frames"]
    clocks = d["clocks"]
    events = d["events"]
    # continuous timeline check
    for i in range(1, len(clocks)):
        if clocks[i] <= clocks[i - 1]:
            raise SystemExit("clocks reset at frame %d - re-run the capture after the qa.gd fix" % i)
    vt = frames / fps
    tail = 4.0
    last_end = 0.0
    placed, missing, peak = build_mix(events, clocks, fps, vt + tail, os.path.join(a.out, "mix.wav"))
    for p in placed:
        last_end = max(last_end, p["t"] + len(p["x"]) / SR)
    print("QA frames %d (%.2fs) events %d missing %s peak %.2f audio_end %.2fs" % (frames, vt, len(events), sorted(missing), peak, last_end))
    if not a.no_video:
        mp4 = os.path.join(a.out, a.name + ".mp4")
        pad = max(0.0, last_end - vt + 0.15)
        vf = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
        if pad > 0.0:
            vf += ",tpad=stop_mode=clone:stop_duration=%.3f" % pad
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps),
               "-i", os.path.join(a.qa, "a%05d.jpg"), "-i", os.path.join(a.out, "mix.wav"),
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-vf", vf,
               "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", mp4]
        subprocess.run(cmd, check=True)
        print("wrote", mp4, "%.2f MB" % (os.path.getsize(mp4) / 1e6))
    made = grab_stills(a.qa, clocks, events, a.out)
    sheet = os.path.join(a.out, a.name + "_sheet.jpg")
    make_sheet(made, sheet)
    print("stills", len(made), "->", os.path.join(a.out, "stills"))
    print("sheet ->", sheet)


if __name__ == "__main__":
    main()
