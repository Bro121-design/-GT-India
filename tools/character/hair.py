"""Hair: a soft base volume plus combed locks that follow the head."""
import numpy as np
from sdf import *
import head as H

CROWN = v(.10, .62, 1.0)


def cap_t(p):
    m = H.hair_mask(p)
    x, y, z = p.T
    top = step(.35, 1.0, z)
    return -.04 + step(.25, 1.6, m) * .11 + .085 * top * step(.4, 1.6, m)


def cap(p):
    return H.skull(mirror(p)) - cap_t(p)


def polar(p):
    """Angle from the crown and azimuth round it."""
    c = CROWN - v(0, .12, .2); c = c / np.linalg.norm(c)
    e1 = np.cross(c, v(1, 0, 0)); e1 = e1 / np.linalg.norm(e1); e2 = np.cross(c, e1)
    d = p - v(0, .12, .2); d = d / np.linalg.norm(d, axis=1, keepdims=True)
    return np.arccos(np.clip(d @ c, -1, 1)), np.arctan2(d @ e2, d @ e1)


def from_polar(t, a):
    c = CROWN - v(0, .12, .2); c = c / np.linalg.norm(c)
    e1 = np.cross(c, v(1, 0, 0)); e1 = e1 / np.linalg.norm(e1); e2 = np.cross(c, e1)
    d = np.cos(t)[:, None] * c + np.sin(t)[:, None] * (np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2)
    return (d * 1.05 + v(0, .12, .2)).astype(F)


def cap_uv(p, n, idx, me):
    t, a = polar(p)
    U = a[idx] / (2 * np.pi)
    U = U.reshape(-1, 3)
    U = np.where(U.max(1, keepdims=True) - U > .5, U + 1, U).ravel()
    return np.stack([U * 14, t[idx] * 1.1], 1)


def skin(p):
    return H.skull(mirror(p))


def flow(p):
    """Combing direction: out from the crown, the front swept across to his right."""
    x, y, z = p.T
    d = p - CROWN
    d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    front = step(.35, -.55, y) * step(.1, .75, z)
    d = d + front[:, None] * v(-.75, -.55, .05)
    side = step(.55, .85, np.abs(x)) * step(.75, .35, z)
    d = d + side[:, None] * v(0, -.18, -.75)
    back = step(.3, .8, y) * step(.9, .5, z)
    d = d + back[:, None] * v(0, 0, -.7)
    return d


def locks(seed=4):
    rs = np.random.RandomState(seed)
    P, L, Hh, W = [], [], [], []
    # rings of long locks leaving the crown, each ring tucked under the last
    for r, (deg, wid, ln, hi) in enumerate([(1.5, .055, .55, .215), (5, .055, .80, .225), (12, .062, .86, .225), (22, .066, .84, .215), (32, .068, .78, .205), (42, .068, .70, .185),
                                            (52, .064, .60, .160), (62, .054, .50, .130), (70, .046, .40, .105), (79, .038, .32, .080)]):
        t = np.radians(deg)
        k = max(12, int(2 * np.pi * np.sin(t) / (wid * 1.45)))
        a = (np.arange(k) + rs.uniform(-.28, .28, k)) / k * 2 * np.pi + r
        p = from_polar(np.radians(deg + rs.uniform(-5, 5, k)), a)
        p = project(skin, p, .01, 12)
        m = H.hair_mask(p)
        ok = (m > .75) & (p[:, 2] > .16)
        p, m = p[ok], m[ok]; k = len(p)
        P.append(p); L.append(ln * rs.uniform(.82, 1.15, k)); Hh.append(hi * rs.uniform(.82, 1.15, k)); W.append(wid * rs.uniform(.8, 1.25, k))
    # the fringe, two layers
    for (a0, a1, k, zz, hh) in [(-50, 52, 24, 1.0, .24), (-54, 56, 26, .93, .205), (-58, 60, 28, .87, .165)]:
        a = np.linspace(a0, a1, k) + rs.uniform(-2, 2, k)
        t = np.radians(a)
        q = np.stack([np.sin(t) * .8, .12 - np.cos(t) * .8, np.full(k, zz) + rs.uniform(-.03, .03, k)], 1).astype(F)
        P.append(project(skin, q, .01, 12))
        c = a / 50
        # hangs lowest near the middle, lifts at the temples
        L.append(.36 + (zz - .88) * .9 + .17 * np.exp(-((c + .12) / .5) ** 2) - .05 * c ** 2 + rs.uniform(-.08, .07, k))
        Hh.append(hh * rs.uniform(.85, 1.1, k)); W.append(rs.uniform(.050, .085, k))
    # a few cheeky strays
    s = from_polar(np.radians(rs.uniform(3, 30, 9)), rs.uniform(0, 6.28, 9))
    P.append(project(skin, s, .01, 12)); L.append(rs.uniform(.35, .5, 9)); Hh.append(rs.uniform(.27, .33, 9)); W.append(rs.uniform(.035, .055, 9))
    p = np.concatenate(P); L = np.concatenate(L); Hh = np.concatenate(Hh); W = np.concatenate(W)
    K = len(p)
    N = 12
    jit = rs.normal(0, .12, (K, 3)).astype(F)
    curl = rs.normal(0, .45, K)
    path = np.zeros((K, N, 3), F); nor = np.zeros((K, N, 3), F); tan = np.zeros((K, N, 3), F)
    cur = p.astype(F).copy()
    for i in range(N):
        s = i / (N - 1)
        nn, _ = grad(skin, cur, .01)
        # rise out of the layer below, ride on top, settle at the tip
        lift = Hh * (.15 + .85 * step(0, .42, np.array(s))) * (1 - .30 * step(.55, 1, np.array(s)))
        # hair hugs the head lower down the sides
        lift = lift * (.45 + .55 * step(.15, .75, cur[:, 2] + .35 * step(-.2, -.7, cur[:, 1])))
        path[:, i] = cur + nn * lift[:, None]
        nor[:, i] = nn
        d = flow(cur) + jit
        d = d - (d * nn).sum(1, keepdims=True) * nn
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        sd = np.cross(d, nn)
        d = d + sd * (curl * (s - .3) * .6)[:, None]
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        cur = cur + d * (L / (N - 1))[:, None]
        cur = cur - nn * skin(cur)[:, None]
    tan[:, :-1] = path[:, 1:] - path[:, :-1]; tan[:, -1] = tan[:, -2]
    tan /= np.maximum(np.linalg.norm(tan, axis=2, keepdims=True), 1e-6)
    side = np.cross(tan, nor); side /= np.maximum(np.linalg.norm(side, axis=2, keepdims=True), 1e-6)
    up = np.cross(side, tan)
    M = 6
    th = np.linspace(0, 2 * np.pi, M, endpoint=False)
    V, T, UV, C = [], [], [], []
    base = 0
    for k in range(K):
        s = np.linspace(0, 1, N)
        w = W[k] * (.35 + .65 * np.sin(np.pi / 2 * np.clip(s / .4, 0, 1))) * np.clip(1 - np.clip((s - .42) / .58, 0, 1) ** 1.55, .015, 1)
        h = w * .42
        # lens section with a shallow groove so each lock splits into strands
        cx = np.cos(th); cy = np.sin(th) * 1.0
        ring = path[k][:, None] + side[k][:, None] * (cx[None] * w[:, None])[..., None] + up[k][:, None] * (cy[None] * h[:, None])[..., None]
        V.append(ring.reshape(-1, 3))
        for i in range(N - 1):
            for j in range(M):
                a = base + i * M + j; b = base + i * M + (j + 1) % M
                T.append((a, b, b + M, a + M))
                u0, u1 = j / M * 2, (j + 1) / M * 2
                UV.append(((u0 + k * .37, i / N * L[k] * 1.4), (u1 + k * .37, i / N * L[k] * 1.4), (u1 + k * .37, (i + 1) / N * L[k] * 1.4), (u0 + k * .37, (i + 1) / N * L[k] * 1.4)))
        C.append(np.full(N * M, rs.uniform(0, 1)))
        base += N * M
    return np.concatenate(V), np.array(T), np.array(UV), np.concatenate(C)
