"""Cabin mesh kit: placed parts with a packed material per vertex, light bake, and a direct quantised GLB writer."""
import numpy as np, json, struct
from meshlib import *

UV0, UVR = 4., 16.          # uv in metres, stored as (uv + 4) / 16
#        base colour (linear)   layer  rough metal glow uv-scale
M = {
    'leather': ((.0215, .0215, .0230), 1, .60, 0, 0, 1), 'leather2': ((.034, .034, .036), 1, .58, 0, 0, 1),
    'suede': ((.027, .0275, .030), 2, .96, 0, 0, 1), 'suede2': ((.043, .044, .047), 2, .96, 0, 0, 1), 'perf': ((.024, .024, .0255), 5, .62, 0, 0, 1),
    'plastic': ((.0165, .0165, .0175), 0, .60, 0, 0, 1), 'soft': ((.025, .025, .0265), 0, .78, 0, 0, 1.6), 'hole': ((.003, .003, .003), 0, .9, 0, 0, 0),
    'gloss': ((.0045, .0045, .005), 0, .13, 0, 0, 0), 'btn': ((.0125, .0125, .0135), 0, .42, 0, 0, 0), 'btn2': ((.030, .030, .032), 0, .38, 0, 0, 0),
    'carbon': ((.075, .077, .082), 3, .30, .15, 0, 1), 'carbon2': ((.05, .051, .054), 3, .45, .1, 0, 1), 'alu': ((.40, .40, .41), 4, .34, 1, 0, 1), 'gun': ((.115, .118, .125), 4, .36, 1, 0, 1),
    'chrome': ((.60, .60, .61), 0, .14, 1, 0, 0), 'red': ((.36, .012, .010), 0, .40, 0, 0, 0), 'yellow': ((.72, .40, .012), 0, .45, 0, 0, 0), 'blue': ((.03, .16, .42), 0, .4, 0, 0, 0),
    'roof': ((.092, .092, .094), 2, .97, 0, 0, 1), 'plain': ((.0165, .0165, .0175), 0, .55, 0, 0, 0),
    'thread': ((.52, .055, .045), 6, .78, 0, 0, 1), 'thread2': ((.36, .365, .38), 6, .78, 0, 0, 1), 'web': ((.40, .014, .012), 7, .72, 0, 0, 1), 'webk': ((.03, .03, .031), 7, .75, 0, 0, 1),
    'carpet': ((.020, .020, .0215), 2, .98, 0, 0, 3), 'mat': ((.030, .030, .032), 2, .98, 0, 0, 2.2), 'rubber': ((.014, .014, .014), 0, .85, 0, 0, 0), 'cage': ((.23, .235, .245), 0, .38, .55, 0, 0),
    'amb': ((.62, .030, .018), 0, .5, 0, 1, 0), 'ambw': ((.55, .55, .52), 0, .5, 0, .8, .1), 'lamp': ((.75, .75, .72), 0, .35, 0, .25, 0),
    'clay': ((.30, .105, .045), 2, .9, 0, 0, 1), 'enamel': ((.58, .57, .54), 0, .30, 0, 0, 0), 'wood': ((.14, .055, .02), 4, .5, 0, 0, 1),
    'gold': ((.62, .36, .08), 0, .30, .9, 0, 0), 'silkm': ((.42, .010, .10), 4, .55, 0, 0, 2), 'silkt': ((.010, .20, .17), 4, .55, 0, 0, 2), 'silky': ((.66, .33, .02), 4, .55, 0, 0, 2),
    'print': ((1, 1, 1), 0, .35, 0, 1, 1), 'printm': ((1, 1, 1), 0, .55, 0, 0, 1), 'mirror': ((1, 1, 1), 0, .05, 1, 0, 1), 'screen': ((1, 1, 1), 0, .2, 0, 1, 1),
}


def nz(v): v = np.asarray(v, float); return v / np.linalg.norm(v, axis=-1, keepdims=True)


class Frame:
    """a tilted panel: local x right, y up, z out of the panel"""
    def __init__(s, o, out=(0, -1, 0), up=(0, 0, 1)):
        s.o = np.asarray(o, float); z = nz(out); x = nz(np.cross(up, z)); s.M = np.column_stack([x, np.cross(z, x), z])
    def __call__(s, m, x=0, y=0, z=0): return m.xf(s.M, s.o + s.M @ np.array([x, y, z], float))
    def pt(s, *p): return s.o + s.M @ np.array(p, float)
    def sub(s, x, y, z=0, out=None, up=(0, 1, 0)):
        f = Frame((0, 0, 0)); f.o = s.pt(x, y, z); f.M = s.M if out is None else s.M @ Frame((0, 0, 0), out, up).M; return f


def boxuv(m, sc=1., off=0.):
    f = np.abs(np.cross(m.V[m.T[:, 1]] - m.V[m.T[:, 0]], m.V[m.T[:, 2]] - m.V[m.T[:, 0]])); ax = f.argmax(1)
    key = m.T * 3 + ax[:, None]; u, inv = np.unique(key, return_inverse=True); v, a = u // 3, u % 3; p = m.V[v]
    uv = np.where((a == 0)[:, None], p[:, [1, 2]], np.where((a == 1)[:, None], p[:, [0, 2]], p[:, [0, 1]])) * sc + off
    return Mesh(m.V[v], inv.reshape(-1, 3), m.N[v], m.A[v], uv)


class Cab:
    def __init__(s): s.p = {}; s.frame = {}; s.at = None
    def add(s, node, mat, *ms, at=None, uvoff=0.):
        b, la, ro, me, gl, sc = M[mat]
        for m in ms:
            if m is None or not len(m.T): continue
            m = m.nrm(); m = m if m.UV is not None else boxuv(m, sc, uvoff)
            if at is not None: m = at(m)
            n = len(m.V); s.p.setdefault(node, []).append((m, np.tile(b, (n, 1)), np.tile([la * 16 / 255 + .0001, ro, me, gl], (n, 1))))
    def node(s, name, fr): s.frame[name] = fr


# ---- shapes ----------------------------------------------------------------------------------
def rr(w, h, r, n=4): return rpoly([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, n)


def inset(P, d):
    from shapely.geometry import Polygon
    P = np.asarray(P, float); a = (P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum(); P = P if a > 0 else P[::-1]
    e = nz(np.roll(P, -1, 0) - P); no = np.column_stack([e[:, 1], -e[:, 0]]); vn = no + np.roll(no, 1, 0); vn /= np.maximum((vn * no).sum(1, keepdims=True), .35); return P - vn * d


def slab(P, h, b=.0012, nb=1, z=0., angle=40, dome=0.):
    """bevelled plate standing on z, no underside (never seen)"""
    P = inset(P, 0); q = np.linspace(0, np.pi / 2, nb + 1); S = [np.column_stack([P, np.full(len(P), z)])]
    for t in q: S.append(np.column_stack([inset(P, b * (1 - np.cos(t))), np.full(len(P), z + h - b * (1 - np.sin(t)))]))
    if dome:
        c = S[-1].mean(0); S.append(c + (S[-1] - c) * [.6, .6, 1] + [0, 0, dome * .75]); S.append(c + (S[-1] - c) * [.35, .35, 1] + [0, 0, dome * .25])
    return loft(np.stack(S), True, (False, True), angle)


def ringframe(P, w, h, deep, b=.0012, angle=40):
    """raised frame around an opening: outer edge -> top -> inner edge -> down into the hole"""
    P = inset(P, 0); L = [(0, 0), (0, h - b), (b, h), (w - b, h), (w, h - b), (w, -deep)]
    return loft(np.stack([np.column_stack([inset(P, d), np.full(len(P), z)]) for d, z in L]), True, angle=angle)


def plate(P, z=0.):
    P = inset(P, 0); V = np.column_stack([P, np.full(len(P), z)]); return Mesh(V, tri_poly(V)).smooth()


def knob(r, h, ribs=0, dome=.0008, n=28, r2=None, b=.0014):
    """turned knob on +z, optional knurling"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); k = 1 + (.035 * np.sign(np.sin(a * ribs + .785)) if ribs else 0); r2 = r2 or r * .94; S = []
    for rad, z, g in ((r, 0, k), (r2, h - b, k), (r2 - b, h, 1 + 0 * a), (r2 * .55, h + dome * .7, 1 + 0 * a)): S.append(np.column_stack([rad * g * np.cos(a), rad * g * np.sin(a), np.full(n, z)]))
    return loft(np.stack(S), True, (False, True), 40)


def turned(prof, n=28, angle=35):
    """profile [(radius, z)] about local z"""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); m = loft(np.stack([np.column_stack([r * np.cos(a), r * np.sin(a), np.full(n, z)]) for r, z in prof]), True, angle=angle); return m


class Sheet:
    """grid surface with metre uv; rows i, columns j"""
    def __init__(s, G, out=None, angle=50, sc=1.):
        G = np.asarray(G, float); s.G = G; n, m = G.shape[:2]
        u = np.concatenate([np.zeros((1, m)), np.cumsum(np.linalg.norm(np.diff(G, axis=0), axis=2), 0)]); v = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)
        u = u.mean(1)[:, None] + 0 * u; v = v - v[:, m // 2:m // 2 + 1]
        a = loft(G, False, angle=None); a.UV = np.stack([u, v], -1).reshape(-1, 2) * sc; a = a.smooth(angle); s.sg = 1
        if out is not None and (a.N * np.asarray(out, float)).sum(1).mean() < 0: a = a.flip(); s.sg = -1
        s.m = a; gu = np.gradient(G, axis=0) if n > 2 else np.gradient(G, axis=0, edge_order=1); gv = np.gradient(G, axis=1); N = np.cross(gv, gu); N = nz(np.where(np.linalg.norm(N, axis=2, keepdims=True) < 1e-12, [0, 0, 1.], N))
        if out is not None and (N * np.asarray(out, float)).sum(2).mean() < 0: N = -N
        s.N = N
    def rowpath(s, j, i0=0, i1=None):
        """path along rows at fractional column j"""
        a = int(np.floor(j)); a = min(a, s.G.shape[1] - 2); f = j - a; sl = slice(i0, i1); return s.G[sl, a] * (1 - f) + s.G[sl, a + 1] * f, nz(s.N[sl, a] * (1 - f) + s.N[sl, a + 1] * f)
    def colpath(s, i, j0=0, j1=None):
        a = int(np.floor(i)); a = min(a, s.G.shape[0] - 2); f = i - a; sl = slice(j0, j1); return s.G[a, sl] * (1 - f) + s.G[a + 1, sl] * f, nz(s.N[a, sl] * (1 - f) + s.N[a + 1, sl] * f)
    def tris(s, keep):
        """sub mesh by a test on the triangle centre"""
        c = s.m.V[s.m.T].mean(1); T = s.m.T[keep(c)]
        if not len(T): return None
        q, inv = np.unique(T, return_inverse=True); return Mesh(s.m.V[q], inv.reshape(-1, 3), s.m.N[q], s.m.A[q], s.m.UV[q])


def ribbon(path, normal, w=.013, lift=.0007, half=0, vs=(0., .064), us=4., off=0., angle=None):
    """flat strip on a surface. Default uv = double stitched seam; half=1: a single row"""
    P = np.asarray(path, float); N = np.broadcast_to(nz(normal), P.shape); t = nz(np.gradient(P, axis=0)); s = nz(np.cross(t, N)); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]) * us
    if half: vs = (.030, .064); w = w * .5
    P = P + s * off; G = np.stack([P - s * w / 2 + N * lift * .25, P + N * lift, P + s * w / 2 + N * lift * .25], 1); m = loft(G, False, angle=None)
    m.UV = np.stack([np.repeat(L[:, None], 3, 1), np.broadcast_to([vs[0], sum(vs) / 2, vs[1]], (len(P), 3))], -1).reshape(-1, 2); m.N = nz(np.stack([N - s * .25, N, N + s * .25], 1)).reshape(-1, 3)
    f = np.cross(m.V[m.T[:, 1]] - m.V[m.T[:, 0]], m.V[m.T[:, 2]] - m.V[m.T[:, 0]]); return m if (f * m.N[m.T[:, 0]]).sum() > 0 else Mesh(m.V, m.T[:, ::-1], m.N, m.A, m.UV)


def tubeuv(path, r, n=8, up=(0, 0, 1), closed=False, cap=True, r2=None, sc=1.):
    m = sweep(path, circ(r, n, r2), up=up, closed=closed, cap=cap, angle=50); return m


# ---- light bake ------------------------------------------------------------------------------
def bake(cab, extra, rays=220, skip=('screen',)):
    """per vertex share of the outside light that comes in through the glass (cosine weighted), plus one soft bounce"""
    import ao
    world = {k: [q[0] for q in v] for k, v in cab.p.items()}; occ = [m for k, v in world.items() if 'print' not in k and k not in skip for m in v] + extra
    sc = ao.scene(occ); D = ao.dirs(rays); out = {}
    for k, ms in world.items():
        m = Mesh(np.concatenate([q.V for q in ms]), np.concatenate([q.T + o for q, o in zip(ms, np.cumsum([0] + [len(q.V) for q in ms[:-1]]))]), np.concatenate([q.N for q in ms])); N = m.N
        a = np.where(np.abs(N[:, :1]) > .8, [[0, 1., 0]], [[1., 0, 0]]); t = nz(np.cross(N, a)); b = np.cross(N, t); O = (m.V + N * .0025).astype(np.float32); acc = np.zeros(len(N)); near = np.zeros(len(N))
        for d in D:
            w = t * d[0] + b * d[1] + N * d[2]; h = sc.run(O, w.astype(np.float32), query='DISTANCE'); acc += np.where(h > 3.2, np.where(w[:, 2] > -.12, 1., .35), 0); near += np.where(h < .30, (1 - h / .30) ** .8, 0)
        v = acc / rays; n_ = 1 - near / rays; v = np.clip(1.55 * v ** .72, 0, 1) * (.35 + .65 * n_) + .055 * n_ ** 2; o = ao.relax(m, v, 2); out[k] = np.clip(o, .012, 1)
    return out


# ---- GLB -------------------------------------------------------------------------------------
def write_glb(path, cab, vis, images, mats, empties, meta):
    """one primitive per node, positions u16, normals i8, uv u16, packed colour + material u8. Only KHR_mesh_quantization."""
    bufs, views, acc, meshes, nodes, B = [], [], [], [], [], bytearray(); stats = {}
    def view(a, target=None, stride=None):
        while len(B) % 4: B.append(0)
        o = len(B); B.extend(a.tobytes()); v = dict(buffer=0, byteOffset=o, byteLength=a.nbytes)
        if target: v['target'] = target
        if stride: v['byteStride'] = stride
        views.append(v); return len(views) - 1
    def accessor(a, ct, ty, norm=False, idx=False, mm=False):
        pad = a if idx or a.shape[1] * a.itemsize % 4 == 0 else np.hstack([a, np.zeros((len(a), 1), a.dtype)]); v = view(pad, 34963 if idx else 34962, None if idx else pad.shape[1] * a.itemsize)
        d = dict(bufferView=v, componentType=ct, count=int(a.size if idx else len(a)), type=ty)
        if norm: d['normalized'] = True
        if mm: d['min'] = [float(q) for q in a.min(0)]; d['max'] = [float(q) for q in a.max(0)]
        acc.append(d); return len(acc) - 1
    G = lambda v: np.column_stack([v[:, 0], v[:, 2], -v[:, 1]])      # build axes -> game axes
    kids = {}
    for name, ps in cab.p.items():
        V = np.concatenate([p[0].V for p in ps]); N = np.concatenate([p[0].N for p in ps]); UV = np.concatenate([p[0].UV for p in ps]); C = np.concatenate([p[1] for p in ps]); X = np.concatenate([p[2] for p in ps]); T = np.concatenate([p[0].T + o for p, o in zip(ps, np.cumsum([0] + [len(p[0].V) for p in ps[:-1]]))])
        fr = cab.frame.get(name)
        if fr is not None: V = (V - fr.o) @ fr.M; N = N @ fr.M           # local panel axes are game axes already
        else: V, N = G(V), G(N)
        lo = V.min(0); sc = max((V.max(0) - lo).max(), 1e-3); q = np.round((V - lo) / sc * 65535).astype(np.uint16); n8 = np.round(nz(N) * 127).astype(np.int8)
        uv = UV if mats[name]['uv'] == 'direct' else (UV + UV0) / UVR; assert uv.min() > -1e-3 and uv.max() < 1.001, (name, uv.min(), uv.max()); uv = np.round(np.clip(uv, 0, 1) * 65535).astype(np.uint16)
        c8 = np.round(np.column_stack([np.sqrt(np.clip(C, 0, 1)), vis[name]]) * 255).astype(np.uint8); x8 = np.round(np.clip(X, 0, 1) * 255).astype(np.uint8)
        key = np.column_stack([q, n8, uv, c8, x8]).astype(np.int64); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); T = inv.reshape(-1)[T]; T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
        # cache friendly order: vertices in order of first use
        u, f = np.unique(T.ravel(), return_index=True); order = u[np.argsort(f)]; rk = np.empty(len(first), np.int64); rk[order] = np.arange(len(order)); T = rk[T]; sel = first[order]
        at = dict(POSITION=accessor(q[sel], 5123, 'VEC3', True, mm=True), NORMAL=accessor(n8[sel], 5120, 'VEC3', True), TEXCOORD_0=accessor(uv[sel], 5123, 'VEC2', True))
        if mats[name].get('pack', True): at['_BASE'] = accessor(c8[sel], 5121, 'VEC4', True); at['_MAT'] = accessor(x8[sel], 5121, 'VEC4', True)
        it = np.uint16 if len(sel) < 65535 else np.uint32; meshes.append(dict(name=name, primitives=[dict(attributes=at, indices=accessor(T.ravel().astype(it), 5123 if it is np.uint16 else 5125, 'SCALAR', idx=True), material=mats[name]['i'])]))
        nodes.append(dict(name=name + '_mesh', mesh=len(meshes) - 1, translation=[float(k) for k in lo], scale=[float(sc)] * 3)); kids.setdefault(mats[name].get('node', name), []).append(len(nodes) - 1); stats[name] = (len(T), len(sel))
    def quat(R):
        w = np.sqrt(max(0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2
        if w > 1e-4: return [float(q) for q in ((R[2, 1] - R[1, 2]) / 4 / w, (R[0, 2] - R[2, 0]) / 4 / w, (R[1, 0] - R[0, 1]) / 4 / w, w)]
        i = int(np.argmax(np.diag(R))); v = np.zeros(4); v[i] = 1; return v.tolist()
    top = []
    for name in list(kids) + list(empties):
        fr = empties.get(name) or cab.frame.get(name); d = dict(name=name)
        if fr is not None: o = G(fr.o[None])[0]; R = np.column_stack([G(fr.M[:, k][None])[0] for k in range(3)]); d['translation'] = [float(k) for k in o]; d['rotation'] = quat(R)
        if name in kids: d['children'] = kids[name]
        nodes.append(d); top.append(len(nodes) - 1)
    im, tx = [], []
    for n, f in images: d = np.frombuffer(open(f, 'rb').read(), np.uint8); im.append(dict(name=n, mimeType='image/webp' if f.endswith('webp') else 'image/png', bufferView=view(d))); tx.append(dict(name=n, extensions=dict(EXT_texture_webp=dict(source=len(im) - 1))) if f.endswith('webp') else dict(name=n, source=len(im) - 1))
    ms = {}; [ms.setdefault(v['i'], v['gltf']) for v in mats.values()]
    j = dict(asset=dict(version='2.0', generator='chandigarh-gt interior_detail.py'), extensionsUsed=['KHR_mesh_quantization', 'EXT_texture_webp'], extensionsRequired=['KHR_mesh_quantization', 'EXT_texture_webp'], scene=0, scenes=[dict(name='interior', nodes=top, extras=meta)], nodes=nodes, meshes=meshes, materials=[ms[k] for k in sorted(ms)], accessors=acc, bufferViews=views, buffers=[dict(byteLength=0)], images=im, textures=tx)
    while len(B) % 4: B.append(0)
    j['buffers'][0]['byteLength'] = len(B); s = json.dumps(j, separators=(',', ':')).encode(); s += b' ' * (-len(s) % 4)
    open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(s) + len(B)) + struct.pack('<II', len(s), 0x4E4F534A) + s + struct.pack('<II', len(B), 0x004E4942) + bytes(B))
    return stats
