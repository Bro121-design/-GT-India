"""Landmarks outside the Capitol Complex. Models marked EN are built directly in metres east/north on the mapped footprint (heading 0)."""
from lib import *
from capitol import grid,lin
import os
C='buildingConcrete'; G='glass'; P='buildingPlaster'; B='buildingBrick'; RF='roof'; VC='vcol'
WH=srgb('#ece9df')
def inset(poly,d):
    n=len(poly); a=sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(poly,poly[1:]+poly[:1])); poly=poly if a>0 else poly[::-1]; o=[]
    for i in range(n):
        p0,p1,p2=(Vector((*poly[(i+k)%n],0)) for k in (-1,0,1)); a=(p1-p0).normalized(); b=(p2-p1).normalized(); na,nb=Vector((-a.y,a.x,0)),Vector((-b.y,b.x,0)); k=max(.35,1+na.dot(nb)); q=p1+(na+nb)*d/k; o.append((q.x,q.y))
    return o
def edges(poly): return [(Vector((*p,0)),Vector((*q,0))) for p,q in zip(poly,poly[1:]+poly[:1])]
def ccw(poly): return poly if sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(poly,poly[1:]+poly[:1]))>0 else poly[::-1]
def storeys(m,poly,z0,n,h,wall=C,rec=1.2,bay=4.5,slab=.35,para=1.0,verandah=False,z_base=-2.5,fin=.16):
    """generic modernist slab block on a real outline: recessed glazing, slab edges, fins at bay spacing, parapet"""
    poly=ccw(poly); inn=inset(poly,rec); 
    if z_base is not None: m.prism(inn,z_base,z0+.02,wall,top=False)
    m.prism(inn,z0,z0+n*h,G,top=False)
    for k in range(n+1):
        z=z0+k*h; top=k==n; m.prism(poly,z-slab/2,z+slab/2+(para if top else 0),wall,top=not top,bottom=k>0,topmat=wall)
    m.prism(inset(poly,.3),z0+n*h,z0+n*h+.25,RF,side=False)
    if para:
        i2=inset(poly,.28); z=z0+n*h+slab/2
        for (a,b),(c,d) in zip(edges(poly),edges(i2)): m.face([(a.x,a.y,z+para),(b.x,b.y,z+para),(d.x,d.y,z+para),(c.x,c.y,z+para)],wall); m.face([(d.x,d.y,z),(c.x,c.y,z),(c.x,c.y,z+para),(d.x,d.y,z+para)],wall)
    for a,b in edges(poly):
        L=(b-a).length; k=max(1,round(L/bay)); d=(b-a)/L; nrm=Vector((-d.y,d.x,0)); ang=math.atan2(d.y,d.x)
        for i in range(k):
            q=a+d*(L*(i+.0)/k)
            with m.push((q.x,q.y,0),rz=ang): m.box(-fin,.03,z0,fin,rec+.05,z0+n*h,wall,skip='bt')
def gandhi_bhawan():
    """three stone-clad petals swirling out of the pool (EN frame: tips at bearings 43, 170 and 288 deg)"""
    m=M(); m.lathe([(8.2,-2.5),(8.2,.35)],24,C,capt=True)
    for k,b in enumerate((43,170,288)):
        a=R(90-b)
        with m.push((-.2,.8,0),rz=a):                                      # local +x = towards the petal tip
            L=17.2; n=10
            def wall(s,out):
                def f(u,v):
                    x=1.2+(L-1.2)*u; w=(3.0+3.6*math.sin(math.pi*min(1,u*.86+.1))**1.1)*(1-.55*u**3); sw=1.9*u*u; top=5.4+5.6*u**1.6+(1.0 if s>0 else 0)*u; z=-1.2+(top+1.2)*v; fl=.9*max(0,v-.35)**1.5*(1 if u>.2 else u*5)
                    return (x+fl*.9*u,s*(w+fl)*out+sw,z)
                return f
            for s in (1,-1): m.surf(wall(s,1),n,5,P,flip=(s<0)==False); m.surf(wall(s,.9),n,5,P,flip=(s<0))
            A,Bk=wall(1,1),wall(-1,1)                                       # closed prow, butterfly roof, clerestory
            for j in range(5): q=[A(1,j/5),Bk(1,j/5),Bk(1,(j+1)/5),A(1,(j+1)/5)]; m.face(q[::-1],P)
            for i in range(n):
                u0,u1=i/n,(i+1)/n; mid=lambda u:(A(u,1)[0],(A(u,1)[1]+Bk(u,1)[1])/2,A(u,1)[2]-1.5-.6*u)
                for f in ([A(u0,1),A(u1,1),mid(u1),mid(u0)],[mid(u0),mid(u1),Bk(u1,1),Bk(u0,1)]): m.face(f[::-1],RF)
            for i in range(4): u=.2+i*.17; q=[A(u,.3),A(u+.07,.3),A(u+.07,.72),A(u,.72)]; o=.05; m.face([(x,y+o,z) for x,y,z in q][::-1],G)
    m.lathe([(3.4,.3),(3.4,8.6),(2.6,9.6)],6,P,smooth=False,capt=True); m.box(-22,-1.6,-2,-15,1.6,.35,C,skip='b')
    return m,dict(footprint=[33,33],height=12.0,frame='EN',in_water=True)
def student_centre():
    """drum with a helical ramp wrapped round it, cafe disc on top"""
    m=M(); r=10.6; H=14.2; n=48
    m.lathe([(r,-2.5),(r,H)],n,B); m.cyl((0,0,H),r+3.6,.55,n,C,capb=True); m.cyl((0,0,H+.55),r-1.5,3.0,32,G); m.cyl((0,0,H+3.55),r+.3,.5,32,C,capb=True); m.cyl((2,0,H+4),2.4,2.2,14,C)
    turns=2.6; N=104; ri,ro=r-.05,14.5; p=lambda i,rr,dz=0:(rr*math.cos(2*math.pi*turns*i/N),rr*math.sin(2*math.pi*turns*i/N),.1+(H-.3)*i/N+dz)
    m.raw([p(i,q) for i in range(N+1) for q in (ri,ro)],[(2*i,2*i+1,2*i+3,2*i+2) for i in range(N)],C,smooth=True); m.raw([p(i,q,-.35) for i in range(N+1) for q in (ri,ro)],[(2*i,2*i+2,2*i+3,2*i+1) for i in range(N)],C,smooth=True)
    for rr,fl in ((ro,0),(ro-.2,1)): F=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(N)]; m.raw([p(i,rr,d) for i in range(N+1) for d in (-.35,1.05)],[f[::-1] for f in F] if fl else F,C,smooth=True)
    m.raw([p(i,q,1.05) for i in range(N+1) for q in (ro-.2,ro)],[(2*i,2*i+1,2*i+3,2*i+2) for i in range(N)],C,smooth=True)
    for i in range(12):
        a=i/12*2*math.pi; m.push((14.1*math.cos(a),14.1*math.sin(a),0),rz=a); m.box(-.2,-.2,-2.5,.2,.2,H,C,skip='bt'); m.pop()
        for z in (3.2,7.6,11.4): b=a+.2; q=[(r+.04)*math.cos(b),(r+.04)*math.sin(b)]; m.push((q[0],q[1],z),rz=b-math.pi/2); m.box(-.7,-.04,0,.7,.03,1.7,G,skip='s'); m.pop()
    return m,dict(footprint=[29.4,29.4],height=20.2)
def museum():
    m=M(); X,Y=26.1,30.2; z1,z2=4.0,11.6
    m.box(-X+5,-Y+4,-2.5,X-5,Y-8,z1,G,skip='bt'); m.box(-X,-Y,z1,X,Y,z1+.5,C,skip='b'); m.face([(-X,-Y,z1),(-X,Y,z1),(X,Y,z1),(X,-Y,z1)],C)
    for x in lin(-X+.4,X-.4,8):
        for y in lin(-Y+.4,Y-.4,9):
            if abs(abs(x)-X+.4)<.1 or abs(abs(y)-Y+.4)<.1: m.box(x-.3,y-.3,-2.5,x+.3,y+.3,z1,C,skip='bt')
    for rz,W,D in ((0,X,Y),(math.pi,X,Y),(math.pi/2,Y,X),(-math.pi/2,Y,X)):
        with m.push(rz=rz):
            m.face([(W-.15,D-.15,z1+.5),(-W+.15,D-.15,z1+.5),(-W+.15,D-.15,z2),(W-.15,D-.15,z2)],B)
            for x in lin(-W,W,8): m.box(max(x-.22,-W),D-.15,z1+.5,min(x+.22,W),D+.06,z2,C,skip='sbt')
            m.box(-W,D-.6,z2,W,D+.1,z2+1.1,C,skip='b'); m.box(-W+7*.0-0+3,D-.14,z1+3.2,-W+6.2,D,z1+5.6,G,skip='s')
    with m.push((0,Y-.1,0)): m.box(-8,0,z1+.7,8,.1,z2-.4,G,skip='s'); [m.box(x-.12,.0,z1+.7,x+.12,1.1,z2-.4,C,skip='sbt') for x in lin(-8,8,8)]
    m.box(-X+.5,-Y+.5,z2,X-.5,Y-.5,z2+.05,RF,skip='bsewn')
    for y in lin(-Y+7,Y-7,4): m.xprism([(y-1.5,z2),(y+1.5,z2),(y+1.5,z2+1.2),(y-.4,z2+2.9),(y-1.5,z2+2.9)],-X+3,X-3,C); m.face([(X-4,y+1.0,z2+1.9),(-X+4,y+1.0,z2+1.9),(-X+4,y-.0,z2+2.7),(X-4,y-.0,z2+2.7)],G)
    q=[(29,-24),(43,-22),(47,-14),(45,-4),(38,1),(29,-1)]; m.prism(q,-2.5,lambda x,y:7.2+.16*(x-29)+.05*(y+12),P,topmat=RF); m.box(X,-14,0,30,-8,3.4,C,skip='b')
    return m,dict(footprint=[73,60.5],height=14.6)
def s17_block_module(arch=False):
    """one 5.26 m bay of the Sector 17 commercial blocks: ground-floor arcade, three recessed upper floors, 30 m deep; tile along x"""
    m=M(); w=5.26/2; D=15.0; f=(4.4,8.1,11.8,15.5)
    if arch: m.face([(-w,-D,f[0]-.22),(-w,D,f[0]-.22),(w,D,f[0]-.22),(w,-D,f[0]-.22)],C)          # soffit over the road, nothing below it
    else: m.box(-w,-D+3,-2.5,w,D-3.2,4.2,G,skip='btew'); m.box(-w,D-3.25,3.3,w,D-3.1,4.2,'sign_white',skip='sew',tint=(.85,.82,.74))
    for s in (1,-1):
        with m.push(rz=0 if s>0 else math.pi):
            m.box(-.32,D-.75,f[0] if arch else -2.5,.32,D-.1,f[3],C,skip='bt')
            m.face([(w,D-1.5,f[0]),(-w,D-1.5,f[0]),(-w,D-1.5,f[3]),(w,D-1.5,f[3])],G)
            for z in f: m.box(-w,D-1.6,z-.22,w,D,z+.22,C,skip='sew')
            for z in f[:3]: m.box(-w,D-.35,z+.22,w,D-.2,z+1.0,C,skip='bew'); m.box(-w,D-1.55,z+2.55,w,D-1.35,z+2.7,C,skip='sew')
            for x in (-1.32,1.32): m.box(x-.05,D-1.5,f[0],x+.05,D-1.38,f[3],C,skip='sbt')
            if not arch: m.face([(w,D-1.5,f[0]-.2),(w,D-3.2,f[0]-.2),(-w,D-3.2,f[0]-.2),(-w,D-1.5,f[0]-.2)][::-1],C)
    m.box(-w,-D,f[3]+.2,w,D,f[3]+.24,RF,skip='bsewn')
    for s in (1,-1): m.box(-w,s*D,f[3]+.2,w,s*(D-.25),f[3]+1.15,C,skip='bew')
    m.box(-1.2,-2,f[3]+.2,1.2,1.5,f[3]+2.4,P,skip='b')
    return m,dict(footprint=[5.26,30.0],height=18.0,tile_x=5.26)
def s17_block_arch():
    """the same bay carried over a road that passes under the block, 4.18 m clear"""
    return s17_block_module(True)
def s17_block_end():
    m=M(); D=15.0; m.box(-.2,-D,-2.5,.2,D,16.65,C,skip='b'); [m.box(.2,y-.6,z,.24,y+.6,z+1.5,G,skip='w') for y in (-9,-3,3,9) for z in (5.6,9.3,13)]; return m,dict(footprint=[.4,30],height=16.7)
def pool(m,r,n=32,mat=C,sx=1,sy=1,h=.6,rim=.5): m.lathe([(r,-1.5),(r,h),(r-rim,h),(r-rim,h-.35)],n,mat,crease=30,sx=sx,sy=sy); m.lathe([(r-rim,h-.22),(0,h-.22)],n,'water',smooth=False,sx=sx,sy=sy)
def jet(m,x,y,z,h,r,n=7,lean=(0,0)):
    m.push((x,y,z)); n=8 if r<.3 else 12
    m.lathe([(r*.55,0),(r*.4,h*.6),(r*.2,h)],n,'water_jet',ao=1); m.lathe([(0,h),(r*.9,h*.95),(r*1.7,h*.72),(r*2.5,h*.35),(r*3.1,0)][::-1],n,'water_jet',ao=1); m.pop()
def s17_fountain():
    m=M(); pool(m,11,40); m.lathe([(13.2,-1),(13.2,.18),(11,.18)],40,'sidewalk',crease=30); m.lathe([(4.2,.2),(4.2,1.1),(3.8,1.1),(3.8,.9)],28,C,crease=30); m.lathe([(3.8,1.0),(0,1.0)],28,'water',smooth=False)
    jet(m,0,0,1.0,8.5,.35,9)
    for i in range(16): a=i*math.pi/8; jet(m,7.6*math.cos(a),7.6*math.sin(a),.4,3.0,.13,6)
    for i in range(8): a=i*math.pi/4; jet(m,2.7*math.cos(a),2.7*math.sin(a),1.0,4.6,.16,6)
    return m,dict(footprint=[26.4,26.4],height=9.5)
def cinema(W,D,name,H=15.5,big=True):
    def f():
        m=M(); X,Y=W/2,D/2
        m.box(-X,-Y,-2.5,X,Y-6,H,P,skip='b',top=RF); m.box(-X,Y-6,4.6,X,Y,H,C,skip='t'); m.box(-X,Y-6,H-.02,X,Y,H,RF,skip='bsewn'); m.box(-X+1,Y-6.1,-2.5,X-1,Y-5.85,4.6,G,skip='bt')
        for x in lin(-X+.5,X-.5,6): m.box(x-.35,Y-.9,-2.5,x+.35,Y-.2,4.6,C,skip='bt')
        with m.push((0,Y,0)): grid(m,-X+1.2,X-1.2,5.6,H-1.4,.02,.9,lin(-X+1.2,X-1.2,12),(5.6,7.9,10.2,12.4,H-1.4),tv=.16,th=.2,glass=None)
        m.box(-X*.62,Y+.92,H-5.6,X*.62,Y+1.05,H-2.2,P); m.box(-X-.2,-Y-.2,H,X+.2,Y+.2,H+.9,C,skip='b',top=RF)
        with m.push((0,Y+1.06,H-5.0)): m.text(name,2.6,'paint_red',depth=.12,res=1)
        m.box(-X+2,Y,4.2,X-2,Y+2.6,4.5,C); m.box(-X*.55,-Y+4,H+.9,X*.55,Y-14,H+4.4,C,skip='b',top=RF)
        for s in (1,-1): [m.box(s*X,y,3,s*(X+.35),y+.35,H,C,skip='bt') for y in lin(-Y+2,Y-8,7)]
        return m,dict(footprint=[W,D],height=H+(4.4))
    return f
LAKE=[(11.1,-28.6),(17.7,-37.6),(26.2,-31.5),(19.2,-21.9),(26.9,-16.4),(-9.7,33.9),(-28.9,20.1),(-6.2,-11.2),(7.9,-1.0),(15.6,-11.6),(8.4,-16.8),(5.4,-12.7),(-2.9,-18.6),(6.7,-31.8)]
def lake_club():
    m=M(); storeys(m,LAKE,.3,1,4.0,wall=C,rec=1.6,bay=4,slab=.5,para=.7); p=ccw([(-22,18),(-9.6,27.5),(3,10.2),(-9.6,1)]); storeys(m,p,5.0,1,3.2,wall=P,rec=1.0,bay=3.4,slab=.35,para=.5,z_base=None)
    m.box(20,-14,-2,34,-2,.35,'sidewalk',skip='b'); return m,dict(footprint=[56,72],height=9.2,frame='EN')
def sukhna_promenade():
    """20 m tile. +y = lake. Walkway at z 0, stepped stone pitching down to z -4.5, parapet lamps"""
    m=M(); X=10; m.box(-X,-9,-.8,X,-.6,.06,'sidewalk',skip='bewn'); m.box(-X,-.9,-.3,X,-.45,.62,C,skip='bew'); m.box(-X,-9.4,-.8,X,-9,.22,C,skip='bew')
    for i in range(10): m.box(-X,-.45+i*.62,-6,X,-.45+(i+1)*.62,-i*.48-.02,C,skip='bsew')
    for x in (-5,5): m.lathe([(.12,.06),(.08,.5),(.05,3.4)],7,'metal') if False else m.cyl((x,-.68,.62),.06,3.2,7,'metal'); m.push((x,-.68,3.82)); m.lathe([(.05,0),(.22,.15),(.22,.38),(0,.5)],9,'lamp_glow'); m.pop()
    for x in (-7.5,2.5): m.box(x-1,-8.4,.06,x+1,-7.9,.5,C,skip='b')
    return m,dict(footprint=[20,16],height=4.4,tile_x=20,water_side='front (-z)')
def rock_wall():
    """Rock Garden: waterfall cliff, arched retaining wall and terrace for the mosaic figures"""
    m=M(); r=random.Random(9); 
    ns=lambda x,z:math.sin(x*.55+z*.9)*.55+math.sin(x*1.3-z*1.7+2)*.32+math.sin(x*2.9+z*2.3)*.2+math.sin(x*4.7-z*3.9)*.13
    def rockf(x0,x1,h,d,yb):
        def f(u,v): x=x0+(x1-x0)*u; e=math.sin(math.pi*u)**.45; return (x+ns(x+9,v*7)*.4,yb+d*(1-v**1.6)*e+ns(x,v*h)*.9*e-(.8 if v==1 else 0),-1+(h+1+ns(x,2)*.8)*v*(.35+.65*e))
        return f
    m.surf(rockf(-13,13,11.5,4.2,-7),34,13,'rock',smooth=True,crease=80,flip=True); m.surf(rockf(9,24,8,3.5,-7),20,9,'rock',smooth=True,crease=80,flip=True); m.surf(rockf(-24,-9,8.6,3.5,-7),20,9,'rock',smooth=True,crease=80,flip=True)
    m.box(-24,-15,-2,24,-7.4,6.8,'rock',skip='b',top='grass')
    f0=rockf(-13,13,11.5,4.2,-7)
    for x0,w in ((-3.4,2.4),(1.0,3.0),(5.2,1.1)):                                                      # falling water sheets
        m.surf(lambda u,v:((lambda p:(x0+w*(1-u)+.15*math.sin(v*9+u*5),p[1]+.45+.5*math.sin(math.pi*v),p[2]))(f0((x0+w*(1-u)+13)/26,1-v*.98))),4,9,'water_jet',flip=True,ao=1)
    m.box(-13,-1.6,-1,13,6.5,.35,C,skip='b'); m.face([(12.4,-1.6,.42),(12.4,5.9,.42),(-12.4,5.9,.42),(-12.4,-1.6,.42)],'water')
    for s in (1,-1):                                                                                    # arcades of the terrace walls
        for i in range(3):
            x0=s*(13.6+i*3.6) if s>0 else s*(13.6+i*3.6)-3.4; a=[(x0+.45,-1),(x0+.45,2.1)]+[(x0+1.7-1.25*math.cos(t),2.1+1.25*math.sin(t)) for t in lin(0,math.pi,8)[1:-1]]+[(x0+2.95,2.1),(x0+2.95,-1)]
            m.yprism([(x0,-1)]+a+[(x0+3.4,-1),(x0+3.4,4.2),(x0,4.2)],.4,1.0,'rock'); m.box(x0+.3,-.6,0,x0+3.1,-.5,3.6,'buildingPlaster',tint=(.25,.22,.2))
        m.box(s*13.4,-2.6,3.9,s*24.4,1.2,4.25,C); 
    m.box(-24,1.0,-1,-13.2,6.5,.3,'sidewalk',skip='b'); m.box(13.2,1.0,-1,24,6.5,.3,'sidewalk',skip='b')
    return m,dict(footprint=[48,21.5],height=12.5,_child=('rock_garden_figures',figures(),(0,0,0)))
FIG={'src':None}
def load_figure(path,flip=False,tris=620):
    """decimate a source mesh in Blender -> (V,F) 1.75 m tall, feet at z=0, facing +y"""
    d=np.load(path); V,F=d['v'],d['f']; me=bpy.data.meshes.new('f'); me.from_pydata(V.tolist(),[],F.tolist()); o=bpy.data.objects.new('f',me); bpy.context.scene.collection.objects.link(o)
    import bmesh; b=bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-5); left=set(b.verts); best=[]                              # keep the largest shell
    while left:
        st=[left.pop()]; comp=list(st)
        while st:
            for e in st.pop().link_edges:
                for w in e.verts:
                    if w in left: left.discard(w); st.append(w); comp.append(w)
        if len(comp)>len(best): best=comp
    k=set(best); bmesh.ops.delete(b,geom=[v for v in b.verts if v not in k],context='VERTS'); b.to_mesh(me); b.free()
    q=o.modifiers.new('d','DECIMATE'); q.ratio=min(1,tris/len(me.polygons)); bpy.context.view_layer.update(); e=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    V=np.array([tuple(v.co) for v in e.vertices]); F=[tuple(p.vertices) for p in e.polygons]; bpy.data.objects.remove(o)
    if flip: V=np.stack([V[:,0],-V[:,2],V[:,1]],1)                                              # model space is y up, front +z -> z up, front -y
    V[:,:2]*=-1; V-= [*(V[:,:2].max(0)+V[:,:2].min(0))/2,V[:,2].min()]; V*=1.75/V[:,2].max()
    c=V[[i for f in F for i in f[:3]]].reshape(-1,3,3); vol=np.einsum('ij,ij->i',c[:,0],np.cross(c[:,1],c[:,2])).sum(); return V,[f if vol>0 else f[::-1] for f in F]
def figures():
    """ranks of mosaic figures: one organic mesh, banded ceramic colours that change from figure to figure"""
    m=M(); V,F=load_figure(*FIG['src']); r=random.Random(4); pal=[srgb(c) for c in ('#e6e0d2','#2c5f8c','#a83a26','#2f7a52','#d8a32c','#3a3f46','#c9b48a','#7a4a78')]
    for s in (1,-1):
        for row,(y,z,n) in enumerate(((4.4,.3,5),(2.6,.3,5),(-.3,4.25,5))):
            for i in range(n):
                x=s*(14.4+i*2.1+.5*(row%2)); b=[pal[0],r.choice(pal),pal[0] if i%2 else r.choice(pal),r.choice(pal),srgb('#b98a62'),srgb('#9c4a2c')]
                def tint(f):
                    zz=sum(V[k][2] for k in f)/len(f)/1.75; c=b[0] if zz<.12 else b[1] if zz<.24 else b[2] if zz<.4 else b[3] if zz<.56 else b[4] if zz<.74 else b[5]; q=r.uniform(.72,1.05); return tuple(min(1,k*q) for k in c)
                with m.push((x,y,z),rz=r.uniform(-.12,.12)): m.raw([tuple(v) for v in V],F,'mosaic',smooth=True,tint=[tint(f) for f in F],crease=60)
    return m
ELANTE=[(-9.4,99.3),(-34.6,104.6),(-144.9,27.7),(-87.6,-38.1),(-64.8,-20.1),(-54.7,-31.6),(-23.3,-4.4),(106.8,-105.1),(145.9,-42.8),(14.7,99.4)]
def elante():
    m=M(); mall=ccw([(-14,84),(-52,58),(-16,10),(104,-88),(131,-44),(16,82)]); storeys(m,mall,.3,1,5.2,wall=P,rec=2.2,bay=9,slab=.6,para=0,fin=.35)
    p=ccw(mall); m.prism(p,5.8,24.5,P,bottom=True,topmat=RF); m.prism(inset(p,-.5),24.2,25.6,'metal',top=False); m.prism(inset(p,1),25.5,25.6,RF,side=False)
    for a,b in edges(p):
        L=(b-a).length; d=(b-a)/L; ang=math.atan2(d.y,d.x); mid=(a+b)/2
        with m.push((mid.x,mid.y,0),rz=ang+math.pi):
            for x,w,z0,z1,mt in ((-L*.28,L*.2,8,21,G),(L*.12,L*.26,8,14,'vcol'),(L*.12,L*.26,15.2,21,G)): m.box(x-w/2,0,z0,x+w/2,.45,z1,mt,skip='s',tint=srgb('#7d2f2a') if mt=='vcol' else None)
            for i in range(int(L/12)): x=-L/2+6+i*12; m.box(x-.08,0,5.9,x+.08,.18,24.2,'metal',skip='sbt')
    # glazed corner atrium with the sign, office tower and hotel on the western arm
    with m.push((-30,30,0),rz=R(53)): m.lathe([(13,0),(13,27),(12,28)],24,G,crease=30,capt=True); [m.lathe([(13.2,z),(13.2,z+.35)],24,P) for z in (9,18,26.4)]; [m.box(13.2*math.cos(a)-.09,13.2*math.sin(a)-.09,0,13.2*math.cos(a)+.09,13.2*math.sin(a)+.09,27,P,skip='bt') for a in lin(0,2*math.pi,24)[:-1]]
    with m.push((-24,24,20.2),rz=R(233)-math.pi/2): m.push((0,14,0)); m.text('ELANTE',3.4,'sign_white',depth=.2,res=1); m.pop()
    storeys(m,[(-138,28),(-100,-16),(-74,4),(-112,48)],.3,9,4.0,wall=P,rec=.5,bay=5,slab=.9,para=1.2,fin=.2); storeys(m,[(-104,54),(-72,16),(-54,30),(-86,68)],.3,11,3.7,wall='buildingConcrete',rec=.6,bay=4.2,slab=.8,para=1.4,fin=.25)
    for x,y,w,d,h in ((30,20,16,10,3.4),(60,-20,12,14,3),(90,-50,14,10,3.6),(8,50,10,8,3)): m.push((x,y,24.5),rz=R(-39)); m.box(-w/2,-d/2,0,w/2,d/2,h,'metal',skip='b'); m.pop()
    return m,dict(footprint=[290,210],height=46,frame='EN',polygon=ELANTE)
def railway_station():
    m=M(); X=25.2; Y=9.5
    m.box(-X,-Y,-2.5,X,Y-2.5,9.4,P,skip='b',top=RF); m.box(-X-.4,-Y-.4,9.4,X+.4,Y+.6,10.6,C); m.box(-7.5,-Y+2,9.4,7.5,Y+1.4,14.6,P,top=RF); m.box(-8.2,-Y+1.6,14.6,8.2,Y+2.2,15.4,C)
    for x in lin(-X+.6,X-.6,14): m.box(x-.3,Y-.6,-2.5,x+.3,Y+.3,9.4,C,skip='bt')
    m.face([(X-1,Y-2.45,.6),(-X+1,Y-2.45,.6),(-X+1,Y-2.45,3.6),(X-1,Y-2.45,3.6)],G); m.face([(X-1,Y-2.45,5.4),(-X+1,Y-2.45,5.4),(-X+1,Y-2.45,8.2),(X-1,Y-2.45,8.2)],G); m.box(-X,Y-2.6,4.2,X,Y+.35,4.7,C,skip='s')
    m.box(-9,Y+.3,4.4,9,Y+7.5,4.9,C); [m.box(x-.3,Y+6.4,-2.5,x+.3,Y+7,4.4,C,skip='bt') for x in (-8,0,8)]
    m.box(-6.5,Y+1.42,10.9,6.5,Y+1.5,14.0,'sign_blue',skip='s')
    with m.push((0,Y+1.52,11.6)): m.text('CHANDIGARH',1.75,'sign_white',depth=.05,res=1)
    m.lathe([(4.4,-2.5),(4.4,9.4)],20,P,off=0,a0=R(-90),a1=R(90)) if False else m.cyl((X-1,-1,-2.5),5.4,12.1,24,P)
    for x in lin(-52,52,13): m.box(x-.12,-Y-6.4,-.4,x+.12,-Y-6.1,4.6,'metal',skip='bt'); m.beam((x,-Y-11,5.3),(x,-Y-1,4.6),.12,.25,'metal')
    m.xprism([(-Y-11.3,5.4),(-Y-6.2,4.75),(-Y-.6,5.2),(-Y-.6,5.32),(-Y-6.2,4.87),(-Y-11.3,5.52)],-55,55,'metal'); m.box(-55,-Y-10.6,-2.5,55,-Y,.7,'sidewalk',skip='b')
    return m,dict(footprint=[50.4,23.2],height=15.4)
def pca_stadium():
    m=M(); n=48; a0,a1=R(90+13),R(90-9+360)                                   # gap at the front (bearing 10)
    m.lathe([(76,-2),(76,1.4),(77.5,1.4),(80,2.4),(88,6.4)],n,C,a0=a0,a1=a1,smooth=False,inside=True); 
    for k in range(9): r=77.5+k*1.2; z=1.4+k*.56; m.lathe([(r,z),(r+1.2,z),(r+1.2,z+.56)],n,'vcol',a0=a0,a1=a1,smooth=False,inside=True,tint=[srgb('#27528c'),srgb('#cfd3d6'),srgb('#b63a2a')][(k//3)%3])
    m.lathe([(89,5.6),(89,8.6)],n,C,a0=a0,a1=a1,smooth=False,inside=True); 
    for k in range(10): r=90+k*1.35; z=8.6+k*.85; m.lathe([(r,z),(r+1.35,z),(r+1.35,z+.85)],n,'vcol',a0=a0,a1=a1,smooth=False,inside=True,tint=[srgb('#cfd3d6'),srgb('#27528c')][(k//5)%2])
    m.lathe([(104,-2.5),(104,18.6),(103.5,18.6)],n,P,a0=a0,a1=a1,smooth=False)
    for i in range(49): a=a0+(a1-a0)*i/48; m.push((104*math.cos(a),104*math.sin(a),0),rz=a); m.box(-.2,-.4,-2.5,1.6,.4,18.6,C,skip='bw'); m.pop()
    for z in (4.6,9.2): m.lathe([(104.03,z+.8),(104.03,z+3.2)],n,G,a0=a0,a1=a1,smooth=False)
    m.lathe([(104.5,22.0),(88,24.5)],30,'metal',a0=R(200),a1=R(340),smooth=False); m.lathe([(104.5,21.7),(88,24.2)],30,'metal',a0=R(200),a1=R(340),smooth=False,inside=True)          # cantilever roof over the pavilion end
    for i in range(16): a=R(200)+R(140)*i/15; m.beam((104*math.cos(a),104*math.sin(a),18),(89*math.cos(a),89*math.sin(a),24.1),.25,.4,'metal')
    for a in (a0,a1): m.push(rz=a); m.xprism([(0,0),(1,0),(1,1),(0,1)],0,.01,C) if False else m.yprism([(76,-2),(104,-2),(104,18.6),(103.5,18),(90,8.6),(89,8.6),(88,6.4),(76,1.4)],-.15,.15,C); m.pop()
    for i in range(16):                                                        # Mohali's trademark: sixteen shorter masts, kept low for the airport next door
        a=a0+(a1-a0)*(i+.5)/16; c,s=math.cos(a),math.sin(a); m.tube([(107.5*c,107.5*s,-2),(107.5*c,107.5*s,33)],[.55,.3],7,'metal')
        with m.push((107*c,107*s,34.6),rz=a+math.pi/2,rx=R(14)):
            m.box(-2.6,-.15,-1.9,2.6,.15,1.9,'metal')
            for x in lin(-2.0,2.0,4):
                for z in (-1.2,0,1.2): m.cbox((x,.2,z),(.7,.1,.7),'lamp_glow',skip='s')
    m.box(-1.6,-10.5,-.6,1.6,10.5,.07,'vcol',skip='b',tint=srgb('#c4a878'))
    return m,dict(footprint=[215,215],height=36.6)
def rose_fountain():
    m=M(); pool(m,16.6,40,sx=1,sy=1.32,h=.55); m.lathe([(18.4,-1),(18.4,.12),(16.4,.12)],40,'sidewalk',crease=30,sy=1.3)
    jet(m,0,0,.3,13,.4,9)
    for i in range(14): a=i/14*6.283; jet(m,10*math.cos(a),13.4*math.sin(a),.3,3.2,.14,6)
    for i in range(8): a=i*.785; jet(m,4*math.cos(a),5.4*math.sin(a),.3,6,.2,6)
    return m,dict(footprint=[36.8,47.8],height=13.3)
ISBT=[(-37.9,164.2),(-65.8,143.8),(-49.1,121.0),(-126.1,65.0),(-109.7,42.6),(-58.9,79.6),(-15.6,20.6),(-65.5,-15.6),(-12.4,-87.9),(60.4,-35.0),(110.1,-102.6),(72.9,-129.7),(106.9,-176.0),(127.9,-160.7),(103.4,-127.3),(130.9,-107.4),(47.0,6.8),(30.9,-4.9),(-0.1,37.3),(7.2,42.6),(-43.3,111.3),(-14.4,132.3)]
def isbt17():
    m=M(); p=ccw(ISBT); hall=ccw([(-15.6,20.6),(-65.5,-15.6),(-12.4,-87.9),(60.4,-35.0),(30.9,-4.9),(-.1,37.3)])
    m.prism(p,6.0,7.1,C,bottom=True,topmat=RF); q=inset(p,3)                                          # platform canopies on columns
    for a,b in edges(q):
        L=(b-a).length; k=max(1,round(L/8)); 
        for i in range(k): v=a+(b-a)*(i/k); m.box(v.x-.32,v.y-.32,-2.5,v.x+.32,v.y+.32,6.0,C,skip='bt')
    storeys(m,inset(hall,1.5),.3,3,4.2,wall=C,rec=1.6,bay=5,slab=.45,para=1.1)
    ax=Vector((72.8,52.9,0)).normalized(); 
    for i in range(5): m.push((-26+i*11.5*ax.x+8,-44+i*11.5*ax.y+6,14.5),rz=math.atan2(ax.y,ax.x)); m.xprism([(-22,0),(22,0),(22,1.0),(-22,2.6)],-2.6,2.6,C); m.pop()
    for (x,y),L in (((-88,72),0),((-25,75),0),((92,-55),0)): m.push((x,y,7.1),rz=R(36)); m.box(-6,-4,0,6,4,3.2,P,skip='b',top=RF); m.pop()
    with m.push((-39,-52,7.9),rz=R(126.3)): m.box(-15,.3,0,15,.5,2.6,'sign_blue') ; m.push((0,.52,.5)); m.text('ISBT  SECTOR 17',2.0,'sign_white',depth=.04,res=1); m.pop()
    return m,dict(footprint=[257,340],height=17.5,frame='EN',polygon=ISBT)
MATS['rock']=(srgb('#8d8171'),.95,0,{})
