import math, os, numpy as np
S='/tmp/claude-0/s/860201673360/scratchpad/'; GEO=S+'geo/'; BK=S+'bk/'
OUT='/home/user/chandigarh-gt/site/data/'
LAT0,LON0=30.7333,76.7794
MLAT=110852.0; MLON=111320.0*math.cos(math.radians(LAT0))*1.00085   # metres per degree at 30.73N (WGS84)
T=250; TX0,TX1,TZ0,TZ1=-34,31,-30,28      # tile index range [0,1)
X0,X1,Z0,Z1=TX0*T,TX1*T,TZ0*T,TZ1*T
def ll2xz(a):
    a=np.asarray(a,float); return np.stack([(a[...,0]-LON0)*MLON, -(a[...,1]-LAT0)*MLAT],-1)
def xz2ll(x,z): return LON0+x/MLON, LAT0-z/MLAT
nm=lambda r:(r['names'] or {}).get('primary') or ''
HALF={'trunk':(5.4,8.0),'primary':(5.4,7.5),'secondary':(4.4,7.0),'tertiary':(3.9,4.6),'unclassified':(3.0,3.4),'residential':(2.6,2.9),'living_street':(2.2,2.4),'service':(2.2,2.4),'unknown':(2.2,2.4)}
RANK={'trunk':0,'primary':1,'secondary':2,'tertiary':3,'unclassified':4,'residential':5,'living_street':6,'service':7,'unknown':8}
