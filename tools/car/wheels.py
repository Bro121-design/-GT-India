"""Centre-lock forged wheels, Cup tyres, drilled discs, calipers. Local origin = hub centre, +x = outboard (right side)."""
import numpy as np
import surface as S
from meshlib import *


def tyre(R, w, rb, lod):
    h = w / 2; n = 28 if lod else 120
    side = [(-h * .86, rb - .004), (-h * .93, rb + .008), (-h * .992, rb + (R - rb) * .40), (-h * .998, rb + (R - rb) * .55), (-h * .965, R - .024), (-h * .90, R - .0075)]
    tread = [(-.80, 0), (-.56, 0), (-.555, 7), (-.505, 7), (-.50, 0), (-.10, 0), (-.095, 7), (-.035, 7), (-.03, 0), (.42, 0), (.425, 7), (.485, 7), (.49, 0), (.80, 0)]
    if lod: tread = [(-.80, 0), (.80, 0)]; side = [side[0], side[2], side[4], side[5]]
    pr = side + [(h * a, R - .0025 * a * a - d * .001) for a, d in tread] + [(-x, r) for x, r in side[::-1]]
    pr = np.array(pr); m = len(pr); a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rr = np.repeat(pr[:, 1:], n, 1); sh = np.ones_like(rr)
    if not lod:
        sh[(pr[:, 1] < R - .006) & (np.abs(pr[:, 0]) < h * .8)] = .35
        for i in range(m):   # shoulder and centre slots
            u = pr[i, 0] / h
            if .52 < abs(u) < .97 and pr[i, 1] > R - .012: k = np.arange(n) % 4 == (0 if u > 0 else 2)
            elif -.03 <= u <= .43 and pr[i, 1] > R - .006: k = np.arange(n) % 6 == 1
            else: continue
            rr[i, k] -= .0045; sh[i, k] = .4
    G = np.stack([np.repeat(pr[:, :1], n, 1), rr * np.cos(a), rr * np.sin(a)], -1)
    M = loft(G, True, angle=None); M.A = sh.reshape(-1)
    fn = np.cross(M.V[M.T[:, 1]] - M.V[M.T[:, 0]], M.V[M.T[:, 2]] - M.V[M.T[:, 0]]); c = M.V[M.T].mean(1); c[:, 0] = 0
    if (fn * c).sum() < 0: M = Mesh(M.V, M.T[:, ::-1], None, M.A)
    return M.smooth(32)


def spoke(r0, r1, a0, a1, x0, x1, dish, w0, w1, d0, d1, n):
    t = np.linspace(0, 1, n); r = r0 + (r1 - r0) * t; a = a0 + (a1 - a0) * t ** .8
    x = x0 + (x1 - x0) * t ** 1.5 - dish * np.sin(np.pi * t ** .9)
    P = np.column_stack([x, r * np.cos(a), r * np.sin(a)])
    w = w0 + (w1 - w0) * t; d = d0 + (d1 - d0) * t
    tg = np.gradient(P, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True); ex = np.array([1., 0, 0])
    s = np.cross(tg, ex); s /= np.linalg.norm(s, axis=1, keepdims=True); u = np.cross(s, tg)
    sec = np.array([(-.5, -1), (-.42, -.18), (-.26, 0), (-.10, -.05), (.10, -.05), (.26, 0), (.42, -.18), (.5, -1)])
    G = P[:, None] + s[:, None] * (sec[None, :, :1] * w[:, None, None]) + u[:, None] * (sec[None, :, 1:] * d[:, None, None])
    return orient_out(loft(G, True, (True, True), 38))


def wheel(R, w, rb, rear, lod):
    out = {}
    xo = w / 2 - .012; n = 28 if lod else 96
    out['rubber'] = tyre(R, w, rb + .010, lod)
    lipr = rb + .012
    pr = [(xo - .012, lipr - .002), (xo - .002, lipr), (xo + .003, lipr - .003), (xo + .002, lipr - .008), (xo - .012, lipr - .013), (xo - .030, lipr - .020), (xo - .075, lipr - .030), (-xo * .6, lipr - .034), (-xo, lipr - .018), (-xo - .002, lipr)]
    if lod: pr = [pr[1], pr[3], pr[5], pr[8]]
    b = revolve(pr, n, 'x', 40)
    # rim barrel is seen from the inside of the dish: normals face the axis
    i = b.V[b.T].mean(1); f = np.cross(b.V[b.T[:, 1]] - b.V[b.T[:, 0]], b.V[b.T[:, 2]] - b.V[b.T[:, 0]]); i[:, 0] = 0
    if (f * i).sum() > 0: b = b.flip()
    rim = [b]
    hx = xo - (.062 if rear else .034); N = 7; r1 = lipr - .012
    for k in range(N):
        c = 2 * np.pi * k / N + np.pi / 2
        for s in (1, -1):
            rim.append(spoke(.050, r1, c + s * .125, c + s * .262, hx, xo - .010, .012 if rear else .010, .036, .022, .042, .026, 4 if lod else 11))
    hub = revolve([(hx - .06, .088), (hx - .02, .086), (hx - .004, .074), (hx + .001, .064), (hx + .001, .001)], 14 if lod else 48, 'x', 35); rim.append(hub if hub.N[:, 0].sum() > 0 else hub.flip())
    out['rim'] = join(rim)
    if not lod:
        a = np.arange(48) * 2 * np.pi / 48; rr = np.where(np.arange(48) % 8 < 5, .043, .036)
        nut = np.column_stack([rr * np.cos(a), rr * np.sin(a)])
        g = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)
        out['rim'] = join([out['rim'], orient_out(prism(circ(.0475, 40), .006, .002, 2).xf(g, (hx, 0, 0)))])
        out['black_plastic'] = join([orient_out(prism(nut, .026, .003, 2).xf(g, (hx + .004, 0, 0))), orient_out(prism(circ(.024, 28), .006, .002, 2).xf(g, (hx + .027, 0, 0)))])
    # brake disc
    rd, x0 = (.190 if rear else .204), xo - (.135 if rear else .105)
    nd = 20 if lod else 72
    d = revolve([(x0 - .017, .110), (x0 - .017, rd - .001), (x0 - .016, rd), (x0 - .006, rd), (x0 - .006, rd - .006), (x0 + .006, rd - .006), (x0 + .006, rd), (x0 + .016, rd), (x0 + .017, rd - .001), (x0 + .017, .110)] if not lod else [(x0 + .017, rd), (x0 + .017, .11)], nd, 'x', 30)
    if lod: d = d if d.N[:, 0].sum() > 0 else d.flip()
    else:
        d = d if (d.N * (d.V - [x0, 0, 0])).sum() > 0 else d.flip()
        r_ = np.hypot(d.V[:, 1], d.V[:, 2]); d.A = np.where((np.abs(d.V[:, 0] - x0) < .0065) & (r_ < rd - .003), .15, 1.)
    out['disc'] = d
    if not lod:
        hol = []
        for k in range(26):
            for j in range(4):
                q = 2 * np.pi * (k + j * .27) / 26; r = .124 + j * (rd - .140) / 3.4
                c = np.array([x0 + .0174, r * np.cos(q), r * np.sin(q)]); a = np.arange(6) * np.pi / 3
                V = np.column_stack([np.full(6, c[0]), c[1] + .0042 * np.cos(a), c[2] + .0042 * np.sin(a)]); hol.append(Mesh(V, [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)], np.tile([1., 0, 0], (6, 1))))
        bell = revolve([(x0 + .017, .111), (x0 + .030, .108), (x0 + .036, .098), (hx - .03, .090)], 48, 'x', 35); r = bell.V * [0, 1, 1]
        bell = bell if (bell.N * r).sum() > 0 else bell.flip()
        out['black_plastic'] = join([out['black_plastic'], bell.shade(.8), join(hol).shade(.15)])
    # caliper (car frame: y forward)
    c0, half = (np.radians(12), np.radians(26)) if rear else (np.radians(168), np.radians(33))
    q = np.linspace(-1, 1, 5 if lod else 17); hh = rd + .020
    G = []
    for t in q:
        e = 1 - .18 * abs(t) ** 6; a = c0 + half * t; ax = .062 * e; ri = rd - .078 + .012 * abs(t) ** 4; ro = hh * (1 - .012 * abs(t) ** 4)
        sec = rpoly([(x0 - ax, ri), (x0 + ax, ri), (x0 + ax, ro - .010), (x0 + ax * .72, ro), (x0 - ax * .72, ro), (x0 - ax, ro - .010)], .006, 2)
        G.append(np.column_stack([sec[:, 0], sec[:, 1] * np.cos(a), sec[:, 1] * np.sin(a)]))
    out['_cal'] = orient_out(loft(np.array(G), True, (True, True), 35))
    return out


def add(P, B, lod=False):
    for tag, x, y, R, w, rb, rear in (('F', S.XF, S.YF, S.RF, S.WF, .254, False), ('R', S.XR, S.YR, S.RR, S.WRr, .2667, True)):
        W = wheel(R, w, rb, rear, lod); cal = W.pop('_cal')
        for s, sx in (('R', 1), ('L', -1)):
            node = f'wheel_{tag}{s}'; o = (sx * x, y, R); P.origin[node] = o; P.origin[f'caliper_{tag}{s}'] = o
            for k, m in W.items(): P.add(node, k, (m if sx > 0 else m.mirror()).xf(t=o))
            P.add(f'caliper_{tag}{s}', 'caliper', (cal if sx > 0 else cal.mirror()).xf(t=o))
