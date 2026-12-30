"""Belt, sling, pouch, pistol and phones laid on the new clothes"""
from common import *
lo=pickle.load(open("body.pkl","rb"))[0]
import props
ac=old['mesh']['Acc'][0]; jn=list(old['joints'][0]); at_=tex('old_acc_albedo.jpg'); pr=props.seat(ac,jn,lo); pickle.dump(pr,open('props.pkl','wb'))
