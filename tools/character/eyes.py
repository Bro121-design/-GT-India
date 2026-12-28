"""Eyeballs, lids, lashes, brows and teeth, in head units."""
import numpy as np
from sdf import *
import head as H

R = H.ER
YAW = 9            # eyes sit slightly turned out, like a real head


def upper(l):
    return H.lid_curve(l, 1)


def lower(l):
    return H.lid_curve(l, 0)


def sphere_pt(r, l, f, s):
    """Point at azimuth l (outer +), elevation f. s = +1 his left eye."""
    x = np.sin(l) * s
    c = np.cos(l)
    return np.stack([r * x, -r * c * np.cos(f), r * c * np.sin(f)], -1)


def grid_faces(n, m):
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m - 1), indexing='ij')
    a = (i * m + j).ravel()
    return np.stack([a, a + 1, a + m + 1, a + m], 1)


def lid(s, up):
    """Shell with a rounded edge. Local to the eye centre."""
    n = 57
    ls = np.radians(np.linspace(-80, 80, n))
    e = upper(ls) if up else lower(ls)
    sg = 1 if up else -1
    Ro, Ri = R * 1.075, R * 1.012
    rows = []
    t = Ro - Ri
    # inner wall, rounded edge, then the outer skin
    for df, r in [(np.radians(22), Ri), (np.radians(7), Ri)]:
        rows.append(sphere_pt(np.full(n, r), ls, e + sg * df, s))
    for a in np.linspace(0, np.pi, 7):
        r = (Ro + Ri) / 2 - np.cos(a) * t / 2
        df = np.radians(4.2) * (1 - np.sin(a))
        rows.append(sphere_pt(np.full(n, r), ls, e + sg * df, s))
    far = np.radians(128) * sg
    for k in np.linspace(0, 1, 22)[1:]:
        k = k ** 1.25
        el = (e + sg * np.radians(4.2)) * (1 - k) + far * k
        rows.append(sphere_pt(np.full(n, Ro), ls, el, s))
    V = np.concatenate(rows)
    return V, grid_faces(len(rows), n)


def lash(s):
    """Dark tapered rim along the upper lid with a small outer flick."""
    n = 41
    ls = np.radians(np.linspace(-46, 58, n))
    t = np.linspace(0, 1, n)
    e = upper(ls)
    w = .026 * np.sin(np.pi * np.clip(t, 0, 1) ** 1.35) ** .55 * (.35 + .65 * t) + .002
    out = .016 + .055 * t ** 2.4 * np.sin(np.pi * np.clip(t, .0, 1) ** 2.4) ** .7
    rows = []
    M = 8
    for a in np.linspace(0, 2 * np.pi, M, endpoint=False):
        r = R * 1.075 + out * (.5 + .5 * np.cos(a)) + .0
        el = e + np.radians(1.0) + (w * np.sin(a) * .5 + w * .18) / R
        rows.append(sphere_pt(r, ls, el, s))
    V = np.concatenate(rows)
    f = []
    for i in range(M):
        for j in range(n - 1):
            f.append((i * n + j, i * n + j + 1, ((i + 1) % M) * n + j + 1, ((i + 1) % M) * n + j))
    return V, np.array(f)


def ball(s):
    n, m = 40, 48
    f = np.linspace(0, np.pi, n)
    V = [(0, -R, 0)]
    for a in f[1:-1]:
        for b in np.linspace(0, 2 * np.pi, m, endpoint=False):
            r = R * (1 + .020 * np.exp(-(a / .42) ** 4))      # gentle cornea bulge
            V.append((r * np.sin(a) * np.cos(b), -r * np.cos(a), r * np.sin(a) * np.sin(b)))
    V.append((0, R, 0))
    V = np.array(V)
    T = [(0, 1 + j, 1 + (j + 1) % m) for j in range(m)]
    Q = []
    for i in range(n - 3):
        for j in range(m):
            a = 1 + i * m + j; b = 1 + i * m + (j + 1) % m
            Q.append((a, a + m, b + m, b))
    e = len(V) - 1; b0 = 1 + (n - 3) * m
    T += [(e, b0 + (j + 1) % m, b0 + j) for j in range(m)]
    F_ = [tuple(t) for t in T] + Q
    uv = np.stack([.5 + V[:, 0] / R * .5, .5 + V[:, 2] / R * .5], 1)
    back = V[:, 1] > 0
    uv[back] = (.985, .5)
    return V, F_, uv


def glint(s):
    """Small catch-lights that stay put while the eye turns."""
    V, Fc = [], []
    for (l, e, r) in [(-13, 15, .050), (13, -13, .022)]:
        l0, e0 = np.radians(l), np.radians(e)
        c = len(V)
        rr = R * 1.032
        # x positive = viewer's right on both eyes, so the light side matches
        def pt(dl, de):
            L, E = l0 + dl, e0 + de
            return (rr * np.sin(L), -rr * np.cos(L) * np.cos(E), rr * np.cos(L) * np.sin(E))
        V.append(pt(0, 0))
        for k in range(20):
            t = 2 * np.pi * k / 20
            V.append(pt(np.cos(t) * r / R, np.sin(t) * r / R * 1.12))
        Fc += [(c, c + 1 + k, c + 1 + (k + 1) % 20) for k in range(20)]
    return np.array(V), Fc


def brow(s):
    """Soft tapered brow, laid on the forehead. Head units, not eye-local."""
    n, M = 26, 10
    t = np.linspace(0, 1, n)
    x = .135 + .485 * t
    z = .335 + .085 * np.sin(np.pi * (t * .80 + .04)) - .115 * t ** 2.6
    P = np.stack([x, np.full(n, -1.4), z], 1).astype(F)
    f = lambda p: H.head(p, False)
    d = np.zeros(n)
    for _ in range(60):
        dd = f(P); P[:, 1] += dd * .7
    nn, _ = grad(f, P, .02)
    tan = np.gradient(P, axis=0); tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    sd = np.cross(tan, nn)
    w = .043 * (np.clip(t / .16, 0, 1) ** .6) * (1 - .72 * t ** 1.5) * (1 - np.clip((t - .93) / .07, 0, 1) ** 2 * .9) + .003
    h = w * .34
    V = []
    for i in range(n):
        for a in np.linspace(0, 2 * np.pi, M, endpoint=False):
            V.append(P[i] + sd[i] * np.cos(a) * w[i] + nn[i] * (np.sin(a) * h[i] + .004))
    V = np.array(V)
    V[:, 0] *= s
    f_ = []
    uv = []
    for i in range(n - 1):
        for j in range(M):
            f_.append((i * M + j, i * M + (j + 1) % M, (i + 1) * M + (j + 1) % M, (i + 1) * M + j))
            uv.append(((j / M * 2, t[i] * .8), ((j + 1) / M * 2, t[i] * .8), ((j + 1) / M * 2, t[i + 1] * .8), (j / M * 2, t[i + 1] * .8)))
    f_ += [tuple(range(M - 1, -1, -1)), tuple((n - 1) * M + k for k in range(M))]
    uv += [tuple((0, 0) for _ in range(M))] * 2
    return V, f_, uv


def teeth(p):
    """Upper row: rounded, slightly separate milk teeth on an arc."""
    d = np.full(len(p), 9., F)
    c = (0, -.50, H.MZ + .125)
    rad = .34
    for k, (a, w, h) in enumerate([(8.5, .046, .066), (26, .042, .056), (43, .040, .055), (60, .040, .050)]):
        for s in (-1, 1):
            t = np.radians(a * s)
            q = p - v(np.sin(t) * rad * .82, c[1] - np.cos(t) * rad, c[2] + .010 * k)
            x = q[:, 0] * np.cos(t) + q[:, 1] * np.sin(t)
            y = -q[:, 0] * np.sin(t) + q[:, 1] * np.cos(t)
            b = box(np.stack([x, y, q[:, 2]], 1), (0, 0, 0), (w, .036, h), .030)
            d = su(d, b, .012)
    return d


def tongue(p):
    d = ell(p, (0, -.60, H.MZ - .125), (.17, .24, .062))
    return d + .02 * gauss(p[:, 0], .03)
