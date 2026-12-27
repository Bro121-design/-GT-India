"""Capitol Complex: Palace of Assembly, Secretariat, High Court, Open Hand, Tower of Shadows, Geometric Hill, Martyrs' Memorial.
Local frame: +y = front. A viewer facing the front sees +x on the LEFT."""
from lib import *
C='buildingConcrete'; G='glass'; P='buildingPlaster'; RF='roof'
GR=srgb('#2f8f57'); YE=srgb('#e8b21d'); RE=srgb('#c23a22'); BL=srgb('#1f5fa8'); WH=srgb('#efeee6'); BK=srgb('#1c1c1c')

def grid(m,x0,x1,z0,z1,y,dep,xs,zs,tv=.18,th=.22,mat=C,glass=G,mull=0,skipv=False):
    """egg-crate sun breaker on a +y wall: recessed glazing at y, fins and shelves standing out by dep"""
    if glass: m.face([(x1,y,z0),(x0,y,z0),(x0,y,z1),(x1,y,z1)],glass)
    if not skipv:
        for x in xs: m.box(x-tv/2,y,z0,x+tv/2,y+dep,z1,mat,skip='sbt')
    for z in zs: m.box(x0,y,z-th/2,x1,y+dep+.02,z+th/2,mat,skip='sew')
    for k in range(mull): x=x0+(x1-x0)*(k+.5)/mull; m.box(x-.05,y,z0,x+.05,y+.12,z1,'metal',skip='sbt')

def lin(a,b,n): return [a+(b-a)*i/n for i in range(n+1)]

def assembly():
    m=M(); H=15.6; W=49; Y0=-52.3; Y1=33
    # ---- office block: body, roof, brise-soleil on the two long sides and the back
    m.box(-W+2.2,Y0+2.2,-3,W-2.2,Y1,H,C,skip='bt'); m.box(-W+2.2,Y0+2.2,H-.02,W-2.2,Y1,H,RF,skip='bsewn')
    for s,rz in ((1,-R(90)),(-1,R(90))):                       # sides
        with m.push((s*(W-2.2),(Y0+Y1)/2,0),rz=rz):
            L=(Y1-Y0)/2-1; xs=lin(-L,L,22); m.face([(L,.05,.4),(-L,.05,.4),(-L,.05,H-1.6),(L,.05,H-1.6)],G)
            for i,x in enumerate(xs):                          # fins turned like the real oblique brise-soleil
                with m.push((x,0,0),rz=R(16*s)): m.box(-.16,0,-3,.16,2.6,H-1.3,C,skip='bs')
            for z in (3.9,7.8,11.7): m.box(-L-.4,0,z-.18,L+.4,1.5,z+.18,C,skip='s'); m.box(-L-.4,1.35,z+.18,L+.4,1.5,z+1.0,C,skip='b')
            m.box(-L-1,0,H-1.6,L+1,2.7,H+1.0,C,skip='s')
    with m.push((0,Y0+2.2,0),rz=R(180)):
        L=W-2.4; xs=lin(-L,L,24); grid(m,-L,L,.3,H-1.6,.05,2.3,xs,(3.9,7.8,11.7),tv=.3,th=.36); m.box(-L-.3,0,H-1.6,L+.3,2.5,H+1.0,C,skip='s')
        for z in (3.9,7.8,11.7): m.box(-L,2.1,z,L,2.25,z+.95,C,skip='b')
    m.box(-W+2.2,Y1-.4,H,W-2.2,Y1,H+1,C,skip='b')
    # ---- portico back wall with ondulatoire glazing and the enamel door
    for x0,x1 in ((-46,-30),(-28,-12),(17,31),(33,46)):
        m.face([(x1,Y1+.03,.5),(x0,Y1+.03,.5),(x0,Y1+.03,10.8),(x1,Y1+.03,10.8)],G); random.seed(int(x0)); x=x0
        while x<x1: m.box(x-.11,Y1,.5,x+.11,Y1+.55,10.8,C,skip='sbt'); x+=random.uniform(.55,1.5)
        m.box(x0-.3,Y1,5.3,x1+.3,Y1+.6,5.7,C,skip='s'); m.box(x0-.3,Y1,10.8,x1+.3,Y1+.6,11.2,C,skip='s'); m.box(x0-.3,Y1,.1,x1+.3,Y1+.6,.5,C,skip='s')
    enamel_door(m,1.5,Y1+.35,7.4)
    # ---- portico: eight fin piers under the sweeping gutter-shaped canopy
    n=26; th=lambda t:1.0*(1-abs(2*t-1)**2.4)+1.15                         # shell thickness
    def und(t): y=Y1+.2+(53.8-Y1)*t; return y,14.5+5.9*abs((y-41.6)/(12.2 if y>41.6 else 8.4))**1.95*(1 if y>41.6 else .74)
    low=[und(i/n) for i in range(n+1)]; up=[(y,z+th(i/n)) for i,(y,z) in enumerate(low)]; X=49.4
    m.surf(lambda u,v:(X-2*X*u,*low[round(v*n)]),12,n,C,flip=False); m.surf(lambda u,v:(X-2*X*u,*up[round(v*n)]),12,n,RF,flip=True)
    for a,b in ((low[-1],up[-1]),): m.face([(X,*a),(-X,*a),(-X,*b),(X,*b)],C)
    m.face([(X,*low[0]),(X,*up[0]),(-X,*up[0]),(-X,*low[0])],C)
    for s in (1,-1):                                                         # end diaphragms close the gutter up to a level line
        pts=low+[(low[-1][0],up[-1][1]),(low[0][0],max(up[0][1],up[-1][1]-1.2))]
        m.xprism(pts,s*X-(.35 if s>0 else 0),s*X+(0 if s>0 else .35),C)
    for i in range(8):
        x=-45.2+i*90.4/7; t=.62; zt=lambda y:min(z for (yy,z) in low if abs(yy-y)<.9)
        top=[(y,z+.05) for y,z in low if 37.2<=y<=51.2]; a,b=37.2,51.2
        if i%2: hole=[(41.0,-3),(41.0,4.2),(42.4,6.3),(44.6,6.3),(46.0,4.2),(46.0,-3)]
        else: hole=[(40.6,-3),(40.6,5.2),(45.2,5.2),(45.2,-3)]
        m.xprism([(a,-3)]+hole+[(b,-3)]+[(b,top[-1][1])]+top[::-1]+[(a,top[0][1])],x-t,x+t,C)
    m.box(-52,Y1,-3,52,55.5,.12,'sidewalk',skip='bs')
    # ---- roof: hyperboloid of the assembly chamber
    hy=lambda z:8.3*math.sqrt(1+((z-33.5)/15.2)**2); cx,cy=-14,-8; N=40; Z=[H]+lin(H+1.8,36,10); cut=lambda x:38.2+.24*x                           # oblique cut
    def shell(r_off,flip):
        V=[];
        for z in Z: V.append([(cx+(hy(z)-r_off)*math.cos(2*math.pi*i/N),cy+(hy(z)-r_off)*math.sin(2*math.pi*i/N),z) for i in range(N)])
        V.append([(cx+(hy(cut(8.4*math.cos(2*math.pi*i/N)))-r_off)*math.cos(2*math.pi*i/N),cy+(hy(cut(8.4*math.cos(2*math.pi*i/N)))-r_off)*math.sin(2*math.pi*i/N),cut(8.4*math.cos(2*math.pi*i/N))) for i in range(N)])
        F=[(j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i) for j in range(len(V)-1) for i in range(N)]
        if flip: F=[f[::-1] for f in F]
        return sum(V,[]),F
    Vo,Fo=shell(0,False); m.raw(Vo,Fo,C,smooth=True); Vi,Fi=shell(.35,True); k=len(Vi)-3*N; m.raw(Vi[k:],[tuple(i-k for i in f) for f in Fi if min(f)>=k],C,smooth=True)
    to,ti=Vo[-N:],Vi[-N:]; m.raw(to+ti,[(i,(i+1)%N,N+(i+1)%N,N+i) for i in range(N)],C)
    lid=[(cx+7.7*math.cos(a),cy+7.7*math.sin(a),cut(7.7*math.cos(a))-1.0) for a in lin(0,2*math.pi,28)[:-1]]; m.face(lid,'metal')
    for a0,h,rr in ((.3,3.6,6.6),(1.35,2.6,5.2)):                                # tubular arcs that carry the lid
        q=[(cx+rr*math.cos(t)*math.cos(a0),cy+rr*math.cos(t)*math.sin(a0),cut(rr*math.cos(t)*math.cos(a0))-.8+h*math.sin(t)) for t in lin(0,math.pi,12)]; m.tube(q,.16,5,'metal')
    for x in (-5.5,-2,2,5.5): L=math.sqrt(7.6**2-x*x); m.beam((cx+x,cy-L,cut(x)-.7),(cx+x,cy+L,cut(x)-.7),.22,.35,'metal')
    # ---- pyramid over the council chamber (glazed face to the north, i.e. back-right) and the lift tower
    px,py,b,hz=25,-6,10.5,17.5; ap=(px-2.2,py-3.4,H+hz); q=[(px+b,py+b,H),(px-b,py+b,H),(px-b,py-b,H),(px+b,py-b,H)]
    for i in range(4):
        A,B=q[i],q[(i+1)%4]; m.face([A,B,ap],C)
    A,B=Vector(q[2]),Vector(q[3]); T=Vector(ap); nn=(B-A).cross(T-A).normalized()*.12
    for i in range(6):
        u0,u1=.08+i*.145,.08+i*.145+.115; f=lambda u,v:tuple(A.lerp(B,u).lerp(T,v)+nn); m.face([f(u0,.06),f(u1,.06),f(u1,.8),f(u0,.8)],G)
    m.box(px-b-1,py-b-1,H,px+b+1,py+b+1,H+.7,C,skip='b')
    m.box(2.2,-11.4,H,6.6,-5.4,41.5,C,skip='b'); m.box(1.7,-11.9,41.5,7.1,-4.9,42.3,C)
    for z in (20,25,30,35): m.box(3.6,-5.45,z,5.2,-5.35,z+1.6,G,skip='s')
    m.box(-5.6,-9.6,33.4,2.4,-7.4,33.8,C); m.box(-5.6,-9.6,33.8,2.4,-9.4,34.8,C,skip='b'); m.box(-5.6,-7.6,33.8,2.4,-7.4,34.8,C,skip='b')   # bridge lift -> tower
    for x,y,w,d,h in ((-34,18,9,5,3.2),(30,14,6,6,2.6),(36,-38,5,8,3),(-36,-36,10,4,2.6),(6,24,14,3,1.6)): m.box(x-w/2,y-d/2,H,x+w/2,y+d/2,H+h,C,skip='b',top=RF)
    return m,dict(footprint=[104.0,107.8],height=42.3)

def enamel_door(m,cx,y,S):
    """7.4 m pivoting ceremonial door: 11 x 10 enamel plates. Upper half: sun paths, solstices and geometry; lower half: green plain, river, trees, animals."""
    m.box(cx-S/2-.5,y-.4,0,cx+S/2+.5,y-.02,S+.55,C,skip='s'); n=11; k=10; c=S/n; r=S/k; z0=.3
    sky=[BL,srgb('#2a6fb5'),srgb('#183f78')]; gr=[srgb('#3f8f3f'),srgb('#2f7435'),srgb('#74a63a')]
    def col(i,j):
        u=(i+.5)/n*2-1; v=(j+.5)/k
        if v>.5:
            w=(v-.5)*2; a=abs(math.hypot(u*1.05,(w-.05)*1.0)-.78)<.09; b=abs(math.hypot(u*1.05,(w-.05))-.5)<.085
            if a: return YE
            if b: return RE
            if math.hypot(u,w-.12)<.2: return srgb('#f0c640')
            if abs(u)<.1: return WH
            return srgb('#b8321f') if u>.55 and w<.45 else BK if (u<-.7 and w>.7) else sky[(i*7+j*3)%3] if u<0 else srgb('#d9c79c') if (i+j)%5==0 else sky[(i+j)%3]
        if .4<v<=.5: return YE if i%3 else WH
        if abs(v-.25+.09*math.sin(u*5))<.06: return srgb('#3b8fd0')
        if (i,j) in ((2,3),(8,3),(9,1)): return srgb('#7a4a22')
        if (i,j) in ((4,1),(7,0)): return RE
        return gr[(i*5+j*2)%3]
    for j in range(k):
        for i in range(n):
            x0=cx+S/2-i*c; m.face([(x0-.03,y,z0+j*r+.03),(x0-c+.03,y,z0+j*r+.03),(x0-c+.03,y,z0+(j+1)*r-.03),(x0-.03,y,z0+(j+1)*r-.03)],'enamel',tint=col(i,j))
    m.face([(cx+S/2,y-.01,z0),(cx-S/2,y-.01,z0),(cx-S/2,y-.01,z0+S),(cx+S/2,y-.01,z0+S)],'enamel',tint=(.05,.05,.05))

def secretariat():
    m=M(); L=255.5; D=20.5; H=39.6; f=3.96; nb=6; yf=D/2; rnd=random.Random(5)
    bl=L/nb
    for s in (1,-1):                                              # s=1 front (south-east), -1 back
        with m.push(rz=0 if s>0 else math.pi):
            for b in range(nb):
                x0=-L/2+b*bl+.25; x1=x0+bl-.5; mini=(b==(2 if s>0 else 3)); y=yf-1.9
                bays=12; xs=lin(x0,x1,bays)
                m.face([(x1,y,3.6),(x0,y,3.6),(x0,y,H),(x1,y,H)],G)
                m.face([(x1,y-2.2,-3),(x0,y-2.2,-3),(x0,y-2.2,3.6),(x1,y-2.2,3.6)],G)
                m.face([(x1,y-2.2,3.6),(x0,y-2.2,3.6),(x0,y,3.6),(x1,y,3.6)][::-1],C)
                for i in range(0,bays+1,2): m.box(xs[i]-.35,y-.9,-3,xs[i]+.35,y+.5,3.6,C,skip='bt')      # pilotis
                if not mini:
                    for i,x in enumerate(xs): m.box(x-(.28 if i in(0,bays) else .12),y,3.6,x+(.28 if i in(0,bays) else .12),yf,H,C,skip='sbt')
                    for k in range(1,10):
                        z=k*f-.36+.0; m.box(x0,y,z-.16,x1,yf+.03,z+.16,C,skip='sew')
                        m.box(x0,yf-.3,z+.62,x1,yf-.12,z+1.12,C,skip='sew')                                   # hand-rail louvre
                        if k<9: m.box(x0,yf-.75,z+2.55,x1,yf-.45,z+2.72,C,skip='sew')                                # high light-shelf
                    for _ in range(16):                                                                            # plain panels in random bays
                        i=rnd.randrange(bays); k=rnd.randrange(1,9); z=k*f-.2; m.box(xs[i]+.12,y+.02,z,xs[i+1]-.12,y+.4,z+3.6*rnd.choice((.4,1)),C,skip='sb')
                else:                                                                                              # ministers' block: tall free-form loggias
                    cols=lin(x0,x1,8)
                    for i,x in enumerate(cols): m.box(x-.3,y,3.6,x+.3,yf+.9,H,C,skip='sbt')
                    for z in (3.6,11.2,18.8,22.6,30.2,34.4): m.box(x0,y,z-.25,x1,yf+.93,z+.25,C,skip='sew')
                    for k,(a,c,z,h) in enumerate(((0,3,11.5,2.6),(4,7,14.3,1.1),(1,2,22.9,5),(5,8,26,4),(2,5,19.1,1.2),(0,2,34.7,1.4),(5,7,3.9,4.6),(3,4,30.5,2.2),(6,8,34.7,3))): m.box(cols[a]+.3,yf-.1,z,cols[c]-.3,yf+.5,z+h,C,skip='sb')
                    for i in range(8): m.box(cols[i]+1.4,y+.02,6.8,cols[i]+1.7,yf,11,C,skip='sbt')
                m.box(x0,y,H-.2,x1,yf+.1,H+1.5,C,skip='sb')
    for s in (1,-1): m.box(s*L/2,-yf,-3,s*(L/2-.3),yf,H+1.5,C,skip='b')                                             # end walls
    for z in (8,16,24,32):
        for s in (1,-1): m.box(s*(L/2+.02),-1.5,z,s*(L/2+.06),1.5,z+2.2,G,skip='tb')
    m.box(-L/2,-yf+1.9,H,L/2,yf-1.9,H+.05,RF,skip='bsewn')
    for b in range(1,nb): x=-L/2+b*bl; m.box(x-.26,-yf+.5,-3,x+.26,yf-.5,H+1.2,C,skip='bew',tint=(.35,.35,.35))
    # roof terrace: restaurant, stair heads, curved screens
    m.box(-34,-6,H,4,5,H+5.2,C,skip='b',top=RF); m.box(-33,5,H+.9,3,5.05,H+4.2,G,skip='s'); m.box(-36,-7,H+5.2,6,6.5,H+5.7,C)
    m.box(-112,-4,H,-98,3,H+3.6,C,skip='b',top=RF); m.box(58,-3.5,H,74,4,H+4.2,C,skip='b',top=RF); m.box(100,-3,H,108,3,H+3.4,C,skip='b',top=RF)
    q=[(22+7*math.cos(a),7*math.sin(a)*.8) for a in lin(R(-20),R(200),12)]; m.prism(q+[(x+(22-x)*.05,y*.95) for x,y in q[::-1]],H,H+4.6,C)
    for x in (40,46,52): m.cyl((x,0,H),1.1,3.8,10,C)
    # ramp towers: solid concrete, little square openings climbing with the zigzag ramps
    for x0,x1,ya,yb,h,s in ((48.5,57.5,yf-.5,24.5,36.4,1),(-90,-81,yf-.5,24.5,36.4,-1)):
        with m.push(rz=0 if s>0 else math.pi):
            if s<0: x0,x1=-x1,-x0
            m.xprism([(ya,-3),(yb,-3),(yb,h-3.2),(yb-2.6,h),(ya,h+1.6)],x0,x1,C)
            for lv in range(8):
                for i in range(6):
                    t=(i+.5)/6; yy=ya+2+(yb-ya-4)*t; z=1.7+lv*4.2+(t if lv%2 else 1-t)*3.6
                    for X,sk in ((x1,'w'),(x0,'e')): m.face([(X+(.03 if sk=='w' else -.03),yy+(.42 if sk=='w' else -.42)*a,z+b) for a,b in ((-1,0),(1,0),(1,.85),(-1,.85))],G)
            for lv in range(1,9): m.face([(x1-1.2,yb+.03,lv*4.0-1),(x0+1.2,yb+.03,lv*4.0-1),(x0+1.2,yb+.03,lv*4.0-.1),(x1-1.2,yb+.03,lv*4.0-.1)],G)
            m.box((x0+x1)/2-.2,yb,0,(x0+x1)/2+.2,yb+.25,h-3.6,C,skip='s')
    return m,dict(footprint=[255.5,61.0],body=[255.5,20.5],height=45.5)

def high_court():
    m=M(); W=108.3; D=33.8; X=W/2; yf=D/2; n=11; b=W/n; zt=19.6; zs=14.9
    # parasol roof: eleven vaults running front to back, edges tipped up
    lift=lambda y:.9*(abs(y)/(yf))**2
    ys=lin(-yf-.6,yf+1.6,8)
    for i in range(n):
        x0=-X+i*b; seg=10
        arc=[(x0+.35+(b-.7)*k/seg,zs+3.3*math.sin(math.pi*k/seg)**.72) for k in range(seg+1)]
        m.surf(lambda u,v:(arc[round((1-u)*seg)][0],ys[round(v*8)],arc[round((1-u)*seg)][1]+lift(ys[round(v*8)])),seg,8,C,crease=70)
        for y,sg in ((ys[-1],1),(ys[0],-1)):
            for k in range(seg):
                (xa,za),(xb,zb)=arc[k],arc[k+1]; q=[(xa,y,za+lift(y)),(xb,y,zb+lift(y)),(xb,y,zt+lift(y)),(xa,y,zt+lift(y))]; m.face(q[::-1] if sg>0 else q,C)
    for i in range(n+1):                                                     # piers between the vaults
        x=-X+i*b; a,c=(x-.35 if i else x),(x+.35 if i<n else x); 
        for y0,y1 in zip(ys,ys[1:]):
            m.face([(a,y1,zs+lift(y1)),(c,y1,zs+lift(y1)),(c,y0,zs+lift(y0)),(a,y0,zs+lift(y0))][::1],C)
        for y,sg in ((ys[-1],1),(ys[0],-1)): q=[(a,y,zs+lift(y)),(c,y,zs+lift(y)),(c,y,zt+lift(y)),(a,y,zt+lift(y))]; m.face(q[::-1] if sg>0 else q,C)
        if not 7.9<i<9.1: m.box(max(x-.35,-X),-yf+2.5,11.5,min(x+.35,X),yf-1.2,zs+.45,C,skip='bt')
    m.surf(lambda u,v:(-X+W*u,ys[round(v*8)],zt+lift(ys[round(v*8)])),4,8,RF); 
    for s in (1,-1): m.raw([(s*X,y,zz) for y in ys for zz in (zs+lift(y),zt+lift(y))],[(2*k,2*k+2,2*k+3,2*k+1)[::s] for k in range(8)],C)
    # body: entrance hall is open between x=ex0..ex1 (left of centre for the viewer), eight courts right of it, chief justice's court left
    ex0,ex1=19.3,39.2; H=12.6; yb=yf-3.2
    for a,c in ((-X+.4,ex0),(ex1,X-.4)): m.box(a,-yf+1,-3,c,yb,H,C,skip='bt'); m.box(a,-yf+1,H-.02,c,yb,H,RF,skip='bsewn')
    for k in range(8):                                                       # eight standard courts
        x0=-X+.6+k*(ex0+X-.9)/8; x1=x0+(ex0+X-.9)/8-.25
        court(m,x0,x1,yb,H,yf+.3,4)
    court(m,ex1+.4,X-.5,yb,H+1.0,yf+.3,6)
    # three pylons, full height, green / yellow / red from the viewer's left
    for x,c in ((35.2,GR),(29.2,YE),(23.2,RE)):
        m.box(x-.95,-4.5,-3,x+.95,yf+.9,zs+2.9,'vcol',skip='b',tint=c)
    m.box(ex0,-yf+1,H-.5,ex1,-6,H,C); m.box(ex0,-13.5,-3,ex1,-13,H,C,skip='bt')
    for z,(ya,yc) in ((0,(-6,-12.5)),(3.4,(-12.5,-6)),(6.8,(-6,-12.5))):                # zigzag ramps behind the pylons
        for a,c,za,zc in ((ex0,(ex0+ex1)/2,z,z+1.7),((ex0+ex1)/2,ex1,z+1.7,z+3.4)):
            m.beam((a,ya,za),(c,ya,zc),3,.3,C); m.beam((a,ya+1.4,za+.65),(c,ya+1.4,zc+.65),.16,1.0,C)
    m.box(ex0,-13,-3,ex1,yf+3,.12,'sidewalk',skip='b')
    # rear facade and the low annex seen in the footprint
    with m.push((0,-yf+1,0),rz=math.pi): grid(m,-X+1,X-1,1,H-.6,.03,1.2,lin(-X+1,X-1,36),(4.2,8.2),tv=.2,th=.3)
    m.box(X-29,-31,-3,X,-yf+1,7.6,C,skip='b',top=RF)
    with m.push((X-14.5,-31,0),rz=math.pi): grid(m,-12.4,12.4,1,6.8,.03,.8,lin(-12.4,12.4,8),(3.9,),tv=.2,th=.3)
    for s,x in ((1,X-.4),(-1,-X+.4)):                                             # end walls: a few deep slots
        for i in range(4): m.box(x,-10+i*6,2,x+s*.03,-8.8+i*6,10,G,skip='tb')
    return m,dict(footprint=[108.3,49.0],height=21.0)
def court(m,x0,x1,yb,H,yf,nx):
    xs=lin(x0,x1,nx); d=yf-yb
    m.face([(x1,yb+.04,.6),(x0,yb+.04,.6),(x0,yb+.04,H),(x1,yb+.04,H)],G)
    for i,x in enumerate(xs): t=.24 if i in (0,nx) else .1; m.box(x-t,yb,-3,x+t,yf,H,C,skip='sb')
    for z in (.6,4.5,5.6,8.2,10.7,H-.12): m.box(x0,yb,z-.14,x1,yf+.03,z+.14,C,skip='sew')
    fine=lin(x0,x1,nx*3)
    for i,x in enumerate(fine):                                                # the denser lower screen
        if i%3: m.box(x-.06,yf-1.5,.7,x+.06,yf-.1,4.4,C,skip='sbt')
    m.box(x0,yf-1.5,2.5,x1,yf-.08,2.64,C,skip='sew')

def open_hand_vane():
    """the rotating enamelled-steel hand (about 14 m x 9.5 m x 1.6 m), built as a union of flattened tapered limbs and remeshed"""
    import bmesh
    bm=bmesh.new()
    def ball(x,z,r,y=0,fy=.42):
        bmesh.ops.create_uvsphere(bm,u_segments=14,v_segments=8,radius=1,matrix=Matrix.Translation((x,y,z))@Matrix.Diagonal((r,max(r*fy,.3),r,1)))
    def limb(pts,rs,fy=.42,n=7):
        for (a,b,ra,rb) in zip(pts,pts[1:],rs,rs[1:]):
            for i in range(n): t=i/(n-1); ball(a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,ra+(rb-ra)*t,(a[2] if len(a)>2 else 0)*(1-t)+(b[2] if len(b)>2 else 0)*t,fy)
    # viewer facing the front sees +x on the left: thumb on the left, three fused fingers, little finger spread to the right like a wing
    limb([(0,-.2),(.05,1.2),(.15,2.4),(.2,3.8)],[.75,1.05,1.7,2.55],.2)                                                     # wrist -> palm
    limb([(1.0,4.4),(.9,6.6)],[2.1,1.75],.2); limb([(-.9,4.3),(-.95,6.6)],[2.3,1.8],.2); limb([(-2.2,4.4),(-2.5,5.4)],[1.5,1.15],.24)
    limb([(1.3,3.4),(2.9,4.3,.1),(4.1,5.3,.2),(4.75,6.5,.25),(4.7,7.7,.25)],[1.35,1.2,1.05,.86,.58],.36)                    # thumb
    limb([(1.75,6.6),(1.95,8.8),(1.95,10.6),(1.85,11.4)],[1.08,1.06,.98,.78],.3)                                               # three broad fingers, slits between them
    limb([(-.1,6.8),(-.08,9.6),(-.05,12.1),(-.1,12.9)],[1.08,1.06,1.0,.78],.3)
    limb([(-1.95,6.4),(-2.1,8.6),(-2.15,10.2),(-2.1,10.9)],[1.08,1.04,.96,.76],.3)
    limb([(-2.3,4.6),(-3.6,6.0,-.1),(-4.6,7.5,-.2),(-5.3,8.5,-.25),(-6.2,8.9,-.25)],[1.35,1.12,.95,.74,.42],.34)            # little finger / wing
    for sd in (1,-1): limb([(1.6,3.3,.5*sd),(.4,4.0,.62*sd),(-.5,5.2,.62*sd),(-.9,6.4,.5*sd)],[.16,.2,.2,.14],1.0)              # raised life line
    me=bpy.data.meshes.new('h'); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new('h',me); bpy.context.scene.collection.objects.link(o)
    r=o.modifiers.new('r','REMESH'); r.mode='VOXEL'; r.voxel_size=.13; s=o.modifiers.new('s','SMOOTH'); s.iterations=5; s.factor=.5; d=o.modifiers.new('d','DECIMATE'); d.ratio=.13
    bpy.context.view_layer.update(); e=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); V=[tuple(v.co) for v in e.vertices]; F=[tuple(p.vertices) for p in e.polygons]; bpy.data.objects.remove(o)
    return V,F
def open_hand():
    m=M(); a,b=14.6,19.9; w=.45
    # "Trench of Consideration": terrain cannot be dug, so the sunken court is enclosed by battered earth-side walls with seating inside
    for s in (1,-1): m.box(s*a,-b,-2.5,s*(a-w),b,2.3,C,skip='b')
    m.box(-a,-b,-2.5,a,-b+w,2.3,C,skip='b'); m.box(-a,b-w,-2.5,-3.2,b,2.3,C,skip='b'); m.box(3.2,b-w,-2.5,a,b,2.3,C,skip='b')
    m.box(-a+w,-b+w,-2.5,a-w,b-w,.06,'sidewalk',skip='bsewn')
    for i in range(4):
        d=1.05*(4-i); z=.45*(i+1); m.box(-a+w,-b+w+0,.06,-a+w+d,b-6,z,C,skip='bws'); m.box(a-w-d,-b+w,.06,a-w,b-6,z,C,skip='bes')
    m.box(-4.4,-b+w,.06,4.4,-b+w+5,1.1,C,skip='b'); m.box(-1.3,-b+w+1.2,1.1,1.3,-b+w+1.8,2.5,C,skip='b')              # speaker's platform and rostrum
    m.box(-9.5,-b-.2,2.3,9.5,-b+.7,3.1,C)
    m.prism([(-3.2,b),(3.2,b),(3.2,b+6),(-3.2,b+6)],-2.5,.06,'sidewalk')
    m.prism([(-2.5,-2.5),(2.5,-2.5),(2.5,2.5),(-2.5,2.5)],-2.5,.55,C); m.lathe([(1.25,.5),(1.05,4),(.95,9.2),(.95,10.4)],8,C,smooth=False,off=R(22.5),capt=True)   # pedestal
    m.box(-1.5,-1.5,9.3,1.5,1.5,9.9,C); m.cyl((0,0,10.4),.55,1.2,14,'metal')
    v=M(); V,F=open_hand_vane(); v.mesh([(x,y,z+.35) for x,y,z in V],F,'hand_steel',smooth=True,crease=60)
    v.cyl((0,0,-.5),.62,1.2,14,'metal')
    return m,dict(footprint=[29.3,46.0],height=26.0,rotor='open_hand_vane',_child=('open_hand_vane',v,(0,0,11.9)))

def tower_of_shadows():
    m=M(); a=7.7; H=15.4
    m.box(-a-1,-a-1,-2.5,a+1,a+1,.15,'sidewalk',skip='b')
    m.box(-a-.3,-a-.3,H-1.5,a+.3,a+.3,H,C,top=RF); m.box(-a,-a,8.05,a,a,8.4,C)
    for x,y in ((-3.4,-3.2),(3.4,-3.2),(-3.4,3.6),(3.4,3.6)): m.box(x-.38,y-.38,0,x+.38,y+.38,H-1.5,C,skip='bt')
    for k,(px,py,rz,ang) in enumerate(((a-1.5,0,-R(90),18),(0,-a+1.5,R(180),0),(-a+1.5,0,R(90),-18))):                     # east, south, west screens; the north side stays open
        with m.push((px,py,0),rz=rz):
            for z0,z1,n in ((.15,8.05,6),(8.4,H-1.5,9)):
                for x in lin(-a+.3,a-.3,n):
                    with m.push((x,.75,0),rz=R(ang)): m.box(-.11,-.75,z0,.11,.75,z1,C,skip='bt')
            for z in (2.1,4.1,6.1,10.0,11.7): m.box(-a+.1,.05,z-.09,a-.1,1.5,z+.09,C,skip='')
    m.box(-a,-a,0,-a+.7,-a+.7,H,C,skip='bt'); m.box(a-.7,-a,0,a,-a+.7,H,C,skip='bt'); m.box(-a,a-.5,0,-a+.6,a,H,C,skip='bt'); m.box(a-.6,a-.5,0,a,a,H,C,skip='bt')
    for i in range(9): m.beam((-2+i*0.0,-5.6+i*.95,.3+i*.86),(2,-5.6+i*.95,.3+i*.86),1.0,.14,C)                                 # stair to the upper level
    return m,dict(footprint=[16.0,17.4],height=H)

def geometric_hill():
    m=M(); w=14; h=7.2; d=26                             # +y: concrete relief wall; the grass plane falls away behind it
    m.prism([(-w,0),(w,0),(w,-d),(-w,-d)],-3,lambda x,y:h*(1+y/d) if y>-d else .02,'grass',side=False)
    for s in (1,-1):
        m.xprism([(-d,-3),(0,-3),(0,h+.9),(-d,.7)],s*w-(.5 if s>0 else 0),s*w+(0 if s>0 else .5),C)
    m.box(-w,-.6,-3,w,0,h+.9,C,skip='b')
    # relief: the 24 solar hours drawn as a sine about the horizon line
    q=lambda x:h*.5+2.4*math.cos(x/ (w-2)*math.pi)
    P1=[(x,.0,q(x)) for x in lin(-w+2,w-2,36)]
    for p0,p1 in zip(P1,P1[1:]): m.beam(p0,p1,.36,.42,C,tint=(.62,.6,.56))
    m.box(-w+1.5,0,h*.5-.12,w-1.5,.16,h*.5+.12,C,skip='s',tint=(.62,.6,.56))
    for x in lin(-w+2,w-2,12): m.box(x-.05,0,h*.5-.5,x+.05,.12,h*.5+.5,C,skip='s',tint=(.62,.6,.56))
    with m.push((0,.02,h*.5+2.4),rx=-math.pi/2): m.lathe([(1.15,0),(1.15,.2)],20,'vcol',capt=True,tint=YE)
    m.box(-w-1,0,-3,w+1,7,.1,'sidewalk',skip='bs')
    return m,dict(footprint=[30,33],height=8.1)

def martyrs():
    m=M(); 
    m.box(-9,-14,-3,9,4,.1,'sidewalk',skip='b')
    for s in (1,-1): m.box(s*9,-14,-3,s*8.5,4,4.4,C,skip='b')
    m.box(-9,-14,-3,9,-13.5,4.4,C,skip='b'); m.box(-9,3.5,-3,2,4,4.4,C,skip='b')
    m.xprism([(4,-3),(25,-3),(25,.1),(4,4.2)],-9,-4.4,C); m.xprism([(4,-3),(25,-3),(25,1.1),(4,5.2)],-9.3,-9,C); m.xprism([(4,-3),(25,-3),(25,1.1),(4,5.2)],-4.4,-4.1,C)
    m.cyl((3,-7,0),2.6,.5,24,C); m.cyl((3,-7,.5),.9,3.2,16,C,r2=.6); m.cyl((-3.4,-4,0),1.3,1.1,16,C)
    return m,dict(footprint=[18.6,39.0],height=5.2)
