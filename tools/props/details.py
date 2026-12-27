"""details.glb: the small things of the city (stalls, bins, bicycles, people, boats, birds ...).
  $BL/venv/bin/python tools/props/details.py <work dir> site/assets      (PILPY = a python with PIL, draws the atlas)
One material, one 512 x 512 atlas. Everything else is vertex colour: COLOR_0 = baked AO x tint, alpha = tint group
(255 fixed, 170 first instance tint, 85 second). Quantised: int16 position, int8 normal, uint16 uv, uint8 colour.
Frame while modelling: x right, y towards the road (front), z up, as in lib.py."""
import sys,os,math,random,subprocess,json,struct
HERE=os.path.dirname(os.path.abspath(__file__)); W,OUT=sys.argv[1:3]
# ---------------------------------------------------------------- atlas (pixels, y down)
A=dict(hoardA=(0,0,256,128),hoardB=(256,0,256,128),hoardC=(0,128,192,96),menu=(192,128,64,96),juice=(256,128,160,48),chai=(256,176,160,48),police=(416,128,96,32),tickets=(416,160,96,32),danger=(416,192,32,32),letters=(448,192,64,32),
 manhole=(0,224,96,96),grate=(96,224,96,64),km=(96,288,96,32),leaves=(192,224,128,128),gutter=(320,224,192,64),petals=(320,288,192,64),tar=(0,320,128,96),cycle=(128,352,64,112),worn=(192,352,96,96),breaker=(288,352,224,48),blob=(288,400,64,64),blobq=(352,400,64,64),
 leaf=(416,400,96,96),flower=(0,416,96,96),tuft=(96,464,64,48),useme=(160,464,64,24),chevron=(224,448,64,64),taxi=(288,464,96,32),water=(384,464,32,32),white=(488,500,12,12),glow=(500,500,12,12))
if '--atlas' in sys.argv:
    from PIL import Image,ImageDraw,ImageFont,ImageFilter
    import numpy as np
    rng=np.random.default_rng(7); K=4; im=Image.new('RGBA',(512,512),(0,0,0,0)); F='/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'; F2='/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf'
    def bb(a,s):
        for ax in (0,1): c=np.cumsum(np.pad(a,[(s+1,s) if i==ax else (0,0) for i in range(3)],mode='edge'),ax); n=a.shape[ax]; a=(np.take(c,range(2*s+1,2*s+1+n),ax)-np.take(c,range(0,n),ax))/(2*s+1)
        return a
    def tile(k,fn,bg=None,pad=0):
        x,y,w,h=A[k]; t=Image.new('RGBA',(w*K,h*K),bg or (0,0,0,0)); d=ImageDraw.Draw(t); r=fn(t,d,w*K,h*K); t=r if r is not None else t; t=t.resize((w,h),Image.LANCZOS)
        a=np.asarray(t).astype(np.float32)
        if a[...,3].min()<250:                       # bleed colour outwards so that mip levels have no dark rim
            al=a[...,3:]/255; rgb=a[...,:3].copy(); acc=rgb*al; ww=al.copy()
            for s in (1,2,4,8,16):
                b=bb(acc,s); q=bb(ww,s); m=(ww<.02); acc=np.where(m,b,acc); ww=np.where(m,q,ww)
            rgb=np.where(al>.02,rgb,acc/np.maximum(ww,1e-3)); m=al[...,0]>.3; mean=a[...,:3][m].mean(0) if m.any() else 0; rgb=np.where((al<=.02)&(ww<1e-3),mean,rgb); a=np.concatenate([np.clip(rgb,0,255),a[...,3:]],-1)
        im.paste(Image.fromarray(a.astype(np.uint8),'RGBA'),(x,y))
    def txt(d,s,cx,cy,size,fill,font=F,maxw=1e9):
        while True:
            f=ImageFont.truetype(font,int(size)); b=d.textbbox((0,0),s,font=f)
            if b[2]-b[0]<=maxw or size<8: break
            size*=.94
        d.text((cx-(b[0]+b[2])/2,cy-(b[1]+b[3])/2),s,font=f,fill=fill)
    def grain(t,k=9,keep=True):
        a=np.asarray(t).astype(np.float32); n=rng.normal(0,k,a.shape[:2]); m=np.asarray(Image.fromarray(rng.normal(0,1,(max(2,a.shape[0]//48),max(2,a.shape[1]//48))).astype(np.float32)).resize((a.shape[1],a.shape[0]),Image.BICUBIC)); a[...,:3]=np.clip(a[...,:3]*(1+.05*m[...,None])+n[...,None],0,255); return Image.fromarray(a.astype(np.uint8),'RGBA')
    def h1(t,d,w,h):
        for j in range(h): f=j/h; d.line((0,j,w,j),fill=(int(24+30*f),int(92+44*f),int(58+20*f),255))
        d.ellipse((w*.66,h*.12,w*1.12,h*1.35),fill=(232,196,72,255)); d.rectangle((w*.66,h*.80,w,h),fill=(38,84,46,255))
        for i in range(5): x=w*(.70+.065*i); q=h*(.42+.05*((i*3)%4)); d.ellipse((x-w*.04,q,x+w*.04,q+h*.3),fill=(30,100+8*i,50,255)); d.rectangle((x-w*.004,q+h*.25,x+w*.004,h*.84),fill=(70,48,30,255))
        txt(d,'THE CITY BEAUTIFUL',w*.335,h*.30,h*.17,(250,248,236,255),F2,w*.60); txt(d,'KEEP CHANDIGARH',w*.335,h*.55,h*.13,(248,214,96,255),F2,w*.56); txt(d,'CLEAN AND GREEN',w*.335,h*.72,h*.13,(248,214,96,255),F2,w*.56); return grain(t,5)
    def h2(t,d,w,h):
        d.rectangle((0,0,w,h),fill=(240,238,228,255)); d.rectangle((0,0,w,h*.22),fill=(186,38,28,255)); d.rectangle((0,h*.86,w,h),fill=(28,32,40,255)); txt(d,'ROAD SAFETY MONTH',w*.5,h*.11,h*.12,(255,250,240,255),F2,w*.8)
        txt(d,'DRIVE SLOW',w*.40,h*.42,h*.23,(28,32,40,255),F2,w*.7); txt(d,'someone is waiting at home',w*.40,h*.68,h*.12,(186,38,28,255),F2,w*.7)
        cx,cy=w*.87,h*.53; r=h*.24; d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(196,30,24,255)); r*=.78; d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=(250,250,246,255)); txt(d,'40',cx,cy,h*.24,(20,20,22,255),F2); return grain(t,5)
    def h3(t,d,w,h):
        for j in range(h): f=j/h; c=(int(120+90*f),int(176+40*f),int(214+10*f)) if f<.55 else (int(30+14*(f-.55)),int(84+40*(f-.55)),int(120+50*(f-.55))); d.line((0,j,w,j),fill=(*c,255))
        d.polygon([(0,h*.55),(w*.2,h*.40),(w*.38,h*.5),(w*.6,h*.36),(w*.82,h*.5),(w,h*.42),(w,h*.55)],fill=(74,104,112,255)); d.rounded_rectangle((w*.05,h*.10,w*.95,h*.40),h*.05,fill=(250,248,240,255)); txt(d,'SUKHNA LAKE',w*.5,h*.25,h*.2,(20,70,110,255),F2,w*.84)
        txt(d,'BOATING 8 AM - 6 PM',w*.5,h*.74,h*.15,(255,255,250,255),F2,w*.86); return grain(t,4)
    def board(lines,bg,fg,edge=None):
        def f(t,d,w,h):
            d.rectangle((0,0,w,h),fill=(*bg,255)); 
            if edge: e=h*.05; d.rectangle((e,e,w-e,h-e),outline=(*edge,255),width=int(max(3,h*.03)))
            n=len(lines)
            for i,(s,k) in enumerate(lines): txt(d,s,w*.5,h*(i+.5+.04)/n if n>1 else h*.5,h*k,(*fg,255),F2,w*.86)
            return grain(t,5)
        return f
    tile('hoardA',h1); tile('hoardB',h2); tile('hoardC',h3); tile('menu',board([('MENU',.13),('CHAI  10',.1),('COFFEE  20',.1),('SAMOSA  15',.1),('PAKORA  30',.1),('WATER  20',.1)],(26,34,30),(236,232,214),(120,86,52)))
    tile('juice',board([('FRESH JUICE',.52)],(224,112,22),(255,250,232),(255,226,120))); tile('chai',board([('HOT CHAI',.55)],(142,26,22),(252,226,150),(252,226,150))); tile('police',board([('TRAFFIC POLICE',.46)],(20,44,96),(250,250,246))); tile('tickets',board([('BOAT TICKETS',.46)],(246,240,222),(20,70,110))); tile('letters',board([('LETTERS',.46)],(150,22,16),(250,240,214))); tile('taxi',board([('CHANDIGARH',.40)],(240,196,30),(20,20,22),(20,20,22))); tile('useme',board([('USE ME',.6)],(20,84,48),(250,250,240)))
    def dang(t,d,w,h): d.rectangle((0,0,w,h),fill=(236,190,24,255)); d.polygon([(w*.56,h*.06),(w*.26,h*.42),(w*.46,h*.42),(w*.36,h*.70),(w*.72,h*.30),(w*.50,h*.30)],fill=(20,20,20,255)); txt(d,'DANGER',w*.5,h*.84,h*.2,(180,20,14,255),F2,w*.9)
    tile('danger',dang); tile('water',lambda t,d,w,h:(d.rectangle((0,0,w,h),fill=(24,86,150,255)),txt(d,'WATER',w*.5,h*.5,h*.3,(250,250,250,255),F2,w*.9)) and None)
    def kmf(t,d,w,h): d.rectangle((0,0,w,h),fill=(236,234,224,255)); txt(d,'CHANDIGARH',w*.36,h*.5,h*.36,(24,24,26,255),F2,w*.62); txt(d,'2 km',w*.84,h*.5,h*.46,(24,24,26,255),F2,w*.28); return grain(t,6)
    tile('km',kmf)
    def chev(t,d,w,h):
        d.rectangle((0,0,w,h),fill=(22,22,24,255))
        for i in (0,1): x=w*(.12+.42*i); d.polygon([(x,h*.08),(x+w*.2,h*.08),(x+w*.42,h*.5),(x+w*.2,h*.92),(x,h*.92),(x+w*.22,h*.5)],fill=(240,190,20,255))
    tile('chevron',chev)
    # ---- flat things on the ground
    def disc(t,d,w,h):
        yy,xx=np.mgrid[0:h,0:w].astype(np.float32); x=(xx-w/2)/(w/2); y=(yy-h/2)/(h/2); r=np.hypot(x,y); g=np.full((h,w),74.); ring=np.abs(r-.84)<.03; g[ring]=34; a=(r<.97).astype(np.float32); g[r>.88]=92+14*np.sin(xx/7)[r>.88]
        q=((np.floor(x*9)+np.floor(y*9))%2)==0; u=np.abs((x*9)%1-.5); v=np.abs((y*9)%1-.5); stud=np.where(q,(u<.36)&(v<.13),(v<.36)&(u<.13)); g=np.where((r<.78)&stud,112,g); g=np.where((r<.30),70,g); g=np.where((np.abs(r-.30)<.018),40,g)
        for s in (-1,1): g=np.where((np.abs(x-s*.58)<.09)&(np.abs(y)<.045),16,g)
        g=g+rng.normal(0,7,(h,w)); c=np.stack([g*1.04,g*.98,g*.90,a*255],-1); return Image.fromarray(np.clip(c,0,255).astype(np.uint8),'RGBA')
    def disc2(t,d,w,h): t=disc(t,d,w,h); d=ImageDraw.Draw(t); txt(d,'CHD',w*.5,h*.5,h*.13,(128,120,108,255),F2); return t
    tile('manhole',disc2)
    def grate(t,d,w,h):
        d.rectangle((0,0,w,h),fill=(112,108,100,255)); d.rectangle((w*.05,h*.08,w*.95,h*.92),fill=(58,56,54,255)); n=9
        for i in range(n): x=w*(.10+.8*i/(n-1)); d.rectangle((x-w*.022,h*.16,x+w*.022,h*.84),fill=(12,12,12,255))
        return grain(t,8)
    tile('grate',grate)
    LC=[(150,112,48),(176,132,52),(120,82,38),(92,66,34),(168,150,66),(104,112,48),(134,70,34),(190,160,84)]; PC=[(214,96,40),(226,170,40),(236,196,70),(196,60,34),(150,112,48)]
    def scatter(n,pal,size,shape):
        def f(t,d,w,h):
            for i in range(n):
                if shape=='disc': r=(rng.random()**.62)*.47; a=rng.random()*6.283; x=w*(.5+r*math.cos(a)); y=h*(.5+r*math.sin(a))
                else: x=w*(.03+.94*rng.random()); y=h*(.95-.86*rng.random()**1.9*(.55+.45*math.sin(x/w*9.4)**2))
                s=K*size*(.6+.8*rng.random()); a=rng.random()*6.283; ca,sa=math.cos(a),math.sin(a); c=pal[rng.integers(len(pal))]; k=.62+.5*rng.random(); c=tuple(int(min(255,q*k)) for q in c)
                P=[(-1,0),(-.45,.34),(.2,.36),(.75,.14),(1.05,0),(.75,-.14),(.2,-.36),(-.45,-.34)]; sh=[(x+K*.7+s*(p*ca-q*sa),y+K*.7+s*(p*sa+q*ca)) for p,q in P]; d.polygon(sh,fill=(22,18,14,120)); d.polygon([(x+s*(p*ca-q*sa),y+s*(p*sa+q*ca)) for p,q in P],fill=(*c,255)); d.line([(x-s*ca,y-s*sa),(x+s*ca,y+s*sa)],fill=tuple(int(q*.7) for q in c)+(255,),width=max(1,K//3))
        return f
    tile('leaves',scatter(150,LC,4.6,'disc')); tile('gutter',scatter(230,LC,4.4,'strip')); tile('petals',scatter(330,PC,2.9,'strip'))
    def tar(t,d,w,h):
        P=[]; n=44
        for i in range(n): a=i/n*6.283; ca,sa=math.cos(a),math.sin(a); k=1/max(abs(ca),abs(sa)); q=.90+.05*rng.random(); P.append((w*(.5+.48*q*ca*k),h*(.5+.48*q*sa*k)))
        d.polygon(P,fill=(30,30,32,255)); t=grain(t,11); a=np.asarray(t).copy(); a[...,3]=np.asarray(Image.fromarray(a[...,3]).filter(ImageFilter.GaussianBlur(K*1.2))); return Image.fromarray(a,'RGBA')
    tile('tar',tar)
    def worny(t,lo=.35,hi=.6):
        a=np.asarray(t).astype(np.float32).copy(); hh,ww=a.shape[:2]; n=sum(np.asarray(Image.fromarray(rng.random((max(3,hh//s),max(3,ww//s))).astype(np.float32)).resize((ww,hh),Image.BICUBIC))*q for s,q in ((40,.45),(12,.35),(5,.2))); a[...,3]*=np.clip((n-lo)/(hi-lo),0,1); return Image.fromarray(a.astype(np.uint8),'RGBA')
    def cyc(t,d,w,h):
        c=(226,226,218,255); L=int(w*.055); y0=h*.36
        for x in (.26,.74): r=w*.20; d.ellipse((w*x-r,y0-r,w*x+r,y0+r),outline=c,width=L)
        p=lambda x,y:(w*x,y0+w*y); 
        for a,b in (((.26,0),(.40,-.30)),((.40,-.30),(.50,0)),((.26,0),(.50,0)),((.50,0),(.68,-.30)),((.40,-.30),(.68,-.30)),((.74,0),(.66,-.40)),((.66,-.40),(.78,-.42)),((.40,-.30),(.38,-.38)),((.31,-.39),(.45,-.39))): d.line([p(*a),p(*b)],fill=c,width=L)
        d.polygon([(w*.5,h*.62),(w*.80,h*.78),(w*.62,h*.78),(w*.62,h*.97),(w*.38,h*.97),(w*.38,h*.78),(w*.20,h*.78)],fill=c); return worny(t,.22,.45)
    tile('cycle',cyc)
    def worn(t,d,w,h):
        for i in range(3): d.rectangle((w*(.04+.34*i),h*.03,w*(.04+.34*i+.18),h*.97),fill=(214,214,204,255))
        return worny(t,.42,.66)
    tile('worn',worn)
    def brk(t,d,w,h):
        d.rectangle((0,0,w,h),fill=(44,44,46,255)); n=9
        for i in range(n): x=w*(i+.5)/n; q=w/n*.40; d.polygon([(x-q,h*.98),(x+q,h*.98),(x+q*.34,h*.52),(x-q*.34,h*.52)],fill=(228,176,34,255) if i%2 else (228,226,214,255)); d.polygon([(x-q,h*.02),(x+q,h*.02),(x+q*.34,h*.48),(x-q*.34,h*.48)],fill=(228,226,214,255) if i%2 else (228,176,34,255))
        t=grain(t,9); a=np.asarray(t).astype(np.float32).copy(); n=np.asarray(Image.fromarray(rng.random((14,60)).astype(np.float32)).resize((w,h),Image.BICUBIC)); k=np.clip((n-.68)/.2,0,1)[...,None]; a[...,:3]=a[...,:3]*(1-k*.8)+46*k*.8; e=np.minimum(1,np.minimum(np.arange(h),h-1-np.arange(h))/(h*.05)); a[...,3]*=e[:,None]; return Image.fromarray(a.astype(np.uint8),'RGBA')
    tile('breaker',brk)
    def blob(sq):
        def f(t,d,w,h):
            yy,xx=np.mgrid[0:h,0:w]; x=np.abs((xx-w/2+.5)/(w/2)); y=np.abs((yy-h/2+.5)/(h/2)); 
            if sq: a=np.clip((1-x)/.32,0,1)*np.clip((1-y)/.32,0,1); a=a*a*(3-2*a)
            else: a=np.clip(1-np.hypot(x,y),0,1); a=a*a*(3-2*a); a=np.minimum(1,a*1.35)
            c=np.zeros((h,w,4),np.float32); c[...,:3]=(12,11,10); c[...,3]=a*255; return Image.fromarray(c.astype(np.uint8),'RGBA')
        return f
    tile('blob',blob(0)); tile('blobq',blob(1))
    # ---- planting cards
    def leafc(n,pal,s0,fl=None):
        def f(t,d,w,h):
            L=[]
            for i in range(n): r=(rng.random()**.55)*.44; a=rng.random()*6.283; L.append((rng.random(),w*(.5+r*math.cos(a)),h*(.5+r*math.sin(a)*1.0)))
            L.sort()
            for z,x,y in L:
                s=K*s0*(.75+.5*rng.random()); a=rng.random()*6.283; ca,sa=math.cos(a),math.sin(a); c=pal[rng.integers(len(pal))]; k=.45+.62*z; c=tuple(int(min(255,q*k)) for q in c); P=[(-1,0),(-.4,.40),(.3,.38),(1,0),(.3,-.38),(-.4,-.40)]; d.polygon([(x+s*(p*ca-q*sa),y+s*(p*sa+q*ca)) for p,q in P],fill=(*c,255)); d.line([(x-s*ca,y-s*sa),(x+s*ca,y+s*sa)],fill=tuple(int(q*.8) for q in c)+(255,),width=K//2)
            if fl:
                for i in range(fl): r=(rng.random()**.6)*.40; a=rng.random()*6.283; x=w*(.5+r*math.cos(a)); y=h*(.5+r*math.sin(a)); s=K*4.4*(.8+.5*rng.random()); k=int(255-60*rng.random()); FC=[(226,46,60),(246,190,44),(250,246,240),(236,96,150),(240,120,34)][int(rng.integers(5))]; [d.ellipse((x+s*.62*math.cos(b)-s*.5,y+s*.62*math.sin(b)-s*.5,x+s*.62*math.cos(b)+s*.5,y+s*.62*math.sin(b)+s*.5),fill=tuple(int(q*k/255) for q in FC)+(255,)) for b in (0,1.257,2.513,3.77,5.026)]; d.ellipse((x-s*.3,y-s*.3,x+s*.3,y+s*.3),fill=(250,214,90,255))
        return f
    G=[(104,146,56),(118,162,66),(84,126,50),(138,172,76),(98,136,62)]; tile('leaf',leafc(150,G,8.4)); tile('flower',leafc(90,G,7.6,34))
    def tuft(t,d,w,h):
        for i in range(60): x=w*(.12+.76*rng.random()); q=(rng.random()-.5)*w*.5; y=h*(.05+.55*rng.random()); k=.6+.6*rng.random(); c=(int(120*k),int(134*k),int(58*k),255); d.polygon([(x-K*1.1,h),(x+K*1.1,h),(x+q,y)],fill=c)
    tile('tuft',tuft)
    for k,c in (('white',(255,255,255,255)),('glow',(255,255,255,255))): x,y,w,h=A[k]; im.paste(c,(x-2 if k=='white' else x,y-4,x+w,y+h))
    im.save(W+'/details_atlas_full.png'); im.save(W+'/details_atlas.webp',quality=84,alpha_quality=90,method=6,exact=True); print('atlas',os.path.getsize(W+'/details_atlas.webp')); sys.exit()
# ---------------------------------------------------------------- models
sys.path.insert(0,HERE)
from lib import *
import lib
for k in ('v','ta','tb'): MATS[k]=((1,1,1),.7,0,{})
MATS['at']=((1,1,1),.7,0,{'map':0}); MATS['gl']=((1,1,1),.7,0,{'emit':(1,.85,.6)})
def uvq(k,flip=False,sub=(0,0,1,1)):
    """corners of an atlas cell for a quad listed bottom-left, bottom-right, top-right, top-left as the reader sees it"""
    x,y,w,h=A[k]; e=.5; x0,x1,y0,y1=x+e+sub[0]*(w-2*e),x+e+sub[2]*(w-2*e),y+e+sub[1]*(h-2*e),y+e+sub[3]*(h-2*e); q=[(x0/512,y1/512),(x1/512,y1/512),(x1/512,y0/512),(x0/512,y0/512)]; return [q[1],q[0],q[3],q[2]] if flip else q
c=srgb; WOOD=c('#7a5333'); WOOD2=c('#94683f'); STEEL=c('#a2a7a9'); DKST=c('#4b4f52'); GREENP=c('#2c6b45'); DGREEN=c('#1f4a33'); CONC=c('#a9a296'); CONCL=c('#c3bdaf'); BRICK=c('#9a5138'); BLKP=c('#1c1d1f'); WHT=c('#e9e7df'); REDP=c('#a92a1d'); YELP=c('#dfa61e'); BLUEP=c('#235a92'); TYRE=c('#1a1a1b'); TERRA=c('#a85a38'); SOIL=c('#4e3a28')
SKIN=[c('#8d5b3c'),c('#74482e'),c('#a26d49')]; HAIR=c('#17130f')
def card(m,p,n,s,cell,tint=(1,1,1),roll=0.,up=.65,r=None,h=None):
    """leaf card, both sides, lit as part of a round bush"""
    n=Vector(n).normalized(); w=Vector((0,0,1)) if abs(n.z)<.9 else Vector((1,0,0)); a=w.cross(n).normalized(); b=n.cross(a); C,S=math.cos(roll),math.sin(roll); a,b=a*C+b*S,b*C-a*S; p=Vector(p); a*=s/2; b*=(h or s)/2; q=[p-a-b,p+a-b,p+a+b,p-a+b]; N=(n*(1-up)+Vector((0,0,1))*up).normalized(); nr=[tuple(N)]*4; uv=uvq(cell)
    m.raw(q,[(0,1,2,3)],'at',tint=tint,uv=[uv],nrm=[nr],ao=1); m.raw(q[::-1],[(0,1,2,3)],'at',tint=tint,uv=[uv[::-1]],nrm=[nr],ao=1)
def sign(m,cx,y,z0,w,h,cell,back=False,**k):
    """printed panel standing in the xz plane, read from +y (the viewer's left is +x)"""
    m.raw([(cx+w/2,y,z0),(cx-w/2,y,z0),(cx-w/2,y,z0+h),(cx+w/2,y,z0+h)],[(0,1,2,3)],'at',uv=[uvq(cell)],**k)
    if back: m.raw([(cx-w/2,y-.001,z0),(cx+w/2,y-.001,z0),(cx+w/2,y-.001,z0+h),(cx-w/2,y-.001,z0+h)],[(0,1,2,3)],'at',uv=[uvq(cell)],**k)
def ball(m,p,r,n,k,mat='v',tint=None,sx=1,sy=1,sz=1,**kw):
    m.push(p); m.lathe([(r*math.sin(math.pi*i/k),-r*sz*math.cos(math.pi*i/k)) for i in range(k+1)],n,mat,sx=sx,sy=sy,tint=tint,crease=80,**kw); m.pop()
def limb(m,P,Rr,n,mat,tint,caps=False): m.tube(P,Rr,n,mat,caps=caps,tint=tint,crease=80)
# ---- people
def person(kind,lod):
    """0 man, 1 woman, 2 man with turban and kurta, 3 man seated (hip at .45), 4 man walking, 5 vendor bending over his stove"""
    m=M(); n=7 if lod==0 else 4; sk=SKIN[[0,2,1,0,2,1][kind]]; hip=.90; lean=0; sit=kind==3; walk=kind==4; top='ta'; bot='tb'
    if sit: hip=.52
    dy=.0; st=.20 if walk else .03
    if kind==1:                                         # long kameez over a salwar, dupatta across the shoulders
        for s in (1,-1): limb(m,[(s*.08,.0,.62),(s*.085,s*st*.3,.34),(s*.075,s*st*.5-.01,.07)],[.085,.075,.045],n,bot,None); m.box(s*.075-.04,s*st*.5-.07,0,s*.075+.04,s*st*.5+.13,.07,'v',tint=c('#5a3424'),skip='b')
        m.lathe([(.20,.50),(.175,.75),(.15,.96),(.135,1.06),(.165,1.24),(.165,1.36),(.06,1.45)],n+1,top,sy=.68,crease=80)
        if lod==0: m.surf(lambda u,v:((u-.5)*.40,.125-.255*v*1.0 if v<.5 else -.125-.02*v,(1.30+.10*math.sin(v*math.pi))-.42*max(0,(v-.45))*1.3),3,5,bot,double=True)
        sh=1.36
    else:
        for s in (1,-1):
            if sit: limb(m,[(s*.10,.0,hip),(s*.12,.42,hip+.02),(s*.12,.42,.07)],[.085,.068,.05],n,bot,None); m.box(s*.12-.045,.35,0,s*.12+.045,.60,.08,'v',tint=c('#2b2019'),skip='b')
            else: f=s*st; limb(m,[(s*.085,0,hip),(s*.095,f*.6+.02,.48),(s*.10,f-.02,.07)],[.088,.066,.05],n,bot,None); m.box(s*.10-.045,f-.09,0,s*.10+.045,f+.16,.08,'v',tint=c('#2b2019'),skip='b')
        z=hip-.90
        if kind==2: m.lathe([(.20,.58+z),(.18,.8+z),(.165,.98+z),(.18,1.2+z),(.19,1.38+z),(.065,1.47+z)],n+1,top,sy=.66,crease=80)
        else: m.lathe([(.15,.86+z),(.165,.92+z),(.155,1.06+z),(.185,1.26+z),(.19,1.38+z),(.065,1.47+z)],n+1,top,sy=.62,crease=80)
        if lod==0 and kind in (0,4): m.lathe([(.157,.90+z),(.160,.935+z)],n+1,'v',sy=.64,tint=c('#241a14'))
        sh=1.38+z
    ax=.20 if kind!=1 else .175; hands=[(1,.24,.06),(-1,.24,.06)]
    if kind in (0,):  hands=[(1,.20,.34),(-1,.25,.03)]           # one hand forward (a cup), one hanging
    if kind==5: hands=[(1,.16,.42),(-1,.18,.40)]
    if sit: hands=[(1,.13,.34),(-1,.13,.34)]
    if walk: hands=[(1,.25,-.16),(-1,.25,.22)]
    for s,hx,hy in hands:
        up=hy>.25; el=(s*(ax+.06),.02 if up else hy*.4,sh-.29); ha=(s*hx,hy,sh-.26 if (up and not sit) else sh-.50); limb(m,[(s*ax,0,sh-.035),el],[.058,.045],n-1,top,None); limb(m,[el,ha],[.040,.032],n-1,'v' if kind!=2 else top,sk if kind!=2 else None)
        if lod==0: ball(m,(ha[0],ha[1]+(.03 if up else 0),ha[2]-(0 if up else .045)),.042,5,3,tint=sk)
    if kind==0 and lod==0: m.cyl((.20,.39,sh-.28),.028,.075,6,'v',r2=.035,tint=c('#d8c9a8'))
    hz=sh+.235; m.lathe([(.048,sh+.05),(.045,sh+.14)],n-1,'v',tint=sk); ball(m,(0,.012,hz),.105,n+1,5 if lod==0 else 3,tint=sk,sx=.80,sy=.92,sz=1.15)
    if kind==2: tc='tb'; ball(m,(0,-.012,hz+.065),.125,n+1,4 if lod==0 else 3,'tb',sx=1.0,sy=1.1,sz=.72); (ball(m,(0,.065,hz-.085),.062,6,3,tint=c('#5d5650'),sx=1.05,sy=.8) if lod==0 else None)
    elif kind==1: ball(m,(0,-.025,hz+.02),.112,n+1,4 if lod==0 else 3,tint=HAIR,sx=.88,sy=.92,sz=1.12); (ball(m,(0,-.12,hz-.03),.05,5,3,tint=HAIR) if lod==0 else None)
    else: ball(m,(0,-.016,hz+.034),.108,n+1,4 if lod==0 else 3,tint=HAIR,sx=.86,sy=.96,sz=1.02)
    return m
# ---- two wheelers
def wheelx(m,y,r,w,n,spokes=True,rim=STEEL,lod=0):
    """wheel in the yz plane"""
    m.push((0,y,r),ry=math.pi/2)
    if w>.05: m.lathe([(r*.60,-w*.42),(r*.92,-w/2),(r,0),(r*.92,w/2),(r*.60,w*.42)],n,'v',tint=TYRE,crease=50); m.lathe([(r*.62,-w*.30),(0,-w*.36)],n,'v',tint=rim,smooth=False,inside=True); m.lathe([(0,w*.36),(r*.62,w*.30)][::-1],n,'v',tint=rim,smooth=False)
    else:
        m.lathe([(r-.028,-w/2),(r,-w/2),(r,w/2),(r-.028,w/2),(r-.028,-w/2)],n,'v',tint=TYRE,smooth=False)
        for i in range(5 if lod==0 else 2): a=i*math.pi/(5 if lod==0 else 2); d=(math.cos(a)*(r-.02),math.sin(a)*(r-.02)); e=.006; m.raw([(d[0],d[1],0),(-d[0],-d[1],0),(-d[0]+e*d[1]/r,-d[1]-e*d[0]/r,0),(d[0]+e*d[1]/r,d[1]-e*d[0]/r,0)],[(0,1,2,3),(3,2,1,0)],'v',tint=STEEL,ao=.8)
    m.pop()
def bicycle(lod):
    m=M(); r=.33; n=16 if lod==0 else 9
    m.push(ry=R(7))
    for y in (-.52,.52): wheelx(m,y,r,.035,n,lod=lod)
    t=.016; k=4 if lod==0 else 3; F=lambda P,rr=t,mat='ta',tint=None: m.tube(P,rr,k,mat,caps=False,tint=tint)
    F([(0,-.10,.30),(0,.36,.72)]); F([(0,-.26,.78),(0,.36,.80)]); F([(0,-.10,.30),(0,-.30,.92)]); F([(0,.52,.33),(0,.36,.84),(0,.34,.98)])
    for s in (1,-1): F([(s*.035,-.52,.33),(s*.02,-.10,.30)],.010); F([(s*.035,-.52,.33),(0,-.26,.78)],.010)
    m.tube([(.27,.20,1.0),(.24,.33,1.01),(0,.36,.99),(-.24,.33,1.01),(-.27,.20,1.0)],.013,k,'v',caps=False,tint=STEEL)
    m.xprism([(-.44,.95),(-.18,.93),(-.17,.965),(-.30,.985),(-.46,1.0)],-.055,.055,'v',tint=BLKP)
    if lod==0:
        m.push((.05,-.10,.30),ry=math.pi/2); m.cyl((0,0,0),.085,.01,10,'v',capb=True,tint=DKST); m.pop(); m.beam((.07,-.10,.30),(.07,-.02,.15),.012,.02,'v',tint=STEEL); m.beam((-.07,-.10,.30),(-.07,-.18,.45),.012,.02,'v',tint=STEEL); m.box(-.12,-.06,.135,-.05,.02,.16,'v',tint=BLKP) ; m.box(-.06,-.68,.70,.06,-.32,.715,'v',tint=DKST); m.beam((.05,-.66,.70),(.04,-.52,.34),.012,.012,'v',tint=DKST); m.beam((-.05,-.66,.70),(-.04,-.52,.34),.012,.012,'v',tint=DKST)
        m.lathe([(r+.025,-.03),(r+.03,0),(r+.025,.03)],9,'v',a0=R(20),a1=R(170),tint=BLKP) if False else None
    m.pop(); m.beam((-.03,-.12,.30),(-.20,-.16,.0),.018,.018,'v',tint=DKST); return m
def scooter(lod):
    """parked scooter, front to +y"""
    m=M(); n=12 if lod==0 else 7; m.push(ry=R(6)); s=5 if lod==0 else 3
    for y in (-.60,.62): wheelx(m,y,.225,.10,n,lod=lod)
    sec=lambda P,mat='ta',tint=None,cr=60: m.raw([p for row in P for p in row],[(j*len(P[0])+i,j*len(P[0])+(i+1)%len(P[0]),(j+1)*len(P[0])+(i+1)%len(P[0]),(j+1)*len(P[0])+i) for j in range(len(P)-1) for i in range(len(P[0]))],mat,smooth=True,crease=cr,tint=tint)
    def ring(y,w,z0,z1): return [(w*.55,y,z1),(w,y,z1-.07),(w*.92,y,z0),(-w*.92,y,z0),(-w,y,z1-.07),(-w*.55,y,z1)][::-1]
    sec([ring(-.98,.05,.52,.66),ring(-.88,.13,.42,.72),ring(-.62,.18,.34,.74),ring(-.30,.18,.30,.72),ring(-.12,.15,.26,.60),ring(-.06,.13,.24,.36)]); m.raw(ring(-.98,.05,.52,.66),[tuple(range(6))[::-1]],'ta')
    m.box(-.16,-.10,.22,.16,.34,.30,'v',tint=BLKP)                                                    # foot board
    sec([ring(.32,.18,.24,.34),ring(.42,.20,.30,.62),ring(.40,.17,.45,.88)][::1]); m.raw([(-.19,.335,.28),(.19,.335,.28),(.16,.36,.86),(-.16,.36,.86)],[(0,1,2,3)],'v',tint=BLKP) ; m.raw([(.20,.445,.28),(-.20,.445,.28),(-.15,.40,.90),(.15,.40,.90)],[(0,1,2,3)],'ta')
    m.lathe([(.15,.28),(.17,.40),(.10,.50)],s+3,'ta',sx=.62,sy=1.45) if False else None
    m.push((0,.62,.225),ry=math.pi/2); m.lathe([(.26,-.075),(.275,0),(.26,.075)],7 if lod==0 else 4,'ta',a0=R(150),a1=R(262)); m.pop()
    m.xprism([(-.92,.735),(-.12,.715),(-.10,.75),(-.40,.80),(-.70,.825),(-.93,.80)],-.135,.135,'v',tint=c('#1f1c1a'))          # seat
    m.xprism([(.34,.88),(.50,.90),(.50,1.0),(.40,1.06),(.32,1.02)],-.11,.11,'ta'); m.box(-.055,.50,.92,.055,.515,1.0,'v',tint=c('#e8ecec'))
    m.tube([(.34,.24,1.02),(.10,.36,1.04),(-.10,.36,1.04),(-.34,.24,1.02)],.017,s,'v',tint=BLKP,caps=False)
    if lod==0:
        for q in (1,-1): m.beam((q*.24,.33,1.04),(q*.27,.36,1.22),.010,.010,'v',tint=BLKP); m.box(q*.27-.05,.35,1.20,q*.27+.05,.365,1.28,'v',tint=BLKP)
        m.box(-.05,-.995,.56,.05,-.98,.64,'v',tint=c('#b01a12')); m.box(-.09,-1.01,.40,.09,-1.0,.50,'v',tint=WHT); m.tube([(.12,-.20,.24),(.15,-.55,.25),(.15,-.86,.30)],[.03,.04,.04],6,'v',tint=DKST); m.beam((0,-.86,.42),(0,-1.0,.40),.14,.012,'v',tint=BLKP)
    m.pop(); m.beam((-.05,-.18,.24),(-.23,-.22,.0),.02,.02,'v',tint=DKST); return m
# ---- stalls
def umbrella(m,p,r,h,n,mat='ta',tint=None):
    x,y=p; m.cyl((x,y,0),.022,h,5,'v',tint=STEEL,cap=False); k=n; V=[(x,y,h+.02)]+[(x+r*math.cos(i/k*6.283),y+r*math.sin(i/k*6.283),h-.42) for i in range(k)]+[(x+r*.98*math.cos(i/k*6.283),y+r*.98*math.sin(i/k*6.283),h-.60) for i in range(k)]
    for i in range(k): j=(i+1)%k; mt=mat if i%2 else 'v'; tt=tint if i%2 else WHT; m.raw([V[0],V[1+i],V[1+j]],[(0,1,2)],mt,tint=tt,ao=1); m.raw([V[0],V[1+i],V[1+j]],[(2,1,0)],mt,tint=tuple(.45*q for q in tt) if tt else (.45,.45,.45),ao=1); m.raw([V[1+i],V[1+k+i],V[1+k+j],V[1+j]],[(0,1,2,3),(3,2,1,0)],mt,tint=tt,ao=.9)
def kettle(m,p,s=1.,t=STEEL): m.push(p,sc=s); m.lathe([(.09,0),(.13,.05),(.12,.13),(.06,.18),(.02,.21)],8,'v',tint=t,crease=60); m.beam((.10,0,.08),(.21,0,.17),.03,.025,'v',tint=t); m.tube([(-.09,0,.15),(0,0,.28),(.09,0,.15)],.010,3,'v',tint=BLKP,caps=False); m.pop()
def chai_stall(lod):
    """timber counter under a tin roof, shelves with jars, stove and kettle, menu board"""
    m=M(); w,d=1.25,.72
    for x in (-w,w): m.box(x-.04,-d-.04,-.1,x+.04,-d+.04,2.28,'v',tint=WOOD,skip='b'); m.box(x-.04,d-.04,-.1,x+.04,d+.04,2.42,'v',tint=WOOD,skip='b')
    m.box(-w-.05,.36,.0,w+.05,.80,.88,'ta',skip='bt'); m.box(-w-.10,.30,.88,w+.10,.88,.93,'v',tint=WOOD2); m.box(-w-.02,-.80,.0,w+.02,-.72,1.02,'v',tint=BLUEP,skip='b')
    if lod==0:                                                                                                          # corrugated roof
        N=14; P=lambda i:(-1.55+3.1*i/N,.028*(1 if i%2 else -1)); V=[(P(i)[0],y,z+P(i)[1]) for y,z in ((-1.05,2.27),(1.22,2.50)) for i in range(N+1)]; F=[(i,i+1,N+2+i,N+1+i) for i in range(N)]; m.raw(V,F,'v',tint=c('#8d9190')); m.raw(V,[f[::-1] for f in F],'v',tint=c('#5d5f5e'))
        for z in (1.25,1.62): m.box(-w,-.78,z,w,-.56,z+.03,'v',tint=WOOD2)
        r=random.Random(4); J=[c('#c98a2c'),c('#8a3b1f'),c('#d8c79a'),c('#6d7f3a'),c('#b8432c'),c('#e0dccd')]
        for z in (1.28,1.65):
            for i in range(8): m.cyl((-1.06+i*.30,-.67,z),.062,.17,5,'v',tint=J[(i*3+int(z*10))%6]) 
        m.box(.42,.42,.93,.98,.80,1.02,'v',tint=DKST); m.lathe([(.05,1.02),(.13,1.04),(.0,1.06)],7,'v',tint=BLKP) if False else None; kettle(m,(.58,.60,1.02),1.15); m.push((.84,.60,1.02)); m.lathe([(.09,0),(.12,.10)],8,'v',tint=STEEL); m.lathe([(.115,.085),(0,.085)],8,'v',tint=c('#9c6a3c')); m.pop()
        for i in range(5): m.cyl((-.95+i*.085,.72,.93),.030,.085,6,'v',r2=.036,tint=c('#cfa56a'))
        for i in range(3): m.cyl((-.32+i*.20,.62,.93),.085,.20,8,'v',tint=[c('#c79a4a'),c('#a9602c'),c('#d7c08a')][i]); m.cyl((-.32+i*.20,.62,1.13),.088,.03,8,'v',tint=REDP)
        m.cyl((1.05,-.2,.02),.17,.52,8,'v',tint=REDP); m.cyl((1.05,-.2,.54),.05,.12,6,'v',tint=DKST)
    else: m.raw([(-1.55,-1.05,2.27),(1.55,-1.05,2.27),(1.55,1.22,2.50),(-1.55,1.22,2.50)],[(0,1,2,3),(3,2,1,0)],'v',tint=c('#83878a')); m.box(-w,-.70,1.28,w,-.60,1.80,'v',tint=c('#a5743a'))
    m.box(-1.5,1.17,2.16,1.5,1.20,2.52,'v',tint=c('#7a1814')); sign(m,0,1.205,2.17,2.9 if False else 1.17,.35,'chai',ao=1); sign(m,-.62,.805,.10,.42,.62,'menu',ao=.95)
    ball(m,(.55,.55,2.05),.055,6,3,'gl',tint=(1,.9,.7),ao=1); return m
def juice_cart(lod):
    """hand cart on bicycle wheels with fruit pyramids and a big umbrella"""
    m=M(); m.box(-.85,-.45,.62,.85,.45,.68,'v',tint=WOOD2); m.box(-.85,.43,.40,.85,.46,.62,'ta'); m.box(-.85,-.46,.40,.85,-.43,.62,'ta'); m.box(-.86,-.43,.40,-.83,.43,.62,'ta'); m.box(.83,-.43,.40,.86,.43,.62,'ta'); sign(m,0,.465,.415,.66,.195,'juice',ao=1)
    for x in (-.80,.80): m.box(x-.025,-.40,0,x+.025,-.35,.62,'v',tint=WOOD,skip='bt')
    for s in (1,-1): m.push((s*.45,.30,0),rz=math.pi/2); wheelx(m,0,.30,.035,14 if lod==0 else 8,lod=lod); m.pop()
    r=random.Random(9)
    if lod==0:
        for i,(x,col) in enumerate(((-.60,c('#e07a16')),(-.22,c('#b32a1c')),(.16,c('#d9b02c')))):
            for l,k in ((0,3),(1,2),(2,1)):
                for a in range(k):
                    for b in range(k): ball(m,(x+(a-(k-1)/2)*.115,.10+(b-(k-1)/2)*.115,.735+l*.085),.060,5,3,tint=col,ao=.95-.12*(2-l)) if (l or a in(0,k-1) or b in (0,k-1)) else None
        m.box(.42,-.20,.68,.76,.22,.98,'v',tint=STEEL); m.cyl((.59,0,.98),.07,.18,8,'v',r2=.10,tint=STEEL); 
        for i in range(4): m.cyl((-.62+i*.1,.36,.68),.032,.11,6,'v',r2=.038,tint=c('#e6b04a'))
    else:
        for x,col in ((-.60,c('#e07a16')),(-.22,c('#b32a1c')),(.16,c('#d9b02c'))): m.push((x,.10,.68),rz=math.pi/4); m.lathe([(.24,0),(0,.30)],4,'v',tint=col,smooth=False); m.pop()
        m.box(.42,-.20,.68,.76,.22,1.05,'v',tint=STEEL)
    umbrella(m,(.05,-.32),1.15,2.35,8); return m
def stool(lod):
    m=M(); m.lathe([(.15,0),(.115,.42),(.16,.43),(.16,.47),(0,.47)],7,'ta',crease=40); return m
def booth(lod):
    """traffic police booth: octagonal cabin with windows all round and a flat hat roof"""
    m=M(); n=8; o=math.pi/8; L=lambda P,mat,**k:m.lathe(P,n,mat,off=o,smooth=False,**k)
    L([(1.05,-.1),(1.05,.16)],'v',tint=CONC,capt=True); L([(.86,.16),(.86,1.02)],'v',tint=c('#2a5aa0')); L([(.87,.86),(.87,1.02)],'v',tint=WHT) ; L([(.85,1.02),(.85,1.98)],'v',tint=c('#25343c')); L([(.88,1.98),(.88,2.14),(1.22,2.18),(1.22,2.28),(.30,2.52),(0,2.55)],'v',tint=WHT); L([(1.22,2.18),(.6,2.14)][::-1],'v',tint=c('#8f8d86'),inside=False)
    for i in range(8): a=o+i*math.pi/4; q=.862; m.push((q*math.cos(a),q*math.sin(a),0),rz=a); m.box(-.04,-.045,1.02,.03,.045,1.98,'v',tint=WHT,skip='bt'); m.pop()
    for a in (0,math.pi/2,math.pi,-math.pi/2):
        with m.push(rz=a): sign(m,0,.86*math.cos(math.pi/8)+.015,.42,.62,.21,'police',ao=1); sign(m,0,1.22*math.cos(math.pi/8)+.002,2.19,.01,.01,'police') if False else None
    m.cyl((0,0,2.52),.03,.5,5,'v',tint=STEEL); ball(m,(0,0,3.05),.09,7,4,'v',tint=c('#b3261c')); return m
def ticket(lod):
    """boat ticket window at the lake"""
    m=M(); m.box(-1.3,-.8,-.2,1.3,.8,.12,'v',tint=CONC,skip='b'); m.box(-1.15,-.65,.12,1.15,.65,2.35,'v',tint=c('#e4dcc6'),skip='bt'); m.box(-1.6,-1.05,2.35,1.6,1.25,2.45,'v',tint=c('#93452f')); m.box(-1.45,-.9,2.45,1.45,1.05,2.55,'v',tint=c('#7f3a28'))
    m.box(-.75,.64,1.0,.75,.665,1.75,'v',tint=c('#1f2b31')); m.box(-.85,.65,.93,.85,.92,.99,'v',tint=WHT); m.box(-.02,.66,1.0,.02,.68,1.75,'v',tint=WHT); sign(m,0,.67,1.86,1.2,.38,'tickets',ao=1); m.box(-1.3,1.2,1.0,-1.28,1.22,1.0,'v') if False else None; return m
# ---- street furniture
def bin_(lod):
    """swing litter bin on a post frame"""
    m=M(); 
    for x in (-.27,.27): m.box(x-.018,-.018,-.05,x+.018,.018,1.0,'v',tint=DKST,skip='b')
    m.lathe([(.17,.24),(.215,.86),(.225,.86),(.225,.89),(.20,.89)],9,'ta',crease=40,capb=True); m.lathe([(.20,.87),(.0,.80)],9,'v',tint=(.02,.02,.02),smooth=False); sign(m,0,.222,.47,.24,.09,'useme',ao=1); return m
def bin2(lod):
    """pair of wheeled municipal bins"""
    m=M()
    for x,t in ((-.34,c('#1f5c38')),(.34,c('#24508c'))):
        m.push((x,0,0)); V=[(-.23,-.25,.10),(.23,-.25,.10),(.23,.22,.10),(-.23,.22,.10),(-.28,-.30,.98),(.28,-.30,.98),(.28,.30,.98),(-.28,.30,.98)]; m.raw(V,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],'v',tint=t) ; m.xprism([(-.36,1.0),(.33,.98),(.31,1.03),(-.05,1.10),(-.34,1.06)],-.30,.30,'v',tint=tuple(q*.85 for q in t)); m.push((0,-.27,.1),ry=0)
        for s in (1,-1): m.push((s*.25,0,0),ry=math.pi/2); m.cyl((0,0,-.03),.10,.06,8,'v',tint=TYRE,capb=True); m.pop()
        m.pop(); m.pop()
    return m
def bench(lod):
    m=M()
    for x in (-.72,.72): m.xprism([(-.30,-.1),(.24,-.1),(.24,.40),(-.18,.40),(-.32,.86),(-.40,.86),(-.30,.38)],x-.045,x+.045,'v',tint=CONC)
    for i in range(4 if lod==0 else 1): (m.box(-.95,-.20+i*.115,.40,.95,-.11+i*.115,.435,'v',tint=WOOD2) if lod==0 else m.box(-.95,-.2,.4,.95,.24,.435,'v',tint=WOOD2))
    for i in range(3 if lod==0 else 1): z=.50+i*.125; y=-.225-i*.038; m.box(-.95,y,z,.95,y+.03,z+(.09 if lod==0 else .34),'v',tint=WOOD2)
    return m
def bollard(lod):
    m=M(); m.lathe([(.095,-.1),(.095,.52),(.085,.54)],8,'v',tint=c('#2a2c2e'),crease=40); m.lathe([(.090,.54),(.090,.66)],8,'v',tint=YELP); m.lathe([(.085,.66),(.097,.68),(.097,.78),(.06,.85),(0,.87)],8,'v',tint=c('#2a2c2e'),crease=40); return m
def hydrant(lod):
    m=M(); m.lathe([(.16,0),(.16,.05),(.10,.06),(.10,.50),(.135,.51),(.135,.56),(.09,.66),(.035,.70),(.035,.75),(0,.75)],9,'v',tint=REDP,crease=40)
    m.push((0,0,.40)); m.push(ry=math.pi/2); m.cyl((0,0,-.17),.05,.34,7,'v',tint=c('#c7a02e'),capb=True); m.pop(); m.push(rx=-math.pi/2); m.cyl((0,0,0),.065,.17,8,'v',tint=c('#c7a02e')); m.pop(); m.pop(); return m
def watertap(lod):
    """drinking water post: tiled plinth, two brass taps, drain bowl"""
    m=M(); m.box(-.45,-.22,-.1,.45,.10,1.05,'v',tint=c('#b8c4c6'),skip='b'); m.box(-.50,-.26,1.05,.50,.14,1.12,'v',tint=CONC); m.box(-.50,.10,.0,.50,.46,.34,'v',tint=CONC,skip='b'); m.box(-.42,.16,.341,.42,.40,.342,'v',tint=c('#4f5a5c'),skip='bnsew'); sign(m,0,.102,.86,.17,.17,'water',ao=1)
    for x in (-.22,.22): m.beam((x,.10,.72),(x,.22,.72),.03,.03,'v',tint=c('#b08a34')); m.beam((x,.21,.73),(x,.21,.66),.026,.026,'v',tint=c('#b08a34'))
    return m
def postbox(lod):
    m=M(); m.lathe([(.23,-.05),(.23,.12),(.20,.14)],12,'v',tint=BLKP,crease=40); m.lathe([(.20,.14),(.20,1.22),(.235,1.24),(.235,1.30),(.16,1.38),(0,1.42)],12,'v',tint=c('#b0241a'),crease=40); m.box(-.10,.185,1.06,.10,.215,1.10,'v',tint=(.01,.01,.01)); m.box(-.12,.18,1.12,.12,.235,1.14,'v',tint=c('#8f1c14')); sign(m,0,.206,.80,.24,.12,'letters',ao=1); return m
def milestone(lod):
    m=M(); n=7; P=[(-.21,-.15),(.21,-.15),(.21,.46)]+[(.21*math.cos(math.pi*i/n),.46+.21*math.sin(math.pi*i/n)) for i in range(1,n)]+[(-.21,.46)]; m.yprism(P,-.07,.07,'v',tint=WHT); Q=[p for p in P if p[1]>=.459]; m.yprism(Q,-.074,.074,'v',tint=YELP); sign(m,0,.0745,.20,.40,.135,'km',ao=1); return m
def elecbox(lod):
    """roadside feeder pillar"""
    m=M(); m.box(-.42,-.20,-.1,.42,.20,.14,'v',tint=CONC,skip='b'); m.box(-.38,-.16,.14,.38,.16,1.15,'v',tint=c('#8b9490')); m.xprism([(-.21,1.15),(.21,1.15),(.21,1.18),(0,1.25),(-.21,1.22)],-.43,.43,'v',tint=c('#757d7a')); m.box(-.005,.16,.2,.005,.165,1.1,'v',tint=(.05,.05,.05)); sign(m,-.19,.166,.68,.17,.17,'danger',ao=1); m.box(.05,.16,.62,.075,.18,.74,'v',tint=BLKP)
    if lod==0: [m.box(.10,.16,.86+i*.05,.30,.168,.88+i*.05,'v',tint=c('#59605d')) for i in range(4)]
    return m
def transformer(lod):
    """pole mounted transformer: two poles, platform, finned tank, three bushings"""
    m=M(); H=8.2
    for x in (-1.05,1.05): m.lathe([(.14,-.2),(.10,H)],6,'v',tint=CONC,capt=True); m.V[-0:]=m.V[-0:]; 
    m=M()
    for x in (-1.05,1.05): m.push((x,0,0)); m.lathe([(.14,-.2),(.10,H)],7 if lod==0 else 4,'v',tint=CONC,capt=True); m.pop()
    for y in (-.16,.16): m.box(-1.25,y-.05,3.0,1.25,y+.05,3.12,'v',tint=DKST)
    m.box(-.55,-.36,3.12,.55,.36,4.15,'v',tint=c('#7d8583')); m.box(-.60,-.40,4.15,.60,.40,4.22,'v',tint=c('#6a716f'))
    if lod==0:
        for s in (1,-1):
            for i in range(6): x=-.42+i*.168; m.box(x-.012,s*.36,3.25,x+.012,s*.50,4.02,'v',tint=c('#6e7674'),skip='tb')
        for x in (-.3,0,.3): m.lathe([(.055,4.22),(.07,4.28),(.045,4.33),(.07,4.38),(.04,4.44),(.05,4.5),(0,4.52)],6,'v',tint=c('#6e2f22')) if False else m.cyl((x,0,4.22),.055,.30,6,'v',r2=.035,tint=c('#6e2f22'))
        m.cyl((.45,-.02,4.22),.13,.0,8,'v') if False else None
        for x in (-.7,0,.7): m.cyl((x,0,7.27),.045,.18,5,'v',tint=c('#8a4a30')); m.beam((x*.43,0,4.52),(x,0,7.2),.012,.012,'v',tint=BLKP)
    for z in (7.15,6.3): m.box(-1.3,-.05,z,1.3,.05,z+.10,'v',tint=DKST)
    sign(m,0,.505,3.45,.30,.30,'danger',ao=1); m.box(-.2,-.02,.9,.2,.20,1.75,'v',tint=c('#7f8886')) if False else None; m.box(.93,.12,1.0,1.17,.30,1.55,'v',tint=c('#7f8886')); return m
def hoarding(k):
    def f(lod):
        """printed board on two posts, 4 x 2 m, lower edge 2.2 m"""
        m=M(); w,h={'hoardA':(4.0,2.0),'hoardB':(4.0,2.0),'hoardC':(3.6,1.8)}[k]; z=2.1
        for x in (-w*.33,w*.33): m.box(x-.06,-.16,-.2,x+.06,-.04,z+h,'v',tint=DKST,skip='b'); (m.beam((x,-.12,z*.9),(x,-1.0,-.05),.06,.06,'v',tint=DKST) if lod==0 else None)
        m.box(-w/2-.06,-.045,z-.06,w/2+.06,.04,z+h+.06,'v',tint=c('#5b5f60')); sign(m,0,.043,z,w,h,k,ao=1); return m
    return f
def dirboard(lod):
    """small yellow CHANDIGARH fingerpost"""
    m=M(); m.cyl((0,-.08,-.1),.045,2.6,6,'v',tint=STEEL); m.box(-.62,-.03,1.95,.62,.0,2.40,'v',tint=BLKP); sign(m,0,.003,1.975,1.2,.40,'taxi',ao=1); return m
def chevron(lod):
    m=M(); 
    for x in (-.3,.3): m.box(x-.025,-.05,-.1,x+.025,-.01,.95,'v',tint=STEEL,skip='b')
    m.box(-.62,-.012,.38,.62,.006,1.02,'v',tint=BLKP); sign(m,.31,.008,.40,.60,.60,'chevron',ao=1); sign(m,-.31,.008,.40,.60,.60,'chevron',ao=1); return m
# ---- planting
def planter(lod):
    """round concrete planter with a flowering bush"""
    m=M(); m.lathe([(.30,-.05),(.34,.05),(.44,.46),(.48,.46),(.48,.54),(.41,.54)],12,'v',tint=CONCL,crease=40); m.lathe([(.42,.50),(0,.52)],12,'v',tint=SOIL,smooth=False); r=random.Random(5); N=11 if lod==0 else 5
    for i in range(N): a=i*2.4; q=.30*math.sqrt((i+.5)/N); card(m,(q*math.cos(a),q*math.sin(a),.80-.5*q),(math.cos(a)*.8,math.sin(a)*.8,.75),.62 if lod==0 else .8,'flower' if i%2 else 'leaf',tint=(1,1,1),roll=a)
    return m
def hedge(lod):
    """clipped hedge, 2 m: a dark core with a coat of leaves, and a few shoots that escaped the shears"""
    m=M(); g=c('#24391a'); m.xprism([(-.26,-.1),(.26,-.1),(.28,.55),(.24,.62),(-.24,.62),(-.28,.55)],-1.0,1.0,'v',tint=g); r=random.Random(3); K=4; J=lambda a:a+r.uniform(-.022,.022); X=[-1.02+i*2.04/K for i in range(K+1)]
    def skin(P,Nn,sh):
        a,b=r.uniform(.12,.22),r.uniform(.14,.22); m.raw(P,[(0,1,2,3)],'at',uv=[uvq('leaf',r.random()<.5,(a,b,a+.62,b+.62))],nrm=[Nn],tint=(sh*.68,sh*.76,sh*.62))
    for s in (1,-1):
        lo=[J(.305) for _ in X]; up=[J(.315) for _ in X]; zt=[J(.62) for _ in X]
        for i in range(K):
            P=[(X[i+1],s*lo[i+1],-.02),(X[i],s*lo[i],-.02),(X[i],s*up[i],zt[i]),(X[i+1],s*up[i+1],zt[i+1])]; N=[(0,s,-.1)]*2+[(0,s*.8,.6)]*2
            if s<0: P=[P[1],P[0],P[3],P[2]]
            skin(P,N,r.uniform(.72,.92))
    top=[J(.665) for _ in X]
    for i in range(K): skin([(X[i+1],.31,top[i+1]-.03),(X[i],.31,top[i]-.03),(X[i],-.31,top[i]),(X[i+1],-.31,top[i+1])],[(0,.25,1)]*2+[(0,-.25,1)]*2,r.uniform(.98,1.12))
    for e in (1,-1):
        P=[(e*1.03,-.3,-.02),(e*1.03,.3,-.02),(e*1.02,.3,.63),(e*1.02,-.3,.63)]
        skin(P if e>0 else [P[1],P[0],P[3],P[2]],[(e,0,.1)]*2+[(e*.8,0,.6)]*2,.8)
    for i in range(7): x=r.uniform(-.85,.85); card(m,(x,r.uniform(-.2,.2),.68),(r.uniform(-.4,.4),r.uniform(-.4,.4),1),.40,'leaf',tint=(.78,.84,.7),roll=r.uniform(0,6.28),up=.6)
    return m
def flowerbed(lod):
    """2.4 m strip of bedding plants inside a low brick edge"""
    m=M(); m.box(-1.2,-.50,-.05,1.2,.50,.16,'v',tint=SOIL,skip='b')
    for y in (-.55,.55): m.box(-1.2,y-.06,-.05,1.2,y+.06,.20,'v',tint=BRICK,skip='b')
    r=random.Random(8); N=16 if lod==0 else 6
    for i in range(N): x=-1.05+2.1*(i+.5)/N; y=(-.27,.24,0)[i%3]+r.uniform(-.08,.08); card(m,(x,y,.36),(r.uniform(-.5,.5),r.uniform(-.7,.7),.8),.62 if lod==0 else .95,'flower' if i%4 else 'leaf',tint=(1,1,1),roll=r.uniform(0,6.28),up=.8)
    return m
def bush(lod):
    """round topiary / shrub, 1.3 m"""
    m=M(); ball(m,(0,0,.55),.52,9 if lod==0 else 6,5 if lod==0 else 3,tint=c('#2c471d'),sz=1.0); r=random.Random(6); N=22 if lod==0 else 7
    for i in range(N): z=1-2*(i+.5)/N*.86; a=i*2.4; q=math.sqrt(1-z*z); d=(q*math.cos(a),q*math.sin(a),z); card(m,(d[0]*.50,d[1]*.50,.57+d[2]*.52),d,.56 if lod==0 else .85,'leaf',tint=(.76,.82,.7),roll=a,up=.35)
    return m
def pots(lod):
    """three terracotta pots by a gate"""
    m=M(); r=random.Random(2)
    for x,y,k in ((-.42,0,1),(.02,.06,.8),(.40,-.03,1.1)):
        m.push((x,y,0),sc=k); m.lathe([(.11,0),(.17,.26),(.19,.26),(.19,.31),(.15,.31)],8,'v',tint=TERRA,crease=40); m.lathe([(.16,.29),(0,.30)],8,'v',tint=SOIL,smooth=False)
        for i in range(5 if lod==0 else 3): a=i*2.4+x*9; card(m,(.07*math.cos(a),.07*math.sin(a),.50+.05*(i%2)),(math.cos(a),math.sin(a),.4),.44,'flower' if (i+int(k*10))%3==0 else 'leaf',roll=r.uniform(-.4,.4),up=.5)
        m.pop()
    return m
def grasstuft(lod):
    m=M()
    for a in (0,1.05,2.09): d=(math.cos(a),math.sin(a)); card(m,(0,0,.17),(d[0],d[1],0),.52,'tuft',up=.8,h=.36)
    return m
# ---- roundabout centres
def rb_pillar(lod):
    """fluted concrete fins round a mosaic drum on stepped rings"""
    m=M(); n=28 if lod==0 else 14; m.lathe([(4.0,-.3),(4.0,.42),(3.5,.42),(3.5,.36)],n,'v',tint=CONCL,crease=30); m.lathe([(3.5,.37),(1.8,.40)],n,'v',tint=SOIL,smooth=False); m.lathe([(1.8,.2),(1.8,.85),(1.1,.85),(1.1,1.25),(0,1.25)],n//2+4,'v',tint=CONC,crease=30)
    for i in range(6):
        with m.push(rz=i*math.pi/3): m.yprism([(.18,1.2),(1.0,1.2),(.80,2.6),(1.15,4.3),(1.9,5.6),(.9,5.0),(.40,3.6)],-.07,.07,'v',tint=c('#b7b0a2'))
    cols=[c('#c23a22'),c('#e0a526'),c('#2f6f9e'),c('#e8e2d2')]
    for j in range(4): z=2.0+j*.42; q=[.34,.46,.50,.44,.30]; m.lathe([(q[j],z),(q[j+1],z+.42)],12 if lod==0 else 7,'v',tint=cols[j],crease=60)
    r=random.Random(1); N=26 if lod==0 else 13
    for i in range(N): a=i/N*6.283; card(m,(2.65*math.cos(a),2.65*math.sin(a),.62),(math.cos(a)*.6,math.sin(a)*.6,.8),1.0 if lod==0 else 1.5,'flower' if i%3 else 'leaf',roll=r.uniform(0,6),up=.8)
    return m
def rb_fountain(lod):
    m=M(); n=28 if lod==0 else 14; m.lathe([(4.0,-.3),(4.0,.55),(3.65,.55),(3.65,.2)],n,'v',tint=CONCL,crease=30); m.lathe([(3.65,.40),(.8,.40)],n,'v',tint=c('#3b6470'),smooth=False,ao=1); m.lathe([(.8,.2),(.5,1.1),(1.7,1.45),(1.8,1.62),(1.55,1.60)],n//2+4,'v',tint=CONCL,crease=40); m.lathe([(1.58,1.56),(0,1.56)],n//2,'v',tint=c('#4a7682'),smooth=False,ao=1); m.lathe([(.30,1.5),(.20,2.3),(.75,2.5),(.80,2.62),(0,2.6)],10,'v',tint=CONCL,crease=40)
    w=c('#cfdde0'); m.lathe([(.07,2.6),(.05,3.3),(0,3.5)],5,'v',tint=w,ao=1)
    if lod==0:
        for i in range(8):
            a=i*math.pi/4; P=[(.1,3.35),(.42,3.42),(.72,3.05),(.95,2.2),(1.1,1.6)]; m.tube([(p*math.cos(a),p*math.sin(a),z) for p,z in P],[.018,.02,.025,.03,.03],3,'v',tint=w,ao=1,caps=False)
            a+=.39; P=[(2.9,.42),(2.6,1.15),(2.1,1.35),(1.65,.9),(1.4,.42)]; m.tube([(p*math.cos(a),p*math.sin(a),z) for p,z in P],[.015,.018,.02,.025,.025],3,'v',tint=w,ao=1,caps=False)
    return m
# ---- animals
def cow(lod):
    m=M(); n=9 if lod==0 else 6; b='ta'; dk=c('#3a2f28')
    rows=[(-.92,.10,.98,.12),(-.80,.25,.93,.30),(-.35,.31,.90,.36),(.15,.29,.90,.35),(.55,.24,.98,.32),(.80,.14,1.10,.22),(1.02,.11,1.26,.15)]
    V=[(w*math.cos(2*math.pi*i/n),y,z+h*math.sin(2*math.pi*i/n)) for y,w,z,h in rows for i in range(n)]; k=len(rows); m.raw(V,[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(k-1) for i in range(n)],b,smooth=True,crease=80); m.raw(V[:n],[tuple(range(n))],b)
    m.tube([(0,.98,1.27),(0,1.18,1.22),(0,1.42,1.02)],[.125,.105,.065],n-2,b,crease=80); m.box(-.055,1.40,.965,.055,1.445,1.06,'v',tint=dk)
    for s in (1,-1):
        for y in (-.70,.50): m.tube([(s*.17,y,.85),(s*.17,y+(.03 if y<0 else 0),.42),(s*.16,y,.06)],[.095,.052,.042],5 if lod==0 else 3,b,caps=False); m.box(s*.16-.045,y-.05,0,s*.16+.045,y+.06,.07,'v',tint=dk,skip='b')
        m.tube([(s*.07,1.08,1.33),(s*.15,1.10,1.44),(s*.14,1.10,1.56)],[.025,.02,.006],4,'v',tint=c('#6b5d4c'),caps=False); (m.beam((s*.10,1.05,1.28),(s*.27,1.02,1.22),.02,.08,b) if lod==0 else None)
    m.tube([(0,-.92,1.14),(0,-1.0,.95),(0,-.98,.55)],[.03,.018,.03],4,b,caps=False); m.push((0,.42,1.26)); m.lathe([(.15,-.06),(.10,.09),(0,.12)],6,b,crease=80); m.pop(); return m
def dog(lod):
    """street dog lying down"""
    m=M(); b='ta'; n=7 if lod==0 else 5
    m.tube([(0,-.42,.10),(0,-.28,.14),(0,.05,.15),(0,.26,.17),(0,.36,.27)],[.05,.12,.115,.11,.065],n,b,crease=80); m.tube([(0,.34,.28),(0,.44,.33),(0,.56,.28)],[.065,.07,.03],n-1,b,crease=80); m.box(-.017,.555,.27,.017,.575,.30,'v',tint=BLKP)
    for s in (1,-1): m.tube([(s*.08,.24,.09),(s*.10,.42,.035),(s*.09,.56,.03)],[.045,.03,.03],4,b,caps=True); m.tube([(s*.10,-.26,.10),(s*.17,-.10,.05),(s*.15,.02,.03)],[.07,.04,.03],4,b); m.raw([(s*.03,.40,.38),(s*.075,.40,.365),(s*.065,.41,.46)],[(0,1,2),(2,1,0)],b)
    m.tube([(0,-.42,.10),(.14,-.52,.05),(.27,-.44,.03)],[.03,.022,.012],4,b,caps=False); return m
def pigeons(lod):
    """nine pigeons feeding"""
    m=M(); r=random.Random(11)
    for i in range(9):
        a=r.uniform(0,6.28); q=.9*math.sqrt(r.random()); k=c(['#6e747c','#5b626b','#868b90'][i%3]); m.push((q*math.cos(a),q*math.sin(a),0),rz=r.uniform(0,6.28),sc=1.05); dn=i%3==0
        m.lathe([(0,0)],3,'v') if False else None
        V=[(0,-.20,.09),(.062,-.03,.09),(0,-.03,.165),(-.062,-.03,.09),(0,-.02,.03),(0,.10,.12)]; m.raw(V,[(0,2,3),(0,1,2),(0,4,1),(0,3,4),(1,5,2),(2,5,3),(3,5,4),(4,5,1)],'v',tint=k); h=(.0,.15,.05) if dn else (0,.12,.165); m.raw([(.026,h[1],h[2]),(0,h[1]-.03,h[2]+.03),(-.026,h[1],h[2]),(0,h[1]+.055,h[2]-.012),(0,.07,.09)],[(0,1,3)[::-1],(1,2,3)[::-1],(0,4,1)[::-1],(1,4,2)[::-1],(2,4,3)[::-1],(3,4,0)[::-1]],'v',tint=c('#3e4f52')); m.pop()
    return m
def bird(cols,span,body):
    """soaring bird, wings spread along x; uv.x of the wing tips is read by the flap in the shader through |x|"""
    def f(lod):
        m=M(); b,w=cols; L=body; s=span/2
        m.raw([(0,L*.5,0),(L*.10,L*.05,.0),(0,L*.05,L*.10),(-L*.10,L*.05,0),(0,L*.05,-L*.08),(0,-L*.35,0),(L*.17,-L*.62,0),(-L*.17,-L*.62,0)],[(0,2,1),(0,3,2),(0,1,4),(0,4,3),(1,2,5),(2,3,5),(5,4,1),(5,3,4),(5,7,6),(5,6,7)],'v',tint=b,ao=1)
        for q in (1,-1): V=[(q*L*.08,L*.20,.01),(q*s*.5,L*.30,.03),(q*s,L*.02,0),(q*s*.86,-L*.10,0),(q*s*.45,-L*.14,.02),(q*L*.08,-L*.18,.01)]; F=[(0,1,4,5),(1,2,3,4)]; m.raw(V,F,'v',tint=w,ao=1); m.raw(V,[g[::-1] for g in F],'v',tint=tuple(x*.7 for x in w),ao=1)
        return m
    return f
def duck(goose):
    def f(lod):
        """swimming; the water line is z = 0"""
        m=M(); k=1.45 if goose else 1.; b=WHT if goose else c('#8c7a62'); h=WHT if goose else c('#24503c'); n=7 if lod==0 else 5
        m.push((0,0,0),sc=k); rows=[(-.24,.02,.13,.02),(-.16,.075,.07,.07),(-.02,.105,.05,.095),(.12,.075,.05,.08),(.19,.03,.09,.04)]; V=[(w*math.cos(2*math.pi*i/n),y,z+q*math.sin(2*math.pi*i/n)) for y,w,z,q in rows for i in range(n)]; m.raw(V,[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(4) for i in range(n)],'v',smooth=True,crease=80,tint=b,ao=1); m.raw(V[:n],[tuple(range(n))],'v',tint=b,ao=1)
        z=.34 if goose else .22; m.tube([(0,.14,.09),(0,.18,z*.72),(0,.17,z)],[.045,.030,.028],5,'v',tint=h,ao=1,caps=False); ball(m,(0,.185,z+.015),.042,6,3,tint=h,ao=1,sy=1.2); m.raw([(.018,.22,z+.01),(-.018,.22,z+.01),(0,.295,z-.004),(0,.225,z+.028)],[(0,3,2),(3,1,2),(1,0,2)],'v',tint=c('#d98a1e'),ao=1); m.pop(); return m
    return f
# ---- boats (water line z = 0, bow to +y)
def hull(m,L,B,D,F,mat,tint=None,n=8,stern=.7,sheer=.12,bowp=1.9,inner=None,rim=None,t=.05):
    """open boat: outer skin, rim and inner floor"""
    S=[]
    for i in range(n+1):
        u=i/n; y=-L/2+L*u; w=B/2*(1-max(0,(u-.42)/.58)**bowp)*(stern+(1-stern)*min(1,u/.35)); zt=F+sheer*((2*u-1)**2)*(1.5 if u>.5 else 1); S.append((y,max(w,.015),zt))
    ring=lambda y,w,z:[(w,y,z),(w*.88,y,(z-D)*.35),(w*.55,y,-D),(-w*.55,y,-D),(-w*.88,y,(z-D)*.35),(-w,y,z)]
    V=[p for s in S for p in ring(*s)]; m.raw(V,[(j*6+i,j*6+i+1,(j+1)*6+i+1,(j+1)*6+i)[::-1] for j in range(n) for i in range(5)],mat,smooth=True,crease=50,tint=tint,ao=.92); m.raw(V[:6],[tuple(range(6))[::-1]],mat,tint=tint,ao=.9) 
    I=[p for y,w,z in S for p in ((max(w-t,.005),y,z+.01),(max(w*.75-t,.004),y,.03),(-max(w*.75-t,.004),y,.03),(-max(w-t,.005),y,z+.01))]; m.raw(I,[(j*4+i,j*4+i+1,(j+1)*4+i+1,(j+1)*4+i) for j in range(n) for i in range(3)],'v',tint=inner or WOOD,ao=.72); m.raw(I[:4],[(0,1,2,3)],'v',tint=inner or WOOD,ao=.7)
    for s in (1,-1): Rr=[(s*w,y,z) for y,w,z in S]; Q=[(s*max(w-t,.005),y,z+.012) for y,w,z in S]; m.raw(Rr+Q,[((j,j+1,n+2+j,n+1+j) if s>0 else (n+1+j,n+2+j,j+1,j)) for j in range(n)],'v',tint=rim or WHT,ao=1)
    return S
def swanboat(lod):
    """fibreglass swan pedal boat for four"""
    m=M(); n=9 if lod==0 else 5
    B=[(-1.35,.18,.50,.16),(-1.15,.52,.30,.36),(-.5,.74,.26,.42),(.35,.72,.26,.42),(.95,.48,.28,.38),(1.30,.18,.34,.24)]; V=[(w*math.cos(2*math.pi*i/n),y,z-.02+h*(math.sin(2*math.pi*i/n) if math.sin(2*math.pi*i/n)>0 else .75*math.sin(2*math.pi*i/n))) for y,w,z,h in B for i in range(n)]; k=len(B)
    m.raw(V,[(j*n+i,(j+1)*n+i,(j+1)*n+(i+1)%n,j*n+(i+1)%n) for j in range(k-1) for i in range(n)],'v',smooth=True,crease=80,tint=WHT); m.raw(V[:n],[tuple(range(n))],'v',tint=WHT); m.raw(V[-n:],[tuple(range(n))[::-1]],'v',tint=WHT)
    for s in (1,-1): m.raw([(s*.70,-1.25,.86),(s*.80,-.6,.92),(s*.80,.35,.84),(s*.66,.72,.62),(s*.76,.2,.36),(s*.78,-.7,.40)],[(0,1,2,3,4,5)[::(1 if s<0 else -1)]],'v',tint=c('#f4f2ea'),ao=1) if lod==0 else None
    m.box(-.60,-.95,.60,.60,.62,.70,'ta'); m.box(-.55,-.95,.70,.55,-.82,1.15,'ta'); m.box(-.55,-.10,.70,.55,.03,1.12,'ta') if lod==0 else None
    N=7 if lod==0 else 4; m.tube([(0,1.05,.45),(0,1.38,.85),(0,1.40,1.30),(0,1.22,1.66),(0,1.26,1.96),(0,1.46,2.04)],[.25,.17,.125,.115,.14,.12],N,'v',tint=WHT,crease=80); m.tube([(0,1.50,2.03),(0,1.74,1.93)],[.085,.03],N-1,'v',tint=c('#d9761a'),crease=80); m.raw([(-.10,1.46,2.12),(.10,1.46,2.12),(.09,1.56,2.02),(-.09,1.56,2.02)],[(0,1,2,3)[::-1]],'v',tint=BLKP) if lod==0 else None
    for x in (-.55,.55): (m.beam((x,-.95,.7),(x,-.98,1.86),.03,.03,'v',tint=STEEL),m.beam((x,.55,.66),(x,.60,1.86),.03,.03,'v',tint=STEEL)) if lod==0 else None
    m.xprism([(-1.12,1.86),(.74,1.86),(.70,1.90),(-.2,2.0),(-1.08,1.92)],-.70,.70,'ta'); return m
def pedalboat(lod):
    """plain two-pontoon pedal boat with a canopy"""
    m=M(); 
    for s in (1,-1): m.push((s*.52,0,0)); m.tube([(0,-1.25,.10),(0,-1.1,.08),(0,.8,.08),(0,1.32,.24)],[.12,.22,.22,.08],7 if lod==0 else 4,'ta',crease=60); m.pop()
    m.box(-.62,-1.0,.24,.62,.85,.32,'v',tint=WHT); m.box(-.56,-.62,.32,.56,-.12,.56,'v',tint=YELP); m.box(-.56,-.74,.32,.56,-.62,1.02,'v',tint=YELP); m.xprism([(.45,.32),(.86,.32),(.86,.50),(.60,.72),(.45,.72)],-.5,.5,'ta')
    if lod==0:
        for x in (-.55,.55): m.beam((x,-.72,.9),(x,-.80,1.72),.03,.03,'v',tint=STEEL); m.beam((x,.60,.6),(x,.52,1.72),.03,.03,'v',tint=STEEL)
        m.beam((0,.45,.62),(0,.12,.74),.03,.03,'v',tint=BLKP)
    N=5 if lod==0 else 1; w=1.6/N
    for i in range(N): x=-.8+i*w; m.xprism([(-.98,1.70),(.72,1.70),(.70,1.76),(-.12,1.86),(-.96,1.76)],x,x+w,'v' if i%2 else 'ta',tint=WHT if i%2 else None)
    return m
def shikara(lod):
    """long timber boat with a curtained canopy"""
    m=M(); hull(m,6.6,1.35,.22,.36,'ta',n=8 if lod==0 else 5,stern=.42,sheer=.34,bowp=1.7,inner=c('#6b4527'),rim=c('#d9b04c'))
    for x in (-.52,.52):
        for y in (-1.35,.95): m.beam((x,y,.36),(x,y,1.72),.05,.05,'v',tint=c('#c9a14a'))
    V=lambda y:[(-.72,y,1.66),(-.55,y,1.90),(0,y,2.06),(.55,y,1.90),(.72,y,1.66)]; Q=V(-1.65)+V(1.25); F=[(i,i+1,6+i,5+i) for i in range(4)]; m.raw(Q,F[:] ,'tb',ao=1); m.raw(Q,[f[::-1] for f in F],'tb',ao=.5); m.raw(V(1.25),[(0,1,2,3,4),(4,3,2,1,0)],'tb',ao=.9); m.raw(V(-1.65),[(0,1,2,3,4),(4,3,2,1,0)],'tb',ao=.9)
    if lod==0:
        for s in (1,-1):
            N=9; 
            for i in range(N): y0=-1.65+2.9*i/N; y1=y0+2.9/N; m.raw([(s*.725,y0,1.67),(s*.725,y1,1.67),(s*.725,(y0+y1)/2,1.50)],[(0,1,2),(2,1,0)],'v',tint=c('#e0b848') if i%2 else c('#b8301f'),ao=1)
        m.box(-.50,-1.2,.10,.50,-.35,.42,'v',tint=c('#a83226')); m.box(-.50,-1.32,.10,.50,-1.2,.80,'v',tint=c('#c08a30')); m.box(-.50,.15,.10,.50,.75,.42,'v',tint=c('#a83226')); m.tube([(.30,-2.5,.55),(.95,-3.3,.0)],.02,4,'v',tint=WOOD2)
    return m
def rowboat(lod):
    m=M(); hull(m,3.6,1.25,.16,.34,'ta',n=7 if lod==0 else 4,stern=.72,sheer=.14,inner=c('#8b6a45'))
    for y in (-1.0,-.1,.75): m.box(-.52 if y<.5 else -.42,y-.12,.26,.52 if y<.5 else .42,y+.12,.30,'v',tint=WOOD2)
    if lod==0:
        for s in (1,-1): m.tube([(s*.25,-.55,.42),(s*.62,-.25,.40),(s*1.35,.35,.02)],.018,4,'v',tint=WOOD2); m.beam((s*1.30,.31,.05),(s*1.62,.57,-.05),.13,.02,'v',tint=REDP)
    return m
def buoy(lod):
    m=M(); m.lathe([(0,-.18),(.24,-.12),(.32,.05),(.24,.22),(.07,.30)],8,'ta',crease=60); m.lathe([(.05,.28),(.05,.75),(0,.76)],5,'v',tint=WHT); m.raw([(0,0,.75),(.0,.30,.66),(0,0,.55)],[(0,1,2),(2,1,0)],'v',tint=REDP); return m
def jetty(lod):
    """6 m module of the boating jetty: deck at z = 0, posts down to the lake bed"""
    m=M(); N=12 if lod==0 else 1
    for i in range(N): d=6/N; m.box(-1.2,-3+i*d+.012,-.05,1.2,-3+(i+1)*d-.012,0,'v',tint=[WOOD2,c('#8a6340'),c('#9f7449')][i%3] if lod==0 else WOOD2)
    for x in (-.95,.95): m.box(x-.06,-3,-.22,x+.06,3,-.05,'v',tint=WOOD); [m.box(x-.08,y-.08,-2.2,x+.08,y+.08,.95 if y==-2.6 else .25,'v',tint=c('#6d5a45'),skip='b') for y in (-2.6,.4)]
    m.push((1.1,.4,.0)); m.lathe([(.07,0),(.06,.22),(.10,.25),(.10,.30),(0,.31)],6,'v',tint=BLKP); m.pop(); return m
def stairs(lod):
    """flight from the promenade (y = 0, z = 0) down to the jetty deck, 5.6 m out and 3.6 m down"""
    m=M(); n=16
    for i in range(n): y=.1+i*.35; z=-(i+1)*3.6/n; m.box(-1.1,y,z-.06,1.1,y+.34,z,'v',tint=CONCL)
    for x in (-1.1,1.1): m.beam((x,-.1,-.12),(x,5.7,-3.72),.10,.22,'v',tint=CONC); m.beam((x,.05,.85),(x,5.65,-2.75),.05,.05,'v',tint=WHT); [m.beam((x,y,-.1-y*.63),(x,y,.82-y*.635),.04,.04,'v',tint=WHT) for y in (.15,1.9,3.7,5.5)]
    return m
def gazebo(lod):
    """shade roof at the head of the jetty"""
    m=M(); 
    for x in (-1.5,1.5):
        for y in (-1.5,1.5): m.box(x-.06,y-.06,-.05,x+.06,y+.06,2.3,'v',tint=WHT)
    m.push(rz=math.pi/4); m.lathe([(2.75,2.25),(2.75,2.33),(.25,3.35),(.25,3.55),(0,3.7)],4,'v',tint=c('#9a4a30'),smooth=False); m.lathe([(0,2.4),(2.7,2.26)],4,'v',tint=c('#6b4a35'),smooth=False,inside=False); m.pop()
    for y in (-1.5,1.5): m.box(-1.44,y-.03,.85,1.44,y+.03,.92,'v',tint=WHT) if y<0 else None
    sign(m,0,1.62 if False else 1.60,2.28,.01,.01,'white') if False else None; return m
def flag(lod):
    m=M(); m.cyl((0,0,-.1),.04,5.2,6,'v',tint=WHT); V=[(0,.02+.55*u,4.2+.72*v+.05*math.sin(u*5)) for u in (0,.33,.66,1) for v in (0,1)]; V=[(.06*math.sin(i*2.2),y*2,z) for i,(x,y,z) in enumerate(V)]; m.raw(V,[(0,2,3,1),(2,4,5,3),(4,6,7,5)],'ta',ao=1); m.raw(V,[(1,3,2,0),(3,5,4,2),(5,7,6,4)],'ta',ao=1); return m
# ---- flat decals: unit quads scaled by the placer
def decal(cell,w,h):
    """x right, y forward; lies on the ground, top of the picture points to +y"""
    def f(lod): m=M(); m.raw([(-w/2,-h/2,0),(w/2,-h/2,0),(w/2,h/2,0),(-w/2,h/2,0)],[(0,1,2,3)],'at',uv=[uvq(cell)],ao=1); return m
    return f
P=lambda k:(lambda l:person(k,l))
# name: (builder, has a light version, ao distance)   the order fixes the ids used by details_place.js (it reads the names from the file)
D=dict(man=(P(0),1),woman=(P(1),1),turban=(P(2),1),seated=(P(3),1),walker=(P(4),1),vendor=(P(5),1),bicycle=(bicycle,1),scooter=(scooter,1),chai=(chai_stall,1),juice=(juice_cart,1),stool=(stool,0),booth=(booth,0),ticket=(ticket,0),
 bin=(bin_,0),bin2=(bin2,0),bench=(bench,0),bollard=(bollard,0),hydrant=(hydrant,0),tap=(watertap,0),postbox=(postbox,0),milestone=(milestone,0),elecbox=(elecbox,0),transformer=(transformer,1),hoardA=(hoarding('hoardA'),0),hoardB=(hoarding('hoardB'),0),hoardC=(hoarding('hoardC'),0),fingerpost=(dirboard,0),chevron=(chevron,0),
 planter=(planter,0),hedge=(hedge,0),flowerbed=(flowerbed,1),bush=(bush,1),pots=(pots,0),tuft=(grasstuft,0),rb_pillar=(rb_pillar,1),rb_fountain=(rb_fountain,1),cow=(cow,0),dog=(dog,0),pigeons=(pigeons,0),
 kite=(bird((c('#4a3626'),c('#5e4630')),1.5,.62),0),pigeon=(bird((c('#5f666e'),c('#878d93')),.62,.32),0),duck=(duck(0),0),goose=(duck(1),0),swan=(swanboat,1),pedal=(pedalboat,1),shikara=(shikara,1),rowboat=(rowboat,1),buoy=(buoy,0),jetty=(jetty,1),stairs=(stairs,0),gazebo=(gazebo,0),flag=(flag,0),
 d_manhole=(decal('manhole',.78,.78),0),d_grate=(decal('grate',.84,.52),0),d_leaves=(decal('leaves',1,1),0),d_gutter=(decal('gutter',1,1),0),d_petals=(decal('petals',1,1),0),d_tar=(decal('tar',1,1),0),d_cycle=(decal('cycle',1.05,1.85),0),d_worn=(decal('worn',1,1),0),d_breaker=(decal('breaker',1,1),0),d_blob=(decal('blob',1,1),0),d_blobq=(decal('blobq',1,1),0))
def pack(m,flat):
    """one primitive in glTF axes: position m, normal, rgba, uv, index"""
    o=finish(m,ao_dist=1.6,ao_strength=0 if flat else .72,floor=.38); w=A['white']; g=A['glow']; W0=((w[0]+4)/512,(w[1]+4)/512); G0=((g[0]+6)/512,(g[1]+6)/512); P=[];N=[];C=[];U=[];I=[];b=0
    for k,q in o.items():
        n=len(q['p']); a={'ta':170,'tb':85}.get(k,255); P.append(q['p']); N.append(q['n']); C.append(np.concatenate([np.clip(np.round(q['c']**.4545*255),0,255),np.full((n,1),a)],1)); U.append(q['u'] if k=='at' else np.tile(G0 if k=='gl' else W0,(n,1))); I.append(q['i']+b); b+=n
    P,N,C,U,I=map(np.concatenate,(P,N,C,U,I)); C[:,:3]=np.minimum(255,np.round(C[:,:3]/7)*7)                       # coarse baked shade: far fewer split corners
    K=np.concatenate([np.round(P*2000),np.round(N*24),C,np.round(U*8192)],1); _,f,inv=np.unique(K,axis=0,return_index=True,return_inverse=True); I=inv.reshape(-1)[I].astype(np.uint32); I=I[(I[:,0]!=I[:,1])&(I[:,1]!=I[:,2])&(I[:,0]!=I[:,2])]
    o,first=np.unique(I.reshape(-1),return_index=True); o=o[np.argsort(first)]; m=np.zeros(len(f),np.uint32); m[o]=np.arange(len(o)); f=f[o]; return dict(p=P[f],n=N[f],c=C[f].astype(np.uint8),u=U[f],i=m[I])
def write(path,items,img):
    B=bytearray(); bv=[]; acc=[]; meshes=[]; nodes=[]
    def view(b,t=None,stride=None):
        while len(B)%4: B.append(0)
        d=dict(buffer=0,byteOffset=len(B),byteLength=len(b)); 
        if t: d['target']=t
        if stride: d['byteStride']=stride
        B.extend(b); bv.append(d); return len(bv)-1
    def ac(a,ct,ty,norm,**k):
        if ty!='SCALAR':
            pad=(-a.shape[1]*a.itemsize)%4//a.itemsize; b=np.concatenate([a,np.zeros((len(a),pad),a.dtype)],1) if pad else a; st=b.shape[1]*b.itemsize; v=view(b.tobytes(),34962,st)
        else: v=view(a.tobytes(),34963)
        d=dict(bufferView=v,componentType=ct,count=len(a),type=ty,**k); 
        if norm: d['normalized']=True
        acc.append(d); return len(acc)-1
    tab=[]; X=dict(p=[],n=[],c=[],u=[],i=[]); v0=i0=0
    for name,q in items:
        k=float(np.abs(q['p']).max())*1.0001; X['p'].append(np.round(q['p']/k*32767).astype(np.int16)); X['n'].append(np.round(q['n']*127).astype(np.int8)); X['u'].append(np.round(np.clip(q['u'],0,1)*65535).astype(np.uint16)); X['c'].append(q['c']); X['i'].append(q['i'].astype(np.uint16).reshape(-1)); nv,ni=len(q['p']),q['i'].size; tab.append([name,v0,nv,i0,ni,round(k,5)]); v0+=nv; i0+=ni
    p,n,cc,u,ix=(np.concatenate(X[k]) for k in 'pncui'); at=dict(POSITION=ac(p,5122,'VEC3',1,min=[int(v) for v in p.min(0)],max=[int(v) for v in p.max(0)]),NORMAL=ac(n,5120,'VEC3',1),COLOR_0=ac(cc,5121,'VEC4',1),TEXCOORD_0=ac(u,5123,'VEC2',1)); meshes.append(dict(name='details',extras=dict(parts=tab),primitives=[dict(attributes=at,indices=ac(ix,5123,'SCALAR',0),material=0)])); nodes.append(dict(name='details',mesh=0))      # indices count from each part's own first corner
    im=open(img,'rb').read(); iv=view(im)
    while len(B)%4: B.append(0)
    J=dict(asset=dict(version='2.0',generator='chandigarh-gt tools/props/details.py'),extensionsUsed=['KHR_mesh_quantization','EXT_texture_webp'],extensionsRequired=['KHR_mesh_quantization','EXT_texture_webp'],scene=0,scenes=[dict(nodes=list(range(len(nodes))))],nodes=nodes,meshes=meshes,materials=[dict(name='details',pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicFactor=0,roughnessFactor=.7),alphaMode='MASK',alphaCutoff=.4)],accessors=acc,bufferViews=bv,images=[dict(name='details_atlas',mimeType='image/webp',bufferView=iv)],samplers=[dict(magFilter=9729,minFilter=9987,wrapS=33071,wrapT=33071)],textures=[dict(sampler=0,extensions=dict(EXT_texture_webp=dict(source=0)))],buffers=[dict(byteLength=len(B))])
    j=json.dumps(J,separators=(',',':')).encode(); j+=b' '*(-len(j)%4)
    with open(path,'wb') as f: f.write(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(B))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(B),b'BIN\0')+bytes(B))
    return os.path.getsize(path)
def main():
    subprocess.run([os.environ.get('PILPY','python3'),__file__,W,OUT,'--atlas'],check=True); reset(); items=[]; tri={}; built={}
    for k,v in D.items():
        for l in range(1+v[1]): q=pack(v[0](l),k.startswith('d_')); nm=k+('_1' if l else ''); items.append((nm,q)); built[nm]=q; tri[nm]=len(q['i'])
    b=write(OUT+'/details.glb',items,W+'/details_atlas.webp'); print('details.glb',b,'bytes',len(items),'meshes',sum(tri.values()),'triangles'); print(tri); print('vertices',sum(len(q['p']) for q in built.values())); return built
if __name__=='__main__': built=main()
