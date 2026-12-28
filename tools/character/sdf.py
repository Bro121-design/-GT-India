"""Small signed-distance sculpting kit: shapes, soft blends, and a mesher.

Every shape is a function of an (N, 3) float32 array that returns N distances.
"""
import numpy as np
from skimage.measure import marching_cubes

from concurrent.futures import ThreadPoolExecutor

F = np.float32
POOL = ThreadPoolExecutor(4)


def par(f, p, n=120000):
    """Evaluate a field in chunks on all cores."""
    if len(p) <= n:
        return f(p)
    return np.concatenate(list(POOL.map(f, [p[i:i + n] for i in range(0, len(p), n)])))


def v(*a):
    return np.array(a, F)


def ell(p, c, r):
    """Ellipsoid (good approximation of the distance near the surface)."""
    q = p - v(*c)
    r = v(*r)
    k0 = np.linalg.norm(q / r, axis=1)
    k1 = np.linalg.norm(q / (r * r), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def sph(p, c, r):
    return np.linalg.norm(p - v(*c), axis=1) - r


def cone(p, a, b, ra, rb):
    """Capsule whose radius runs from ra to rb."""
    a, b = v(*a), v(*b)
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)


def box(p, c, h, r=0.0):
    q = np.abs(p - v(*c)) - (v(*h) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - r


def rot(p, c, ax, deg):
    """Rotate the sample points about c, i.e. the shape by +deg."""
    t = -np.radians(deg)
    x, y, z = np.array(ax, float) / np.linalg.norm(ax)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    R = np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * K @ K
    return ((p - v(*c)) @ R.T + np.array(c)).astype(F)


def su(a, b, k):
    """Smooth union."""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * h * k / 6


def ss(a, b, k):
    """Smooth subtraction of b from a."""
    return -su(-a, b, k)


def si(a, b, k):
    return -su(-a, -b, k)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def gauss(x, s):
    return np.exp(-(x / s) ** 2)


def mirror(p):
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    return q


def grad(f, p, e):
    g = np.empty_like(p)
    for i in range(3):
        d = np.zeros(3, F)
        d[i] = e
        g[:, i] = par(f, p + d) - par(f, p - d)
    n = np.linalg.norm(g, axis=1, keepdims=True)
    return g / np.maximum(n, 1e-9), n[:, 0] / (2 * e)


def project(f, p, e, it=3):
    for _ in range(it):
        n, m = grad(f, p, e)
        d = par(f, p) / np.maximum(m, 0.3)
        p = p - n * np.clip(d, -2 * e, 2 * e)[:, None]
    return p.astype(F)


def mesh(f, lo, hi, h, B=8):
    """Mesh f=0 inside the box lo..hi with cells of size h (sparse blocks)."""
    lo, hi = np.array(lo, F), np.array(hi, F)
    n = (np.ceil((hi - lo) / h / B).astype(int)) * B + 1
    cn = (n - 1) // B
    ax = [lo[i] + (np.arange(cn[i]) + .5) * B * h for i in range(3)]
    C = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3).astype(F)
    dc = par(f, C)
    vol = np.repeat(np.repeat(np.repeat(dc.reshape(cn), B, 0), B, 1), B, 2)
    vol = np.pad(vol, ((0, 1),) * 3, mode='edge').astype(F)
    near = np.argwhere(np.abs(dc.reshape(cn)) < B * h * 1.6)
    g = np.stack(np.meshgrid(*[np.arange(B + 1)] * 3, indexing='ij'), -1).reshape(-1, 3)
    for s in range(0, len(near), 4000):
        idx = (near[s:s + 4000, None] * B + g[None]).reshape(-1, 3)
        d = par(f, (lo + idx * h).astype(F))
        vol[idx[:, 0], idx[:, 1], idx[:, 2]] = d
    V, T, _, _ = marching_cubes(vol, 0.0, spacing=(h,) * 3)
    V = (V + lo).astype(F)
    V = project(f, V, h * .5)
    return V, T[:, ::-1].copy()


def noise(p, freq, seed=0):
    """Cheap smooth value noise in -1..1."""
    r = np.random.RandomState(seed)
    out = np.zeros(len(p), F)
    for _ in range(6):
        k = r.normal(size=3)
        k = k / np.linalg.norm(k) * freq * r.uniform(.6, 1.5)
        out += np.sin(p @ k.astype(F) + r.uniform(0, 6.28))
    return out / 3.2
