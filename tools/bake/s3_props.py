# trees, lamps, signals, signs, road markings
from common import *
import pickle, collections as C, shapely, shapely.ops
from shapely import STRtree
rng=np.random.default_rng(29)
R=pickle.load(open(BK+'roads.pkl','rb')); roads=R['roads']; NX=R['nodes']; bld=pickle.load(open(BK+'bld.pkl','rb'))
lines=np.array([shapely.LineString(r['p']) for r in roads]); half=np.array([r['half'] for r in roads]); rank=np.array([RANK[r['cls']] for r in roads]); ow=np.array([r['ow'] for r in roads],bool); link=np.array([r['link'] for r in roads])
asph=shapely.buffer(lines,half,quad_segs=3); ta=STRtree(asph); tb=STRtree(bld['g'])
inc=C.defaultdict(list)
for i,r in enumerate(roads): inc[r['a']].append((i,0)); inc[r['b']].append((i,1))
def along(l,step,off,j0=0.,jit=0.):
    L=l.length
    if L<4: return np.zeros((0,4))
    s=np.arange(step*.5+j0,L-2,step); s=np.clip(s+rng.uniform(-jit,jit,len(s)),0,L)
    p=shapely.get_coordinates(shapely.line_interpolate_point(l,s)); q=shapely.get_coordinates(shapely.line_interpolate_point(l,np.minimum(s+.6,L))); q0=shapely.get_coordinates(shapely.line_interpolate_point(l,np.maximum(s-.6,0)))
    d=q-q0; d/=np.hypot(d[:,0],d[:,1])[:,None]+1e-9
    return np.concatenate([p+np.stack([-d[:,1],d[:,0]],-1)*off,d],1)     # +off = right of travel
def clear(p,ra,rb):
    if not len(p): return np.zeros(0,bool)
    pt=shapely.points(p[:,:2]); k=np.ones(len(p),bool)
    k[np.unique(ta.query(pt,predicate='dwithin',distance=ra)[0])]=False; k[np.unique(tb.query(pt,predicate='dwithin',distance=rb)[0])]=False; return k
def thin(p,d):
    seen=set(); k=[]
    for i,(x,z) in enumerate(p[:,:2]):
        c=(int(x//d),int(z//d))
        if any((c[0]+a,c[1]+b) in seen for a in(-1,0,1) for b in(-1,0,1)): k.append(False)
        else: seen.add(c); k.append(True)
    return np.array(k,bool) if k else np.zeros(0,bool)
# species 0 neem 1 peepal 2 gulmohar 3 amaltas 4 eucalyptus 5 palm 6 shrub/hedge
trees=[]; lamps1=[]; lamps2=[]; sp_by={}
for i,r in enumerate(roads):
    l=lines[i]; k=rank[i]
    if r['link']: continue
    key=r['name'] or f"{r['cls']}{int(r['p'][0][0]//900)}{int(r['p'][0][1]//900)}"
    if key not in sp_by: sp_by[key]=int(rng.choice([0,0,1,2,3,4,5],p=[.2,.12,.2,.2,.16,.07,.05]))
    sp=sp_by[key]; add=lambda q,s: trees.append(np.column_stack([q[:,:2],np.full(len(q),s)])) if len(q) else None
    if k<=3:
        o=half[i]+.3+2.3+1.4
        for sd in ([-1] if ow[i] else [-1,1]):
            add(along(l,11 if k<=2 else 13,sd*o,0,1.4),sp)
            if k<=2: add(along(l,13,sd*(o+7),3,2.5),sp if rng.random()<.6 else 0)
            q=along(l,34 if k<=2 else 36,sd*(half[i]+.9),6); 
            if len(q): lamps1.append(np.column_stack([q[:,:2],np.arctan2(-sd*q[:,3],sd*q[:,2])]))
        m=r.get('sep',99)-2*half[i]
        if ow[i] and 2.4<m<26:
            c=half[i]+m/2; add(along(l,9,c,0,1),6 if m<5 else sp)
            q=along(l,34,c,6)
            if len(q): lamps2.append(np.column_stack([q[:,:2],np.arctan2(-q[:,2],-q[:,3])]))
    elif k==5 or k==4:
        for sd in(-1,1): 
            q=along(l,24,sd*(half[i]+1.7),rng.uniform(0,9),4); add(q[rng.random(len(q))<.55],int(rng.choice([0,1,2,3,5])))
        q=along(l,46,half[i]+.6,8)
        if len(q): lamps1.append(np.column_stack([q[:,:2],np.arctan2(-q[:,3],q[:,2])]))
t=np.concatenate(trees); 
# parks, forests, farms from the class raster
a=np.load(BK+'cls.npy'); den={0:1/900,1:1/170,5:1/75,7:1/260,9:1/420,4:1/2600,2:1/1500}
for c,dn in den.items():
    iz,ix=np.nonzero(a==c); n=int(len(ix)*6.25*dn); 
    if c==5: n=min(n,150000)
    j=rng.integers(0,len(ix),n); p=np.column_stack([X0+(ix[j]+rng.random(n))*2.5,Z0+(iz[j]+rng.random(n))*2.5]); s=rng.choice([0,1,2,3,4,5,6],n,p=[.26,.17,.1,.12,.2,.03,.12] if c!=5 else [.3,.12,.02,.05,.36,0,.15]); t=np.concatenate([t,np.column_stack([p,s])])
print('trees raw',len(t)); r_=np.where(t[:,2]==6,.35,1.0); k=clear(t,.9,1.4); t=t[k]; pr=rng.permutation(len(t)); t=t[pr]; t=t[thin(t,3.0)]; print('trees',len(t),C.Counter(t[:,2].astype(int).tolist()))
l2=np.concatenate(lamps2); l2=l2[clear(l2,.35,1)]; l2=l2[thin(l2,9)]; l1=np.concatenate(lamps1); 
l1=l1[clear(l1,.35,.6)]; kd=STRtree(shapely.points(l2[:,:2])); near=np.zeros(len(l1),bool); near[np.unique(kd.query(shapely.points(l1[:,:2]),predicate='dwithin',distance=16)[0])]=True; l1=l1[~near]; l1=l1[thin(l1,9)]
props=[(0,*q) for q in l1]+[(1,*q) for q in l2]
# junction arms: stop lines, zebra, sector signs, signals
inf=pickle.load(open(BK+'infra.pkl','rb'))['inf']; sig=np.array([g.centroid.coords[0] for c,_,g in inf if c=='traffic_signals'])
trim={}; zeb=[]; nsig=0; sgn=[]
def ang(i,e):
    p=roads[i]['p']; p=p if e==0 else p[::-1]; acc=0
    for a_,b_ in zip(p,p[1:]):
        acc+=np.hypot(*(b_-a_))
        if acc>6: break
    d=b_-p[0]; return d/(np.hypot(*d)+1e-9)       # pointing away from node
for n,es in inc.items():
    maj=[(i,e) for i,e in es if rank[i]<=3]
    if len(es)<3 or not maj: 
        continue
    D=[(i,e,ang(i,e)) for i,e in es]
    for i,e in maj:
        d=ang(i,e); cross=[half[j]/max(.45,abs(d[0]*q[1]-d[1]*q[0])) for j,f,q in D if (j,f)!=(i,e) and abs(d[0]*q[1]-d[1]*q[0])>.45 and rank[j]<=4]
        thr=any(d@q<-.8 and rank[j]<=3 for j,f,q in D if (j,f)!=(i,e))
        if cross: trim[(i,e)]=max(cross)+(1.5 if rank[i]<=3 else 1)
        cm=[j for j,f,q in D if (j,f)!=(i,e) and abs(d[0]*q[1]-d[1]*q[0])>.45 and rank[j]<=3]
        if cm and lines[i].length>45 and not link[i]:
            s=trim[(i,e)]+2.6; p=shapely.get_coordinates(shapely.line_interpolate_point(lines[i],s if e==0 else lines[i].length-s))[0]
            inn = (not ow[i]) or e==1
            has=len(sig) and np.min(np.hypot(*(sig-NX[n]).T))<60
            zeb.append((*p,*d,half[i],1 if has else 0, 1 if inn else 0, ow[i]))
            if inn and has: 
                lf=np.array([-d[1],d[0]]); lf=lf  # right of 'away' = left of inbound
                props.append((2,*(p+lf*(half[i]+.8)+d*2.2),math.atan2(-d[0],-d[1]))); nsig+=1
            if inn and rank[i]<=2 and rng.random()<.8:
                rl=np.array([-d[1],d[0]]); sgn.append((3,*(p+rl*(half[i]+3.2)+d*22),math.atan2(-d[0],-d[1])))
props+=sgn
for c,_,g in inf:
    x,z=g.centroid.coords[0]
    k={'bus_stop':4,'water_tower':5,'power_tower':6}.get(c)
    if k and X0<x<X1 and Z0<z<Z1:
        yaw=0.
        if k==4:
            j=ta.nearest(shapely.Point(x,z)); l=lines[j]; s=l.project(shapely.Point(x,z)); a_=np.array(l.interpolate(s).coords[0]); b_=np.array(l.interpolate(min(l.length,s+1)).coords[0]); b_=b_ if np.hypot(*(b_-a_))>.01 else a_+[1,0]; d=(b_-a_)/np.hypot(*(b_-a_)); rr=np.array([-d[1],d[0]]); sd=1 if (np.array([x,z])-a_)@rr>0 else -1
            if ow[j]: sd=-1
            x,z=a_+rr*sd*(half[j]+2.6); yaw=math.atan2(rr[0]*sd,rr[1]*sd)
        props.append((k,x,z,yaw))
props=np.array(props); k=clear(props[:,1:3],.35,.3)|(props[:,0]<2); print('dropped on road',(~k).sum()); props=props[k]; print('props',C.Counter(props[:,0].astype(int).tolist()),'signal poles',nsig,'zebra',len(zeb))
# marking polylines: type 0 solid white edge, 1 dashed white lane, 2 solid yellow centre, 3 dashed white centre
marks=[]
def off(l,o): 
    if abs(o)<.01: return l
    q=shapely.offset_curve(l,-o,join_style='mitre',mitre_limit=2)      # +o = right in x-east/z-south
    return q
for i,r in enumerate(roads):
    if rank[i]>3: continue
    l=lines[i]; a_=trim.get((i,0),0); b_=trim.get((i,1),0); L=l.length
    if L-a_-b_<3: continue
    if a_ or b_: l=shapely.ops.substring(l,a_,L-b_)
    l=shapely.simplify(l,.03); h=half[i]; T_=[]
    if ow[i]:
        nl=max(1,round(2*h/3.3))
        if rank[i]<=2: T_+=[(0,-h+.3),(0,h-.3)]
        T_+=[(1,-h+2*h*k/nl) for k in range(1,nl)] if L>14 else []
    elif not link[i]:
        if rank[i]<=2: T_+=[(0,-h+.3),(0,h-.3),(2,0),]+([(1,-h/2),(1,h/2)] if h>6 else [])
        else: T_+=[(3,0)]
    for ty,o in T_:
        q=off(l,o)
        for g in getattr(q,'geoms',[q]):
            if not g.is_empty and g.length>1.5: marks.append((ty,shapely.get_coordinates(g)))
print('marks',len(marks),sum(len(m[1]) for m in marks))
pickle.dump(dict(trees=t,props=props,zebra=np.array(zeb,float),marks=marks),open(BK+'props.pkl','wb'))
