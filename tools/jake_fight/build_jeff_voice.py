"""Jeff's SoulX beam line: "I am Jeff!" -> godot/hula/audio/fight/jeff_v_iamjeff*.ogg.

Renders with the m9 SoulX-Singer reference (tools/jake_fight/soulx_meta_jeff.py builds the prompt
and target), post-processes with the shared fight-voice chain (build_autori_audio.soulx_fx).

Run: python tools/jake_fight/build_jeff_voice.py [--work DIR] [--out DIR] [--steps 16] [--seeds 12306,12307]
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
WORK = r"E:\hula-render\work\jeff_soulx"
LINE = "jeff_v_iamjeff"


def render(work, steps=16, cfg=3.0, seed=12306, line=LINE):
    os.makedirs(work, exist_ok=True)
    if not os.path.isfile(os.path.join(work, "prompt.json")) or not os.path.isdir(os.path.join(work, "targets")):
        subprocess.run([sys.executable, os.path.join(HERE, "soulx_meta_jeff.py"), work], check=True)
    py = os.environ.get("SOULX_PY") or r"E:\hula-render\soulx\venv\Scripts\python.exe"
    env = dict(os.environ)
    env.setdefault("SOULX_REPO", r"E:\hula-render\soulx\repo")
    env.setdefault("SOULX_MODEL", r"E:\hula-render\soulx\model\model.pt")
    out = os.path.join(work, "out_s%d" % seed)
    cmd = [py, os.path.join(REPO, "tools", "pillar_audio", "soulx_run.py"),
           "--prompt_wav", os.path.join(work, "prompt.wav"), "--prompt_meta", os.path.join(work, "prompt.json"),
           "--targets", os.path.join(work, "index.json"), "--target_dir", os.path.join(work, "targets"),
           "--out_dir", out, "--n_steps", str(steps), "--cfg", str(cfg), "--seed", str(seed), "--only", line]
    subprocess.run(cmd, check=True, env=env)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=WORK)
    ap.add_argument("--out", default=os.path.join(REPO, "godot", "hula", "audio", "fight"))
    ap.add_argument("--steps", type=int, default=16)
    ap.add_argument("--seeds", default="12306,12307")
    ap.add_argument("--skip-render", action="store_true")
    ap.add_argument("--line", default=LINE)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    seeds = [int(s) for s in a.seeds.split(",") if s.strip()]
    for i, seed in enumerate(seeds):
        d = os.path.join(a.work, "out_s%d" % seed) if a.skip_render else render(a.work, a.steps, 3.0, seed, a.line)
        src = os.path.join(d, a.line + ".wav")
        x, sr = sf.read(src, dtype="float64")
        if x.ndim > 1:
            x = x.mean(axis=1)
        y = ba.soulx_fx(x, sr, gain=.95, wet=.12) * 1.0
        pk = float(np.abs(y).max())
        lim = 10 ** (-0.8 / 20)
        if pk > lim:
            y = y * (lim / pk)
        name = a.line if i == 0 else "%s_%d" % (a.line, i + 1)
        p = os.path.join(a.out, name + ".ogg")
        sf.write(p, y.astype(np.float32), SR, format="OGG", subtype="VORBIS")
        rms = 20 * np.log10(np.sqrt(np.mean(y ** 2)) + 1e-12)
        print("%s: %.2fs rms %.0fdB %dKB <- %s" % (name, len(y) / SR, rms, os.path.getsize(p) // 1024, src))


if __name__ == "__main__":
    main()
