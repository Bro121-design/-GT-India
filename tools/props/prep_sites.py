"""Derives repeated placements from the mapped data. usage: prep_sites.py <geo dir> <out.json>  (needs duckdb, shapely)"""
import duckdb,sys,math,json,shapely,shapely.wkb as W
from shapely.ops import unary_union
MLAT=110852.0; MLON=111320.0*math.cos(math.radians(30.7333))*1.00085
wx=lambda p:((p[0]-76.7794)*MLON,(p[1]-30.7333)*MLAT)                    # east, north
c=duckdb.connect(); G=sys.argv[1]; out={'s17':[],'promenade':[],'ids':{}}
def rect(g):
    r=list(g.minimum_rotated_rectangle.exterior.coords); a,b=math.dist(r[0],r[1]),math.dist(r[1],r[2]); (p,q)=(r[0],r[1]) if a>=b else (r[1],r[2]); return max(a,b),min(a,b),math.atan2(q[1]-p[1],q[0]-p[0])%math.pi
U=[]
for (g,) in c.execute(f"select geometry from '{G}/bld.parquet' where bbox.xmin>76.7795 and bbox.xmax<76.7868 and bbox.ymin>30.7365 and bbox.ymax<30.7428").fetchall():
    g=W.loads(bytes(g)); q=shapely.Polygon([wx(p) for p in max(getattr(g,'geoms',[g]),key=lambda q:q.area).exterior.coords]); L,D,a=rect(q)
    if 3<D<13 and 14<L<36: U.append(q)
z=unary_union([u.buffer(.5,join_style='mitre') for u in U])
for g in getattr(z,'geoms',[z]):
    g=g.buffer(-.5,join_style='mitre'); L,D,a=rect(g); n=round(L/5.26)
    if n<5 or not 13<D<36 or g.area/(L*D)<.75: continue
    ce=g.minimum_rotated_rectangle.centroid; out['s17'].append(dict(e=round(ce.x,2),n=round(ce.y,2),len=round(L,1),depth=round(D,1),ang=round(a,4),bays=n,open=[]))
# roads that run under a block (tunnels in the map): remember where, so those bays are built as an archway
for (g,) in c.execute(f"select geometry from '{G}/seg.parquet' where subtype='road' and class in ('primary','secondary','tertiary','residential','unclassified','living_street','service') and bbox.xmax>76.7795 and bbox.xmin<76.7868 and bbox.ymax>30.7365 and bbox.ymin<30.7428").fetchall():
    l=shapely.LineString([wx(p) for p in W.loads(bytes(g)).coords])
    for r in out['s17']:
        u=(math.cos(r['ang']),math.sin(r['ang'])); X,D=r['len']/2,r['depth']/2; P=shapely.Polygon([(r['e']+x*u[0]-y*u[1],r['n']+x*u[1]+y*u[0]) for x,y in ((-X,-D),(X,-D),(X,D),(-X,D))]); q=l.intersection(P)
        if q.length>.6*r['depth']: k=q.centroid; r['open'].append(round((k.x-r['e'])*u[0]+(k.y-r['n'])*u[1],2))
lake=[W.loads(bytes(g)) for (g,) in c.execute(f"select geometry from '{G}/water.parquet' where names.primary='Sukhna Lake'").fetchall()]; lake=max((shapely.Polygon([wx(p) for p in q.exterior.coords]) for g in lake for q in getattr(g,'geoms',[g])),key=lambda q:q.area).simplify(6)
ring=lake.exterior; s0=ring.project(shapely.Point(*wx((76.81053,30.7455)))); s1=ring.project(shapely.Point(*wx((76.81085,30.74424)))); sg=1 if (s1-s0)%ring.length<ring.length/2 else -1
for i in range(46):
    s=(s0+sg*(i+.5)*20)%ring.length; p=ring.interpolate(s); a=ring.interpolate((s-10)%ring.length); b=ring.interpolate((s+10)%ring.length); t=(b.x-a.x,b.y-a.y); L=math.hypot(*t); n=(-t[1]/L,t[0]/L)
    if L<18.5: continue
    if not lake.contains(shapely.Point(p.x+n[0]*6,p.y+n[1]*6)): n=(-n[0],-n[1])
    out['promenade'].append(dict(e=round(p.x,2),n=round(p.y,2),bearing=round(math.degrees(math.atan2(n[0],n[1])),1)))
json.dump(out,open(sys.argv[2],'w')); print(len(U),'units ->',[(r['bays'],r['depth'],r['open']) for r in out['s17']],'promenade',len(out['promenade']))
