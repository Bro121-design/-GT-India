"""build_props.py <work dir with leaves.png> <out dir>: everything in props.glb + props.json"""
import sys,os,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import json,subprocess
from lib import *
import trees,street,vehicles
W,OUT=sys.argv[1:3]; PY=os.environ.get('PILPY','python3'); T=time.time(); lv=W+'/leaves.png'; reset(); nodes=[]; man=dict(trees={},props={},vehicles={})
P0={s:finish(trees.BUILD[s](0),ao_strength=0) for s in trees.SPECIES}; P1={s:finish(trees.BUILD[s](1),ao_strength=0) for s in trees.SPECIES}
if '--nobake' not in sys.argv or not os.path.exists(W+'/bb.json'):
    sz=trees.bake_billboards(P0,lv,W+'/billboards.png',W); json.dump(sz,open(W+'/bb.json','w')); subprocess.run([PY,os.path.join(os.path.dirname(os.path.abspath(__file__)),'pack_bb.py'),W],check=True)
sz=json.load(open(W+'/bb.json')); reset()
for i,s in enumerate(trees.SPECIES):
    lo,hi=trees.bounds(P0[s]); n='tree_'+s if s!='shrub' else 'shrub'; hw,z0,z1=sz[s]; ex=dict(species=i,height=round(float(hi[1]),2),radius=round(float(max(-lo[0],hi[0])),2)); L2=finish(trees.billboard(i,hw,z0,z1),ao_strength=0)
    nodes+=[dict(name=n,prims=P0[s],extras=ex),dict(name=n+'_LOD1',prims=P1[s]),dict(name=n+'_LOD2',prims=L2)]; man['trees'][s]=dict(node=n,**ex,tris=[tri_count(P0[s]),tri_count(P1[s]),tri_count(L2)])
for n,(f,lod,ex) in street.PROPS.items():
    d=finish(f(0),ao_dist=2.5,ao_strength=.75,floor=.35); nd=dict(name=n,prims=d,extras=ex or None); t=[tri_count(d)]
    if n=='sector_sign': nd['children']=[dict(name='sector_sign_text',prims=finish(street.sector_text(),ao_strength=0))]
    if n=='direction_gantry': nd['children']=[dict(name='direction_gantry_text',prims=finish(street.gantry_text(),ao_strength=0))]
    nodes.append(nd)
    if lod: l=finish(f(1),ao_dist=2.5,ao_strength=.75,floor=.35); nodes.append(dict(name=n+'_LOD1',prims=l)); t.append(tri_count(l))
    lo,hi=trees.bounds(d); man['props'][n]=dict(node=n,size=[round(float(v),2) for v in hi-lo],tris=t,**ex)
for n in vehicles.VEH:
    v=vehicles.vehicle_node(n); nodes.append(v); lo,hi=trees.bounds(v['prims']); man['vehicles'][n]=dict(node=n,tris=tri_count(v['prims'])+sum(tri_count(c['prims']) for c in v['children']),size=[round(float(x),2) for x in hi-lo],**v['extras'])
man['notes']=dict(axes='x right, y up, -z forward / faces the road',lod='<node>_LOD1, trees also <node>_LOD2 (crossed billboards)',treeLeaf='treeLeaf, flower_red, flower_yellow are UV-mapped alpha cards: keep map leaves, alphaTest 0.4, DoubleSide when swapping the material',vertexColors='COLOR_0 = baked AO x tint on every mesh: swapped materials need vertexColors:true',tint='vehicle_paint is white: colour it per instance')
b=write_glb(OUT+'/props.glb',nodes,[lv,W+'/billboards.png'],extras=dict(notes=man['notes'])); json.dump(man,open(OUT+'/props.json','w'),separators=(',',':'))
print('props.glb',b,'bytes; tris',sum(tri_count(n['prims'])+sum(tri_count(c['prims']) for c in n.get('children',[])) for n in nodes),'%.0fs'%(time.time()-T)); print({k:v['tris'] for g in ('trees','props','vehicles') for k,v in man[g].items()}); print({k:v['size'] for k,v in man['vehicles'].items()})
