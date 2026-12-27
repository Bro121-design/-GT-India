import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from trees import *
lv=sys.argv[1]; out=sys.argv[2]; reset(); P={}
for s in SPECIES:
    for l in (0,1): P[s,l]=finish(BUILD[s](l),ao_strength=0)
print({f'{k[0]}{k[1]}':tri_count(v) for k,v in P.items()})
reset(); stage(sun=(R(50),0,R(150)),ground=srgb('#6f7a48'))
x=-38
for s in SPECIES:
    to_bpy(s,P[s,0],loc=(-x,0,0),images=[lv]); to_bpy(s+'1',P[s,1],loc=(-x,-22,0),images=[lv]); x+=12.5
shoot(out,(0,62,9),(0,0,7.5),32,res=(1400,560),spp=16)
