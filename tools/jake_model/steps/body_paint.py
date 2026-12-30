"""Colour, small relief and roughness of the clothes"""
from common import *; import body, kit, paint_body as PB, sys, time
hi,views=pickle.load(open('hi.pkl','rb')); lo=pickle.load(open('lo.pkl','rb')); lo['T']=PB.tangents(lo); SZ=int(sys.argv[1]); t=time.time()
a,nm,orm,info=PB.paint(hi,lo,views,np.array([.932,.678,.525]),SZ); print(info['base'].round(2),time.time()-t); pickle.dump((lo,a,nm,orm),open('body.pkl','wb'))
