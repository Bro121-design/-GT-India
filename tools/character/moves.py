"""His moves: each is a function of time t in seconds that returns a Pose. Loops end where they start."""
import math
from mathutils import Vector, Matrix
import numpy as np
import body as B
from rig import Pose, R, face, stand, leg_ik, hips_matrix

T = 2 * math.pi
sin, cos = math.sin, math.cos


def ease(a, b, x):
    x = max(0., min(1., (x - a) / (b - a))) if b != a else float(x >= b)
    return x * x * (3 - 2 * x)


def hold(t, a, b, c, d):
    """0 -> 1 between a and b, back to 0 between c and d."""
    return ease(a, b, t) * (1 - ease(c, d, t))


def lerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


DOWN_U, DOWN_F = (.30, .02, -1), (.17, -.16, -1)


def arms_down(p, sw=0., br=0.):
    for n, m in (('L', 1), ('R', -1)):
        p.arm(n, (.30 + br * .03, .02 + sw * m * .2, -1), (.17, -.16 + sw * m * .25, -1), palm=8).hand(n, curl=17 + br * 2, thumb=16)
        p.r('clav.' + n, y=(4 - br * 2) * m)
    return p


def feet(p, L, Rr):
    """Each foot: (x, y, z) of the ankle offset, pitch, yaw."""
    M = hips_matrix(p)
    for n, m, f in (('L', 1, L), ('R', -1, Rr)):
        (dx, dy, dz), pitch, yaw = f
        leg_ik(p, n, B.AN * [m, 1, 1] + np.array([dx, dy, dz]), pitch, yaw, hipsM=M)
    return p


def idle(t):
    D = 4.0; a = T * t / D
    br = sin(2 * a)
    p = Pose(); p.loc = Vector((.012 * sin(a), 0, -.004 - .0025 * br))
    p.r('hips', y=1.6 * sin(a)); p.r('spine', x=.6 * br, y=-1.4 * sin(a)); p.r('chest', x=-1.0 * br, y=-1.2 * sin(a), z=1.5 * sin(a))
    p.r('head', x=.8 * br, y=2.2 * sin(a + .5), z=2.5 * sin(a))
    arms_down(p, .10 * sin(a), br)
    face(p, smile=.35, squint=.15)
    return feet(p, ((.004, 0, 0), 0, 8), ((-.004, 0, 0), 0, 8))


def wave(t):
    D = 2.8
    k = hold(t, .05, .55, 2.2, 2.75)
    w = sin(T * 1.9 * (t - .45)) * hold(t, .40, .6, 1.95, 2.25)
    p = Pose(); p.loc = Vector((.014 * k, 0, -.004 - .006 * abs(sin(T * .95 * t)) * k))
    p.r('hips', y=3 * k).r('spine', y=-3 * k).r('chest', y=-4 * k, z=3 * k).r('head', y=(7 + 3 * w) * k, z=-3 * k)
    arms_down(p)
    up = lerp(DOWN_U, (1, -.12, .05), k); fo = lerp(DOWN_F, (.50 + .42 * w, -.24, 1), k)
    if 0 < k < 1:                                   # swing the arm out, not through the body
        s = sin(math.pi * k); up = (up[0] + .5 * s, up[1] - .15 * s, up[2]); fo = (fo[0] + .7 * s, fo[1] - .35 * s, fo[2])
    p.arm('R', up, fo, palm=8 - 78 * k).hand('R', curl=17 - 13 * k, spread=9 * k, thumb=16 - 28 * k, wz=-10 * w)
    p.rot['clav.R'] = R(y=-4 + 14 * k)
    face(p, smile=.35 + .65 * k, open=.85 * k, squint=.15 + .6 * k, brow=.7 * k)
    return stand(p, .006 + .006 * k, 8)


def jump(t):
    D = 1.9
    dip = hold(t, .02, .28, .30, .42); air = max(0., min(1., (t - .40) / .72)); fly = 4 * air * (1 - air) if .40 < t < 1.12 else 0
    land = hold(t, 1.08, 1.20, 1.24, 1.62)
    k = hold(t, .34, .56, 1.0, 1.42)
    tuck = hold(t, .46, .68, .84, 1.08)
    p = Pose(); p.loc = Vector((0, .010 * dip, -.105 * dip - .080 * land + .30 * fly - .004))
    p.r('hips', x=14 * dip + 10 * land - 4 * fly).r('spine', x=8 * dip + 6 * land - 6 * fly).r('chest', x=4 * dip - 6 * fly).r('head', x=-16 * dip - 10 * land + 3 * fly)
    for n, m in (('L', 1), ('R', -1)):
        u = lerp(DOWN_U, (.45, .95, -.75), dip); f = lerp(DOWN_F, (.30, .80, -.9), dip)
        u = lerp(u, (1, -.10, .45), k); f = lerp(f, (.62, -.16, 1), k)
        s = sin(math.pi * k); u = (u[0] + .45 * s, u[1] - .1 * s, u[2]); f = (f[0] + .7 * s, f[1] - .2 * s, f[2])
        p.arm(n, u, f, palm=8 - 66 * k).hand(n, curl=17 + 30 * dip - 14 * k, spread=10 * k, thumb=16 - 28 * k)
        p.r('clav.' + n, y=(4 - 18 * k) * m)
    z = max(0., .30 * fly - .012)
    face(p, smile=1 * max(k, .35), open=k, squint=.15 + .55 * k, brow=k, lid=.25 * dip)
    return feet(p, ((.022 * k, .075 * tuck, z * .92 + .085 * tuck), 42 * min(1, fly * 1.6) * (1 - land), 8),
                ((-.022 * k, .045 * tuck, z * .92 + .060 * tuck), 36 * min(1, fly * 1.6) * (1 - land), 8))


def dance(t):
    """Bhangra bounce: shoulders pumping, arms up, knees lifting in turn. Two bars, 4 s."""
    b = t / .5                                     # beats at 120 bpm
    bounce = abs(sin(math.pi * b))
    side = 1 if (b % 4) < 2 else -1
    q = sin(math.pi * b)                            # swings each beat
    sw = sin(math.pi * b / 2)
    part = ease(3.8, 4.2, b) * (1 - ease(7.7, 8, b))   # second bar: arms open wide
    p = Pose(); p.loc = Vector((.026 * sw, 0, -.030 + .034 * bounce))
    p.r('hips', y=5 * sw, z=6 * sw).r('spine', y=-5 * sw, x=2).r('chest', y=-4 * sw, z=-5 * sw).r('head', y=8 * sw, x=-4 + 4 * bounce, z=3 * sw)
    pump = bounce
    for n, m in (('L', 1), ('R', -1)):
        alt = .5 + .5 * m * sw
        u1, f1 = (1, -.12, .22 + .22 * pump), (.42 + .26 * q * m, -.25, 1)
        u2, f2 = (1, -.12, -.12 + .34 * alt), (.75, -.25, .35 + .85 * alt)
        p.arm(n, lerp(u1, u2, part), lerp(f1, f2, part), palm=-50 - 25 * part)
        p.hand(n, curl=6, thumb=-10, each=(6 + 48 * (1 - part), 6, 6, 6), wx=26 * q, spread=5)
        p.r('clav.' + n, y=-(8 + 10 * pump) * m)
    lk = max(0, sin(math.pi * b)) * (1 if int(b) % 2 == 0 else 0); rk = max(0, -sin(math.pi * b)) if int(b) % 2 == 1 else 0
    face(p, smile=1, open=.45 + .35 * bounce, squint=.6, brow=.4 + .3 * bounce, look=(5 * sw, 0))
    return feet(p, ((.022, -.055 * lk, .105 * lk), 14 * lk, 14), ((-.022, -.055 * rk, .105 * rk), 14 * rk, 14))


def run(t):
    D = .56; a = T * t / D
    p = Pose(); p.loc = Vector((.008 * cos(a), -.01, -.020 + .024 * abs(sin(a + .5))))
    p.r('hips', x=9, z=9 * cos(a), y=3 * cos(a)).r('spine', x=5, z=-7 * cos(a)).r('chest', x=3, z=-9 * cos(a)).r('head', x=-13, z=7 * cos(a))
    for n, m in (('L', 1), ('R', -1)):
        s = cos(a) * m                             # arms oppose the legs
        p.arm(n, (.42, .85 * s + .10, -1), (.02 + .10 * s, -1, .15 - .62 * s), palm=30).hand(n, curl=62, thumb=26)
        p.r('clav.' + n, y=2 * m)
    def leg(ph):
        s, c = sin(ph), cos(ph)
        y = -.115 * c; lift = max(0., -s)
        y2 = y + .055 * lift ** 2
        return (0, y2 + .015, .118 * lift ** 1.1 + .010 * max(0, c)), 42 * max(0, -c) * (1 if s < .4 else .5) + 30 * lift - 14 * max(0, c) * (s > -.3), 3
    face(p, smile=.9, open=.45, squint=.4, brow=.2)
    return feet(p, leg(a + math.pi / 2 + .2), leg(a - math.pi / 2 + .2))


def thumbs(t):
    k = hold(t, .05, .42, 2.0, 2.5); pop = hold(t, .36, .48, .5, .72)
    p = Pose(); p.loc = Vector((-.008 * k, 0, -.004 - .012 * pop))
    p.r('hips', y=-2 * k).r('spine', y=2 * k).r('chest', z=-8 * k, x=-2 * k).r('head', y=-8 * k, x=3 * k + 4 * pop, z=6 * k)
    arms_down(p)
    u, f = lerp(DOWN_U, (.46, -.26, -1), k), lerp(DOWN_F, (-.10, -1, .46 + .25 * pop), k)
    p.arm('L', u, f, palm=8 - 38 * k).hand('L', curl=17, thumb=16 - 62 * k, each=tuple(17 + (c - 17) * ease(0, .8, k) for c in (80, 82, 84, 84)))
    p.r('clav.L', y=-2 * k)
    face(p, smile=.35 + .65 * k, open=.35 * k, squint=.15 + .35 * k, wink=hold(t, .55, .68, 1.05, 1.2), brow=.5 * k)
    return stand(p, .004 + .006 * k, 8)


def spin(t):
    """A whirl on his socks: wind up, two turns, ta-da."""
    wind = hold(t, .0, .32, .36, .50)
    k = ease(.36, 1.55, t); ang = -22 * wind + 720 * k
    tuck = hold(t, .42, .62, 1.18, 1.5); ta = hold(t, 1.42, 1.70, 2.35, 2.85)
    p = Pose(); p.root = Matrix.Rotation(math.radians(ang), 4, 'Z'); p.loc = Vector((0, 0, -.004 - .035 * wind + .010 * tuck - .012 * ta))
    p.r('spine', x=-4 * ta).r('chest', z=-12 * wind, x=-5 * ta).r('head', x=2 * ta, y=5 * ta, z=-10 * wind)
    for n, m in (('L', 1), ('R', -1)):
        u = lerp(DOWN_U, (.5, -.42, -1), tuck); f = lerp(DOWN_F, (-.85, -.62, .30), tuck)
        u = lerp(u, (1, -.16, -.05 if n == 'L' else .22), ta); f = lerp(f, (1, -.35, .30 if n == 'L' else .85), ta)
        p.arm(n, u, f, palm=8 - 60 * ta).hand(n, curl=17 + 30 * tuck - 14 * ta, spread=9 * ta, thumb=16 - 26 * ta)
        p.r('clav.' + n, y=(4 - 9 * ta) * m)
    face(p, smile=.35 + .65 * max(tuck, ta), open=.35 * tuck + .85 * ta, squint=.6 * max(tuck, ta), brow=.8 * ta + .4 * wind, lid=.80 * hold(t, .5, .65, 1.1, 1.3))
    return feet(p, ((-.018 * tuck + .012 * ta, 0, .012 * tuck), 26 * tuck, 8), ((.018 * tuck - .012 * ta, 0, .012 * tuck), 26 * tuck, 8))


def drive(t):
    """At the wheel: seated in the little racer, steering left then right."""
    D = 3.2; a = T * t / D
    st = sin(a); bump = sin(a * 7) * .5 + sin(a * 11) * .5
    p = Pose(); p.loc = Vector((0, .02, -.205 + .0028 * bump))
    p.r('hips', x=-8, y=-3 * st).r('spine', x=3, y=-3 * st).r('chest', x=5, y=-3 * st, z=4 * st).r('head', x=0 + .8 * bump, y=-7 * st, z=9 * st)
    for n, m in (('L', 1), ('R', -1)):
        lift = -st * m
        p.arm(n, (.40, -.55, -.80 + .20 * lift), (-.26, -1, .34 + .30 * lift), palm=-6).hand(n, curl=58, thumb=20)
        p.r('clav.' + n, y=(2 - 3 * lift) * m)
    M = hips_matrix(p)
    for n, m in (('L', 1), ('R', -1)):
        leg_ik(p, n, (.085 * m, -.285, .125), -34, 6, 14, M)
    face(p, smile=.9, open=.30 + .25 * max(0, st), squint=.35, brow=.25, frown=.25, look=(10 * st, 0))
    return p


MOVES = dict(Idle=(idle, 4.0, True), Wave=(wave, 2.8, False), Jump=(jump, 1.9, False), Dance=(dance, 4.0, True), Run=(run, .56, True),
             ThumbsUp=(thumbs, 2.6, False), Spin=(spin, 3.0, False), Drive=(drive, 3.2, True))
