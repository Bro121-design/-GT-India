"""Mesh builder, AO baker, GLB writer and Cycles preview shared by the landmark and prop scripts. Run with the bpy venv.
Modelling frame is Blender's: x right, y FORWARD (front of the object), z up. The GLB writer turns that into
x right, y up, -z forward (contract axes)."""
import bpy, math, json, struct, random, os
import numpy as np
from mathutils import Vector, Matrix, geometry
from mathutils.bvhtree import BVHTree
R = math.radians
def srgb(h):
    h=h.lstrip('#'); return tuple((c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for c in (int(h[i:i+2],16)/255 for i in (0,2,4)))
# name: (linear base colour, roughness, metalness, extra)
MATS={
 'buildingConcrete':(srgb('#b9b2a4'),.88,0,{}),'buildingBrick':(srgb('#a3543c'),.9,0,{}),'buildingPlaster':(srgb('#e6dfcf'),.85,0,{}),
 'glass':(srgb('#2b3a40'),.08,.1,{}),'roof':(srgb('#a49e92'),.92,0,{}),'metal':(srgb('#9ea3a6'),.38,.9,{}),'bark':(srgb('#6b5a49'),.95,0,{}),
 'treeLeaf':((1,1,1),.75,0,{'map':0,'double':1}),'flower_red':((1,1,1),.7,0,{'map':0,'double':1}),'flower_yellow':((1,1,1),.7,0,{'map':0,'double':1}),
 'treeBillboard':((1,1,1),.85,0,{'map':1}),
 'asphalt':(srgb('#4a4a4b'),.95,0,{}),'sidewalk':(srgb('#a8a196'),.9,0,{}),'water':(srgb('#3f6b78'),.08,0,{}),'grass':(srgb('#5f7a35'),.95,0,{}),
 'water_jet':(srgb('#e4eef2'),.35,0,{'alpha':.42,'double':1}),
 'sign_green':(srgb('#0b6b3a'),.45,0,{}),'sign_blue':(srgb('#0f4fa0'),.45,0,{}),'sign_white':(srgb('#f1f1ec'),.45,0,{}),'sign_black':(srgb('#141414'),.5,0,{}),
 'paint_red':(srgb('#b5301f'),.5,0,{}),'paint_yellow':(srgb('#e2ad1c'),.5,0,{}),'paint_green':(srgb('#2f7a45'),.5,0,{}),
 'lamp_glow':(srgb('#fff2d2'),.4,0,{'emit':(1.0,.86,.62)}),'signal_red':(srgb('#c4140e'),.35,0,{'emit':(.5,.02,.01)}),'signal_amber':(srgb('#e08a10'),.35,0,{'emit':(.35,.16,.01)}),'signal_green':(srgb('#12a35a'),.35,0,{'emit':(.01,.4,.12)}),
 'vcol':((1,1,1),.55,0,{}),'mosaic':((1,1,1),.35,0,{}),'enamel':((1,1,1),.3,0,{}),'vehicle_paint':((1,1,1),.3,.1,{}),'vehicle_trim':((1,1,1),.55,0,{}),'vehicle_glass':(srgb('#1a2226'),.06,0,{}),'rubber':(srgb('#1c1c1d'),.9,0,{}),
 'hand_steel':(srgb('#8f948f'),.42,.75,{}),
}
class M:
    """accumulates polygons; every primitive call keeps its own vertices so smooth shading never leaks between parts"""
    def __init__(s): s.V=[];s.F=[];s.m=[];s.sm=[];s.t=[];s.uv=[];s.N=[];s.T=Matrix();s.st=[];s.tint=(1,1,1);s.ao=[]
    def push(s,p=(0,0,0),rz=0,rx=0,ry=0,sc=1):
        s.st.append(s.T.copy()); S=Matrix.Diagonal((*(sc if hasattr(sc,'__len__') else (sc,)*3),1)); s.T=s.T@Matrix.Translation(p)@Matrix.Rotation(rz,4,'Z')@Matrix.Rotation(ry,4,'Y')@Matrix.Rotation(rx,4,'X')@S; return s
    def pop(s): s.T=s.st.pop()
    def __enter__(s): return s
    def __exit__(s,*a): s.pop()
    def raw(s,V,F,mat,smooth=False,tint=None,uv=None,crease=None,nrm=None,ao=None):
        b=len(s.V); s.V+= [tuple(s.T@Vector(v)) for v in V]; flip=s.T.determinant()<0
        for i,f in enumerate(F):
            f=list(f); u=uv[i] if uv else None; n=nrm[i] if nrm else None
            if flip: f=f[::-1]; u=u[::-1] if u else None; n=n[::-1] if n else None
            s.F.append(tuple(b+k for k in f)); s.m.append(mat); s.sm.append((crease or 50) if smooth else 0); tt=tint[i] if (tint and hasattr(tint[0],'__len__')) else (tint or s.tint); s.t.append(tt); s.uv.append(u)
            s.N.append([tuple((s.T.to_3x3()@Vector(k)).normalized()) for k in n] if n else None); s.ao.append(ao)
        return s
    def face(s,pts,mat,**k): return s.raw(pts,[tuple(range(len(pts)))],mat,**k)
    def box(s,x0,y0,z0,x1,y1,z1,mat,skip='',top=None,**k):
        if x1<x0:x0,x1=x1,x0
        if y1<y0:y0,y1=y1,y0
        V=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        Fs={'b':(0,3,2,1),'t':(4,5,6,7),'s':(0,1,5,4),'e':(1,2,6,5),'n':(2,3,7,6),'w':(3,0,4,7)}      # s = back(-y), n = front(+y)
        for c,f in Fs.items():
            if c not in skip: s.raw([V[i] for i in f],[(0,1,2,3)],top if (c=='t' and top) else mat,**k)
        return s
    def cbox(s,c,d,mat,**k): return s.box(c[0]-d[0]/2,c[1]-d[1]/2,c[2]-d[2]/2,c[0]+d[0]/2,c[1]+d[1]/2,c[2]+d[2]/2,mat,**k)
    def prism(s,poly,z0,z1,mat,top=True,bottom=False,topmat=None,side=True,smooth=False,**k):
        """poly: ccw xy outline (concave ok)"""
        a=sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(poly,poly[1:]+poly[:1])); poly=poly if a>0 else poly[::-1]; n=len(poly)
        z=lambda f,p:f(*p) if callable(f) else f
        if side:
            V=[(*p,z(z0,p)) for p in poly]+[(*p,z(z1,p)) for p in poly]; F=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
            s.raw(V,F,mat,smooth=smooth,**k) if smooth else [s.raw([V[i] for i in f],[(0,1,2,3)],mat,**k) for f in F]
        tris=geometry.tessellate_polygon([[Vector((*p,0)) for p in poly]])
        def orient(t):
            A,B,C=[poly[i] for i in t]; return t if (B[0]-A[0])*(C[1]-A[1])-(B[1]-A[1])*(C[0]-A[0])>0 else t[::-1]
        tris=[orient(tuple(t)) for t in tris]
        if n<=4: tris=[tuple(range(n))]
        if top: s.raw([(*p,z(z1,p)) for p in poly],tris,topmat or mat,**k)
        if bottom: s.raw([(*p,z(z0,p)) for p in poly],[t[::-1] for t in tris],mat,**k)
        return s
    def xprism(s,poly,x0,x1,mat,**k):
        """extrude a (y,z) outline along x"""
        s.st.append(s.T.copy()); s.T=s.T@Matrix(((0,0,1,0),(1,0,0,0),(0,1,0,0),(0,0,0,1))); s.prism(poly,x0,x1,mat,**{'bottom':True,**k}); s.pop(); return s
    def yprism(s,poly,y0,y1,mat,**k):
        """extrude an (x,z) outline along y"""
        s.st.append(s.T.copy()); s.T=s.T@Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1))); s.prism(poly,-y1,-y0,mat,**{'bottom':True,**k}); s.pop(); return s
    def lathe(s,prof,n,mat,a0=0,a1=2*math.pi,smooth=True,sx=1,sy=1,inside=False,capb=False,capt=False,off=0,**k):
        full=abs(a1-a0-2*math.pi)<1e-6; m=n if full else n+1; V=[]
        for r,z in prof: V+=[(sx*r*math.cos(a0+off+(a1-a0)*i/n),sy*r*math.sin(a0+off+(a1-a0)*i/n),z) for i in range(m)]
        F=[(j*m+i,j*m+(i+1)%m,(j+1)*m+(i+1)%m,(j+1)*m+i) for j in range(len(prof)-1) for i in range(n)]
        F=[tuple(dict.fromkeys(f)) for f in F]
        if inside: F=[f[::-1] for f in F]
        s.raw(V,F,mat,smooth=smooth,**k)
        if capt: s.raw(V[-m:],[tuple(range(m))],mat,**k)
        if capb: s.raw(V[:m],[tuple(range(m))[::-1]],mat,**k)
        return s
    def cyl(s,c,r,h,n,mat,r2=None,cap=True,capb=False,**k):
        s.push(c); s.lathe([(r,0),(r if r2 is None else r2,h)],n,mat,capt=cap,capb=capb,**k); s.pop(); return s
    def tube(s,path,rad,n,mat,caps=True,flat=1,smooth=True,**k):
        P=[Vector(p) for p in path]; rad=rad if hasattr(rad,'__len__') else [rad]*len(P); V=[]; up=None
        for i,p in enumerate(P):
            d=(P[min(i+1,len(P)-1)]-P[max(i-1,0)]).normalized()
            if up is None: up=Vector((0,0,1)) if abs(d.z)<.9 else Vector((0,1,0))
            a=d.cross(up).normalized(); b=a.cross(d).normalized(); up=b
            V+=[tuple(p+a*math.cos(2*math.pi*j/n)*rad[i]+b*math.sin(2*math.pi*j/n)*rad[i]*flat) for j in range(n)]
        F=[(i*n+j,(i+1)*n+j,(i+1)*n+(j+1)%n,i*n+(j+1)%n) for i in range(len(P)-1) for j in range(n)]; F=[f[::-1] for f in F]
        F=[f for f in F]; s.raw(V,F,mat,smooth=smooth,**k)
        if caps: s.raw(V[:n],[tuple(range(n))[::-1] ],mat,**k); s.raw(V[-n:],[tuple(range(n))],mat,**k)
        return s
    def beam(s,a,b,w,h,mat,**k):
        """rectangular bar from a to b (w across, h up)"""
        a,b=Vector(a),Vector(b); d=(b-a).normalized(); up=Vector((0,0,1)) if abs(d.z)<.95 else Vector((0,1,0)); x=d.cross(up).normalized()*w/2; y=x.normalized().cross(d)*h/2
        V=[a-x-y,a+x-y,a+x+y,a-x+y,b-x-y,b+x-y,b+x+y,b-x+y]
        for f in [(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(3,2,1,0),(4,5,6,7)]: s.raw([V[i] for i in f],[(0,1,2,3)],mat,**k)
        return s
    def surf(s,fn,nu,nv,mat,smooth=True,double=False,flip=False,wrap=False,**k):
        V=[fn(i/nu,j/nv) for j in range(nv+1) for i in range(nu+1)]; m=nu+1; F=[(j*m+i,j*m+i+1,(j+1)*m+i+1,(j+1)*m+i) for j in range(nv) for i in range(nu)]
        if flip: F=[f[::-1] for f in F]
        s.raw(V,F,mat,smooth=smooth,**k)
        if double: s.raw(V,[f[::-1] for f in F],mat,smooth=smooth,**k)
        return s
    def text(s,txt,size,mat,depth=.05,font=None,align='CENTER',res=2,**k):
        """text standing in the xz plane, readable from +y"""
        c=bpy.data.curves.new('t','FONT'); c.body=txt; c.size=size; c.extrude=depth; c.align_x=align; c.resolution_u=res; o=bpy.data.objects.new('t',c); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update()
        me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); V=[(-v.co.x,v.co.z,v.co.y) for v in me.vertices]; F=[tuple(p.vertices) for p in me.polygons]
        n=[p.normal for p in me.polygons]; F=[f for f,q in zip(F,n) if q.z>-.5]          # drop back faces
        s.raw(V,F,mat,**k); bpy.data.objects.remove(o); bpy.data.curves.remove(c); bpy.data.meshes.remove(me); return s
    def mesh(s,V,F,mat,**k): return s.raw([tuple(map(float,v)) for v in V],[tuple(map(int,f)) for f in F],mat,**k)
    def add(s,o):
        """append another builder through the current transform"""
        b=len(s.V); s.V+=[tuple(s.T@Vector(v)) for v in o.V]; s.F+=[tuple(b+i for i in f) for f in o.F]; r=s.T.to_3x3(); s.N+=[[tuple((r@Vector(k)).normalized()) for k in n] if n else None for n in o.N]
        s.m+=o.m; s.sm+=o.sm; s.t+=o.t; s.uv+=o.uv; s.ao+=o.ao; return s
    def ntri(s): return sum(len(f)-2 for f in s.F)

def face_normals(m):
    V=np.array(m.V); out=np.zeros((len(m.F),3)); ar=np.zeros(len(m.F))
    for i,f in enumerate(m.F):
        p=V[list(f)]; n=np.zeros(3)
        for k in range(1,len(f)-1): n+=np.cross(p[k]-p[0],p[k+1]-p[0])
        l=np.linalg.norm(n); ar[i]=l; out[i]=n/l if l>1e-12 else (0,0,1)
    return V,out,ar
_h=[]; 
for i in range(40):
    u=(i+.5)/40; a=i*2.399963; r=math.sqrt(u); _h.append((r*math.cos(a),r*math.sin(a),math.sqrt(1-u)))
def finish(m,ao_dist=8.,ao_strength=.85,ground=True,floor=.28,extra=None):
    """-> dict material -> arrays (pos,nrm,col,uv,idx) in glTF axes. AO is raycast against the asset itself (and the ground plane)."""
    V,FN,AR=face_normals(m); keep=[i for i in range(len(m.F)) if AR[i]>1e-9]
    tris=[(f[0],f[k],f[k+1]) for f in m.F for k in range(1,len(f)-1)]
    bv=[tuple(v) for v in V]
    if extra: b=len(bv); bv+=extra.V; tris+=[(b+f[0],b+f[k],b+f[k+1]) for f in extra.F for k in range(1,len(f)-1)]
    if ground: b=len(bv); g=600; bv+=[(-g,-g,-.02),(g,-g,-.02),(g,g,-.02),(-g,g,-.02)]; tris+=[(b,b+1,b+2),(b,b+2,b+3)]
    bvh=BVHTree.FromPolygons(bv,tris,epsilon=0) if ao_strength else None; cache={}
    adj={}
    for i in keep:
        if m.sm[i]:
            for v in m.F[i]: adj.setdefault(v,[]).append(i)
    def ao(p,n,lift=0):
        k=(round(lift,2),round(p[0],2),round(p[1],2),round(p[2],2),round(n[0],1),round(n[1],1),round(n[2],1)); r=cache.get(k)
        if r is not None: return r
        N=Vector(n); t=(Vector((0,0,1)) if abs(N.z)<.9 else Vector((1,0,0))).cross(N).normalized(); b=N.cross(t); o=Vector(p)+N*(.004*ao_dist+.002+lift*1.3); occ=0
        for x,y,z in _h:
            h=bvh.ray_cast(o,t*x+b*y+N*z,ao_dist)
            if h[0] is not None: occ+=1-h[3]/ao_dist*.8
        r=max(floor,1-ao_strength*occ/len(_h)); cache[k]=r; return r
    out={}
    for i in keep:
        f=m.F[i]; o=out.setdefault(m.m[i],dict(p=[],n=[],c=[],u=[],i=[],map={})); c=V[list(f)].mean(0); ids=[]; lift=float(np.abs((V[list(f)]-c)@FN[i]).max()) if len(f)>3 else 0.   # keeps the ray origin above a warped quad
        for k,v in enumerate(f):
            p=V[v]; n=FN[i]
            if m.N[i]: n=np.array(m.N[i][k])
            elif m.sm[i]:
                ct=math.cos(R(m.sm[i])); nn=sum((FN[j]*AR[j] for j in adj[v] if FN[j]@FN[i]>ct),np.zeros(3)); l=np.linalg.norm(nn); n=nn/l if l>1e-12 else n
            d=c-p; L=np.linalg.norm(d); q=p+d*min(.15,1.2/max(L,1e-6))
            a=(m.ao[i][k] if hasattr(m.ao[i],'__len__') else m.ao[i]) if m.ao[i] is not None else (ao(q,n if m.sm[i] else FN[i],lift) if bvh else 1); t=m.t[i]; col=tuple(min(1,max(0,a*x)) for x in t)
            uv=m.uv[i][k] if m.uv[i] else None; key=(round(p[0],4),round(p[1],4),round(p[2],4),*(round(x,2) for x in n),*(round(x*255) for x in col),*(round(x,4) for x in uv or ()))
            j=o['map'].get(key)
            if j is None: j=o['map'][key]=len(o['p']); o['p'].append((p[0],p[2],-p[1])); o['n'].append((n[0],n[2],-n[1])); o['c'].append(col); o['u'].append(uv or (0,0))
            ids.append(j)
        if len(f)==4:                              # shorter diagonal
            P=V[list(f)]; o['i']+=[(ids[0],ids[1],ids[2]),(ids[0],ids[2],ids[3])] if np.linalg.norm(P[0]-P[2])<=np.linalg.norm(P[1]-P[3])+1e-6 else [(ids[1],ids[2],ids[3]),(ids[1],ids[3],ids[0])]
        else: o['i']+=[(ids[0],ids[k],ids[k+1]) for k in range(1,len(ids)-1)]
    res={}
    for k,o in out.items():
        ix=np.array([t for t in o['i'] if len(set(t))==3],np.uint32).reshape(-1,3)
        res[k]=dict(p=np.array(o['p'],np.float32),n=np.array(o['n'],np.float32),c=np.array(o['c'],np.float32),u=np.array(o['u'],np.float32),i=ix,uv=any(m.uv[i] for i in keep if m.m[i]==k))
    return res
def tri_count(prims): return sum(len(p['i']) for p in prims.values())

def write_glb(path,nodes,images=(),extras=None):
    """nodes: [{name,prims,extras,children:[...],t:(x,y,z)}] ; float32 position/normal, RGBA8 colour, no interleaving."""
    B=bytearray(); bv=[]; acc=[]; meshes=[]; nd=[]; mats=[]; mi={}
    def view(b,target=None):
        while len(B)%4: B.append(0)
        d={'buffer':0,'byteOffset':len(B),'byteLength':len(b)}; 
        if target: d['target']=target
        B.extend(b); bv.append(d); return len(bv)-1
    def access(a,ct,ty,norm=False,mm=False,target=34962):
        d={'bufferView':view(a.tobytes(),target),'componentType':ct,'count':len(a) if ty!='SCALAR' else a.size,'type':ty}
        if norm: d['normalized']=True
        if mm: d['min']=[float(x) for x in a.min(0)]; d['max']=[float(x) for x in a.max(0)]
        acc.append(d); return len(acc)-1
    def mat(n):
        if n not in mi:
            c,ro,me,x=MATS[n]; d={'name':n,'pbrMetallicRoughness':{'baseColorFactor':[*map(lambda v:round(v,4),c),x.get('alpha',1)],'metallicFactor':me,'roughnessFactor':ro}}
            if 'map' in x and images: d['pbrMetallicRoughness']['baseColorTexture']={'index':x['map']}; d['alphaMode']='MASK'; d['alphaCutoff']=.4
            if 'alpha' in x: d['alphaMode']='BLEND'
            if x.get('double'): d['doubleSided']=True
            if 'emit' in x: d['emissiveFactor']=list(x['emit'])
            mi[n]=len(mats); mats.append(d)
        return mi[n]
    cache={}
    def node(n):
        d={'name':n['name']}
        if n.get('prims'):
            if id(n['prims']) not in cache:
                pr=[]
                for k,p in n['prims'].items():
                    a={'POSITION':access(p['p'],5126,'VEC3',mm=True),'NORMAL':access(p['n'].astype(np.float32),5126,'VEC3'),'COLOR_0':access(np.concatenate([np.round(p['c']*255),np.full((len(p['c']),1),255)],1).astype(np.uint8),5121,'VEC4',True)}
                    if p['uv']: a['TEXCOORD_0']=access(np.round(np.clip(p['u'],0,1)*65535).astype(np.uint16),5123,'VEC2',True)
                    ix=p['i'].astype(np.uint16 if len(p['p'])<65535 else np.uint32).reshape(-1); pr.append({'attributes':a,'indices':access(ix,5123 if ix.dtype==np.uint16 else 5125,'SCALAR',target=34963),'material':mat(k)})
                meshes.append({'name':n['name'],'primitives':pr}); cache[id(n['prims'])]=len(meshes)-1
            d['mesh']=cache[id(n['prims'])]
        if n.get('t'): d['translation']=[round(float(v),4) for v in n['t']]
        if n.get('extras'): d['extras']=n['extras']
        if n.get('children'): d['children']=[node(c) for c in n['children']]
        nd.append(d); return len(nd)-1
    roots=[node(n) for n in nodes]; im=[{'name':os.path.basename(p).rsplit('.',1)[0],'mimeType':'image/png','bufferView':view(open(p,'rb').read())} for p in images]
    while len(B)%4: B.append(0)
    J={'asset':{'version':'2.0','generator':'chandigarh-gt tools/props (Blender '+bpy.app.version_string+')'},'scene':0,'scenes':[{'nodes':roots}],'nodes':nd,'meshes':meshes,'materials':mats,'accessors':acc,'bufferViews':bv,'buffers':[{'byteLength':len(B)}]}
    if extras: J['asset']['extras']=extras
    if im: J['images']=im; J['samplers']=[{'magFilter':9729,'minFilter':9987,'wrapS':33071,'wrapT':33071}]; J['textures']=[{'source':i,'sampler':0} for i in range(len(im))]
    j=json.dumps(J,separators=(',',':')).encode(); j+=b' '*(-len(j)%4)
    with open(path,'wb') as f: f.write(struct.pack('<4sII',b'glTF',2,12+8+len(j)+8+len(B))); f.write(struct.pack('<I4s',len(j),b'JSON')+j); f.write(struct.pack('<I4s',len(B),b'BIN\0')+bytes(B))
    return os.path.getsize(path)

# ---------------------------------------------------------------- Cycles preview
def reset(): bpy.ops.wm.read_factory_settings(use_empty=True)
def bmat(name,images=()):
    if name in bpy.data.materials: return bpy.data.materials[name]
    c,ro,me,x=MATS[name]; m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']; b.inputs['Roughness'].default_value=ro; b.inputs['Metallic'].default_value=me
    a=nt.nodes.new('ShaderNodeVertexColor'); a.layer_name='Col'; mx=nt.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MULTIPLY'; mx.inputs[0].default_value=1; mx.inputs[6].default_value=(*c,1); nt.links.new(a.outputs[0],mx.inputs[7]); last=mx.outputs[2]
    if 'map' in x and images:
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(images[x['map']]); m2=nt.nodes.new('ShaderNodeMix'); m2.data_type='RGBA'; m2.blend_type='MULTIPLY'; m2.inputs[0].default_value=1; nt.links.new(last,m2.inputs[6]); nt.links.new(t.outputs[0],m2.inputs[7]); last=m2.outputs[2]
        g=nt.nodes.new('ShaderNodeMath'); g.operation='GREATER_THAN'; g.inputs[1].default_value=.4; nt.links.new(t.outputs[1],g.inputs[0]); nt.links.new(g.outputs[0],b.inputs['Alpha'])
    nt.links.new(last,b.inputs['Base Color'])
    if 'alpha' in x: b.inputs['Alpha'].default_value=x['alpha']
    if 'emit' in x: b.inputs['Emission Color'].default_value=(*x['emit'],1); b.inputs['Emission Strength'].default_value=1
    return m
def to_bpy(name,prims,loc=(0,0,0),rz=0,images=()):
    P=[];I=[];C=[];U=[];N=[];mi=[];b=0; me=bpy.data.meshes.new(name)
    for k,p in prims.items():
        P.append(p['p']);N.append(p['n']);C.append(p['c']);U.append(p['u']);I.append(p['i']+b);b+=len(p['p']);mi+= [len(me.materials)]*len(p['i']); me.materials.append(bmat(k,images))
    P,N,C,U,I=map(np.concatenate,(P,N,C,U,I)); X=np.stack([P[:,0],-P[:,2],P[:,1]],1); NX=np.stack([N[:,0],-N[:,2],N[:,1]],1)
    me.from_pydata(X.tolist(),[],I.tolist()); me.polygons.foreach_set('material_index',mi); me.polygons.foreach_set('use_smooth',[True]*len(I))
    a=me.color_attributes.new('Col','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.concatenate([C,np.ones((len(C),1))],1).astype(np.float32).ravel()); u=me.uv_layers.new(name='UV'); u.data.foreach_set('uv',np.stack([U[I.ravel()][:,0],1-U[I.ravel()][:,1]],1).astype(np.float32).ravel())
    me.normals_split_custom_set_from_vertices(NX.tolist()); me.update(); o=bpy.data.objects.new(name,me); o.location=loc; o.rotation_euler=(0,0,rz); bpy.context.scene.collection.objects.link(o); return o
def stage(sun=(R(52),0,R(35)),ground=srgb('#8b8a6a'),strength=3.6):
    sc=bpy.context.scene; w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.42,.56,.78,1); w.node_tree.nodes['Background'].inputs[1].default_value=.75
    l=bpy.data.objects.new('sun',bpy.data.lights.new('sun','SUN')); l.data.energy=strength; l.data.angle=.01; l.data.color=(1,.93,.82); l.rotation_euler=sun; sc.collection.objects.link(l)
    if ground:
        me=bpy.data.meshes.new('g'); g=3000; me.from_pydata([(-g,-g,-.01),(g,-g,-.01),(g,g,-.01),(-g,g,-.01)],[],[(0,1,2,3)]); o=bpy.data.objects.new('g',me); sc.collection.objects.link(o); m=bpy.data.materials.new('g'); m.use_nodes=True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*ground,1); m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.95; me.materials.append(m)
def shoot(path,eye,target,lens=35,res=(960,540),spp=20,transparent=False,ortho=None):
    sc=bpy.context.scene; c=bpy.data.cameras.new('c'); o=bpy.data.objects.new('c',c); sc.collection.objects.link(o); sc.camera=o; c.lens=lens; c.clip_end=5000
    if ortho: c.type='ORTHO'; c.ortho_scale=ortho
    o.location=eye; o.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler(); r=sc.render; r.engine='CYCLES'; sc.cycles.samples=spp; sc.cycles.max_bounces=3; sc.cycles.use_denoising=True
    try: sc.cycles.denoiser='OPENIMAGEDENOISE'
    except Exception: sc.cycles.use_denoising=False
    sc.view_settings.view_transform='Standard' if transparent else 'AgX'; r.film_transparent=transparent; r.image_settings.color_mode='RGBA' if transparent else 'RGB'; r.resolution_x,r.resolution_y=res; r.filepath=path; r.threads_mode='FIXED'; r.threads=3
    bpy.ops.render.render(write_still=True); bpy.data.objects.remove(o)
