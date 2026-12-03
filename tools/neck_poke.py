#!/usr/bin/env python3
"""Cloth -> skin pixel count between two `neckpose` runs (before / after a neck or collar change).

    python3 tools/gd/gd.py run --show ERROR -- OLD 0 neckpose flex,power,dance,hula 0.3,0.9,1.5,2.1
    (change the code)
    python3 tools/gd/gd.py run --show ERROR -- NEW 0 neckpose flex,power,dance,hula 0.3,0.9,1.5,2.1
    python3 tools/neck_poke.py OLD NEW

neckpose is deterministic (0 of 48 shots differ between runs); dancecam is not (the dance timing is not seeded).
A pixel that was suit red and is now skin is poke-through OR a wider neck hiding cloth behind it: look at the
worst shots before trusting the total.
"""
import glob
import os
import sys

from PIL import Image
def cls(p):
    r,g,b=p[:3]
    if r>90 and g<0.42*r and b<0.42*r: return "cloth"
    if r>70 and 0.45*r<g<0.85*r and 0.3*r<b<0.75*r and r-b>25: return "skin"
    return "other"
old,new=sys.argv[1],sys.argv[2]; tot=0; rows=[]
for f in sorted(glob.glob(old+"/*.png")):
    a=Image.open(f).convert("RGB"); b=Image.open(os.path.join(new,os.path.basename(f))).convert("RGB")
    pa,pb=a.load(),b.load(); w,h=a.size; c2s=s2c=0
    for y in range(h):
        for x in range(w):
            ca,cb=cls(pa[x,y]),cls(pb[x,y])
            if ca=="cloth" and cb=="skin": c2s+=1
            elif ca=="skin" and cb=="cloth": s2c+=1
    rows.append((c2s,s2c,os.path.basename(f))); tot+=c2s
rows.sort(reverse=True)
for r in rows[:8]: print("cloth->skin %5d  skin->cloth %5d  %s"%r)
print("total cloth->skin px:",tot,"over",len(rows),"shots")
