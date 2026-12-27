# building heights from the player's own TerraPrinter model (3 km square, 1 mm = 15.04 m, vertical x1.5, base 5 mm)
from common import *
import sys
from PIL import Image, ImageDraw
b=open(sys.argv[1],'rb').read(); n=int.from_bytes(b[80:84],'little')
d=np.frombuffer(b,dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]),offset=84,count=n); v=d['v'][d['n'][:,2]>.5]; z=v[:,:,2].mean(1)
o=np.argsort(z); v=v[o]; z=z[o]
a=ll2xz([76.77272,30.74986]); c=ll2xz([76.80408,30.72272]); sx=(c[0]-a[0])/200; R=2.0
N=int(3010/R); im=Image.new('F',(N,N),0); dr=ImageDraw.Draw(im)
for t,h in zip(v,z): dr.polygon([((p[0]+100)*sx/R,(100-p[1])*(c[1]-a[1])/200/R) for p in t],fill=float(h))
im=np.array(im); np.savez(BK+'stlh.npz',h=im,x0=a[0],z0=a[1],r=R); print(sx,a,c,np.unique(np.round(im,1),return_counts=True))
