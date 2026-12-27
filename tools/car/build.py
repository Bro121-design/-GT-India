"""python build.py [--lod] [--ao] [--render name view,view] [--export]"""
import sys, time, os, numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import argparse
ap = argparse.ArgumentParser(); ap.add_argument('--lod', action='store_true'); ap.add_argument('--ao', type=int, default=0)
ap.add_argument('--render', nargs=2); ap.add_argument('--export'); ap.add_argument('--res', default='640x360'); ap.add_argument('--spp', type=int, default=24)
ap.add_argument('--lights'); ap.add_argument('--blend'); ap.add_argument('--work', default='/tmp/claude-0/s/860201673360/scratchpad/car')
a = ap.parse_args()
t0 = time.time()
from parts import Parts
import body, shell_parts
P = Parts(); B = body.carve(a.lod); shell_parts.add_shell(P, B, a.lod)
for mod in ('aero', 'lights', 'wheels', 'details', 'interior'):
    try: m = __import__(mod)
    except ModuleNotFoundError as e:
        if e.name != mod: raise
        continue
    m.add(P, B, a.lod)
if a.lod:   # few draw calls for rivals: 6 body materials, 2 per wheel
    mp = {'underbody': 'black_plastic', 'trim': 'black_plastic', 'titanium': 'rim', 'chrome': 'rim', 'decal': 'paint', 'disc': 'rim'}
    src = P.d; P.d = type(src)(src.default_factory)
    for n, mm in src.items():
        if n.startswith('caliper'): continue
        for k, v in mm.items():
            k = 'chrome' if k == 'titanium' and n == 'body' else mp.get(k, k); P.d['body' if n == 'drs_flap' else n]['black_plastic' if (n[:5] != 'wheel' and k == 'rim') else k] += v
M = P.merged(); tot = 0
for n, mm in M.items():
    c = sum(len(m.T) for m in mm.values()); tot += c
    print(f'{n:16s}{c:8d}  ', {k: len(m.T) for k, m in mm.items()})
print('triangles', tot, 'build', round(time.time() - t0, 1), 's', flush=True)
if a.ao:
    import ao; ao.bake(M, P.origin, a.ao, a.lod); print('ao', round(time.time() - t0, 1), flush=True)
import blender_io as bio
bio.reset()
import bpy
tex = {}
if os.path.exists(os.path.join(os.path.dirname(__file__), 'textures.py')):
    import textures; tex = textures.make()
for n, mm in M.items():
    for k in ('carbon', 'trim'):
        if k in mm and tex and not (a.lod and k == 'trim'): mm[k] = textures.box_uv(mm[k])
    if n == 'steering_wheel':   # keep the column axis on a clean local axis: un-tilt the vertices, tilt the node
        from meshlib import rot; o = np.array(P.origin[n]); R = rot('x', -P.steer_tilt)
        for k in mm: mm[k] = mm[k].xf(R, o - R @ o)
    ob = bio.to_object(n, mm, P.origin.get(n, (0, 0, 0)), tex)
    if n == 'steering_wheel': ob.rotation_euler = (P.steer_tilt, 0, 0)
if a.blend: bpy.ops.wm.save_as_mainfile(filepath=a.blend, compress=True)
if a.export:
    import export; export.run(P, a.export, a.work)
if a.render:
    import rig; sc = bpy.context.scene; bio.ground(); rig.world(sc)
    v = a.render[1].split(','); R = lambda tag: (rig.shots(sc, a.render[0] + tag, v, tuple(map(int, a.res.split('x'))), a.spp), rig.sheet(a.render[0] + tag, v, a.render[0] + tag + '.png'))
    if not a.lights: R('')
    if a.lights: bio.lights(bio.UNLIT); R('_unlit')
    if a.lights:
        bio.lights(bio.LIT); sc.world.node_tree.nodes['Background'].inputs[1].default_value = .10; bpy.data.lights['sun'].energy = .05; R('_lit')
print('done', round(time.time() - t0, 1))
