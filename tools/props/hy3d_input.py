"""Builds a Rock Garden style mosaic figure from primitives and renders the input image for Hunyuan3D."""
import bpy, math, sys
from mathutils import Vector
OUT=sys.argv[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
import bmesh
from mathutils import Matrix
bm=bmesh.new()
def ball(p,r,sc=(1,1,1),rot=None):
    M=Matrix.Translation(p)@(rot or Matrix())@Matrix.Diagonal((*[r*k for k in sc],1)); bmesh.ops.create_uvsphere(bm,u_segments=28,v_segments=16,radius=1,matrix=M)
def limb(pts,r0,r1,n=16):
    P=[Vector(p) for p in pts]; L=len(P)-1
    for j,(a,b) in enumerate(zip(P,P[1:])):
        for i in range(n):
            t=(j+i/(n-1))/L; ball(a.lerp(b,i/(n-1)),r0+(r1-r0)*t)
def lathe(prof,c=(0,0),n=40,flute=0,k=12):
    rows=[[bm.verts.new((c[0]+r*(1+flute*(z<.8)*math.cos(k*2*math.pi*i/n))*math.cos(2*math.pi*i/n),c[1]+r*(1+flute*(z<.8)*math.cos(k*2*math.pi*i/n))*math.sin(2*math.pi*i/n),z)) for i in range(n)] for r,z in prof]
    for A,B in zip(rows,rows[1:]):
        for i in range(n): bm.faces.new((A[i],A[(i+1)%n],B[(i+1)%n],B[i]))
    bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
lathe([(.36,.05),(.37,.1),(.33,.3),(.27,.55),(.2,.8),(.165,.9),(.19,1.02),(.215,1.12),(.18,1.22),(.075,1.28),(.07,1.4)],n=72,flute=.05)     # fluted skirt + torso
ball((0,0,1.5),.145,(1,1,1.15)); ball((0,-.145,1.49),.034,(1,1,1.5))                         # head, nose
for s in(-1,1):
    ball((.055*s,-.125,1.535),.026); ball((.15*s,0,1.49),.045,(.5,1,1.3)); ball((.15*s,-.02,1.42),.03); ball((.1*s,-.35,.05),.09,(.8,1.4,.7)); ball((.085*s,-.16,1.07),.085)
ball((0,-.13,1.43),.032,(1.6,1,.6)); ball((0,.14,1.47),.1)                                    # mouth, bun
limb([(-.2,0,1.15),(-.42,-.03,.98),(-.3,-.2,.84),(-.13,-.25,.9)],.07,.05); ball((-.1,-.26,.91),.06)
limb([(.2,0,1.15),(.45,-.02,1.25),(.42,-.02,1.55),(.25,-.03,1.83)],.07,.048); ball((.22,-.03,1.86),.06)
limb([(.17*math.cos(a/8*6.283),.17*math.sin(a/8*6.283)*.9,1.24-.03*math.sin(a/8*6.283)) for a in range(9)],.03,.03,8)   # necklace
lathe([(.13,1.66),(.15,1.7),(.13,1.73)]); lathe([(.09,1.72),(.17,1.78),(.215,1.88),(.2,1.98),(.13,2.05),(.085,2.09),(.09,2.13),(.13,2.17),(.13,2.2)])   # head ring, pot
lathe([(.46,0),(.46,.06)])                                                                      # plinth
me=bpy.data.meshes.new('fig'); bm.to_mesh(me); o=bpy.data.objects.new('fig',me); sc.collection.objects.link(o)
rm=o.modifiers.new('r','REMESH'); rm.mode='VOXEL'; rm.voxel_size=.012; sm=o.modifiers.new('s','SMOOTH'); sm.iterations=4
bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data=me
if len(sys.argv)>2: import numpy as np; v=np.empty(len(me.vertices)*3,'f'); me.vertices.foreach_get('co',v); me.calc_loop_triangles(); t=np.empty(len(me.loop_triangles)*3,'i'); me.loop_triangles.foreach_get('vertices',t); np.savez_compressed(sys.argv[2],v=v.reshape(-1,3),f=t.reshape(-1,3))
for p in me.polygons: p.use_smooth=True
m=bpy.data.materials.new('mosaic'); m.use_nodes=True; nt=m.node_tree; N=nt.nodes; L=nt.links; b=N['Principled BSDF']; b.inputs['Roughness'].default_value=.35
tc=N.new('ShaderNodeTexCoord'); v=N.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value=26; L.new(tc.outputs['Object'],v.inputs['Vector'])
sep=N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'],sep.inputs[0])
cr=N.new('ShaderNodeValToRGB'); cr.color_ramp.interpolation='CONSTANT'; L.new(sep.outputs['Z'],cr.inputs[0])
mul=N.new('ShaderNodeMath'); mul.operation='MULTIPLY'; mul.inputs[1].default_value=1/2.2; L.new(sep.outputs['Z'],mul.inputs[0]); L.new(mul.outputs[0],cr.inputs[0])
e=cr.color_ramp.elements; e[0].color=(.7,.7,.66,1); e[1].position=.12; e[1].color=(.05,.25,.45,1)
for pos,c in [(.2,(.75,.74,.7,1)),(.3,(.5,.08,.05,1)),(.36,(.75,.74,.7,1)),(.42,(.05,.3,.2,1)),(.52,(.72,.7,.62,1)),(.6,(.55,.38,.25,1)),(.78,(.45,.12,.06,1))]:
    k=e.new(pos); k.color=c
mix=N.new('ShaderNodeMix'); mix.data_type='RGBA'; mix.blend_type='MULTIPLY'; mix.inputs[0].default_value=.45; L.new(cr.outputs[0],mix.inputs[6]); L.new(v.outputs['Color'],mix.inputs[7]); L.new(mix.outputs[2],b.inputs['Base Color'])
me.materials.append(m)
cam=bpy.data.objects.new('c',bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera=cam; cam.data.lens=70
cam.location=(1.6,-5.6,1.9); cam.rotation_euler=(Vector((0,0,1.08))-cam.location).to_track_quat('-Z','Y').to_euler()
s=bpy.data.objects.new('s',bpy.data.lights.new('s','SUN')); s.data.energy=3; s.data.angle=.4; s.rotation_euler=(.7,.4,.3); sc.collection.objects.link(s)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.8,.85,.9,1); w.node_tree.nodes['Background'].inputs[1].default_value=.7
sc.render.engine='CYCLES'; sc.cycles.samples=24; sc.cycles.use_denoising=False; sc.render.film_transparent=True; sc.render.resolution_x=sc.render.resolution_y=768; sc.render.filepath=OUT; sc.render.image_settings.color_mode='RGBA'
bpy.ops.render.render(write_still=True)
