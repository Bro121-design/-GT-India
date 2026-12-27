from common import *
import shapely.ops, pickle, collections as C, pyarrow.parquet as pq, shapely, shapely.wkb as W
from shapely import STRtree
from shapely.geometry import LineString, box
rows=pq.read_table(GEO+'seg.parquet',columns=['id','names','subtype','class','subclass','connectors','road_flags','access_restrictions','geometry']).to_pylist()
B=box(X0-50,Z0-50,X1+50,Z1+50); rail=[]; segs=[]; cc=C.Counter()
for r in rows:
    g=ll2xz(shapely.get_coordinates(W.loads(r['geometry'])))
    if not B.intersects(LineString(g)): continue
    if r['subtype']=='rail': rail.append(g); continue
    if r['subtype']!='road' or r['class'] not in HALF: continue
    fl=set(sum([(f['values'] or []) for f in (r['road_flags'] or [])],[]))
    if 'is_under_construction' in fl: continue
    ow=0
    for a in r['access_restrictions'] or []:
        w=a.get('when') or {}
        if a['access_type']=='denied' and w.get('heading') and not w.get('mode') and not w.get('using') and not w.get('vehicle'):
            ow=1 if w['heading']=='backward' else -1
    cs=[(c['connector_id'],c['at']) for c in r['connectors']]
    if ow==-1: g=g[::-1]; cs=[(c,1-a) for c,a in cs][::-1]
    segs.append(dict(g=g,cls=r['class'],name=nm(r),ow=abs(ow),cs=sorted(cs,key=lambda t:t[1]),link=r['subclass']=='link' or 'is_link' in fl,bridge='is_bridge' in fl,sub=r['subclass']))
    for c,_ in cs: cc[c]+=1
nodes={}; nxy=[]; roads=[]
def node(c,p):
    if c not in nodes: nodes[c]=len(nxy); nxy.append(p)
    return nodes[c]
for s in segs:
    l=LineString(s['g']); L=l.length
    if L<1: continue
    cuts=[(c,a*L) for c,a in s['cs'] if cc[c]>1 or a<1e-6 or a>1-1e-6]
    if not cuts or cuts[0][1]>.5: cuts=[('s%d'%id(s),0)]+cuts
    if cuts[-1][1]<L-.5: cuts.append(('e%d'%id(s),L))
    for (c0,a0),(c1,a1) in zip(cuts,cuts[1:]):
        if a1-a0<.4: 
            continue
        p=shapely.get_coordinates(shapely.ops.substring(l,a0,a1))
        roads.append(dict(p=p,cls=s['cls'],name=s['name'],ow=s['ow'],link=s['link'],bridge=s['bridge'],sub=s['sub'],a=node(c0,p[0]),b=node(c1,p[-1])))
for r in roads:
    h=HALF[r['cls']][0 if r['ow'] else 1]
    if r['link']: h=min(h,3.4)
    if r['sub']=='parking_aisle': h=2.6
    r['half']=h
# dual carriageways: never let the pair eat the median
ow=[r for r in roads if r['ow']]; tr=STRtree([LineString(r['p']) for r in ow]); n=0
from shapely.geometry import Point
for i,r in enumerate(ow):
    l=LineString(r['p'])
    if l.length<12: continue
    ds=[]
    for t in (.2,.35,.5,.65,.8):
        a=np.array(l.interpolate(t,True).coords[0]); b=np.array(l.interpolate(min(t+.02,1),True).coords[0]); d=b-a; d/=np.hypot(*d)+1e-9
        rt=np.array([-d[1],d[0]])     # right of travel (x east, z south)
        ray=LineString([a+rt*.5,a+rt*26]); best=99
        for j in tr.query(ray,predicate='intersects'):
            if j==i: continue
            q=ray.intersection(LineString(ow[j]['p'])); q=q if q.geom_type=='Point' else q.centroid
            best=min(best,np.hypot(q.x-a[0],q.y-a[1]))
        ds.append(best)
    m=np.median(ds)
    r['sep']=float(m)
    if m<99:
        n+=1; r['half']=max(2.6,min(r['half'],(m-1.0)/2))
pickle.dump(dict(roads=roads,nodes=np.array(nxy),rail=rail),open(BK+'roads.pkl','wb'))
print(len(segs),'segs',len(roads),'edges',len(nxy),'nodes','paired',n,'rail',len(rail)); km=C.Counter()
for r in roads: km[r['cls']]+=LineString(r['p']).length/1000
print({k:round(v,1) for k,v in km.items()}); print('sep',np.percentile([r['sep'] for r in ow if r.get('sep',99)<99],[5,25,50,75,95]))
