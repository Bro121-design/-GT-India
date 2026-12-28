"""Omelette time: a short film. Every frame is computed from the clock, so any frame can be rendered on its own.

python omelette.py strip out.png step [scale] [spp]     contact sheet
python omelette.py render out_dir i/n [scale] [spp]     every n-th frame starting at i
"""
import json, os, sys, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Matrix, Vector, Quaternion
from PIL import Image, ImageDraw, ImageFilter
import body as B, rig, moves, room
from rig import Pose, R, face
from moves import ease, hold, lerp
from room import lathe, cube, tube, mat, add, scallop
OUT = os.environ['CH_OUT']
sin, cos, pi = math.sin, math.cos, math.pi
V3 = Vector
FPS = 24
CT = .475                         # worktop height
PAN0 = V3((-.130, -.335, CT + .058))
BOWL0 = V3((.125, -.300, CT))
SHOTS = [('hello', 2.6), ('crack', 3.7), ('whisk', 2.5), ('pour', 3.3), ('flip', 4.6), ('tada', 3.8)]
TOTAL = sum(d for _, d in SHOTS)


# ---------------------------------------------------------------- arms that reach
J = {k: (V3(tuple(p)), par) for k, (p, par) in rig.joints().items()}


def fk(p, k):
    pos, par = J[k]
    M = fk(p, par) if par else Matrix.Identity(4)
    T = Matrix.Translation(pos)
    if k == 'hips': M = M @ Matrix.Translation(p.loc)
    if k == 'root': M = M @ p.root
    return M @ T @ p.rot.get(k, Matrix.Identity(3)).to_4x4() @ T.inverted()


def frame3(f, b):
    f = f.normalized(); b = (b - f * f.dot(b)).normalized()
    return Matrix((f, b, f.cross(b))).transposed()


def grab(p, n, grip, thumb, back, pole=(.7, .35, -1), at=(.047, 0, -.020)):
    """Put the palm of hand n at a world point. thumb/back: directions of the thumb side and back of the hand."""
    m = 1 if n == 'L' else -1
    t, b = V3(thumb).normalized(), V3(back).normalized(); b = (b - t * t.dot(b)).normalized()
    f = b.cross(t) if m > 0 else t.cross(b)
    ra, rb = V3((B.ARM[0] * m, 0, B.ARM[2])), V3((B.OUTN[0] * m, 0, B.OUTN[2]))
    Rh = frame3(f, b) @ frame3(ra, rb).inverted()
    wr = V3((B.WR[0] * m, B.WR[1], B.WR[2]))
    loc = (ra * at[0] + V3((0, 1, 0)) * at[1] + rb * at[2]) * B.HS
    W = V3(grip) - Rh @ loc
    G = fk(p, 'clav.' + n); Rc = G.to_3x3(); S = G @ V3((B.SH[0] * m, B.SH[1], B.SH[2]))
    a, c = .135, .128
    v = W - S; L = min(v.length, (a + c) * .998); u = v.normalized()
    ca = max(-1, min(1, (a * a + L * L - c * c) / (2 * a * L)))
    pl = V3((pole[0] * m, pole[1], pole[2])); s = (pl - u * pl.dot(u)).normalized()
    E = S + u * (a * ca) + s * (a * math.sqrt(max(0, 1 - ca * ca)))
    up, fo = (E - S).normalized(), (S + u * L - E).normalized()
    A = rig.aim(ra, Rc.inverted() @ up); p.rot['arm.' + n] = A
    Ga = Rc @ A
    fl = Ga.inverted() @ fo; C = rig.aim(ra, fl)
    H = (Ga @ C).inverted() @ Rh
    q = H.to_quaternion(); d = V3((q.x, q.y, q.z)).dot(ra)             # share the twist along the sleeve
    tw = 2 * math.atan2(d, q.w); tw = (tw + pi) % (2 * pi) - pi
    C = C @ Matrix.Rotation(tw * .5, 3, ra)
    p.rot['fore.' + n] = C
    keep = p.rot.get('hand.' + n)
    p.rot['hand.' + n] = (Ga @ C).inverted() @ Rh
    return p


def fingers(p, n, *a, **k):
    h = p.rot.get('hand.' + n); p.hand(n, *a, **k)
    if h is not None: p.rot['hand.' + n] = h
    return p


def rest_arm(p, n):
    p.arm(n, moves.DOWN_U, moves.DOWN_F, palm=8).hand(n, curl=17, thumb=16); return p


# ---------------------------------------------------------------- props
P = {}


def omelette_tex(N=1024):
    rs = np.random.RandomState(3)
    y, x = np.mgrid[0:N, 0:N] / N * 2 - 1; r = np.hypot(x, y)
    f = np.fft.fftfreq(N) * N; fy, fx = np.meshgrid(f, f, indexing='ij'); fr = np.hypot(fx, fy)
    def nz(s): a = np.fft.ifft2(np.fft.fft2(rs.normal(size=(N, N))) * np.exp(-(fr / s) ** 2)).real; return a / a.std()
    n1, n2, n3 = nz(6), nz(22), nz(70)
    def out(c, name): Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).save(f'{OUT}/{name}.png')
    raw = np.array([1.0, .72, .03]) * (1 + .05 * n1 + .04 * n2)[..., None]
    raw = raw + np.clip(n3 - 1.6, 0, 1)[..., None] * .25
    out(raw, 'o_raw')
    g = np.array([.97, .70, .05]) * (1 + .05 * n1 + .05 * n2)[..., None]
    k = np.clip(.42 * (n1 * .55 + n2 * .55 + .15) + .95 * np.clip((r - .70) / .3, 0, 1) ** 1.5, 0, 1)[..., None]
    g = g * (1 - k) + np.array([.74, .40, .05]) * k
    im = Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    for i in range(130):
        a, q = rs.uniform(0, 6.28), rs.uniform(0, .86) ** .6 * .9; cx, cy = (q * cos(a) * .5 + .5) * N, (q * sin(a) * .5 + .5) * N
        c = [(70, 130, 40), (206, 62, 36), (240, 214, 170), (56, 112, 34)][i % 4]; s = rs.uniform(7, 15)
        t = rs.uniform(0, 3); d.polygon([(cx + s * cos(t + j * 1.57) * (1 if j % 2 else .7), cy + s * sin(t + j * 1.57)) for j in range(4)], fill=c)
    im.filter(ImageFilter.GaussianBlur(1.2)).save(f'{OUT}/o_done.png')


def mix_mat():
    m = bpy.data.materials.new('omelette'); nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links
    a = nt.nodes.new('ShaderNodeTexImage'); a.image = bpy.data.images.load(f'{OUT}/o_raw.png')
    c = nt.nodes.new('ShaderNodeTexImage'); c.image = bpy.data.images.load(f'{OUT}/o_done.png')
    x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.name = 'cook'
    ci = [i for i in x.inputs if i.type == 'RGBA']; L.new(a.outputs['Color'], ci[0]); L.new(c.outputs['Color'], ci[1])
    L.new([o for o in x.outputs if o.type == 'RGBA'][0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .3; b.inputs['Specular IOR Level'].default_value = .35
    return m


NR, NT = 12, 56


def omelette_shape(rad=.098, bend=0., sag=0., axis=0., th=.010, grow=1., wob=0.):
    """Vertices of the omelette, lying flat at the origin."""
    t = np.linspace(0, 2 * pi, NT, endpoint=False); r = np.linspace(0, 1, NR) ** .8
    edge = 1 + (.035 * np.sin(3 * t + 1) + .028 * np.sin(5 * t + 2) + .015 * np.sin(9 * t)) * min(1, grow * 1.2)
    Rr = r[:, None] * edge[None] * rad * grow
    x, y = Rr * np.cos(t), Rr * np.sin(t)
    u = x * cos(axis) + y * sin(axis)
    z0 = bend * u ** 2 / .1 + sag * Rr ** 2 / .1 + wob * .004 * np.sin(3 * t + wob * 9) * r[:, None]
    tk = th * np.sqrt(np.clip(1 - r[:, None] ** 5, 0, 1)) + .0008 * np.sin(x * 260) * np.cos(y * 230)
    top = np.stack([x, y, z0 + tk], -1); bot = np.stack([x, y, z0 - .0 * tk], -1)
    return np.concatenate([top.reshape(-1, 3), bot.reshape(-1, 3)])


def blob(n, c, r, m, seg=24):
    a = np.linspace(-pi / 2, pi / 2, seg // 2)
    return lathe(n, [(max(0, cos(t)), sin(t)) for t in a], m, (0, 0, 0), seg)


def join(name, objs):
    for o in objs:
        for md in list(o.modifiers): pass
    dg = bpy.context.evaluated_depsgraph_get()
    V, Fc, uv, mi, mats, sm = [], [], [], [], [], []
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); b = len(V)
        V += [tuple(o.matrix_world @ v.co) for v in me.vertices]
        ul = me.uv_layers.active
        for f in me.polygons:
            Fc.append(tuple(b + i for i in f.vertices)); mt = me.materials[f.material_index]
            if mt not in mats: mats.append(mt)
            mi.append(mats.index(mt)); sm.append(f.use_smooth)
            uv += [tuple(ul.data[l].uv) if ul else (0, 0) for l in f.loop_indices]
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], Fc)
    l = me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv', np.array(uv).ravel())
    for m in mats: me.materials.append(m)
    me.polygons.foreach_set('material_index', mi); me.polygons.foreach_set('use_smooth', sm); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for q in objs: bpy.data.objects.remove(q)
    P[name] = o
    return o


def props():
    omelette_tex()
    pink = mat('pink'); cab = mat('cab'); steel = mat('steel'); iron = mat('iron'); white = mat('white'); wood = mat('wood')
    # the cooking-show counter
    x0, x1, yb, yf = -.62, .62, -.175, -.56
    cube('ctop', (x0 - .03, yf - .03, CT - .030), (x1 + .03, yb + .01, CT), mat('ctop', (246, 232, 206), .35), .008)
    cube('cbody', (x0, yf + .01, .0), (x1, yb, CT - .03), mat('cabD'), .004)
    scallop('ctrim', x0 - .03, x1 + .03, yf - .048, CT - .062, pink)
    for i in range(3):
        a = x0 + .03 + i * .395; cube('cdoor', (a, yf - .012, .05), (a + .38, yf + .012, CT - .085), cab, .006)
        for ix in (0, 1):
            cx = a + .19 + (ix - .5) * .165; cube('cpane', (cx - .065, yf - .015, .095), (cx + .065, yf, CT - .13), mat('pane'), .002)
    # little gas stove
    s = PAN0
    cube('gs', (s.x - .155, s.y - .125, CT), (s.x + .155, s.y + .125, CT + .030), mat('steelD'), .008)
    lathe('gb', [(0, 0), (.036, 0), (.038, .010), (.024, .014), (0, .014)], iron, (s.x, s.y, CT + .030))
    for k in range(4):
        a = k * pi / 2 + pi / 4; tube('gg', [(s.x + .035 * cos(a), s.y + .035 * sin(a), CT + .050), (s.x + .10 * cos(a), s.y + .10 * sin(a), CT + .050), (s.x + .10 * cos(a), s.y + .10 * sin(a), CT + .030)], .0045, iron)
    lathe('gk', [(0, 0), (.019, 0), (.017, .018), (0, .020)], mat('red2', (226, 44, 40), .35), (s.x + .08, s.y - .125, CT + .016), 24, Matrix.Rotation(pi / 2, 4, 'X'))
    fl = mat('flame', (70, 140, 255), .5, emit=5)
    join('flame', [lathe('f', [(.0055, 0), (.0065, .005), (.003, .013), (0, .018)], fl, (s.x + .034 * cos(k * pi / 6), s.y + .034 * sin(k * pi / 6), CT + .036), 10) for k in range(12)])
    # pan: origin at its centre, handle along +X
    pan = [(0, 0), (.098, 0), (.104, .004), (.121, .026), (.125, .028), (.122, .024), (.102, .0055), (0, .0045)]
    hd = mat('phandle', (222, 40, 44), .4)
    join('pan', [lathe('p', pan, mat('nonstick', (26, 26, 30), .28), (0, 0, 0), 64), tube('ph', [(.118, 0, .022), (.150, 0, .034), (.185, 0, .040), (.270, 0, .042)], .0105, hd), lathe('pe', [(0, -.012), (.008, -.009), (.012, 0), (.008, .009), (0, .012)], hd, (.272, 0, .042), 16)])
    # bowl, egg inside
    bl = [(0, 0), (.036, 0), (.040, .004), (.070, .034), (.082, .072), (.085, .074), (.081, .072), (.068, .036), (.038, .008), (0, .007)]
    join('bowl', [lathe('b', bl, mat('bowlM', (66, 178, 196), .25, coat=.5), (0, 0, 0), 56), lathe('br', [(.0713, 0), (.0745, .012)], white, (0, 0, .040), 56)])
    yolk = mat('yolk', (255, 164, 14), .12, coat=1); ew = mat('eggwhite', (250, 236, 176), .1, coat=1)
    lathe('bw', [(0, 0), (.060, 0), (.063, -.002)], ew, (0, 0, 0), 40); P['bw'] = bpy.context.scene.objects['bw']
    for i in range(3): o = blob(f'yolk{i}', 0, 1, yolk); P[f'yolk{i}'] = o
    P['drip'] = blob('drip', 0, 1, ew)
    n = 28; mx = mat('eggmix', (255, 196, 52), .22, coat=.6)
    VV = [(0, 0, 0)] + [(r / 6, a, 0) for r in range(1, 7) for a in range(n)]
    Fc = [(0, 1 + a, 1 + (a + 1) % n) for a in range(n)] + [(1 + (r - 1) * n + a, 1 + r * n + a, 1 + r * n + (a + 1) % n, 1 + (r - 1) * n + (a + 1) % n) for r in range(1, 6) for a in range(n)]
    P['mix'] = add('mix', VV, Fc, mx, [(0, 0)] * sum(len(f) for f in Fc), smooth=True)
    # eggs
    sh = mat('shell', (240, 206, 170), .45); shin = mat('shellin', (252, 246, 236), .5)
    egg = [(.0225 * math.sqrt(max(0, 1 - ((z + .003) / (.030 if z > -.003 else .027)) ** 2)) , z) for z in np.linspace(-.030, .027, 22)]
    egg[0] = (0, -.030); egg[-1] = (0, .027)
    P['egg'] = lathe('egg', egg, sh, (0, 0, 0), 32)
    for k, sg in (('hA', 1), ('hB', -1)):
        prof = [q for q in egg if q[1] * sg >= -.002]
        if sg < 0: prof = prof[::-1]
        o = lathe(k, prof[::-1] if sg > 0 else prof[::-1], sh, (0, 0, 0), 28); me = o.data
        co = np.array([v.co for v in me.vertices]); e = np.abs(co[:, 2]) < .0035; an = np.arctan2(co[:, 1], co[:, 0])
        co[e, 2] = sg * .0010 + .0032 * np.sign(np.sin(an[e] * 7 + .4)); me.vertices.foreach_set('co', co.ravel()); me.update()
        md = o.modifiers.new('s', 'SOLIDIFY'); md.thickness = .0012; me.materials.append(shin); md.material_offset = 1; md.offset = -1
        P[k] = o
    tr = mat('tray', (150, 128, 108), .9); objs = [cube('t', (-.085, -.055, 0), (.085, .055, .016), tr, .006)]
    for i in range(3):
        for j in range(2):
            q = ((i - 1) * .052, (j - .5) * .052)
            objs.append(lathe('tc', [(.019, .010), (.026, .024), (.0245, .024), (.018, .010)], tr, (q[0], q[1], 0), 24))
            if not (i == 2 and j == 1): objs.append(lathe('te', egg, sh, (q[0], q[1], .044), 28))
    join('tray', objs)
    # whisk: grip at origin, wires down
    ws = [tube('wh', [(0, 0, .055), (0, 0, -.050)], .0085, mat('whiskh', (244, 180, 40), .4))]
    for k in range(5):
        a = k * pi / 5; pts = [(cos(a) * r, sin(a) * r, z) for r, z in [(.004, -.045), (.013, -.075), (.024, -.105), (.025, -.125), (.014, -.142), (0, -.146), (-.014, -.142), (-.025, -.125), (-.024, -.105), (-.013, -.075), (-.004, -.045)]]
        ws.append(tube('ww', pts, .0013, steel))
    join('whisk', ws)
    # omelette
    Vv = omelette_shape(); F1 = [(r * NT + a, (r + 1) * NT + a, (r + 1) * NT + (a + 1) % NT, r * NT + (a + 1) % NT) for r in range(NR - 1) for a in range(NT)]
    off = NR * NT; F2 = [tuple(off + i for i in f[::-1]) for f in F1]; e = (NR - 1) * NT; F3 = [(e + a, off + e + a, off + e + (a + 1) % NT, e + (a + 1) % NT) for a in range(NT)]
    Fa = F1 + F2 + F3; uv = [(Vv[i][0] / .212 + .5, Vv[i][1] / .212 + .5) for f in Fa for i in f]
    P['omelette'] = add('omelette', Vv, Fa, mix_mat(), uv, smooth=True)
    # toppings
    rs = np.random.RandomState(12); P['bits'] = []
    kinds = [mat('tom', (226, 48, 34), .25), mat('cor', (58, 140, 40), .5), mat('oni', (250, 226, 214), .3), mat('cor')]
    for i in range(34):
        k = i % 4; s = rs.uniform(.0040, .0062)
        o = cube(f'bit{i}', (-s, -s * .8, -s * (.2 if k in (1, 3) else .6)), (s, s * .8, s * (.2 if k in (1, 3) else .6)), kinds[k], s * .35)
        a, q = rs.uniform(0, 6.28), .080 * rs.uniform(.02, 1) ** .55
        P['bits'].append((o, q * cos(a), q * sin(a), rs.uniform(0, 1), rs.uniform(0, 6.28)))
    P['stream'] = tube('stream', [(0, 0, i) for i in range(12)], .006, mx)
    # chopping board with the chopped things, salt, ketchup
    b = [cube('cb', (-.075, -.05, 0), (.075, .05, .012), wood, .005, 3)]
    for i in range(46):
        k = i % 3; cx = (-.045, 0, .045)[k]; s = .0052; q = (cx + rs.normal(0, .010), rs.normal(0, .016)); z = .012 + s * .6 + max(0, .012 - 18 * ((q[0] - cx) ** 2 + q[1] ** 2) ** .5 * .03) * rs.uniform(0, 1)
        b.append(cube('cc', (-s, -s, -s * .6), (s, s, s * .6), kinds[k], .0014, M=Matrix.Translation((*q, z)) @ Matrix.Rotation(rs.uniform(0, 3), 4, 'Z')))
    join('board', b).location = (.42, -.37, CT)
    P['board'].rotation_euler = (0, 0, .2)
    kt = mat('ketch', (206, 22, 24), .25)
    join('sauce', [lathe('k', [(0, 0), (.024, 0), (.026, .004), (.026, .070), (.016, .088), (.012, .092)], kt, (0, 0, 0), 32), lathe('k2', [(.013, 0), (.013, .012), (.004, .030), (0, .031)], white, (0, 0, .090), 24)]).location = (.53, -.29, CT)
    join('salt', [lathe('k', [(0, 0), (.019, 0), (.021, .010), (.017, .045), (.017, .050)], white, (0, 0, 0), 28), lathe('k2', [(.018, 0), (.018, .012), (.010, .019), (0, .020)], steel, (0, 0, .050), 24)]).location = (.29, -.27, CT)
    # plate and the ketchup smile
    pl = [(0, 0), (.080, 0), (.120, .014), (.124, .016), (.120, .018), (.080, .006), (0, .006)]
    join('plate', [lathe('pl', pl, mat('plateM', (250, 250, 250), .18, coat=.6), (0, 0, 0), 64), lathe('plr', [(.1115, .0140), (.1165, .0163)], mat('plb', (38, 110, 196), .25), (0, 0, .0008), 64)])
    arc = [(.055 * sin(a), -.055 * cos(a) + .008, .0) for a in np.linspace(-1.15, 1.15, 26)]
    join('smile', [tube('sm', arc, .0055, kt, 12)] + [blobat(kt, (sx * .026, .034, .0), (.0085, .0105, .005)) for sx in (-1, 1)])
    # chef's hat, in head space
    hat()


def blobat(m, c, r):
    o = blob('bb', 0, 1, m); o.matrix_world = Matrix.Translation(c) @ Matrix.Diagonal((*r, 1)); bpy.context.view_layer.update(); return o


def hat():
    N, prof = 72, []
    w = mat('hat', (252, 252, 250), .75)
    band = [(.118, 0), (.121, .004), (.121, .058), (.118, .062)]
    puff = [(.116, .056), (.128, .070), (.158, .098), (.170, .128), (.160, .158), (.128, .180), (.075, .190), (0, .193)]
    from scipy.interpolate import PchipInterpolator
    t = np.linspace(0, 1, len(puff)); q = PchipInterpolator(t, np.array(puff))(np.linspace(0, 1, 26))
    V, Fc = [], []
    for i, (r, z) in enumerate(q):
        k = sin(pi * min(1, i / 25 * 1.1)) ** .7
        for j in range(N):
            a = 2 * pi * j / N; pl = 1 + .055 * k * (abs(cos(a * 6)) ** .6 - .6) + .05 * k * sin(a * 2 + 1)
            V.append((r * pl * cos(a), r * pl * sin(a), z + .010 * k * sin(a + 1)))
    Fc = [(i * N + j, i * N + (j + 1) % N, (i + 1) * N + (j + 1) % N, (i + 1) * N + j) for i in range(25) for j in range(N)]
    o1 = add('hp', V, Fc, w, [(0, 0)] * 4 * len(Fc), smooth=True)
    join('hat', [o1, lathe('hb', band, w, (0, 0, 0), 64)])


HAT = Matrix.Translation(V3((.012, .030, 1.035 + .200))) @ Matrix.Rotation(math.radians(-13), 4, 'X') @ Matrix.Rotation(math.radians(7), 4, 'Y')


# ---------------------------------------------------------------- the film
def show(*names):
    """Hide every loose prop, then show the named ones."""
    for k, o in P.items():
        if k in ('bits', 'flame', 'tray', 'board', 'sauce', 'salt', 'hat', 'pan'): continue
        o.hide_render = k not in names
    for b in P['bits']: b[0].hide_render = 'bits' not in names


def put(k, loc, Rm=None, s=(1, 1, 1)):
    s = (s,) * 3 if isinstance(s, (int, float)) else s
    P[k].matrix_world = Matrix.Translation(V3(loc)) @ (Rm.to_4x4() if Rm else Matrix.Identity(4)) @ Matrix.Diagonal((*s, 1))


def set_mix(center, rad, t, amp=1., tilt=None):
    me = P['mix'].data; n = 28; co = [(0, 0, -.010 * amp)]
    for r in range(1, 7):
        for a in range(n):
            th = 2 * pi * a / n; q = r / 6
            co.append((q * rad * cos(th), q * rad * sin(th), amp * (.010 * (q * q - 1) + .0035 * q * sin(2 * th - t * 20) + .002 * q * sin(5 * th + t * 17))))
    me.vertices.foreach_set('co', np.array(co, np.float32).ravel()); me.update(); put('mix', center, tilt)


def set_omelette(M, cook, bits=True, fall=None, **k):
    vv = omelette_shape(**k); me = P['omelette'].data; me.vertices.foreach_set('co', vv.astype(np.float32).ravel()); me.update()
    P['omelette'].matrix_world = M
    m = me.materials[0]; m.node_tree.nodes['cook'].inputs[0].default_value = cook
    m.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .16 + .30 * cook
    ax, bend, sag = k.get('axis', 0), k.get('bend', 0), k.get('sag', 0)
    for i, (o, x, y, ph, a) in enumerate(P['bits']):
        u = x * cos(ax) + y * sin(ax); z = bend * u * u / .1 + sag * (x * x + y * y) / .1 + k.get('th', .010) + .0012
        h = 0. if fall is None else fall(ph)
        if h is None: o.hide_render = True; continue
        o.hide_render = not bits
        o.matrix_world = M @ Matrix.Translation((x, y, z + h)) @ Matrix.Rotation(a + h * 30, 4, 'Z') @ Matrix.Rotation(h * 22, 4, 'X')


def pan_at(c, tilt=0., yaw=pi - .62):
    """Pan centre c, handle pointing to his right and back towards him. tilt lifts the far side."""
    M = Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(tilt, 4, 'Y')
    P['pan'].matrix_world = M
    return M


def pan_grip(p, M, n='R'):
    g = M @ V3((.218, 0, .046)); ax = (M.to_3x3() @ V3((-1, 0, 0)))
    grab(p, n, g, ax, M.to_3x3() @ V3((0, 0, 1)), pole=(.9, .5, -.55), at=(.040, 0, -.022))
    return fingers(p, n, curl=68, thumb=34)


def look_at(p, target, amt=1.):
    """Turn head and eyes to a point."""
    G = fk(p, 'neck'); e = G @ V3((0, -.12, 1.03)); d = G.to_3x3().inverted() @ (V3(target) - e)
    yaw = math.degrees(math.atan2(d.x, -d.y)); pit = math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
    yaw = max(-60, min(60, yaw)) * amt; pit = max(-55, min(55, pit)) * amt
    return yaw, pit


def base(p, lean=0.):
    p.r('spine', x=lean * .5).r('chest', x=lean * .5)
    return p


CAM = {}


def shot_hello(u):
    t = u; k = hold(u, .25, .75, 2.1, 2.55); w = sin(2 * pi * 2.1 * (u - .5)) * hold(u, .6, .8, 1.95, 2.2)
    show('bowl', 'bw', 'yolk0', 'yolk1'); stage(u)
    p = Pose(); p.loc = V3((.004 * sin(u * 3), 0, .010 * abs(sin(u * 2 * pi * 1.05)) * k))
    p.r('chest', y=-3 * k, z=3 * k).r('head', y=(6 + 3 * w) * k, x=2)
    grab(p, 'L', (.215, -.205, CT + .024), (-.7, -.5, 0), (0, .25, 1)); fingers(p, 'L', curl=8, thumb=-4, spread=4)
    rest_arm(p, 'R')
    up = lerp((.60, -.30, -1), (1, -.12, .10), k); fo = lerp((.10, -1, .05), (.55 + .42 * w, -.24, 1), k)
    p.arm('R', up, fo, palm=8 - 78 * k).hand('R', curl=17 - 13 * k, spread=9 * k, thumb=16 - 28 * k)
    p.rot['clav.R'] = R(y=10 * k)
    face(p, smile=.5 + .5 * k, open=.85 * k, squint=.2 + .5 * k, brow=.7 * k, lid=blink(u, 1.9))
    CAM.update(pos=(0, -3.55, 1.12), to=(0, 0, .865), lens=72, foc=3.4)
    return p


def blink(t, *at):
    return max([0] + [1 - abs(t - a) / .085 for a in at if abs(t - a) < .085]) * .98


def stage(u, bowl=None, eggs=True):
    put('bowl', bowl or BOWL0); c = V3(bowl or BOWL0)
    put('bw', c + V3((0, 0, .040)))
    for i, (x, y) in enumerate(((-.022, .012), (.024, .018), (.002, -.024))): put(f'yolk{i}', c + V3((x, y, .043)), None, (.0185, .0185, .0115))
    P['tray'].matrix_world = Matrix.Translation((-.415, -.300, CT)) @ Matrix.Rotation(.12, 4, 'Z')
    pan_at(PAN0 if False else PANREST)


PANREST = V3((-.130, -.335, CT + .056))
PAN_SIDE = V3((-.075, -.335, CT + .056))


def shot_crack(u):
    """Pick an egg, tap tap, open it over the bowl."""
    c = V3((.105, -.290, CT)); show('bowl', 'bw', 'yolk0', 'yolk1')
    stage(u, c); hide_stove(False)
    p = Pose(); base(p, 7 + 3 * hold(u, 1.6, 2.0, 2.7, 3.1)); p.r('hips', z=-2)
    trayegg = V3((-.362, -.265, CT + .048)); rim = c + V3((-.088, .000, .108)); over = c + V3((-.004, 0, .180))
    k1, k2, k3 = ease(.10, .45, u), ease(.62, 1.05, u), ease(1.72, 2.05, u)
    start = V3((-.24, -.17, CT + .10))
    g = start.lerp(trayegg + V3((0, 0, .012)), k1); g = g.lerp(rim, k2); g = g + V3((0, 0, .07 * sin(pi * k2) + .03 * sin(pi * k1)))
    tap = max(hold(u, 1.12, 1.22, 1.22, 1.32), hold(u, 1.42, 1.51, 1.51, 1.64)); back = max(hold(u, 1.02, 1.12, 1.12, 1.22), hold(u, 1.32, 1.42, 1.42, 1.51))
    g = g + V3((.004 * tap, 0, -.024 * tap + .030 * back)); g = g.lerp(over, k3)
    op = ease(2.08, 2.34, u); away = ease(2.85, 3.2, u)
    pr = u > .45 and op == 0
    sep = .030 * op + .010
    gR = g + V3((-sep, 0, 0)) + V3((-.10 * away, .03 * away, -.02 * away)); gL = over + V3((sep + .022, 0, 0)) + V3((.10 * away, .03 * away, -.02 * away))
    grab(p, 'R', gR + V3((-.004, 0, 0)), (.15, -.25, 1), (-.75, .0, .35), at=(.058, 0, -.030)); fingers(p, 'R', curl=24 + 20 * ease(.28, .46, u), thumb=6 + 24 * ease(.28, .46, u))
    hl = V3((.205, -.255, CT + .058)); hl = hl.lerp(gL + V3((.004, 0, 0)), ease(1.72, 2.08, u))
    grab(p, 'L', hl, (-.15 * k3, -.25, 1), (.75, .0, .35), at=(.058, 0, -.030)); fingers(p, 'L', curl=26 + 18 * k3, thumb=10 + 18 * k3)
    if op == 0:
        P['egg'].hide_render = False
        e = trayegg.lerp(g, ease(.44, .56, u)); tl = Matrix.Rotation(pi / 2 * k2, 3, 'Y')
        put('egg', e, tl)
    else:
        for h, sg, q in (('hA', -1, g + V3((-sep + .008, 0, 0)) + V3((-.10 * away, .03 * away, -.02 * away))), ('hB', 1, over + V3((sep - .008, 0, 0)) + V3((.10 * away, .03 * away, -.02 * away)))):
            P[h].hide_render = False
            Rm = Matrix.Rotation(-sg * .55 * op, 3, 'Y') @ Matrix.Rotation(-pi / 2, 3, 'Y')
            P[h].matrix_world = Matrix.Translation(q) @ (Rm.to_4x4())
        f = u - 2.16
        if f > 0:
            top, bot = over.z - .004, c.z + .046; z = top - .5 * 3.4 * f * f; dn = z <= bot
            P['yolk2'].hide_render = False; a = max(0, u - 2.16 - math.sqrt(2 * (top - bot) / 3.4)); wb = math.exp(-a * 6) * cos(a * 26)
            if dn: put('yolk2', (c.x + .002, c.y - .024, bot - .002), None, (.0190 * (1 + .30 * wb), .0190 * (1 + .30 * wb), .0118 * (1 - .4 * wb)))
            else:
                put('yolk2', (c.x + .001, c.y - .016, z), None, (.0165, .0165, .0195))
                P['drip'].hide_render = False; put('drip', (c.x, c.y - .015, (z + top) / 2 + .004), None, (.0085, .0085, max(.012, (top - z) / 2 + .018)))
    tgt = g.lerp(c + V3((0, 0, .05)), ease(2.12, 2.42, u)); cam = V3((.6, -3, 1.0)); kc = ease(3.0, 3.35, u)
    yaw, pit = look_at(p, tgt); y2, p2 = look_at(p, cam)
    yaw, pit = yaw + (y2 - yaw) * kc, pit + (p2 - pit) * kc
    p.r('head', x=-pit * .30 + 3 * tap, z=yaw * .5, y=4 * sin(u * 1.3) + 5 * kc)
    wow = hold(u, 2.10, 2.25, 2.75, 3.0)
    face(p, smile=.25 + .70 * kc + .2 * wow, oh=.55 * wow, open=.55 * kc, pucker=.35 * hold(u, .5, .8, 1.9, 2.1), look=(yaw * .35, pit * .45), brow=.25 + .8 * wow + .1 * kc, frown=.15 * hold(u, 1.0, 1.1, 1.6, 1.8), squint=.45 * kc, lid=max(blink(u, .5, 2.95), .55 * tap))
    CAM.update(pos=(.50, -2.30, 1.14), to=(.0, -.12, .800), lens=60, foc=2.05)
    return p


def shot_whisk(u):
    c = V3((.090, -.285, CT)); show('bowl', 'whisk', 'mix'); stage(u, c)
    f = 3.1; a = 2 * pi * f * u; go = 1 - ease(1.95, 2.10, u)
    tl = Matrix.Rotation(.20 + .03 * sin(a), 3, 'X') @ Matrix.Rotation(-.10 + .03 * cos(a), 3, 'Y'); put('bowl', c + V3((0, 0, .004)), tl)
    set_mix(c + V3((0, 0, .044)), .060, u * go, 1.0 * (.3 + .7 * go), tl)
    p = Pose(); base(p, 9); p.loc = V3((0, 0, .004 * sin(a)))
    q = V3((.026 * cos(a), .022 * sin(a), 0)) * go + V3((0, 0, .11)) * (1 - go) * 1.0
    grip = c + V3((-.022, .012, .180)) + q; tip = c + V3((.6 * q.x, .6 * q.y, .030 + q.z)); d = (grip - tip).normalized()
    Rw = V3((0, 0, 1)).rotation_difference(d).to_matrix(); put('whisk', grip, Rw)
    p.r('clav.R', y=3 * sin(a))
    grab(p, 'R', grip, d, (-.55, -.75, .1), pole=(1, .1, -.35), at=(.044, 0, -.019)); fingers(p, 'R', curl=72, thumb=34)
    grab(p, 'L', c + V3((.092, .006, .055)), (-.25, -.1, 1), (1, .1, .15), at=(.052, 0, -.014)); fingers(p, 'L', curl=26, thumb=16)
    kc = ease(1.75, 2.05, u); cam = V3((.5, -2.4, 1.1)); yaw, pit = look_at(p, c + V3((0, 0, .06))); y2, p2 = look_at(p, cam); yaw += (y2 - yaw) * kc; pit += (p2 - pit) * kc
    p.r('head', x=-pit * .28 + 2.5 * sin(a) * go, z=yaw * .5 + 2 * cos(a) * go, y=-6 + 9 * kc)
    face(p, smile=.72 + .28 * kc, open=.10 * (1 - kc) + .7 * kc, frown=.45 * (1 - kc), squint=.35 + .25 * kc, brow=.2 + .3 * kc, look=(yaw * .3, pit * .42), lid=blink(u, .9))
    CAM.update(pos=(.40, -2.15, 1.18), to=(.02, -.12, .790), lens=61, foc=1.90, stop=1.9)
    return p


def tilt0(u):
    return 1.05 * ease(.40, .75, u) * (1 - ease(1.62, 1.85, u)) + (9 if u > 1.7 else 0)


def shot_pour(u):
    pc = PANREST; show('bowl', 'omelette', 'mix' if tilt0(u) < .45 else 'bowl', *(['stream'] if .55 < u < 1.72 else []), 'bits'); stage(u, BOWL0)
    P['yolk0'].hide_render = True
    pan_at(pc)
    p = Pose(); base(p, 13)
    k = ease(.05, .50, u); off = ease(1.75, 2.10, u); tilt = 1.05 * ease(.40, .75, u) * (1 - ease(1.62, 1.85, u)); left = 1 - ease(.5, 1.7, u)
    bc = V3((.105, -.265, CT + .05)).lerp(V3((.020, -.310, CT + .155)), k).lerp(V3((.25, -.25, CT + .04)), off)
    Tb = Matrix.Rotation(-tilt, 3, 'Y'); put('bowl', bc, Tb)
    if u < 1.75: set_mix(bc + Tb @ V3((-.036 * tilt, 0, .024 + .020 * left * (1 - .5 * tilt))), (.034 + .026 * left) * (1 - .30 * tilt), u * .4, .3, Matrix.Rotation(-tilt * .35, 3, 'Y'))
    grab(p, 'L', bc + Tb @ V3((.090, .004, .050)), Tb @ V3((-.3, -.1, 1)), Tb @ V3((1, .1, .1)), at=(.052, 0, -.014)); fingers(p, 'L', curl=28, thumb=16)
    grow = ease(.62, 1.95, u) ** .8 if u > .62 else 0
    lip = bc + Tb @ V3((-.083, 0, .073)); end = V3((pc.x + .030, pc.y, pc.z + .010))
    sc = P['stream'].data.splines[0].points; e0, e1 = ease(.55, .72, u), ease(1.58, 1.72, u)
    for i, q in enumerate(sc):
        s = e1 + (e0 - e1) * i / 11; x = lip.x + (end.x - lip.x) * (1 - (1 - s) ** 2); z = lip.z + (end.z - lip.z) * s ** 1.7
        q.co = (x, lip.y + (end.y - lip.y) * s, z, 1); q.radius = 1.25 - .5 * s + .12 * sin(s * 14 - u * 30)
    def fall(ph):
        t0 = 2.12 + .62 * ph; f = u - t0
        if f < 0: return None
        h = .13 - .5 * 2.6 * f * f; return max(0, h)
    if grow > .02: set_omelette(Matrix.Translation(pc + V3((0, 0, .0052))), .42 * ease(1.6, 3.3, u), fall=fall, th=.003 + .006 * grow, grow=max(.05, grow), wob=(1 - ease(1.9, 2.3, u)) * .5)
    else: P['omelette'].hide_render = True; [setattr(b[0], 'hide_render', True) for b in P['bits']]
    # right hand: steady on the handle, then sprinkling
    kr = ease(1.70, 2.10, u); sh = sin(u * 2 * pi * 4.2) * hold(u, 2.05, 2.2, 2.8, 3.0)
    M = P['pan'].matrix_world; g0 = M @ V3((.218, 0, .046)); g1 = pc + V3((-.018 + .022 * sh, .030, .165))
    g = g0.lerp(g1, kr) + V3((-.03, .02, .03)) * sin(pi * kr)
    th = (M.to_3x3() @ V3((-1, 0, 0))).lerp(V3((.45, -.5, -.55)), kr); bk = V3((0, 0, 1)).lerp(V3((-.35, -.1, 1)), kr)
    grab(p, 'R', g, th, bk, pole=(.9, .5, -.55), at=(.040 + .030 * kr, 0, -.022)); fingers(p, 'R', curl=68 - 26 * kr, thumb=34)
    yaw, pit = look_at(p, pc + V3((0, 0, .03)))
    p.r('head', x=-pit * .26, z=yaw * .5, y=5 * sin(u * 1.6))
    face(p, smile=.75, open=.35 * hold(u, .8, 1.0, 1.7, 1.9) + .3 * hold(u, 2.1, 2.3, 3.3, 3.5), look=(yaw * .3, pit * .42), squint=.3, brow=.45, lid=blink(u, 1.9))
    CAM.update(pos=(-.38, -2.0, 1.34), to=(-.035, -.17, .765), lens=67, foc=1.86)
    return p


T0, T1 = 1.30, 2.95            # leaves the pan, lands
APEX = .98


def shot_flip(u):
    show('omelette', 'bits'); stage(u); put('bowl', (.36, -.25, CT)); P['bowl'].hide_render = False
    p = Pose()
    b1 = hold(u, .25, .50, .50, .75); wind = hold(u, .80, 1.12, 1.14, 1.27); up = hold(u, 1.14, 1.32, 1.40, 1.85); land = hold(u, 2.90, 3.03, 3.05, 3.40)
    c = PANREST + V3((.005, .035, .055)) * ease(0, .25, u) + V3((0, -.004, -.030)) * wind + V3((.012, .012, .105)) * up + V3((0, 0, .025)) * hold(u, 2.0, 2.4, 2.8, 2.95) + V3((0, 0, -.045)) * land + V3((0, 0, .020)) * b1
    c = c.lerp(PANREST + V3((0, .02, .03)), ease(3.6, 4.0, u))
    tilt = -.10 * wind + .22 * up
    M = pan_at(c, tilt)
    p.loc = V3((0, 0, .012 * b1 - .030 * wind + .030 * up - .028 * land)); base(p, 6 + 6 * wind - 9 * up - 4 * hold(u, 1.5, 1.8, 2.8, 2.95) + 5 * land)
    pan_grip(p, M)
    # omelette: rides the pan, flies, lands
    seat = M @ Matrix.Translation((0, 0, .0052)) @ Matrix.Rotation(-(pi - .62), 4, 'Z')
    if u < T0:
        hop = .012 * hold(u, .42, .52, .52, .66)
        Mo = Matrix.Translation((0, 0, hop)) @ seat; set_omelette(Mo, .42 + .35 * ease(0, 1.2, u), sag=.05 * hop / .012, th=.010); oc = Mo.translation
    elif u < T1:
        s = (u - T0) / (T1 - T0); z0, z1 = CT + .20, CT + .085; h = 4 * APEX * s * (1 - s)
        oc = V3((PANREST.x + .012 * (1 - s), PANREST.y + .035 + .020 * sin(pi * s), z0 + (z1 - z0) * s + h))
        ang = -2 * pi * 2.5 * s
        Mo = Matrix.Translation(oc) @ Matrix.Rotation(ang, 4, 'X') @ Matrix.Rotation(.3 * sin(pi * s), 4, 'Y')
        fl = .55 * sin(u * 21) * (1 - .5 * s); set_omelette(Mo, .80, bend=fl, axis=1.57, th=.010)
    else:
        a = u - T1; wb = math.exp(-a * 7) * cos(a * 30); Mo = seat @ Matrix.Translation((0, 0, .010)) @ Matrix.Rotation(pi, 4, 'X')
        set_omelette(Mo, 1., sag=-.10 * wb - .0, th=.010); oc = Mo.translation
        for q in P['bits']: q[0].hide_render = True
    # left arm: balance, then a fist in the air
    k = hold(u, 1.15, 1.45, 2.6, 2.95); win = ease(3.22, 3.52, u); pump = abs(sin((u - 3.4) * 2 * pi * 1.35)) * win
    u0, f0 = (.62, -.30, -1), (.15, -1, .10); u1, f1 = (1, .10, -.10), (.75, -.30, .55); u2, f2 = (.95, -.06, .35 + .22 * pump), (.12, -.20, 1)
    p.arm('L', lerp(lerp(u0, u1, k), u2, win), lerp(lerp(f0, f1, k), f2, win), palm=-20 * k - 30 * win).hand('L', curl=26 - 18 * k + 52 * win, thumb=14 + 18 * win, spread=6 * k)
    p.r('clav.L', y=-10 * win)
    track = ease(1.32, 1.55, u) * (1 - ease(2.80, 2.98, u)); kc = ease(3.12, 3.40, u)
    far = V3((oc.x, oc.y, min(oc.z, 1.72)))
    y0, p0 = look_at(p, PANREST + V3((0, 0, .05))); y1, p1 = look_at(p, far); y2, p2 = look_at(p, (0, -3, 1.1))
    yaw = y0 + (y1 - y0) * track; pit = p0 + (p1 - p0) * track; yaw += (y2 - yaw) * kc; pit += (p2 - pit) * kc
    p.r('head', x=-pit * .58 + 4 * land, z=yaw * .45 + 3 * sin(u * 9) * hold(u, 1.9, 2.1, 2.5, 2.8), y=6 * win * sin((u - 3.4) * 2 * pi * .68))
    det = hold(u, .3, .6, 1.15, 1.3); wow = hold(u, 1.30, 1.45, 2.75, 2.95)
    face(p, smile=.35 + .65 * win, open=1.0 * win * (.75 + .25 * pump), oh=.85 * wow, pucker=.45 * det, frown=.9 * det, brow=1.25 * wow + .8 * win, wide=wow, squint=.3 * det + .7 * win, look=(yaw * .3, pit * .36), lid=max(blink(u, .2), .9 * hold(u, 2.90, 2.97, 3.08, 3.16)))
    sk = .010 * math.exp(-max(0, u - T1) * 9) * sin((u - T1) * 60) if u > T1 else 0
    CAM.update(pos=(-.16, -2.95, 1.10), to=(.005, 0, .905), lens=57, foc=2.75)
    return p


def shot_tada(u):
    show('plate', 'omelette', 'smile', 'bowl'); stage(u); put('bowl', (.36, -.25, CT))
    k = ease(.0, .42, u); pop = hold(u, .30, .46, .50, .75); tk = ease(1.15, 1.50, u); bob = sin(u * 2 * pi * 1.0)
    p = Pose(); p.loc = V3((.006 * bob, 0, .008 * abs(sin(u * 2 * pi)) + .010 * pop)); base(p, 5 * k)
    p.r('chest', z=-3).r('hips', y=1.5 * bob)
    c = V3((-.060, -.27, .60)).lerp(V3((-.050, -.300, .705 + .012 * pop)), k) + V3((0, 0, .004 * bob))
    tilt = Matrix.Rotation((.95 + .10 * pop) * k, 3, 'X') @ Matrix.Rotation(.06 * bob, 3, 'Y')
    put('plate', c, tilt)
    Mo = Matrix.Translation(c + tilt @ V3((0, .0, .0068))) @ tilt.to_4x4(); set_omelette(Mo, 1., bits=False, rad=.092, th=.010); put('smile', c + tilt @ V3((0, 0, .0172)), tilt)
    grab(p, 'R', c + tilt @ V3((-.104, .010, .002)), tilt @ V3((.30, .35, 1)), tilt @ V3((-.9, .1, -.25)), pole=(1, .3, -.7), at=(.060, 0, -.012)); fingers(p, 'R', curl=30, thumb=30)
    u0, f0 = (.55, -.30, -1), (-.30, -1, .20); u1, f1 = (.66, -.30, -.80), (.18, -.85, .85)
    p.arm('L', lerp(u0, u1, tk), lerp(f0, f1, tk), palm=8 - 44 * tk).hand('L', curl=17, thumb=16 - 62 * tk, each=tuple(17 + (q - 17) * tk for q in (80, 82, 84, 84)))
    yaw, pit = look_at(p, (0, -2.6, 1.0))
    p.r('head', x=-pit * .6 - 2 * pop, z=yaw * .5, y=-5 - 3 * bob)
    face(p, smile=1, open=.80 * k - .35 * hold(u, 1.45, 1.6, 2.2, 2.4), squint=.55, brow=.6 + .3 * pop, wink=hold(u, 1.55, 1.68, 2.10, 2.25), look=(yaw * .3, pit * .3), lid=blink(u, 3.1))
    CAM.update(pos=(.10, -2.55, 1.06), to=(.0, -.05, .860), lens=61, foc=2.3)
    return p


def hide_stove(h): pass


FN = dict(hello=shot_hello, crack=shot_crack, whisk=shot_whisk, pour=shot_pour, flip=shot_flip, tada=shot_tada)


def locate(t):
    for n, d in SHOTS:
        if t < d - 1e-6: return n, t
        t -= d
    return SHOTS[-1][0], SHOTS[-1][1] - 1e-3


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    room.build(); props()
    sc = bpy.context.scene
    with bpy.data.libraries.load(f'{OUT}/character.blend') as (a, b): b.objects = a.objects
    for o in b.objects:
        if o: sc.collection.objects.link(o)
    room.light(sc)
    l = bpy.data.lights.new('face', 'AREA'); l.size = 1.0; l.energy = 24; l.color = (1, .93, .85); o = bpy.data.objects.new('face', l); sc.collection.objects.link(o)
    o.location = (-.5, -2.2, 1.9); o.rotation_euler = (V3((0, 0, .9)) - o.location).to_track_quat('-Z', 'Y').to_euler()
    l2 = bpy.data.lights.new('rim', 'AREA'); l2.size = .9; l2.energy = 26; l2.color = (1, .92, .82); o2 = bpy.data.objects.new('rim', l2); sc.collection.objects.link(o2)
    o2.location = (.9, 1.0, 1.85); o2.rotation_euler = (V3((0, 0, .95)) - o2.location).to_track_quat('-Z', 'Y').to_euler()
    cam = bpy.data.cameras.new('film'); co = bpy.data.objects.new('film', cam); sc.collection.objects.link(co); sc.camera = co
    cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 36
    return sc, co


def pose_frame(sc, co, t):
    n, u = locate(t); p = FN[n](u)
    arm = bpy.data.objects['Rig']; fm = [bpy.data.objects['Head']]
    rig.stand(p, .01) if True else None
    rig.apply(arm, p, meshes=fm)
    P['hat'].matrix_world = fk(p, 'head') @ HAT
    c = V3(CAM['pos']); co.location = c; co.rotation_euler = (V3(CAM['to']) - c).to_track_quat('-Z', 'Y').to_euler()
    cam = co.data; cam.lens = CAM['lens']; cam.dof.use_dof = True; cam.dof.focus_distance = CAM['foc']; cam.dof.aperture_fstop = CAM.pop('stop', 1.1)
    return n


def quality(sc, scale, spp):
    r = sc.render; r.engine = 'CYCLES'; c = sc.cycles; c.samples = spp; c.use_denoising = True; c.device = 'CPU'
    c.max_bounces = 4; c.diffuse_bounces = 2; c.denoising_prefilter = 'FAST'; c.glossy_bounces = 2; c.transmission_bounces = 1; c.caustics_reflective = c.caustics_refractive = False; c.use_adaptive_sampling = False
    r.use_persistent_data = True; r.resolution_x, r.resolution_y = int(1080 * scale), int(1920 * scale)
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - High Contrast'; sc.view_settings.exposure = .16


PLATE_AT = dict(hello=.6, crack=.5, whisk=.5, pour=.5, flip=.88, tada=.6)


def plan(sc, co, step=2):
    """The part of the picture that changes in each shot, as (x0, x1, y0, y1) from 0 to 1."""
    still = {'board', 'tray', 'salt', 'sauce'}; fixed = {o.name for k, o in P.items() if k in still}
    movers = [o for o in sc.objects if o.type == 'MESH' and (o.name in {q.name for k, q in P.items() if k != 'bits' and hasattr(q, 'name')} or o.parent == bpy.data.objects['Rig'] or o.find_armature()) and o.name not in fixed] + [b[0] for b in P['bits']]
    box, first = {}, {}
    for j in range(0, int(round(TOTAL * FPS)), step):
        s = pose_frame(sc, co, j / FPS); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); B = box.setdefault(s, [1., 0., 1., 0.])
        for o in movers:
            if o.hide_render: continue
            e = o.evaluated_get(dg); v = np.empty(len(e.data.vertices) * 3, np.float32); e.data.vertices.foreach_get('co', v); v = v.reshape(-1, 3)[::max(1, len(v) // 3 // 1500)]
            v = v @ np.array(e.matrix_world.to_3x3()).T + np.array(e.matrix_world.translation)
            f0 = first.setdefault((s, o.name), v)                       # a thing that stays put belongs to the plate
            if v.shape == f0.shape and np.abs(v - f0).max() < 2e-4: continue
            v = np.concatenate([v, f0]); v = v[v[:, 2] > CT - .004]    # below the worktop he is out of sight
            if not len(v): continue
            q = np.array(co.matrix_world.inverted()); c = v @ q[:3, :3].T + q[:3, 3]; f = co.data.lens / 36; z = -c[:, 2]
            x = .5 + c[:, 0] / z * f * 16 / 9; y = .5 + c[:, 1] / z * f
            B[0] = min(B[0], x.min()); B[1] = max(B[1], x.max()); B[2] = min(B[2], y.min()); B[3] = max(B[3], y.max())
    m = .05
    return {k: [float(q) for q in (max(0., b[0] - m), min(1., b[1] + m), max(0., b[2] - m * .7), min(1., b[3] + m * .4))] for k, b in box.items()}


if __name__ == '__main__':
    mode = sys.argv[1]; sc, co = setup()
    scale = float(sys.argv[4]) if len(sys.argv) > 4 else .2; spp = int(sys.argv[5]) if len(sys.argv) > 5 else 6
    quality(sc, scale, spp); r = sc.render

    if mode == 'strip':
        ts = [float(x) for x in sys.argv[3].split(',')] if ',' in sys.argv[3] else list(np.arange(0, TOTAL, float(sys.argv[3])))
        if len(sys.argv) > 6:
            i, n = map(int, sys.argv[6].split('/')); r.threads_mode = 'FIXED'; r.threads = max(1, 4 // n)
        else: i, n = 0, 1
        for j, t in enumerate(ts):
            if j % n != i: continue
            pose_frame(sc, co, t); r.filepath = f'{OUT}/_o{j:03d}.png'; t0 = time.time(); bpy.ops.render.render(write_still=True); print('t', round(t, 2), round(time.time() - t0, 1), flush=True)
    elif mode == 'plan':
        # How much of the picture moves in each shot: the rest comes from one clean plate.
        json.dump(plan(sc, co), open(f'{sys.argv[2]}/plan.json', 'w'), indent=1)
    elif mode == 'plates':
        i, n = map(int, sys.argv[3].split('/')); r.threads_mode = 'FIXED'; r.threads = 4 if n == len(SHOTS) else max(1, 4 // n); T0 = 0   # 2/6: only the third shot
        for j, (name, d) in enumerate(SHOTS):
            if j % n == i:
                t0 = time.time(); pose_frame(sc, co, T0 + d * PLATE_AT[name]); r.filepath = f'{sys.argv[2]}/plate_{name}.png'; bpy.ops.render.render(write_still=True); print('plate', name, round(time.time() - t0, 1), flush=True)
            T0 += d
    else:
        i, n = map(int, sys.argv[3].split('/')); r.threads_mode = 'FIXED'; r.threads = max(1, 4 // n); os.makedirs(sys.argv[2], exist_ok=True)
        box = json.load(open(f'{sys.argv[2]}/plan.json')); r.use_border = r.use_crop_to_border = True
        N = int(round(TOTAL * FPS)); order = [j for st in (0, 8, 4, 12, 2, 6, 10, 14, 1, 3, 5, 7, 9, 11, 13, 15) for j in range(st, N, 16)]   # coarse to fine, so problems show early
        for j in order[i::n]:
            fn = f'{sys.argv[2]}/{j:04d}.png'
            if os.path.exists(fn): continue
            t0 = time.time(); s = pose_frame(sc, co, j / FPS)
            r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = box[s]
            r.filepath = fn[:-4] + '.tmp.png'; bpy.ops.render.render(write_still=True); os.replace(r.filepath, fn)
            print('frame', j, round(time.time() - t0, 1), flush=True)
