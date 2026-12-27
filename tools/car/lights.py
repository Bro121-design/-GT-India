"""Lamp assemblies. Everything is placed in front/rear view and then pushed back from the outer lens, so the
modules step backwards with the leaning wing exactly like the real units."""
import numpy as np
import surface as S
from body import HL, LENS, LBEZ, BAR, DRL, BZ, bar_up, bar_dn, hl_e
from meshlib import *
from aero import face, top, XZ


def head(P, B, lod):
    b = 'body'; X, Z = HL['x'], HL['z']; yl = lambda x, z: face(x, z, False)
    p = B.sub([LENS]); e = hl_e(p.V[:, 0], p.V[:, 2], .008 if not lod else 0.)
    c = np.array([X, float(yl(X, Z)), Z])
    bul = p.N * (.006 * np.clip(1 - e ** 2, 0, 1))[:, None]
    P.add(b, 'lens', Mesh(p.V + bul, p.T, p.N if lod else None).smooth(60) if not lod else p, both=True)
    d = np.column_stack([np.zeros(len(e)), -(.026 + .046 * S.sstep(0, .32, 1 - e)), np.zeros(len(e))])
    fl, w = sink(p, d); P.add(b, 'black_plastic', fl.shade(.45), w.shade(.6), both=True)
    if not lod: P.add(b, 'glass_dark', B.sub([LBEZ]), both=True)
    fwd = lambda m, x, z, dep, yaw=.10: m.xf(rot('z', -yaw) @ XZ @ np.diag([1., 1, -1]) @ np.diag([-1., 1, 1]), (X + x, float(yl(X + x, Z + z)) - dep, Z + z))
    # fwd: local XY is the lamp face, local +z looks forward
    seg = 8 if lod else 44
    for z in (.0415, -.0415):
        dep = .040
        if not lod:
            ring = revolve([(-.012, .0405), (.004, .0405), (.0075, .0385), (.0065, .0360), (-.004, .0325), (-.012, .0318)], seg, 'z', 40)
            P.add(b, 'chrome', fwd(fix(ring), 0, z, dep), both=True)
            t = np.linspace(0, np.pi / 2, 8); dome = revolve([(-.006 + .013 * np.sin(q), max(.0325 * np.cos(q), 1e-4)) for q in t], 36, 'z', 60)
            P.add(b, 'glass_dark', fwd(upz(dome), 0, z, dep), both=True)
            P.add(b, 'black_plastic', fwd(fix(revolve([(-.045, .043), (-.004, .043), (-.004, .040)], 36, 'z', 40)), 0, z, dep).shade(.7), both=True)
        P.add(b, 'headlight', fwd(orient_out(prism(circ(.0185 if not lod else .026, seg if lod else 28), .004 if not lod else .001).xf(t=(0, 0, .0050))), 0, z, dep - (.02 if lod else 0)), both=True)
    for sx in (1, -1):
        for sz in (1, -1):
            x, z = sx * .0615, sz * .0690; dep = .024
            w2, h2 = .0245, .0165
            blk = prism(rpoly([(-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2)], .0055, 2 if lod else 5), .008, 0 if lod else .002, 2)
            P.add(b, 'drl', fwd(orient_out(blk), x, z, dep), both=True)
            if not lod:
                o = [(-w2 - .005, -h2 - .005), (w2 + .005, -h2 - .005), (w2 + .005, h2 + .005), (-w2 - .005, h2 + .005)]
                P.add(b, 'black_plastic', fwd(orient_out(prism(rpoly(o, .008, 5), .050, .002, 1).xf(t=(0, 0, -.046))), x, z, dep), both=True)
                P.add(b, 'chrome', fwd(orient_out(prism(rpoly([(q * 1.07, r * 1.10) for q, r in [(-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2)]], .006, 5), .003)), x, z, dep - .001), both=True)
    if not lod:   # ribbed trim between the modules
        for z in np.arange(-.108, .109, .0085):
            hw = (HL['a'] - .012) * max(0, 1 - (abs(z) / (HL['b'] - .012)) ** 2.2) ** (1 / 2.2)
            g = max(np.sqrt(max(0, .0455 ** 2 - (z - zc) ** 2)) for zc in (.0415, -.0415))     # stay clear of the projectors
            for xa, xb in ([(-hw, hw)] if g == 0 else [(-hw, -g), (g, hw)]):
                if xb - xa < .012: continue
                x = np.linspace(xa, xb, 8); q = np.column_stack([X + x, yl(X + x, np.full(8, Z + z)) - .047 - .010 * (1 - (x / hw) ** 2), np.full(8, Z + z)])
                P.add(b, 'black_plastic', sweep(q, [(-.006, -.0014), (.004, -.0014), (.006, 0), (.004, .0014), (-.006, .0014)], up=(0, 0, 1)).shade(.75), both=True)
    lo = np.array([X, float(yl(X, Z - .0415)) + .004, Z - .0415]); P.origin['light_head_R'] = tuple(lo); P.origin['light_head_L'] = tuple(lo * [-1, 1, 1])
    # position / indicator strip in the bumper
    P.add(b, 'indicator', B.sub([DRL]) if not lod else ribbon_front(.600, .826, .520, .534), both=True)


def fix(m):   # revolved open shell: outward from its own section centre
    c = m.V.mean(0); r = np.hypot(m.V[:, 0], m.V[:, 1]).mean(); q = m.V.copy(); a = np.arctan2(q[:, 1], q[:, 0]); k = np.column_stack([r * np.cos(a), r * np.sin(a), np.full(len(a), c[2])])
    return m if (m.N * (m.V - k)).sum() > 0 else m.flip()
def upz(m): return m if m.N[:, 2].sum() > 0 else m.flip()


def ribbon_front(x0, x1, z0, z1):
    x = np.linspace(x0, x1, 6); G = np.stack([np.column_stack([x, face(x, np.full(6, z), False, .003), np.full(6, z)]) for z in (z0, z1)]); m = loft(G, False, angle=60)
    return m if m.N[:, 1].mean() > 0 else m.flip()


def barpt(a, z, depth):
    """rear light coordinates: azimuth (deg) and height on the tail, depth behind the outer lens"""
    a, z = np.broadcast_arrays(np.radians(np.asarray(a, float)), np.asarray(z, float)); n = a.size; a, z = a.ravel(), z.ravel()
    D = np.column_stack([np.sin(a), -np.cos(a), np.zeros(n)]); p = S.cast(np.column_stack([np.zeros(n), np.full(n, -1.62), z]), D, .2, 1.4)
    return p - D * np.reshape(np.broadcast_to(depth, (n,)), (-1, 1))


def ribbon(a0, a1, z0, z1, depth, th=.006, n=8, cham=.0012):
    """light bar element that follows the tail: a slim solid between two azimuths and two heights"""
    A = np.linspace(a0, a1, n); z0 = np.broadcast_to(z0, (n,)); z1 = np.broadcast_to(z1, (n,))
    f = [(z0 + cham, depth), (z1 - cham, depth), (z1, depth + cham), (z1, depth + th), (z0, depth + th), (z0, depth + cham)]
    G = np.stack([barpt(A, z, d) for z, d in f], 1); return orient_out(loft(G, True, (True, True), 35))


def tail(P, B, lod):
    b = 'body'; p = B.sub([BAR]); P.add(b, 'lens_red', p, both=True)
    A = np.degrees(np.arctan2(p.V[:, 0], -(p.V[:, 1] + 1.62)))
    dep = .020 + .026 * S.sstep(28, 42, A); D = np.column_stack([np.sin(np.radians(A)), -np.cos(np.radians(A)), 0 * A])
    fl, w = sink(p, -D * dep[:, None], skip=lambda Q: np.abs(Q[:, 0]) < 1e-6); P.add(b, 'black_plastic', fl.shade(.5), w.shade(.5), both=True)
    s = 1 if lod else 5
    # one continuous thin line, centre to haunch, then four stacked segments that start further out and sit deeper row by row
    P.add(b, 'taillight', ribbon(0, 60.3, BZ - .0032, BZ + .0042, -.004 if lod else .005, .004, 8 if lod else 56), both=True)
    rows = [(BZ - .0135, 41.5), (BZ - .0255, 43.0), (BZ - .0375, 44.5), (BZ - .0495, 46.0)]
    for i, (z, a0) in enumerate(rows):
        P.add(b, 'taillight', ribbon(a0 + 6.0, 56.2, z - .0036, z + .0036, .009 + .005 * i, .006, 3 if lod else 10), both=True)
        P.add(b, 'brakelight', ribbon(a0 - 4.6, a0 + 5.4, z - .0044, z + .0044, .008 + .005 * i, .007, 3 if lod else 10), both=True)
        P.add(b, 'indicator', ribbon(56.9, 60.2, z - .0040, z + .0040, .009 + .005 * i, .006, 2 if lod else 5), both=True)
        if not lod:   # stepped shelves between the rows give the unit its 3D look when unlit
            P.add(b, 'glass_dark', ribbon(a0 - 5.2, 60.4, z - .0068, z - .0052, .006 + .005 * i, .030 - .004 * i, 14, .0004), both=True)
    P.add(b, 'reverse', ribbon(32.6, 36.2, BZ - .0235, BZ - .0105, .010, .006, 2 if lod else 5), both=True)
    c = barpt(50, BZ - .02, .0)[0]; P.origin['light_tail_R'] = tuple(c); P.origin['light_tail_L'] = tuple(c * [-1, 1, 1])
    # high-level brake light on the trailing edge of the lid grille
    x = np.linspace(-.17, .17, 3 if lod else 13); y = -1.905; z = top(x, np.full(len(x), y))
    def bar3(h, dy, t): return orient_out(loft(np.stack([np.column_stack([x * h, np.full(len(x), y + yy), z + zz]) for yy, zz in t], 1), True, (True, True), 35))
    P.add(b, 'black_plastic', bar3(1.05, 0, [(.030, -.004), (-.004, -.006), (-.008, .0135), (-.004, .0155), (.012, .0145)]))
    P.add(b, 'brakelight', bar3(1.0, 0, [(-.004, .0005), (-.0105, -.0005), (-.0125, .0110), (-.006, .0120)]))
    # reflectors in the bumper corners
    P.add(b, 'lens_red' if not lod else 'brakelight', ribbon(43.5, 51.0, .424, .440, -.003, .006, 2 if lod else 8), both=True)


def add(P, B, lod=False):
    head(P, B, lod); tail(P, B, lod)
