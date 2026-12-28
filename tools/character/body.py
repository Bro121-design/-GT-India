"""Tracksuit, hands, socks and bracelet, in world units. His left is +X, front is -Y."""
import numpy as np
from sdf import *
from scipy.interpolate import PchipInterpolator as Pc

# ---- joints of the rest pose (left side; mirror x for the right) ------------
ARM = np.array([np.cos(np.radians(48)), 0, -np.sin(np.radians(48))])
SH = np.array([.122, .004, .722])
EL = SH + ARM * .135
WR = EL + ARM * .128
OUTN = np.array([-ARM[2], 0, ARM[0]])          # out/up, perpendicular to the arm
HIP = np.array([.066, .002, .395])
KN = np.array([.074, -.004, .225])
AN = np.array([.078, .012, .066])
BALL = np.array([.081, -.066, .022])


def fold(x, sharp=2.2):
    """Cloth ridge profile: rounded tops, tight valleys."""
    c = .5 + .5 * np.cos(x)
    return 1 - (1 - c) ** sharp - .5


# ---- jacket -----------------------------------------------------------------
_z = [.36, .398, .410, .432, .47, .53, .60, .66, .71, .745, .79]
_rx = Pc(_z, [.120, .142, .160, .1700, .1665, .1580, .1520, .1440, .124, .101, .080])
_ry = Pc(_z, [.095, .113, .128, .1375, .1360, .1300, .1220, .1130, .104, .096, .080])


def arm_coords(q):
    """Position along the arm (0 shoulder, 1 wrist) and angle round it (0 = outside)."""
    r = q - SH.astype(F)
    t = (r @ ARM.astype(F)) / .263
    a = np.arctan2(r[:, 1], r @ OUTN.astype(F))
    return t, a


def torso(q):
    x, y, z = q.T
    zz = np.clip(z, .36, .79)
    rx, ry = _rx(zz).astype(F), _ry(zz).astype(F)
    y = y - .004
    k = np.sqrt((x / rx) ** 2 + (y / ry) ** 2)
    d = (k - 1) * np.minimum(rx, ry) * .95
    return np.maximum(d, np.maximum(.398 - z, z - .765))


def sleeve(q):
    d = cone(q, SH - ARM * .015, EL, .064, .057)
    d = su(d, cone(q, EL, SH + ARM * .232, .057, .051), .03)
    d = su(d, ell(q, SH + ARM * .222, (.053, .054, .053)), .02)
    return d


def collar(p):
    x, y, z = p.T
    yy = y - .008
    top = .817 + .16 * yy + .010 * np.abs(x) / .1
    lean = np.clip((z - .745) / .08, 0, 1)
    r = np.sqrt((x / .096) ** 2 + (yy / .089) ** 2)
    rr = (r - 1) * .092 + .009 * lean * lean - .004 * np.sin(lean * np.pi)
    shell = np.abs(rr) - .0055
    e = np.maximum(z - top, .715 - z)
    d = np.sqrt(np.maximum(shell, 0) ** 2 + np.maximum(e, 0) ** 2) + np.minimum(np.maximum(shell, e), 0) - .0030
    # zip open a little at the throat
    gap = (.0035 + np.maximum(z - .752, 0) * .52) - np.abs(x)
    return ss(d, np.maximum(-gap, y + .0), .006)


def wrinkles(p, q):
    t, a = arm_coords(q)
    n1 = noise(p, 22, 11)
    on = step(.10, .25, t) * step(.115, .15, q[:, 0])
    inner = .5 - .5 * np.cos(a)
    front = .5 - .5 * np.cos(a * 1.0 + 1.2)
    elbow = gauss(t - .50, .17) * (.25 + .75 * inner)
    cuff = gauss(t - .84, .11)
    w = .0050 * elbow * fold(46 * t + 1.7 * np.cos(a) + 1.5 * n1)
    w += .0042 * cuff * fold(60 * t + 1.1 * np.sin(a + p[:, 0] * 8) + 1.9 * n1)
    w += .0030 * gauss(t - .20, .12) * front * fold(30 * t + 2.4 * np.cos(a + .6) + 1.4 * n1)
    w = w * on
    x, y, z = p.T
    body = step(.17, .13, q[:, 0] - .12 * step(.62, .5, z)) * (1 - on)
    ax = q[:, 0]
    hem = gauss(z - .438, .030)
    s = .0032 * hem * fold(105 * z + 14 * ax + 2.3 * noise(p, 16, 5)) * step(.0, .05, ax)
    drag = gauss(z - .60, .075) * step(.045, .12, ax)
    s += .0036 * drag * fold(62 * z - 74 * ax + 1.6 * noise(p, 13, 6))
    s += .0024 * gauss(z - .51, .05) * step(.02, .09, ax) * fold(52 * z + 38 * ax * np.sign(y + 1e-6) + 2 * noise(p, 14, 8))
    return w + s * body


def pocket_edge(z):
    """x of the slanted pocket opening at height z."""
    t = np.clip((.532 - z) / .100, 0, 1)
    return .058 + .062 * t ** 1.5


def jacket(p):
    q = mirror(p)
    d = su(torso(q), sleeve(q), .038)
    d = d - wrinkles(p, q)
    x, y, z = p.T
    # raised pocket panel
    pk = step(.0025, -.0025, np.maximum(np.maximum(np.abs(x) - pocket_edge(z), z - .532), .43 - z)) * (y < -.02)
    d = d - .0042 * pk
    return su(d, collar(p), .018)


def outer(p):
    """Jacket plus the ribbed hem: what trims are laid on."""
    x, y, z = p.T
    b = (np.sqrt((x / .150) ** 2 + ((y - .004) / .121) ** 2) - 1) * .12
    return np.minimum(jacket(p), np.maximum(b, np.abs(z - .388) - .014))


# ---- joggers ----------------------------------------------------------------
def pants(p):
    q = mirror(p)
    d = ell(q, (0, .006, .400), (.140, .114, .072))
    leg = cone(q, HIP, KN, .079, .066)
    leg = su(leg, cone(q, KN, (.079, .006, .125), .066, .061), .03)
    leg = su(leg, ell(q, (.0795, .006, .117), (.064, .064, .040)), .03)
    d = su(d, leg, .035)
    d = su(d, ell(q, (.05, .046, .368), (.066, .060, .058)), .04)
    d = np.maximum(d, .083 - q[:, 2])
    x, y, z = q.T
    a = np.arctan2(y, x - .075)
    n = noise(p, 18, 21)
    w = .0052 * gauss(z - .132, .032) * fold(118 * z + 1.7 * np.sin(a + p[:, 0] * 20) + 2.1 * n)
    w += .0042 * gauss(z - .222, .045) * fold(70 * z + 1.9 * np.cos(a - 1.0) + 1.9 * n) * (.35 + .65 * step(-.03, .05, y))
    w += .0034 * gauss(z - .345, .04) * step(.10, .02, x) * fold(60 * z + 70 * x + 1.4 * n)
    return d - w


# ---- sock feet --------------------------------------------------------------
def foot(q):
    d = cone(q, AN + [0, .000, .035], (.0785, .014, .050), .0365, .0370)
    d = su(d, ell(q, (.0785, .030, .031), (.0345, .036, .033)), .03)
    d = su(d, cone(q, (.0785, .010, .042), (.081, -.055, .031), .036, .030), .03)
    d = su(d, ell(q, (.0820, -.066, .0265), (.0455, .056, .0275)), .03)
    d = su(d, ell(q, (.0800, -.098, .0245), (.0385, .036, .0245)), .02)
    d = d - .0014 * gauss(q[:, 2] - .066, .012) * fold(260 * q[:, 2] + 60 * q[:, 1])
    return su(-(.0035 - q[:, 2]), d, .001) if False else -su(-d, -(.0022 - q[:, 2]), .014)


def foot_uv(P, n, idx, me):
    q = mirror(P)
    L = np.array([(.080, -.134, .020), (.082, -.075, .024), (.0795, -.012, .036), (.0785, .010, .060), (.078, .012, .105)])
    seg = np.linalg.norm(np.diff(L, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
    best = np.full(len(q), 9.); V = np.zeros(len(q)); A = np.zeros(len(q))
    wsum = np.zeros(len(q))
    for i in range(len(seg)):
        d = (L[i + 1] - L[i]) / seg[i]
        t = np.clip((q - L[i]) @ d, 0, seg[i])
        r = q - (L[i] + t[:, None] * d)
        D = np.linalg.norm(r, axis=1)
        w = np.exp(-(D / .0055) ** 1.0)
        V += w * (cum[i] + t); wsum += w
    V = V / wsum / cum[-1]
    A = np.arctan2(q[:, 0] - .080, (q[:, 2] - .030) * step(.02, -.02, q[:, 1]) - (q[:, 1] - .012) * step(-.02, .02, q[:, 1]))
    U = (A[idx] / (2 * np.pi)).reshape(-1, 3)
    U = np.where(U.max(1, keepdims=True) - U > .5, U + 1, U).ravel()
    return np.stack([U, V[idx]], 1)


# ---- hand (local: fingers +X, thumb -Y, palm -Z) ----------------------------
HS = 1.12
FING = [(-.0212, .0465, .0080, -8), (-.0070, .0515, .0082, -2.5), (.0072, .0470, .0080, 3), (.0205, .0375, .0073, 10)]
FX = .049
THUMB = [np.array([.012, -.018, -.004]), np.array([.033, -.0365, -.007]), np.array([.052, -.0455, -.008])]


def finger_axis(k):
    y, ln, r, sp = FING[k]
    a = np.radians(sp)
    b = np.array([FX - .003 * abs(k - 1.2), y, 0.])
    return b, np.array([np.cos(a), np.sin(a), 0.]), ln, r


def hand(p):
    d = ell(p, (.026, .0, .0), (.036, .0315, .0165))
    d = si(d, box(p, (.026, 0, 0), (.034, .0305, .0150), .013), .01)
    d = su(d, ell(p, (.016, -.016, -.004), (.022, .015, .0135)), .012)
    for k in range(4):
        b, a, ln, r = finger_axis(k)
        f = cone(p, b - a * .010, b + a * (ln - r), r, r * .90)
        fs = f if k == 0 else su(fs, f, .0012)
    d = su(d, fs, .0070)
    t = su(cone(p, THUMB[0], THUMB[1], .0115, .0096), cone(p, THUMB[1], THUMB[2], .0096, .0084), .004)
    d = su(d, t, .010)
    return su(d, cone(p, (-.045, 0, 0), (.008, 0, 0), .0215, .0200), .016)


def hand_paint(P, n):
    import head as H
    c = np.tile(H.SKIN, (len(P), 1))
    x, y, z = P.T
    c = H.mix(c, H.BLUSH, .26 * step(.070, .092, x) + .22 * step(.0, -.01, z) * step(.01, .03, x) + .16 * np.exp(-((x - .05) / .006) ** 2) * (z > 0))
    for k in range(4):
        b, a, ln, r = finger_axis(k)
        tip = b + a * (ln - r * .9) + [0, 0, r]
        e = np.sqrt(((x - tip[0]) / (r * .78)) ** 2 + ((y - tip[1]) / (r * .60)) ** 2)
        c = H.mix(c, H.lin(244, 200, 180), .85 * step(1.1, .85, e) * (z > r * .25))
    return c


# ---- helpers for trims ------------------------------------------------------
def cast(f, o, d, far=.4):
    """March rays o + t d onto the surface f = 0."""
    o = np.asarray(o, F); d = np.asarray(d, F)
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    t = np.zeros(len(o), F)
    for _ in range(90):
        t = np.minimum(t + f(o + d * t[:, None]) * .75, far)
    P = o + d * t[:, None]
    n, _ = grad(f, P, .002)
    return P, n


def strip(P, N, rows, lift, edge=.0):
    """Quads for a (rows, n) grid of surface points raised by lift, with skirts."""
    n = len(P) // rows
    P = P.reshape(rows, n, 3); N = N.reshape(rows, n, 3)
    top = P + N * lift
    lo = P - N * .002
    G = np.concatenate([lo[:1], top, lo[-1:]])
    G[1:-1] = top
    r = rows + 2
    cap0 = G.copy()
    V = G.reshape(-1, 3)
    f = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(r - 1) for j in range(n - 1)]
    uv = np.stack(np.meshgrid(np.linspace(0, 1, r), np.linspace(0, 1, n), indexing='ij'), -1).reshape(-1, 2)
    # close the short ends by dropping them into the cloth
    for e in (0, n - 1):
        for i in range(1, r - 1):
            V[i * n + e] = lo[i - 1, e]
    return V, np.array(f), uv


def rib(ring, nseg, prof, ribs, amp):
    """Ribbed band: prof is a list of (v, radius scale), ring(v, angle) a point and its outward."""
    V = []
    M = ribs * 4
    a = np.linspace(0, 2 * np.pi, M, endpoint=False)
    for (t, off, k) in prof:
        c, o = ring(t, a)
        V.append(c + o * (off + k * amp * np.cos(a * ribs))[:, None])
    r = len(prof)
    f = [(i * M + j, i * M + (j + 1) % M, (i + 1) * M + (j + 1) % M, (i + 1) * M + j) for i in range(r - 1) for j in range(M)]
    return np.concatenate(V), np.array(f)


def build(M, parts, B):
    obj, sculpt, material, log = B['obj'], B['sculpt'], B['material'], B['log']
    import tex
    tex.emblem()
    ink = (.0115, .0125, .0170)
    M['fleece'] = material('Fleece', color=ink, rough=.88, ntex='fleece_n', nstr=.55, spec=.25, sheen=.55, sheenc=(.55, .62, .80), sheenr=.34)
    M['rib'] = material('Rib', color=(.010, .0105, .0135), rough=.9, spec=.2, sheen=.45, sheenc=(.6, .66, .8))
    M['white'] = material('Stripe', color=(.80, .80, .79), rough=.55, sheen=.3)
    M['sock'] = material('Sock', ctex='sock_c', ntex='sock_n', nstr=.9, rough=.9, spec=.2, sheen=.5)
    M['steel'] = material('Steel', color=(.80, .80, .82), metal=1, rough=.18)
    M['zip'] = material('Zip', color=(.03, .03, .035), rough=.35, metal=.6)
    M['emblem'] = material('Emblem', ctex='emblem', rough=.7)
    nt = M['emblem'].node_tree
    tx = [n for n in nt.nodes if n.type == 'TEX_IMAGE'][0]
    nt.links.new(tx.outputs['Alpha'], nt.nodes['Principled BSDF'].inputs['Alpha'])

    def boxuv(k):
        def g(P, n, idx, me):
            a = np.abs(n[idx].reshape(-1, 3, 3).mean(1)); ax = a.argmax(1)
            Q = P[idx].reshape(-1, 3, 3)
            o = np.array([[1, 2], [0, 2], [0, 1]])[ax]
            u = np.take_along_axis(Q, o[:, None, :].repeat(3, 1), 2)
            return u.reshape(-1, 2) * k
        return g

    parts['jacket'], _ = sculpt('Jacket', jacket, (-.42, -.2, .37), (.42, .2, .88), .0042, M['fleece'], 42000, uv=boxuv(9))
    log('jacket')
    parts['pants'], _ = sculpt('Pants', pants, (-.2, -.17, .07), (.2, .17, .50), .0042, M['fleece'], 24000, uv=boxuv(9))
    log('pants')
    for s, n in ((1, 'L'), (-1, 'R')):
        side = lambda p, s=s: foot(mirror(p))
        lo, hi = ((.01, -.16, -.01), (.15, .10, .12)) if s > 0 else ((-.15, -.16, -.01), (-.01, .10, .12))
        def f_(p): return foot(mirror(p))
        parts['sock' + n], _ = sculpt('Sock.' + n, foot_m, lo, hi, .0032, M['sock'], 7000, uv=foot_uv)
    o, P = sculpt('Hand.L', hand, (-.05, -.065, -.03), (.115, .05, .03), .0017, M['skin'], 9000, color=hand_paint)
    import bpy
    Rl = np.stack([ARM, [0, 1, 0], OUTN], 1)
    W = (P * HS) @ Rl.T + WR
    o.data.vertices.foreach_set('co', W.astype(np.float32).ravel()); o.data.update()
    parts['handL'] = o
    r = o.copy(); r.data = o.data.copy(); r.name = 'Hand.R'; r.data.name = 'Hand.R'
    bpy.context.collection.objects.link(r)
    r.data.vertices.foreach_set('co', (W * [-1, 1, 1]).astype(np.float32).ravel()); r.data.flip_normals(); r.data.update()
    parts['handR'] = r
    log('hands, socks')

    # ---- ribbed bands
    def hemring(z, a):
        c = np.array([0, .004, z])
        o = np.stack([np.cos(a) * .150, np.sin(a) * .121, 0 * a], 1)
        l = np.linalg.norm(o, axis=1, keepdims=True)
        return c + o, o / l
    pr = [(.412, -.004, 0), (.404, .002, .6), (.396, .003, 1), (.388, .003, 1), (.380, .003, 1), (.3755, .001, .8), (.373, -.004, .3), (.376, -.010, 0), (.40, -.012, 0)]
    V, f = rib(hemring, 0, pr, 64, .0014)
    parts['hem'] = obj('Hem', V, f, M['rib'])
    for s, n in ((1, 'L'), (-1, 'R')):
        def cuff(t, a, s=s):
            c = SH + ARM * t
            o = np.cos(a)[:, None] * OUTN + np.sin(a)[:, None] * np.array([0, 1, 0])
            return (c + o * .036), o
        pr = [(.236, .006, 0), (.243, .0025, .7), (.250, .001, 1), (.258, .000, 1), (.266, -.0005, 1), (.273, -.002, .8), (.2755, -.005, .3), (.273, -.0085, 0), (.25, -.009, 0)]
        V, f = rib(cuff, 0, pr, 26, .0011)
        parts['cuff' + n] = obj('Cuff.' + n, V * [s, 1, 1], f, M['rib'])
        def ank(z, a):
            o = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
            c = np.array([.0785, .0105, z])
            return c + o * .046, o
        pr = [(.098, .006, 0), (.092, .001, .7), (.084, -.001, 1), (.076, -.002, 1), (.068, -.0025, 1), (.0625, -.0035, .8), (.0605, -.006, .3), (.063, -.009, 0), (.09, -.010, 0)]
        V, f = rib(ank, 0, pr, 32, .0012)
        parts['ankle' + n] = obj('Ankle.' + n, V * [s, 1, 1], f, M['rib'])

        # ---- the three stripes, collar to cuff
        T = np.linspace(0, 1, 74)
        A0 = np.array([.074, .010, .700])
        path = np.where(T[:, None] < .16, A0 + (SH - A0) * (T[:, None] / .16), SH + ARM * ((T[:, None] - .16) / .84) * .240)
        blend = step(.02, .34, T)[:, None]
        Nn = np.array([.20, 0, 1.]) * (1 - blend) + OUTN * blend; Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        ax = np.gradient(path, axis=0); ax /= np.linalg.norm(ax, axis=1, keepdims=True)
        for k in (-1, 0, 1):
            Ps = []
            for off in (-.0058, -.0052, -.0018, .0018, .0052, .0058):
                phi = (k * .0172 + off) / .058
                yv = np.array([0, 1., 0])
                dr = np.cos(phi) * Nn + np.sin(phi) * yv
                Ps.append(np.concatenate([path + dr * .16, -dr], 1))
            R_ = np.concatenate(Ps)
            hit, nn = cast(jacket, R_[:, :3], R_[:, 3:])
            V, f, uv = strip(hit, nn, 6, .0021)
            parts[f'stripe{k + 1}{n}'] = obj(f'Stripe{k + 1}.{n}', V * [s, 1, 1], f, M['white'])

        # ---- pocket welt and its stitching
        z = np.linspace(.533, .428, 26)
        Ps = []
        for off in (-.0065, -.0055, -.0018, .0018, .0055, .0065):
            Ps.append(np.stack([pocket_edge(z) + off + .001, np.full(26, -.3), z - off * .35], 1))
        R_ = np.concatenate(Ps); D = np.tile([0, 1., 0], (len(R_), 1))
        hit, nn = cast(jacket, R_, D)
        V, f, uv = strip(hit, nn, 6, .0026)
        parts['welt' + n] = obj('Welt.' + n, V * [s, 1, 1], f, M['rib'])

    # ---- zip: teeth between two fine white cords
    z = np.linspace(.758, .374, 110)
    for k, (x0, x1, lift, m) in enumerate([(-.0098, -.0072, .0026, 'white'), (.0072, .0098, .0026, 'white'), (-.0062, .0062, .0008, 'rib')]):
        Ps = [np.stack([np.full(110, x), np.full(110, -.3), z], 1) for x in np.linspace(x0, x1, 4)]
        R_ = np.concatenate(Ps)
        hit, nn = cast(outer, R_, np.tile([0, 1., 0], (len(R_), 1)))
        if k == 2:
            mid = (hit.reshape(4, 110, 3)[1] + hit.reshape(4, 110, 3)[2]) / 2; mn = nn.reshape(4, 110, 3)[1]
        V, f, uv = strip(hit, nn, 4, lift)
        parts[f'zip{k}'] = obj(f'Zip{k}', V, f, M[m])
    zz = np.linspace(.757, .376, 84)
    C = np.stack([np.interp(-zz, -z, mid[:, i]) for i in range(3)], 1); Nz = np.stack([np.interp(-zz, -z, mn[:, i]) for i in range(3)], 1)
    V, f = [], []
    for i in range(len(zz)):
        s = .0011 * (1 if i % 2 else -1)
        for dx in (-.0024, .0024):
            for dn in (-.001, .0026):
                for dz in (-.0015, .0015):
                    V.append(C[i] + [dx + s, 0, dz] + Nz[i] * dn)
        b = i * 8
        f += [(b + a for a in q) for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
    parts['teethz'] = obj('ZipTeeth', V, [tuple(q) for q in f], M['zip'], smooth=False)
    # slider and pull tab
    def pull(p):
        c = mid[0] + mn[0] * .004
        q = p - c.astype(F)
        d = box(q, (0, 0, -.002), (.0055, .0035, .0075), .002)
        tab = box(q, (0, -.0045, -.020), (.0036, .0011, .0125), .001)
        tab = ss(tab, box(q, (0, -.0045, -.0275), (.0016, .01, .0030), .001), .0006)
        return np.minimum(d, tab)
    parts['pull'], _ = sculpt('ZipPull', pull, mid[0] - [.015, .03, .045], mid[0] + [.015, .02, .02], .0012, M['steel'], 1500)

    # ---- chest badge
    n = 15
    gx, gz = np.meshgrid(np.linspace(-.0215, .0215, n), np.linspace(-.0215, .0215, n), indexing='ij')
    R_ = np.stack([gx.ravel() + .072, np.full(n * n, -.3), gz.ravel() + .655], 1)
    hit, nn = cast(jacket, R_, np.tile([0, 1., 0], (n * n, 1)))
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]
    uv = np.stack([(gx.ravel() / .043 + .5), (gz.ravel() / .043 + .5)], 1)
    parts['emblem'] = obj('Emblem', hit + nn * .0012, f, M['emblem'], uv=uv)

    # ---- his steel bracelet, left wrist
    V, f = [], []
    A, Bn = 64, 12
    ax = ARM + np.array([.10, .22, .05]); ax /= np.linalg.norm(ax)
    e1 = np.cross(ax, [0, 1, 0]); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
    c = WR + ARM * .014 + OUTN * -.002
    for i in range(A):
        t = 2 * np.pi * i / A; o = np.cos(t) * e1 + np.sin(t) * e2
        for j in range(Bn):
            u = 2 * np.pi * j / Bn
            V.append(c + o * (.0310 + .0021 * np.cos(u)) + ax * .0036 * np.sin(u))
            f.append((i * Bn + j, i * Bn + (j + 1) % Bn, ((i + 1) % A) * Bn + (j + 1) % Bn, ((i + 1) % A) * Bn + j))
    parts['kada'] = obj('Bracelet', V, f, M['steel'])
    log('trims')


def foot_m(p):
    return foot(mirror(p))
