"""Right-hand-drive cabin: buckets, cage, dash, wheel, trim. Seen through glass and from cam_cockpit."""
import numpy as np
import surface as S
import body as BD
from meshlib import *
from aero import plate_yz, XZ, side
DX, DY = .355, .130
SW = dict(o=(DX, .245, .800), tilt=np.radians(-20))


def seat(cx):
    path = spl([(.13, .335), (.02, .345), (-.14, .315), (-.27, .300), (-.345, .345), (-.405, .52), (-.475, .74), (-.545, .95), (-.585, 1.075)], 30, closed=False)
    s = np.linspace(0, 1, len(path)); t = np.gradient(path, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); up = np.column_stack([t[:, 1], -t[:, 0]]) * -1
    hw = np.interp(s, [0, .1, .4, .6, .78, .86, 1], [.215, .245, .240, .262, .235, .150, .115]); bo = np.interp(s, [0, .12, .35, .55, .78, .88, 1], [.020, .075, .060, .105, .045, .012, .008])
    u = np.linspace(-1, 1, 17); F, K = [], []
    for i in range(len(path)):
        v = bo[i] * np.abs(u) ** 3.2; pt = lambda q, vv: np.column_stack([cx + q * hw[i], path[i, 0] + up[i, 0] * vv, path[i, 1] + up[i, 1] * vv])
        F.append(pt(u, v)); K.append(pt(u * 1.04, v * .85 - .045))
    F, K = np.array(F), np.array(K)
    f = loft(F, False, angle=60); f = f if f.N[len(f.N) // 4, 2] > 0 else f.flip()
    k = loft(np.concatenate([F[:, :1], K, F[:, -1:]], 1), False, angle=60); k = k if k.N[:, 1][k.V[:, 2] > .7].mean() < 0 else k.flip()
    ends = [Mesh(np.vstack([F[i], K[i]]), np.concatenate([np.stack([np.arange(16), np.arange(1, 17), np.arange(18, 34)], 1), np.stack([np.arange(16), np.arange(18, 34), np.arange(17, 33)], 1)])).smooth() for i in (0, -1)]
    ends[0] = ends[0] if ends[0].N[:, 1].mean() > 0 else ends[0].flip(); ends[1] = ends[1] if ends[1].N[:, 2].mean() > 0 else ends[1].flip()
    return f, join([k] + ends)


def add(P, B, lod=False):
    b = 'body_interior'
    if lod: return
    # trim behind roof and pillars from a light version of the same shell
    L = B; keep = np.isin(L.L, (BD.PAINT, BD.CARB, BD.TRIM, BD.FRIT, 100, 101)); c = L.V[L.T].mean(1)
    keep &= (S.crease(L.V)[L.T].min(1) > -.030) & (c[:, 2] > .85) & ((c[:, 1] > .0) | (S.crease(L.V)[L.T].min(1) > -.004)) & (c[:, 1] > -1.45) & (c[:, 1] < .92)
    T = L.T[keep]; q, inv = np.unique(T, return_inverse=True)
    V = L.V[q] - L.N[q] * .020; V[L.V[q][:, 0] < 1e-6, 0] = 0
    P.add(b, 'alcantara', Mesh(V, inv.reshape(-1, 3)[:, ::-1], -L.N[q]), both=True)
    # door cards and rear side panels
    ys = np.linspace(.82, -1.35, 32); zs = np.array([.17, .30, .42, .50, .56, .60, .70, .80, .88, .925])
    G = np.stack([np.column_stack([np.minimum(side(np.full(len(zs), y), zs) - .085 - .03 * np.exp(-((zs - .53) / .06) ** 2) * (y > -.6), .80) - (0 if y > -.62 else .12 * S.sstep(-.62, -1.2, y)), np.full(len(zs), y), zs]) for y in ys])
    m = loft(G, False, angle=40); m = m if m.N[:, 0].mean() < 0 else m.flip(); P.add(b, 'interior', m, both=True)
    P.add(b, 'alcantara', box(.735, -.10, .565, .05, .42, .045, .012), both=True)
    P.add(b, 'caliper', box(.775, -.42, .615, .018, .012, .11, .004), both=True)    # fabric door pull
    # tub
    def quad(a, c_, d, e, mat, up):
        m = Mesh([a, c_, d, e], [(0, 1, 2), (0, 2, 3)]).smooth(); P.add(b, mat, m if m.N[0] @ np.array(up) > 0 else m.flip())
    quad((-.78, .92, .165), (.78, .92, .165), (.78, -.72, .165), (-.78, -.72, .165), 'interior', (0, 0, 1))
    quad((-.86, .81, .16), (.86, .81, .16), (.86, .80, .90), (-.86, .80, .90), 'interior', (0, -1, 0))
    quad((-.78, -.70, .16), (.78, -.70, .16), (.78, -.80, .72), (-.78, -.80, .72), 'interior', (0, 1, 0))
    quad((-.78, -.79, .72), (.78, -.79, .72), (.60, -1.62, .82), (-.60, -1.62, .82), 'alcantara', (0, 0, 1))
    P0, P = P, type(P)()     # everything from here is laid out around the driver, then moved with the cabin
    P.add(b, 'interior', box(0, .02, .30, .20, 1.10, .27, .03))
    P.add(b, 'black_plastic', box(0, .22, .447, .15, .30, .02, .008), box(0, .40, .60, .30, .05, .26, .02).xf(rot('x', -.0)))
    P.add(b, 'black_plastic', tube([(0, .16, .45), (0, .165, .50)], .012, 10), box(0, .167, .525, .045, .055, .055, .014))
    # dash: one lofted roll right across the car
    xs = np.linspace(-.77, .77, 41); prof = np.array([(.735, .878), (.60, .905), (.47, .918), (.385, .912), (.350, .892), (.348, .862), (.372, .835), (.385, .77), (.42, .70), (.47, .60), (.56, .55)])
    pf = spl(prof, 26, closed=False); G = np.stack([np.column_stack([np.full(len(pf), x), pf[:, 0] - .10 * x * x, pf[:, 1] - .015 * x * x]) for x in xs])
    m = loft(G, False, angle=60); m = m if m.N[:, 2].mean() > 0 else m.flip()
    cz = m.V[m.T].mean(1)[:, 2]; top_ = Mesh(m.V, m.T[cz > .85], m.N); low = Mesh(m.V, m.T[cz <= .85], m.N)
    P.add(b, 'alcantara', top_); P.add(b, 'interior', low)
    P.add(b, 'carbon', orient_out(prism(rpoly([(-.62, .795), (.62, .795), (.62, .83), (-.62, .83)], .01), .012, .003).xf(XZ, (0, .378, 0)).xf(np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1.]]))))
    # binnacle hood with instrument face
    a = np.linspace(0, np.pi, 19); H = []
    for y, r, z in ((.50, .150, .885), (.32, .165, .885), (.250, .168, .885), (.247, .160, .885), (.33, .154, .885)):
        H.append(np.column_stack([DX + r * 1.05 * np.cos(a), np.full(19, y), z + r * .52 * np.sin(a) - .02]))
    m = loft(np.array(H), False, angle=45); k = m.N[:, 2][m.V[:, 1] < .31].sum(); m = m if m.N[:40, 2].sum() > 0 else m.flip(); P.add(b, 'alcantara', m)
    fy = .325
    P.add(b, 'glass_dark', orient_out(prism(np.column_stack([.158 * np.cos(a), .080 * np.sin(a)])[::-1].tolist() + [(-.158, -.050), (.158, -.050)], .006).xf(XZ, (DX, fy, .872))))
    def dial(cx, cz, r, n=9, a0=-2.3, a1=2.3):
        for q in np.linspace(a0, a1, n):
            d = np.array([np.sin(q), np.cos(q)]); s_ = np.array([d[1], -d[0]]); p = [d * r * .80 + s_ * .0012, d * r + s_ * .0012, d * r - s_ * .0012, d * r * .80 - s_ * .0012]
            V = [(cx + x, fy - .0075, cz + z) for x, z in p]; m = Mesh(V, [(0, 1, 2), (0, 2, 3)]).smooth(); P.add(b, 'decal', m if m.N[0, 1] < 0 else m.flip())
        d = np.array([np.sin(-1.2), np.cos(-1.2)]); s_ = np.array([d[1], -d[0]]); V = [(cx + x, fy - .008, cz + z) for x, z in (s_ * .002, d * r * .9, -s_ * .002)]
        m = Mesh(V, [(0, 1, 2)]).smooth(); P.add(b, 'caliper', m if m.N[0, 1] < 0 else m.flip())
    dial(DX, .882, .052, 17); dial(DX - .098, .872, .034); dial(DX + .098, .872, .034)
    P.add(b, 'glass_dark', orient_out(prism(rpoly([(-.135, -.045), (.135, -.045), (.135, .045), (-.135, .045)], .01), .012, .002).xf(XZ, (0, .340, .868))))
    # interior mirror
    P.add(b, 'black_plastic', orient_out(prism(rpoly([(-.115, -.03), (.115, -.03), (.115, .03), (-.115, .03)], .02), .03, .006, 2).xf(XZ, (0, .09, 1.150))), tube([(0, .08, 1.17), (0, .11, 1.215)], .008, 8))
    # seats and harness
    for sx in (1, -1):
        f, k = seat(sx * DX); P.add(b, 'alcantara', f); P.add(b, 'carbon', k)
        for hx in (.075, -.075):
            pth = np.array([(-.30, .345), (-.385, .56), (-.455, .76), (-.500, .905)]); pth = spl(pth, 9, closed=False)
            V = np.stack([np.column_stack([np.full(9, sx * DX + hx + e), pth[:, 0] + .024, pth[:, 1] + .012]) for e in (-.024, .024)]); m = loft(V, False, angle=60)
            P.add(b, 'caliper', m if m.N[:, 1].mean() > 0 else m.flip())
    P1, P = P, P0
    # bolt-in cage
    r = .019; top_z = 1.195
    hoop = spl([(-.66, -.655, .20), (-.665, -.655, .70), (-.640, -.655, .95), (-.545, -.650, 1.150), (-.40, -.648, 1.205), (0, -.648, 1.222), (.40, -.648, 1.205), (.545, -.650, 1.150), (.640, -.655, .95), (.665, -.655, .70), (.66, -.655, .20)], 60, closed=False)
    P.add(b, 'rim', tube(hoop, r, 10, up=(0, 1, 0)))
    P.add(b, 'rim', tube([(-.65, -.655, .90), (0, -.655, .90), (.65, -.655, .90)], r, 10), tube([(-.60, -.66, .30), (.55, -.66, 1.14)], r, 10))
    for s in (1, -1): P.add(b, 'rim', tube([(s * .50, -.66, 1.165), (s * .46, -1.05, .99), (s * .42, -1.38, .845)], r, 10))
    P.add(b, 'rim', tube([(-.49, -.70, 1.15), (.43, -1.32, .87)], r, 10))
    P = P1
    # pedals
    for x in (DX - .10, DX + .02): P.add(b, 'chrome', box(x, .60, .30, .055, .015, .09, .004))
    # steering wheel: modelled in its own frame, column axis = local y, then tilted
    n = 'steering_wheel'; o = np.array(SW['o']); M = rot('x', SW['tilt'])
    a = np.linspace(0, 2 * np.pi, 56, endpoint=False); rr = .180 - .010 * np.exp(-((a - 1.5 * np.pi) / .45) ** 2)
    rim = tube(np.column_stack([rr * np.cos(a), np.zeros(56), rr * np.sin(a)]), .0155, 12, up=(0, 1, 0), closed=True)
    A_ = lambda m: m.xf(M, o)
    P.add(n, 'alcantara', A_(rim)); P.add(n, 'decal', A_(tube(np.array([(.180 * np.cos(q), 0, .180 * np.sin(q)) for q in np.linspace(1.52, 1.62, 4)]), .0163, 12, up=(0, 1, 0), cap=False)))
    hubp = rpoly([(-.058, .035), (.058, .035), (.066, .0), (.040, -.055), (-.040, -.055), (-.066, 0)], .02)
    P.add(n, 'interior', A_(orient_out(prism(hubp, .045, .010, 3).xf(XZ, (0, .015, 0)))))
    for q, w in ((0, .034), (np.pi, .034), (-np.pi / 2, .040)):
        d = np.array([np.cos(q), 0, np.sin(q)]); s_ = [d * .045 + [0, .004, 0], d * .11 + [0, -.002, 0], d * .176]
        P.add(n, 'black_plastic', A_(sweep(s_, rpoly([(-w / 2, -.005), (w / 2, -.005), (w / 2, .005), (-w / 2, .005)], .002, 2), up=(0, 1, 0))))
    for s in (1, -1): P.add(n, 'carbon', A_(orient_out(prism(rpoly([(s * .07, .0), (s * .15, .01), (s * .15, .075), (s * .10, .07)][::s], .012), .005, .001).xf(XZ, (0, .030, 0)))))
    P.add(n, 'caliper', A_(orient_out(prism(circ(.011, 16), .006, .001).xf(XZ, (.085, -.012, -.012)))))
    P.origin[n] = tuple(o); P.steer_tilt = SW['tilt']
    P.add(b, 'black_plastic', tube([o + M @ [0, .02, 0], o + M @ [0, .22, 0]], .035, 14))
    for nd, mm in P.d.items():
        for k, v in mm.items(): P0.add(nd, k, *[m.xf(t=(0, DY, 0)) for m in v])
    P0.origin[n] = (o[0], o[1] + DY, o[2]); P0.steer_tilt = SW['tilt']
    P0.origin['cam_cockpit'] = (DX, -.175, 1.085); P0.origin['cam_hood'] = (0, 1.10, 1.02)
