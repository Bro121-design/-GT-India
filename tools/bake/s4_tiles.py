from common import *
import pickle, gzip, collections as C, shapely, sys, multiprocessing as mp, mapbox_earcut as ec
from shapely import STRtree
from shapely.geometry import box
R=pickle.load(open(BK+'roads.pkl','rb')); roads=R['roads']; NX=R['nodes']; bld=pickle.load(open(BK+'bld.pkl','rb')); PR=pickle.load(open(BK+'props.pkl','rb')); CLS=np.load(BK+'cls.npy')
lines=np.array([shapely.LineString(r['p']) for r in roads]); half=np.array([r['half'] for r in roads]); rank=np.array([RANK[r['cls']] for r in roads]); ow=np.array([r['ow'] for r in roads],bool)
asph=shapely.buffer(lines,half,quad_segs=3); maj=rank<=3
inc=C.defaultdict(list)
for i,r in enumerate(roads): inc[r['a']].append(i); inc[r['b']].append(i)
def fillets():
    out=[];mj=[]
    for n,es in inc.items():
        if len(es)<3: continue
        k=min(rank[es]); r={0:7,1:7,2:7,3:5}.get(k,2.4); 
        disk=shapely.Point(NX[n]).buffer(r*2+max(half[es])+4,quad_segs=4)
        u=shapely.union_all(shapely.intersection(asph[es],disk)); c=u.buffer(r,quad_segs=4).buffer(-r,quad_segs=4).intersection(disk)
        out.append(c); mj.append(sum(rank[es]<=3)>=2)
    return np.array(out),np.array(mj)
fp=BK+'fil.pkl'
if not os.path.exists(fp): pickle.dump(fillets(),open(fp,'wb'))
fil,fmj=pickle.load(open(fp,'rb')); fmaj=fil[fmj]
side=np.empty(len(lines),object); mi=np.flatnonzero(maj)
for i in mi:
    o=half[i]+2.7; side[i]=shapely.buffer(lines[i],-o,single_sided=True) if not ow[i] else None
    l=lines[i]
    a=shapely.offset_curve(l,o/1,quad_segs=2)     # shapely +dist = left in y-up; z is south so this is RIGHT of travel
    b=shapely.offset_curve(l,-o,quad_segs=2)      # LEFT of travel
    left=shapely.buffer(l,-o,single_sided=True,quad_segs=2)
    side[i]=left if ow[i] else shapely.buffer(l,o,cap_style='flat',quad_segs=2)
sidea=np.array([side[i] for i in mi])
Ta,Tf,Tm,Tfm,Ts=STRtree(asph),STRtree(fil),STRtree(asph[mi]),STRtree(fmaj),STRtree(sidea); am=asph[mi]
bc=shapely.get_coordinates(shapely.centroid(bld['g'])); btile=C.defaultdict(list)
for i,(x,z) in enumerate(bc): btile[(int(x//T),int(z//T))].append(i)
def group(p):
    d=C.defaultdict(list)
    for i,(x,z) in enumerate(p): d[(int(x//T),int(z//T))].append(i)
    return d
tt=group(PR['trees'][:,:2]); pt=group(PR['props'][:,1:3]); zt=group(PR['zebra'][:,:2])
mt=C.defaultdict(list)                                     # split marks by tile (segment midpoint)
for ty,p in PR['marks']:
    if len(p)==2 or True:
        l=shapely.LineString(p); n=max(1,math.ceil(l.length/60)); q=[p[0]]; run=0
        key=None; cur=[p[0]]
        for a,b in zip(p,p[1:]):
            m=max(1,math.ceil(np.hypot(*(b-a))/60))
            for k in range(m):
                e=a+(b-a)*(k+1)/m; s=cur[-1]; kk=(int((s[0]+e[0])/2//T),int((s[1]+e[1])/2//T))
                if key is not None and kk!=key: mt[key].append((ty,np.array(cur))); cur=[s]
                key=kk; cur.append(e)
        mt[key].append((ty,np.array(cur)))
def tri(g,ox,oz):
    V=[];I=[];nv=0
    for a in range(4):
        for b in range(4):
            c=box(ox+a*62.5,oz+b*62.5,ox+a*62.5+62.5,oz+b*62.5+62.5); q=g.intersection(c)
            for p in getattr(q,'geoms',[q]):
                if p.geom_type!='Polygon' or p.area<.02: continue
                rs=[np.asarray(p.exterior.coords)[:-1]]+[np.asarray(h.coords)[:-1] for h in p.interiors]
                v=np.concatenate(rs); e=np.cumsum([len(r) for r in rs]).astype(np.uint32); t=ec.triangulate_float64(v,e)
                if not len(t): continue
                t=t.reshape(-1,3).astype(int); x=v[t]; cr=(x[:,1,0]-x[:,0,0])*(x[:,2,1]-x[:,0,1])-(x[:,1,1]-x[:,0,1])*(x[:,2,0]-x[:,0,0])
                t[cr>0]=t[cr>0][:,::-1]                     # up-facing (+y) with x east, z south
                V.append(v-[ox+T/2,oz+T/2]); I.append(t.ravel()+nv); nv+=len(v)
    if not V: return np.zeros((0,2)),np.zeros(0,np.uint16)
    assert nv<65536; return np.concatenate(V),np.concatenate(I).astype(np.uint16)
i16=lambda a:np.clip(np.round(np.asarray(a,float).ravel()*100),-32767,32767).astype('<i2')
def one(k):
    tx,tz=k; ox,oz=tx*T,tz*T; o=np.array([ox+T/2,oz+T/2]); bx=box(ox,oz,ox+T,oz+T); bb=bx.buffer(4)
    pick=lambda tr,ar:list(ar[tr.query(bb,predicate='intersects')])
    A=shapely.union_all([g.intersection(bb) for g in pick(Ta,asph)+pick(Tf,fil)]).buffer(.02).simplify(.06)
    M=shapely.union_all([g.intersection(bb) for g in pick(Tm,am)+pick(Tfm,fmaj)])
    K=M.buffer(.32,quad_segs=2).difference(A) if not M.is_empty else M
    W_=shapely.union_all([g.intersection(bb) for g in pick(Ts,sidea)]); W_=W_.difference(A.union(K).buffer(.01)) if not W_.is_empty else W_
    if not W_.is_empty: W_=W_.buffer(-.25).buffer(.25).simplify(.05)
    g=lambda q:tri(q.intersection(bx).simplify(.04) if not q.is_empty else q,ox,oz)
    av,ai=g(A); kv,ki=g(K); wv,wi=g(W_)
    ms=mt.get(k,[]); zs=PR['zebra'][zt.get(k,[])]; bs=btile.get(k,[]); ts=PR['trees'][tt.get(k,[])]; ps=PR['props'][pt.get(k,[])]
    rng=np.random.default_rng((tx+99)*1000+tz)
    bp=[shapely.get_coordinates(bld['g'][i].normalize().exterior)[:-1]-o for i in bs]     # normalize: exterior clockwise in y-up
    j,i_=int((ox-X0)/2.5),int((oz-Z0)/2.5); c=CLS[i_:i_+100,j:j+100].ravel(); ch=np.flatnonzero(np.diff(c))+1; st=np.r_[0,ch]; ln=np.diff(np.r_[st,len(c)]); rle=[]
    for s_,n in zip(st,ln):
        while n>0: m=min(n,255); rle+=[int(c[s_]),int(m)]; n-=m
    head=[len(av),len(ai),len(kv),len(ki),len(wv),len(wi),len(ms),sum(len(m[1]) for m in ms),len(zs),len(bs),sum(map(len,bp)),len(ts),len(ps),len(rle)//2,0,0]
    cat=lambda l:np.concatenate(l) if len(l) else np.zeros((0,2))
    u16=lambda a:np.asarray(a,dtype='<u2'); u8=lambda a:np.asarray(a,dtype=np.uint8)
    h=bld['h']; s=bld['s']
    parts=[np.array(head,'<u4'),i16(av),u16(ai),i16(kv),u16(ki),i16(wv),u16(wi),u16([len(m[1]) for m in ms]),i16(cat([m[1]-o for m in ms])),
      i16(zs[:,:2]-o) if len(zs) else i16([]), (zs[:,2:4]*32000).round().astype('<i2').ravel() if len(zs) else i16([]), u16(zs[:,4]*100) if len(zs) else u16([]),
      u16([len(b) for b in bp]),u16([min(65535,round(h[i]*10)) for i in bs]),i16(cat(bp)),
      i16(ts[:,:2]-o) if len(ts) else i16([]), i16(ps[:,1:3]-o) if len(ps) else i16([]), (((ps[:,3]+math.pi)%(2*math.pi)-math.pi)*10000).round().astype('<i2') if len(ps) else i16([]),
      u8([m[0] for m in ms]), u8([int(z[5])|int(z[6])<<1|int(z[7])<<2 for z in zs]), u8([s[i] for i in bs]), u8(rng.integers(0,256,len(bs))),
      u8(ts[:,2]) if len(ts) else u8([]), u8(rng.integers(0,256,len(ts))), u8(ps[:,0]) if len(ps) else u8([]), u8(rle)]
    raw=b''.join(p.tobytes() for p in parts); return k,gzip.compress(raw,9,mtime=0),head,len(raw)
if __name__=='__main__':
    ks=[(x,z) for z in range(TZ0,TZ1) for x in range(TX0,TX1)]; part,of=int(sys.argv[1]),int(sys.argv[2]); ks=ks[part::of]
    r=[one(k) for k in ks]; pickle.dump(r,open(BK+f'tiles{part}.pkl','wb')); print(part,len(r),sum(len(x[1]) for x in r)/1e6,'MB gz',np.array([x[2] for x in r]).sum(0).tolist(),'max',np.array([x[2] for x in r]).max(0).tolist())
