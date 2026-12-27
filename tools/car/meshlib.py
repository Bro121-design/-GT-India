"""Small numpy mesh kit: exact iso-line cutting of a surface mesh, sinks, sweeps, revolves, auto normals."""
import numpy as np
import mapbox_earcut as earcut
from scipy.interpolate import CubicSpline


class Mesh:
    """V, N per vertex, T triangles, A = per-vertex shade multiplier (dark grooves etc.), UV optional"""
    def __init__(s, V, T, N=None, A=None, UV=None):
        s.V = np.asarray(V, float).reshape(-1, 3); s.T = np.asarray(T, np.int64).reshape(-1, 3)
        s.N = None if N is None else np.asarray(N, float).reshape(-1, 3)
        s.A = np.ones(len(s.V)) if A is None else np.broadcast_to(np.asarray(A, float), (len(s.V),)).copy()
        s.UV = UV

    def copy(s): return Mesh(s.V.copy(), s.T.copy(), None if s.N is None else s.N.copy(), s.A.copy(), None if s.UV is None else s.UV.copy())

    def smooth(s, angle=35):
        V, T, N, src = autonormals(s.V, s.T, angle)
        return Mesh(V, T, N, s.A[src], None if s.UV is None else s.UV[src])

    def nrm(s, angle=35): return s if s.N is not None else s.smooth(angle)

    def flip(s): return Mesh(s.V, s.T[:, ::-1], None if s.N is None else -s.N, s.A, s.UV)

    def xf(s, M=None, t=(0, 0, 0)):
        M = np.eye(3) if M is None else np.asarray(M, float)
        T = s.T if np.linalg.det(M) > 0 else s.T[:, ::-1]
        N = s.N
        if N is not None:
            N = N @ np.linalg.inv(M); N = N / np.linalg.norm(N, axis=1, keepdims=True)
        return Mesh(s.V @ M.T + np.asarray(t, float), T, N, s.A, s.UV)

    def mirror(s): return s.xf(np.diag([-1., 1, 1]))

    def both(s): return join([s.nrm(), s.nrm().mirror()])

    def shade(s, a): m = s.copy(); m.A = m.A * a; return m


def cross2(a, b): return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def join(ms):
    ms = [m.nrm() for m in ms if m is not None and len(m.T)]
    if not ms: return Mesh(np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros((0, 3)))
    o = np.cumsum([0] + [len(m.V) for m in ms])
    uv = None
    if any(m.UV is not None for m in ms):
        uv = np.concatenate([m.UV if m.UV is not None else np.full((len(m.V), 2), np.nan) for m in ms])
    return Mesh(np.concatenate([m.V for m in ms]), np.concatenate([m.T + k for m, k in zip(ms, o)]),
                np.concatenate([m.N for m in ms]), np.concatenate([m.A for m in ms]), uv)


def rot(axis, a):
    c, s = np.cos(a), np.sin(a)
    return np.array({'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]], 'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis], float)


def autonormals(V, T, angle):
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    ar = np.linalg.norm(fn, axis=1)
    ok = ar > 1e-12
    T, fn, ar = T[ok], fn[ok], ar[ok]
    un = fn / ar[:, None]
    m = len(T)
    cv = T.reshape(-1); cf = np.repeat(np.arange(m), 3)
    # corner angles as weights
    e = [V[T[:, (i + 1) % 3]] - V[T[:, i]] for i in range(3)]
    e = [k / np.maximum(np.linalg.norm(k, axis=1, keepdims=True), 1e-12) for k in e]
    w = np.stack([np.arccos(np.clip(-(e[i] * e[i - 1]).sum(1), -1, 1)) for i in range(3)], 1).reshape(-1)
    order = np.argsort(cv, kind='stable'); sv = cv[order]
    cnt = np.bincount(cv, minlength=len(V)); start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
    N = np.zeros((len(cv), 3)); c0 = np.cos(np.radians(angle))
    for j in range(cnt.max()):
        has = cnt[cv] > j
        ci = np.nonzero(has)[0]
        o = order[start[cv[ci]] + j]
        d = (un[cf[ci]] * un[cf[o]]).sum(1) > c0
        ci, o = ci[d], o[d]
        N[ci] += un[cf[o]] * w[o][:, None]
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    key = np.column_stack([cv, np.round(N * 500).astype(np.int64)])
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return V[cv[first]], inv.reshape(-1, 3), N[first], cv[first]


# ---- 2D curves ------------------------------------------------------------------------------
def rpoly(pts, r, n=7):
    """closed polygon with filleted corners; r scalar or per-corner"""
    P = np.asarray(pts, float); k = len(P); r = np.broadcast_to(np.asarray(r, float), (k,))
    out = []
    for i in range(k):
        a, b, c = P[i - 1], P[i], P[(i + 1) % k]
        u, v = a - b, c - b; lu, lv = np.linalg.norm(u), np.linalg.norm(v); u, v = u / lu, v / lv
        ang = np.arccos(np.clip(u @ v, -1, 1))
        if r[i] < 1e-5 or ang > 3.13: out.append(b[None]); continue
        d = min(r[i] / np.tan(ang / 2), .49 * lu, .49 * lv); rr = d * np.tan(ang / 2)
        ctr = b + (u + v) / np.linalg.norm(u + v) * rr / np.sin(ang / 2)
        p0, p1 = b + u * d - ctr, b + v * d - ctr
        a0 = np.arctan2(p0[1], p0[0]); da = (np.arctan2(p1[1], p1[0]) - a0 + np.pi) % (2 * np.pi) - np.pi
        t = a0 + da * np.linspace(0, 1, n)
        out.append(ctr + rr * np.column_stack([np.cos(t), np.sin(t)]))
    return np.concatenate(out)


def spl(pts, n=120, closed=True):
    P = np.asarray(pts, float)
    if closed: P = np.vstack([P, P[:1]])
    t = np.concatenate([[0], np.cumsum(np.sqrt(np.linalg.norm(np.diff(P, axis=0), axis=1)))])
    c = CubicSpline(t, P, bc_type='periodic' if closed else 'natural')
    return c(np.linspace(0, t[-1], n, endpoint=not closed))


def sdf(Q, poly, closed=True):
    """signed distance (negative inside) from points Q[n,2] to a closed polygon"""
    A = np.asarray(poly, float); B = np.roll(A, -1, 0)
    out = np.empty(len(Q))
    for s in range(0, len(Q), 4000):
        q = Q[s:s + 4000, None]
        d = B - A; w = q - A
        t = np.clip((w * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-15), 0, 1)
        dist = np.sqrt((((w - d * t[..., None]) ** 2).sum(-1)).min(1))
        c = (A[:, 1] > q[..., 1]) != (B[:, 1] > q[..., 1])
        with np.errstate(divide='ignore', invalid='ignore'):
            xi = d[:, 0] * (q[..., 1] - A[:, 1]) / np.where(d[:, 1] == 0, 1e-15, d[:, 1]) + A[:, 0]
        ins = (np.where(c, q[..., 0] < xi, False).sum(1) % 2) == 1
        out[s:s + 4000] = np.where(ins, -dist, dist)
    return out


# ---- surface with labels -------------------------------------------------------------------
class Surf:
    """triangle surface that can be cut exactly along the zero line of any scalar function"""
    def __init__(s, V, N, T, nfun=None, proj=None):
        s.V, s.N, s.T = V, N, T; s.L = np.zeros(len(T), int); s.lock = np.abs(V[:, 0]) < 1e-6; s.nfun = nfun; s.proj = proj

    def split(s, fn, snap=.16, keep=None):
        """keep: optional label set; only triangles with those labels should see a crossing (fn must be >0 elsewhere)"""
        f = fn(s.V); f = np.where(np.abs(f) < 1e-7, 0, f)
        for ph in range(2):
            E = np.sort(np.concatenate([s.T[:, [0, 1]], s.T[:, [1, 2]], s.T[:, [2, 0]]]), 1)
            U, inv = np.unique(E, axis=0, return_inverse=True); inv = inv.reshape(3, -1)
            a, b = U[:, 0], U[:, 1]
            cr = f[a] * f[b] < 0
            ci = np.nonzero(cr)[0]
            if not len(ci): return f
            lo = np.zeros(len(ci)); hi = np.ones(len(ci)); fa = f[a[ci]]
            Pa, Pb = s.V[a[ci]], s.V[b[ci]]
            for _ in range(14):
                m = (lo + hi) / 2; fm = fn(Pa + (Pb - Pa) * m[:, None]); same = fm * fa > 0
                lo = np.where(same, m, lo); hi = np.where(same, hi, m)
            t = (lo + hi) / 2
            if ph == 0 and snap > 0:
                ln = np.linalg.norm(Pb - Pa, axis=1)
                cand_v = np.concatenate([a[ci], b[ci]]); cand_t = np.concatenate([t, 1 - t]); L2 = np.concatenate([ln, ln])
                P = Pa + (Pb - Pa) * t[:, None]; P = np.concatenate([P, P])
                ok = (cand_t < snap) & ~s.lock[cand_v]
                cand_v, d, P = cand_v[ok], (cand_t * L2)[ok], P[ok]
                o = np.argsort(-d)  # smallest last wins
                s.V[cand_v[o]] = P[o]; f[cand_v] = 0
                if s.nfun is not None and len(cand_v):
                    u = np.unique(cand_v); s.N[u] = s.nfun(s.V[u])
                    c = np.abs(s.V[u, 0]) < 1e-6; s.N[u[c], 0] = 0
                s.lock[cand_v] = True
                continue
            newV = Pa + (Pb - Pa) * t[:, None]
            nid = np.full(len(U), -1); nid[ci] = len(s.V) + np.arange(len(ci))
            nN = s.nfun(newV) if s.nfun is not None else s.N[a[ci]] * (1 - t[:, None]) + s.N[b[ci]] * t[:, None]
            nN = nN / np.maximum(np.linalg.norm(nN, axis=1, keepdims=True), 1e-12)
            s.lock[f == 0] = True
            s.V = np.concatenate([s.V, newV]); s.N = np.concatenate([s.N, nN]); f = np.concatenate([f, np.zeros(len(ci))])
            s.lock = np.concatenate([s.lock, np.ones(len(ci), bool)])
            e = nid[inv].T  # per tri: edge01, edge12, edge20
            k = (e >= 0).sum(1)
            T, L = s.T, s.L
            oT, oL = [T[k == 0]], [L[k == 0]]
            i1 = np.nonzero(k == 1)[0]
            if len(i1):
                w = np.argmax(e[i1] >= 0, 1); q = T[i1]; r = np.arange(len(i1))
                A, B, C, X = q[r, w], q[r, (w + 1) % 3], q[r, (w + 2) % 3], e[i1][r, w]
                oT += [np.stack([A, X, C], 1), np.stack([X, B, C], 1)]; oL += [L[i1], L[i1]]
            i2 = np.nonzero(k >= 2)[0]
            if len(i2):
                w = np.argmin(e[i2] >= 0, 1); q = T[i2]; r = np.arange(len(i2))   # uncut edge w -> apex is w+2
                A, B, C = q[r, w], q[r, (w + 1) % 3], q[r, (w + 2) % 3]
                X, Y = e[i2][r, (w + 1) % 3], e[i2][r, (w + 2) % 3]              # on BC and CA
                oT.append(np.stack([X, C, Y], 1))
                d1 = np.linalg.norm(s.V[A] - s.V[X], axis=1) < np.linalg.norm(s.V[B] - s.V[Y], axis=1)
                oT.append(np.where(d1[:, None], np.stack([A, B, X], 1), np.stack([A, B, Y], 1)))
                oT.append(np.where(d1[:, None], np.stack([A, X, Y], 1), np.stack([B, X, Y], 1)))
                oL += [L[i2]] * 3
            s.T = np.concatenate(oT); s.L = np.concatenate(oL)
            return f
        return f

    def refine(s, zone, h, it=4, only=None):
        """split edges longer than h while zone(midpoint) < 0, conforming; new points land on the true surface"""
        for _ in range(it):
            E = np.sort(np.concatenate([s.T[:, [0, 1]], s.T[:, [1, 2]], s.T[:, [2, 0]]]), 1)
            U, inv = np.unique(E, axis=0, return_inverse=True); inv = inv.reshape(3, -1)
            mid = (s.V[U[:, 0]] + s.V[U[:, 1]]) / 2; ln = np.linalg.norm(s.V[U[:, 0]] - s.V[U[:, 1]], axis=1)
            flag = np.zeros(len(U), bool); w = np.nonzero(ln > h * 1.35)[0]
            if len(w): flag[w] = zone(mid[w]) < 0
            if not flag.any(): break
            # also split the longest edge of any triangle touched, which keeps triangles well shaped
            for _ in range(6):
                L3 = ln[inv]; longest = inv[np.argmax(L3, 0), np.arange(inv.shape[1])]; hit = flag[inv].any(0)
                n0 = flag.sum(); flag[longest[hit]] = True
                if flag.sum() == n0: break
            ci = np.nonzero(flag)[0]; nid = np.full(len(U), -1); nid[ci] = len(s.V) + np.arange(len(ci))
            newV = mid[ci]; onc = (np.abs(s.V[U[ci, 0], 0]) < 1e-6) & (np.abs(s.V[U[ci, 1], 0]) < 1e-6)
            if s.proj is not None: newV = s.proj(newV); newV[onc, 0] = 0
            nN = s.nfun(newV); nN[onc, 0] = 0; nN /= np.linalg.norm(nN, axis=1, keepdims=True)
            s.V = np.concatenate([s.V, newV]); s.N = np.concatenate([s.N, nN]); s.lock = np.concatenate([s.lock, onc])
            e = nid[inv].T; k = (e >= 0).sum(1); T, L = s.T, s.L
            oT, oL = [T[k == 0]], [L[k == 0]]
            i = np.nonzero(k == 1)[0]
            if len(i):
                w = np.argmax(e[i] >= 0, 1); q = T[i]; r = np.arange(len(i))
                A, B, C, X = q[r, w], q[r, (w + 1) % 3], q[r, (w + 2) % 3], e[i][r, w]
                oT += [np.stack([A, X, C], 1), np.stack([X, B, C], 1)]; oL += [L[i]] * 2
            i = np.nonzero(k == 2)[0]
            if len(i):
                w = np.argmin(e[i] >= 0, 1); q = T[i]; r = np.arange(len(i))
                A, B, C = q[r, w], q[r, (w + 1) % 3], q[r, (w + 2) % 3]; X, Y = e[i][r, (w + 1) % 3], e[i][r, (w + 2) % 3]
                d1 = np.linalg.norm(s.V[A] - s.V[X], axis=1) < np.linalg.norm(s.V[B] - s.V[Y], axis=1)
                oT += [np.stack([X, C, Y], 1), np.where(d1[:, None], np.stack([A, B, X], 1), np.stack([A, B, Y], 1)),
                       np.where(d1[:, None], np.stack([A, X, Y], 1), np.stack([B, X, Y], 1))]; oL += [L[i]] * 3
            i = np.nonzero(k == 3)[0]
            if len(i):
                q, x = T[i], e[i]
                oT += [np.stack([q[:, 0], x[:, 0], x[:, 2]], 1), np.stack([x[:, 0], q[:, 1], x[:, 1]], 1),
                       np.stack([x[:, 2], x[:, 1], q[:, 2]], 1), x.copy()]; oL += [L[i]] * 4
            s.T = np.concatenate(oT); s.L = np.concatenate(oL)

    def cut(s, fn, label, only=(0,), snap=.16):
        f = s.split(fn, snap); c = f[s.T].sum(1)
        m = (c < 0) & np.isin(s.L, only)
        s.L[m] = label
        return m

    def sub(s, label):
        T = s.T[np.isin(s.L, label)]
        u, inv = np.unique(T, return_inverse=True)
        m = Mesh(s.V[u], inv.reshape(-1, 3), s.N[u]); m.src = u
        return m


def boundary_loops(T):
    """directed boundary edges chained into loops / open chains (vertex index lists), triangle winding kept"""
    E = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    key = E[:, 0] * (E.max() + 1) + E[:, 1]; rkey = E[:, 1] * (E.max() + 1) + E[:, 0]
    B = E[~np.isin(key, rkey)]
    nxt = {}
    for a, b in B.tolist(): nxt.setdefault(a, []).append(b)
    starts = set(B[:, 0].tolist()) - set(B[:, 1].tolist())
    loops = []
    while nxt:
        a = next((q for q in starts if q in nxt), None)
        if a is None: a = next(iter(nxt))
        lp = [a]
        while lp[-1] in nxt:
            c = lp[-1]; b = nxt[c].pop()
            if not nxt[c]: del nxt[c]
            lp.append(b)
            if b == lp[0]: break
        starts.discard(a); loops.append(np.array(lp))
    return loops


def sink(patch, off, angle=38, skip=None):
    """push a surface patch inward: returns (floor mesh, wall mesh). off: [n,3] vectors or scalar depth along -N"""
    off = -patch.N * np.broadcast_to(np.asarray(off, float), (len(patch.V),))[:, None] if np.ndim(off) < 2 else off
    fl = Mesh(patch.V + off, patch.T).smooth(angle)
    ws = []
    for lp in boundary_loops(patch.T):
        P = patch.V[lp]
        if skip is not None:
            pass
        n = len(lp)
        V = np.concatenate([P, P + off[lp]])
        i = np.arange(n - 1)
        if skip is not None: i = i[~(skip(P[:-1]) & skip(P[1:]))]
        if not len(i): continue
        T = np.concatenate([np.stack([i, i + 1, i + 1 + n], 1), np.stack([i, i + 1 + n, i + n], 1)])
        if (lp[0] == lp[-1]):
            T = np.where(T == n - 1, 0, T); T = np.where(T == 2 * n - 1, n, T)
        ws.append(Mesh(V, T).smooth(angle))
    return fl, join(ws)


# ---- solids --------------------------------------------------------------------------------
def loft(S, closed=True, cap=(False, False), angle=35, uv=None):
    """S [n sections, m points, 3]"""
    S = np.asarray(S, float); n, m = S.shape[:2]
    i, j = np.meshgrid(np.arange(n - 1), np.arange(m if closed else m - 1), indexing='ij'); i, j = i.ravel(), j.ravel()
    j2 = (j + 1) % m
    a, b, c, d = i * m + j, i * m + j2, (i + 1) * m + j2, (i + 1) * m + j
    T = [np.stack([a, b, c], 1), np.stack([a, c, d], 1)]
    V = S.reshape(-1, 3)
    for w, on in enumerate(cap):
        if not on: continue
        k = 0 if w == 0 else n - 1
        P = S[k]; t = tri_poly(P)
        T.append((t[:, ::-1] if w == 0 else t) + k * m)
    M = Mesh(V, np.concatenate(T))
    return M.smooth(angle) if angle else M


def tri_poly(P):
    """triangulate a nearly planar 3D polygon, winding following the point order"""
    c = P.mean(0); nn = np.zeros(3)
    Q = np.roll(P, -1, 0); nn = np.cross(P - c, Q - c).sum(0); nn /= max(np.linalg.norm(nn), 1e-12)
    u = np.cross(nn, [0, 0, 1.] if abs(nn[2]) < .9 else [1., 0, 0]); u /= np.linalg.norm(u); v = np.cross(nn, u)
    p2 = np.column_stack([(P - c) @ u, (P - c) @ v]).astype(np.float32)
    t = earcut.triangulate_float32(p2, np.array([len(p2)], np.uint32)).reshape(-1, 3).astype(np.int64)
    a = cross2(p2[t[:, 1]] - p2[t[:, 0]], p2[t[:, 2]] - p2[t[:, 0]])
    return np.where((a < 0)[:, None], t[:, ::-1], t)


def revolve(prof, n=64, axis='x', angle=35, close=False):
    """profile [(along axis, radius)], revolved about the axis; outward for profiles running toward +axis"""
    p = np.asarray(prof, float); a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    S = np.stack([np.repeat(p[:, :1], n, 1), p[:, 1:2] * np.cos(a), p[:, 1:2] * np.sin(a)], -1)
    if close: S = np.concatenate([S, S[:1]])
    m = loft(S, True, angle=angle).flip()
    if axis == 'y': m = m.xf(rot('z', np.pi / 2))
    if axis == 'z': m = m.xf(rot('y', -np.pi / 2))
    return m


def prism(poly, h, bevel=0., nb=2, angle=35, both=True):
    """polygon in local XY extruded to z in [0,h] with rounded top (and bottom) edges"""
    P = np.asarray(poly, float)
    if ((np.roll(P, -1, 0) - P)[:, 0] * (np.roll(P, -1, 0) + P)[:, 1]).sum() > 0: P = P[::-1]
    rings = []
    if bevel > 0:
        from shapely.geometry import Polygon
        e = np.roll(P, -1, 0) - P; e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
        no = np.column_stack([e[:, 1], -e[:, 0]]); vn = no + np.roll(no, 1, 0)
        vn /= np.maximum((vn * no).sum(1, keepdims=True), .35)
        q = np.linspace(0, np.pi / 2, nb + 1)
        lo = [(P - vn * bevel * (1 - np.sin(t)), bevel * (1 - np.cos(t))) for t in q] if both else [(P, 0)]
        hi = [(P - vn * bevel * (1 - np.cos(t)), h - bevel * (1 - np.sin(t))) for t in q]
        rings = lo + hi
    else: rings = [(P, 0), (P, h)]
    S = np.stack([np.column_stack([r, np.full(len(r), z)]) for r, z in rings])
    return loft(S, True, (True, True), angle)


def box(cx, cy, cz, sx, sy, sz, b=.004, nb=2, angle=35):
    m = prism([(-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)], sz, min(b, sx * .45, sy * .45, sz * .45), nb, angle)
    return m.xf(t=(cx, cy, cz - sz / 2))


def frames(P, up=(0, 0, 1)):
    P = np.asarray(P, float); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
    up = np.broadcast_to(np.asarray(up, float), P.shape)
    s = np.cross(t, up); s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9)
    return t, s, np.cross(s, t)


def sweep(path, sec, up=(0, 0, 1), scale=None, closed=False, cap=True, angle=35):
    """section (u: side, v: up) swept along a path"""
    P = np.asarray(path, float); t, s, u = frames(np.vstack([P[-1], P, P[0]]) if closed else P, up)
    if closed: t, s, u = t[1:-1], s[1:-1], u[1:-1]
    sec = np.asarray(sec, float)
    sc = np.ones(len(P)) if scale is None else np.asarray(scale, float)
    sc = sc[:, None, None] if sc.ndim == 1 else sc[:, None, :]
    q = np.broadcast_to(sec[None], (len(P),) + sec.shape) * sc
    S = P[:, None] + s[:, None] * q[..., :1] + u[:, None] * q[..., 1:]
    if closed: S = np.concatenate([S, S[:1]])
    m = loft(S, True, (cap and not closed,) * 2, None)
    # orientation: make sure it faces outward
    c = S.mean(1); T = m.T; k = np.minimum(T.min(1) // len(sec), len(S) - 1)
    fn = np.cross(m.V[T[:, 1]] - m.V[T[:, 0]], m.V[T[:, 2]] - m.V[T[:, 0]])
    if (fn * (m.V[T].mean(1) - c[k])).sum() < 0: m = Mesh(m.V, T[:, ::-1])
    return m.smooth(angle)


def circ(r, n=10, r2=None):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.column_stack([r * np.cos(a), (r2 or r) * np.sin(a)])


def tube(path, r, n=8, **k): return sweep(path, circ(r, n), **k)


def orient_out(m, c=None):
    """flip a closed solid if its signed volume is negative"""
    V, T = m.V, m.T
    vol = (V[T[:, 0]] * np.cross(V[T[:, 1]], V[T[:, 2]])).sum()
    return m if vol > 0 else m.flip()
