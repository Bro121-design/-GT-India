"""A toy-box version of the family kitchen. Builds room.blend and can render or bake it."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import bpy
from mathutils import Matrix, Vector
OUT = os.environ['CH_OUT']
rs = np.random.RandomState(7)
PLATE = dict(pos=(0, -4.7, .78), tan_x=.488, shift=.030)     # shift in plate widths


# ---------------------------------------------------------------- painted cloth
def tex_curtain(N=1024):
    im = Image.new('RGB', (N, N), (118, 18, 38)); d = ImageDraw.Draw(im)
    def leaf(x, y, r, a, c):
        for k in range(5):
            t = a + (k - 2) * .62; L = r * (1.0 if k == 2 else .82 if k in (1, 3) else .6)
            tip = (x + L * math.cos(t), y + L * math.sin(t)); w = r * .24
            p = [(x, y), (x + L * .5 * math.cos(t) - w * math.sin(t), y + L * .5 * math.sin(t) + w * math.cos(t)), tip, (x + L * .5 * math.cos(t) + w * math.sin(t), y + L * .5 * math.sin(t) - w * math.cos(t))]
            d.polygon(p, fill=c)
    for ox in (0, 512):
        pts = [(ox + 256 + 90 * math.sin(y / N * 2 * math.pi * 2 + ox), y) for y in range(-20, N + 40, 12)]
        d.line(pts, fill=(196, 142, 120), width=6)
        for i in range(8):
            y = 40 + i * 128; x = ox + 256 + 90 * math.sin(y / N * 4 * math.pi + ox); s = 1 if i % 2 else -1
            for dy in (-N, 0, N): leaf(x + s * 66, y + dy, 58, (0 if s > 0 else math.pi) - .4 * s, (240, 214, 190))
            for dy in (-N, 0, N): leaf(x - s * 58, y + 54 + dy, 34, (math.pi if s > 0 else 0) + .5 * s, (216, 128, 112))
    im.save(f'{OUT}/r_curtain.png')


def tex_plaid(N=512):
    y, x = np.mgrid[0:N, 0:N] / N
    c = np.ones((N, N, 3)) * [96, 58, 46]
    def stripe(u, a, b, col, k):
        nonlocal c
        m = ((u % .5) > a) & ((u % .5) < b); c = np.where(m[..., None], c * (1 - k) + np.array(col) * k, c)
    for u in (x, y):
        stripe(u, .05, .15, (228, 214, 196), .5); stripe(u, .19, .22, (240, 232, 220), .55); stripe(u, .30, .42, (58, 34, 30), .5); stripe(u, .255, .268, (222, 84, 40), .85)
    Image.fromarray(c.clip(0, 255).astype(np.uint8)).save(f'{OUT}/r_plaid.png')


def tex_cushion(W=2048, H=1024):
    im = Image.new('RGB', (W, H), (18, 20, 40)); d = ImageDraw.Draw(im)
    cream, gold, rose, mint = (236, 224, 176), (206, 182, 104), (212, 120, 120), (150, 190, 170)
    def rule(y, h, c): d.rectangle([0, y, W, y + h], fill=c)
    def dots(y, n, r, c):
        for i in range(n):
            x = (i + .5) * W / n; d.ellipse([x - r, y - r, x + r, y + r], fill=c)
    def paisley(cx, cy, s, flip):
        for k, c in ((1, cream), (.80, (30, 34, 60)), (.62, mint), (.42, rose), (.22, cream)):
            pts = []
            for i in range(60):
                t = i / 60 * 2 * math.pi; r = s * k
                x = r * (1.05 * math.cos(t)) * (1 - .35 * math.sin(t)); y = r * 1.25 * math.sin(t)
                x += .55 * r * max(0, math.sin(t)) ** 3 * 1.5
                pts.append((cx + flip * (x * 1.15), cy - y * .86))
            d.polygon(pts, fill=c)
    def zig(y, h, n, c, w):
        d.line([(i * W / n / 2, y + (h if i % 2 else 0)) for i in range(2 * n + 1)], fill=c, width=w)
    y = 0
    for band in range(4):
        y0 = band * 256
        rule(y0 + 6, 10, cream); zig(y0 + 24, 20, 64, gold, 6); rule(y0 + 52, 6, cream); dots(y0 + 72, 80, 7, rose); rule(y0 + 86, 10, cream)
        for i in range(12): paisley((i + .5 + .25 * (band % 2)) * W / 12, y0 + 172, 46, 1 if band % 2 else -1)
        for i in range(12):
            x = (i + 1 + .25 * (band % 2)) * W / 12 % W
            for a in range(6): d.ellipse([x + 13 * math.cos(a * 1.047) - 7, y0 + 170 + 13 * math.sin(a * 1.047) - 7, x + 13 * math.cos(a * 1.047) + 7, y0 + 170 + 13 * math.sin(a * 1.047) + 7], fill=gold)
        rule(y0 + 240, 10, cream)
    im.save(f'{OUT}/r_cushion.png')


def tex_carpet(N=1024):
    y, x = np.mgrid[0:N, 0:N] / N
    u, w = (x + y) * 4, (x - y) * 4
    e = np.minimum(np.abs((u % 1) - .5), np.abs((w % 1) - .5))
    line = np.exp(-(np.abs(.5 - np.maximum(np.abs((u % 1) - .5), np.abs((w % 1) - .5))) / .035) ** 2)
    knot = np.exp(-((np.abs(.5 - np.abs((u % 1) - .5)) ** 2 + np.abs(.5 - np.abs((w % 1) - .5)) ** 2) / .012)) * (np.sin((u + w) * 40) > 0)
    f = np.fft.fftfreq(N) * N; fy, fx = np.meshgrid(f, f, indexing='ij'); r = np.hypot(fx, fy)
    n = np.fft.ifft2(np.fft.fft2(rs.normal(size=(N, N))) * np.exp(-((r - 150) / 110) ** 2)).real; n /= n.std()
    h = -line * 1.0 + knot * .9 + n * .13
    c = np.array([13, 96, 92]) * (1 + .10 * n + .16 * knot - .24 * line)[..., None]
    Image.fromarray(c.clip(0, 255).astype(np.uint8)).save(f'{OUT}/r_carpet.png')
    Image.fromarray(((h - h.min()) / (h.max() - h.min()) * 255).astype(np.uint8)).save(f'{OUT}/r_carpet_h.png')


def tex_wood(N=1024):
    f = np.fft.fftfreq(N) * N; fy, fx = np.meshgrid(f, f, indexing='ij')
    n = np.fft.ifft2(np.fft.fft2(rs.normal(size=(N, N))) * np.exp(-(fx / 5.) ** 2) / (1 + (np.abs(fy) / 22) ** 1.4)).real; n /= n.std()
    k = np.clip(.5 + .28 * n, 0, 1)[..., None]
    Image.fromarray((np.array([86, 46, 24]) * (1 - k) + np.array([164, 100, 56]) * k).astype(np.uint8)).save(f'{OUT}/r_wood.png')


# ---------------------------------------------------------------- little builders
MAT = {}


def lin(c):
    c = np.array(c) / 255.
    return tuple(np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4))


def mat(n, c=None, rough=.5, metal=0, tex=None, bump=None, bs=.3, emit=0, scale=None, coat=0):
    if n in MAT: return MAT[n]
    m = bpy.data.materials.new(n); nt = m.node_tree; b = nt.nodes['Principled BSDF']; I = b.inputs
    if c is not None: I['Base Color'].default_value = (*lin(c), 1)
    I['Roughness'].default_value = rough; I['Metallic'].default_value = metal; I['Coat Weight'].default_value = coat
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{OUT}/{tex}.png'); nt.links.new(t.outputs['Color'], I['Base Color'])
    if bump:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{OUT}/{bump}.png'); t.image.colorspace_settings.name = 'Non-Color'
        bn = nt.nodes.new('ShaderNodeBump'); bn.inputs['Strength'].default_value = bs; bn.inputs['Distance'].default_value = .01
        nt.links.new(t.outputs['Color'], bn.inputs['Height']); nt.links.new(bn.outputs['Normal'], I['Normal'])
    if emit:
        I['Emission Color'].default_value = (*lin(c), 1); I['Emission Strength'].default_value = emit
    MAT[n] = m
    return m


def add(name, V, Fc, m, uv=None, smooth=False, bevel=0, seg=2):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in Fc])
    l = me.uv_layers.new(name='UVMap')
    if uv is not None: l.data.foreach_set('uv', np.asarray(uv, float).ravel())
    me.materials.append(m); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if bevel:
        md = o.modifiers.new('b', 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'ANGLE'; md.harden_normals = False
        me.shade_smooth(); w = o.modifiers.new('w', 'WEIGHTED_NORMAL')
    if smooth: me.shade_smooth()
    return o


def cube(n, lo, hi, m, bevel=.006, uvs=1., M=None):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    Fc = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ax = [(0, 1), (0, 1), (0, 2), (1, 2), (0, 2), (1, 2)]
    uv = [[(V[i][a] * uvs, V[i][b] * uvs) for i in f] for f, (a, b) in zip(Fc, ax)]
    if M is not None: V = [tuple(M @ Vector(v)) for v in V]
    return add(n, V, Fc, m, uv, bevel=bevel)


def lathe(n, prof, m, at=(0, 0, 0), seg=40, M=None, urep=1.):
    prof = np.array(prof, float); k = len(prof); V, Fc, uv = [], [], []
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]); L = L / L[-1]
    for r, z in prof:
        for j in range(seg):
            a = 2 * math.pi * j / seg; V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(k - 1):
        for j in range(seg):
            j2 = (j + 1) % seg; Fc.append((i * seg + j, i * seg + j2, (i + 1) * seg + j2, (i + 1) * seg + j))
            uv.append([(j / seg * urep, L[i]), ((j + 1) / seg * urep, L[i]), ((j + 1) / seg * urep, L[i + 1]), (j / seg * urep, L[i + 1])])
    T = Matrix.Translation(at) @ (M or Matrix.Identity(4))
    V = [tuple(T @ Vector(v)) for v in V]
    o = add(n, V, Fc, m, np.array(uv), smooth=True)
    o.data.set_sharp_from_angle(angle=math.radians(38)) if hasattr(o.data, 'set_sharp_from_angle') else None
    return o


def tube(n, pts, r, m, seg=10):
    c = bpy.data.curves.new(n, 'CURVE'); c.dimensions = '3D'; s = c.splines.new('POLY'); s.points.add(len(pts) - 1)
    for q, p in zip(s.points, pts): q.co = (*p, 1)
    c.bevel_depth = r; c.bevel_resolution = seg // 4; c.use_fill_caps = True; c.materials.append(m)
    o = bpy.data.objects.new(n, c); bpy.context.collection.objects.link(o); return o


def scallop(n, x0, x1, y, z, m, h=.045, w=.052, th=.018):
    """Pink trim with a scalloped lower edge, running along x."""
    k = max(2, round((x1 - x0) / w)); w = (x1 - x0) / k
    pts = [(x0, z + h * .75), (x0, z)]
    for i in range(k):
        for a in np.linspace(0, math.pi, 9)[(0 if i == 0 else 1):]:
            pts.append((x0 + (i + .5) * w - math.cos(a) * w / 2, z - math.sin(a) * h * .42))
    pts += [(x1, z + h * .75)]
    V = [(x, y, zz) for x, zz in pts] + [(x, y + th, zz) for x, zz in pts]; N = len(pts)
    Fc = [tuple(range(N)), tuple(range(2 * N - 1, N - 1, -1))] + [(i, i + N, (i + 1) % N + N, (i + 1) % N) for i in range(N)]
    add(n, V, Fc, m, [(0, 0)] * sum(len(f) for f in Fc), bevel=.003, seg=1)
    cube(n + 'bar', (x0, y - .006, z + h * .55), (x1, y + th + .004, z + h * 1.25), m, .005)


def build():
    tex_curtain(); tex_plaid(); tex_cushion(); tex_carpet(); tex_wood()
    pink = mat('pink', (216, 88, 150), .45); green = mat('green', (44, 150, 108), .42); greenD = mat('greenD', (32, 122, 88), .45)
    cab = mat('cab', (184, 98, 34), .4); cabD = mat('cabD', (158, 80, 26), .45); pane = mat('pane', (16, 17, 22), .12)
    ceil = mat('ceil', (222, 200, 160), .8); batt = mat('batt', (204, 178, 134), .7); steel = mat('steel', (208, 210, 214), .20, 1); steelD = mat('steelD', (150, 152, 158), .32, 1)
    iron = mat('iron', (30, 28, 30), .5, .6); wood = mat('wood', tex='r_wood', rough=.6); cloth = mat('curtain', tex='r_curtain', rough=.9); red = mat('redcloth', (196, 24, 34), .85)
    white = mat('white', (240, 238, 232), .4); counter = mat('counter', (92, 60, 48), .4)
    carpet = mat('carpet', tex='r_carpet', bump='r_carpet_h', bs=.75, rough=.95)
    W, YB = 3.3, 1.30
    # floor
    add('floor', [(-W, -4.2, 0), (W, -4.2, 0), (W, YB, 0), (-W, YB, 0)], [(0, 1, 2, 3)], carpet, [(-W * .8, -4.2 * .8), (W * .8, -4.2 * .8), (W * .8, YB * .8), (-W * .8, YB * .8)])
    # walls
    cube('wall', (-W, YB, 0), (W, YB + .1, 2.3), ceil, 0)
    # draped cloth either side of the door
    for x0, x1, m in ((-W, -.40, cloth), (.40, W, cloth)):
        n = 260; V, uv = [], []
        xs = np.linspace(x0, x1, n)
        for z in (.60, 1.66):
            for x in xs: V.append((x, YB - .030 + .018 * math.sin(x * 46) + .008 * math.sin(x * 23 + 1), z))
        Fc = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
        for i in range(n - 1): uv.append([(xs[i] * 1.5, .6 * 1.5), (xs[i + 1] * 1.5, .6 * 1.5), (xs[i + 1] * 1.5, 1.66 * 1.5), (xs[i] * 1.5, 1.66 * 1.5)])
        add('curtain', V, Fc, m, np.array(uv), smooth=True)
    # plain red cloth panels behind the shelf and the filter
    for a, b in ((-.78, -.56), (.62, 1.42)):
        xs = np.linspace(a, b, 60); V = [(x, YB - .055 + .010 * math.sin(x * 60), z) for z in (.62, 1.64) for x in xs]
        add('red', V, [(i, i + 1, 61 + i, 60 + i) for i in range(59)], red, [(0, 0)] * (59 * 4), smooth=True)
    # sloping ceiling with battens and the recess over the door
    zc, yc, zt, yt = 1.70, YB + .02, 2.95, -1.6
    sl = lambda x0, x1, off, m, n, th=.03: add(n, [(x0, yc, zc + off), (x1, yc, zc + off), (x1, yt, zt + off), (x0, yt, zt + off), (x0, yc, zc + off + th), (x1, yc, zc + off + th), (x1, yt, zt + off + th), (x0, yt, zt + off + th)],
                                               [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m, [(0, 0)] * 24)
    sl(-W, -.46, 0, ceil, 'ceilL'); sl(.46, W, 0, ceil, 'ceilR'); sl(-.50, .50, .34, ceil, 'ceilM')
    for x in (-W + .3, -2.1, -1.28, -.47, .45, 1.26, 2.08, W - .3): sl(x, x + .035, -.018, batt, 'batt', .02)
    for s in (-1, 1): add('cheek', [(s * .46, yc, zc), (s * .46, yt, zt), (s * .46, yt, zt + .36), (s * .46, yc, zc + .36)], [(0, 1, 2, 3)], batt, [(0, 0)] * 4)
    cube('lintel', (-.46, YB - .04, 1.62), (.46, YB + .02, 2.06), ceil, .004)
    # green door
    cube('frame', (-.44, YB - .07, 0), (.44, YB + .02, 1.66), greenD, .008)
    for s in (-1, 1):
        a, b = sorted((s * .008, s * .40))
        cube('leaf', (a, YB - .100, .02), (b, YB - .06, 1.61), green, .006)
        for z0, z1 in ((.10, .62), (.70, 1.02), (1.10, 1.53)):
            cube('panel', (a + .055, YB - .112, z0), (b - .055, YB - .09, z1), green, .010)
            cube('panelin', (a + .085, YB - .117, z0 + .03), (b - .085, YB - .09, z1 - .03), greenD, .008)
        for z in (.35, 1.30): cube('hinge', (s * .395 - .012, YB - .118, z), (s * .395 + .012, YB - .09, z + .10), iron, .004)
    cube('bolt', (-.09, YB - .128, 1.045), (.10, YB - .112, 1.070), iron, .004); lathe('knob', [(0, 0), (.018, 0), (.02, .012), (.012, .028), (0, .03)], mat('brass', (206, 160, 70), .25, 1), (.05, YB - .11, .92), 20, Matrix.Rotation(math.pi / 2, 4, 'X'))
    # base cabinets, both sides
    FY = .86; CH = .66
    for sx in (-1, 1):
        x0, x1 = (-W, -.46) if sx < 0 else (.46, W)
        cube('carcass', (x0, FY + .012, .03), (x1, YB, CH - .02), cabD, .004)
        cube('top', (x0 - (0 if sx < 0 else .02), FY - .035, CH - .02), (x1 + (.02 if sx < 0 else 0), YB, CH + .012), counter, .006)
        scallop('trimc', x0, x1 + (.02 if sx < 0 else 0) - (0), FY - .045, CH - .042, pink)
        cube('kick', (x0, FY + .02, 0), (x1, FY + .05, .04), cabD, 0)
        dw = .43; k = int((x1 - x0) // dw)
        for i in range(k):
            a = (x1 - .03 - (i + 1) * dw) if sx < 0 else (x0 + .03 + i * dw); b = a + dw - .012
            cube('door', (a, FY - .012, .05), (b, FY + .012, CH - .065), cab, .005)
            for ix in (0, 1):
                for iz in (0, 1):
                    pw, ph = .118, .205; cx = (a + b) / 2 + (ix - .5) * (pw + .036); z0 = .085 + iz * (ph + .036)
                    cube('pane', (cx - pw / 2, FY - .0135, z0), (cx + pw / 2, FY + .0, z0 + ph), pane, .001)
                    for (p, q, r_, s_) in ((cx - pw / 2 - .008, cx - pw / 2, z0 - .008, z0 + ph + .008), (cx + pw / 2, cx + pw / 2 + .008, z0 - .008, z0 + ph + .008), (cx - pw / 2, cx + pw / 2, z0 - .008, z0), (cx - pw / 2, cx + pw / 2, z0 + ph, z0 + ph + .008)):
                        cube('bead', (p, FY - .019, r_), (q, FY - .008, s_), cabD, .002)
            hx = b - .020 if i % 2 == (0 if sx > 0 else 1) else a + .020
            tube('handle', [(hx, FY - .012, .40), (hx, FY - .034, .405), (hx, FY - .036, .44), (hx, FY - .034, .475), (hx, FY - .012, .48)], .0055, steel)
        # top shelf with trim
        zz = 1.42
        cube('shelf', (x0, YB - .30, zz), (x1, YB, zz + .022), pink, .005); scallop('trims', x0, x1, YB - .312, zz - .030, pink)
    top = CH + .012
    # ---- left counter: board, filter, pots, stove, ladle
    cube('board', (-1.72, YB - .085, .74), (-.98, YB - .062, 1.32), wood, .004, .55)
    cube('stand', (-.94, .96, top), (-.52, 1.22, top + .022), wood, .004, 2); [cube('leg', (x, .97, top + .0), (x + .04, 1.21, top + .085), wood, .004, 2) for x in (-.92, -.58)]
    cube('stand2', (-.94, .96, top + .085), (-.52, 1.22, top + .108), wood, .004, 2)
    z = top + .108
    f = [(0, 0), (.128, 0), (.134, .008), (.134, .245), (.140, .250), (.140, .262), (.134, .267), (.134, .500), (.141, .506), (.141, .520), (.10, .534), (0, .538)]
    lathe('filter', f, steel, (-.73, 1.09, z), 56)
    blue = mat('label', (60, 150, 214), .4); lab = lambda x, z0, w, h, m: add('label', [(x + (i / 8 - .5) * w, 1.09 - math.sqrt(.1352 ** 2 - (x + (i / 8 - .5) * w + .73) ** 2) - .0008, zz) for zz in (z0, z0 + h) for i in range(9)], [(i, i + 1, i + 10, i + 9) for i in range(8)], m, [(0, 0)] * 32, smooth=True)
    lab(-.73, z + .43, .11, .035, blue); lab(-.73, z + .345, .06, .05, blue); lab(-.70, z + .09, .05, .062, blue); lab(-.73, z + .4385, .085, .012, white)
    tube('tap', [(-.70, .965, z + .045), (-.70, .925, z + .045), (-.70, .918, z + .02)], .009, steel); tube('tapv', [(-.72, .935, z + .060), (-.68, .935, z + .060)], .006, steel)
    pot = [(0, 0), (.07, 0), (.135, .03), (.158, .085), (.150, .135), (.110, .168), (.088, .180), (.088, .200), (.108, .214), (.110, .222), (.04, .232), (.03, .245), (0, .248)]
    lathe('matka', pot, steel, (-1.12, 1.03, top), 56)
    lathe('can', [(0, 0), (.058, 0), (.06, .01), (.06, .05), (.057, .055), (.06, .06), (.06, .10), (.057, .105), (.06, .11), (.06, .15), (.045, .165), (0, .168)], steelD, (-1.40, .98, top))
    lathe('jug', [(0, 0), (.040, 0), (.048, .11), (.050, .112), (.044, .11), (.037, .01), (0, .01)], steel, (-.60, .93, top)); tube('jugh', [(-.555, .93, top + .095), (-.525, .93, top + .085), (-.528, .93, top + .045), (-.556, .93, top + .03)], .005, steel)
    lathe('bottle', [(0, 0), (.036, 0), (.040, .01), (.034, .05), (.040, .10), (.034, .125), (.030, .13)], white, (-1.255, .94, top)); lathe('cap', [(.031, 0), (.033, .002), (.033, .032), (.028, .038), (0, .039)], mat('orange', (236, 74, 34), .4), (-1.255, .94, top + .127))
    cube('stove', (-2.18, .93, top + .02), (-1.56, 1.24, top + .085), steelD, .008); cube('stovetop', (-2.18, .925, top + .085), (-1.56, 1.245, top + .098), mat('glass', (20, 20, 24), .08), .004)
    for x in (-2.02, -1.72):
        lathe('burner', [(0, 0), (.05, 0), (.052, .014), (.03, .02), (0, .02)], iron, (x, 1.09, top + .098)); lathe('kn', [(0, 0), (.02, 0), (.018, .022), (0, .024)], iron, (x, .93, top + .053), 20, Matrix.Rotation(math.pi / 2, 4, 'X'))
        for a in range(4): tube('grate', [(x + .03 * math.cos(a * math.pi / 2), 1.09 + .03 * math.sin(a * math.pi / 2), top + .130), (x + .085 * math.cos(a * math.pi / 2), 1.09 + .085 * math.sin(a * math.pi / 2), top + .130), (x + .085 * math.cos(a * math.pi / 2), 1.09 + .085 * math.sin(a * math.pi / 2), top + .098)], .005, iron)
    lathe('tawa', [(0, 0), (.10, 0), (.118, .012), (.116, .014), (.098, .004), (0, .004)], iron, (-1.72, 1.09, top + .136)); tube('tawah', [(-1.61, 1.06, top + .146), (-1.48, 1.0, top + .152)], .007, iron)
    lathe('kettle', [(0, 0), (.08, 0), (.095, .03), (.085, .09), (.05, .115), (.02, .12), (.018, .135), (0, .14)], steel, (-2.02, 1.09, top + .136))
    tube('ladle', [(-.965, YB - .10, 1.36), (-.965, YB - .11, 1.12)], .005, steel); lathe('ladlec', [(0, -.035), (.025, -.028), (.042, 0), (.040, 0), (.024, -.024), (0, -.031)], steel, (-.965, YB - .125, 1.10))
    # ---- right counter: the plate rack
    rx0, rx1, ry0, ry1 = .60, 1.48, .98, 1.22; r = .011
    zs = [top + .05, top + .290, top + .420, top + .550]
    for x in (rx0, rx1):
        for y in (ry0, ry1): cube('post', (x - r, y - r, top), (x + r, y + r, 1.46 - .03), steel, .003)
    for i, zz in enumerate(zs):
        xe = 1.02 if i == 1 else rx1; cube('rail', (rx0, ry0 - r, zz), (xe, ry0 + r, zz + .016), steel, .003); cube('sh', (rx0, ry0, zz - .004), (xe, ry1, zz + .002), steelD, .001)
    cube('mid', (1.02 - r, ry0 - r, zs[0]), (1.02 + r, ry1, zs[2]), steel, .003); cube('rtop', (rx0, ry0 - r, 1.40), (rx1, ry1, 1.425), steel, .004)
    for a, b, n in ((rx0, 1.02, 7), (1.02, rx1, 9)):
        for i in range(1, n): tube('bar', [(a + (b - a) * i / n, ry0, zs[0] + .01), (a + (b - a) * i / n, ry0, zs[1] if b < 1.1 else zs[1] + .02)], .0042, steel)
    plate = lambda R_: [(0, 0), (R_ * .8, 0), (R_, .020), (R_ * .985, .024), (R_ * .79, .006), (0, .006)]
    for i in range(6): lathe('plate', plate(.085), steel, (.655 + i * .058, 1.09, zs[0] + .092), 40, Matrix.Rotation(math.radians(78), 4, 'Y') @ Matrix.Rotation(math.radians(6 * (i % 3) - 6), 4, 'X'))
    for i in range(7): lathe('plateb', plate(.125 - .006 * (i % 3)), steel, (1.065 + i * .055, 1.09, zs[0] + .130), 48, Matrix.Rotation(math.radians(76), 4, 'Y'))
    bowl = [(0, 0), (.025, 0), (.050, .030), (.054, .055), (.051, .055), (.046, .030), (.022, .006), (0, .005)]
    for i, c in enumerate(((246, 206, 36), (140, 214, 40), (92, 176, 222), (232, 62, 44))): lathe('bowl', bowl, mat(f'bowl{i}', c, .3), (.66 + i * .098, 1.06, zs[1] + .078), 32, Matrix.Rotation(math.pi, 4, 'X'))
    cup = [(0, 0), (.030, 0), (.036, .075), (.038, .078), (.033, .076), (.027, .006), (0, .006)]
    for i in range(5): lathe('scup', cup, steel, (1.07 + i * .085, 1.05, zs[2] + .004), 28); tube('sch', [(1.07 + i * .085 + .034, 1.05, zs[2] + .066), (1.07 + i * .085 + .056, 1.05, zs[2] + .058), (1.07 + i * .085 + .054, 1.05, zs[2] + .03), (1.07 + i * .085 + .032, 1.05, zs[2] + .02)], .0035, steel)
    gl = [(0, 0), (.026, 0), (.034, .115), (.031, .115), (.024, .006), (0, .006)]
    for i in range(5): lathe('glass', gl, steel if i % 2 else steelD, (.645 + i * .076, 1.07, zs[3] + .004), 28)
    for i in range(5):
        m = mat('mugy', (246, 214, 120), .35) if i < 2 else white; x = 1.07 + i * .083
        lathe('mug', [(0, 0), (.028, 0), (.034, .012), (.030, .045), (.034, .068), (.030, .068), (.026, .045), (0, .01)], m, (x, 1.05, zs[3] + .004), 28)
        tube('mugh', [(x + .030, 1.05, zs[3] + .058), (x + .050, 1.05, zs[3] + .052), (x + .048, 1.05, zs[3] + .028), (x + .029, 1.05, zs[3] + .020)], .0045, m)
        if i >= 2: lathe('mugr', [(.0318, 0), (.0335, .006), (.0318, .012)], mat('rose', (222, 90, 96), .4), (x, 1.05, zs[3] + .045), 28)
    # counter clutter
    lathe('ybowl', bowl, mat('ybowl', (250, 206, 70), .3), (1.12, .90, top), 32); lathe('sg', gl, steel, (1.30, .92, top)); lathe('sg2', [(0, 0), (.036, 0), (.043, .15), (.040, .15), (.033, .008), (0, .008)], steel, (1.42, .93, top))
    for i in range(26): tube('broom', [(.68 + rs.uniform(-.004, .004), .885 + rs.uniform(-.008, .008), top + .014), (.98, .885 + (i - 13) * .0028, top + .008 + .018 * rs.uniform())], .0024, mat('straw', (196, 150, 84), .8))
    tube('broomh', [(.52, .885, top + .014), (.70, .885, top + .014)], .013, mat('straw2', (150, 104, 56), .7))
    lathe('bucket', [(0, 0), (.13, 0), (.150, .30), (.158, .302), (.158, .325), (0, .33)], white, (1.80, 1.05, top), 44)
    lathe('blabel', [(.1425, .0), (.1500, .15)], mat('bl', (222, 206, 160), .5), (1.80, 1.05, top + .07), 44); lathe('blid', [(.159, 0), (.162, .004), (.162, .022), (.15, .027), (0, .028)], mat('blueL', (52, 92, 190), .4), (1.80, 1.05, top + .318), 44)
    cube('basket', (1.68, .95, top + .35), (2.02, 1.18, top + .47), mat('grey', (140, 150, 170), .5), .012)
    # top shelf: baskets, jars, grater, flask
    st = 1.442; x = .86
    for i, c in enumerate(((250, 214, 60), (150, 214, 70), (222, 60, 90), (90, 170, 226))):
        z0 = st + i * .066
        cube('tub', (x - .085, 1.06, z0), (x + .085, 1.22, z0 + .052), white, .010); cube('lid', (x - .092, 1.053, z0 + .050), (x + .092, 1.227, z0 + .066), mat(f'lid{i}', c, .35), .006)
    jar = lambda x, y, r, h, c, cl: (lathe('jar', [(0, 0), (r, 0), (r * 1.04, .008), (r * 1.04, h * .8), (r * .84, h * .88), (r * .84, h)], mat('j' + str(c), c, .25), (x, y, st), 32), lathe('jl', [(r * .9, 0), (r * .93, .003), (r * .93, h * .2), (r * .85, h * .23), (0, h * .23)], mat('jl' + str(cl), cl, .35), (x, y, st + h * .92), 32))
    jar(.60, 1.13, .032, .080, (120, 58, 30), (232, 74, 34)); jar(.68, 1.10, .028, .070, (60, 34, 30), (30, 30, 34)); jar(1.03, 1.10, .028, .085, (214, 178, 90), (226, 200, 40))
    jar(1.11, 1.14, .038, .175, (240, 232, 220), (244, 120, 40)); jar(1.13, 1.05, .034, .110, (246, 246, 240), (214, 40, 50)); jar(1.23, 1.10, .036, .090, (178, 120, 80), (226, 54, 40)); jar(1.33, 1.12, .032, .125, (110, 78, 50), (34, 32, 36))
    cube('grater', (1.405, 1.08, st), (1.515, 1.15, st + .19), white, .008); [tube('slot', [(1.43, 1.078, st + .06 + i * .05), (1.49, 1.078, st + .085 + i * .05)], .005, iron) for i in range(2)]
    lathe('flask', [(0, 0), (.070, 0), (.074, .01), (.082, .20), (.086, .203), (.086, .222), (.02, .228), (0, .228)], mat('blk', (22, 22, 26), .25), (1.66, 1.12, st), 44); lathe('flr', [(.0835, 0), (.087, .002), (.087, .02), (.084, .022)], steel, (1.66, 1.12, st + .195), 44)
    for i, (x, c) in enumerate(((-.62, (226, 82, 60)), (-.76, (74, 160, 200)), (-.92, (240, 200, 70)), (-1.10, (240, 238, 230)), (-1.30, (100, 60, 40)), (-1.46, (220, 100, 130)), (-1.70, (70, 150, 110)), (-1.90, (236, 150, 60)))): jar(x, 1.13, .046 + .010 * (i % 3), .12 + .045 * ((i * 5) % 3), c, ((236, 80, 40), (40, 40, 46), (60, 100, 190))[i % 3])
    # ---- floor: plaid rug, paisley pouf
    n = 40; V = [(-2.10 + 1.38 * i / n + .02 * math.sin(j * .7), .22 + .46 * j / 10 + .012 * math.sin(i * .5), .012 + .004 * math.sin(i * .9 + j)) for j in range(11) for i in range(n + 1)]
    Fc = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(10) for i in range(n)]
    uv = [[(V[k][0] * 2.2, V[k][1] * 2.2) for k in f] for f in Fc]
    o = add('rug', V, Fc, mat('plaid', tex='r_plaid', rough=.95), np.array(uv), smooth=True); so = o.modifiers.new('s', 'SOLIDIFY'); so.thickness = .012; so.offset = -1
    a = np.linspace(-.42 * math.pi, .5 * math.pi, 26)
    prof = [(0, .0)] + [(.335 * math.cos(t) ** .72, .165 + .185 * math.sin(t)) for t in a[:-1]] + [(.0, .345)]
    lathe('pouf', prof, mat('cushion', tex='r_cushion', rough=.85), (1.30, .02, 0), 64, Matrix.Rotation(math.radians(6), 4, 'Y'), 1)
    # true scale: the door is 6 ft and he is 4.2 ft, so he stands 70 % as tall as the door
    k = (1.285 / 4.2 * 6.0) / 1.61
    for o in bpy.data.objects: o.matrix_world = Matrix.Scale(k, 4) @ o.matrix_world
    bpy.context.view_layer.update()


def light(sc):
    w = bpy.data.worlds.new('rw'); sc.world = w; b = w.node_tree.nodes['Background']; b.inputs[0].default_value = (.75, .85, 1, 1); b.inputs[1].default_value = .35
    def area(loc, tgt, sx, sy, e, c):
        l = bpy.data.lights.new('ra', 'AREA'); l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.energy = e; l.color = c
        o = bpy.data.objects.new('ra', l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
    area((-2.0, -2.8, 2.6), (0, .4, .6), 1.6, 1.4, 110, (1, .93, .84))         # warm key
    area((3.0, -.6, 1.5), (0, .6, .6), 1.0, 1.4, 62, (.80, .90, 1))            # window side
    area((0, -3.6, 2.4), (0, .9, .8), 3.0, 1.0, 45, (1, .97, .92))


def camera(sc, W, H, az=0, z=.70, d=4.7, lens=62, tx=0, tz=.68):
    cam = bpy.data.cameras.new('rc'); co = bpy.data.objects.new('rc', cam); sc.collection.objects.link(co); sc.camera = co
    t = Vector((tx, 0, tz)); co.location = t + Vector((math.sin(az) * d, -math.cos(az) * d, z - tz)); co.rotation_euler = (t - co.location).to_track_quat('-Z', 'Y').to_euler()
    cam.lens = lens; cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 30; sc.render.resolution_x = W; sc.render.resolution_y = H
    return co


def settings(sc, spp):
    r = sc.render; r.engine = 'CYCLES'; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'; sc.cycles.max_bounces = 6; sc.cycles.caustics_reflective = False
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .42


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build()
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/room.blend')
    sc = bpy.context.scene
    print('faces', sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH'), 'objects', len(bpy.data.objects))
    if '--plate' in sys.argv:                       # the empty set, seen from the page's camera
        k = float(sys.argv[sys.argv.index('--plate') + 1]); light(sc); settings(sc, int(sys.argv[sys.argv.index('--plate') + 2]))
        PW, PH = int(3584 * k), int(2464 * k)
        cam = bpy.data.cameras.new('pc'); co = bpy.data.objects.new('pc', cam); sc.collection.objects.link(co); sc.camera = co
        co.location = PLATE['pos']; co.rotation_euler = (math.pi / 2, 0, 0)
        cam.sensor_fit = 'HORIZONTAL'; cam.sensor_width = 36; cam.lens = 18 / PLATE['tan_x']; cam.shift_y = PLATE['shift']
        sc.render.resolution_x, sc.render.resolution_y = PW, PH; sc.render.image_settings.file_format = 'PNG'
        sc.render.filepath = f'{OUT}/plate.png'; bpy.ops.render.render(write_still=True)
    if '--look' in sys.argv:
        with bpy.data.libraries.load(f'{OUT}/character.blend') as (a, b): b.objects = a.objects
        for o in b.objects:
            if o: sc.collection.objects.link(o)
        import rig, moves
        arm = bpy.data.objects['Rig']; fm = [o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys]
        rig.apply(arm, moves.wave(1.05), meshes=fm)
        light(sc); settings(sc, 20); camera(sc, 1120, 640)
        sc.render.filepath = f'{OUT}/a.png'; bpy.ops.render.render(write_still=True)
