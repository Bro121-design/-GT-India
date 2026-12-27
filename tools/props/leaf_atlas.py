"""Draws the leaf / flower sprite atlas (1024x512, 8 cells of 256) used by the tree cards. usage: leaf_atlas.py out.png"""
import sys,math,random
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
S=1024; CELL=256; k=S/256
def leaf(d,x,y,a,L,W,col,shape='ovate',vein=True,rnd=random):
    n=14; pts=[]; ca,sa=math.cos(a),math.sin(a)
    def w(t):
        if shape=='heart': return W*(math.sin(math.pi*min(1,t*1.25)**.62) if t<.8 else .0+.1*(1-t)/.2)*1.0 if t<.8 else W*.09*(1-t)/.2
        if shape=='sickle': return W*math.sin(math.pi*t)**.8
        return W*math.sin(math.pi*t**.8)
    def pt(t,s): c=(.18*L*math.sin(math.pi*t) if shape=='sickle' else 0); u,v=t*L,s*w(t)+c; return (x+u*ca-v*sa,y+u*sa+v*ca)
    f=rnd.uniform(.78,1.18); c=tuple(int(min(255,q*f)) for q in col); c2=tuple(int(q*.8) for q in c)
    d.polygon([pt(i/n,1) for i in range(n+1)]+[pt(i/n,-1) for i in range(n,-1,-1)],fill=c+(255,)); d.polygon([pt(i/n,-1) for i in range(n+1)]+[pt(1,0),pt(0,0)],fill=c2+(255,))
    if vein: d.line([pt(0,0),pt(.95,0)],fill=tuple(int(min(255,q*1.35)) for q in c)+(255,),width=max(1,int(L*.035)))
def stem(d,p,w,c=(92,78,48)): d.line(p,fill=c+(255,),width=int(w),joint='curve')
def twig(x,y,a,L,bend=0,n=10): return [(x+L*i/n*math.cos(a+bend*i/n),y+L*i/n*math.sin(a+bend*i/n)) for i in range(n+1)]
def pinnate(d,x,y,a,L,n,ll,lw,col,bend=.4,shape='ovate',r=random,ang=1.0):
    p=twig(x,y,a,L,bend); stem(d,p,3*k/2)
    for i in range(1,n+1):
        t=i/n; q=p[min(10,round(t*10))]; q=(q[0]+r.uniform(-2,2),q[1]); s=.62+.5*math.sin(math.pi*min(1,t*.9+.05))
        for sg in(1,-1): leaf(d,*q,a+bend*t+sg*(ang-.25*t)+r.uniform(-.12,.12),ll*s,lw*s,col,shape,r=None) if False else leaf(d,*q,a+bend*t+sg*(ang-.25*t)+r.uniform(-.12,.12),ll*s,lw*s,col,shape)
    leaf(d,*p[-1],a+bend,ll*.8,lw*.8,col,shape)
def cell(i):
    r=random.Random(40+i); random.seed(40+i); im=Image.new('RGBA',(S,S),(0,0,0,0)); d=ImageDraw.Draw(im); c=S/2
    if i==0:   # neem: serrated drooping pinnate sprays
        for j in range(19): a=j*2.39996+r.uniform(-.2,.2); q=(.02+.2*(j%5)/4)*S; pinnate(d,c+q*math.cos(a),c+q*math.sin(a),a+r.uniform(-.4,.4),r.uniform(.24,.33)*S,7,S*.105,S*.0185,(88,122,44),r.uniform(-.7,.7),r=r)
    if i==1:   # peepal: heart leaves with drip tips
        for j in range(78): a=j*2.39996+r.uniform(-.2,.2); q=((j+.5)/78)**.55*.33*S; x,y=c+q*math.cos(a),c+q*math.sin(a); b=a+r.uniform(-.9,.9); stem(d,[(x,y),(x+.05*S*math.cos(b),y+.05*S*math.sin(b))],5); leaf(d,x+.05*S*math.cos(b),y+.05*S*math.sin(b),b,S*.15,S*.052,(96,136,52),'heart')
    if i==2:   # gulmohar: feathery bipinnate
        for j in range(12):
            a=j/12*6.283+r.uniform(-.2,.2); L=r.uniform(.36,.46)*S; p=twig(c,c,a,L,r.uniform(-.5,.5)); stem(d,p,5)
            for t in range(2,11):
                for sg in(1,-1): pinnate(d,*p[t],a+sg*1.05,S*.115*(1.15-.06*t),7,S*.026,S*.0085,(104,146,52),0,r=r)
    if i==3:   # amaltas: few big ovate leaflets
        for j in range(12): a=j*2.39996; q=r.uniform(.0,.14)*S; pinnate(d,c+q*math.cos(a),c+q*math.sin(a),a,r.uniform(.24,.32)*S,4,S*.135,S*.032,(98,142,54),r.uniform(-.4,.4),r=r)
    if i==4:   # eucalyptus: hanging sickles
        for j in range(105): x=c+r.gauss(0,.16)*S; y=c+r.uniform(-.44,.2)*S; leaf(d,x,y,math.pi/2+r.gauss(0,.42),r.uniform(.16,.23)*S,S*.0135,(116,134,92),'sickle')
        for j in range(7): x=c+r.uniform(-.2,.2)*S; stem(d,[(c+(x-c)*.2,.03*S),(x,.55*S)],5,(120,100,80))
    if i==5:   # palm frond, runs left -> right
        p=[(S*(.02+.86*t/20),S*.5) for t in range(21)]; stem(d,p,14,(126,128,66))
        for t in range(2,60):
            u=t/60; x=S*(.02+.84*u); L=S*.46*math.sin(math.pi*(.12+.84*u))**.7
            for sg in(1,-1): leaf(d,x,S*.5,sg*(1.12-.55*u)+r.uniform(-.06,.06),L,S*.012,(92,122,50),'ovate')
    if i==6:   # gulmohar flowers over a little foliage
        for j in range(5): pinnate(d,c,c,r.uniform(0,6.28),.36*S,9,S*.05,S*.014,(96,136,50),.3,r=r)
        for j in range(74):
            a=j*2.39996+r.uniform(-.2,.2); q=((j+.5)/74)**.55*.38*S; x,y=c+q*math.cos(a),c+q*math.sin(a); col=r.choice([(214,54,20),(230,78,24),(196,36,18),(236,104,34)])
            for b in range(5): t=b*1.257+a; leaf(d,x,y,t,S*.058,S*.02,col,vein=False)
            d.ellipse([x-7,y-7,x+7,y+7],fill=(250,190,70,255))
    if i==7:   # amaltas: hanging golden racemes
        for j in range(4): pinnate(d,c+r.uniform(-.2,.2)*S,.1*S,math.pi/2+r.uniform(-1.1,1.1),.26*S,3,S*.11,S*.03,(104,146,56),.2,r=r)
        for j in range(9):
            x=S*(.13+.74*j/8)+r.uniform(-20,20); y0=S*r.uniform(.03,.14); L=S*r.uniform(.6,.82); stem(d,[(c+(x-c)*.6,S*.03),(x,y0+30),(x,y0+L)],5,(150,150,70))
            for t in range(44):
                u=r.random(); w=S*.062*(1-.75*u); xx=x+r.uniform(-w,w); yy=y0+L*u; col=r.choice([(246,204,34),(252,218,64),(232,182,24)])
                for b in range(4): leaf(d,xx,yy,b*1.57+u*9,S*.036*(1.15-.5*u),S*.0155,col,vein=False)
    a=np.asarray(im.resize((CELL,CELL),Image.LANCZOS)).astype(float); al=a[...,3:]/255; mean=(a[...,:3]*al).sum((0,1))/max(al.sum(),1)
    rgb=np.where(al>.02,a[...,:3],mean); A=np.clip((al-.18)/.5,0,1); A[:2]=A[-2:]=0; A[:,:2]=0; A[:,-2:]=0
    return np.concatenate([rgb,A*255],2).round().astype(np.uint8)
o=np.zeros((512,1024,4),np.uint8)
for i in range(8): o[(i//4)*256:(i//4)*256+256,(i%4)*256:(i%4)*256+256]=cell(i)
o[...,:3]=(o[...,:3]//4)*4; o[...,3]=(o[...,3]//16)*17
Image.fromarray(o).save(sys.argv[1],optimize=True); import os; print(os.path.getsize(sys.argv[1]))
