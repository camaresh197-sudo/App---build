# words heard in a mix, line by line (small.en, no prompt)
import sys,re,difflib,numpy as np,torch,whisper; torch.set_num_threads(4); sys.path.insert(0,__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))); from cmp import rd,SR
from singer import WHERE,LINES; from scipy.signal import resample_poly
AT=dict(intro=0,chorus=4,verse=12,poke=20,drop=28,ballad=36,awkward=44,build=46,final=50,outro=58)
M=whisper.load_model("small.en"); nz=lambda s:re.sub("[^a-z ]","",s.lower().replace("'","").replace("pokemon","poke mon").replace("buttholes","butt holes").replace("pokémon","poke mon").replace("mkay","okay").replace("ok ","okay ").replace("are a k","are okay")).split()
F=sys.argv[1:]; X=[resample_poly(rd(f).mean(1),160,441).astype(np.float32) for f in F]; T=np.zeros(len(F))
for n,s,b in WHERE:
    if n=="o1" and b==2: continue
    t=(AT[s]+b)*1.875; print(f"{n}/{s[:3]} {LINES[n][0]}")
    for i,x in enumerate(X):
        h=M.transcribe(x[max(0,int((t-.2)*16000)):int((t+3.85)*16000)],initial_prompt="Cha cha cha chili dogs.",fp16=False,temperature=0.0)["text"].strip(); q=difflib.SequenceMatcher(None,nz(LINES[n][0]),nz(h)).ratio(); T[i]+=q; print("   %.2f"%q,h[:110],flush=True)
print("mean",(T/23).round(3),F)
