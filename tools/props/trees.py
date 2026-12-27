"""Six avenue species + shrub. LOD0 1.5-3.5k tris, LOD1 about 200, LOD2 two crossed billboards (atlas cell baked from LOD0)."""
from lib import *
def cell_uv(i,mir=False,sub=(0,0,1,1)):
    x,y=(i%4)/4,(i//4)/2; w,h=1/4,1/2; e=.004; u0,v0,u1,v1=x+e+(w-2*e)*sub[0],y+e*2+(h-4*e)*sub[1],x+e+(w-2*e)*sub[2],y+e*2+(h-4*e)*sub[3]
    if mir: u0,u1=u1,u0
    return [(u0,v1),(u1,v1),(u1,v0),(u0,v0)]                 # bl br tr tl, v down as in glTF
def basis(n,roll):
    n=n.normalized(); a=(Vector((0,0,1)) if abs(n.z)<.95 else Vector((1,0,0))).cross(n).normalized(); b=n.cross(a); return a*math.cos(roll)+b*math.sin(roll),b*math.cos(roll)-a*math.sin(roll)
class Tree:
    def __init__(s,seed): s.m=M(); s.r=random.Random(seed); s.blobs=[]
    def limb(s,p,rad,n=5,tint=(1,1,1),caps=False): s.m.tube(p,rad,n,'bark',caps=caps,tint=tint)
    def path(s,a,b,sag=.12,n=4,j=.05):
        a,b=Vector(a),Vector(b); L=(b-a).length; d=Vector((s.r.uniform(-1,1),s.r.uniform(-1,1),0))*j*L
        return [tuple(a.lerp(b,t)+Vector((0,0,sag*L*math.sin(math.pi*t)))+d*math.sin(math.pi*t)) for t in (i/n for i in range(n+1))]
    def card(s,p,face,size,cell,mat,nrm,ao,roll=None,tint=None,hang=False,asp=1):
        r=s.r; face=Vector(face)
        if hang:                                             # vertical card, sprite top at the attachment
            f=Vector((face.x,face.y,.0001)).normalized(); a=Vector((0,0,1)).cross(f); b=Vector((0,0,1))
        else: a,b=basis(face,r.uniform(-.5,.5) if roll is None else roll)
        p=Vector(p); h=size/2; k=[p-a*h*asp-b*h,p+a*h*asp-b*h,p+a*h*asp+b*h,p-a*h*asp+b*h]; v=r.uniform(.86,1.1); t=tuple(min(1,q*v) for q in (tint or (1,1,1)))
        s.m.raw([tuple(q) for q in k],[(0,1,2,3)],mat,uv=[cell_uv(cell,r.random()<.5)],nrm=[[tuple((Vector(nrm)*1.0+(q-p).normalized()*.55).normalized()) for q in k]],ao=ao,tint=t)
    def foliage(s,blobs,n,size,cell,mat='treeLeaf',hang=False,centre=None,sel=None,tint=None,jit=.35,inner=.12,frac=None):
        """scatter cards over ellipsoid blobs [(c,(rx,ry,rz))]; hidden inside cards are skipped"""
        r=s.r; W=[b[1][0]*b[1][1]+b[1][0]*b[1][2] for b in blobs]; T=sum(W); lo=min(b[0][2]-b[1][2] for b in blobs); hi=max(b[0][2]+b[1][2] for b in blobs); cc=Vector(centre or (0,0,(lo+hi)/2))
        for b,w in zip(blobs,W):
            c,rad=Vector(b[0]),b[1]; k=max(1,round(n*w/T)); g=0
            for i in range(k*3):
                if g>=k: break
                u=(i+.5)/(k*1.25)%1; z=1-2*u; ph=i*2.39996+c.x; q=math.sqrt(max(0,1-z*z)); d=Vector((q*math.cos(ph),q*math.sin(ph),z)); rr=1-(r.random()**2)*jit
                if r.random()<inner: rr*=.6
                p=c+Vector((d.x*rad[0],d.y*rad[1],d.z*rad[2]))*rr
                if any(o is not b and sum(((p[j]-o[0][j])/(o[1][j]*.8))**2 for j in range(3))<1 for o in blobs) and r.random()<.85: g+=.35; continue
                if sel and not sel(p,d): g+=.5; continue
                out=(p-cc); out.z*=1.2; out=out.normalized() if out.length>.01 else Vector((0,0,1)); nr=(d*.55+out*.6+Vector((0,0,.35))).normalized(); hh=(p.z-lo)/max(.1,hi-lo)
                ao=min(1,(.46+.42*hh+.2*max(0,d.z)+.08*max(0,out.dot(d)))*(.62 if rr<.62 else 1)); f=(d+Vector((r.uniform(-1,1),r.uniform(-1,1),r.uniform(-.6,1)))*.55)
                s.card(p,f,size*r.uniform(.8,1.2),cell,mat,nr,ao,hang=hang,tint=tint); g+=1
def broadleaf(seed,H,CR,trunk,tr,cell,n0,sz,flat=.8,limbs=5,low=.42,flower=None,barkt=(1,1,1),lean=.06,hang=False):
    """rounded / umbrella crowns: limbs go to a ring of blobs plus a crown top"""
    def build(lod):
        t=Tree(seed); r=t.r; blobs=[]; m=t.m; top=(r.uniform(-1,1)*lean*trunk*2,r.uniform(-1,1)*lean*trunk*2,trunk)
        for i in range(limbs):
            a=i/limbs*2*math.pi+r.uniform(-.3,.3); d=CR*r.uniform(.5,.62); br=CR*r.uniform(.42,.54); z=H*(low+.16+r.uniform(-.05,.1)); blobs.append(((d*math.cos(a),d*math.sin(a),z),(br,br,br*flat)))
        br=CR*.6; blobs.append(((r.uniform(-.1,.1)*CR,r.uniform(-.1,.1)*CR,H-br*flat*.95),(br,br,br*flat)))
        for i in range(limbs-1): a=(i+.5)/(limbs-1)*2*math.pi+r.uniform(-.3,.3); br=CR*r.uniform(.34,.42); blobs.append(((CR*.42*math.cos(a),CR*.42*math.sin(a),H*(low+.38)-(1-flat)*2),(br,br,br*flat)))
        ns=9 if lod==0 else 5
        if lod==0: t.limb([(0,0,-.5),(0,0,.0),(top[0]*.1,top[1]*.1,.5),(top[0]*.5,top[1]*.5,trunk*.55),top],[tr*1.75,tr*1.6,tr*1.08,tr*.95,tr*.86],ns,barkt)
        else: t.limb([(0,0,-.5),(top[0]*.3,top[1]*.3,.6),top],[tr*1.6,tr,tr*.8],ns,barkt)
        for i,(c,rad) in enumerate(blobs):
            if lod and i>=limbs: break
            e=(c[0]*.95,c[1]*.95,c[2]+rad[2]*.15); rr=tr*(.5 if i<limbs else .36); p=t.path(top,e,sag=-.05,n=4 if lod==0 else 1); t.limb([(top[0],top[1],top[2]-.25)]+p[1:],[rr*1.1,rr*.85,rr*.62,rr*.42,rr*.2] if lod==0 else [rr,rr*.3],5 if lod==0 else 3,barkt)
            if lod==0:
                for j in range(3): a=r.uniform(0,6.28); q=p[2+j%2]; t.limb(t.path(q,(c[0]+rad[0]*.75*math.cos(a),c[1]+rad[1]*.75*math.sin(a),c[2]+rad[2]*r.uniform(-.2,.5)),sag=.05,n=2),[rr*.42,rr*.28,rr*.1],3,barkt)
        N,Z=(n0,sz) if lod==0 else (72,sz*2.6)
        if flower:
            mat,fc,share,sel=flower; t.foliage(blobs,N*(1-share),Z,cell,inner=.12 if lod==0 else 0); t.foliage([(c,tuple(q*1.05 for q in rad)) for c,rad in blobs],N*share,Z*1.02,fc,mat,hang=(fc==7),sel=sel,inner=0)
        else: t.foliage(blobs,N,Z,cell,inner=.12 if lod==0 else 0,hang=hang)
        return m
    return build
neem=broadleaf(3,12.5,5.6,3.1,.27,0,1050,1.75,flat=.82,limbs=6,low=.4)
peepal=broadleaf(8,15,7.0,3.0,.5,1,1250,1.95,flat=.86,limbs=7,low=.36,barkt=(1.0,.98,.95))
gulmohar=broadleaf(5,9.2,6.4,2.7,.26,2,900,1.9,flat=.42,limbs=6,low=.5,flower=('flower_red',6,.56,lambda p,d:d.z>-.15),barkt=(1,.95,.88))
amaltas=broadleaf(11,9.4,3.7,2.9,.17,3,820,1.5,flat=.95,limbs=5,low=.36,flower=('flower_yellow',7,.52,None),barkt=(1,.95,.88))
def eucalyptus(lod):
    t=Tree(21); r=t.r; H=23; blobs=[]; bk=(1,1,.98); tk=[(0,0,-.5),(.05,.05,3),(.3,.1,8),(.15,.35,13),(.35,.2,18),(.3,.2,21.5)]
    W=(1.75,1.7,1.6)                                                 # pale peeling bark via tint (clamped at 1 in the colour, so keep the base light)
    if lod==0: t.limb(tk,[.34,.27,.21,.16,.09,.03],8,bk)
    else: t.limb([tk[0],tk[2],tk[5]],[.32,.2,.03],4,bk)
    for i in range(15):
        a=i*2.4+r.uniform(-.3,.3); z=8.2+i*.98; k=min(4,int((z-3)/5)+1); d=(2.5-.11*i)*r.uniform(.8,1.15); s0=(.2,.2,z-1.9); c=(d*math.cos(a),d*math.sin(a),z+.9); br=r.uniform(1.05,1.5)*(1-.025*i); blobs.append((c,(br,br,br*1.25)))
        if lod==0: t.limb(t.path(s0,c,sag=-.05,n=3),[.075,.055,.035,.015],4,bk)
    t.foliage(blobs,980 if lod==0 else 78,1.5 if lod==0 else 3.3,4,hang=True,inner=.15 if lod==0 else 0,jit=.6); return t.m
def palm(lod):
    t=Tree(31); r=t.r; m=t.m; H=9.5; tk=[(0,0,-.4),(0,0,.5),(.12,.02,3),(.2,.1,6),(.18,.15,H)]
    if lod==0:
        pts=[]; rad=[]
        for i in range(17): z=-.3+i*(H+.3)/16; pts.append((.2*math.sin(z/9),.1*math.sin(z/7),z)); rad.append((.33 if z<.6 else .25-.004*z)*(1.0+.06*(i%2)))
        t.limb(pts,rad,8,(1,.98,.92)); m.tube([(pts[-1][0],pts[-1][1],H-.1),(pts[-1][0],pts[-1][1],H+1.1)],[.2,.12],7,'treeLeaf',tint=(.75,.9,.5),uv=None)
    else: t.limb([(0,0,-.4),(.2,.1,H+.5)],[.3,.2],5,(1,.98,.92))
    N=22 if lod==0 else 11; sg=6 if lod==0 else 3; top=Vector((.19,.12,H+.7 if lod==0 else H+.5))
    for i in range(N):
        a=i*2.39996; e=(1.15-1.65*(i/N)); L=3.7*r.uniform(.9,1.1); d=Vector((math.cos(a),math.sin(a),0)); s=Vector((-d.y,d.x,0)); P=[]; p=top.copy(); el=e; q=L/sg
        for j in range(sg+1): P.append((p.copy(),el)); p=p+(d*math.cos(el)+Vector((0,0,math.sin(el))))*q; el-=(1.75 if e>0 else 1.0)/sg
        x0,y0=.25+.004,.5+.008; w,h=.25-.008,.5-.016; cw=1.05 if lod==0 else 1.2
        for side in (1,-1):
            for j in range(sg):
                (A,ea),(B,eb)=P[j],P[j+1]; dr=lambda e_:(s*side*math.cos(.45)-Vector((0,0,math.sin(.45)))*.8)*cw; Va,Vb=A+dr(ea),B+dr(eb); u0,u1=x0+w*j/sg,x0+w*(j+1)/sg; v=y0+h/2; vv=y0+h*(.98 if side>0 else .02)
                f=[tuple(A),tuple(B),tuple(Vb),tuple(Va)]; uv=[(u0,v),(u1,v),(u1,vv),(u0,vv)]; up=(Vector((0,0,1))+d*.35+s*side*.25).normalized(); ao=.72+.28*max(0,min(1,(e+.6)/1.4))
                if (Vector(f[1])-Vector(f[0])).cross(Vector(f[2])-Vector(f[0])).dot(up)<0: f=f[::-1]; uv=uv[::-1]
                m.raw(f,[(0,1,2,3)],'treeLeaf',uv=[uv],nrm=[[tuple(up)]*4],ao=ao,tint=(1,1,1) if e>-.35 else (.95,.82,.5))
    return m
def shrub(lod):
    t=Tree(41); b=[((0,0,.75),(.95,.95,.75)),((.55,.3,.55),(.6,.6,.5)),((-.5,.35,.6),(.6,.6,.55)),((.0,-.55,.55),(.62,.62,.52))]
    t.foliage(b,150 if lod==0 else 22,.62 if lod==0 else 1.35,3,inner=0); return t.m
SPECIES=['neem','peepal','gulmohar','amaltas','eucalyptus','palm','shrub']
BUILD=dict(neem=neem,peepal=peepal,gulmohar=gulmohar,amaltas=amaltas,eucalyptus=eucalyptus,palm=palm,shrub=shrub)
def bounds(pr): P=np.concatenate([p['p'] for p in pr.values()]); return P.min(0),P.max(0)
def bake_billboards(built,leaves,out,tmp):
    """orthographic unlit-ish views of every LOD0, packed in a 1024x512 atlas; returns species -> (half width, z0, z1)"""
    size={}
    for i,sp in enumerate(SPECIES):
        reset(); lo,hi=bounds(built[sp]); hw=max(-lo[0],hi[0])*1.02; z1=hi[1]*1.01; z0=-.25; size[sp]=(float(hw),float(z0),float(z1)); to_bpy(sp,built[sp],images=[leaves]); stage(sun=(R(35),0,R(20)),ground=None,strength=1.9)
        bpy.context.scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1); bpy.context.scene.world.node_tree.nodes['Background'].inputs[1].default_value=.72
        S=max(2*hw,z1-z0); sc=bpy.context.scene; sc.render.pixel_aspect_x=1; W=2*hw; Hh=z1-z0; rx,ry=(round(512*W/S),round(512*Hh/S)); shoot(f'{tmp}/bb_{sp}.png',(0,60,(z0+z1)/2),(0,0,(z0+z1)/2),res=(rx//2*2,ry//2*2),spp=12,transparent=True,ortho=S)
    return size
def billboard(i,hw,z0,z1):
    m=M(); uv=cell_uv(i)
    for rz in (0,math.pi/2,math.pi,-math.pi/2):
        with m.push(rz=rz):
            n=[(-.45,.55,.45),(.45,.55,.45),(.4,.5,.85),(-.4,.5,.85)]; V=[(hw,0,z0),(-hw,0,z0),(-hw,0,z1),(hw,0,z1)]
            m.raw(V,[(0,1,2,3)],'treeBillboard',uv=[uv],nrm=[[tuple(Vector((-q[0],q[1],q[2])).normalized()) for q in n]],ao=1)
    return m
