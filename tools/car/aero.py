"""Wing, splitter, skirts, diffuser, exhausts, roof fins, slats, meshes, floor."""
import numpy as np
import surface as S
from body import NO, LV, GR, FI, FS, DIF, wbase
from meshlib import *

YZ = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)     # prism(poly in y,z) extruded along +x
XZ = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)    # prism(poly in x,z) extruded along -y


def plate_yz(poly, x, th, bevel=.003, nb=1, angle=35):
    return orient_out(prism(poly, th, bevel, nb, angle).xf(YZ, (x - th / 2, 0, 0)))


def top(x, y, off=0.):
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float)); sh = x.shape; x, y = np.abs(x.ravel()), y.ravel()
    p = S.cast(np.column_stack([x, y, np.full(len(x), .5)]), np.tile([0, 0, 1.], (len(x), 1)), 0., .95)
    return (p[:, 2] + off).reshape(sh)


def side(y, z, off=0.):
    y, z = np.broadcast_arrays(np.asarray(y, float), np.asarray(z, float)); sh = y.shape; y, z = y.ravel(), z.ravel()
    p = S.cast(np.column_stack([np.zeros(len(y)), y, z]), np.tile([1., 0, 0], (len(y), 1)), .3, 1.2)
    return (p[:, 0] + off).reshape(sh)


def face(x, z, rear=True, off=0.):
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float)); sh = x.shape; x, z = np.abs(x.ravel()), z.ravel()
    s = -1. if rear else 1.
    p = S.cast(np.column_stack([x, np.full(len(x), 1.45 * s), z]), np.tile([0, s, 0], (len(x), 1)), 0., 1.0)
    return (p[:, 1] + s * off).reshape(sh)


def span(poly, c, ax=1):
    P = np.asarray(poly); Q = np.roll(P, -1, 0); a, b = P[:, ax], Q[:, ax]; k = (a > c) != (b > c); t = (c - a[k]) / (b[k] - a[k])
    v = P[k, 1 - ax] + t * (Q[k, 1 - ax] - P[k, 1 - ax]); return (v.min(), v.max()) if len(v) else None


def foil(ch, th, cam, n=15):
    """closed section, leading edge at 0, chord runs to -ch in y; inverted camber (downforce)"""
    t = (1 - np.cos(np.linspace(0, np.pi, n))) / 2
    yt = 5 * th * (.2969 * np.sqrt(t) - .126 * t - .3516 * t ** 2 + .2843 * t ** 3 - .1015 * t ** 4) * ch + .0012
    yc = -cam * ch * 4 * t * (1 - t)
    up = np.column_stack([-t * ch, yc + yt]); lo = np.column_stack([-t * ch, yc - yt])
    return np.vstack([up[::-1], lo[1:]])


def wing_plane(xs, le_y, le_z, ch, inc, th, cam, n):
    S_ = []
    for i, x in enumerate(xs):
        f = foil(ch[i], th, cam, n); a = np.radians(inc[i]); c, s = np.cos(a), np.sin(a)
        S_.append(np.column_stack([np.full(len(f), x), le_y[i] + f[:, 0] * c + f[:, 1] * s, le_z[i] - f[:, 0] * s + f[:, 1] * c]))
    return orient_out(loft(np.array(S_), True, (True, True), 40))


def hexmesh(poly, cell, w, ymap, both=False):
    """flat honeycomb ribbons inside a front-view polygon; ymap(x,z) gives y"""
    lo, hi = poly.min(0), poly.max(0); r = cell / np.sqrt(3); segs = {}
    for j in range(int((hi[1] - lo[1]) / (1.5 * r)) + 3):
        for i in range(int((hi[0] - lo[0]) / cell) + 3):
            c = lo + [i * cell + (j % 2) * cell / 2, j * 1.5 * r]
            a = np.radians(30 + 60 * np.arange(6)); P = c + r * np.column_stack([np.cos(a), np.sin(a)])
            for k in range(6):
                p, q = P[k], P[(k + 1) % 6]; key = tuple(np.round((p + q) * 1e4).astype(int)); segs[key] = (p, q)
    E = np.array(list(segs.values())); E = E[sdf(E.mean(1), poly) < 0]
    d = E[:, 1] - E[:, 0]; d /= np.linalg.norm(d, axis=1, keepdims=True); nrm = np.column_stack([-d[:, 1], d[:, 0]]) * w / 2
    q = np.stack([E[:, 0] - nrm, E[:, 1] - nrm, E[:, 1] + nrm, E[:, 0] + nrm], 1).reshape(-1, 2)
    V = np.column_stack([q[:, 0], ymap(q[:, 0], q[:, 1]), q[:, 1]]); i = np.arange(len(E))[:, None] * 4
    T = np.concatenate([i + [0, 2, 1], i + [0, 3, 2]]); m = Mesh(V, T).smooth(10)
    return m if m.N[:, 1].mean() > 0 else m.flip()


def add(P, B, lod=False):
    b = 'body'
    # ---- rear wing
    n = 7 if lod else 15; xs = np.linspace(-.885, .885, 9 if lod else 41); q = np.abs(xs) / .885
    le_z = 1.220 + .012 * S.sstep(.35, .75, q); inc = 7 - 3.0 * S.sstep(.35, .8, q)
    P.add(b, 'carbon', wing_plane(xs, np.full(len(xs), -1.840), le_z, np.full(len(xs), .325), inc, .105, .055, n))
    P.origin['drs_flap'] = (0, -2.153, 1.276)
    P.add('drs_flap', 'carbon', wing_plane(xs * .988, np.full(len(xs), -2.133), np.full(len(xs), 1.272), np.full(len(xs), .165), np.full(len(xs), 15.), .11, .05, n))
    ep = rpoly([(-1.808, 1.205), (-1.87, 1.270), (-2.08, 1.318), (-2.305, 1.322), (-2.306, 1.115), (-2.24, 1.068), (-2.08, 1.078), (-1.89, 1.160)], [.02, .06, .08, .015, .05, .05, .10, .06], 3 if lod else 7)
    P.add(b, 'carbon', plate_yz(ep, .893, .012, 0 if lod else .003), both=True)
    if not lod: P.add(b, 'decal', plate_yz(rpoly([(-1.90, 1.245), (-2.09, 1.296), (-2.29, 1.300), (-2.29, 1.293), (-2.09, 1.289), (-1.90, 1.238)], .001, 2), .8996, .0012, 0), both=True)
    # swan necks: plates that rise ahead of the wing and grab it from above
    t = spl([(-1.86, .90), (-1.79, 1.00), (-1.725, 1.12), (-1.722, 1.215), (-1.775, 1.277), (-1.865, 1.292), (-1.96, 1.274), (-2.02, 1.254)], 12 if lod else 34, closed=False)
    hw = np.interp(np.linspace(0, 1, len(t)), [0, .3, .55, .8, 1], [.074, .043, .026, .022, .015])
    g = np.gradient(t, axis=0); g /= np.linalg.norm(g, axis=1, keepdims=True); no = np.column_stack([-g[:, 1], g[:, 0]])
    P.add(b, 'carbon', plate_yz(np.vstack([t + no * hw[:, None], (t - no * hw[:, None])[::-1]]), .335, .016, 0 if lod else .004, 2), both=True)
    if not lod:
        P.add(b, 'black_plastic', box(.335, -1.965, 1.277, .034, .11, .020, .005), both=True)   # clamp shoe
        P.add(b, 'chrome', tube([(.335, -2.005, 1.277), (.335, -2.14, 1.294)], .006, 8), both=True)   # DRS ram
        P.add(b, 'black_plastic', tube([(.335, -1.935, 1.286), (.335, -2.03, 1.283)], .011, 10), both=True)
        P.add(b, 'black_plastic', box(.335, -1.83, .930, .05, .20, .02, .006), both=True)
    # ---- splitter
    k = 8 if lod else 22; x = np.linspace(0, .885, k); y = S.NOSE - S.nose_plan(x) + .012
    def spoly(o): return sym_xy(np.vstack([np.column_stack([x, y + o]), [(.898 + o, 1.72), (.895 + o, 1.625), (0, 1.625)]]))
    P.add(b, 'trim', orient_out(prism(spoly(0), .013, 0 if lod else .003, 1).xf(t=(0, 0, .082))))
    if not lod:
        P.add(b, 'carbon', orient_out(prism(spoly(-.030), .010, .002, 1).xf(t=(0, 0, .112))))
        P.add(b, 'carbon', plate_yz(rpoly([(1.65, .10), (1.80, .10), (1.77, .150), (1.67, .170)], .015), .890, .008, .002).xf(rot('z', .10), (.155, .005, 0)), both=True)
    # ---- side skirts
    sk = [(.80, .845), (.895, .80), (.918, .60), (.922, 0), (.930, -.45), (.948, -.66), (.946, -.80), (.80, -.815)]
    P.add(b, 'trim', orient_out(prism(rpoly(sk, .02, 3), .016, 0 if lod else .004, 1).xf(t=(0, 0, .098))), both=True)
    if not lod:
        P.add(b, 'trim', orient_out(prism(rpoly([(.80, .60), (.898, .60), (.898, -.72), (.80, -.76)], .02, 3), .036, .006, 2).xf(t=(0, 0, .112))), both=True)
        P.add(b, 'trim', plate_yz(rpoly([(-.52, .108), (-.800, .108), (-.806, .178), (-.770, .190), (-.66, .140)], .014), .936, .008, .002), both=True)
        # blade standing in the cut-out behind the front wheel
        P.add(b, 'carbon', plate_yz(rpoly([(.80, .112), (.660, .112), (.665, .33), (.695, .50), (.730, .52), (.750, .40)], .02), .902, .010, .003).xf(rot('z', -.05), (0, .045, 0)), both=True)
        P.add(b, 'black_plastic', plate_yz(rpoly([(.785, .20), (.722, .20), (.727, .42), (.750, .52), (.775, .52)], .015), .862, .008, .002), both=True)
        # vane in the rear quarter intake
        P.add(b, 'black_plastic', plate_yz(rpoly([(-.735, .56), (-.752, .56), (-.782, .84), (-.765, .84)], .004, 3), .868, .055, .003), both=True)
    # ---- diffuser: sloping carbon tunnel floor, thin raked strakes, end plates; all inside the bumper outline
    RY = np.array([-1.640, -1.74, -1.86, -1.98, -2.08, -2.17, -2.245]); RZ = np.array([.108, .120, .146, .184, .228, .274, .316])
    ramp = lambda y: np.interp(-np.asarray(y), -RY[::1], RZ)
    xs = np.linspace(-.612, .612, 5 if lod else 19); tp = S.tail_plan(np.abs(xs))
    pr = np.vstack([np.column_stack([RY, RZ]), [(-2.256, .3255), (-2.262, .3315), (-2.256, .3365)], np.column_stack([RY, RZ + .010])[::-1]])
    G = np.stack([np.column_stack([np.full(len(pr), x), pr[:, 0] + t * np.clip((-1.9 - pr[:, 0]) / .3, 0, 1), pr[:, 1]]) for x, t in zip(xs, tp)])
    P.add(b, 'carbon', orient_out(loft(G, True, (True, True), 32)))
    def strake(x, zb, ye=-2.238, y0=-1.76):
        t = float(S.tail_plan(abs(x))); ys = np.linspace(y0, ye + t, 4 if lod else 9); up = np.column_stack([ys, ramp(ys - t * np.clip((-1.9 - ys) / .3, 0, 1)) + .004])
        return np.vstack([up, rpoly_open([(ye + t - .002, up[-1, 1]), (ye + t + .085, zb), (y0 - .06, ramp(y0 - .06) - .012), (y0, up[0, 1])], .034, 2 if lod else 6)])
    for fx in ((.150, .450) if lod else (.076, .228, .380, .530)):
        P.add(b, 'carbon', plate_yz(strake(fx, .160), fx, .005, 0 if lod else .0016, 2), both=True)
    P.add(b, 'carbon', plate_yz(strake(.606, .146, y0=-1.70), .610, .007, 0 if lod else .002, 2), both=True)
    dp = B.sub([27]); oy = np.zeros((len(dp.V), 3)); oy[:, 1] = .045 + .33 * S.sstep(.365, .27, dp.V[:, 2])     # sleeve: return edge of the bumper opening
    _, wl = sink(dp, oy, skip=lambda Q: (np.abs(Q[:, 0]) < 1e-6) | (Q[:, 2] < .1405)); P.add(b, 'trim', wl, both=True)
    # ---- what sits behind the slot above the tunnel: silencer, heat shield, gearbox shadow
    P.add(b, 'underbody', XZ_plate(np.array([(-.64, .26), (.64, .26), (.64, .56), (-.64, .56)]), -1.93, .01).shade(.55))
    P.add(b, 'underbody', orient_out(prism(np.array([(-.60, -1.93), (-.60, -2.20), (.60, -2.20), (.60, -1.93)]), .006).xf(t=(0, 0, .500))).shade(.5))
    if not lod:
        cap = [(0, .001), (.004, .040), (.014, .064), (.034, .076), (.060, .080)]
        sp = [(-.47 + a, r) for a, r in cap] + [(-.20, .080), (-.196, .0835), (-.184, .0835), (-.180, .080), (.180, .080), (.184, .0835), (.196, .0835), (.20, .080)] + [(.47 - a, r) for a, r in cap[::-1]]
        sil = revolve(sp, 40, 'x', 40); sil = sil if (sil.N * (sil.V * [0, 1, 1])).sum() > 0 else sil.flip(); P.add(b, 'titanium', sil.shade(.85).xf(t=(0, -2.060, .404)))
        w = np.linspace(-.60, .60, 73); y_ = -1.955 - .006 * np.cos(w * 2 * np.pi / .05)   # corrugated heat shield
        hs = loft(np.stack([np.column_stack([w, y_, np.full(73, z)]) for z in (.30, .40, .49)]), False, angle=60); P.add(b, 'titanium', (hs if hs.N[:, 1].mean() < 0 else hs.flip()).shade(.45))
        for s_ in (1, -1): P.add(b, 'titanium', tube(spl([(s_ * .10, -2.02, .400), (s_ * .085, -2.10, .392), (s_ * .070, -2.16, .384)], 8, closed=False), .040, 18))
        # rear suspension in the wheel wells
        for p0, p1, r_ in (((.44, -1.10, .235), (.64, -1.205, .215), .014), ((.44, -1.42, .235), (.64, -1.255, .215), .014), ((.44, -1.16, .47), (.64, -1.21, .50), .012), ((.44, -1.36, .47), (.64, -1.25, .50), .012), ((.44, -1.235, .36), (.66, -1.2285, .367), .024)):
            P.add(b, 'titanium' if r_ > .02 else 'trim', tube([p0, p1], r_, 12), both=True)
        P.add(b, 'trim', orient_out(prism(rpoly([(-1.32, .19), (-1.14, .19), (-1.13, .55), (-1.31, .55)], .05), .05, .01, 2).xf(YZ, (.60, 0, 0))), both=True)
    # ---- twin 100 mm titanium tips: rolled lip, 3 mm wall, dark bore (heat tint: blender_io.tint)
    ns = 14 if lod else 56; L_ = -2.311
    pr = [(.155, .0435), (.03, .0446), (.0075, .0450), (.0018, .0460), (0, .0476), (.0018, .0492), (.007, .0500), (.03, .0494), (.155, .0488)]
    if lod: pr = [pr[1], pr[4], pr[6], pr[8]]
    tip = loft(np.stack([np.column_stack([r * np.cos(q), np.full(ns, a), r * np.sin(q)]) for a, r in pr for q in [np.linspace(0, 2 * np.pi, ns, endpoint=False)]]), True, angle=40)
    r = np.hypot(tip.V[:, 0], tip.V[:, 2]); out = (r > .0488) & (tip.V[:, 1] > .02)
    if (tip.N[out] * (tip.V[out] * [1, 0, 1])).sum() < 0: tip = tip.flip()
    tip.A = np.where((r < .0472) & (tip.V[:, 1] > .006), np.interp(tip.V[:, 1], [.006, .045, .10], [1., .45, .03]), 1.)
    P.add(b, 'titanium', tip.xf(t=(.070, L_, .384)), both=True)
    P.origin['exhaust_R'] = (.070, L_, .384); P.origin['exhaust_L'] = (-.070, L_, .384)
    a = np.linspace(0, 2 * np.pi, 20, endpoint=False); dk = Mesh(np.vstack([[0, 0, 0], np.column_stack([.0445 * np.cos(a), 0 * a, .0445 * np.sin(a)])]), [(0, i + 1, (i + 1) % 20 + 1) for i in range(20)]).smooth()
    P.add(b, 'underbody', (dk if dk.N[0, 1] < 0 else dk.flip()).shade(.03).xf(t=(.070, L_ + .130, .384)), both=True)
    # ---- body-colour bumper lip above the panel gap, parking sensors, plate lamps
    from body import zline
    from lights import barpt
    az_ = np.linspace(0, 84, 24 if lod else 90); z_ = np.full(len(az_), .42)
    for _ in range(12): z_ = zline(barpt(az_, z_, 0.)[:, 0]) + .0145
    from scipy.ndimage import gaussian_filter1d
    zz = gaussian_filter1d(np.concatenate([z_[::-1], z_[1:]]), 1.6)[len(z_) - 1:]
    pth = barpt(az_, zz, .001); pth[0, 0] = 0
    out_ = np.column_stack([np.sin(np.radians(az_)), -np.cos(np.radians(az_)), 0 * az_])
    sec = [(-.004, -.0105), (.0045, -.0105), (.0070, -.0085), (.0075, 0), (.0060, .0075), (.0020, .0105), (-.004, .0110)]
    G = pth[:, None] + out_[:, None] * np.array(sec)[None, :, :1] + np.array([0, 0, 1.]) * np.array(sec)[None, :, 1:]
    P.add(b, 'paint', orient_out(loft(G, True, (True, True), 45)), both=True)
    if not lod:
        for x, z in ((.395, .462), (.700, .470)):
            c = np.array([x, float(face(x, z, True)), z]); n_ = S.normal(c[None])[0]; u = np.cross([0, 0, 1.], n_); u /= np.linalg.norm(u); F_ = np.column_stack([u, np.cross(n_, u), n_])
            P.add(b, 'black_plastic', orient_out(prism(circ(.0135, 20), .0016).xf(F_, c - n_ * .0008)).shade(.4), both=True); P.add(b, 'paint', orient_out(prism(circ(.0112, 20), .0026, .0008, 1).xf(F_, c - n_ * .0004)), both=True)
        P.add(b, 'black_plastic', box(.115, -2.303, .6455, .062, .020, .013, .003), both=True); P.add(b, 'drl', box(.115, -2.303, .6385, .044, .010, .003, .001), both=True)
    # ---- roof strakes
    for fx, a0, a1, h in ([(.435, .195, -.42, .030)] if lod else [(.440, .195, -.48, .030), (.375, .12, -.34, .018)]):
        ys = np.linspace(a0, a1, 6 if lod else 18); u = np.linspace(0, 1, len(ys)); zz = top(fx + .02 * u, ys)
        hh = h * np.interp(u, [0, .25, .7, 1], [.10, .85, 1, .55])
        pts = np.vstack([np.column_stack([ys, zz + hh]), np.column_stack([ys, zz - .006])[::-1]])
        P.add(b, 'carbon', plate_yz(pts, fx, .006, 0 if lod else .0015).xf(np.array([[1, -.02 / (a0 - a1), 0], [0, 1, 0], [0, 0, 1.]]), (.02 / (a0 - a1) * a0, 0, 0)), both=True)
    # ---- slats over the front wheels, rear lid grille, nostril vanes
    def slat(ya, yb, za, zb, poly, th=.0025, m=9, xlo=None):
        s = span(poly, (ya + yb) / 2)
        if s is None: return None
        x = np.linspace(max(s[0], xlo) if xlo is not None else s[0], s[1], m) ; A = np.column_stack([x, np.full(m, ya), top(x, ya, za)]); C = np.column_stack([x, np.full(m, yb), top(x, yb, zb)])
        L = np.stack([A, C, C - [0, 0, th], A - [0, 0, th]], 1); return orient_out(loft(L, True, (True, True), 30))
    if not lod:
        for y in np.linspace(1.305, 1.025, 7): P.add(b, 'black_plastic', slat(y + .018, y - .020, -.022, .0015, LV), both=True)
        for y in np.linspace(-1.482, -1.848, 9): P.add(b, 'black_plastic', slat(y + .016, y - .016, -.010, .004, GR, .004, m=17))
        P.add(b, 'paint', slat(-1.455, -1.885, -.0005, -.0005, rpoly([(-.045, -1.4), (.045, -1.4), (.045, -2), (-.045, -2)], .002, 2), .03, 5))
        for fx in (.150, .255):
            ys = np.linspace(1.62, 1.29, 12); zt = top(fx, ys) - .006; d = .010 + .085 * S.sstep(1.24, 1.60, ys)
            P.add(b, 'carbon', plate_yz(np.vstack([np.column_stack([ys, zt - .004 * np.sin(np.linspace(0, 3.14, 12))]), np.column_stack([ys, zt + .006 - d])[::-1]]), fx, .006, .001), both=True)
        P.add(b, 'black_plastic', hexmesh(FI, .034, .0042, lambda x, z: face(x, z, False) - .040))
        P.add(b, 'black_plastic', hexmesh(FS, .034, .0042, lambda x, z: face(x, z, False) - .034), both=True)
    # ---- lower edge of the shell down to the floor, flat floor
    V, T = B.V, B.T
    live = T[~np.isin(B.L, (25, 26, 27))]
    for lp in boundary_loops(live):
        z = V[lp, 2]; ok = np.abs(z - .14) < 2e-3
        if ok.sum() < 2: continue
        p = V[lp]; i = np.nonzero(ok[:-1] & ok[1:])[0]; n_ = len(lp)
        c = p * [.985, .995, 1]; c[:, 2] = .100 + .030 * S.sstep(-1.60, -2.05, p[:, 1])
        W_ = Mesh(np.vstack([p, c]), np.concatenate([np.stack([i, i + 1, i + 1 + n_], 1), np.stack([i, i + 1 + n_, i + n_], 1)])).smooth(40)
        P.add(b, 'trim', W_, both=True)
    fl = sym_xy([(0, 2.10), (.45, 2.08), (.70, 1.95), (.86, 1.66), (.47, 1.63), (.47, .82), (.88, .80), (.88, -.80), (.47, -.83), (.47, -1.63), (.612, -1.645), (0, -1.645)])
    f = tri_poly(np.column_stack([fl, np.full(len(fl), .104)])); m = Mesh(np.column_stack([fl, np.full(len(fl), .104)]), f).smooth()
    P.add(b, 'underbody', m if m.N[:, 2].mean() < 0 else m.flip())


def rpoly_open(pts, r, n):
    """corner-filleted open chain (first and last point kept sharp)"""
    P = np.asarray(pts, float); q = rpoly(np.vstack([P, P.mean(0)]), [0] + [r] * (len(P) - 2) + [0, 0], n); return q[:-1]


def sym_xy(half):
    h = np.asarray(half, float); m = h[::-1] * [-1, 1]
    if abs(h[0, 0]) < 1e-9: m = m[:-1]
    if abs(h[-1, 0]) < 1e-9: m = m[1:]
    return np.vstack([h, m])


def XZ_plate(poly, y, th, bevel=0.):
    return orient_out(prism(poly, th, bevel, 1).xf(XZ, (0, y + th / 2, 0)))
