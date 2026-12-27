from common import *
import pickle, heapq, json, gzip, collections as C, shapely
from scipy import ndimage as nd
R=pickle.load(open(BK+'roads.pkl','rb')); roads=R['roads']; NX=R['nodes']
rank=[RANK[r['cls']] for r in roads]; L=[shapely.LineString(r['p']).length for r in roads]
E=[]                                             # directed edges (road, dir)
out=C.defaultdict(list)
for i,r in enumerate(roads):
    if rank[i]>3: continue
    for d in ((0,) if r['ow'] else (0,1)):
        p=r['p'] if d==0 else r['p'][::-1]; k=len(E); a,b=(r['a'],r['b']) if d==0 else (r['b'],r['a'])
        h0=p[1]-p[0]; h1=p[-1]-p[-2]; E.append((i,d,a,b,h0/(np.hypot(*h0)+1e-9),h1/(np.hypot(*h1)+1e-9),p)); out[a].append(k)
F=[1,1,1.08,2.2]
def find(near,head,rmax=450):
    best=None
    for k,(i,d,a,b,h0,h1,p) in enumerate(E):
        if rank[i]>2 or L[i]<25: continue
        m=shapely.LineString(p).distance(shapely.Point(near)); hh=np.array(head,float); hh/=np.hypot(*hh)
        if m<rmax and h0@hh>.8 and (best is None or m<best[0]): best=(m,k)
    assert best,(near,head); return best[1]
def route(start,head,wps,end=None):
    s=find(start,head); n=len(wps); W_=np.array(wps,float).reshape(-1,2); tgt=s if end is None else find(*end)
    dist={(s,0):0}; prev={}; q=[(0,s,0)]
    while q:
        d,k,st=heapq.heappop(q)
        if d>dist[(k,st)]: continue
        if st==n and k==tgt and (d>0): break
        for m in out[E[k][3]]:
            if E[m][0]==E[k][0]: continue
            c=E[k][5]@E[m][4]
            if c<-.75: continue
            i=E[m][0]; s2=st
            if s2<n and np.hypot(*(E[m][6]-W_[s2]).T).min()<75: s2+=1
            nd_=d+L[i]*F[rank[i]]+max(0,.6-c)*40
            if nd_<dist.get((m,s2),1e18) or (m==tgt and s2==n and (m,s2) not in prev and m!=k and end is None and nd_>0 and (m,s2) not in dist): dist[(m,s2)]=nd_; prev[(m,s2)]=(k,st); heapq.heappush(q,(nd_,m,s2))
    else: raise SystemExit('no path')
    path=[]; cur=(k,st)
    while True:
        path.append(cur[0]); 
        if cur not in prev or (cur==(s,0)): break
        cur=prev[cur]
    path=path[::-1]
    if end is None: path=path[:-1]
    P=np.concatenate([E[k][6][:-1] for k in path]+([E[path[-1]][6][-1:]] ))
    H=np.concatenate([np.full(len(E[k][6])-1,roads[E[k][0]]['half']) for k in path]+[[roads[E[path[-1]][0]]['half']]])
    nmz=[]; 
    for k in path:
        q_=roads[E[k][0]]['name']
        if q_ and not q_.startswith('Junc') and (not nmz or nmz[-1]!=q_): nmz.append(q_)
    s_=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; ln=s_[-1]; m=int(round(ln/4)); t=np.linspace(0,ln,m,endpoint=end is not None)
    Q=np.stack([np.interp(t,s_,P[:,0]),np.interp(t,s_,P[:,1])],1); h=np.interp(t,s_,H); md='wrap' if end is None else 'nearest'
    Q2=nd.gaussian_filter1d(Q,2.2,axis=0,mode=md); 
    if end: Q2[0]=Q[0];Q2[-1]=Q[-1]
    h=nd.minimum_filter1d(h,5,mode=md); return Q2,h,ln,nmz
RT=[
 dict(id='sector17',name='Sector 17 Street Circuit',blurb='Four real avenues around the city centre. Short, tight, all left turns.',laps=3,r=route((60,-1105),(-.85,.53),[(-542,-734),(26,18),(1108,-788),(649,-1475)])),
 dict(id='sukhna',name='Sukhna Lake Loop',blurb='Uttar Marg past the lake and the Capitol, down Jan Marg, back on Madhya Marg.',laps=2,r=route((2750,-1500),(-.6,-.8),[(2012,-2515),(649,-1475),(2136,478),(3118,-266),(2988,-1172)])),
 dict(id='grand',name='Grand Avenues GP',blurb='Jan Marg, Dakshin Marg, Purv Marg, Madhya Marg. Long straights and big roundabouts.',laps=1,r=route((-440,-720),(-.85,.53),[(-1542,37),(1059,3260),(3156,1695),(649,-1475)])),
 dict(id='capitol',name='Capitol Run',blurb='Jan Marg end to end, from Sector 43 to the Capitol Complex.',laps=1,r=route((-4300,2050),(.84,-.55),[(-2654,843),(-1542,37),(649,-1475)],((1850,-2400),(.84,-.55)))),
 dict(id='dakshin',name='Dakshin Marg Top Speed',blurb='Flat out up the city\'s southern spine to the PGI end.',laps=1,r=route((1300,3560),(-.65,-.76),[(449,2686),(-1067,815),(-1542,37),(-2462,-1337)],((-2750,-1800),(-.65,-.76)))),
]
names=pickle.load(open(BK+'names.pkl','rb')); SA=np.load(BK+'sector.npz')['SA']; tr=np.load(BK+'terrain.npz'); far=np.load(BK+'far.npz')
def H_(x,z): 
    g=tr['gx']; return nd.map_coordinates(tr['H'],[(np.atleast_1d(z)-tr['gz'][0])/62.5,(np.atleast_1d(x)-g[0])/62.5],order=1)
blobs=[]; idx={}; pos=0
def put(n,a):
    global pos
    a=np.ascontiguousarray(a); b=a.tobytes(); pad=(-len(b))%4; idx[n]=[pos,a.size,{'int16':'i2','uint16':'u2','uint8':'u1','uint32':'u4','float32':'f4','int32':'i4'}[a.dtype.name]]; blobs.append(b+b'\0'*pad); pos+=len(b)+pad
T_=sum([pickle.load(open(BK+f'tiles{i}.pkl','rb')) for i in range(3)],[]); T_.sort(key=lambda t:(t[0][1],t[0][0])); 
off=np.r_[0,np.cumsum([len(t[1]) for t in T_])]; open(BK+'tiles.bin','wb').write(b''.join(t[1] for t in T_)); put('tileOff',off.astype(np.uint32))
put('terrain',np.round(tr['H']*50).astype(np.int16)); put('far',np.round(far['H']*10).astype(np.int16)); put('sector',SA)
import re
for r in roads:
    n=r['name'].replace('Junciton','Junction'); r['name']='' if re.match(r'^(Junction|edge|a1|B-Road|OG Street|RohtakVibe)( ?\d*)$|^OG Street',n) else n
rn=['']; ri={'':0}
for r in roads:
    if r['name'] not in ri: ri[r['name']]=len(rn); rn.append(r['name'])
put('rName',np.array([ri[r['name']] for r in roads],np.uint16)); put('rCls',np.array(rank,np.uint8)); put('rHalf',np.array([round(r['half']*20) for r in roads],np.uint8)); put('rOw',np.array([r['ow'] for r in roads],np.uint8))
put('rA',np.array([r['a'] for r in roads],np.uint32)); put('rB',np.array([r['b'] for r in roads],np.uint32)); put('rN',np.array([len(r['p']) for r in roads],np.uint16)); put('rPts',np.round(np.concatenate([r['p'] for r in roads])*10).astype(np.int32).ravel())
put('nodes',np.round(NX*10).astype(np.int32).ravel())
wat=[]; W_=[]
for c,n,g in pickle.load(open(BK+'water.pkl','rb')):
    for q in getattr(g,'geoms',[g]):
        q=q.simplify(1).intersection(shapely.box(X0,Z0,X1,Z1))
        for p in getattr(q,'geoms',[q]):
            if p.geom_type!='Polygon' or p.area<60: continue
            rs=[np.asarray(p.exterior.coords)[:-1]]+[np.asarray(h.coords)[:-1] for h in p.interiors if shapely.Polygon(h).area>50]
            lev=float(np.percentile(H_(*np.concatenate(rs).T),20)) if c in('lake','reservoir','pond','water') else None
            wat.append(dict(cls=c,name=n,rings=[len(r) for r in rs],level=lev and round(lev,2),area=round(p.area))); W_.append(np.concatenate(rs))
put('water',np.round(np.concatenate(W_)*10).astype(np.int32).ravel())
rl=[shapely.get_coordinates(shapely.LineString(g).simplify(.3)) for g in R['rail']]; put('rail',np.round(np.concatenate(rl)*10).astype(np.int32).ravel())
routes=[]
for r in RT:
    Q,h,ln,nz=r.pop('r'); put('route_'+r['id'],Q.astype(np.float32).ravel()); put('rhalf_'+r['id'],h.astype(np.float32)); r.update(closed=r['id'] in('sector17','sukhna','grand'),length=round(ln),roads=nz); routes.append(r); print(r['id'],round(ln),'m',nz,'min half',h.min())
meta=dict(v=1,origin=[LAT0,LON0],mPerDeg=[MLAT,MLON],bounds=[X0,X1,Z0,Z1],tile=T,tx=[TX0,TX1],tz=[TZ0,TZ1],terrain=dict(x0=float(tr['gx'][0]),z0=float(tr['gz'][0]),step=62.5,nx=len(tr['gx']),nz=len(tr['gz']),scale=.02,base=round(float(tr['base']),1)),
 far=dict(x0=float(far['x0']),z0=float(far['z0']),step=float(far['step']),nz=far['H'].shape[0],nx=far['H'].shape[1],scale=.1),sector=dict(step=50,nx=SA.shape[1],nz=SA.shape[0],names=names),roadNames=rn,water=wat,rail=[len(r) for r in rl],routes=routes,idx=idx,
 attribution='Map data © OpenStreetMap contributors, Overture Maps Foundation, Google Open Buildings, Microsoft. Elevation: Terrain Tiles (SRTM). Some building heights from the player\'s TerraPrinter model.')
j=json.dumps(meta,separators=(',',':'),ensure_ascii=False).encode(); j+=b' '*((-len(j))%4)
raw=b'CGT1'+np.uint32(len(j)).tobytes()+j+b''.join(blobs); open(OUT+'city.bin','wb').write(gzip.compress(raw,9,mtime=0))
print('meta json',len(j),'raw',len(raw)/1e6,'gz',os.path.getsize(OUT+'city.bin')/1e6,'tiles',os.path.getsize(BK+'tiles.bin')/1e6); import subprocess,sys; subprocess.run([sys.executable,os.path.join(os.path.dirname(os.path.abspath(__file__)),'split_tiles.py'),BK+'tiles.bin',OUT+'city.bin',OUT+'t'],check=True)
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.collections import LineCollection
f,a=plt.subplots(figsize=(11,10)); a.add_collection(LineCollection([r['p'] for r,k in zip(roads,rank) if k<=3],colors='#999',lw=.6)); a.add_collection(LineCollection([r['p'] for r,k in zip(roads,rank) if k==5],colors='#ddd',lw=.25))
for r,c in zip(routes,['r','b','g','orange','m']): 
    b=idx['route_'+r['id']]; q=np.frombuffer(b''.join(blobs),'<f4',b[1],b[0]).reshape(-1,2); a.plot(q[:,0],q[:,1],c,lw=1.6,label=r['name']); a.plot(*q[0],c[0]+'o' if len(c)==1 else 'ko'); a.plot(*q[12],'k.')
a.set_xlim(-6000,5000); a.set_ylim(5500,-4500); a.set_aspect('equal'); a.legend(); f.tight_layout(); f.savefig(BK+'routes.png',dpi=85)
