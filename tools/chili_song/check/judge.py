"""audiobox-aesthetics per section, every file at the same level. python3 judge.py F... Needs ./aes: the audiobox_aesthetics 0.0.4 wheel unpacked + model.safetensors (Hugging Face facebook/audiobox-aesthetics)"""
import sys, types, numpy as np, torch
sys.path.insert(0,"aes")
from audiobox_aesthetics.model.aes import AesMultiOutput
from safetensors.torch import load_file
from scipy.signal import resample_poly
from cmp import rd, SR
torch.set_num_threads(4)
TT={"CE":(5.06865,1.93029),"CU":(5.73633,1.75669),"PC":(3.18591,1.86637),"PQ":(6.57505,1.51466)}
M=AesMultiOutput(proj_num_layer=5,proj_ln=True,proj_act_fn="gelu",proj_dropout=0.0,nth_layer=13,use_weighted_layer_sum=True,precision="32",normalize_embed=True,output_dim=1,target_transform={k:{"mean":a,"std":b} for k,(a,b) in TT.items()})
print(M.load_state_dict(load_file("aes/model.safetensors"),strict=False)); M.eval()
W=[("intro",0),("chorus",7.5),("chorus",12.5),("verse",22.5),("verse",27.5),("poke",37.5),("poke",42.5),("drop",52.5),("drop",57.5),("ballad",67.5),("ballad",72.5),("build",83.8),("final",93.75),("final",98.75),("outro",108.75)]
def score(x):
    m=resample_poly(x.mean(1),160,441); m=m/np.sqrt((m**2).mean())*10**(-18/20)
    w=torch.tensor(np.stack([np.pad(m[int(t*16000):int(t*16000)+160000],(0,max(0,160000-len(m[int(t*16000):int(t*16000)+160000])))) for _,t in W]),dtype=torch.float32)[:,None]
    with torch.inference_mode(): p=M({"wav":w,"mask":torch.ones_like(w,dtype=torch.bool)})
    return {k:p[k].numpy().ravel()*TT[k][1]+TT[k][0] for k in TT}
if __name__=="__main__":
    print("%-26s"%"",*("%6s"%n for n,_ in W),"  MEAN")
    for f in sys.argv[1:]:
        r=score(rd(f))
        for k,l in (("CE","enjoy"),("PQ","quality"),("PC","complex")): print("%-17s %-8s"%(f.split("/")[-1][:17],l),*("%6.2f"%v for v in r[k]),"%7.2f"%r[k].mean(),flush=True)
