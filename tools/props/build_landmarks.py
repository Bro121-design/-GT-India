"""build_landmarks.py <work dir with sites.json> <out dir> [--fig mesh.npz[:hy3d]] : landmarks.glb + landmarks.json"""
import sys,os,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from lib import *
import capitol as K, city as T
WK,OUT=sys.argv[1:3]; fig=sys.argv[sys.argv.index('--fig')+1]; hy=fig.endswith(':hy3d'); T.FIG['src']=(fig.replace(':hy3d',''),hy); t0=time.time(); reset(); import pickle; only=sys.argv[sys.argv.index('--only')+1].split(',') if '--only' in sys.argv else []
MLAT=110852.0; MLON=111320.0*math.cos(R(30.7333))*1.00085
S=json.load(open(WK+'/sites.json'))
# id: (label, builder, lat, lon, bearing of the front in degrees, accuracy, AO distance)
F,E_='footprint','estimated'
L=[('palace_of_assembly','Palace of Assembly',K.assembly,30.761021,76.803198,144.4,F,9),('secretariat','Secretariat',K.secretariat,30.761199,76.800583,144.7,F,5),('high_court','Punjab and Haryana High Court',K.high_court,30.757273,76.806566,324.7,F,7),
 ('open_hand','Open Hand Monument',K.open_hand,30.758986,76.807347,323.1,F,6),('tower_of_shadows','Tower of Shadows',K.tower_of_shadows,30.759616,76.804096,2.2,F,6),('geometric_hill','Geometric Hill',K.geometric_hill,30.759571,76.804934,235.3,E_,5),('martyrs_memorial',"Martyrs' Memorial",K.martyrs,30.759245,76.804497,353,E_,5),
 ('gandhi_bhawan','Gandhi Bhawan, Panjab University',T.gandhi_bhawan,30.761828,76.771393,0,F,6),('student_centre','Student Centre, Panjab University',T.student_centre,30.762246,76.769291,0,F,5),('government_museum','Government Museum and Art Gallery',T.museum,30.748978,76.787409,323.8,F,6),
 ('s17_fountain','Sector 17 Plaza fountain',T.s17_fountain,30.74049,76.78194,0,E_,4),('neelam_cinema','Neelam Cinema',T.cinema(33.2,54.8,'NEELAM'),30.739709,76.780724,54.4,F,6),('jagat_cinema','Jagat Cinema',T.cinema(37.0,36.3,'JAGAT',H=14.5),30.737861,76.782236,55,F,6),
 ('lake_club','Chandigarh Lake Club',T.lake_club,30.746113,76.809751,0,F,5),('rock_garden_wall','Rock Garden waterfall',T.rock_wall,30.75262,76.80735,250,E_,4),('elante_mall','Elante Mall',T.elante,30.70533,76.80114,0,F,8),('railway_station','Chandigarh Railway Station',T.railway_station,30.702448,76.821487,287.5,F,6),
 ('pca_stadium','PCA Stadium, Mohali',T.pca_stadium,30.690846,76.737435,10,F,8),('rose_garden_fountain','Rose Garden fountain',T.rose_fountain,30.745948,76.781395,350,F,4),('isbt_17','ISBT Sector 17',T.isbt17,30.735976,76.779099,0,F,7),
 ('s17_block_module','Sector 17 block (one bay)',T.s17_block_module,0,0,0,F,4),('s17_block_arch','Sector 17 block, bay over a road',T.s17_block_arch,0,0,0,F,4),('s17_block_end','Sector 17 block end wall',T.s17_block_end,0,0,0,F,4),('sukhna_promenade','Sukhna Lake promenade (20 m)',T.sukhna_promenade,0,0,0,F,4)]
CIRC=dict(gandhi_bhawan=15.5,student_centre=14.7,s17_fountain=11.2,pca_stadium=106,rose_garden_fountain=18)
def minrect(P):
    P=np.array(P); best=None
    for d in range(90):
        a=R(d); u=np.array([math.cos(a),math.sin(a)]); v=np.array([-u[1],u[0]]); p,q=P@u,P@v; A=(p.max()-p.min())*(q.max()-q.min())
        if best is None or A<best[0]: c=u*(p.max()+p.min())/2+v*(q.max()+q.min())/2; best=(A,c,a,(p.max()-p.min())/2,(q.max()-q.min())/2)
    return best[1:]
r2=lambda v:round(float(v),2)
def ebox(e,n,poly,walls=True): c,a,hx,hz=minrect(poly); return dict(x=r2(e+c[0]),z=r2(-n-c[1]),yaw=round(a,4),hx=r2(hx),hz=r2(hz),walls=walls)
nodes=[]; J=[]; rep=[]
for id_,label,fn,lat,lon,b,acc,ao in L:
    cf=f'{WK}/cache/{id_}.pkl'
    if os.path.exists(cf) and id_ not in only and 'all' not in only: meta,pr,cn=pickle.load(open(cf,'rb'))
    else:
        reset(); m,meta=fn(); ch=meta.pop('_child',None); pr=finish(m,ao_dist=ao,ao_strength=.8,floor=.3); cn=None
        if ch: cn=dict(name=ch[0],prims=finish(ch[1],ao_dist=3,ao_strength=.75,floor=.35,ground=False),t=(ch[2][0],ch[2][2],-ch[2][1]))
        os.makedirs(WK+'/cache',exist_ok=True); pickle.dump((meta,pr,cn),open(cf,'wb')); print(id_,tri_count(pr),'%.0fs'%(time.time()-t0),flush=True)
    h=-R(b)
    if h<-math.pi: h+=2*math.pi
    nd=dict(name=id_,prims=pr,extras=dict(label=label,front='-z',height=meta['height'],frame=meta.get('frame','front')))
    if cn: nd['children']=[cn]
    if meta.get('rotor'): nd['extras']['rotor']=meta['rotor']
    nodes.append(nd); n=tri_count(pr)+(tri_count(nd['children'][0]['prims']) if cn else 0); rep.append((id_,n))
    d=dict(id=id_,name=label,node=id_,footprint=meta['footprint'],height=meta['height'],tris=n,accuracy=acc)
    if lat:
        e,nn=(lon-76.7794)*MLON,(lat-30.7333)*MLAT; d.update(lat=lat,lon=lon,x=r2(e),z=r2(-nn),heading=round(h,4),frontBearing=b)
        w,dp=meta.get('body',meta['footprint'])
        if id_ in CIRC: ed=[dict(x=r2(e),z=r2(-nn),r=CIRC[id_],walls=True)]
        elif id_=='lake_club': ed=[ebox(e,nn,T.LAKE)]
        elif id_=='elante_mall': ed=[ebox(e,nn,[(-14,84),(-52,58),(-16,10),(104,-88),(131,-44),(16,82)]),ebox(e,nn,[(-138,28),(-100,-16),(-54,30),(-86,68)]),ebox(e,nn,T.ELANTE,False)]
        elif id_=='isbt_17': ed=[dict(x=r2(e+2.4),z=r2(-nn+5.9),r=20),ebox(e,nn,[(-15.6,20.6),(-65.5,-15.6),(-12.4,-87.9),(60.4,-35.0),(30.9,-4.9)]),ebox(e,nn,[(-49.1,121),(-126.1,65),(-109.7,42.6),(-30,99)]),ebox(e,nn,[(60.4,-35),(110.1,-102.6),(130.9,-107.4),(47,6.8)])]
        else: ed=[dict(x=r2(e),z=r2(-nn),yaw=round(h,4),hx=w/2,hz=dp/2,walls=id_ not in('open_hand',))]
        if id_=='secretariat':                                                        # ramp towers
            for lx,ly in ((53,17),(-85.5,-17)): c,s=math.cos(h),math.sin(h); lz=-ly; ed.append(dict(x=r2(e+lx*c+lz*s),z=r2(-nn-lx*s+lz*c),yaw=round(h,4),hx=4.6,hz=7.6,walls=True))
        if id_=='open_hand':
            c,s=math.cos(h),math.sin(h)
            for lx,lz,hx,hz in ((14.4,0,.3,19.9),(-14.4,0,.3,19.9),(0,19.7,14.6,.3),(-8.9,-19.7,5.7,.3),(8.9,-19.7,5.7,.3)): ed.append(dict(x=r2(e+lx*c+lz*s),z=r2(-nn-lx*s+lz*c),yaw=round(h,4),hx=hx,hz=hz,walls=True))
        d['edits']=ed
        if meta.get('polygon'): d['outline']=[[r2(e+x),r2(-nn-y)] for x,y in meta['polygon']]
    for k in ('rotor','in_water','tile_x','water_side'):
        if k in meta: d[k]=meta[k]
    J.append(d)
by={d['id']:d for d in J}; inst=[]; arch=[]; ends=[]; ed=[]
for r in S['s17']:
    a=r['ang']; step=r['len']/r['bays']; sx=step/5.26
    gaps=[]
    for i in range(r['bays']):
        o=(i-(r['bays']-1)/2)*step; over=any(o-step/2<x+3.4 and o+step/2>x-3.4 for x in r['open']); (arch if over else inst).append([r2(r['e']+o*math.cos(a)),r2(-r['n']-o*math.sin(a)),round(a,4),round(sx,4),round(r['depth']/30,3)])
        if over: gaps.append((o-step/2,o+step/2)); ends+=[[r2(r['e']+q*math.cos(a)),r2(-r['n']-q*math.sin(a)),round(a+t,4),1,round(r['depth']/30,3)] for q,t,edge in ((o-step/2,0,i-1),(o+step/2,math.pi,i+1)) if not any(abs((edge-(r['bays']-1)/2)*step-x)<step/2+3.4 for x in r['open'])]
    for s in (1,-1): o=s*r['len']/2; ends.append([r2(r['e']+o*math.cos(a)),r2(-r['n']-o*math.sin(a)),round(a if s>0 else a+math.pi,4),1,round(r['depth']/30,3)])
    box=lambda lo,hi,w: dict(x=r2(r['e']+(lo+hi)/2*math.cos(a)),z=r2(-r['n']-(lo+hi)/2*math.sin(a)),yaw=round(a,4),hx=r2((hi-lo)/2),hz=r2(r['depth']/2),walls=w); H=r['len']/2
    if gaps:                                                                    # hide the whole mapped row, but leave the passage free of colliders
        ed.append(box(-H,H,False)); lo=-H
        for g0,g1 in sorted(gaps)+[(H,H)]:
            if g0-lo>.5: ed.append(box(lo,g0,True))
            lo=max(lo,g1)
    else: ed.append(box(-H,H,True))
by['s17_block_module'].update(instances=inst,edits=ed,instanceFormat='[x, z, heading, scaleX, scaleZ]'); by['s17_block_arch'].update(instances=arch,instanceFormat='[x, z, heading, scaleX, scaleZ]'); by['s17_block_end'].update(instances=ends,instanceFormat='[x, z, heading, scaleX, scaleZ]')
by['sukhna_promenade'].update(instances=[[r2(q['e']),r2(-q['n']),round(-R(q['bearing']),4),1,1] for q in S['promenade']],instanceFormat='[x, z, heading, scaleX, scaleZ]')
b=write_glb(OUT+'/landmarks.glb',nodes)
json.dump(dict(notes=dict(axes='node origin = ground centre, y up, front = -z; place at x,z with rotation.y = heading',edits='pass each entry to world.addEdit() to hide mapped buildings and add colliders',ground='buildings carry foundations 2.5-3 m below their origin for sloping terrain',vertexColors='COLOR_0 = baked AO x tint: swapped materials need vertexColors:true',figures='rock_garden_figures: shape generated with Tencent Hunyuan3D-2mini turbo; see tools/props/HUNYUAN_LICENCE_NOTE.txt' if hy else 'rock_garden_figures: hand built'),landmarks=J),open(OUT+'/landmarks.json','w'),separators=(',',':'))
print('landmarks.glb',b,'bytes; tris',sum(n for _,n in rep),'%.0fs'%(time.time()-t0)); print(rep)
