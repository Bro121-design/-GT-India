"""Film strip of a move:  python strip.py out.png Move n [az]"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
from PIL import Image
import rig, moves
OUT = os.environ['CH_OUT']
bpy.ops.wm.open_mainfile(filepath=f'{OUT}/character.blend')
sc = bpy.context.scene; r = sc.render
r.engine = 'CYCLES'; sc.cycles.samples = 5; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 2; r.threads_mode = 'FIXED'; r.threads = 1
sc.view_settings.view_transform = 'Standard'
w = bpy.data.worlds.new('w'); sc.world = w; w.node_tree.nodes['Background'].inputs[0].default_value = (.7, .75, .8, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .7
l = bpy.data.lights.new('s', 'SUN'); l.energy = 3; lo = bpy.data.objects.new('s', l); lo.rotation_euler = (.8, -.3, 0); sc.collection.objects.link(lo)
bpy.ops.mesh.primitive_plane_add(size=8)
for m in bpy.data.materials:
    if m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED': n.inputs['Subsurface Weight'].default_value = 0
arm = bpy.data.objects['Rig']; fm = [o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys]
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 70
f, D, loop = moves.MOVES[sys.argv[2]]; N = int(sys.argv[3]); az = math.radians(float(sys.argv[4]) if len(sys.argv) > 4 else 15)
t = Vector((0, 0, .72)); co.location = t + Vector((math.sin(az), -math.cos(az), .08)) * 4.4; co.rotation_euler = (t - co.location).to_track_quat('-Z', 'Y').to_euler()
r.resolution_x, r.resolution_y = 210, 300; ims = []
for i in range(N):
    p = f(D * i / N if loop else D * i / (N - 1)); rig.apply(arm, p, meshes=fm)
    r.filepath = f'{OUT}/_s{os.getpid()}.png'; bpy.ops.render.render(write_still=True); ims.append(Image.open(r.filepath).convert('RGB'))
W = Image.new('RGB', (210 * N, 300))
for i, im in enumerate(ims): W.paste(im, (210 * i, 0))
W.save(sys.argv[1]); os.remove(r.filepath)
