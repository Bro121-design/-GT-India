"""Quick contact sheet of the current model:  python look.py out.png view[,view] [size] [samples] [key=value morphs]"""
import bpy, sys, math, os
import numpy as np
from mathutils import Vector
OUT = os.environ['CH_OUT']
out, views = sys.argv[1], sys.argv[2].split(',')
size = int(sys.argv[3]) if len(sys.argv) > 3 else 480
spp = int(sys.argv[4]) if len(sys.argv) > 4 else 24
bpy.ops.wm.open_mainfile(filepath=f'{OUT}/character.blend')
sc = bpy.context.scene
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig
arm = bpy.data.objects.get('Rig')
fm = [o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys]


def setpose(name, fc=None):
    p = rig.POSES[name]()
    if fc:
        rig.face(p, **rig.FACES[fc])
    rig.apply(arm, p, meshes=fm); bpy.context.view_layer.update()


for a in sys.argv[5:]:
    k, val = a.split('=')
    if k == 'pose':
        setpose(val); continue
    if k == 'face':
        setpose('neutral', val); continue
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data.shape_keys and k in o.data.shape_keys.key_blocks:
            o.data.shape_keys.key_blocks[k].value = float(val)
sc.render.engine = 'CYCLES'; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
sc.render.film_transparent = False
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.42, .47, .55, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .55


def area(loc, tgt, size, e, c=(1, 1, 1)):
    l = bpy.data.lights.new('a', 'AREA'); l.size = size; l.energy = e; l.color = c
    o = bpy.data.objects.new('a', l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


area((-1.6, -2.2, 2.4), (0, 0, .9), 1.2, 55, (1, .93, .85))
area((2.2, -1.4, 1.4), (0, 0, .8), 1.6, 16, (.75, .86, 1))
area((1.2, 2.2, 2.2), (0, 0, .9), 1.0, 60, (1, .9, .8))
area((-1.8, 1.6, 1.5), (0, 0, .9), 1.0, 35, (.7, .85, 1))
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 85
V = {  # azimuth (0 front, + = his left), elevation, distance, target z, target x
    'face': (0, 2, 1.55, 1.03, 0), 'q': (32, 4, 1.55, 1.03, 0), 'ql': (-38, 6, 1.55, 1.03, 0), 'side': (-90, 2, 1.6, 1.03, 0), 'back': (180, 8, 1.6, 1.03, 0),
    'top': (20, 45, 1.6, 1.03, 0), 'body': (0, 3, 3.9, .64, 0), 'bq': (35, 6, 3.9, .64, 0), 'bs': (-90, 3, 3.9, .64, 0), 'bb': (180, 5, 3.9, .64, 0),
    'eye': (6, 2, .62, 1.03, .06), 'mouth': (0, 0, .62, .93, 0), 'ear': (75, 5, .7, 1.0, 0), 'chest': (10, 5, 1.7, .62, 0), 'hr': (-10, 4, 1.5, .72, -.10), 'hl': (15, 4, 1.3, .64, .08), 'hand': (40, 10, 1.0, .5, .3), 'feet': (25, 22, 1.2, .1, 0)}
from PIL import Image
ims = []
for i, n in enumerate(views):
    if ':' in n:
        n, q = n.split(':'); setpose(*(q.split('+')))
    az, el, d, tz, tx = V[n]
    a, e = math.radians(az), math.radians(el)
    t = Vector((tx, 0, tz))
    co.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d
    co.rotation_euler = (t - co.location).to_track_quat('-Z', 'Y').to_euler()
    tall = n in ('body', 'bq', 'bs', 'bb')
    sc.render.resolution_x = int(size * (.72 if tall else 1)); sc.render.resolution_y = size
    sc.render.filepath = f'{OUT}/_v{os.getpid()}_{i}.png'
    bpy.ops.render.render(write_still=True)
    ims.append(Image.open(sc.render.filepath).convert('RGB')); os.remove(sc.render.filepath)
W = Image.new('RGB', (sum(i.width for i in ims), size)); x = 0
for i in ims:
    W.paste(i, (x, 0)); x += i.width
W.save(out)
