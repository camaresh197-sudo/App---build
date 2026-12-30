"""5000 triangles of hair, painted strand by strand"""
from common import *; import sys, hair as HR, body, paint_body as PB, kit, time
SZ=int(sys.argv[1]) if len(sys.argv)>1 else 2048; shell,vv,*_=pickle.load(open('shell.pkl','rb')); h=pickle.load(open('h2.pkl','rb'))[0]
lo=kit.decimate(shell,5000,1+.8*(shell['P0'][:,1]>1.60).astype(np.float32)); lo=kit.mend(lo); lo,at=body.unwrap(lo,None,1024,5); lo['T']=PB.tangents(lo); print('hair',len(lo['F']),len(lo['P']),at.chart_count,at.utilization); t=time.time()
c,nm=HR.paint(shell,lo,vv,HR.pile([(shell['P'],shell['F']),(h['P'],h['F'])]),SZ); print(time.time()-t); lo['C']=np.ones((len(lo['P']),3)); pickle.dump((lo,c,nm),open('hair.pkl','wb'))
