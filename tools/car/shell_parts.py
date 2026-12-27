"""Turns the carved half shell into finished body panels, glass, recesses, liners and floor."""
import numpy as np
import surface as S
from body import *
from meshlib import *


def flush_glass(B, groups, depth):
    """offset several labels together; returns {label: mesh}, outer wall"""
    allp = B.sub(groups); _, wall = sink(allp, depth, skip=lambda Q: np.abs(Q[:, 0]) < 1e-6)
    out = {}
    for g in groups:
        p = B.sub([g]); out[g] = Mesh(p.V - p.N * depth, p.T, p.N)
    return out, wall


def vec(p, f):
    o = np.zeros((len(p.V), 3)); f(p.V, o); return o


def ss(a, b, x): return S.sstep(a, b, x)


def add_shell(P, B, lod=False):
    b = 'body'
    P.add(b, 'paint', B.sub([PAINT]), both=True)
    P.add(b, 'carbon', B.sub([CARB]), both=True)
    P.add(b, 'black_plastic', B.sub([TRIM]), both=True); P.add(b, 'trim', B.sub([BLACK]), both=True)
    if not lod:
        g = B.sub([100, 101]); P.add(b, 'black_plastic', Mesh(g.V, g.T, A=.2).smooth(20), both=True)
    if lod:
        for k in (SGLASS, QGLASS, WS, RWIN): P.add(b, 'glass_dark', B.sub([k]), both=True)
        P.add(b, 'glass_dark', B.sub([FRIT]), both=True)
    else:
        for grp in ([SGLASS], [QGLASS], [WS, FRIT], [RWIN, FRIT]):
            if FRIT in grp:   # split the frit by position
                pass
        front = lambda m: m.V[m.T][:, :, 1].mean(1) > -.3
        for lab in (SGLASS, QGLASS):
            o, w = flush_glass(B, [lab], .0035); P.add(b, 'glass', o[lab], both=True); P.add(b, 'black_plastic', w.shade(.4), both=True)
        o, w = flush_glass(B, [WS, RWIN, FRIT], .003)
        P.add(b, 'glass', o[WS], o[RWIN], both=True); P.add(b, 'glass_dark', o[FRIT], both=True); P.add(b, 'black_plastic', w.shade(.4), both=True)
    # recesses: label, offset, floor material, wall material
    def dn(d): return lambda V, o: o.__setitem__((slice(None), 2), -d)
    def nost(V, o): o[:, 2] = -(.010 + .085 * ss(1.24, 1.60, V[:, 1]))
    def cutb(V, o):
        o[:, 0] = -(.016 + .115 * ss(.615, .80, V[:, 1])) * (1 - .25 * ss(.35, .17, V[:, 2]))
    def intk(V, o): o[:, 0] = -.085; o[:, 1] = -.05
    def fint(V, o): o[:, 1] = -.085; o[:, 2] = -.012
    def fsd(V, o): o[:, 1] = -.075; o[:, 0] = -.012
    def rv(V, o): o[:, 0] = -.055; o[:, 1] = .035
    R = [(COWL, dn(.016), 'black_plastic', 'black_plastic', 1), (NOST, nost, 'black_plastic', 'carbon', .55), (LOUV, dn(.045), 'black_plastic', 'black_plastic', .3),
         (CUTB, cutb, 'black_plastic', 'paint', .8), (INTK, intk, 'black_plastic', 'black_plastic', .35), (FINT, fint, 'black_plastic', 'black_plastic', .3),
         (FSIDE, fsd, 'black_plastic', 'black_plastic', .3), (RVENT, rv, 'black_plastic', 'black_plastic', .3), (GRILL, dn(.034), 'black_plastic', 'black_plastic', .35)]
    if not lod: R += [(SLIT, lambda V, o: o.__setitem__((slice(None), 1), -.014), 'black_plastic', 'black_plastic', .3), (LGAP, lambda V, o: o.__setitem__((slice(None), 1), -.008), 'black_plastic', 'black_plastic', .3),
                      (PLATE, lambda V, o: o.__setitem__((slice(None), 1), .016), 'paint', 'paint', .85), (BARB, lambda V, o: o.__setitem__((slice(None), 1), .006), 'black_plastic', 'black_plastic', .3)]
    for lab, f, mf, mw, sh in R:
        p = B.sub([lab])
        if not len(p.T): continue
        cen = (lambda Q: np.abs(Q[:, 0]) < 1e-6)
        archskip = {CUTB: lambda Q: np.abs(np.hypot(Q[:, 1] - S.YF, Q[:, 2] - S.ZF) - S.ARF) < 2e-3}.get(lab, cen)
        fl, w = sink(p, vec(p, f), skip=archskip)
        P.add(b, mf, fl.shade(sh), both=True); P.add(b, mw, w.shade(min(1, sh + .2)), both=True)
    # wheel arch returns and liners
    for lab, yc, zc, r in ((ARCHF, S.YF, S.ZF, S.ARF), (ARCHR, S.YR, S.ZR, S.ARR)):
        p = B.sub([lab])
        _, w = sink(p, vec(p, lambda V, o: o.__setitem__((slice(None), 0), -.035)), skip=lambda Q: Q[:, 2] < .1405)
        if lab == ARCHF:   # open to the cut-out behind the wheel
            c = w.V[w.T].mean(1); w = Mesh(w.V, w.T[~((c[:, 1] < S.YF) & (c[:, 2] < .600))], w.N)
        P.add(b, 'paint', w, both=True)
        n = 20 if lod else 48
        a = np.linspace(np.radians(-38), np.radians(218), n)
        xo = np.full(n, .915)
        if lab == ARCHF: xo = np.where(np.cos(a) < -.70, .815, .915)
        rr = r + .006
        prof = [(xo, rr), (xo * 0 + .80, rr + .012), (xo * 0 + .52, rr + .012), (xo * 0 + .47, rr - .03), (xo * 0 + .46, .001)]
        L = np.stack([np.stack([x if np.ndim(x) else np.full(n, x), yc + q * np.cos(a), zc + q * np.sin(a)], -1) for x, q in prof])
        L[..., 2] = np.maximum(L[..., 2], .11)
        m = loft(L, False, angle=40)
        # must face the wheel
        cn = np.array([.7, yc, zc]); f = np.cross(m.V[m.T[:, 1]] - m.V[m.T[:, 0]], m.V[m.T[:, 2]] - m.V[m.T[:, 0]])
        if (f * (cn - m.V[m.T].mean(1))).sum() < 0: m = m.flip()
        P.add(b, 'underbody', m.shade(.6), both=True)
