"""Scratch: cut each line of each take (RENDER_DIR/out_t*/generated.wav) into RENDER_DIR/takes/t*/<clip>.wav
(3.36 s from the 0.15 s lead, 44.1 kHz), for scoring with asr_lines.py. With PICK=t1,t2,... (one take per line,
in target.json order) it instead assembles RENDER_DIR/out/generated.wav from the chosen takes.
Usage: python3 cut_takes.py RENDER_DIR"""
import glob, json, os, sys, numpy as np, librosa, soundfile as sf
rd = sys.argv[1]; segs = json.load(open(os.path.join(rd, "target.json"))); n = int(3.36 * 44100)
takes = sorted(os.path.basename(d)[4:] for d in glob.glob(os.path.join(rd, "out_t*")))
Y = {t: librosa.load(os.path.join(rd, "out_" + t, "generated.wav"), sr=44100)[0] for t in takes}
if os.environ.get("PICK"):
    pick = os.environ["PICK"].split(","); out = np.zeros(max(len(y) for y in Y.values()))
    for s, t in zip(segs, pick):
        a = int(s["time"][0] / 1000 * 44100); b = int(s["time"][1] / 1000 * 44100)
        out[a:b] = Y[t][a:b]
    os.makedirs(os.path.join(rd, "out"), exist_ok=True)
    sf.write(os.path.join(rd, "out", "generated.wav"), out.astype(np.float32), 44100)
    print("assembled", dict(zip([s["index"] for s in segs], pick)))
else:
    for t, y in Y.items():
        d = os.path.join(rd, "takes", t); os.makedirs(d, exist_ok=True)
        for s in segs:
            a = int(s["time"][0] / 1000 * 44100); c = np.zeros(n); seg = y[a:a + n]; c[:len(seg)] = seg
            sf.write(os.path.join(d, s["index"] + ".wav"), c.astype(np.float32), 44100)
    print("cut", takes)
