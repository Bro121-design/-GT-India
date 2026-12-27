"""Body surface of the car as one smooth implicit function F(x,y,z) (<0 inside).

Build axes: x right, y FORWARD, z up, metres, origin on the ground midway between the axles
(the exporter turns this into the contract axes: -z forward, y up).
F is made of silhouette functions, one per blueprint view: T (top height), W (side half width),
N (nose), R (tail) for the lower body, and roof / side-glass functions for the greenhouse, joined
with exponential smooth min/max, so every reflection line is C-infinity between the design creases.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import gaussian_filter1d

WB = 2.457
YF, YR = WB / 2, -WB / 2
NOSE, TAIL = 2.246, -2.314
RF, RR = 0.35025, 0.3672          # 275/35R20, 335/30R21
XF, XR = 0.808, 0.784             # hub centre x
WF, WRr = 0.268, 0.322            # mounted tyre width
ARF, ARR = 0.381, 0.394           # arch radii
ZF, ZR = RF, RR


def curve(knots, blur=0.05, lo=None, hi=None):
    """1D design curve: PCHIP through the knots (no overshoot) then blurred so curvature is continuous."""
    k = np.array(sorted(knots), float)
    lo = k[0, 0] - 0.6 if lo is None else lo
    hi = k[-1, 0] + 0.6 if hi is None else hi
    t = np.arange(lo, hi, 0.004)
    p = PchipInterpolator(k[:, 0], k[:, 1])
    y = p(np.clip(t, k[0, 0], k[-1, 0]))
    s0 = p.derivative()(k[0, 0]); s1 = p.derivative()(k[-1, 0])
    y = y + np.minimum(t - k[0, 0], 0) * s0 + np.maximum(t - k[-1, 0], 0) * s1
    y = gaussian_filter1d(y, blur / 0.004, mode='nearest')
    c = CubicSpline(t, y)
    return lambda q: c(np.clip(q, lo, hi))


def smax(a, b, k): return k * np.logaddexp(a / k, b / k)
def smin(a, b, k): return -k * np.logaddexp(-a / k, -b / k)
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * t * (t * (6 * t - 15) + 10)


# ---- lower body -------------------------------------------------------------------------------
hood = curve([(2.40, .590), (2.15, .664), (2.0, .695), (1.8, .727), (1.5, .767), (1.2285, .805), (1.0, .845), (.80, .890), (.5, .912), (0, .917), (-.6, .920), (-1.0, .925), (-1.4, .930), (-1.7, .928), (-1.9, .926), (-2.05, .925), (-2.2, .923), (-2.4, .920)], .06)
crest_h = curve([(2.4, .11), (2.0, .138), (1.8, .152), (1.5, .144), (1.2285, .120), (1.0, .085), (.80, .046), (.55, .008), (.35, 0), (-.45, 0), (-.9, .040), (-1.25, .078), (-1.7, .066), (-2.05, .056), (-2.4, .05)], .08)
crest_x = curve([(2.4, .69), (2.0, .705), (1.6, .722), (1.2285, .735), (.8, .745), (.4, .75), (-.5, .77), (-1.2, .790), (-1.8, .755), (-2.4, .70)], .08)
crown = curve([(2.4, .06), (1.2, .05), (.6, .06), (0, .10), (-.8, .12), (-1.2, .15), (-1.8, .13), (-2.4, .10)], .1)
drop = curve([(2.4, 1.2), (1.2, 1.1), (.5, 1.6), (0, 1.8), (-.6, 1.3), (-1.2, .72), (-1.8, .62), (-2.4, .5)], .1)
wmax = curve([(2.4, .84), (2.0, .872), (1.75, .908), (1.5, .936), (1.2285, .947), (1.0, .943), (.8, .925), (.6, .903),
              (.35, .893), (0, .889), (-.35, .892), (-.6, .901), (-.75, .914), (-.9, .934), (-1.05, .946), (-1.2285, .950),
              (-1.5, .947), (-1.75, .930), (-2.0, .895), (-2.2, .850), (-2.4, .79)], .045)
wtuck = curve([(0, .075), (.1, .050), (.2, .030), (.3, .017), (.4, .008), (.5, .002), (.6, 0), (.66, .001), (.72, .008),
               (.78, .022), (.84, .046), (.9, .085), (1.0, .18)], .025)


def T(x, y):
    cx = crest_x(y)
    d = x - cx
    w = np.where(d < 0, .145, .20)
    out = np.logaddexp(0, d / .03) * .03
    return hood(y) - crown(y) * x * x + crest_h(y) * np.exp(-(d / w) ** 2) - drop(y) * out * out


def W(y, z):
    w = wmax(y) - wtuck(z)
    # door: soft concave scallop low down, fades out before the arches
    dm = sstep(.75, .45, y) * sstep(-.85, -.55, y)
    w = w - .016 * dm * np.exp(-((z - .40) / .11) ** 2)
    # pull the haunch in just ahead of the side intake so the opening faces the air
    w = w - .020 * np.exp(-((y + .70) / .075) ** 2) * sstep(.42, .56, z) * sstep(.92, .80, z)
    # arch lips
    for yc, zc, r in ((YF, ZF, ARF), (YR, ZR, ARR)):
        d = np.hypot(y - yc, z - zc) - r
        w = w + .007 * np.exp(-(d / .035) ** 2)
    return w


nose_plan = curve([(-.3, .012), (0, 0), (.2, .004), (.4, .026), (.55, .070), (.7, .165), (.8, .285), (.88, .46), (.95, .75)], .03)
nose_lean = curve([(-.1, .05), (.1, .035), (.2, .015), (.3, .003), (.42, 0), (.52, .006), (.58, .022), (.64, .052), (.70, .092), (.77, .150), (.83, .218), (.88, .30), (.95, .47), (1.05, .8)], .02)
tail_plan = curve([(-.3, .008), (0, 0), (.3, .008), (.5, .030), (.65, .078), (.75, .140), (.85, .265), (.92, .45), (.96, .7)], .03)
tail_lean = curve([(-.1, .20), (.15, .10), (.25, .055), (.32, .025), (.42, .004), (.50, 0), (.61, .004), (.66, .016), (.70, .034), (.735, .046), (.78, .052), (.86, .056), (.905, .061), (.945, .080), (1.05, .20)], .012)


def N(x, z): return NOSE - nose_plan(x) - nose_lean(z)
def R(x, z): return TAIL + tail_plan(x) + tail_lean(z)


ZBOT = .100


def F_lower(x, y, z):
    kt = .030 + .030 * sstep(.9, 1.5, y) + .024 * sstep(-.7, -1.2, y)
    return smax(z - T(x, y), x - W(y, z), kt)


def ends(a, x, y, z):
    a = smax(a, y - N(x, z), .040)
    kr = .012 + .020 * sstep(.5, .85, x)
    a = smax(a, R(x, z) - y, kr)
    return smax(a, ZBOT - z, .012)


# ---- greenhouse -------------------------------------------------------------------------------
roofc = curve([(1.3, .56), (.82, .888), (.65, .995), (.5, 1.094), (.38, 1.172), (.28, 1.226), (.15, 1.265), (0, 1.282), (-.15, 1.283), (-.35, 1.272), (-.55, 1.249), (-.75, 1.214), (-.95, 1.168), (-1.15, 1.114), (-1.35, 1.056), (-1.55, 1.000), (-1.75, .953), (-1.9, .926), (-2.05, .905), (-2.2, .885), (-2.4, .85)], .05)
gcrown = curve([(1.0, .12), (.3, .13), (-.3, .17), (-.8, .22), (-1.2, .30), (-1.6, .34), (-2.4, .34)], .1)
gb = curve([(1.0, .69), (.6, .742), (.3, .768), (-.1, .772), (-.4, .758), (-.7, .722), (-1.0, .660), (-1.3, .578), (-1.6, .488), (-1.9, .40), (-2.4, .28)], .08)


def TG(x, y):
    sh = .40 * x * x * sstep(-.2, .5, y)
    return roofc(y + sh) - gcrown(y) * x * x


def WG(y, z):
    d = np.logaddexp(0, (z - .90) / .02) * .02 - .03
    return gb(y) - .60 * d - .45 * d * np.abs(d)


def F_green(x, y, z):
    k = .020 + .022 * sstep(.5, .05, y) + .022 * sstep(-.5, -1.2, y)
    return smax(z - TG(x, y), (x - WG(y, z)) * .86, k)


def kjoin(y): return .006 + .050 * sstep(-.78, -1.50, y)


def F(p):
    x, y, z = np.sqrt(p[..., 0] ** 2 + 1e-6), p[..., 1], p[..., 2]
    return ends(smin(F_lower(x, y, z), F_green(x, y, z), kjoin(y)), x, y, z)


def crease(p):
    """>0 where the greenhouse is the outer surface, 0 on the join line"""
    x, y, z = np.abs(p[..., 0]), p[..., 1], p[..., 2]
    return F_lower(x, y, z) - F_green(x, y, z)


def grad(p, h=1e-3, f=None):
    f = f or F
    g = np.empty_like(p)
    for i in range(3):
        d = np.zeros(3); d[i] = h
        g[..., i] = (f(p + d) - f(p - d)) / (2 * h)
    return g


def normal(p, h=1e-3, f=None):
    g = grad(p, h, f)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)


def project(p, it=4, f=None, off=0.0):
    """Newton-project points on F=off"""
    f = f or F
    p = p.copy()
    for _ in range(it):
        g = grad(p, 1e-3, f)
        v = f(p) - off
        p -= (v / np.maximum((g * g).sum(-1), 1e-3))[..., None] * g
    return p


def cast(o, d, lo=0.02, hi=1.6, it=34, f=None):
    """first root along rays from the inside (star-shaped)"""
    f = f or F
    lo = np.full(o.shape[:-1], lo); hi = np.full(o.shape[:-1], hi)
    for _ in range(it):
        m = (lo + hi) / 2
        inside = f(o + d * m[..., None]) < 0
        lo = np.where(inside, m, lo); hi = np.where(inside, hi, m)
    return o + d * ((lo + hi) / 2)[..., None]


def grid(ns=150, nf=44, nr=44, nt=84, zc=.50, y0=-1.62, y1=1.48):
    """structured half body grid [stations, rows, 3], row 0 = top centre line, last = bottom centre"""
    ys = np.concatenate([np.full(nr, y0), np.linspace(y0, y1, ns), np.full(nf, y1)])
    az = np.concatenate([np.linspace(-np.pi / 2, 0, nr, endpoint=False), np.zeros(ns), np.linspace(0, np.pi / 2, nf + 1)[1:]])
    n = len(ys)
    M = 700
    th = np.linspace(0, np.pi, M)
    o = np.stack([np.zeros(n), ys, np.full(n, zc)], -1)[:, None].repeat(M, 1)
    ca, sa = np.cos(az)[:, None], np.sin(az)[:, None]
    d = np.stack([np.sin(th)[None] * ca, np.sin(th)[None] * sa, np.cos(th)[None].repeat(n, 0)], -1)
    P = cast(o, d, it=22)
    # arc length equalised row angles, smoothed between stations
    seg = np.linalg.norm(np.diff(P, axis=1), axis=-1)
    seg = seg + .35 * np.pi * .6 / M
    s = np.concatenate([np.zeros((n, 1)), np.cumsum(seg, 1)], 1); s /= s[:, -1:]
    tq = np.empty((n, nt))
    for i in range(n):
        tq[i] = np.interp(np.linspace(0, 1, nt), s[i], th)
    tq = gaussian_filter1d(tq, 2.5, axis=0, mode='nearest')
    tq[:, 0] = 0; tq[:, -1] = np.pi
    o = o[:, :1].repeat(nt, 1)
    d = np.stack([np.sin(tq) * ca, np.sin(tq) * sa, np.cos(tq)], -1)
    P = cast(o, d)
    P[:, 0, 0] = 0; P[:, -1, 0] = 0
    P[0, :, 0] = 0; P[-1, :, 0] = 0
    return P
