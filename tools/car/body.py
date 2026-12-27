"""Right half of the shell: grid -> exact cuts -> panels, glass, recesses, grooves."""
import numpy as np
import surface as S
from meshlib import *

PAINT, CARB, TRIM, SGLASS, WS, FRIT, RWIN, COWL, LENS, LGAP, NOST, LOUV, CUTB, INTK, BAR, GRILL, BLACK, FINT, FSIDE, SLIT, DRL, RVENT, RECESS, QGLASS, BARB, ARCHF, ARCHR, DIFFO, PLATE, LBEZ = range(30)
GONE = -1


def sym(half):
    h = np.asarray(half, float); m = h[::-1] * [-1, 1]
    if abs(h[0, 0]) < 1e-9: m = m[:-1]
    if abs(h[-1, 0]) < 1e-9: m = m[1:]
    return np.vstack([h, m])


def xy(poly, zmin=.5):    # top view field
    return lambda V: np.maximum(sdf(V[:, [0, 1]], poly), (zmin - V[:, 2]) * 3)
def yz(poly, xmin=.45):   # side view field
    return lambda V: np.maximum(sdf(V[:, [1, 2]], poly), (xmin - V[:, 0]) * 3)
def xz(poly, front=True):  # front / rear view field
    return (lambda V: np.maximum(sdf(V[:, [0, 2]], poly), (1.55 - V[:, 1]) * 3)) if front else \
           (lambda V: np.maximum(sdf(V[:, [0, 2]], poly), (V[:, 1] + 1.75) * 3))


# ---- reference lines -----------------------------------------------------------------------
_y = np.linspace(-1.35, .80, 120)
_lo, _hi = np.full(120, .78), np.full(120, 1.08)
for _ in range(30):
    _m = (_lo + _hi) / 2; _f = S.F_lower(S.WG(_y, _m), _y, _m) > 0
    _hi = np.where(_f, _m, _hi); _lo = np.where(_f, _lo, _m)
_bz = (_lo + _hi) / 2
belt = lambda y: np.interp(y, _y, _bz)
_x = np.linspace(0, .72, 60); _lo, _hi = np.full(60, .40), np.full(60, 1.15)
for _ in range(30):
    _m = (_lo + _hi) / 2; _f = S.TG(_x, _m) > S.T(_x, _m)
    _lo = np.where(_f, _m, _lo); _hi = np.where(_f, _hi, _m)
_yc = (_lo + _hi) / 2
wbase = lambda x: np.interp(np.abs(x), _x, _yc)

# A-pillar corner line: where the screen surface meets the side glass surface
_yp = np.linspace(-.10, .90, 120); _z = np.full(120, 1.0)
for _ in range(80): _z = .5 * _z + .5 * S.TG(S.WG(_yp, _z), _yp)
_zp, _xp = _z.copy(), S.WG(_yp, _z)


def dlo(inset=0.0):
    yb = np.linspace(-.93, .66, 24)
    bot = np.column_stack([yb, belt(yb) + .012])[::-1]
    top = [(-1.115, .985), (-1.04, 1.030), (-.90, 1.085), (-.70, 1.143), (-.46, 1.190), (-.20, 1.214), (.04, 1.213), (.21, 1.185), (.35, 1.125), (.48, 1.045), (.59, .970), (.665, .918)]
    top = spl(top, 70, closed=False); cap = np.interp(top[:, 0], _yp, _zp) - .046
    top[:, 1] = np.where(top[:, 0] > -.05, np.minimum(top[:, 1], cap), top[:, 1]); top = top[top[:, 1] > belt(top[:, 0]) + .016]
    bot = bot[bot[:, 0] < top[-1, 0] + .004]
    P = np.vstack([bot, top])
    from shapely.geometry import Polygon
    g = Polygon(P).buffer(-.018 - inset).buffer(.018)
    return np.array(g.exterior.coords)[:-1]


def ws_poly(ins=0.):
    y = np.linspace(.262, .75, 60); xs = np.interp(y, _yp, _xp) - .040 - ins; ok = y < wbase(xs) - .016 - ins; y, xs = y[ok][::-6], xs[ok][::-6]
    x = np.linspace(0, xs[0], 14); b = np.column_stack([x, wbase(x) - .016 - ins])
    top = [(.42, .282 + ins), (.21, .302 + ins), (0, .308 + ins)]
    return rpoly(sym(np.vstack([b, np.column_stack([xs, y])[1:], top])), .02 if ins == 0 else .045)


def rw_poly(ins=0.):
    h = [(0, -.800 - ins), (.25, -.807 - ins), (.44, -.830 - ins), (.505 - ins, -.860 - ins), (.485 - ins, -1.05), (.430 - ins, -1.27), (.385 - ins, -1.375 + ins), (.2, -1.395 + ins), (0, -1.40 + ins)]
    return rpoly(sym(h), .05)


HL = dict(x=.703, z=.676, a=.1175, b=.125)     # front view: 235 mm wide, 250 mm projected = about 300 mm along the wing


def hl_e(x, z, k=0.):
    p = 2.2; return (np.abs((np.abs(x) - HL['x']) / (HL['a'] - k)) ** p + np.abs((z - HL['z']) / (HL['b'] - k)) ** p + 1e-12) ** (1 / p)


def hl_field(k=0.):
    return lambda V: np.maximum((hl_e(V[:, 0], V[:, 2], k) - 1) * HL['a'], (1.5 - V[:, 1]) * 2)


def az(V): return np.degrees(np.arctan2(V[:, 0], -(V[:, 1] + 1.62)))


BZ = .858                                      # light line height
_bu = S.curve([(-5, .011), (0, .011), (26, .0112), (38, .0155), (54, .0165), (58.5, .0125), (62, .000)], 1.1)
_bd = S.curve([(-5, .011), (0, .011), (22, .0118), (28, .0165), (35, .038), (41, .054), (47, .0585), (54.5, .0575), (58.5, .049), (62, .020)], 1.3)
bar_up = lambda a: _bu(a)
bar_dn = lambda a: _bd(a)


def bar_field(g=0.):
    def f(V):
        a = az(V); d = V[:, 2] - BZ
        return np.maximum(np.maximum(np.maximum(d - bar_up(a), -d - bar_dn(a)) - g, (a - 61.5) * .015 - g), (V[:, 1] + 1.65) * 2)
    return f


def zline(a): return np.interp(np.abs(a), [0, .155, .225, .50, .62, .80, .90, 1], [.468, .468, .415, .410, .392, .312, .275, .265])


def bblack(V):   # lower rear black zone, z below a line
    a = np.abs(V[:, 0])
    zl = np.interp(a, [0, .155, .225, .50, .62, .80, .90, 1], [.468, .468, .415, .410, .392, .312, .275, .265])
    return np.maximum((V[:, 2] - zl) * .8, (V[:, 1] + 1.55) * 2)


FI = rpoly(sym([(0, .505), (.44, .505), (.555, .482), (.590, .33), (.600, .190), (0, .182)]), .020)
PLT = rpoly(sym([(0, .660), (.285, .660), (.330, .626), (.308, .500), (0, .500)]), .018)
FS = rpoly([(.628, .458), (.780, .475), (.822, .440), (.808, .30), (.750, .205), (.636, .192)], .018)
FSL = rpoly([(.09, .572), (.40, .564), (.415, .573), (.40, .586), (.09, .594)], .006, 4)
DR = rpoly([(.600, .514), (.815, .520), (.826, .527), (.815, .534), (.600, .530)], .004, 3)
NO = rpoly([(.058, 1.665), (.29, 1.640), (.372, 1.555), (.392, 1.36), (.350, 1.262), (.070, 1.235)], [.03, .05, .06, .05, .05, .03])
HC = rpoly(sym([(0, 1.735), (.32, 1.705), (.425, 1.58), (.445, 1.33), (.39, 1.185), (0, 1.150)]), .05)
LV = rpoly([(.690, 1.345), (.790, 1.345), (.832, 1.26), (.836, 1.06), (.800, .985), (.700, .985), (.682, 1.07), (.676, 1.26)], .028)
CB = rpoly([(1.02, .640), (.81, .628), (.695, .575), (.650, .47), (.646, .31), (.680, .205), (1.02, .165)], [0, .06, .07, .07, .06, .04, 0])
IK = rpoly([(-.697, .800), (-.770, .858), (-.835, .848), (-.842, .74), (-.800, .575), (-.742, .520), (-.700, .600)], .024)
GR = rpoly(sym([(0, -1.455), (.33, -1.452), (.40, -1.50), (.436, -1.68), (.445, -1.865), (0, -1.885)]), .03)
DIF = rpoly(sym([(0, .446), (.132, .446), (.166, .396), (.50, .391), (.592, .345), (.624, .25), (.630, .05), (0, .05)]), .020)
TOW = rpoly([(.452, .482), (.512, .482), (.512, .540), (.452, .540)], .014)
HOOD = rpoly(sym([(0, 2.155), (.22, 2.135), (.38, 2.085), (.475, 1.985), (.515, 1.75), (.535, 1.45), (.565, 1.1), (.615, .84), (.655, wbase(.655) + .07), (.45, wbase(.45) + .070), (.2, wbase(.2) + .070), (0, wbase(0) + .070)]), .03)
RLID = np.array(sym([(0, -1.418), (.40, -1.400), (.52, -1.50), (.605, -1.74), (.665, -2.02), (.70, -2.4), (0, -2.4)]))
ROOF = rpoly(sym([(0, .280), (.25, .270), (.47, .240), (.526, .15), (.534, -.20), (.510, -.60), (.475, -.775), (.3, -.782), (0, -.775)]), .04)
DOOR = rpoly([(.585, 1.0), (.618, .82), (.620, .52), (.575, .222), (-.35, .208), (-.49, .33), (-.585, .58), (-.590, .78), (-.545, 1.0)], [0, .3, .2, .05, .08, .2, .3, .2, 0])


def vent_field(V):
    a = az(V) - (V[:, 2] - .48) * 14
    d = np.maximum(np.abs(a - 57) * .0135 - .034, np.abs(V[:, 2] - .505) - .115)
    q = np.stack([np.abs(a - 57) * .0135 - .034 + .02, np.abs(V[:, 2] - .505) - .115 + .02])
    r = np.linalg.norm(np.maximum(q, 0), axis=0) + np.minimum(q.max(0), 0) - .02
    return np.maximum(r, (V[:, 1] + 1.65) * 2)


def arch(yc, zc, r):
    return lambda V: np.maximum(np.hypot(V[:, 1] - yc, V[:, 2] - zc) - r, (.45 - V[:, 0]) * 3)


def cowl_field(V):
    y0 = wbase(V[:, 0])
    return np.maximum(np.maximum(np.maximum(y0 - V[:, 1], V[:, 1] - y0 - .066), np.abs(V[:, 0]) - .665), .7 - V[:, 2])


def crease_field(o):
    """join line, valid only ahead of the C pillar where it is sharp"""
    return lambda V: np.where(V[:, 1] > -.98, S.crease(V) - o, .05)


def near(f, m): return lambda V: f(V) - m


class Shell(Surf):
    def __init__(s, lod=False):
        P = S.grid(54, 14, 14, 34) if lod else S.grid(150, 46, 46, 84)
        n, m = P.shape[:2]; V = P.reshape(-1, 3); idx = np.arange(n * m).reshape(n, m)
        idx[0, :] = idx[0, :]
        # weld poles
        a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
        s1 = np.linalg.norm(V[a] - V[c], axis=1) < np.linalg.norm(V[b] - V[d], axis=1)
        T = np.concatenate([np.where(s1[:, None], np.stack([a, b, c], 1), np.stack([a, b, d], 1)),
                            np.where(s1[:, None], np.stack([a, c, d], 1), np.stack([b, c, d], 1))])
        _, first, inv = np.unique(np.round(V * 2e5).astype(np.int64), axis=0, return_index=True, return_inverse=True)
        V = V[first]; T = inv.reshape(-1)[T]
        T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
        ar = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); T = T[ar > 1e-10]
        def nf(p):
            N = S.normal(p); c = np.abs(p[:, 0]) < 1e-6; N[c, 0] = 0
            return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        super().__init__(V, nf(V), T, nf, lambda p: S.project(p, 2))
        s.lod = lod


def carve(lod=False):
    B = Shell(lod); sn = .16
    fine = not lod
    B.T = B.T[(B.V[B.T][:, :, 2].min(1) > .1005) | (B.V[B.T][:, :, 2].max(1) > .12)]; B.L = np.zeros(len(B.T), int)
    B.cut(lambda V: V[:, 2] - .140, GONE)
    B.T = B.T[B.L != GONE]; B.L = B.L[B.L != GONE]
    if fine:
        B.refine(near(hl_field(), .02), .013)
        B.refine(near(bar_field(), .035), .013)
        B.refine(near(xz(FSL), .015), .011); B.refine(near(xz(DR), .015), .010)
        B.refine(near(xz(FI), .02), .020); B.refine(near(xz(FS), .015), .016)
        B.refine(near(yz(IK), .02), .013); B.refine(near(yz(CB), .02), .02)
        B.refine(near(vent_field, .015), .015)
        B.refine(lambda V: np.maximum(sdf(V[:, [0, 2]], TOW) - .008, V[:, 1] + 1.9), .009)
        B.refine(near(xy(NO), .02), .016); B.refine(near(xy(LV), .015), .015)
        B.refine(lambda V: np.maximum(np.abs(V[:, 2] - .69) - .06, V[:, 1] + 1.9), .016)   # tail shelf
        B.refine(lambda V: np.maximum(np.abs(V[:, 2] - .935) - .035, V[:, 1] + 2.0), .014)    # tail edge
        for (yc, zc, r) in ((S.YF, S.ZF, S.ARF), (S.YR, S.ZR, S.ARR)):
            B.refine(lambda V: np.maximum(np.abs(np.hypot(V[:, 1] - yc, V[:, 2] - zc) - r) - .03, .6 - V[:, 0]), .016)
    else:
        B.refine(near(bar_field(), .02), .045, 2); B.refine(near(hl_field(), .01), .05, 2)
    # wheel openings
    B.cut(arch(S.YF, S.ZF, S.ARF), ARCHF); B.cut(arch(S.YR, S.ZR, S.ARR), ARCHR)
    # sharp join of greenhouse and body: three lines keep the crease tight
    B.split(crease_field(0.), sn)
    if fine: B.split(crease_field(.007), 0); B.split(crease_field(-.007), 0)
    B.cut(cowl_field, COWL)
    # glass and trims
    D0, D1 = dlo(), dlo(.012)
    B.cut(yz(D0), TRIM); B.cut(yz(D1), SGLASS, only=(TRIM,))
    B.cut(lambda V: np.maximum(np.abs(V[:, 1] + .505 + .10 * (V[:, 2] - 1.0)) - .022, .5 - V[:, 0]), TRIM, only=(SGLASS,))
    m = (B.L == SGLASS) & (B.V[B.T][:, :, 1].mean(1) < -.505); B.L[m] = QGLASS
    B.cut(xy(ws_poly(), .85), FRIT); B.cut(xy(ws_poly(.028), .85), WS, only=(FRIT,))
    B.cut(xy(rw_poly(), .85), FRIT); B.cut(xy(rw_poly(.028), .85), RWIN, only=(FRIT,))
    # lamps
    if fine: B.cut(hl_field(-.004), LGAP)
    B.cut(hl_field(), LBEZ if fine else LENS, only=(PAINT, LGAP))
    if fine: B.cut(hl_field(.008), LENS, only=(LBEZ,))
    if fine: B.cut(bar_field(.004), BARB)
    B.cut(bar_field(), BAR, only=(PAINT, BARB))
    if fine: B.refine(near(xz(PLT, False), .015), .018); B.cut(xz(PLT, False), PLATE)
    B.cut(bblack, BLACK); B.cut(xz(DIF, False), DIFFO, only=(BLACK,))
    # openings
    B.cut(xz(FI), FINT); B.cut(xz(FS), FSIDE)
    if fine: B.cut(xz(FSL), SLIT); B.cut(xz(DR), DRL)
    B.cut(yz(CB, .6), CUTB); B.cut(yz(IK, .6), INTK)
    B.cut(vent_field, RVENT)
    B.cut(xy(ROOF, 1.1), CARB); B.cut(xy(HC), CARB); B.cut(xy(NO), NOST, only=(CARB, PAINT)); B.cut(xy(LV), LOUV)
    B.cut(xy(GR, .7), GRILL)
    grooves = []
    if fine:
        w, dp = .0024, .006
        zs = lambda V: V[:, 2]
        fields = [xy(HOOD, .56), yz(DOOR, .7), xy(ROOF, 1.1), lambda V: np.maximum(sdf(V[:, [0, 1]], RLID), .898 - V[:, 2]),
                  lambda V: np.maximum(V[:, 2] - (.592 + .02 * (V[:, 1] - 1.6)), (1.43 - V[:, 1]) * 2),
                  lambda V: np.maximum(V[:, 2] - np.interp(V[:, 1], [-2.1, -1.45], [.840, .700]), (V[:, 1] + 1.43) * 2)]
        fields += [near(bblack, .024), lambda V: np.maximum(sdf(V[:, [0, 2]], TOW), (V[:, 1] + 1.9) * 2)]
        for f in fields:
            B.split(near(f, w), .3); B.split(near(f, -w), .3); fv = B.split(f, 0.)
            tri = np.abs(f(B.V))[B.T].max(1) < w * 1.05
            tri &= np.isin(B.L, (PAINT, CARB))
            grooves.append((tri.copy(), f)); g = B.T[tri]
            u = np.unique(g); u = u[np.abs(f(B.V[u])) < 1e-6]
            # keep only groove points whose whole fan is groove (ends stay flush)
            other = np.unique(B.T[~tri]); u = np.setdiff1d(u, other)
            B.V[u] -= B.nfun(B.V[u]) * dp
            B.L[tri] = np.where(B.L[tri] == PAINT, 100, 101); B.groove = True
    return B


if __name__ == '__main__':
    import time; t = time.time(); B = carve(); print(len(B.T), time.time() - t)
    for l in np.unique(B.L): print(l, (B.L == l).sum())
