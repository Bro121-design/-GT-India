from common import *
from PIL import Image
from scipy import ndimage as nd
import glob
D=S+'dem/'; z=12; n=2**z
xs=range(2919,2925); ys=range(1677,1683)
def rd(x,y):
    p=D+f'{z}_{x}_{y}.png'
    a=np.asarray(Image.open(p).convert('RGB')).astype(float); return a[...,0]*256+a[...,1]+a[...,2]/256-32768
xs=[x for x in xs if os.path.exists(D+f'{z}_{x}_{ys[0]}.png')]; ys=[y for y in ys if os.path.exists(D+f'{z}_{xs[0]}_{y}.png')]
m=np.block([[rd(x,y) for x in xs] for y in ys]); print(m.shape,m.min(),m.max())
def samp(img,x,zz):
    lo,la=xz2ll(x,zz); px=((lo+180)/360*n-xs[0])*256-.5; py=((1-np.arcsinh(np.tan(np.radians(la)))/np.pi)/2*n-ys[0])*256-.5
    return nd.map_coordinates(img,[py,px],order=1,mode='nearest')
mp=156543.03*math.cos(math.radians(LAT0))/n
med=nd.median_filter(m,5); city=nd.gaussian_filter(med,330/mp); hill=nd.gaussian_filter(med,75/mp)
gy,gx=np.gradient(nd.gaussian_filter(med,150/mp),mp); sl=nd.gaussian_filter(np.hypot(gx,gy),200/mp); w=np.clip((sl-.035)/.05,0,1); w=w*w*(3-2*w)
f=city*(1-w)+hill*w
G=62.5; pad=3
gx_=np.arange(X0-pad*G,X1+pad*G+1,G); gz_=np.arange(Z0-pad*G,Z1+pad*G+1,G); XX,ZZ=np.meshgrid(gx_,gz_)
H=samp(f,XX,ZZ); base=float(samp(f,np.array([0.]),np.array([0.]))[0]); H-=base
np.savez(BK+'terrain.npz',H=H,gx=gx_,gz=gz_,base=base)
F=400; fx=np.arange(-17000,25001,F); fz=np.arange(-23500,14001,F); XX,ZZ=np.meshgrid(fx,fz); far=samp(nd.gaussian_filter(m,3),XX,ZZ)-base
np.savez(BK+'far.npz',H=far,x0=fx[0],z0=fz[0],step=F); print('base',base,'city',H.min(),H.max(),'far',far.min(),far.max(),H.shape,far.shape)
for n_,x,zz in(('S17',0,0),('Lake',3500,-1000),('Capitol',1500,-2900),('S43',-2500,1500),('Airport',800,6600)): print(n_,round(float(samp(f,np.array([x*1.]),np.array([zz*1.]))[0]),1))
