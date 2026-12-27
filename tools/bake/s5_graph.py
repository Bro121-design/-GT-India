from common import *
import pickle, heapq, collections as C
R=pickle.load(open(BK+'roads.pkl','rb')); roads=R['roads']; NX=R['nodes']
names=['Madhya Marg','Jan Marg','Dakshin Marg','Himalaya Marg','Purv Marg','Vidya Marg','Vidya Path','Sarovar Path','Udyan Path','Sukhna Path','Chandi Path','Uttar Marg','Shanti Path','Pashchim Marg','Udyog Path','Vigyan Path','Airport Road']
P={}
for n in names:
    p=[r['p'] for r in roads if r['name']==n]
    if p: P[n]=np.concatenate(p); a=P[n]; print(n,len(p),'x',a[:,0].min().round(),a[:,0].max().round(),'z',a[:,1].min().round(),a[:,1].max().round())
k=list(P)
for i in range(len(k)):
    for j in range(i+1,len(k)):
        a,b=P[k[i]],P[k[j]]; d=np.hypot(a[:,None,0]-b[None,:,0],a[:,None,1]-b[None,:,1]); m=np.unravel_index(d.argmin(),d.shape)
        if d[m]<60: print(f'{k[i]} x {k[j]}:',((a[m[0]]+b[m[1]])/2).round().tolist())
