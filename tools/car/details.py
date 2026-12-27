"""Mirrors, wipers, handles, plate, lettering."""
import numpy as np
import surface as S
from body import wbase
from aero import top, side, face, plate_yz, XZ
from meshlib import *
FONT = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'


def text(s, size, shear=0., res=2):
    import bpy
    c = bpy.data.curves.new('t', 'FONT'); c.body = s; c.size = size; c.resolution_u = res; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.shear = shear
    try: c.font = bpy.data.fonts.load(FONT, check_existing=True)
    except Exception: pass
    o = bpy.data.objects.new('t', c); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles()
    V = np.array([v.co[:] for v in me.vertices])[:, :2]; T = np.array([t.vertices[:] for t in me.loop_triangles])
    a = cross2(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); T = np.where((a < 0)[:, None], T[:, ::-1], T)
    bpy.data.objects.remove(o); return V, T


def wrap(V, T, fn, step=.03):
    """fn(u,v) -> 3D points; letters are first sliced so they follow the surface"""
    s = Surf(np.column_stack([V, np.zeros(len(V))]), np.tile([0, 0, 1.], (len(V), 1)), T); s.lock[:] = True
    for ax in (0, 1):
        lo, hi = V[:, ax].min(), V[:, ax].max()
        for c in np.arange(lo + step, hi - .004, step): s.split(lambda p: p[:, ax] - c, 0)
    return Mesh(fn(s.V[:, 0], s.V[:, 1]), s.T).smooth(60)


def add(P, B, lod=False):
    b = 'body'
    # ---- door mirrors: wide, flat-backed shells on two blades
    n, m = (6, 12) if lod else (17, 32); q = np.linspace(0, 1, n); G = []
    a = np.linspace(0, 2 * np.pi, m, endpoint=False); sgp = lambda c, p: np.sign(c) * np.abs(c) ** p
    for t in q:
        x = .806 + .2075 * t; s = (1 - (2 * t - 1) ** 6 * .55) * (1 - .22 * t); e = np.clip(1 - abs(2 * t - 1) ** 9, .02, 1) ** .5
        w, z = sgp(np.cos(a), .62), sgp(np.sin(a), .62)
        y = np.where(w > 0, w * .088, w * .022) * s * e
        G.append(np.column_stack([np.full(m, x), .560 - .045 * t + y, 1.000 + .016 * t + z * .064 * s * e * np.where(w > 0, 1 - .30 * w ** 2, 1)]))
    P.add(b, 'paint', orient_out(loft(np.array(G), True, (True, True), 50)), both=True)
    sec = np.column_stack([.024 * np.cos(np.linspace(0, 2 * np.pi, 10, endpoint=False)), .0055 * np.sin(np.linspace(0, 2 * np.pi, 10, endpoint=False))])
    for pts in ([(.745, .50, .895), (.80, .515, .915), (.865, .540, .945), (.885, .545, .960)], [(.765, .62, .880), (.81, .605, .912), (.850, .590, .948), (.862, .585, .962)]):
        P.add(b, 'black_plastic', sweep(spl(pts, 5 if lod else 9, closed=False), sec, up=(-.4, 0, 1)), both=True)
    if not lod:
        gl = rpoly([(.824, .953), (.992, .974), (.994, 1.056), (.824, 1.046)], .018)
        P.add(b, 'chrome', orient_out(prism(gl, .003).xf(XZ, (0, .5365, 0)).xf(np.array([[1, 0, 0], [-.19, 1, 0], [0, 0, 1.]]), (0, .806 * .19, 0))), both=True)
        # ---- wipers rest along the screen base
        for x0, x1, dy in ((.02, .56, 0), (-.52, .0, 0)):
            x = np.linspace(x0, x1, 14); y = wbase(x) - .045 - .05 * np.linspace(0, 1, 14) ** 2 * (x0 >= 0) ; p = np.column_stack([x, y, top(x, y, .010)])
            P.add(b, 'black_plastic', tube(p, .0055, 6)); x = np.linspace(x0, (x0 + x1) / 2, 6); yy = wbase(x) + np.linspace(.03, -.055, 6); P.add(b, 'black_plastic', tube(np.column_stack([x, yy, top(x, yy, .018)]), .007, 6))
        # ---- door handles
        for sy in (1,):
            h = rpoly([(-.39, .793), (-.215, .788), (-.212, .812), (-.39, .818)], .009, 4)
            Vh = np.column_stack([h, np.zeros(len(h))]); f = lambda y, z, o: np.column_stack([side(y, z, o), y, z])
            out = f(h[:, 0], h[:, 1], .005); inn = f(h[:, 0], h[:, 1], -.004); ctr = h.mean(0); rim = f(*(ctr + (h - ctr) * [.96, .75]).T, .009)
            mm = orient_out(loft(np.stack([inn, out, rim]), True, (True, True), 40)); P.add(b, 'paint', mm, both=True)
            g = f(*(ctr + (h - ctr) * [1.05, 1.35]).T, .0006); t = tri_poly(g); g = Mesh(g, t).smooth(); P.add(b, 'black_plastic', (g if g.N[:, 0].mean() > 0 else g.flip()).shade(.2), both=True)
    # ---- number plate (Indian high-security style, white with black characters)
    ply = -2.3085
    P.add(b, 'decal', orient_out(prism(rpoly([(-.25, .506), (.25, .506), (.25, .616), (-.25, .616)], .008, 3), .004, 0).xf(XZ, (0, ply + .002, 0))))
    if not lod:
        P.add(b, 'black_plastic', orient_out(prism(rpoly([(-.258, .498), (.258, .498), (.258, .624), (-.258, .624)], .010, 4), .012, .002).xf(XZ, (0, ply + .0125, 0))))
        V, T = text('CH01 GT 0992', .072); f = .44 / np.ptp(V[:, 0]); V[:, 0] *= f; V[:, 1] *= 1.05
        P.add(b, 'black_plastic', Mesh(np.column_stack([V[:, 0], np.full(len(V), ply - .0035), V[:, 1] + .561]), T).smooth())
        # ---- lettering
        V, T = text('GT3 RS', .052); V[:, 0] *= 1.25
        P.add(b, 'chrome', wrap(V, T, lambda u, v: np.column_stack([u, face(u, v + .765, True, .0022), v + .765]), .05))
        V, T = text('GT3 RS', .150, .22); V[:, 0] *= 1.18
        r = wrap(V, T, lambda u, v: np.column_stack([side(u + .02, v + .335, .0016), u + .02, v + .335]), .022)
        l = wrap(V, T, lambda u, v: np.column_stack([-side(-u + .02, v + .335, .0016), -u + .02, v + .335]), .022)
        P.add(b, 'decal', r if r.N[:, 0].mean() > 0 else r.flip(), l if l.N[:, 0].mean() < 0 else l.flip())
