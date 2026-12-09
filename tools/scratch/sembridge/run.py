"""Scratch: render SemBridge SVS requests (from make_requests.py) on CPU with the model loaded once, then lay the lines on
the game clock (placement.json) so the result lines up with `gd.py listen victory 46 OUT --novox` from 0 s.
Run with the SemBridge venv:  ~/.cache/hula-render/sembridge/venv/bin/python run.py REQ_DIR OUT.wav [CLIP ...]
Env: THREADS, PROMPT_TASK=speech (voice only from the reference), TEMPERATURE, CFG_VALUE, FLOW_STEPS, SEED"""
import json, os, sys, time
import numpy as np, soundfile as sf, torch
from sembridge.pipeline import SemBridge
from sembridge.requests import load_request

req_dir, out = sys.argv[1], sys.argv[2]
place = json.load(open(os.path.join(req_dir, "placement.json")))
clips = sys.argv[3:] or list(place)
torch.set_num_threads(int(os.environ.get("THREADS", os.cpu_count() or 4)))
t = time.time()
model = SemBridge.from_pretrained(os.path.expanduser("~/.cache/hula-render/sembridge/model"), device="cpu", dtype="float32")
print(f"model loaded in {time.time() - t:.0f} s", flush=True)
mix, sr = None, None
for clip in clips:
    t = time.time()
    wav_path = out[:-4] + f"_{clip}.wav"  # per-run line files, so variants do not overwrite each other
    req_args = load_request(os.path.join(req_dir, f"{clip}.json"))
    if os.environ.get("PROMPT_TASK") == "speech":  # take only the voice from the reference, not its (flat) delivery
        req_args["prompt_task"] = "speech"
        req_args["prompt_text"] = open(os.path.join(req_dir, "reference_plain.txt")).read()
    for k in ("temperature", "cfg_value", "flow_steps", "seed"):  # env overrides, e.g. TEMPERATURE=1.3
        if os.environ.get(k.upper()):
            req_args[k] = type(req_args.get(k, 1.0))(float(os.environ[k.upper()]))
    model.generate(output=wav_path, decoder="auto", **req_args)
    y, sr = sf.read(wav_path)
    req = json.load(open(os.path.join(req_dir, f"{clip}.json")))
    want = sum(n["duration"] for n in req["notes"])
    print(f"{clip}: {len(y) / sr:.2f} s audio for {want:.2f} s of notes, {time.time() - t:.0f} s to render", flush=True)
    if mix is None:
        mix = np.zeros(int((max(place.values()) + 6) * sr))
    s = int(place[clip] * sr)
    mix[s:s + len(y)] += y[:len(mix) - s]
sf.write(out, mix / np.abs(mix).max() * 0.8, sr)
print(out)
