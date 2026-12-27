"""Small 2x2 twill carbon weave, written next to the scripts and embedded in the GLB."""
import numpy as np, os
from PIL import Image
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'carbon.png')
TILE = .032   # metres covered by the texture


def make():
    grain()
    n = 256; c = 8; s = n // c; y, x = np.mgrid[:n, :n]; i, j = x // s, y // s
    warp = ((i + j) % 4) < 2; fx, fy = (x % s) / s - .5, (y % s) / s - .5
    r = np.where(warp, fx, fy); l = np.where(warp, fy, fx)
    v = np.where(warp, .62, .40) * (1 - 1.5 * r ** 2) * (1 - .5 * l ** 2) + .035 * np.sin((np.where(warp, x, y)) * 2 * np.pi / 6)
    g = np.clip(v * 92, 0, 255).astype(np.uint8); Image.fromarray(np.dstack([g, g, (g * 1.04).clip(0, 255).astype(np.uint8)])).save(OUT, optimize=True)
    import bpy; im = bpy.data.images.load(OUT); return {'carbon': im}


def grain():
    """fine moulded-plastic grain as a tileable normal map (30 mm tile)"""
    from scipy.ndimage import gaussian_filter
    r = np.random.default_rng(4); n = 128; h = sum(a * (lambda q: q / q.std())(gaussian_filter(r.normal(size=(n, n)), s, mode='wrap')) for s, a in ((1.2, 1.), (2.6, .7)))
    gx, gy = np.roll(h, -1, 1) - np.roll(h, 1, 1), np.roll(h, -1, 0) - np.roll(h, 1, 0); k = .16
    N = np.dstack([-gx * k, -gy * k, np.ones_like(h)]); N /= np.linalg.norm(N, axis=2, keepdims=True)
    Image.fromarray(((N * .5 + .5) * 255).round().astype(np.uint8)).save(OUT.replace('carbon.png', 'grain.png'), optimize=True)


def box_uv(m):
    from meshlib import Mesh
    f = np.abs(np.cross(m.V[m.T[:, 1]] - m.V[m.T[:, 0]], m.V[m.T[:, 2]] - m.V[m.T[:, 0]])); ax = f.argmax(1)
    key = m.T * 3 + ax[:, None]; u, inv = np.unique(key, return_inverse=True); v, a = u // 3, u % 3
    p = m.V[v] / TILE; uv = np.where((a == 0)[:, None], p[:, [1, 2]], np.where((a == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]]))
    return Mesh(m.V[v], inv.reshape(-1, 3), m.N[v], m.A[v], uv)
