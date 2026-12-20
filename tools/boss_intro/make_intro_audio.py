#!/usr/bin/env python3
"""Boss intro voice lines (Wren v40, 2026-12-20): the announcer and Jeff's spoken "one, two, three".

Piper (en_US-ryan-high for the announcer, en_US-bryce-medium for Jeff, the same voice the sung lines start from) ->
godot/hula/audio/boss_intro/{announcer,jeff_intro}.ogg, plus Jeff's mouth track as clip "INTRO" in
data_jeff_lipsync.json (envelope driven: the sung-line phone pipeline needs a sung note grid, these are spoken).
Run: python3 tools/boss_intro/make_intro_audio.py --models DIR   (DIR holds the two .onnx + .onnx.json)
"""
import argparse, json, os, subprocess, tempfile, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HULA = os.path.join(ROOT, "godot", "hula")
LIPS = os.path.join(HULA, "data", "data_jeff_lipsync.json")
LINES = {
    "announcer": ("en_US-ryan-high", "Ladies and gentlemen! It's time to give it up for Jeff and Patrick!", 0.95),
    "jeff_intro": ("en_US-bryce-medium", "It's your gay idol Jeff! Get ready for my gayness! One, two, three!", 0.88),
}

def speak(models, name):
    model, text, ls = LINES[name]
    out = os.path.join(HULA, "audio", "boss_intro", name + ".ogg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    wav = tempfile.mktemp(suffix=".wav")
    subprocess.run(["piper", "-m", os.path.join(models, model + ".onnx"), "--length-scale", str(ls), "--output_file", wav],
                   input=text.encode(), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "44100", "-ac", "1", "-c:a", "libvorbis", "-q:a", "5", out], check=True)
    return wav, text, out

def mouth(wav, text):
    w = wave.open(wav); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
    hop = sr // 30
    n = len(x) // hop
    env = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
    env = env / max(env.max(), 1e-6)
    env = np.convolve(env, [0.25, 0.5, 0.25], "same")
    words = text.replace("!", "").replace(",", "").split()
    # words' times: split the voiced stretch at the quietest frame nearest each proportional cut (by letters)
    voiced = np.where(env > 0.08)[0]; a, b = int(voiced[0]), int(voiced[-1])
    L = np.array([len(wd) + 1 for wd in words], float); cum = np.cumsum(L) / L.sum()
    cuts = [a]
    for c in cum[:-1]:
        p = int(a + c * (b - a)); lo, hi = max(a, p - 4), min(b, p + 4)
        cuts.append(lo + int(np.argmin(env[lo:hi + 1])))
    cuts.append(b + 1)
    frames = []
    wi = 0
    for i in range(n):
        while wi < len(words) - 1 and i >= cuts[wi + 1]: wi += 1
        e = float(env[i]) if a <= i <= b else 0.0
        wd = words[wi].lower()
        vow = [ch for ch in wd if ch in "aeiou"]
        v = vow[0] if vow else "a"
        ai = e * (1.0 if v in "ai" else 0.7 if v == "e" else 0.45)
        eE = e * (0.8 if v in "ei" else 0.2)
        oo = e * (0.8 if v in "o" else 0.0); uu = e * (0.7 if v == "u" else 0.0)
        mbp = 0.9 if (e < 0.12 and a <= i <= b) else 0.0
        row = [round(min(1.0, ai), 2), round(min(1.0, eE), 2), round(oo, 2), round(uu, 2), round(mbp, 2), 0.0, 0.0,
               0.6, 0.0, 0.25, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        frames.append(row)
    ws = [[words[k], round(cuts[k] / 30.0, 3), round(cuts[k + 1] / 30.0, 3)] for k in range(len(words))]
    return frames, ws

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--models", required=True); a = ap.parse_args()
    for nm in LINES:
        wav, text, out = speak(a.models, nm)
        print(nm, "->", out)
        if nm == "jeff_intro":
            fr, ws = mouth(wav, text)
            d = json.load(open(LIPS))
            d["clips"]["INTRO"] = {"text": text, "timing": "envelope", "words": ws, "frames": fr}
            json.dump(d, open(LIPS, "w"), separators=(",", ":"))
            print("INTRO lipsync:", len(fr), "frames", ws[:3], "... first word at", ws[0][1], "s")
        os.remove(wav)
