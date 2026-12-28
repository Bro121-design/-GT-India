"""Studio renders with a transparent background:  python studio.py out_dir scale spp shot[,shot]"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
import rig

# name: pose, face, azimuth (+ = his left), elevation, distance, target (x, z), lens, w, h
SHOTS = {
    'front': ('neutral', None, 0, 3, 4.6, (0, .655), 100, 820, 1400), 'quarter': ('neutral', None, 38, 4, 4.6, (0, .655), 100, 820, 1400),
    'left': ('neutral', None, 90, 3, 4.6, (0, .655), 100, 820, 1400), 'right': ('neutral', None, -90, 3, 4.6, (0, .655), 100, 820, 1400),
    'back': ('neutral', None, 180, 4, 4.6, (0, .655), 100, 820, 1400),
    'wave': ('wave', None, 14, 3, 4.6, (0, .665), 100, 1000, 1400), 'thumbs': ('thumbs', None, 20, 3, 4.6, (0, .655), 100, 1000, 1400),
    'jump': ('jump', None, 8, -4, 4.6, (0, .78), 100, 1000, 1400), 'proud': ('proud', None, -18, 2, 4.6, (0, .655), 100, 1000, 1400),
    'think': ('think', None, -12, 3, 4.6, (0, .655), 100, 1000, 1400),
    'bust_front': ('neutral', 'happy', 0, 2, 2.6, (0, .985), 100, 1400, 1400), 'bust_34l': ('neutral', 'calm', 35, 3, 2.6, (0, .985), 100, 1400, 1400),
    'bust_34r': ('neutral', 'calm', -35, 3, 2.6, (0, .985), 100, 1400, 1400), 'bust_side': ('neutral', 'calm', -88, 2, 2.6, (0, .985), 100, 1400, 1400),
    'h1': ('wave', None, 0, 0, .8, (-.28, .93), 100, 700, 700), 'h2': ('wave', None, 60, 0, .8, (-.2, .93), 100, 700, 700), 'h3': ('thumbs', None, 10, 0, .9, (.12, .69), 100, 700, 700), 'h4': ('neutral', None, 80, 0, .8, (.17, .40), 100, 700, 700),
    'd_badge': ('neutral', None, 12, 2, 1.0, (.055, .665), 100, 900, 700), 'd_socks': ('neutral', None, 24, 26, 1.25, (.01, .05), 100, 900, 700),
    'd_kada': ('neutral', None, 58, 8, 1.0, (.17, .43), 100, 900, 700), 'd_stripes': ('neutral', None, 88, 6, 1.5, (0, .62), 100, 900, 700),
}
for f in rig.FACES:
    SHOTS['f_' + f] = ('neutral', f, {'think': -10, 'cheeky': 14, 'wink': 10}.get(f, 0), 2, 2.05, (0, 1.045), 100, 900, 900)

if __name__ == '__main__':
    out, scale, spp, names = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    names = list(SHOTS) if names == 'all' else names.split(',')
    if len(sys.argv) > 5:                                  # share the list between processes: i/n
        i, n = map(int, sys.argv[5].split('/')); names = names[i::n]
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.environ['CH_OUT'] + '/character.blend')
    sc = bpy.context.scene; r = sc.render
    r.engine = 'CYCLES'; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'; sc.cycles.max_bounces = 6
    if len(sys.argv) > 5:
        r.threads_mode = 'FIXED'; r.threads = max(1, (os.cpu_count() or 4) // n)
    r.film_transparent = True; r.image_settings.color_mode = 'RGBA'
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .0
    w = bpy.data.worlds.new('w'); sc.world = w
    bg = w.node_tree.nodes['Background']; bg.inputs[0].default_value = (.80, .86, 1, 1); bg.inputs[1].default_value = .38
    pivot = bpy.data.objects.new('lights', None); sc.collection.objects.link(pivot)

    def area(loc, tgt, sx, sy, e, c):
        l = bpy.data.lights.new('a', 'AREA'); l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.energy = e; l.color = c
        o = bpy.data.objects.new('a', l); sc.collection.objects.link(o); o.location = loc; o.parent = pivot
        o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    area((-1.5, -2.3, 2.2), (0, 0, .9), 1.5, 1.5, 62, (1, .94, .87))
    area((2.3, -1.6, 1.2), (0, 0, .7), 1.6, 2.0, 20, (.84, .91, 1))
    area((1.7, 1.5, 1.9), (0, 0, .75), .8, 2.0, 44, (1, .95, .9))
    area((-1.8, 1.4, 1.5), (0, 0, .75), .8, 2.0, 40, (.86, .93, 1))
    bpy.ops.mesh.primitive_plane_add(size=12); fl = bpy.context.object; fl.is_shadow_catcher = True
    cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    arm = bpy.data.objects['Rig']; fm = [o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys]
    for nme in names:
        pose, fc, az, el, d, (tx, tz), lens, W, H = SHOTS[nme]
        p = rig.POSES[pose]()
        if fc: rig.face(p, **rig.FACES[fc])
        rig.apply(arm, p, meshes=fm)
        a, e = math.radians(az), math.radians(el)
        t = Vector((tx, 0, tz)); cam.lens = lens
        co.location = t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d
        co.rotation_euler = (t - co.location).to_track_quat('-Z', 'Y').to_euler()
        pivot.rotation_euler = (0, 0, a)                  # the light follows the camera
        cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 30
        fl.hide_render = nme.startswith(('bust', 'f_', 'd_b', 'd_k', 'd_st'))
        r.resolution_x, r.resolution_y = int(W * scale), int(H * scale)
        r.filepath = f'{out}/{nme}.png'; bpy.ops.render.render(write_still=True)
        print('done', nme, flush=True)
