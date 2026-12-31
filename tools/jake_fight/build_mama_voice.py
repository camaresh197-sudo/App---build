"""Trashy Mama side-B voice: SoulX-Singer takes -> godot/hula/audio/fight/mama_cry*.ogg + mama_yell*.ogg.

Prompt/targets: tools/jake_fight/soulx_meta_mama.py (VocalSet female7 reference, CC BY 4.0).
Renders with tools/pillar_audio/soulx_run.py in the SoulX venv, post-processes with the fight-voice chain
(shared build_autori_audio.soulx_fx, slightly lighter drive and brighter top for a female voice).

Run: python tools/jake_fight/build_mama_voice.py [--work DIR] [--out DIR] [--steps 16] [--skip-render]
"""
import argparse
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import build_autori_audio as ba

SR = ba.SR
WORK = r"E:\hula-render\work\mama_soulx"
SEED = 12306
# output name -> (target line, seed, gain, wet)
TAKES = [
    ("mama_cry", "mama_cry", SEED, .92, .14),
    ("mama_cry_2", "mama_cry_2", SEED, .92, .14),
    ("mama_cry_3", "mama_cry_3", SEED, .92, .14),
    ("mama_yell", "mama_yell", SEED, 1.0, .12),
    ("mama_yell_2", "mama_yell", SEED + 1, 1.0, .12),
]


def render(work, steps=16, cfg=3.0, seed=SEED, only=""):
    os.makedirs(work, exist_ok=True)
    if not os.path.isfile(os.path.join(work, "prompt.json")) or not os.path.isdir(os.path.join(work, "targets")):
        subprocess.run([sys.executable, os.path.join(HERE, "soulx_meta_mama.py"), work], check=True)
    py = os.environ.get("SOULX_PY") or r"E:\hula-render\soulx\venv\Scripts\python.exe"
    env = dict(os.environ)
    env.setdefault("SOULX_REPO", r"E:\hula-render\soulx\repo")
    env.setdefault("SOULX_MODEL", r"E:\hula-render\soulx\model\model.pt")
    out = os.path.join(work, "out_s%d" % seed)
    cmd = [py, os.path.join(REPO, "tools", "pillar_audio", "soulx_run.py"),
           "--prompt_wav", os.path.join(work, "prompt.wav"), "--prompt_meta", os.path.join(work, "prompt.json"),
           "--targets", os.path.join(work, "index.json"), "--target_dir", os.path.join(work, "targets"),
           "--out_dir", out, "--n_steps", str(steps), "--cfg", str(cfg), "--seed", str(seed)]
    if only:
        cmd += ["--only", only]
    subprocess.run(cmd, check=True, env=env)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=WORK)
    ap.add_argument("--out", default=os.path.join(REPO, "godot", "hula", "audio", "fight"))
    ap.add_argument("--steps", type=int, default=16)
    ap.add_argument("--skip-render", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    # one render per (seed, line); a seed's dir is kept, skip existing wavs unless --only forced
    for seed in sorted(set(t[2] for t in TAKES)):
        lines = [t[1] for t in TAKES if t[2] == seed]
        d = os.path.join(a.work, "out_s%d" % seed)
        need = [l for l in lines if not os.path.isfile(os.path.join(d, l + ".wav"))]
        if a.skip_render or not need:
            continue
        if not os.path.isfile(os.path.join(a.work, "prompt.json")):
            subprocess.run([sys.executable, os.path.join(HERE, "soulx_meta_mama.py"), a.work], check=True)
        render(a.work, a.steps, 3.0, seed, ",".join(need))
    for name, line, seed, gain, wet in TAKES:
        src = os.path.join(a.work, "out_s%d" % seed, line + ".wav")
        x, sr = sf.read(src, dtype="float64")
        if x.ndim > 1:
            x = x.mean(axis=1)
        y = ba.soulx_fx(x, sr, gain=gain, wet=wet, sat=1.10, hi=9500)
        pk = float(np.abs(y).max())
        lim = 10 ** (-0.8 / 20)
        if pk > lim:
            y = y * (lim / pk)
        p = os.path.join(a.out, name + ".ogg")
        sf.write(p, y.astype(np.float32), SR, format="OGG", subtype="VORBIS")
        rms = 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-12)
        print("%s: %.2fs rms %.0fdB %dKB <- %s" % (name, len(y) / SR, rms, os.path.getsize(p) // 1024, src))


if __name__ == "__main__":
    main()
