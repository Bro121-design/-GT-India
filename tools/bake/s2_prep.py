# classify buildings, class raster, trees, props -> pickles for the tiler
from common import *
import pickle, collections as C, pyarrow.parquet as pq, shapely, shapely.wkb as W, re
from shapely import STRtree
from scipy import ndimage as nd
from PIL import Image, ImageDraw
rng=np.random.default_rng(17)
def polys(f,cols=()):
    out=[]
    for r in pq.read_table(GEO+f).to_pylist():
        g=W.loads(r['geometry'])
        if g.geom_type not in('Polygon','MultiPolygon'): out.append((r,shapely.transform(g,ll2xz))); continue
        out.append((r,shapely.transform(g,ll2xz)))
    return out
R=pickle.load(open(BK+'roads.pkl','rb')); roads=R['roads']; L=shapely.linestrings
lines=np.array([shapely.LineString(r['p']) for r in roads]); half=np.array([r['half'] for r in roads]); rank=np.array([RANK[r['cls']] for r in roads]); ow=np.array([r['ow'] for r in roads])
asph=shapely.buffer(lines,half,quad_segs=3); rt=STRtree(asph); ltree=STRtree(lines)
lu=polys('landuse.parquet'); land=polys('land.parquet'); wat=polys('water.parquet'); inf=polys('infra.parquet'); div=polys('div.parquet'); diva=polys('diva.parquet')
# sectors
sec=[]; names=['']
for r,g in diva:
    n=nm(r)
    if re.match(r'Sector \d',n) and g.area<6e6: sec.append((n,g))
pts=[(nm(r),np.array(g.coords[0])) for r,g in div if re.match(r'(Sector \d|Manimajra|Mani Majra|Industrial Area|IT Park|Nayagaon|Burail|Zirakpur|Panchkula|Dhakoli|Baltana|Dhanas|Sarangpur|Khuda|Kaimbwala|Kishangarh|Daria|Mauli|Behlana|Hallomajra|Raipur|Maloya|Dadu)',nm(r))]
G=50; nx,nz=(X1-X0)//G,(Z1-Z0)//G; SA=np.zeros((nz,nx),np.uint8); cx=X0+G*(np.arange(nx)+.5); cz=Z0+G*(np.arange(nz)+.5); XX,ZZ=np.meshgrid(cx,cz); P=shapely.points(XX,ZZ)
def nid(n):
    if n not in names: names.append(n)
    return names.index(n)
P2=np.array([p for _,p in pts]); dd=np.hypot(XX[...,None]-P2[:,0],ZZ[...,None]-P2[:,1]); k=dd.argmin(-1); far=dd.min(-1)
ids=np.array([nid(n) for n,_ in pts],np.uint8); SA=np.where(far<900,ids[k],0).astype(np.uint8)
for n,g in sorted(sec,key=lambda t:-t[1].area): SA[shapely.contains(g,P)]=nid(n)
print('sectors',len(names),len(sec),names[:70])
# buildings
stl=np.load(BK+'stlh.npz'); SH=stl['h']
B=[]; fl=[]; ht=[]; bn=[]
for r in pq.read_table(GEO+'bld.parquet',columns=['geometry','height','num_floors','names','class','subtype','is_underground']).to_pylist():
    if r['is_underground']: continue
    g=shapely.transform(W.loads(r['geometry']),ll2xz)
    for q in (g.geoms if g.geom_type=='MultiPolygon' else [g]):
        x,z=q.centroid.coords[0]
        if X0<=x<X1 and Z0<=z<Z1 and q.area>14: B.append(shapely.Polygon(q.exterior)); fl.append(r['num_floors'] or 0); ht.append(r['height'] or 0); bn.append((nm(r),r['class'] or '',r['subtype'] or ''))
B=np.array(B); B=shapely.simplify(B,.35); print('buildings',len(B))
near=shapely.buffer(lines,half+.8,quad_segs=2); nt=STRtree(near); qi,qj=nt.query(B,predicate='intersects'); hit=C.defaultdict(list)
for i,j in zip(qi,qj): hit[i].append(j)
keep=np.ones(len(B),bool); 
for i,js in hit.items():
    g=B[i]; d=g.difference(shapely.union_all(near[js]))
    if d.is_empty or d.area<.45*g.area: keep[i]=False; continue
    d=max(getattr(d,'geoms',[d]),key=lambda q:q.area)
    d=shapely.simplify(d,.4)
    if d.area<14: keep[i]=False; continue
    B[i]=shapely.Polygon(d.exterior)
B=B[keep]; fl=np.array(fl)[keep]; ht=np.array(ht)[keep]; bn=[b for b,k_ in zip(bn,keep) if k_]; print('kept',len(B),'clipped',len(hit))
A=shapely.area(B); ce=shapely.get_coordinates(shapely.centroid(B)); cp=shapely.points(ce)
def inside(gs):
    m=np.zeros(len(B),bool)
    if gs: t=STRtree(gs); m[np.unique(t.query(cp,predicate='within')[0])]=True
    return m
cls=lambda *c:[g for r,g in lu if r['class'] in c and g.geom_type in('Polygon','MultiPolygon')]
ind=inside(cls('industrial','works')); com=inside(cls('commercial','retail')); edu=inside(cls('school','college','university','hospital')); mil=inside(cls('military'))
pl=[g for r,g in polys('place.parquet') if (r.get('confidence') or 0)>.5]; pt=STRtree(pl); q=pt.query(shapely.buffer(cp,14),predicate='intersects')[0]; poi=np.bincount(q,minlength=len(B))
vil=[np.array(g.coords[0]) for r,g in div if r['subtype'] in('locality','neighborhood','macrohood') and not re.match(r'(Sector|Ward)',nm(r))]; vil=np.array(vil); vd=np.min(np.hypot(ce[:,None,0]-vil[None,:,0],ce[:,None,1]-vil[None,:,1]),1)
u=rng.random(len(B)); u2=rng.random(len(B)); style=np.where(u<.4,1,np.where(u<.72,2,3)); floors=np.where(u2<.12,1,np.where(u2<.62,2,3)).astype(float)
v=vd<330; style[v]=8; floors[v]=1+np.floor(u2[v]*3.4)
m=A<45; floors[m]=1
m=(A>420)&~v; style[m]=np.where(u[m]<.5,0,9); floors[m]=3+np.floor(u2[m]*2)
style[edu]=9; floors[edu]=np.where(A[edu]>250,2+np.floor(u2[edu]*3),1)
m=(com|(poi>=3))&(A>40)&(A<6000)&~v; style[m]=4; floors[m]=np.where(u2[m]<.25,2,np.where(u2[m]<.6,3,4))
m=ind; style[m]=np.where(A[m]>250,7,8); floors[m]=np.where(A[m]>250,2.4,1.6)
m=(A>3500)&com; style[m]=5; floors[m]=5
m=fl>0; floors[m]=fl[m]; m=fl>=6; style[m]=6
H=floors*3.25+.9+rng.random(len(B))*.7; H=np.where(ht>0,ht,H)
ix=((ce[:,0]-stl['x0'])/stl['r']).astype(int); iz=((ce[:,1]-stl['z0'])/stl['r']).astype(int); ok=(ix>=2)&(iz>=2)&(ix<SH.shape[1]-2)&(iz<SH.shape[0]-2); used=0; cmpf=[]
for i in np.flatnonzero(ok):
    p=shapely.get_coordinates(B[i].representative_point())[0]; a,b=int((p[0]-stl['x0'])/stl['r']),int((p[1]-stl['z0'])/stl['r'])
    h=(float(SH[b,a])-5.0)*15.04/1.5
    if h>5.6 and A[i]>30:
        used+=1; H[i]=h
        if fl[i]: cmpf.append((fl[i],round(h,1)))
        if h>19 and style[i] in(1,2,3): style[i]=0
print('heights from STL',used,'of',ok.sum(),cmpf[:20]); print('styles',C.Counter(style.tolist()),'H',np.percentile(H,[5,50,95,99.9]))
pickle.dump(dict(g=B,h=H,s=style,n=bn),open(BK+'bld.pkl','wb')); np.savez(BK+'sector.npz',SA=SA); pickle.dump(names,open(BK+'names.pkl','wb'))
# class raster 2.5 m
Rz=2.5; w,h=int((X1-X0)/Rz),int((Z1-Z0)/Rz); im=Image.new('L',(w,h),255); dr=ImageDraw.Draw(im)
def fill(g,c):
    for q in getattr(g,'geoms',[g]):
        if q.geom_type!='Polygon' or q.is_empty: continue
        dr.polygon([((x-X0)/Rz,(z-Z0)/Rz) for x,z in q.exterior.coords],fill=c)
bi=Image.new('L',(w//4,h//4),0); bd=ImageDraw.Draw(bi)
for g in B: bd.polygon([((x-X0)/Rz/4,(z-Z0)/Rz/4) for x,z in g.exterior.coords],fill=255,outline=255)
den=nd.gaussian_filter(np.asarray(bi,float)/255,9); den=np.asarray(Image.fromarray(den.astype(np.float32)).resize((w,h),1))
LC={'crop':4,'grass':1,'forest':5,'shrub':7,'urban':0,'barren':2,'wetland':1,'moss':1}
if os.path.exists(GEO+'lc.parquet'):
    lc=[(r,g) for r,g in polys('lc.parquet')]; print('land cover',C.Counter(r['subtype'] for r,_ in lc))
    for r,g in sorted(lc,key=lambda t:-t[1].area): fill(g,LC.get(r['subtype'],0))
a=np.array(im); a=np.where(a==255,4,a); a=np.where((den>.07),0,a); a=np.where((den<=.07)&(a==0),1,a); im=Image.fromarray(a.astype(np.uint8)); dr=ImageDraw.Draw(im)
for r,g in land:
    if r['class'] in('wood','forest'): fill(g,5)
    elif r['class'] in('scrub',): fill(g,7)
    elif r['class'] in('grassland','grass'): fill(g,1)
LU={'park':1,'garden':1,'grass':1,'golf_course':9,'pitch':1,'recreation_ground':1,'playground':2,'farmland':4,'meadow':1,'fairway':9,'green':9,'tee':9,'bunker':2,'pedestrian':3,'retail':3,'commercial':3,'track':2,'plaza':3,'cemetery':1,'construction':2,'stadium':1}
for r,g in sorted(lu,key=lambda t:-t[1].area):
    if r['class'] in LU: fill(g,LU[r['class']])
for r,g in inf:
    if r['class']=='parking': fill(g,3)
    elif r['class'] in('apron',): fill(g,10)
    elif r['class'] in('runway','taxiway'): fill(g if g.geom_type!='LineString' else g.buffer(22 if r['class']=='runway' else 9,cap_style='flat'),10)
for g,k_ in zip(shapely.buffer(lines,half+1.6,quad_segs=2),rank):
    if k_>=4: fill(g,3 if k_<6 else 2)
for g in shapely.buffer(lines[rank<=3],half[rank<=3]+9,quad_segs=2): fill(g,8)
water=[]
for r,g in wat:
    if g.geom_type in('LineString','MultiLineString'):
        wd={'river':16,'stream':6,'drain':2.5,'canal':5}.get(r['class'],4); 
        if r['is_salt'] if 'is_salt' in r else False: continue
        fill(g.buffer(wd*1.6),2); k2=g.buffer(wd*.45,quad_segs=2)
        water.append((r['class'],nm(r),k2))
    elif g.geom_type in('Polygon','MultiPolygon'):
        fill(g,6); water.append((r['class'] or 'water',nm(r),g))
a=np.asarray(im); print('classes',dict(zip(*np.unique(a,return_counts=True)))); np.save(BK+'cls.npy',a); pickle.dump(water,open(BK+'water.pkl','wb'))
pickle.dump(dict(inf=[(r['class'],nm(r),g) for r,g in inf]),open(BK+'infra.pkl','wb'))
im.resize((w//5,h//5),0).point(lambda v:v*25).save(BK+'cls.png')
