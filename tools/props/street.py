"""Street furniture. +y = towards the road / the driver who reads it."""
from lib import *
ME='metal'; C='buildingConcrete'; VC='vcol'
GAL=srgb('#8d9294'); BLK=srgb('#1b1c1d'); W=srgb('#eeeeea'); YL=srgb('#e8b21d'); GN=srgb('#0c6a3b'); RD=srgb('#b52a1c'); GY=srgb('#5a5d60')
def lin(a,b,n): return [a+(b-a)*i/n for i in range(n+1)]
def lamp(arms,H,reach,lod=0):
    m=M(); n=8 if lod==0 else 4
    m.lathe([(.11,-.3),(.11,.0),(.095,1.1),(.09,1.1),(.045,H)],n,ME)
    if lod==0: m.box(-.2,-.2,-.3,.2,.2,.1,C,skip='b'); m.box(-.05,.085,.5,.05,.115,.85,VC,tint=GY)
    for s in ((1,-1) if arms==2 else (1,)):
        P=[(0,0,H-.35),(0,s*reach*.3,H+.35),(0,s*reach,H+.62)] if lod==0 else [(0,0,H-.3),(0,s*reach,H+.6)]
        m.tube(P,.032,5 if lod==0 else 3,ME); y=s*(reach+.28)
        m.box(-.13,y-.36,H+.56,.13,y+.36,H+.66,ME,skip='' if lod==0 else 's'); m.box(-.1,y-.3,H+.545,.1,y+.3,H+.565,'lamp_glow',skip='t')
    return m
def signal(lod=0):
    """Indian style: black-and-yellow banded post, primary head at eye level and a cantilever arm with a second head over the lane"""
    m=M(); n=8 if lod==0 else 5
    for i in range(6): m.lathe([(.085,i*.4),(.085,i*.4+.4)],n,VC,tint=YL if i%2 else BLK)
    m.lathe([(.075,2.4),(.065,6.0)],n,VC,capt=True,tint=GAL); m.tube([(0,0,5.6),(1.2,0,5.95),(4.3,0,6.0)] if lod==0 else [(0,0,5.6),(4.3,0,6.0)],[.06,.055,.045] if lod==0 else [.06,.045],5 if lod==0 else 3,VC,tint=GAL)
    if lod==0: m.box(-.22,-.22,-.2,.22,.22,.12,C,skip='b')
    def head(x,z,board=True):
        if board: m.box(x-.32,-.03,z-.62,x+.32,.0,z+.62,VC,tint=BLK); 
        if board and lod==0:
            for a,b,c,d in ((-.32,-.62,.32,-.58),(-.32,.58,.32,.62),(-.32,-.58,-.285,.58),(.285,-.58,.32,.58)): m.face([(x+c,.005,z+b),(x+a,.005,z+b),(x+a,.005,z+d),(x+c,.005,z+d)],VC,tint=W)
        m.box(x-.17,0,z-.52,x+.17,.2,z+.52,VC,tint=BLK,skip='s')
        for k,c in enumerate(('signal_green','signal_amber','signal_red')):
            zz=z-.34+k*.34; N=10 if lod==0 else 6; m.raw([(x+.125*math.cos(a),.21,zz+.125*math.sin(a)) for a in lin(0,2*math.pi,N)[:-1]],[tuple(range(N))[::-1]],c,ao=1)
            if lod==0: m.surf(lambda u,v:(x+.14*math.cos(R(-10)+R(200)*u),.2+.17*v,zz+.14*math.sin(R(-10)+R(200)*u)),6,1,VC,double=True,tint=BLK)
    head(.28,3.1); head(4.0,5.6); head(2.3,5.52,False) if lod==0 else None
    return m
def sign_face(m,x0,z0,x1,z1,y,mat='sign_face'): m.raw([(x1,y,z0),(x0,y,z0),(x0,y,z1),(x1,y,z1)],[(0,1,2,3)],mat,uv=[[(0,1),(1,1),(1,0),(0,0)]],ao=1)
def sector_sign(lod=0):
    """low concrete slab with a green enamel panel; the number area is a UV'd quad (material sign_face) for a runtime canvas texture"""
    m=M(); m.box(-1.25,-.13,-.3,1.25,.13,1.55,C,skip='b'); m.box(-1.45,-.25,-.3,1.45,.25,.12,C,skip='b')
    m.box(-1.12,.13,.3,1.12,.16,1.45,'sign_green',skip='s'); sign_face(m,-1.06,.36,1.06,1.39,.165)
    with m.push(rz=math.pi): m.box(-1.12,.13,.3,1.12,.16,1.45,'sign_green',skip='s'); sign_face(m,-1.06,.36,1.06,1.39,.165)
    return m
def sector_text():
    m=M()
    for rz in (0,math.pi):
        with m.push((0,0,0),rz=rz):
            with m.push((0,.17,1.12)): m.text('SECTOR',.27,'sign_white',depth=0,res=1)
            with m.push((0,.17,.5)): m.text('17',.72,'sign_white',depth=0,res=1)
    return m
def gantry(lod=0):
    m=M(); X=7.2; H=6.4
    for x in (-X,X):
        m.box(x-.4,-.4,-.4,x+.4,.4,.5,C,skip='b'); m.cyl((x,0,.5),.16,H+.9,10,ME); 
    for z in (H-.1,H+.75): m.tube([(-X,-.12,z),(X,-.12,z)],.055,5,ME)
    k=lin(-X,X,16)
    for i in range(16): m.beam((k[i],-.12,H-.1 if i%2 else H+.75),(k[i+1],-.12,H+.75 if i%2 else H-.1),.05,.05,ME)
    for x0,x1,mt in ((2.35,6.9,'sign_green'),(-2.2,2.2,'sign_green'),(-6.9,-2.35,'sign_blue')):
        m.box(x0,0,H-.7,x1,.06,H+1.5,mt,skip='s'); m.face([(x0,0,H-.7),(x1,0,H-.7),(x1,0,H+1.5),(x0,0,H+1.5)],VC,tint=GAL)
        for a,b,c,d in ((x0+.06,H-.64,x1-.06,H-.59),(x0+.06,H+1.39,x1-.06,H+1.44),(x0+.06,H-.59,x0+.11,H+1.39),(x1-.11,H-.59,x1-.06,H+1.39)): m.face([(c,.065,b),(a,.065,b),(a,.065,d),(c,.065,d)],'sign_white',ao=1)
    return m
def gantry_text():
    m=M(); H=6.4
    def arrow(x,z,rot):
        with m.push((x,.07,z),ry=rot): m.raw([(-.06,0,-.35),(.06,0,-.35),(.06,0,.1),(.2,0,.1),(0,0,.38),(-.2,0,.1),(-.06,0,.1)][::-1],[(0,1,2,3,4,5,6)],'sign_white',ao=1)
    for x,rows,rot in ((4.65,('SECTOR 17','ROSE GARDEN'),-math.pi/2),(0,('CAPITOL COMPLEX','SUKHNA LAKE'),0),(-4.65,('ELANTE','RAILWAY STN'),math.pi/2)):
        for i,t in enumerate(rows):
            with m.push((x-.3,.07,H+.6-i*.62)): m.text(t,.36,'sign_white',depth=0,res=1)
        arrow(x+1.95 if rot<=0 else x-1.95,H+.45,-rot)
    return m
def bus_stop(lod=0):
    m=M(); m.box(-3.2,-1.1,-.3,3.2,1.2,.16,'sidewalk',skip='b')
    for x in (-2.9,0,2.9): m.box(x-.06,-.95,.16,x+.06,-.83,2.5,ME,skip='bt'); m.beam((x,-.9,2.45),(x,1.35,2.72),.08,.1,ME)
    m.xprism([(-1.15,2.5),(1.5,2.78),(1.5,2.86),(-1.15,2.58)],-3.35,3.35,VC,tint=srgb('#c9ccc9')); m.box(-3.35,1.45,2.6,3.35,1.52,2.98,'sign_blue')
    with m.push((0,1.53,2.7)): m.text('BUS STOP',.24,'sign_white',depth=0,res=1) if lod==0 else None
    m.box(-2.84,-.9,.55,-.06,-.87,2.3,'glass'); m.box(.06,-.9,.55,2.84,-.87,2.3,'glass')
    m.box(-2.5,-.75,.55,2.5,-.33,.61,ME); 
    for x in (-2.2,0,2.2): m.box(x-.04,-.7,.16,x+.04,-.38,.55,ME,skip='bt')
    m.box(2.95,-.8,.5,3.05,.6,2.2,VC,tint=srgb('#d7d3c6')); return m
def bollard(lod=0):
    m=M(); m.lathe([(.12,-.2),(.12,.55),(.115,.55)],8,VC,tint=BLK); m.lathe([(.115,.55),(.115,.72)],8,VC,tint=YL); m.lathe([(.12,.72),(.12,.86),(.07,.93)],8,VC,tint=BLK,capt=True); return m
def crash_barrier(lod=0):
    """4 m W-beam module along x, face to +y"""
    m=M(); p=[(.0,.42),(.05,.46),(.075,.5),(.05,.55),(0,.585),(0,.615),(.05,.65),(.075,.7),(.05,.74),(0,.78)]
    m.surf(lambda u,v:(2-4*u,.1+p[round(v*9)][0],p[round(v*9)][1]),1,9,ME,double=True,flip=False)
    for x in (-1,1): m.box(x-.05,-.09,-.3,x+.05,.04,.8,ME,skip='b'); m.box(x-.04,.04,.45,x+.04,.1,.75,ME,skip='sn')
    return m
def bench(lod=0):
    m=M()
    for x in (-.75,.75): m.xprism([(-.28,-.1),(.26,-.1),(.26,.4),(-.2,.4),(-.34,.88),(-.42,.88),(-.3,.38)],x-.05,x+.05,C)
    for i in range(4): m.box(-1,-.2+i*.125,.4,1,-.1+i*.125,.44,VC,tint=srgb('#7c4e2c'))
    for i in range(3): z=.52+i*.13; y=-.235-i*.04; m.box(-1,y,z,1,y+.035,z+.1,VC,tint=srgb('#7c4e2c'))
    return m
def tank_black(lod=0):
    m=M(); r=[(.0,1.42),(.22,1.42),(.22,1.34),(.36,1.3),(.55,1.12)]; b=[(.55,1.12)]
    for i in range(4): z=1.0-i*.24; b+=[(.55,z+.06),(.585,z+.02),(.585,z-.08),(.55,z-.12)]
    m.lathe((r+b+[(.55,.12)])[::-1],12,VC,tint=srgb('#17181a')); m.box(-.62,-.62,-.02,.62,.62,.12,C,skip='b'); return m
def tank_round(lod=0):
    m=M(); 
    for x in (-.85,.85):
        for y in (-.85,.85): m.box(x-.12,y-.12,-.1,x+.12,y+.12,.8,C,skip='bt')
    m.lathe([(1.35,.8),(1.35,2.5),(1.42,2.5),(1.42,2.62),(.0,2.8)],16,'buildingPlaster',capb=True,crease=40); m.cyl((.5,0,2.72),.28,.14,8,C); return m
def pole(lod=0):
    m=M(); m.box(-.11,-.11,-.4,.11,.11,8.6,C,skip='b'); 
    for z in (8.1,7.5): m.box(-.95,-.05,z,.95,.05,z+.09,ME)
    for z in (8.1,7.5):
        for x in (-.85,0 if z<8 else .3,.85): m.cyl((x,0,z+.09),.045,.16,5,VC,tint=srgb('#8a4a30'))
    return m
def wall(lod=0):
    m=M(); m.box(-2,-.115,-.6,2,.115,1.45,'buildingPlaster',skip='b'); m.box(-2,-.16,1.45,2,.16,1.55,C); m.box(-2.0,-.16,-.6,-1.75,.16,1.75,'buildingBrick',skip='b'); m.box(-2.03,-.2,1.75,-1.72,.2,1.84,C); return m
def gate(lod=0):
    m=M()
    for s in (1,-1):
        m.box(s*2.0,-.2,-.6,s*1.6,.2,2.05,'buildingBrick',skip='b'); m.box(s*2.05,-.25,2.05,s*1.55,.25,2.15,C)
        for z in (.12,1.0,1.75): m.box(s*1.58,-.025,z,s*.02,.025,z+.06,VC,tint=GY)
        for i in range(10): x=s*(.06+i*.166); m.box(x-.014,-.014,.12,x+.014,.014,1.86,VC,tint=GY,skip='b')
        m.box(s*1.56,-.012,.16,s*.05,.012,.78,VC,tint=GY)
        m.cyl((s*1.8,0,2.15),.13,.22,8,'lamp_glow',r2=.09)
    return m
def checkpoint(lod=0):
    m=M(); X=7.5; H=5.4
    for s in (1,-1):
        for y in (-.35,.35):
            for x in (X-.35,X+.35): m.tube([(s*x,y,-.3),(s*x,y,H+1.2)],.05,5,ME)
        for i in range(6):
            z=i*1.05+.1; m.beam((s*(X-.35),.35,z),(s*(X+.35),.35,z+1),.035,.035,ME); m.beam((s*(X+.35),-.35,z),(s*(X-.35),-.35,z+1),.035,.035,ME)
        m.box(s*(X-.42),-.42,-.3,s*(X+.42),.42,.18,C,skip='b')
        m.box(s*(X-.4),.41,.9,s*(X+.4),.44,4.6,'checkpoint_banner')
    m.box(-X,-.3,H,X,.3,H+1.2,'checkpoint_banner'); m.box(-X-.4,-.36,H+1.2,X+.4,.36,H+1.3,ME); m.box(-X-.4,-.36,H-.1,X+.4,.36,H,ME)
    for sg in (1,-1):
        for i in range(12):
            for j in range(2):
                a=X-3.4-.0 if False else None
        with m.push(rz=0 if sg>0 else math.pi):
            for e in (1,-1):
                for i in range(6):
                    for j in range(3): x=e*(X-.1)-e*i*.4; m.face([(x,.31,H+j*.4),(x-e*.4,.31,H+j*.4),(x-e*.4,.31,H+j*.4+.4),(x,.31,H+j*.4+.4)][::1 if e>0 else -1],VC,tint=W if (i+j)%2 else BLK,ao=1)
            with m.push((0,.31,H+.32)): m.text('CHECKPOINT',.85,'sign_white',depth=0,res=1)
    return m
def hedge(lod=0):
    import trees
    t=trees.Tree(51); m=t.m; m.box(-1.0,-.33,-.1,1.0,.33,.72,'treeLeaf',skip='b',uv=[trees.cell_uv(3,sub=(.4,.4,.6,.6))],tint=(.42,.46,.36)); r=t.r
    N=120 if lod==0 else 26; k=1 if lod==0 else 1.9
    for i in range(N):
        f=r.random()
        if f<.38: p,d=(r.uniform(-1,1),r.uniform(-.34,.34),.78),Vector((0,0,1))
        elif f<.92: s=r.choice((1,-1)); p,d=(r.uniform(-1,1),s*.37,r.uniform(.1,.72)),Vector((0,s,0))
        else: s=r.choice((1,-1)); p,d=(s*1.0,r.uniform(-.3,.3),r.uniform(.15,.7)),Vector((s,0,0))
        t.card(p,d+Vector((r.uniform(-.4,.4),r.uniform(-.4,.4),r.uniform(-.1,.5))),.36*k,3 if i%3 else 0,'treeLeaf',(d+Vector((0,0,.4))).normalized(),.45+.35*min(1,p[2]/.75))
    return m
def flowerbed_ring(rad,m,n=26,seed=1):
    import trees
    t=trees.Tree(seed); r=t.r
    for i in range(n):
        a=i/n*6.283; 
        for q in (rad-.35,rad+.35): b=a+r.uniform(-.1,.1); c=(q*math.cos(b),q*math.sin(b),.62); t.card(c,Vector((math.cos(b)*r.uniform(-1,1),math.sin(b),1.1)),.95,6 if i%2 else 7,'flower_red' if i%2 else 'flower_yellow',(0,0,1),r.uniform(.75,1))
    m.add(t.m)
def rb_fountain(lod=0):
    m=M(); m.lathe([(5.2,-.4),(5.2,.55),(4.8,.55),(4.8,.2)],32,C,smooth=True,crease=30); m.lathe([(4.8,.38),(0,.38)],32,'water',smooth=False) ; m.lathe([(1.1,.2),(.8,1.4),(2.2,1.75),(2.3,1.95),(2.05,1.95)],20,C,crease=40); m.lathe([(2.05,1.88),(0,1.88)],20,'water',smooth=False)
    m.lathe([(.45,1.8),(.3,3.0),(1.0,3.2),(1.05,3.35)],14,C,crease=40,capt=True); jets(m,0,0,3.3,1.9,.16)
    for i in range(10): a=i*.6283; jets(m,3.6*math.cos(a),3.6*math.sin(a),.38,1.7,.07)
    flowerbed_ring(6.6,m); return m
def jets(m,x,y,z,h,r,n=7):
    m.push((x,y,z)); n=8 if r<.3 else 12
    m.lathe([(r*.55,0),(r*.4,h*.6),(r*.2,h)],n,'water_jet',ao=1); m.lathe([(0,h),(r*.9,h*.95),(r*1.7,h*.72),(r*2.5,h*.35),(r*3.1,0)][::-1],n,'water_jet',ao=1); m.pop()
def rb_sculpture(lod=0):
    """open steel fins on a stepped drum"""
    m=M(); m.lathe([(4.6,-.4),(4.6,.5),(3.4,.5),(3.4,1.0),(2.2,1.0),(2.2,1.5)],28,C,crease=30,capt=True)
    for i in range(7):
        a=i/7*6.283
        with m.push(rz=a): m.yprism([(.35,1.5),(1.5,1.5),(1.25,3.2),(1.7,5.2),(2.6,6.9),(1.1,5.8),(.5,4.0)],-.07,.07,ME)
    m.lathe([(.0,2.9),(.55,3.3),(.75,3.9),(.55,4.5),(0,4.9)],14,'paint_red'); flowerbed_ring(5.5,m,24,7); return m
def rb_garden(lod=0):
    m=M(); m.lathe([(6.4,-.4),(6.4,.42),(6.1,.42),(6.1,.3)],32,'buildingBrick',crease=30); m.lathe([(6.1,.32),(3.2,1.0),(0,1.35)],24,'grass'); flowerbed_ring(5.2,m,30,3); flowerbed_ring(2.6,m,14,9)
    for i in range(8): a=i*.785; m.box(6.42*math.cos(a)-.02,6.42*math.sin(a)-.02,.02,6.42*math.cos(a)+.02,6.42*math.sin(a)+.02,.03,VC)
    return m
def water_tower(lod=0):
    """municipal overhead tank: 26 m, eight columns, two brace rings, conical bowl"""
    m=M(); n=20 if lod==0 else 10; rr=4.3
    for i in range(8):
        a=i*math.pi/4; m.push((rr*math.cos(a),rr*math.sin(a),-1),rz=a); m.box(-.28,-.28,0,.28,.28,18.2,C,skip='bt'); m.pop()
    for z in (5.6,11.2): m.lathe([(rr-.25,z),(rr+.25,z),(rr+.25,z+.5),(rr-.25,z+.5),(rr-.25,z)],16,C,smooth=False)
    m.lathe([(1.0,-1),(1.0,17.4)],10,C) ; m.lathe([(3.6,17),(4.9,17),(7.3,20.2),(7.3,24.2),(7.6,24.2),(7.6,24.6),(4,25.6),(.9,26.1),(.9,26.8)],n,'buildingPlaster',crease=35,capt=True,capb=True)
    m.lathe([(7.32,19.7),(8.2,19.9),(8.2,20.1),(7.3,20.2)],n,C,crease=30); m.box(-.3,rr+.4,0,.3,rr+.45,19,VC,tint=GY) if lod==0 else None; return m
def power_tower(lod=0):
    m=M(); H=27; w=lambda z:2.7-2.15*min(1,z/19); Z=[-.5,4,8,11.5,14.5,17,19,22,25]
    cr=lambda z:[(s*w(z),t*w(z),z) for s,t in ((1,1),(-1,1),(-1,-1),(1,-1))]
    for i in range(4): m.beam(cr(-.5)[i],cr(19)[i],.16,.16,ME); m.beam(cr(19)[i],cr(25)[i],.12,.12,ME); m.beam(cr(25)[i],(0,0,H),.08,.08,ME)
    for a,b in zip(Z,Z[1:]):
        A,B=cr(a),cr(b)
        for i in range(4):
            j=(i+1)%4; m.beam(A[i],B[j],.07,.07,ME); 
            if lod==0: m.beam(A[j],B[i],.07,.07,ME); m.beam(B[i],B[j],.07,.07,ME)
    for z in (19,22,25):
        for s in (1,-1):
            e=(s*3.6,0,z+.1); [m.beam((s*.55,t*.55,z),e,.08,.08,ME) for t in (1,-1)]; m.beam((s*.5,0,z+1.0),e,.07,.07,ME); m.cyl((e[0],0,z-1.1),.07,1.1,5,VC,tint=srgb('#6b3b28'))
    return m
MATS['sign_face']=(srgb('#0b6b3a'),.45,0,{}); MATS['checkpoint_banner']=(srgb('#c8301c'),.5,0,{})
# name: (builder, lod1?, extras)
PROPS=dict(
 lamp_single=(lambda l=0:lamp(1,7.0,1.3,l),1,dict(type=0,light=[[0,7.5,-1.58]])),lamp_double=(lambda l=0:lamp(2,9.5,1.9,l),1,dict(type=1,light=[[0,10.0,-2.18],[0,10.0,2.18]])),
 traffic_signal=(signal,1,dict(type=2,heads=[[.28,3.1,-.21],[4.0,5.6,-.21],[2.3,5.52,-.21]],lampOffsets=dict(green=-.34,amber=0,red=.34))),sector_sign=(sector_sign,0,dict(type=3,face='material sign_face, UV 0..1 on both sides, 2.12 x 1.03 m')),
 bus_stop=(bus_stop,1,dict(type=4)),water_tower=(water_tower,1,dict(type=5)),power_tower=(power_tower,1,dict(type=6)),
 direction_gantry=(gantry,0,dict(span=14.4,clearance=5.6)),bollard=(bollard,0,{}),crash_barrier=(crash_barrier,0,dict(length=4)),park_bench=(bench,0,{}),water_tank_black=(tank_black,0,{}),water_tank_round=(tank_round,0,{}),
 electric_pole=(pole,0,dict(wires=[[-.85,8.35,0],[.3,8.35,0],[.85,8.35,0],[-.85,7.75,0],[.85,7.75,0]])),compound_wall=(wall,0,dict(length=4)),compound_gate=(gate,0,dict(length=4)),checkpoint_arch=(checkpoint,0,dict(span=14.2,clearance=5.3)),hedge=(hedge,1,dict(length=2)),
 roundabout_fountain=(rb_fountain,0,dict(radius=7.3)),roundabout_sculpture=(rb_sculpture,0,dict(radius=6.2)),roundabout_garden=(rb_garden,0,dict(radius=6.4)))
