"""Studio / daylight rig and camera set for beauty checks (Cycles CPU)."""
import bpy, math, time
from mathutils import Vector

VIEWS = {  # position, target, lens (sensor 36)
    'rear34': ((2.9, -5.3, 1.75), (0, -.35, .62), 45),
    'rear34b': ((-3.6, -4.6, 1.35), (0, -.5, .60), 45),
    'chase': ((0, -7.0, 2.1), (0, 0, .75), 35),
    'front34': ((-3.3, 5.1, 1.45), (0, .35, .55), 45),
    'frontlow': ((2.3, 5.2, .75), (0, .5, .55), 45),
    'side': ((14, 0, .75), (0, 0, .64), 100),
    'front': ((0, 14, .75), (0, 0, .66), 190),
    'rear': ((0, -14, .75), (0, 0, .66), 190),
    'top': ((0, .0, 14), (0, .001, .5), 98),
    'reardet': ((1.0, -4.1, 1.15), (0.05, -1.6, .75), 50),
    'frontdet': ((1.35, 4.2, 1.15), (.25, 1.5, .55), 50),
    'lamp1m': ((.95, 3.02, .86), (.70, 1.98, .675), 58),
    'lampside': ((1.75, 2.75, .95), (.72, 1.95, .66), 58),
    'frontfull': ((-.75, 5.6, .95), (0, 1.6, .56), 62),
    'cluster1m': ((.98, -3.10, 1.02), (.62, -2.14, .80), 48),
    'rearfull': ((.55, -5.7, 1.10), (0, -1.9, .66), 62),
    'rear12': ((.62, -3.50, .78), (.02, -2.2, .36), 40),
    'chase56': ((0, -5.6, 2.0), (0, 0, .62), 34),
    'under': ((-.9, -4.3, .32), (0, -2.0, .32), 50),
    'wheel': ((2.6, 1.5, .55), (.8, 1.0, .42), 60),
    'wheelr': ((2.6, -2.2, .6), (.8, -1.2, .45), 60),
    'haunch': ((3.0, -2.2, 1.6), (.5, -.9, .8), 50),
    'hoodtop': ((.9, 3.4, 2.2), (0.1, 1.2, .8), 45),
    'wing': ((-1.7, -3.7, 1.9), (0, -1.9, 1.1), 50),
}


def world(sc, strength=1.0):
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; n = nt.nodes; l = nt.links; n.clear()
    out = n.new('ShaderNodeOutputWorld'); bg = n.new('ShaderNodeBackground'); l.new(bg.outputs[0], out.inputs[0])
    tc = n.new('ShaderNodeTexCoord'); sep = n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Generated'], sep.inputs[0])
    r = n.new('ShaderNodeValToRGB'); mr = n.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = -1; mr.inputs['From Max'].default_value = 1
    l.new(sep.outputs['Z'], mr.inputs['Value']); l.new(mr.outputs[0], r.inputs[0])
    cr = r.color_ramp
    cr.elements[0].position = .47; cr.elements[0].color = (.10, .095, .09, 1)
    cr.elements[1].position = 1; cr.elements[1].color = (.18, .32, .62, 1)
    for p, c in ((.50, (.22, .20, .18, 1)), (.515, (1.0, .92, .80, 1)), (.60, (.55, .68, .90, 1))):
        e = cr.elements.new(p); e.color = c
    l.new(r.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = strength
    s = bpy.data.lights.new('sun', 'SUN'); s.energy = 3.2; s.angle = .02; s.color = (1, .92, .8)
    o = bpy.data.objects.new('sun', s); sc.collection.objects.link(o)
    o.rotation_euler = Vector((.55, .42, -.62)).to_track_quat('-Z', 'Y').to_euler()


def shots(sc, prefix, names, res=(640, 360), spp=24):
    sc.render.engine = 'CYCLES'; c = sc.cycles
    c.device = 'CPU'; c.samples = spp; c.use_denoising = True; c.max_bounces = 6; c.use_adaptive_sampling = True
    c.sample_clamp_indirect = 4
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.use_persistent_data = True
    cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
    for v in names:
        t = time.time(); p, q, L = VIEWS[v]
        co.location = p; co.rotation_euler = (Vector(q) - Vector(p)).to_track_quat('-Z', 'Y').to_euler() if v != 'top' else (0, 0, math.pi / 2); cam.lens = L
        cam.clip_start = .02
        sc.render.filepath = f'{prefix}_{v}.png'; bpy.ops.render.render(write_still=True)
        print(v, round(time.time() - t, 1), 's', flush=True)


def sheet(prefix, names, out, cols=2):
    from PIL import Image
    ims = [Image.open(f'{prefix}_{v}.png').convert('RGB') for v in names]
    w, h = ims[0].size; rows = (len(ims) + cols - 1) // cols
    o = Image.new('RGB', (w * cols, h * rows))
    for i, m in enumerate(ims): o.paste(m, ((i % cols) * w, (i // cols) * h))
    o.save(out)
