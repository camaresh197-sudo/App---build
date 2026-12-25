"""Downloads only the VSCO 2 CE (CC0, github.com/sgossner/VSCO-2-CE) files the chili_song sampler uses.
  python3 fetch_vsco.py [DEST]     DEST defaults to tools/.cache/vsco ; then set VSCO=DEST when running build_beat.py / build_mine.py.
Needs: Percussion (cowbell, guiro, quinto, conga, tumba, tamb, crash1), Keys/Upright Piano, Strings/Violin Section (susVib, Spic, Pizz), Strings/Solo Violin/Arco Vib. 240 wavs, ~410 MB.
Libraries not present (nylon/bass/guitar/brass/viola/cello) are unused by chili_song; tools/title/sampler.py returns [] for them (local patch)."""
import json, os, re, sys, time, urllib.parse, urllib.request, concurrent.futures
DEST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".cache", "vsco")
PAT = re.compile(r"^(Percussion/(Cowbell1_Hit|Guiro|Quinto-HitN_v3|Conga-HitN_v2|Tumba-HitN_v3|Conga-Tap1_v1|cymbal-crash1|Tamb1-Hit_v2)|Keys/Upright Piano/.*\.wav$|Strings/Violin Section/(susVib|Spic|Pizz)/.*\.wav$|Strings/Solo Violin/Arco Vib/.*\.wav$)")
def get(t):
    p = t["path"]; out = os.path.join(DEST, p)
    if os.path.exists(out) and os.path.getsize(out) == t.get("size"): return p, True, ""
    os.makedirs(os.path.dirname(out), exist_ok=True)
    url = "https://raw.githubusercontent.com/sgossner/VSCO-2-CE/HEAD/" + urllib.parse.quote(p); err = ""
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "x"}), timeout=120) as r, open(out + ".part", "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b)
            os.replace(out + ".part", out); return p, True, ""
        except Exception as e: err = str(e); time.sleep(2)
    return p, False, err
if __name__ == "__main__":
    req = urllib.request.Request("https://api.github.com/repos/sgossner/VSCO-2-CE/git/trees/HEAD?recursive=1", headers={"User-Agent": "x"})
    tree = json.load(urllib.request.urlopen(req, timeout=60))["tree"]
    sel = [t for t in tree if t["type"] == "blob" and PAT.match(t["path"])]
    print(len(sel), "files,", round(sum(t.get("size", 0) for t in sel) / 1e6, 1), "MB ->", os.path.abspath(DEST))
    ok = 0; fail = []
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        for p, good, err in ex.map(get, sel):
            if good: ok += 1
            else: fail.append((p, err))
    print("ok", ok, "fail", len(fail)); [print(f) for f in fail[:8]]
