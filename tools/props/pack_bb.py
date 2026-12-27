import sys,json,numpy as np
from PIL import Image
W=sys.argv[1]; o=np.zeros((512,1024,4),np.uint8)
for i,s in enumerate(['neem','peepal','gulmohar','amaltas','eucalyptus','palm','shrub']):
    a=np.asarray(Image.open(f'{W}/bb_{s}.png').convert('RGBA').resize((248,248),Image.LANCZOS)).astype(float); al=a[...,3:]/255; m=(a[...,:3]*al).sum((0,1))/max(al.sum(),1)
    a[...,:3]=np.where(al>.05,a[...,:3],m); a[...,3]=np.clip((a[...,3]-40)*1.5,0,255); y,x=(i//4)*256+4,(i%4)*256+4; o[y-4:y+252,x-4:x+252,:3]=m; o[y:y+248,x:x+248]=a
o[...,:3]=(o[...,:3]//4)*4; o[...,3]=(o[...,3]//16)*17; Image.fromarray(o).save(W+'/billboards.png',optimize=True)
