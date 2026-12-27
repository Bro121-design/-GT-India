"""Unbranded Indian traffic. Body colour lives in material vehicle_paint (white base, tint it per instance); everything else is vertex coloured.
Every builder returns (body M, wheel M, [(name,x,y,z)...], extras). +y = forward."""
from lib import *
PT='vehicle_paint'; TR='vehicle_trim'; GL='vehicle_glass'
BK=srgb('#17181a'); DG=srgb('#2c2e31'); GY=srgb('#7c8083'); LG=srgb('#b9bdc0'); WH=srgb('#eef0f0'); RD=srgb('#a5120d'); AM=srgb('#d9780f'); HL=srgb('#f4f6f8'); PL=srgb('#efefe6'); YP=srgb('#e9bd1f'); SK=srgb('#8a5a3c')
def lin(a,b,n): return [a+(b-a)*i/n for i in range(n+1)]
def wheel(r,w,n=16,rim=LG,spokes=5):
    m=M(); m.push(ry=math.pi/2); h=w/2                                                              # lathe axis z -> x
    m.lathe([(r*.66,-h),(r*.93,-h),(r,-h*.72),(r,h*.72),(r*.93,h),(r*.66,h)],n,TR,tint=BK,crease=45)
    for s in (1,-1):
        z=s*h*.82; q=lambda R_,a,zz:(R_*math.cos(a),R_*math.sin(a),zz)
        F=[tuple(range(n))]; V=[q(r*.67,2*math.pi*i/n,z*.7) for i in range(n)]; m.raw(V,F if s>0 else [F[0][::-1]],TR,tint=DG,ao=.8)
        for k in range(spokes):
            a=2*math.pi*k/spokes; f=[q(r*.67,a-.3,z),q(r*.67,a+.3,z),q(r*.1,a+.9,z),q(r*.1,a-.9,z)]; m.raw(f if s>0 else f[::-1],[(0,1,2,3)],TR,tint=rim,ao=.95)
        f=[q(r*.17,2*math.pi*i/6,z*1.03) for i in range(6)]; m.raw(f if s>0 else f[::-1],[tuple(range(6))],TR,tint=rim,ao=1)
    m.pop(); return m
def body(m,st,mat=PT,crease=38):
    """st: (y, half width, sill z, top z, crown). closed at both ends"""
    sec=lambda y,w,zs,zt,c:[(0,zt+c),(.5*w,zt+c*.8),(.84*w,zt+c*.1),(.955*w,zt-.06),(w,zt-(zt-zs)*.38),(.985*w,zs+(zt-zs)*.24),(.93*w,zs)]
    rows=[]
    for q in st: s=sec(*q); rows.append([(x,q[0],z) for x,z in s]+[(-x,q[0],z) for x,z in s[::-1][:-1]])
    n=len(rows[0]); V=sum(rows,[]); F=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(rows)-1) for i in range(n) if i!=6]
    m.raw(V,F,mat,smooth=True,crease=crease); m.raw(rows[0],[tuple(range(n))[::-1]],mat); m.raw(rows[-1],[tuple(range(n))],mat)
    m.raw([(q[1]*.93*s,q[0],q[2]) for q in st for s in (1,-1)],[(2*j,2*j+1,2*j+3,2*j+2) for j in range(len(st)-1)],TR,tint=BK)
def cabin(m,A,B,C_,D,bp=None,cp=None,roof=PT,rail=.05):
    """A windscreen base, B roof front, C roof rear, D rear window base: each (y, half width, z)"""
    P=lambda q,s:(s*q[1],q[0],q[2]); mid=lambda p,q,t:tuple(p[i]+(q[i]-p[i])*t for i in range(3))
    m.face([P(A,-1),P(A,1),P(B,1),P(B,-1)][::1],GL) if False else m.raw([P(A,1),P(A,-1),P(B,-1),P(B,1)],[(0,1,2,3)],GL)
    m.raw([P(D,-1),P(D,1),P(C_,1),P(C_,-1)],[(0,1,2,3)],GL)
    for s in (1,-1):
        f=[P(A,s),P(B,s),P(C_,s),P(D,s)]; m.raw(f if s>0 else f[::-1],[(0,1,2,3)],GL)
        o=lambda p:(p[0]+s*.008,p[1],p[2]); m.beam(o(P(A,s)),o(P(B,s)),.05,.06,PT); m.beam(o(P(C_,s)),o(P(D,s)),.06 if cp is None else cp,.09,PT); m.beam(o(P(B,s)),o(P(C_,s)),rail,.05,PT)
        for t in (bp or []):
            y0=A[0]+(D[0]-A[0])*t; w=A[1]+(D[1]-A[1])*t; k=max(0,min(1,(y0-B[0])/(C_[0]-B[0]))); m.beam((s*(w+.004),y0,A[2]+(D[2]-A[2])*t-.02),(s*(B[1]+(C_[1]-B[1])*k+.004),B[0]+(C_[0]-B[0])*k,B[2]+(C_[2]-B[2])*k),.03,.085,TR,tint=BK)
    m.surf(lambda u,v:((1-2*u)*(B[1]+(C_[1]-B[1])*v),B[0]+(C_[0]-B[0])*v,B[2]+(C_[2]-B[2])*v+.055*math.sin(math.pi*u)*(.55+.45*math.sin(math.pi*v))),6,4,roof,flip=False)
def arch(m,w,y,r):
    for s in (1,-1):
        a=lin(-.25,math.pi+.25,12); f=[(s*(w+.004),y+r*1.17*math.cos(t),r+r*1.17*math.sin(t)) for t in a]; m.raw(f if s>0 else f[::-1],[tuple(range(13))],TR,tint=BK,ao=.8)
def lamps(m,yf,yr,w,zf,zr,hw=.2,hh=.11,fy=.0,ry=.0,plate=.45,tailh=.16):
    for s in (1,-1):
        m.cbox((s*(w-hw/2-.03),yf-.035,zf),(hw+.05,.1,hh+.05),TR,tint=DG); m.cbox((s*(w-hw/2-.03),yf-.02,zf),(hw,.1,hh),TR,tint=HL); m.cbox((s*(w-.02),yf-.12,zf),(.06,.16,hh*.7),TR,tint=AM); m.cbox((s*(w-.09),yr+.02,zr),(.16,.1,tailh),TR,tint=RD); m.cbox((s*(w-.09),yr+.02,zr-tailh*.62),(.16,.1,tailh*.24),TR,tint=AM)
    m.cbox((0,yf+.035,plate),(.5,.02,.12),TR,tint=PL); m.cbox((0,yr-.035,plate+.18),(.5,.02,.12),TR,tint=PL)
def mirrors(m,w,y,z):
    for s in (1,-1): m.cbox((s*(w+.09),y,z),(.17,.08,.11),PT); m.cbox((s*(w+.09),y-.045,z),(.14,.012,.085),TR,tint=GY)
def doors(m,w,ys,z0,z1,hz):
    for s in (1,-1):
        for y in ys: m.face([(s*(w+.003),y+.006*s*-1,z0),(s*(w+.003),y+.006*s,z0),(s*(w+.003)*.985,y+.006*s,z1),(s*(w+.003)*.985,y-.006*s,z1)][::1],TR,tint=BK,ao=1)
        for y in ys[1:]: m.cbox((s*(w+.0),y+.12,hz),(.03,.15,.03),TR,tint=DG)
def seats(m,rows,w,z):
    for y in rows:
        for x in (-w,w): m.box(x-.2,y-.08,z,x+.2,y+.06,z+.55,TR,tint=DG,skip='b'); m.box(x-.09,y-.06,z+.58,x+.09,y+.03,z+.74,TR,tint=DG)
def hatchback():
    m=M(); w=.835; r=.29
    body(m,[(-1.86,.72,.36,.86,0),(-1.8,.79,.24,.92,.0),(-1.45,w,.2,.93,.0),(-.6,w,.19,.93,0),(.55,w,.19,.93,0),(.75,w,.19,.93,.02),(1.35,.825,.2,.84,.05),(1.72,.77,.22,.74,.04),(1.86,.66,.3,.62,.02)])
    cabin(m,(.92,.72,.9),(.18,.6,1.44),(-1.32,.585,1.45),(-1.74,.7,.93),bp=(.42,.74)); arch(m,w,1.2,r); arch(m,w,-1.2,r); lamps(m,1.76,-1.83,.8,.68,.82,.26,.15,tailh=.26,plate=.4)
    m.cbox((0,1.85,.4),(1.0,.05,.16),TR,tint=BK); m.cbox((0,1.83,.62),(.7,.04,.05),TR,tint=BK); m.cbox((0,-1.85,.36),(1.2,.06,.14),TR,tint=BK); mirrors(m,.79,.72,.98); doors(m,w,(.62,-.32,-1.1),.3,.88,.78)
    return m,wheel(r,.175),(1.2,-1.2,.73,r),dict(len=3.8,wid=1.7,hgt=1.5,headlights=[[-.67,.68,-1.8],[.67,.68,-1.8]],taillights=[[-.71,.82,1.86],[.71,.82,1.86]])
def sedan():
    m=M(); w=.885; r=.305
    body(m,[(-2.22,.74,.38,.86,0),(-2.14,.83,.25,.93,.01),(-1.6,w,.21,.96,.02),(-.7,w,.2,.93,0),(.65,w,.2,.92,0),(.95,w,.2,.92,.02),(1.6,.875,.21,.83,.05),(2.05,.81,.23,.73,.04),(2.2,.68,.32,.6,.02)])
    cabin(m,(1.12,.75,.9),(.25,.62,1.41),(-.95,.6,1.42),(-1.72,.72,.96),bp=(.4,.7)); arch(m,w,1.36,r); arch(m,w,-1.33,r); lamps(m,2.1,-2.18,.84,.67,.8,.3,.13,tailh=.15,plate=.4)
    m.cbox((0,2.17,.6),(.85,.05,.13),TR,tint=DG); m.cbox((0,2.2,.36),(1.1,.05,.12),TR,tint=BK); m.cbox((0,-2.2,.34),(1.2,.06,.12),TR,tint=BK); mirrors(m,.82,.88,.98); doors(m,w,(.78,-.2,-1.12),.3,.88,.8)
    m.cbox((0,-2.21,.86),(.9,.03,.04),TR,tint=LG); return m,wheel(r,.2),(1.36,-1.33,.775,r),dict(len=4.5,wid=1.8,hgt=1.48,headlights=[[-.7,.67,-2.12],[.7,.67,-2.12]],taillights=[[-.75,.8,2.21],[.75,.8,2.21]])
def suv():
    m=M(); w=.925; r=.37
    body(m,[(-2.2,.84,.5,1.1,0),(-2.14,.9,.36,1.12,0),(-1.7,w,.32,1.12,0),(-.6,w,.31,1.12,0),(.6,w,.31,1.12,0),(.95,w,.31,1.12,.02),(1.7,.915,.33,1.06,.05),(2.12,.87,.36,.98,.03),(2.22,.78,.45,.86,.02)])
    cabin(m,(1.05,.8,1.1),(.45,.69,1.68),(-1.85,.68,1.67),(-2.12,.8,1.12),bp=(.36,.62,.85)); arch(m,w,1.42,r); arch(m,w,-1.35,r); lamps(m,2.14,-2.16,.87,.86,1.0,.28,.16,tailh=.34,plate=.52)
    m.cbox((0,2.2,.8),(1.05,.06,.24),TR,tint=BK); m.cbox((0,2.21,.5),(1.4,.08,.2),TR,tint=DG); m.cbox((0,2.24,.42),(.9,.05,.08),TR,tint=LG); m.cbox((0,-2.21,.5),(1.5,.08,.2),TR,tint=DG); mirrors(m,.87,.86,1.2); doors(m,w,(.72,-.25,-1.2),.45,1.06,.95)
    for s in (1,-1): m.beam((s*.6,.25,1.75),(s*.6,-1.7,1.75),.035,.035,TR,tint=GY); m.box(s*(w-.01),-1.0,.33,s*(w+.03),1.0,.43,TR,tint=BK)
    return m,wheel(r,.24,spokes=6),(1.42,-1.35,.8,r),dict(len=4.6,wid=1.88,hgt=1.75,headlights=[[-.73,.86,-2.17],[.73,.86,-2.17]],taillights=[[-.78,1.0,2.2],[.78,1.0,2.2]])
def rider(m,y,z,shirt,trouser,lean=.12,helmet=None,arms=((.24,.5,.36),),feet=(.2,.28,-.42),skin=SK):
    """seated figure, hips at (0,y,z)"""
    sh=(0,y+lean*.5+.02,z+.5)
    m.tube([(0,y-.02,z-.06),(0,y+lean*.2,z+.18),(0,y+lean*.5,z+.42),(0,y+lean*.55,z+.55)],[.15,.155,.175,.09],8,TR,tint=shirt); m.lathe([(.05,0),(.05,.1)],6,TR,tint=skin) if False else None
    hc=(0,y+lean*.8,z+.72)
    if helmet: m.push(hc); m.lathe([(.05,-.16),(.115,-.13),(.145,-.02),(.13,.08),(.075,.14),(0,.155)],9,TR,tint=helmet); m.box(-.09,.1,-.06,.09,.143,.03,TR,tint=BK,skip='s'); m.pop()
    else: m.push(hc); m.lathe([(.05,-.16),(.085,-.1),(.105,0),(.095,.03)],8,TR,tint=skin); m.lathe([(.108,.0),(.105,.07),(.06,.125),(0,.135)],8,TR,tint=srgb('#15110f')); m.pop()
    for s in (1,-1):
        hx,hy,hz=arms[0]; m.tube([(s*.19,sh[1],sh[2]-.02),(s*.27,y+hy*.45,z+.24),(s*hx,y+hy,z+hz)],[.06,.05,.038],6,TR,tint=shirt); m.cbox((s*hx,y+hy+.02,z+hz),(.07,.08,.06),TR,tint=skin)
        fx,fy,fz=feet; m.tube([(s*.09,y,z),(s*fx,y+.42,z+.02),(s*fx*.85,y+fy+.06,z+fz)],[.09,.075,.05],6,TR,tint=trouser); m.cbox((s*fx*.85,y+fy+.12,z+fz-.03),(.09,.25,.08),TR,tint=BK)
def auto_rickshaw():
    m=M(); r=.2; yl=YP
    body(m,[(-1.28,.56,.3,.78,0),(-1.2,.63,.24,.86,0),(-.75,.65,.2,.86,0),(-.42,.65,.2,.62,0),(-.38,.65,.2,.3,0),(.42,.62,.2,.3,0)],crease=30)
    m.surf(lambda u,v:((lambda a,q:(q[0]*math.sin(a),q[1]+q[2]*math.cos(a)*.55,q[3]))(R(-90)+R(180)*(1-u),(lambda t:(.6-.2*t**2-.0,.42+.3*(1-t),.62-.1*t,.28+.72*t))(v))),10,4,PT)                                  # rounded nose shield
    m.box(-.56,.38,.28,.56,.42,1.0,TR,tint=DG,skip='bn'); m.cbox((0,1.02,.46),(.17,.4,.035),TR,tint=DG)                                      # firewall, mudguard
    m.raw([(.5,.74,1.0),(-.5,.74,1.0),(-.47,.5,1.56),(.47,.5,1.56)],[(0,1,2,3)],GL); m.raw([(.5,.735,1.0),(-.5,.735,1.0),(-.47,.495,1.56),(.47,.495,1.56)],[(3,2,1,0)],GL)
    for s in (1,-1):
        m.beam((s*.5,.75,.98),(s*.48,.5,1.58),.05,.05,TR,tint=BK); m.beam((s*.6,-.35,.6),(s*.58,-.42,1.6),.05,.06,TR,tint=BK); m.beam((s*.58,-1.15,.84),(s*.56,-1.05,1.6),.06,.08,TR,tint=yl); m.beam((s*.6,.4,.98),(s*.6,-.36,.62),.035,.035,TR,tint=BK) if s>0 else None
        f=[(s*.585,-1.17,.86),(s*.585,-.4,.86),(s*.57,-.42,1.58),(s*.565,-1.06,1.6)]; m.raw(f[:1]+[(s*.585,-.72,.86),(s*.57,-.74,1.6)]+f[3:],[(0,1,2,3) if s>0 else (3,2,1,0)],TR,tint=yl); m.cbox((s*.57,.66,1.06),(.1,.05,.1),TR,tint=BK)
    m.surf(lambda u,v:((1-2*u)*.6*(1 if .05<u<.95 else 1.0),.6-1.78*v,1.6+.13*math.sin(math.pi*u)**.6*(.6+.4*math.sin(math.pi*min(1,v*1.0)))+(-.05 if v in(0,1) else 0)),8,5,TR,tint=yl)
    m.surf(lambda u,v:((1-2*u)*.6,.6-1.78*v,1.585+.08*math.sin(math.pi*u)**.6*(1 if 0<v<1 else .3)),6,2,TR,flip=True,tint=BK); m.raw([(-.56,-1.17,.86),(.56,-1.17,.86),(.55,-1.12,1.6),(-.55,-1.12,1.6)],[(0,1,2,3)],TR,tint=yl); m.raw([(-.3,-1.18,1.12),(.3,-1.18,1.12),(.3,-1.155,1.42),(-.3,-1.155,1.42)],[(0,1,2,3)],GL)
    m.box(-.56,-.98,.3,.56,-.5,.6,TR,tint=DG,skip='b'); m.box(-.56,-1.1,.6,.56,-.96,1.15,TR,tint=DG,skip='b'); m.box(-.22,-.16,.3,.22,.12,.62,TR,tint=DG,skip='b')
    m.push((0,1.16,.72)); m.pop(); m.push((0,.98,.72),rx=-math.pi/2); m.lathe([(.1,-.06),(.1,.02),(.0,.05)],10,TR,tint=HL); m.pop(); m.tube([(-.28,.5,1.0),(0,.55,.96),(.28,.5,1.0)],.018,5,TR,tint=BK); m.tube([(0,.92,.26),(0,.58,.95)],.035,5,TR,tint=GY)
    for s in (1,-1): m.cbox((s*.53,-1.27,.62),(.1,.05,.16),TR,tint=RD); m.cbox((s*.44,.95,.62),(.08,.06,.07),TR,tint=AM)
    m.cbox((0,-1.3,.5),(.42,.02,.12),TR,tint=YP); rider(m,-.02,.7,srgb('#a88f5e'),srgb('#5b5348'),lean=.06,arms=((.22,.48,.3),),feet=(.18,.34,-.34)); arch(m,.65,-.86,r)
    return m,wheel(r,.1,12,spokes=4),None,dict(len=2.7,wid=1.35,hgt=1.75,defaultColour='#2f7d3b',headlights=[[0,.72,-1.03]],taillights=[[-.53,.62,1.3],[.53,.62,1.3]],_w=[('F',0,1.02,r),('RL',-.58,-.86,r),('RR',.58,-.86,r)])
def bus():
    m=M(); w=1.25; r=.48; Y=5.72; z0,zb,zw,zt=.38,1.25,2.35,2.98
    pts=[(-w,-Y),(w,-Y),(w,Y-.35),(w-.22,Y),(-w+.22,Y),(-w,Y-.35)]
    m.prism(pts,z0,zb,PT,top=False,bottom=True); m.prism([(x*.985,y*.997) for x,y in pts],zb,zw,GL,top=False); m.prism(pts,zw,zt,PT,topmat=PT); m.prism([(x*.9,y*.985) for x,y in pts],zt,zt+.12,PT)
    m.prism([(x*1.004,y*1.001) for x,y in pts],.86,1.06,TR,top=False,tint=srgb('#1d4f86')); m.prism([(x*1.004,y*1.001) for x,y in pts],z0,.5,TR,top=False,tint=DG)
    for s in (1,-1):
        for i,y in enumerate(lin(-Y+.05,Y-.45,8)): m.box(s*(w-.05),y-.05,zb-.02,s*(w+.002),y+.05,zw+.02,PT,skip='tb')
        m.box(s*(w-.02),-Y+.1,1.78,s*(w+.003),Y-.5,1.82,TR,tint=BK,skip='s'); m.beam((s*(w-.2),Y-.0,zb),(s*(w-.22),Y-.0,zw),.09,.09,PT); m.beam((s*(w-.02),Y-.36,zb),(s*(w-.02),Y-.36,zw),.07,.1,PT); m.cbox((s*(w+.14),Y-.1,2.05),(.12,.1,.36),TR,tint=BK)
    for y in (Y-1.15,-1.4):                                                                                 # doors on the kerb (left) side
        m.box(-w-.006,y-.55,.45,-w+.02,y+.55,2.32,TR,tint=DG,skip='e'); 
        for k in (-.28,.28): m.box(-w-.012,y+k-.21,.95,-w,y+k+.21,2.2,GL,skip='e')
    m.box(-.95,Y-.02,2.42,.95,Y+.02,2.86,TR,tint=BK)
    with m.push((.1,Y+.022,2.52)): m.text('17  ISBT - LAKE',.27,TR,depth=0,res=1,tint=srgb('#f2a01e'))
    for s in (1,-1): m.cbox((s*.88,Y+.01,.72),(.34,.06,.2),TR,tint=HL); m.cbox((s*1.08,Y-.02,.72),(.1,.08,.14),TR,tint=AM); m.cbox((s*1.08,-Y,.95),(.2,.05,.4),TR,tint=RD); m.cbox((s*1.08,-Y,.68),(.2,.05,.12),TR,tint=AM)
    m.cbox((0,Y+.02,.55),(2.2,.1,.24),TR,tint=DG); m.cbox((0,Y+.075,.56),(.52,.02,.13),TR,tint=YP); m.cbox((0,-Y-.02,.62),(.52,.03,.13),TR,tint=YP); m.box(-.8,-Y-.01,.75,.8,-Y,1.15,TR,tint=DG); m.box(-.95,-Y-.012,1.3,.95,-Y,2.3,GL)
    for y in (3.4,-2.75): arch(m,w+.005,y,r)
    m.box(-.7,-3.6,zt+.1,.7,-1.6,zt+.26,TR,tint=GY,skip='b')
    return m,wheel(r,.3,18,spokes=8),(3.4,-2.75,1.07,r),dict(len=11.5,wid=2.5,hgt=3.2,headlights=[[-.88,.72,-5.78],[.88,.72,-5.78]],taillights=[[-1.08,.95,5.76],[1.08,.95,5.76]])
def scooter():
    m=M(); r=.21
    m.surf(lambda u,v:((lambda a,t:((.2-.05*t)*math.sin(a),.44+.1*math.cos(a)*1.3-.12*t,.3+.62*t))(R(-100)+R(200)*(1-u),v)),8,4,PT,double=True)                      # leg shield
    m.box(-.15,-.12,.24,.15,.46,.3,TR,tint=DG); m.surf(lambda u,v:((lambda a,q:(q[1]*math.sin(a),q[0],q[2]+q[3]*math.cos(a)))(R(-125)+R(250)*(1-u),[(-.08,.13,.5,.18),(-.3,.18,.52,.2),(-.6,.175,.56,.18),(-.86,.1,.62,.09)][round(v*3)])),10,3,PT)
    m.surf(lambda u,v:((lambda a,q:(q[1]*math.sin(a),q[0],q[2]+q[3]*math.cos(a)))(R(-95)+R(190)*(1-u),[(.02,.1,.72,.02),(-.05,.15,.71,.07),(-.4,.16,.73,.08),(-.72,.11,.76,.06)][round(v*3)])),6,3,TR,tint=BK)
    m.tube([(0,.66,.22),(0,.5,.6),(0,.42,1.0)],[.03,.04,.04],6,TR,tint=GY); m.tube([(-.3,.33,1.03),(-.12,.41,1.02),(.12,.41,1.02),(.3,.33,1.03)],[.02,.018,.018,.02],5,TR,tint=BK)
    m.push((0,.46,1.0)); m.lathe([(.06,-.1),(.13,-.03),(.12,.06),(0,.1)],9,PT,sy=.8); m.pop(); m.cbox((0,.565,.99),(.14,.05,.1),TR,tint=HL); m.surf(lambda u,v:((v-.5)*.13,.66+.24*math.cos(R(20)+R(140)*u),r+.24*math.sin(R(20)+R(140)*u)),6,1,PT,double=True)
    m.cbox((0,-.92,.62),(.14,.05,.08),TR,tint=RD); m.cbox((0,-.95,.45),(.2,.015,.12),TR,tint=PL); m.cbox((.16,-.62,.3),(.09,.4,.1),TR,tint=GY); m.box(-.1,-.75,.2,.1,-.3,.38,TR,tint=DG)
    for s in (1,-1): m.beam((s*.24,.36,1.04),(s*.3,.34,1.2),.012,.012,TR,tint=BK); m.push((s*.31,.33,1.22),rx=math.pi/2); m.lathe([(.05,-.012),(.05,.012)],8,TR,tint=BK,capt=True,capb=True); m.pop()
    rider(m,-.24,.84,srgb('#3f6f9a'),srgb('#2b3346'),lean=.1,helmet=srgb('#c9ccd0'),arms=((.27,.56,.21),),feet=(.13,.44,-.5))
    return m,wheel(r,.09,14,spokes=5),None,dict(len=1.85,wid=.7,hgt=1.62,headlights=[[0,.99,-.6]],taillights=[[0,.62,.95]],_w=[('F',0,.66,r),('R',0,-.66,r)])
VEH=dict(hatchback=hatchback,sedan=sedan,suv=suv,auto_rickshaw=auto_rickshaw,bus=bus,scooter=scooter)
def vehicle_node(name):
    m,w,wb,ex=VEH[name](); pr=finish(m,ao_dist=1.1,ao_strength=.7,floor=.35); wp=finish(w,ao_strength=0,ground=False)
    # glTF: left = -x (forward -z, right +x); Blender x is the same x
    pos=ex.pop('_w',None) or [('FL',-wb[2],wb[0],wb[3]),('FR',wb[2],wb[0],wb[3]),('RL',-wb[2],wb[1],wb[3]),('RR',wb[2],wb[1],wb[3])]
    ex['wheelRadius']=round(pos[0][3],3); ex['wheels']={k:[x,rr,-y] for k,x,y,rr in pos}
    return dict(name=name,prims=pr,extras=ex,children=[dict(name=f'{name}_wheel_{k}',prims=wp,t=(x,rr,-y)) for k,x,y,rr in pos])
