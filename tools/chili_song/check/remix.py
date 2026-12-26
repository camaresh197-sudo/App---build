"""Mix and master again from a CACHE=file.npz of build_v5.py (35 s instead of 85): python3 check/remix.py CACHE OUT [WORK]"""
import os, sys
F = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build_v5.py"); C, O = sys.argv[1:3]; sys.argv = [F, O, sys.argv[3] if len(sys.argv) > 3 else "."]; __file__ = F; t = open(F).read(); head, rest = t.split("# ------------------------------------------------ new players"); exec(head)
z = np.load(C); kicks[:] = [tuple(k) for k in z["kicks"]]; [bus.__setitem__(k, z[k]) for k in z.files if k != "kicks"]; exec("# ==" + rest.split("# ================================================ mix")[1])
