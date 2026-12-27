"""Parts -> Blender objects, materials, glTF export, Cycles checks."""
import bpy, numpy as np, warnings
warnings.filterwarnings('ignore')
MATS = {  # base colour (linear), metallic, roughness, extras
    'paint': ((.012, .090, .300), .35, .30, dict(coat=1., coat_r=.03)),
    'carbon': ((.022, .023, .025), .2, .38, dict(coat=1., coat_r=.05)),
    'glass': ((.02, .025, .025), 0., .03, dict(alpha=.30)),
    'glass_dark': ((.004, .004, .005), 0., .04, {}),
    'rubber': ((.016, .016, .017), 0., .82, {}),
    'rim': ((.20, .20, .21), .95, .30, dict(coat=.5, coat_r=.1)),
    'disc': ((.42, .41, .40), 1., .34, {}),
    'trim': ((.020, .020, .021), 0., .74, {}),
    'titanium': ((.46, .43, .40), 1., .27, {}),
    'caliper': ((.62, .012, .010), .1, .32, dict(coat=.6, coat_r=.1)),
    'chrome': ((.62, .61, .60), 1., .14, {}),
    'black_plastic': ((.014, .014, .015), 0., .52, {}),
    'headlight': ((.50, .52, .55), 0., .2, dict(emit=((1., .96, .88), .8))),
    'lens': ((.03, .032, .035), 0., .03, dict(alpha=.14, coat=1., coat_r=.02)),
    'lens_red': ((.26, .004, .006), 0., .05, dict(alpha=.45, coat=1., coat_r=.02)),
    'drl': ((.75, .77, .80), 0., .25, dict(emit=((1., .98, .94), 4.))),
    'brakelight': ((.22, .01, .01), 0., .25, dict(emit=((1., .015, .008), .05))),
    'reverse': ((.60, .60, .62), 0., .25, {}),
    'indicator': ((.55, .40, .30), 0., .25, dict(emit=((1., .42, .02), .02))),
    'taillight': ((.28, .01, .01), 0., .25, dict(emit=((1., .02, .012), 1.5))),
    'interior': ((.040, .040, .043), 0., .72, {}),
    'alcantara': ((.050, .050, .053), 0., .95, {}),
    'underbody': ((.010, .010, .010), 0., .85, {}),
    'decal': ((.85, .86, .87), 0., .35, {}),
}


LIT = dict(drl=14., headlight=45., taillight=9., brakelight=28., reverse=0., indicator=0.)
UNLIT = dict(drl=0., headlight=0., taillight=0., brakelight=0., reverse=0., indicator=0.)
STATE = None


def tint(name, V):
    """heat colours on the exhaust tips: straw then blue away from the lip"""
    c = np.ones((len(V), 3))
    if name != 'titanium': return c
    m = (np.abs(V[:, 0]) < .125) & (V[:, 1] < -2.13) & (np.abs(V[:, 2] - .384) < .056)
    d = V[m, 1] + 2.311; k = [0, .012, .030, .050, .075, .11]
    c[m] = np.column_stack([np.interp(d, k, q) for q in ([1, 1, 1.0, .62, .50, .55], [1, .93, .74, .52, .60, .62], [1, .78, .46, .72, 1.0, .85])]); return c


def lights(st):
    for k, v in st.items():
        m = bpy.data.materials.get(k)
        if m: b = m.node_tree.nodes['Principled BSDF']; b.inputs['Emission Strength'].default_value = v


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, tex=None):
    if name in bpy.data.materials: return bpy.data.materials[name]
    c, me, ro, x = MATS[name]; m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*c, 1); b.inputs['Metallic'].default_value = me; b.inputs['Roughness'].default_value = ro
    if 'coat' in x: b.inputs['Coat Weight'].default_value = x['coat']; b.inputs['Coat Roughness'].default_value = x['coat_r']
    if 'alpha' in x: b.inputs['Alpha'].default_value = x['alpha']; m.surface_render_method = 'BLENDED'
    if 'emit' in x: b.inputs['Emission Color'].default_value = (*x['emit'][0], 1); b.inputs['Emission Strength'].default_value = x['emit'][1]
    # vertex colour (baked AO) multiplies the base colour
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
    nt.links.new(vc.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*c, 1)
    if tex and name in tex:
        img = nt.nodes.new('ShaderNodeTexImage'); img.image = tex[name]; nt.links.new(img.outputs[0], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    m.use_backface_culling = True
    return m


def to_object(node, mats, origin=(0, 0, 0), tex=None):
    V, N, T, A, U, mi = [], [], [], [], [], []; o = 0
    names = list(mats)
    for i, k in enumerate(names):
        m = mats[k]; V.append(m.V); N.append(m.N); T.append(m.T + o); A.append(m.A); mi.append(np.full(len(m.T), i)); o += len(m.V)
        U.append(m.UV if m.UV is not None else np.zeros((len(m.V), 2)))
    C = np.concatenate([tint(k, mats[k].V) * mats[k].A[:, None] for k in names])
    V, N, T, A, U, mi = map(np.concatenate, (V, N, T, A, U, mi))
    me = bpy.data.meshes.new(node); org = np.asarray(origin, float)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', (V - org).astype(np.float32).ravel())
    me.loops.add(len(T) * 3); me.loops.foreach_set('vertex_index', T.astype(np.int32).ravel())
    me.polygons.add(len(T)); me.polygons.foreach_set('loop_start', np.arange(0, len(T) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set('material_index', mi.astype(np.int32))
    for k in names: me.materials.append(material(k, tex))
    me.update(calc_edges=True)
    ca = me.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set('color', np.column_stack([C, np.ones(len(A))]).astype(np.float32).ravel())
    if any(m.UV is not None for m in mats.values()):
        uv = me.uv_layers.new(name='UVMap'); uv.data.foreach_set('uv', np.nan_to_num(U)[T.ravel()].astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth', np.ones(len(T), bool))
    nn = np.linalg.norm(N, axis=1, keepdims=True); N = np.where(nn > 1e-6, N / np.maximum(nn, 1e-9), [0, 0, 1.])
    me.normals_split_custom_set_from_vertices(N.astype(np.float32).tolist())
    ob = bpy.data.objects.new(node, me); ob.location = org; bpy.context.scene.collection.objects.link(ob)
    return ob


def ground():
    bpy.ops.mesh.primitive_plane_add(size=80); g = bpy.data.materials.new('g_'); g.use_nodes = True
    b = g.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.16, .16, .165, 1); b.inputs['Roughness'].default_value = .8
    bpy.context.object.data.materials.append(g); bpy.context.object.name = 'ground_'
