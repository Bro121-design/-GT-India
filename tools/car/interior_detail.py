"""Rich cabin for the cockpit camera: python interior_detail.py [--out site/assets/interior.glb] [--work dir] [--rays 220]
Build axes: x right, y forward, z up (metres, same origin as gt3rs.glb). Panels are laid out in local frames that face the driver."""
import sys, os, time, argparse, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cabin_kit import *
import surface as S
import interior_textures as IT
ap = argparse.ArgumentParser(); ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../site/assets/interior.glb')); ap.add_argument('--work', default='/tmp/claude-0/s/860201673360/scratchpad/cabin'); ap.add_argument('--rays', type=int, default=220)
a = ap.parse_args(); t0 = time.time(); os.makedirs(a.work, exist_ok=True)
ATLAS = IT.make(a.work); C = Cab(); c = 'cabin'; DX = .355; rad = np.radians
add = lambda mat, *m, at=None, node=c: C.add(node, mat, *m, at=at)
def both(mat, *ms, at=None, node=c):
    for m in ms:
        m = m.nrm(); m = m if m.UV is not None else boxuv(m, M[mat][5]); m = m if at is None else at(m); C.add(node, mat, m, m.mirror())


def pq(cell, fr, x, y, w, h=None, z=.0006, mat='print', node='cabin_print', rot_=0., uv=None):
    cx, cy, cw, ch = ATLAS[cell]; h = h or w * ch / cw; k = .5
    p = np.array([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]); R = np.array([[np.cos(rot_), -np.sin(rot_)], [np.sin(rot_), np.cos(rot_)]]); p = p @ R.T + [x, y]
    m = Mesh(np.column_stack([p, np.full(4, z)]), [(0, 1, 2), (0, 2, 3)], np.tile([0, 0, 1.], (4, 1)), None, np.array([((cx + k) / 1024, (cy + ch - k) / 512), ((cx + cw - k) / 1024, (cy + ch - k) / 512), ((cx + cw - k) / 1024, (cy + k) / 512), ((cx + k) / 1024, (cy + k) / 512)]))
    C.add(node, mat, fr(m))


def button(fr, x, y, w, h, d=.004, icon=None, mat='btn', r=.0025, isz=None, node=c, pn=None, z=0., b=.0012):
    C.add(node, mat, slab(rr(w, h, r, 3), d, b, 1, z), at=lambda m: fr(m, x, y))
    if icon: s_ = isz or min(w, h) * .92; pq(icon, fr, x, y, s_, z=z + d + .0004, node=pn or (node + '_print'))


# ================================================================ dash
wb = np.interp
_xw = np.array([0, .101, .167, .277, .38, .497, .575, .634, .698, .75]); _yw = np.array([.779, .774, .763, .731, .689, .627, .575, .532, .461, .40])
yl = lambda x: .487 - .08 * np.asarray(x) ** 2
yf = lambda x: np.maximum(np.interp(np.abs(x), _xw, _yw), yl(x) + .012)
xs = np.linspace(-.735, .735, 53); G = []
for x in xs:
    l = yl(x) + .085 * float(S.sstep(.222, .196, abs(x - DX))); f = max(yf(x), l + .012); q = lambda t: l + (f - l) * t
    G.append([(x, y, z) for y, z in ((f + .03, .880), (f + .008, .902), (q(.86), .9075), (q(.55), .909), (q(.27), .9065), (l + .034, .9035), (l + .021, .9005), (l + .008, .894), (l + .0015, .8865), (l, .878), (l + .0035, .8695), (l + .012, .864), (l + .022, .862))])
top = Sheet(G, (0, -.4, 1)); add('leather', top.m)
gap = lambda x: (np.abs(x) > .150) & (np.abs(x - DX) > .212)
def seg(path, nrm_, keep, **k):
    on = keep(path[:, 0]); i = 0
    while i < len(on):
        if on[i]:
            j = i
            while j + 1 < len(on) and on[j + 1]: j += 1
            if j - i >= 2: add('thread', ribbon(path[i:j + 1], nrm_[i:j + 1], **k))
            i = j
        i += 1
def fine(sh, j, lo, hi, n=70):
    """resample a row path of a sheet over an x range"""
    P, N = sh.rowpath(j); x = np.linspace(lo, hi, n); return np.column_stack([np.interp(x, P[:, 0], P[:, k]) for k in range(3)]), nz(np.column_stack([np.interp(x, P[:, 0], N[:, k]) for k in range(3)]))
for lo, hi, n in ((-.725, -.150, 26), (.603, .725, 7)): add('thread', ribbon(*fine(top, 7.0, lo, hi, n), w=.015, lift=.0012))
add('thread2', ribbon(*fine(top, 3.0, -.70, .70, 50), w=.012, lift=.0005))
# recessed fascia band under the lip, with thin metal strips and a light line
def band(x0, x1, mat, z0=.800, z1=.862, n=16, dy=.0215):
    x = np.linspace(x0, x1, n); y = yl(x) + dy; s_ = Sheet([[(p, q, z1), (p, q + .001, (z0 + z1) / 2), (p, q + .004, z0)] for p, q in zip(x, y)], (0, -1, 0)); add(mat, s_.m); return x, y
for x0, x1 in ((-.735, -.147), (.545, .735)):
    x, y = band(x0, x1, 'carbon'); P = lambda z, o: np.column_stack([x, y - o, np.full(len(x), z)])
    add('alu', sweep(P(.8045, -.0005), rr(.005, .0034, .0012, 2), cap=False)); add('amb', sweep(P(.8595, .0025), rr(.0032, .0022, .0008, 2), cap=False))
band(-.150, .560, 'plastic', n=10, dy=.026)
# lower dash: padded roll, then the knee panel
lo_prof = [(.024, .803), (.004, .8015), (-.007, .796), (-.013, .786), (-.0145, .772), (-.012, .752), (-.004, .722), (.010, .690), (.030, .655), (.055, .622), (.090, .595), (.150, .580), (.260, .575)]
low = Sheet([[(x, yl(x) + dy - .02 * np.exp(-(x / .17) ** 4) * 0, z) for dy, z in lo_prof] for x in np.linspace(-.735, .735, 41)], (0, -1, 0)); add('leather2', low.m)
for lo_, hi_, n in ((-.725, -.150, 26), (.18, .725, 26)): add('thread', ribbon(*fine(low, 5.0, lo_, hi_, n), w=.015))
# passenger side: airbag outline, glove box lid, plaque
D = Frame((-.42, yl(.42) - .0142, .748), (-.055, -.985, -.16)); D.o = D.o + D.M[:, 2] * .001
add('leather2', slab(rr(.42, .066, .010, 4), .0045, .003, 2), at=lambda m: D(m, 0, -.018)); add('alu', slab(rr(.070, .010, .0045, 4), .006, .0015), at=lambda m: D(m, .0, -.006, .0035))
FB = lambda x: Frame((x, yl(x) + .0215, .832), (-.16 * x, -1, .05))
pq('plaque', FB(-.33), 0, 0, .175, z=.0022, mat='printm'); pq('airbag', FB(-.690), .0, -.016, .030, z=.0016, mat='printm')


def vent(fr, w, h, n=6, vanes=7, tab=True):
    add('gun', ringframe(rr(w, h, .009, 4), .0045, .0055, .024), at=fr); add('hole', plate(rr(w - .006, h - .006, .006, 2), -.022), at=fr)
    iw, ih = w - .010, h - .009
    for k in range(vanes): add('plain', box((k + .5) / vanes * iw - iw / 2, 0, -.014, .0016, ih, .009, 0, 0), at=fr)
    for k in range(n):
        y = (k + .5) / n * ih - ih / 2; add('btn2' if k % 1 == 0 else 'btn', slab(rr(iw, .0100, .0008, 2), .0016, .0005).xf(rot('x', rad(-68)), (0, y, -.0045)), at=fr)
    if tab: add('alu', box(0, 0, .0005, .016, .0075, .010, .002), at=fr)
    y = -h / 2 - .0065
    return y


for x in (-.585, .640):
    f = FB(x); vent(f, .108 if x < 0 else .104, .050)
    if x > 0: pass
# ---- centre stack
SC = Frame((0, .4560, .8530), (.13, -.985, .10))
add('gloss', loft(np.stack([np.column_stack([inset(rr(.300, .118, .013, 5), d), np.full(28 if 0 else len(rr(.300, .118, .013, 5)), z)]) for d, z in ((.012, -.040), (.002, -.030), (0, -.012), (0, -.0015), (.0008, 0), (.0022, .0004))]), True, (False, True), 35), at=SC)
add('gun', ringframe(rr(.3012, .1192, .0135, 5), .0016, .0014, .010), at=SC)
def screen(fr, w, h, px, z=.001):
    x, y, pw, ph = px; m = Mesh([(-w / 2, -h / 2, z), (w / 2, -h / 2, z), (w / 2, h / 2, z), (-w / 2, h / 2, z)], [(0, 1, 2), (0, 2, 3)], np.tile([0, 0, 1.], (4, 1)), None, np.array([(x / 512, (y + ph) / 256), ((x + pw) / 512, (y + ph) / 256), ((x + pw) / 512, y / 256), (x / 512, y / 256)])); C.add('screens', 'screen', fr(m))
screen(SC, .284, .0998, (0, 0, 512, 180))
add('alu', knob(.0085, .009, 14), at=lambda m: SC(m, .128, -.0665, -.012))
TG_ = Frame((0, .4600, .7740), (.0, -.965, .262)); add('gloss', slab(rr(.300, .034, .006, 4), .006, .0015), at=lambda m: TG_(m, 0, 0, -.003))
for k, ic in enumerate(('damper', 'sport', 'exhaust', 'hazard', 'drs', 'esc', 'pit')):
    x = (k - 3) * .0405; f = TG_.sub(x, .001, .003, (0, .16, 1)); add('btn2', slab(rr(.0345, .0225, .003, 3), .0065, .0018, 2), at=f); pq(ic, f, 0, .001, .0175, z=.0070, mat='print' if ic == 'hazard' else 'print', node='cabin_print')
for k in range(8): add('gun', box((k - 3.5) * .0405, 0, .006, .0022, .026, .010, .0008, 1), at=TG_)
for s_ in (-1, 1): vent(Frame((s_ * .076, .4675, .7220), (0, -.955, .297)), .140, .052, 6, 9)
CL = Frame((0, .4420, .6560), (0, -.80, .60)); add('gloss', slab(rr(.300, .066, .008, 4), .008, .002), at=lambda m: CL(m, 0, 0, -.004))
for x, ic in ((-.105, 'seat'), (0, 'fan'), (.105, 'seat')):
    add('alu', knob(.0225, .004, 0, 0, 30), at=lambda m: CL(m, x, .002, .004)); add('btn2', knob(.0195, .017, 18, .001, 36), at=lambda m: CL(m, x, .002, .006)); pq(ic, CL, x, .002, .018, z=.0245); add('red', box(0, .0155, .0232, .0018, .006, .001, 0, 0), at=lambda m: CL(m, x, .002))
for x, ic in ((-.066, 'def_f'), (-.040, 'def_r'), (.040, 'ac'), (.066, 'recirc')): button(CL, x, .002, .0205, .0205, .004, ic, z=.004)
# start / stop, light switch, stitched knee pads either side of the column
f = Frame((.176, .4600, .7740), (.05, -.965, .262)); add('gun', turned([(.0215, -.004), (.0215, .003), (.0190, .0045), (.0175, .002)]), at=f); add('btn', knob(.0165, .010, 0, .001), at=f); pq('start', f, 0, 0, .026, z=.0112)
f = Frame((.640, .4350, .7740), (.05, -.97, .24)); add('gun', turned([(.0245, -.004), (.0245, .003), (.0220, .0045), (.0205, .002)]), at=f); add('btn', knob(.0195, .012, 16, .001, 32), at=f); pq('light', f, 0, 0, .021, z=.0132)
# ---- sport clock and desk piece on the dash top
CK = Frame((0, .5850, .9330), (.22, -.95, .20)); add('leather', loft(np.stack([np.column_stack([r * np.cos(np.linspace(0, 2 * np.pi, 32, endpoint=False)), r * np.sin(np.linspace(0, 2 * np.pi, 32, endpoint=False)), np.full(32, z)]) for r, z in ((.015, -.055), (.029, -.036), (.0345, -.012), (.0350, .002), (.0335, .0045))]), True, angle=40), at=CK)
add('alu', turned([(.0338, .003), (.0335, .0065), (.0318, .0075), (.0305, .0060), (.0300, .0010)], 36), at=CK); add('leather', slab(rr(.05, .05, .012, 5), .02, .004).xf(None, (0, .59, .892))); pq('clock', CK, 0, 0, .0610, z=.0012)
E0 = {'gauge_clock': CK.sub(0, 0, .0030)}
# the Open Hand of Chandigarh as a small enamelled desk piece
OH = Frame((-.118, .575, .908), (.52, -.85, .0)); add('gun', knob(.016, .006, 0, .001, 24).xf(rot('x', -np.pi / 2) @ np.eye(3), (0, 0, 0)).xf(rot('x', 0)), at=OH)
add('chrome', tube([(0, .004, 0), (0, .030, 0)], .0016, 6, up=(0, 0, 1)), at=OH)
hand = spl([(-.003, .026), (.003, .026), (.010, .030), (.0165, .037), (.0245, .0405), (.0265, .0445), (.0215, .0465), (.0145, .0452), (.0150, .056), (.0125, .0625), (.0098, .0600), (.0090, .050), (.0072, .0480), (.0068, .064), (.0040, .0695), (.0014, .0655), (.0008, .0500), (-.0010, .0495), (-.0025, .0640), (-.0055, .0670), (-.0078, .0625), (-.0072, .0470), (-.0110, .0440), (-.0190, .0520), (-.0230, .0505), (-.0200, .0440), (-.0140, .0360), (-.0090, .0300)], 72)
add('enamel', slab(hand, .0045, .0012, 1, -.0022), slab(hand * [-1, 1], .001, .0, 1, 0).xf(rot('y', np.pi), (0, 0, -.0012)), at=OH)

# ================================================================ instruments
B = Frame((DX, .4780, .8330), (0, -np.cos(rad(19)), np.sin(rad(19))))
out_ = rpoly([(-.193, -.054), (.193, -.054), (.200, .014), (.150, .053), (.060, .0680), (-.060, .0680), (-.150, .053), (-.200, .014)], [.02, .02, .03, .07, .12, .12, .07, .03], 7)
add('plastic', plate(inset(out_, -.002), 0), at=B)
R0 = [(0., 0., 0), (-.004, 1., -.004), (-.0062, 1., 0), (-.0095, 1., 0), (-.0125, .96, -.004), (-.0165, 0., -.035), (-.026, 0., -.125)]
H = []
for d, k, z in R0: P = inset(out_, d); dep = .010 + .024 * S.sstep(-.030, .050, P[:, 1]); H.append(np.column_stack([P, dep * k + z]))
hood = loft(np.stack(H[:5]), True, angle=50); add('suede2', loft(np.stack(H[3:]), True, angle=50), at=B); add('suede', hood, at=B)
P = H[4].copy(); P2 = inset(out_, -.0140); P = np.column_stack([P2, H[4][:, 2] - .013]); on = P2[:, 1] > .000; k0 = np.nonzero(~on)[0]; P = np.roll(P, -k0[-1] - 1 if on[0] else -k0[0], 0); on = P[:, 1] > .000; P = P[on]; Nn = nz(np.column_stack([np.gradient(P[:, 1]), -np.gradient(P[:, 0]), 0 * P[:, 0]])); Nn = Nn * np.sign((Nn[:, 1]).sum()); add('thread', ribbon(P, Nn, w=.013, lift=.0012), at=B)
GA = dict(tach=(0, .000, .0540), speedo=(.0905, -.004, .0425), oil=(-.0905, -.004, .0425), water=(.1540, -.0085, .0290), fuel=(-.1540, -.0085, .0290))
for n, (x, y, r) in GA.items():
    add('chrome' if n == 'tach' else 'gun', turned([(r + .0030, 0), (r + .0030, .0050), (r + .0020, .0062), (r + .0006, .0056), (r - .0008, .0010)], 44 if r > .05 else 32), at=lambda m: B(m, x, y)); pq(n, B, x, y, 2 * r, z=.0010)
E0.update(gauge_tach=B.sub(*GA['tach'][:2], .0040), gauge_speedo=B.sub(*GA['speedo'][:2], .0040), gauge_oil=B.sub(*GA['oil'][:2], .0036), gauge_water=B.sub(*GA['water'][:2], .0036), gauge_fuel=B.sub(*GA['fuel'][:2], .0036))
r = GA['tach'][2]; screen(B.sub(0, 0), 2 * r * 96 / 288, 2 * r * 41 / 288, (0, 180, 176, 76), z=.0016); C.p['screens'][-1][0].V[:] += B.M @ np.array([0, -2 * r * (207 - 144) / 288, 0])
SL = B.sub(0, .0638, .0046); screen(SL, .150, .0066, (176, 184, 336, 16), z=.0008); add('gloss', slab(rr(.158, .0098, .003, 3), .004, .001), at=lambda m: SL(m, 0, 0, -.0036))
# column shroud and stalks
W = Frame((DX, .3650, .7780), (0, -np.cos(rad(20)), np.sin(rad(20))))
q = rpoly([(-.044, .046), (.044, .046), (.056, .010), (.046, -.056), (-.046, -.056), (-.056, .010)], .02, 5); add('plastic', loft(np.stack([np.column_stack([q * k, np.full(len(q), z)]) for k, z in ((.90, -.030), (.97, -.033), (1., -.040), (1.10, -.160))]), True, (True, False), 40).flip() if 0 else orient_out(loft(np.stack([np.column_stack([q * k, np.full(len(q), z)]) for k, z in ((1.10, -.160), (1., -.040), (.97, -.033), (.90, -.030))]), True, (False, True), 40)), at=W)
for s_, y, ln, ic in ((-1, .012, .150, 'turn'), (1, .012, .150, 'wiper'), (-1, -.034, .115, 'light')):
    p = spl([(s_ * .045, y, -.062), (s_ * .085, y + .006, -.060), (s_ * ln, y + .012, -.050)], 9, closed=False); sc_ = np.array([.75, .75, .8, .9, 1.05, 1.25, 1.4, 1.45, 1.35]); add('btn', sweep(p, circ(.0052, 10, .0070), up=(0, 0, 1), scale=sc_, angle=50), at=W)
    f = W.sub(s_ * (ln - .018), y + .0105, -.0445); pq(ic, f, 0, 0, .0150, z=.0018); add('alu', tube([p[-3], p[-3] + (p[-2] - p[-3]) * .3], .0088, 12, up=(0, 0, 1), cap=False), at=W)

# ================================================================ steering wheel (its own node, turns about local z)
n = 'steering_wheel'; C.node(n, W); C.node(n + '_print', W); wa = lambda mat, *m, at=lambda q: q: [C.add(n, mat, q, at=lambda k: W(at(k))) for q in m]
na, nb = 90, 14; A = np.linspace(0, 2 * np.pi, na + 1) + np.pi / 2; sec = np.linspace(0, 2 * np.pi, nb + 1); G = []
bump = lambda t: np.exp(-(((t + np.pi) % (2 * np.pi) - np.pi) / .16) ** 2)
def rimpt(t, b, e=0.):
    g = bump(t - rad(27)) + bump(t - rad(153)); rx = .0162 + .0045 * g * (np.cos(b) < 0) * (-np.cos(b)) + e; rz = .0178 + .0025 * g + e
    x, y = np.cos(t), np.sin(t); R_ = .1820; cy = R_ * y; cy = -.1600 + .012 * np.tanh((cy + .1600) / .012) if cy < -.1600 else cy; r_ = np.hypot(R_ * x, cy); u = np.array([x, y]) ; return np.array([R_ * x + u[0] * rx * np.cos(b), cy + u[1] * rx * np.cos(b), rz * np.sin(b)])
rim = Sheet([[rimpt(t, b) for b in sec] for t in A], None, 60)
o_ = rim.m; ctr = np.column_stack([np.cos(np.arctan2(o_.V[:, 1], o_.V[:, 0])) * .1820, np.sin(np.arctan2(o_.V[:, 1], o_.V[:, 0])) * .1820, 0 * o_.V[:, 0]])
if (o_.N * (o_.V - ctr)).sum() < 0: rim.m = o_.flip()
ang = lambda p: np.degrees(np.arctan2(p[:, 1], p[:, 0])); dev = lambda p: np.minimum(np.abs(ang(p)), 180 - np.abs(ang(p)))
stripe = lambda p: (np.abs(ang(p) - 90) < 4.2); grip = lambda p: (dev(p) < 36) & ~stripe(p)
wa('yellow', rim.tris(stripe)); wa('perf', rim.tris(grip)); wa('suede2', rim.tris(lambda p: ~stripe(p) & ~grip(p)))
b_ = rad(152); P = np.array([rimpt(t, b_) for t in A]); Nn = np.array([rimpt(t, b_, .01) for t in A]) - P; wa('thread', ribbon(P[1:-1], nz(Nn)[1:-1], w=.0115, lift=.0010))
for t in (36, 144, -36, -144): i = int(round(((t - 90) % 360) / 4)); T_ = A[i]; ring = np.array([rimpt(T_, b, .0006) for b in sec[:-1]]); wa('gun', orient_out(tube(ring, .0011, 5, up=nz([-np.sin(T_), np.cos(T_), 0]), closed=True)))
hub = rpoly([(-.050, .040), (.050, .040), (.060, .004), (.040, -.050), (-.040, -.050), (-.060, .004)], [.016, .016, .02, .02, .02, .02], 5)
wa('leather', slab(hub, .030, .010, 3, -.006, dome=.004)); wa('thread2', ribbon(np.vstack([np.column_stack([inset(hub, .0085), np.full(len(hub), .0236)])] * 1 + [np.array([[*inset(hub, .0085)[0], .0236]])]), (0, 0, 1), w=.008, lift=.0006))
wa('chrome', turned([(.0215, .024), (.0210, .0290), (.0195, .0296), (.0185, .0280)], 32)); pq('badge', W, 0, -.0005, .0385, z=.0292, mat='printm', node=n + '_print')
wa('gun', slab(circ(.050, 28), .012, .002, 1, -.020))
for s_ in (1, -1):
    sp = np.array([(.046, .030), (.080, .0235), (.120, .0215), (.1720, .0310), (.1735, .0), (.1690, -.0340), (.120, -.0265), (.086, -.0290), (.046, -.040)]) * [s_, 1]; sp = rpoly(sp[::s_], .008, 4); wa('gun', slab(sp, .0135, .0035, 2, -.009))
    pod = rpoly((np.array([(.066, .0175), (.112, .0160), (.1400, .0170), (.1420, -.0190), (.112, -.0215), (.070, -.0230)]) * [s_, 1])[::s_], .006, 4); wa('gloss', slab(pod, .0075, .002, 1, .001))
    for i, ic in enumerate(('phone', 'volp', 'next', 'volm') if s_ < 0 else ('menu', 'drs', 'tc', 'pit')): button(W, s_ * (.0880 if i % 2 == 0 else .1220), .0070 if i < 2 else -.0105, .0285, .0142, .0038, ic, 'btn2', .003, .0135, n, z=.0082)
    bs = rpoly((np.array([(.020, -.036), (.036, -.036), (.0580, -.1600), (.0330, -.1640)]) * [s_, 1])[::-s_], .004, 3); wa('gun', slab(bs, .0100, .003, 1, -.010))
    for y in (-.075, -.092, -.109): wa('hole', slab(circ(.0045, 10) + [s_ * (.031 + (-.055 - y) * .14 + .004), y], .0004, 0, 1, .0002))
    wa('gun', turned([(.0175, .002), (.0175, .0065), (.0160, .0080), (.0145, .0070)], 26), at=lambda m: m.xf(None, (s_ * .0690, -.0510, 0))); wa('gun', slab(rpoly((np.array([(.048, -.030), (.080, -.026), (.090, -.052), (.069, -.070), (.050, -.052)]) * [s_, 1])[::s_] if s_ < 0 else np.array([(.048, -.030), (.080, -.026), (.090, -.052), (.069, -.070), (.050, -.052)])[::-1], .008, 3), .010, .002, 1, -.007))
    wa('yellow' if s_ > 0 else 'blue', knob(.0135, .0130, 14, .0008, 28), at=lambda m: m.xf(None, (s_ * .0690, -.0510, .004))); wa('btn', knob(.0095, .0030, 0, .0004, 20), at=lambda m: m.xf(None, (s_ * .0690, -.0510, .0168)))
    pq('ring', W, s_ * .0690, -.0510, .0170, z=.0206, node=n + '_print')
    wa('gun', turned([(.0105, .002), (.0105, .0060), (.0092, .0068)], 18), at=lambda m: m.xf(None, (s_ * .0720, .0335, 0))); wa('red' if s_ > 0 else 'btn2', knob(.0082, .0110, 0, .001, 18), at=lambda m: m.xf(None, (s_ * .0720, .0335, .001)))
    # paddles: carbon blades on their own pivots
    pn = 'paddle_R' if s_ > 0 else 'paddle_L'; PF = W.sub(s_ * .060, .006, -.030); C.node(pn, PF); pd = rpoly((np.array([(.004, -.016), (.070, -.040), (.100, -.030), (.1030, .018), (.0900, .062), (.0660, .070), (.040, .022), (.004, .014)]) * [s_, 1])[::s_], .010, 4)
    C.add(pn, 'carbon', PF(slab(pd, .0045, .0014, 1))); C.add(pn, 'gun', PF(box(s_ * .012, 0, .004, .028, .022, .008, .002)))
    pq('plus' if s_ > 0 else 'minus', PF, s_ * .0800, .0420, .0240, z=.0052, node=n + '_print')

# ================================================================ console
yy = np.array([.475, .440, .400, .355, .300, .240, .160, .060, -.060, -.200, -.400, -.62]); zz = np.interp(yy, [-.62, .16, .24, .30, .355, .40, .44, .475], [.505, .515, .524, .545, .582, .620, .640, .655]); hw = np.interp(yy, [-.62, .2, .475], [.115, .125, .150])
sec_ = lambda w, z: [(-w - .006, .18), (-w - .002, z - .06), (-w, z - .022), (-w + .006, z - .006), (-w + .018, z), (0, z + .001), (w - .018, z), (w - .006, z - .006), (w, z - .022), (w + .002, z - .06), (w + .006, .18)]
tun = Sheet([[(x, y, z) for x, z in sec_(w, zt)] for y, zt, w in zip(yy, zz, hw)], (0, -.2, 1)); add('leather2', tun.m)
for j in (3.6, 6.4): P, N = tun.colpath(j, 3) if 0 else (None, None)
for j in (3.7, 6.3):
    P = np.array([(1 - (j % 1)) * tun.G[i, int(j)] + (j % 1) * tun.G[i, int(j) + 1] for i in range(len(yy))]); N = np.array([(1 - (j % 1)) * tun.N[i, int(j)] + (j % 1) * tun.N[i, int(j) + 1] for i in range(len(yy))]); add('thread', ribbon(P[2:], N[2:], w=.014))
KF = Frame((0, .155, .516), (0, -.02, 1), (0, 1, 0)); add('carbon', slab(rr(.150, .200, .014, 5), .005, .002), at=lambda m: KF(m, 0, 0, -.001)); add('alu', ringframe(rr(.062, .078, .012, 5), .004, .0065, 0), at=lambda m: KF(m, 0, .035, .0))
boot = [(.027, .034, .004), (.0265, .0325, .016), (.0215, .0265, .024), (.0205, .024, .036), (.0145, .017, .043), (.0135, .015, .054), (.0085, .0085, .062), (.0070, .0070, .070)]
add('suede2', loft(np.stack([np.column_stack([rr(2 * w, 2 * h, min(w, h) * .75, 4) + [0, .035], np.full(16 if 0 else len(rr(2 * w, 2 * h, min(w, h) * .75, 4)), z)]) for w, h, z in boot]), True, angle=60), at=KF)
add('alu', tube([(0, .035, .064), (0, .033, .086)], .0062, 12, up=(0, 1, 0)), at=KF); LV = KF.sub(0, .032, .084, (0, -.18, 1)); add('leather', slab(rr(.036, .050, .014, 5), .034, .012, 3, dome=.002), at=LV); add('alu', ringframe(rr(.030, .044, .011, 5), .0024, .0012, 0), at=lambda m: LV(m, 0, 0, .0336)); add('thread', ribbon([(0, -.0255, .004), (0, -.0262, .016), (0, -.0252, .028)], (0, -1, 0), w=.010, lift=.0008), at=LV)
pq('gate', KF, 0, .086, .080, z=.0055)
for k, ic in enumerate(('park', 'hold', 'auto')): button(KF, (k - 1) * .042, -.036, .034, .022, .005, ic, 'btn2', .003, .019, z=.004)
for k, ic in enumerate(('exhaust', 'damper')): button(KF, (k - .5) * .042, -.070, .034, .022, .005, ic, 'btn2', .003, .019, z=.004)
for y in (.010, -.078):
    f = Frame((0, y, .517), (0, 0, 1), (0, 1, 0)); add('gun', turned([(.0425, 0), (.0425, .003), (.0405, .0045), (.0380, .003), (.0375, -.055)], 30), at=f); add('hole', plate(circ(.038, 20), -.052), at=f); add('rubber', turned([(.0372, -.0515), (.022, -.050), (.004, -.0515)], 20), at=f)
# a clay kulhad of tea in the front holder
kc = Frame((0, .010, .468), (0, 0, 1), (0, 1, 0)); add('clay', turned([(.020, 0), (.0245, .006), (.0262, .022), (.0268, .040), (.0300, .062), (.0322, .078), (.0315, .0795), (.0300, .078), (.0268, .060), (.0262, .050)], 26), at=kc); add('wood', plate(circ(.0265, 20), .058), at=kc)
f = Frame((0, -.270, .515), (0, 0, 1), (0, 1, 0)); q = rr(.190, .270, .030, 6); add('leather', slab(q, .048, .016, 3, dome=.006), at=f); add('thread', ribbon(np.vstack([np.column_stack([inset(q, .019), np.full(len(q), .0480)]), [*inset(q, .019)[0], .0480]]), (0, 0, 1), w=.013), at=f)

# ================================================================ doors (right side built, mirrored)
zc = np.array([.200, .300, .330, .430, .465, .520, .575, .600, .612, .640, .655, .663, .667, .672, .700, .760, .800, .812, .822, .838, .853, .864, .870, .872]); base = np.interp(zc, [.20, .33, .46, .52, .60, .67, .70, .80, .812, .822, .838, .853, .864, .870, .872], [.735, .722, .722, .735, .738, .738, .742, .742, .736, .729, .727, .733, .746, .764, .786])
arm = np.interp(zc, [.575, .600, .612, .640, .655, .663, .667, .672], [0, .030, .054, .070, .073, .070, .062, 0]); pock = np.interp(zc, [.300, .330, .430, .465], [0, .030, .030, 0])
ys = np.array([.62, .54, .47, .40, .35, .30, .26, .235, .215, .19, .15, .10, .05, 0, -.05, -.10, -.15, -.20, -.25, -.30, -.34, -.37, -.395, -.42, -.48, -.56, -.64]); fa = lambda y: float(S.sstep(.265, .170, y) * S.sstep(-.420, -.345, y)); fp = lambda y: float(S.sstep(.30, .22, y) * S.sstep(-.50, -.42, y))
dfy = lambda y: -.055 * S.sstep(.30, .60, y)
card = Sheet([[(b_ + dfy(y) * (z < .85) - ar * fa(y) - po * fp(y), y, z + .010 * S.sstep(.1, .45, y) * (z > .8)) for b_, ar, po, z in zip(base, arm, pock, zc)] for y in ys], (-1, 0, .1))
zone = {'plastic': lambda p: p[:, 2] < .600, 'leather2': lambda p: (p[:, 2] >= .600) & (p[:, 2] < .6715), 'suede': lambda p: (p[:, 2] >= .6715) & (p[:, 2] < .809), 'leather': lambda p: p[:, 2] >= .809}
for k, f_ in zone.items(): both(k, card.tris(lambda p, f_=f_: f_(p - np.column_stack([0 * p[:, 0], 0 * p[:, 0], .010 * S.sstep(.1, .45, p[:, 1]) * (p[:, 2] > .806)]))))
P, N = card.colpath(18.4) if 0 else (None, None)
def dseam(j, i0, i1, mat='thread', w=.014):
    f = j % 1; k = int(j); y = np.linspace(ys[i0], ys[i1], 24); L = card.G[:, k] * (1 - f) + card.G[:, k + 1] * f; Nn = card.N[:, k] * (1 - f) + card.N[:, k + 1] * f; P = np.column_stack([np.interp(-y, -ys, L[:, q]) for q in range(3)]); Nn = nz(np.column_stack([np.interp(-y, -ys, Nn[:, q]) for q in range(3)])); both(mat, ribbon(P, Nn, w=w))
dseam(17.6, 2, 24); dseam(9.4, 9, 20)
DF = lambda y, z, dx=0.: Frame((.742 + dfy(y) - dx, y, z), (-1, 0, 0))      # local x runs towards the rear on the right door
x = np.linspace(.50, -.40, 12); both('carbon', Sheet([[(.7405 + dfy(y), y, .752), (.7375 + dfy(y), y, .745), (.7375 + dfy(y), y, .705), (.7405 + dfy(y), y, .698)] for y in x], (-1, 0, 0)).m); both('alu', sweep(np.column_stack([.7365 + dfy(x), x, 0 * x + .7535]), rr(.003, .004, .001, 2)))
f = DF(.050, .728, .004); both('gun', ringframe(rr(.105, .034, .012, 5), .003, .003, 0), at=f); both('hole', plate(rr(.099, .028, .010, 4), .0006), at=f); both('alu', slab(rr(.070, .013, .005, 4), .008, .003, 2, .001), at=lambda m: f(m, .008, .001))
f = Frame((.678, .070, .6665), (0, 0, 1), (0, 1, 0)); both('gloss', slab(rr(.040, .150, .008, 4), .004, .0012), at=f)
for k, y in enumerate((.050, .018)): both('btn2', slab(rr(.026, .024, .003, 3), .006, .002, 2).xf(rot('x', .12)), at=lambda m: f(m, 0, y, .003))
for k, (y, ic) in enumerate(((-.014, 'lock'), (-.040, 'mirror'))): both('btn2', slab(rr(.026, .019, .003, 3), .004, .0012), at=lambda m: f(m, 0, y, .003))
for y, ic, z in ((.050, 'window', .0104), (.018, 'window', .0104), (-.014, 'lock', .0076), (-.040, 'mirror', .0076)): pq(ic, f, 0, y, .016, z=z)
pl = np.array([(.690, -.235, .672), (.672, -.245, .690), (.664, -.262, .700), (.664, -.300, .700), (.672, -.318, .690), (.690, -.328, .672)]); both('web', sweep(spl(pl, 15, closed=False), rr(.0022, .024, .0008, 2), up=(-1, 0, 0) if 0 else (0, 0, 1)))
f = Frame((.7365 + dfy(.40), .395, .520), (-.98, -.18, 0)); both('gun', ringframe(circ(.072, 36), .005, .006, .002), at=f); both('perf', turned([(.069, .003), (.045, .0055), (.0, .0065)][:2] + [(.001, .0065)], 30, 60), at=f)
# sail panel: tweeter ahead of the side window
f = Frame((.748, .355, .905), (-.86, -.48, .12)); both('plastic', slab(rpoly([(-.050, -.034), (.034, -.034), (.018, .020), (-.018, .046)], .012, 4), .012, .004, 2, -.012), at=f); both('gun', turned([(.0225, 0), (.0225, .003), (.0205, .0045), (.0190, .002)], 26), at=lambda m: f(m, -.006, -.008)); both('perf', plate(circ(.0195, 20), .0018), at=lambda m: f(m, -.006, -.008))

# ================================================================ pillars, rails, header, roof
rail = np.array([(.760, .440, .862), (.742, .412, .895), (.722, .385, .940), (.692, .335, 1.004), (.657, .283, 1.056), (.622, .222, 1.108), (.596, .140, 1.150), (.582, .030, 1.176), (.566, -.110, 1.193), (.556, -.260, 1.194), (.556, -.420, 1.180), (.568, -.505, 1.150), (.620, -.520, 1.080), (.690, -.525, .985), (.752, -.525, .880)])
pil = spl(rail, 46, closed=False); s_ = np.linspace(0, 1, 46); wide = np.interp(s_, [0, .10, .30, .42, .62, .72, .80, 1], [.036, .031, .026, .024, .020, .024, .036, .048]); upv = nz(np.column_stack([-.75 + 0 * s_, np.interp(s_, [0, .35, .6, 1], [-.75, -.35, 0, .15]), np.interp(s_, [0, .3, .5, .72, 1], [0, -.35, -.55, -.35, 0])]))
sec_p = np.column_stack([np.array([-1, -.92, -.66, -.25, .25, .66, .92, 1, .9, -.9]), np.array([-.10, .30, .62, .78, .78, .62, .30, -.10, -.5, -.5])]); t_, sd, u_ = frames(pil, upv); Gp = pil[:, None] + sd[:, None] * (sec_p[None, :8, :1] * wide[:, None, None]) + u_[:, None] * (sec_p[None, :8, 1:] * .017)
psh = Sheet(Gp, (-.7, -.2, -.2), 60); both('suede', psh.m)
P = Gp[:, 1:3].mean(1) if 0 else Gp[:, 5]; N = psh.N[:, 5]; both('thread2', ribbon(P[1:30], N[1:30], w=.011, half=0, lift=.0008))
f = Frame(pil[9] + u_[9] * .0135, u_[9], t_[9]); pq('airbag', f, 0, 0, .026, z=.0012, mat='printm', rot_=np.pi / 2)
Hy = lambda x: .300 - .150 * x * x - .30 * np.maximum(np.abs(x) - .42, 0) ** 1.3; Hz = lambda x: 1.2280 - .175 * x * x - 1.1 * np.maximum(np.abs(x) - .42, 0) ** 1.7
Xe = lambda y: np.interp(y, [-1., -.5, -.25, -.1, .04, .15, .24], [.52, .556, .556, .566, .582, .597, .632]); Ze = lambda y: np.interp(y, [-1., -.5, -.26, -.11, .03, .14, .222, .30], [1.135, 1.172, 1.200, 1.200, 1.184, 1.158, 1.116, 1.05])
rows = [0, .006, .02, .05, .09, .14, .20, .28, .38, .50, .64, .80, 1.]; us = np.linspace(-1, 1, 29); us = np.sign(us) * np.abs(us) ** .85; G = []
for t in rows:
    R_ = []
    for u in us:
        x = u * .61; 
        for _ in range(4): y = Hy(x) * (1 - t) - 1.0 * t; x = u * Xe(y)
        zt = float(S.TG(np.abs(x), y)) - .020 + .030 * float(S.sstep(.02, .26, y)); zt = min(zt, 1.262); e = 1 - abs(u) ** 7; z = Ze(y) + (zt - Ze(y)) * e ** .7 if e > 0 else Ze(y); w = float(S.sstep(.05, 0, t)); z = z * (1 - w) + Hz(x) * w - (.004 if t < .001 else 0); R_.append((x, y, z))
    G.append(R_)
roof = Sheet(G, (0, 0, -1), 60); add('roof', roof.m)
for j in (8.5, 19.5):
    k = int(j); P = (roof.G[:, k] + roof.G[:, k + 1]) / 2; N = nz(roof.N[:, k] + roof.N[:, k + 1]); add('thread2', ribbon(P[3:], N[3:], w=.013, lift=.0012))
x = np.linspace(-.610, .610, 33); hp = np.column_stack([x, Hy(x), Hz(x)]); add('suede', sweep(hp, rr(.022, .016, .0070, 4), up=(0, .3, 1), cap=False, angle=60))
roofz = lambda x, y: float(np.interp(y, roof.G[::-1, np.abs(roof.G[0, :, 0] - x).argmin(), 1], roof.G[::-1, np.abs(roof.G[0, :, 0] - x).argmin(), 2]))
# sun visors
for sx in (1, -1):
    x0 = sx * .350; y0 = .205; za, zb = roofz(x0, .265), roofz(x0, .135); f = Frame((x0, y0, (za + zb) / 2 - .010), nz([.06 * sx, (za - zb) / .13, -1.]), (0, 1, 0)); f.M[:, 0] *= 1; q = rpoly([(-.165, -.060), (.165, -.060), (.165, .036), (.120, .058), (-.165, .058)] if (f.M[0, 0] * sx > 0) else [(-.165, -.060), (.165, -.060), (.165, .058), (-.120, .058), (-.165, .036)], .016, 5)
    add('leather2', slab(q, .013, .005, 3, dome=.0), at=f); add('thread2', ribbon(np.vstack([np.column_stack([inset(q, .0075), np.full(len(q), .0130)]), [*inset(q, .0075)[0], .0130]]), (0, 0, 1), w=.009, lift=.0005), at=f)
    sv = 1 if sx > 0 else -1; add('plastic', slab(rr(.120, .060, .008, 4), .003, .0012), at=lambda m: f(m, sv * .036, -.004, .0125)); add('gun', slab(rr(.022, .005, .002, 3), .002, .0006), at=lambda m: f(m, sv * .036, -.028, .0155)); pq('visor', f, -.112 * f.M[0, 0] * sx if 0 else -sv * .066, -.010, .066, z=.0136, mat='printm', rot_=np.pi)
    add('gun', tube([(-.165, .052, .004), (-.182, .053, .003)], .004, 8), tube([(.165, .052, .004), (.182, .053, .003)], .004, 8), at=f)
# overhead console: map lamps, switches, microphone slots
za, zb = roofz(0, .245), roofz(0, .115); OC = Frame((0, .180, (za + zb) / 2 - .006), nz([0, (za - zb) / .13, -1.]), (0, 1, 0)); OD = Frame(OC.o, OC.M[:, 2], (0, -1, 0)); add('plastic', slab(rr(.150, .115, .018, 5), .012, .005, 2), at=OC)
for s_ in (-1, 1): add('lamp', slab(rr(.036, .024, .006, 4), .002, .0008), at=lambda m: OC(m, s_ * .046, .020, .0115)); add('gun', ringframe(rr(.040, .028, .007, 4), .002, .003, 0), at=lambda m: OC(m, s_ * .046, .020, .0112)); button(OD, s_ * .046, .016, .026, .014, .003, 'light', 'btn2', isz=.012, z=.0115)
for k in range(5): add('hole', slab(rr(.0016, .016, .0006, 2), .0004, 0), at=lambda m: OC(m, (k - 2) * .005, .020, .0116))
add('red', slab(rr(.026, .014, .003, 3), .003, .001), at=lambda m: OC(m, 0, -.016, .0115))
# grab handle, passenger side, and coat hooks
P = np.array([(-.556, .030, 1.186), (-.540, .022, 1.166), (-.533, -.010, 1.160), (-.530, -.060, 1.162), (-.532, -.098, 1.168), (-.548, -.108, 1.192)]); add('leather', sweep(spl(P, 17, closed=False), circ(.0068, 10, .0095), up=(1, 0, 0), angle=60))

# ================================================================ rear-view mirror, charm, stickers, ceramic band
E_ = np.array([DX, -.175, 1.085]); mo = np.array([0, .2700, 1.1420]); MF = Frame(mo, nz(nz(E_ - mo) + np.array([0, -1., -.012])))
q = rpoly([(-.113, -.026), (.113, -.026), (.120, .010), (.106, .032), (-.106, .032), (-.120, .010)], [.018, .018, .03, .02, .02, .03], 6); add('plastic', orient_out(loft(np.stack([np.column_stack([inset(q, d), np.full(len(q), z)]) for d, z in ((.026, -.036), (.012, -.030), (.003, -.016), (0, -.004), (.0006, .0010), (.0022, .0022), (.0034, .0016))]), True, (True, True), 45)), at=MF)
gl = inset(q, .0036); gm = plate(gl, .0021); gm.UV = np.column_stack([gm.V[:, 0], gm.V[:, 1]]); C.add('mirrors', 'mirror', MF(gm))
add('gloss', slab(rr(.026, .0050, .002, 3), .0008, .0003), at=lambda m: MF(m, .0, -.0236, .0020)); add('amb', slab(circ(.0010, 8), .0008, 0), at=lambda m: MF(m, .009, -.0236, .0026))
add('plastic', orient_out(sweep(spl([MF.pt(0, .004, -.034), MF.pt(0, .020, -.050), (0, .322, 1.196)], 9, closed=False), circ(.0085, 10), up=(0, 1, 0), scale=np.linspace(1.25, 1, 9)))); add('plastic', slab(rr(.070, .060, .012, 4), .020, .006, 2), at=Frame((0, .336, 1.192), (0, -.75, -.66), (0, 1, 0)))
WS = lambda x, y: np.array([x, y, float(S.TG(np.abs(x), y)) - .004])
def wsf(x, y):
    e = .004; p = WS(x, y); u = WS(x + e, y) - WS(x - e, y); v = WS(x, y + e) - WS(x, y - e); n_ = nz(np.cross(u, v)); n_ = n_ if n_[2] < 0 else -n_; return Frame(p, n_, (0, 0, 1))
pq('toll', wsf(.105, .372), 0, 0, .062, mat='printm'); pq('tax', wsf(-.085, .385) if 0 else wsf(-.300, .385), 0, 0, .046, mat='printm')
x = np.linspace(-.60, .60, 33); g0 = [WS(k, Hy(k) + .004) for k in x]; g1 = [WS(k, Hy(k) + .034) for k in x]; g0 = [np.array([p[0], p[1], max(p[2], Hz(p[0]) - .003)]) for p in g0]; add('gloss', Sheet(np.stack([g0, g1], 1), (0, -1, -1)).m)
for k in np.arange(-.585, .5851, .0160): pq('dots', wsf(k, Hy(k) + .034 + .0125), 0, 0, .0161, .0340, z=.0, mat='printm')
CH = Frame((.012, .262, 1.1080), (0, -1, 0)); C.node('charm', CH); ca = lambda mat, *m: [C.add('charm', mat, CH(k)) for k in m]
ca('gold', tube([(0, .009, 0), (0, 0, 0), (0, -.022, 0)], .0009, 5, up=(0, 0, 1)))
ball = lambda r, y, k=1.: turned([(r * np.sin(t) + 1e-5, y - r * k * np.cos(t)) for t in np.linspace(0, np.pi, 8)], 14, 60).xf(rot('x', -np.pi / 2) if 0 else np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float))
ca('gold', ball(.0042, -.024)); ca('silkt', ball(.0068, -.0345)); ca('gold', ball(.0040, -.0438)); ca('silkm', ball(.0068, -.0535))
def tassel(x, z, y0, ln, r, mat):
    n_ = 22; t = np.linspace(0, 2 * np.pi, n_, endpoint=False); rb = 1 + .16 * np.sign(np.sin(t * 11)); S_ = [np.column_stack([x + q * rb * np.cos(t), np.full(n_, y0 - k * ln), z + q * rb * np.sin(t)]) for k, q in ((0, r * .35), (.08, r * .75), (.20, r * .62), (.55, r * .85), (1, r * 1.05))]; ca(mat, orient_out(loft(np.stack(S_), True, (True, True), 30))); ca('gold', orient_out(tube(np.column_stack([x + r * .72 * np.cos(t[::2]), 0 * t[::2] + y0 - .19 * ln, z + r * .72 * np.sin(t[::2])]), .0010, 5, up=(0, 1, 0), closed=True)))
tassel(0, 0, -.060, .046, .0082, 'silkm'); tassel(-.0105, .002, -.060, .036, .0060, 'silky'); tassel(.0105, -.001, -.060, .036, .0060, 'silkt')
# side mirror glass, a skin over the plain one of the body
q = rpoly([(.824, .953), (.992, .974), (.994, 1.056), (.824, 1.046)], .018); V = np.column_stack([q[:, 0], .5335 + .806 * .19 - .19 * q[:, 0] - .0016, q[:, 1]]); V[:, [0]] = V[:, [0]]
def sideglass(sx):
    P = V * [sx, 1, 1]; c0 = P.mean(0); n0 = nz(nz(E_ - c0) + nz(np.array([sx * .13, -1., .012]))); m = Mesh(P, tri_poly(P)).smooth(); m = m if m.N[:, 1].mean() < 0 else m.flip(); m.N = nz(n0 + (m.V - c0) * [1.1, 0, .9]); m.UV = m.V[:, [0, 2]]; return m      # normals set for the driver's eye, slightly convex
C.add('mirrors', 'mirror', sideglass(1), sideglass(-1))

# ================================================================ seats, harness, cage, footwell
def seat(cx, full=True):
    path = spl(np.array([(.26, .330), (.15, .345), (-.01, .315), (-.14, .300), (-.215, .345), (-.275, .52), (-.345, .74), (-.415, .95), (-.455, 1.060)]), 30, closed=False); s = np.linspace(0, 1, 30); t = nz(np.gradient(path, axis=0)); up = np.column_stack([-t[:, 1], t[:, 0]])
    hw = np.interp(s, [0, .1, .4, .6, .78, .86, 1], [.215, .245, .240, .262, .235, .150, .115]); bo = np.interp(s, [0, .12, .35, .55, .78, .88, 1], [.020, .075, .060, .105, .045, .012, .008]); u = np.array([-1, -.93, -.82, -.68, -.56, -.50, -.25, 0, .25, .50, .56, .68, .82, .93, 1]); F, K = [], []
    for i in range(30):
        pad = .006 * np.abs(np.sin(s[i] * 34)) * (np.abs(u) < .52) - .006 * (np.abs(np.abs(u) - .53) < .035); v = bo[i] * np.abs(u) ** 3.2 + pad; pt = lambda q, vv: np.column_stack([cx + q * hw[i], path[i, 0] + up[i, 0] * vv, path[i, 1] + up[i, 1] * vv]); F.append(pt(u, v)); K.append(pt(u * 1.04, v * .85 - .045))
    F, K = np.array(F), np.array(K); fs = Sheet(F, (0, .5, .8), 60); lx = lambda p: np.abs(p[:, 0] - cx) / np.interp(p[:, 2] * 0 + 1, [0, 1], [1, 1]); wd = lambda p: np.interp(-p[:, 1], -path[:, 0], hw) * .53
    add('perf', fs.tris(lambda p: lx(p) < wd(p))); add('leather', fs.tris(lambda p: lx(p) >= wd(p)))
    k = loft(np.concatenate([F[:, :1], K, F[:, -1:]], 1), False, angle=60); k = k if k.N[:, 1][k.V[:, 2] > .7].mean() < 0 else k.flip(); add('carbon2', k if full else None); m_ = len(u); e_ = Mesh(np.vstack([F[-1], K[-1]]), np.concatenate([np.stack([np.arange(m_ - 1), np.arange(1, m_), np.arange(m_ + 1, 2 * m_)], 1), np.stack([np.arange(m_ - 1), np.arange(m_ + 1, 2 * m_), np.arange(m_, 2 * m_ - 1)], 1)])).smooth(); add('leather', e_ if e_.N[:, 2].mean() > 0 else e_.flip())
    for sx in (-1, 1):
        j = 4.5 if sx < 0 else 9.5; k = int(j); P = (F[:, k] + F[:, k + 1]) / 2; add('thread', ribbon(P[2:-3], nz(fs.N[:, k] + fs.N[:, k + 1])[2:-3], w=.014, lift=.0035))
        if full:
            pth = spl(np.array([(-.195, .345), (-.235, .46), (-.300, .66), (-.362, .84), (-.392, .935), (-.440, .945)]), 14, closed=False); L_ = np.stack([np.column_stack([cx + sx * .070 + e + 0 * pth[:, 0], pth[:, 0] + .030, pth[:, 1] + .010]) for e in (-.0235, .0235)], 1); add('web', Sheet(L_, (0, 1, .3)).m)
            bk = Frame((cx + sx * .070, -.262, .640), (0, .95, .30)); add('alu', ringframe(rr(.060, .036, .004, 3), .006, .006, 0), at=lambda m: bk(m, 0, 0, .010))
            P = np.array([(cx + sx * .235, -.160, .36), (cx + sx * .13, -.115, .385), (cx + sx * .03, -.100, .390)]); add('web', Sheet(np.stack([P + [0, .022, -.004], P - [0, .022, -.012]], 1), (0, .3, 1)).m)
    if full: f = Frame((cx, -.100, .398), (0, .35, .94), (0, 1, 0)); add('gun', knob(.030, .014, 0, .001, 24), at=f); add('red', slab(rr(.050, .012, .004, 3), .005, .002), at=lambda m: f(m, 0, 0, .0135))
seat(-DX); seat(DX, False)
hoop = spl(np.array([(-.66, -.545, .20), (-.665, -.545, .70), (-.640, -.545, .95), (-.550, -.540, 1.135), (-.40, -.538, 1.185), (0, -.538, 1.200), (.40, -.538, 1.185), (.550, -.540, 1.135), (.640, -.545, .95), (.665, -.545, .70), (.66, -.545, .20)]), 40, closed=False); add('cage', tube(hoop, .0190, 9, up=(0, 1, 0)), tube([(-.65, -.545, .88), (.65, -.545, .88)], .0190, 9), tube([(-.60, -.55, .30), (.55, -.55, 1.10)], .0190, 9))
for s_ in (1, -1): add('cage', tube([(s_ * .50, -.55, 1.150), (s_ * .42, -1.25, .845)], .0190, 9)); add('webk', tube([(s_ * .42, -.545, .88), (s_ * .42, -.56, .86)], .030, 10, up=(0, 0, 1)))
def quad(a_, b_, c_, d_, mat, up, nx=8, ny=5):
    P = np.array([a_, b_, c_, d_], float); s, t = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny), indexing='ij'); s, t = s[..., None], t[..., None]; add(mat, Sheet((P[0] * (1 - s) + P[1] * s) * (1 - t) + (P[3] * (1 - s) + P[2] * s) * t, up).m)
quad((-.74, .93, .175), (.74, .93, .175), (.74, -.60, .175), (-.74, -.60, .175), 'carpet', (0, 0, 1), 9, 7); quad((-.80, .92, .17), (.80, .92, .17), (.80, .90, .88), (-.80, .90, .88), 'carpet', (0, -1, 0)); quad((-.78, -.58, .17), (.78, -.58, .17), (.78, -.66, .72), (-.78, -.66, .72), 'carpet', (0, 1, 0)); quad((-.78, -.65, .72), (.78, -.65, .72), (.60, -1.45, .83), (-.60, -1.45, .83), 'suede', (0, 0, 1))
for s_ in (1, -1): quad((s_ * .742, .93, .17), (s_ * .742, .55, .17), (s_ * .742, .55, .86), (s_ * .742, .93, .86), 'carpet', (-s_, 0, 0), 4, 4); quad((s_ * .76, -.60, .55), (s_ * .60, -1.45, .55), (s_ * .60, -1.45, 1.02), (s_ * .76, -.60, .90), 'suede', (-s_, 0, 0), 5, 4)
for s_ in (1, -1):
    f = Frame((s_ * .42, .47, .178), (0, 0, 1), (0, 1, 0)); q = rr(.42, .62, .05, 6); add('mat', slab(q, .010, .004, 1), at=f); add('red', orient_out(tube(np.column_stack([q, np.full(len(q), .007)]), .0035, 5, closed=True)), at=f); add('rubber', slab(rr(.20, .15, .02, 4), .003, .001), at=lambda m: f(m, 0, -.12, .010))
    for k in range(7): add('rubber', slab(rr(.17, .006, .002, 2), .003, .001), at=lambda m: f(m, 0, -.12 + (k - 3) * .018, .012))
for nme, x, w, h in (('pedal_brake', DX - .055, .090, .070), ('pedal_gas', DX + .075, .052, .130)):
    f = Frame((x, .700, .330), (0, -.86, .50)); C.node(nme, f); C.add(nme, 'alu', f(slab(rr(w, h, .008, 4), .006, .002)))
    for i in range(int(h / .013)): C.add(nme, 'rubber', f(slab(rr(w - .012, .0055, .002, 2), .0030, .001).xf(None, (0, (i + .5) * .013 - int(h / .013) * .0065, .0055))))
    C.add(nme, 'gun', f(tube([(0, .02, -.004), (0, .12, -.05), (0, .30, -.06)], .008, 8, up=(1, 0, 0))))
add('alu', slab(rr(.075, .170, .012, 4), .006, .002), at=Frame((DX - .185, .715, .310), (0, -.86, .50)))

# ================================================================ light bake and export
_c = {}
for _m, _b, _x in C.p['cabin']: _k = (round(float(_x[0, 0]) * 16), tuple(np.round(_b[0], 4))); _c[_k] = _c.get(_k, 0) + len(_m.V)
_n = {(v[1], tuple(np.round(v[0], 4))): k for k, v in M.items()}; print('cabin vertices', dict(sorted(((_n.get(k, k), v) for k, v in _c.items()), key=lambda q: -q[1])))
print('built', round(time.time() - t0, 1), 's', {k: sum(len(m[0].T) for m in v) for k, v in C.p.items()}, flush=True)
cache = a.work + '/shell.npz'
if not os.path.exists(cache):
    import body; bd = body.carve(False); np.savez(cache, V=bd.V, T=bd.T, L=bd.L)
import body as BD
z_ = np.load(cache); keep = ~np.isin(z_['L'], (BD.SGLASS, BD.QGLASS, BD.WS, BD.RWIN)) & (z_['V'][z_['T']][:, :, 2].max(1) < .915); sh = Mesh(z_['V'], z_['T'][keep], z_['N'] if 'N' in z_ else np.zeros_like(z_['V']) + [0, 0, 1.])
vis = bake(C, [sh, sh.mirror(), Mesh([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [(0, 1, 2), (0, 2, 3)])], a.rays)
print('bake', round(time.time() - t0, 1), 's', flush=True)
tex = lambda i: dict(baseColorTexture=dict(index=i)); mk = lambda n, **k: dict(name=n, pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=.6, **k))
mt = {k: dict(i=0, uv='tile', gltf=mk('cabin', **tex(0))) for k in C.p}
for k in ('cabin_print', 'steering_wheel_print'): mt[k] = dict(i=1, uv='direct', gltf=dict(mk('cabin_print', **tex(1)), alphaMode='BLEND'), node='cabin' if k == 'cabin_print' else 'steering_wheel')
mt['screens'] = dict(i=2, uv='direct', gltf=mk('screens'), pack=False); mt['mirrors'] = dict(i=3, uv='tile', gltf=dict(name='mirrors', pbrMetallicRoughness=dict(metallicFactor=1, roughnessFactor=.05)), pack=False)
meta = dict(eye=[DX, 1.085, .175], gauges=dict(tach=[0, 10000, -122, 112], speedo=[0, 350, -130, 130], oilt=[40, 160, -145, -35], oilp=[0, 6, 145, 35], fuel=[0, 4, -120, 120], water=[50, 130, -120, 120]), radius={k: v[2] for k, v in GA.items()} | dict(clock=.0300))
st = write_glb(a.out, C, vis, [('detail', a.work + '/detail.webp'), ('print', a.work + '/print.webp')], mt, E0, meta)
print(st); print('triangles', sum(v[0] for v in st.values()), 'vertices', sum(v[1] for v in st.values()), 'bytes', os.path.getsize(a.out), round(time.time() - t0, 1), 's')
