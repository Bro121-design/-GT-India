"""preview.py <module> <function> <out.png> [eye dx,dy,dz as multiples] : quick Cycles look at one asset"""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
import importlib,time
def main(mod,fn,out,views,ao=8,scale=1):
    t=time.time(); reset(); f=getattr(importlib.import_module(mod),fn); m,meta=f(); ch=meta.pop('_child',None); pr=finish(m,ao_dist=ao)
    if ch: cp=finish(ch[1],ao_dist=3,ground=False)
    print(fn,'tris',tri_count(pr)+(tri_count(cp) if ch else 0),{k:len(v['i']) for k,v in pr.items()},'verts',sum(len(v['p']) for v in pr.values()),'build %.1fs'%(time.time()-t),flush=True)
    reset(); stage(); to_bpy(fn,pr)
    if ch: to_bpy(ch[0],cp,loc=ch[2])
    for i,v in enumerate(views): e,tg,l=v; shoot(out.replace('.png',f'_{i}.png'),e,tg,l,spp=16)
    print('total %.1fs'%(time.time()-t))
VIEWS={'assembly':[((55,150,14),(0,20,14),32),((-120,95,70),(0,0,12),38)],'secretariat':[((-90,150,22),(0,0,18),30),((85,75,30),(50,10,16),30)],
 'high_court':[((70,95,9),(8,0,9),28),((20,62,6),(26,10,8),30)],'open_hand':[((14,62,5),(0,0,11),32),((-22,28,16),(0,0,14),30)],'tower_of_shadows':[((18,32,6),(0,0,7),32),((-24,-26,14),(0,0,7),35)],'geometric_hill':[((30,48,9),(0,0,4),30),((-50,-45,24),(0,-10,3),34)],'martyrs':[((26,40,12),(0,2,2),34)]}
if __name__=='__main__':
    mod,fn,out=sys.argv[1:4]; main(mod,fn,out,VIEWS.get(fn) or eval(sys.argv[4]))
