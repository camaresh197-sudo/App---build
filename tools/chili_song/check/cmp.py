import subprocess, numpy as np, sys, re
from scipy.signal import butter, sosfiltfilt
SR=44100
def rd(f):
    r=subprocess.run(["ffmpeg","-v","error","-i",f,"-f","f32le","-ac","2","-ar",str(SR),"-"],capture_output=True).stdout; return np.frombuffer(r,np.float32).reshape(-1,2).astype(float)
def loud(f):
    e=subprocess.run(["ffmpeg","-hide_banner","-nostats","-i",f,"-af","ebur128=peak=true","-f","null","-"],capture_output=True,text=True).stderr[-900:]
    return [re.search(p,e).group(1) for p in (r"I:\s+(-?[\d.]+)",r"LRA:\s+(-?[\d.]+)",r"Peak:\s+(-?[\d.]+)")]
SEC=[("intro",0,4),("chorus",4,12),("verse",12,20),("poke",20,28),("drop",28,36),("ballad",36,44),("awk",44,46),("build",46,50),("final",50,58),("outro",58,62)]
db=lambda x:20*np.log10(np.sqrt(np.mean(np.square(x)))+1e-9)
bp=lambda x,a,b:sosfiltfilt(butter(3,[a,b],"band",fs=SR,output="sos"),x,axis=0)
if __name__=="__main__":
  for f in sys.argv[1:]:
    x=rd(f); print("\n##",f.split("/")[-1],"len %.2f"%(len(x)/SR),"LUFS/LRA/TP",loud(f),"over-0dB samples",int((abs(x)>=.999).any(1).sum()))
    B=[bp(x,*b) for b in((30,60),(60,120),(120,400),(400,2000),(2000,8000),(8000,16000))]
    print("section  rms crest width | bands rel. to section rms: sub bass lowm mid high air")
    for n,a,b in SEC:
        s=slice(int(a*1.875*SR),min(len(x),int(b*1.875*SR))); y=x[s]; m=y.mean(1); d=(y[:,0]-y[:,1])/2; fr=[db(m[i:i+4410])-0 for i in range(0,len(m)-4410,4410)]
        pk=[20*np.log10(abs(m[i:i+2205]).max()+1e-9)-db(m[i:i+2205]) for i in range(0,len(m)-2205,2205)]
        print(f"{n:7s} {db(y):6.1f} {np.median(pk):5.1f} {10**((db(d)-db(m))/20):.2f} |"," ".join(f"{db(q[s])-db(y):6.1f}" for q in B))
