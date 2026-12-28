"""Assemble the character in Blender. Run:  CH_OUT=/some/dir python build.py"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import sdf, head as H, hair, eyes, tex

OUT = tex.OUT
S = .185                              # head unit -> world
HC = np.array([0, -.005, 1.035])      # head centre in the world
t0 = time.time()


def log(*a):
    print(f'[{time.time() - t0:5.1f}s]', *a, flush=True)


def w(p):
    return np.asarray(p) * S + HC


# ---------------------------------------------------------------- materials
def img(n, data=False):
    i = bpy.data.images.get(n + '.png') or bpy.data.images.load(f'{OUT}/{n}.png')
    if data:
        i.colorspace_settings.name = 'Non-Color'
    return i


def material(name, color=None, rough=.5, vcol=False, ctex=None, ntex=None, nstr=1., metal=0, sss=0, sssc=(1, .35, .2), sheen=0, sheenc=(1, 1, 1),
             coat=0, spec=.5, emit=0, scale=None, sheenr=.4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links
    I = b.inputs
    if color is not None:
        I['Base Color'].default_value = (*color, 1)
    I['Roughness'].default_value = rough; I['Metallic'].default_value = metal
    I['Specular IOR Level'].default_value = spec
    if vcol:
        a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'Col'
        L.new(a.outputs['Color'], I['Base Color'])
    if ctex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(ctex); L.new(t.outputs['Color'], I['Base Color'])
    if ntex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(ntex, True)
        n = nt.nodes.new('ShaderNodeNormalMap'); n.inputs['Strength'].default_value = nstr
        L.new(t.outputs['Color'], n.inputs['Color']); L.new(n.outputs['Normal'], I['Normal'])
    if sss:
        I['Subsurface Weight'].default_value = sss; I['Subsurface Radius'].default_value = sssc
        I['Subsurface Scale'].default_value = .012
    if sheen:
        I['Sheen Weight'].default_value = sheen; I['Sheen Tint'].default_value = (*sheenc, 1); I['Sheen Roughness'].default_value = sheenr
    if coat:
        I['Coat Weight'].default_value = coat; I['Coat Roughness'].default_value = .03
    if emit:
        I['Emission Color'].default_value = (1, 1, 1, 1); I['Emission Strength'].default_value = emit
    return m


def obj(name, V, Fc, mat, uv=None, col=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, p)) for p in V], [], [tuple(int(i) for i in f) for f in Fc])
    if uv is not None:
        l = me.uv_layers.new(name='UVMap')
        a = np.concatenate([np.asarray(u, float).reshape(-1, 2) for u in uv]) if isinstance(uv, list) else np.asarray(uv, float).reshape(-1, 2)
        if len(a) == len(V) and len(a) != len(me.loops):
            idx = np.empty(len(me.loops), int); me.loops.foreach_get('vertex_index', idx); a = a[idx]
        l.data.foreach_set('uv', a.ravel())
    if col is not None:
        c = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        c.data.foreach_set('color', np.concatenate([col, np.ones((len(col), 1))], 1).ravel())
    if smooth:
        me.shade_smooth()
    me.materials.append(mat); me.validate(); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    return o


def decimate(o, tris):
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if n > tris:
        m = o.modifiers.new('d', 'DECIMATE'); m.ratio = tris / n
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply({'object': o}, modifier='d') if False else None
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        o.modifiers.clear(); old = o.data; o.data = me; bpy.data.meshes.remove(old)
        o.data.shade_smooth()
    return o


def verts(o):
    a = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', a); return a.reshape(-1, 3)


def cached(name, f, lo, hi, h):
    """Meshing is the slow step: reuse it while the sculpt's source is unchanged."""
    import hashlib
    src = open(sdf.__file__).read() + open(f.__code__.co_filename).read() + repr((name, lo, hi, h))
    fn = f'{OUT}/cache_{name}_{hashlib.md5(src.encode()).hexdigest()[:10]}.npz'
    if not os.path.exists(fn):
        V, T = sdf.mesh(f, lo, hi, h); np.savez(fn, V=V, T=T)
    z = np.load(fn)
    return z['V'], z['T']


def sculpt(name, f, lo, hi, h, mat, tris, scale=1., off=(0, 0, 0), color=None, uv=None):
    """Mesh a distance field, reduce it, snap it back to the true surface."""
    V, T = cached(name, f, lo, hi, h)
    o = decimate(obj(name, V, T, mat), tris)
    P = sdf.project(f, verts(o), h * .5, 3)
    n, _ = sdf.grad(f, P, h * .5)
    # winding check
    o.data.vertices.foreach_set('co', P.ravel()); o.data.update()
    vn = np.empty(len(P) * 3, np.float32); o.data.vertices.foreach_get('normal', vn)
    if (vn.reshape(-1, 3) * n).sum() < 0:
        o.data.flip_normals()
    if color is not None:
        c = o.data.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        col = color(P, n)
        c.data.foreach_set('color', np.concatenate([col, np.ones((len(col), 1))], 1).ravel())
    o['P'] = 0
    if uv is not None:
        l = o.data.uv_layers.new(name='UVMap')
        idx = np.empty(len(o.data.loops), int); o.data.loops.foreach_get('vertex_index', idx)
        l.data.foreach_set('uv', uv(P, n, idx, o.data).ravel())
    W_ = P * scale + np.array(off)
    o.data.vertices.foreach_set('co', W_.astype(np.float32).ravel()); o.data.update()
    return o, P


def make_materials():
    M = {}
    M['skin'] = material('Skin', vcol=True, rough=.46, sss=.35, spec=.35, sheen=.12, sheenc=(1, .75, .6))
    M['lid'] = material('Lid', vcol=True, rough=.46, sss=.35, spec=.35)
    M['hair'] = material('Hair', ctex='hair_c', ntex='hair_n', nstr=.7, rough=.44, spec=.5)
    M['brow'] = material('Brow', color=(.022, .012, .009), ntex='hair_n', nstr=1.2, rough=.6, spec=.3)
    M['hairbase'] = material('HairBase', color=(.004, .003, .003), rough=.6)
    M['eye'] = material('Eye', ctex='iris', rough=.12, coat=1., spec=.5)
    M['glint'] = material('Glint', color=(1, 1, 1), emit=2.2, rough=1)
    M['lash'] = material('Lash', color=(.008, .005, .005), rough=.6)
    M['teeth'] = material('Teeth', color=(.88, .85, .78), rough=.22, sss=.1, sssc=(1, .8, .6))
    M['tongue'] = material('Tongue', color=tuple(H.lin(206, 92, 92)), rough=.35, sss=.3)
    return M


def morph(o, P, name, d, base=False):
    if not o.data.shape_keys:
        o.shape_key_add(name='Basis', from_mix=False)
    k = o.shape_key_add(name=name, from_mix=False); k.value = 0
    k.data.foreach_set('co', (w(P + d)).astype(np.float32).ravel())
    return k


def build_head(M, hq=1.):
    parts = {}
    o, P = sculpt('Head', H.head, (-1.35, -1.3, -1.75), (1.35, 1.35, 1.3), .0125 / hq, M['skin'], int(46000 * hq), color=H.paint)
    # the sculpt has an open mouth: rest pose is closed with a hint of a smile
    c = H.close_mouth(P)
    rest = P + c
    rest = rest + .34 * H.smile(rest) + .14 * H.smirk(rest)
    o.data.vertices.foreach_set('co', w(rest).astype(np.float32).ravel()); o.data.update()
    morph(o, rest, 'smile', H.smile(rest) * .85)
    morph(o, rest, 'open', (P - rest) + .30 * H.smile(P))
    jaw = P.copy()
    morph(o, rest, 'oh', (P + H.round_o(P)) - rest)
    morph(o, rest, 'pucker', H.pucker(rest))
    parts['head'] = o
    log('head', len(P))
    o, hp = sculpt('HairBase', hair.cap, (-1.4, -1.4, -.9), (1.4, 1.5, 1.6), .022, M['hair'], 16000, S, HC, uv=hair.cap_uv)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    gone = H.hair_mask(hp) < -.05
    bmesh.ops.delete(bm, geom=[vv for vv in bm.verts if gone[vv.index]], context='VERTS')
    bm.to_mesh(o.data); bm.free()
    parts['hairbase'] = o
    V, T, UV, C = hair.locks()
    parts['hair'] = obj('Hair', w(V), T, M['hair'], uv=UV)
    log('hair', len(V))
    for s, n in ((1, 'L'), (-1, 'R')):
        c = H.EYE * [s, 1, 1]
        yaw = np.radians(eyes.YAW) * s
        Rz = np.array([[np.cos(yaw), -np.sin(yaw), 0], [np.sin(yaw), np.cos(yaw), 0], [0, 0, 1]])
        E = lambda V: w(np.asarray(V) @ Rz.T + c)
        V, f, uv = eyes.ball(s)
        parts['eye' + n] = obj('Eye.' + n, w(np.asarray(V) + c), f, M['eye'], uv=uv)
        V, f = eyes.glint(s)
        parts['glint' + n] = obj('Glint.' + n, w(np.asarray(V) + c), f, M['glint'])
        for up in (1, 0):
            V, f = eyes.lid(s, up)
            hp = np.asarray(V) @ Rz.T + c
            col = H.paint(hp.astype(np.float32), None)
            e = np.linalg.norm(V, axis=1) / eyes.R
            col = H.mix(col, H.lin(150, 88, 70), np.clip((1.06 - e) / .05, 0, 1) * .75)
            if (s > 0) != bool(up):
                f = f[:, ::-1]
            parts[('lidU' if up else 'lidD') + n] = obj(('LidUp.' if up else 'LidLow.') + n, w(hp), f, M['lid'], col=col)
        V, f = eyes.lash(s)
        parts['lash' + n] = obj('Lash.' + n, E(V), f, M['lash'])
        V, f, uv = eyes.brow(s)
        parts['brow' + n] = obj('Brow.' + n, w(V), f, M['brow'], uv=uv)
    parts['teeth'], _ = sculpt('Teeth', eyes.teeth, (-.45, -1.0, -.75), (.45, -.3, -.35), .011, M['teeth'], 5000, S, HC)
    parts['tongue'], _ = sculpt('Tongue', eyes.tongue, (-.3, -1.0, -.95), (.3, -.2, -.6), .02, M['tongue'], 1200, S, HC)
    for k in parts.values():
        pass
    log('face parts')
    return parts


def fix_normals():
    import bmesh
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.name.split('.')[0] in ('Hair', 'Eye', 'Glint', 'Lash', 'Brow', 'Hem', 'Cuff', 'Ankle', 'Bracelet', 'ZipTeeth') or o.name.startswith(('Stripe', 'Zip', 'Welt')):
            bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not os.path.exists(f'{OUT}/sock_c.png') or '--tex' in sys.argv:
        tex.iris(); tex.strands(); tex.fleece(); tex.sock()
    M = make_materials()
    parts = build_head(M)
    if '--head' not in sys.argv:
        import body
        body.build(M, parts, globals())
    fix_normals()
    if '--head' not in sys.argv:
        import rig
        arm = rig.armature(); rig.skin(parts, arm)
        log('rigged')
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/character.blend')
    log('saved')
