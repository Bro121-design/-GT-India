"""Ambient occlusion by ray casting (Embree) into the per-vertex shade, exported as COLOR_0."""
import numpy as np
from embreex import rtcore_scene as rs
from embreex.mesh_construction import TriangleMesh


def scene(ms):
    s = rs.EmbreeScene(); o = 0; V, T = [], []
    for m in ms: V.append(m.V); T.append(m.T + o); o += len(m.V)
    TriangleMesh(s, np.concatenate(V).astype(np.float32), np.concatenate(T).astype(np.int32)); return s


def dirs(n):
    i = np.arange(n) + .5; r = np.sqrt(i / n); p = np.pi * (1 + 5 ** .5) * i
    return np.column_stack([r * np.cos(p), r * np.sin(p), np.sqrt(1 - i / n)])


def occl(sc, V, N, n, far):
    D = dirs(n); a = np.where(np.abs(N[:, :1]) > .8, [[0, 1., 0]], [[1., 0, 0]]); t = np.cross(N, a); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9); b = np.cross(N, t)
    acc = np.zeros(len(V)); O = (V + N * .004).astype(np.float32)
    for d in D:
        w = (t * d[0] + b * d[1] + N * d[2]).astype(np.float32)
        h = sc.run(O, w, query='DISTANCE', dists=np.full(len(O), far, np.float32)) if False else sc.run(O, w, query='DISTANCE')
        acc += np.where(h < far, (1 - h / far) ** .7, 0)
    return acc / n


def relax(m, o, it):
    """average over neighbours that share a position and roughly a normal, so no sampling grain is left"""
    key = np.column_stack([np.round(m.V * 5e4), np.round(m.N * 4)]).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.reshape(-1); n = inv.max() + 1
    T = inv[m.T]; E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); a, b = E[:, 0], E[:, 1]
    v = np.bincount(inv, o, n) / np.bincount(inv, minlength=n); deg = np.bincount(a, minlength=n) + np.bincount(b, minlength=n) + 1.
    for _ in range(it): v = (v + np.bincount(a, v[b], n) + np.bincount(b, v[a], n)) / deg
    return v[inv]


def bake(M, origin, n, lod=False):
    from meshlib import Mesh
    wheels = {k for k in M if k.startswith(('wheel_', 'caliper_'))}
    g = Mesh([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [(0, 1, 2), (0, 2, 3)])
    solid = lambda k: k not in ('glass', 'lens', 'lens_red')
    car = scene([m for nd, mm in M.items() for k, m in mm.items() if solid(k)] + [g])
    for nd, mm in M.items():
        own = scene([m for k, m in mm.items()]) if nd in wheels else car
        for k, m in mm.items():
            if k in ('glass', 'lens', 'lens_red', 'headlight', 'taillight', 'drl', 'brakelight', 'reverse', 'indicator'): m.A[:] = 1.; continue
            o = occl(own, m.V, m.N, n, .30 if nd in wheels else .75)
            o = relax(m, o, 6 if k in ('paint', 'glass_dark', 'carbon') else 2)
            lo = .40 if k in ('carbon', 'titanium') else .06 if k in ('underbody', 'trim') else .22 if k in ('paint', 'decal') else .30 if nd in ('body_interior', 'steering_wheel') else .10
            m.A = np.clip(m.A * (lo + (1 - lo) * np.clip(1 - o * 1.05, 0, 1) ** 1.25), .02, 1)
