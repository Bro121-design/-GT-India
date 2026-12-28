"""Skeleton, skin weights and moves. Poses are plain functions of time, baked to keys."""
import numpy as np, math
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler
from sdf import step
import body as B, head as H, eyes

S, HC = .185, np.array([0, -.005, 1.035])
F_ = B.FING
Rl = np.stack([B.ARM, [0, 1, 0], B.OUTN], 1)


def hw(p):
    return (np.asarray(p, float) * B.HS) @ Rl.T + B.WR


def joints():
    J = {'root': ((0, 0, 0), None), 'hips': ((0, .004, .42), 'root'), 'spine': ((0, .004, .50), 'hips'), 'chest': ((0, .004, .60), 'spine'),
         'neck': ((0, .012, .775), 'chest'), 'head': ((0, .010, .845), 'neck')}
    E = H.EYE * S + HC
    for s, n in ((1, 'L'), (-1, 'R')):
        m = np.array([s, 1, 1])
        J['clav.' + n] = (np.array([.030, .004, .730]) * m, 'chest')
        J['arm.' + n] = (B.SH * m, 'clav.' + n)
        J['fore.' + n] = (B.EL * m, 'arm.' + n)
        J['hand.' + n] = (B.WR * m, 'fore.' + n)
        for k, f in enumerate(('index', 'mid', 'ring', 'pinky')):
            b, a, ln, r = B.finger_axis(k)
            J[f'{f}1.{n}'] = (hw(b) * m, 'hand.' + n)
            J[f'{f}2.{n}'] = (hw(b + a * ln * .48) * m, f'{f}1.{n}')
        J['thumb1.' + n] = (hw(B.THUMB[0]) * m, 'hand.' + n)
        J['thumb2.' + n] = (hw(B.THUMB[1]) * m, 'thumb1.' + n)
        J['thigh.' + n] = (B.HIP * m, 'hips')
        J['shin.' + n] = (B.KN * m, 'thigh.' + n)
        J['foot.' + n] = (B.AN * m, 'shin.' + n)
        J['toe.' + n] = (B.BALL * m, 'foot.' + n)
        J['eye.' + n] = (E * m, 'head')
        J['lidU.' + n] = (E * m, 'head')
        J['lidD.' + n] = (E * m, 'head')
        J['brow.' + n] = (np.array([.36, -.80, .37]) * S * m + HC, 'head')
    return {k: (np.array(a, float), p) for k, (a, p) in J.items()}


def armature():
    a = bpy.data.armatures.new('Rig'); o = bpy.data.objects.new('Rig', a)
    bpy.context.collection.objects.link(o); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT')
    # every bone points straight up with no roll: bone axes = world axes, so poses read plainly
    for k, (p, par) in joints().items():
        b = a.edit_bones.new(k); b.head = p; b.tail = p + [0, .0, .04]; b.roll = 0
        if par:
            b.parent = a.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    return o


def seg(t, *stops):
    """Blend weights along a chain: stops = [(centre, half width), ...]."""
    out, prev = [], np.ones_like(t)
    for c, w in stops:
        k = step(c - w, c + w, t); out.append(prev * (1 - k)); prev = prev * k
    return out + [prev]


def w_jacket(P):
    W = {}
    x, y, z = P.T
    q = np.abs(P * [1, 0, 0]) + P * [0, 1, 1]
    r = q - B.SH
    t = (r @ B.ARM)
    out = step(.075, .150, q[:, 0] + .55 * np.maximum(.70 - z, 0) * 0 + .25 * (z - .70))
    arm = step(-.030, .055, t) * step(.095, .150, q[:, 0] + .10 * (z - .6))
    # the side of the body under the arm stays with the body
    body_side = step(.026, .0, np.abs(r @ B.OUTN) * 0 + np.maximum(-(r @ B.OUTN) - .060, 0) * 0 + 0)
    d_arm = np.linalg.norm(r - np.clip(t, 0, .263)[:, None] * B.ARM, axis=1)
    arm = arm * step(.105, .072, d_arm)
    clav = step(.045, .105, q[:, 0]) * step(.64, .71, z) * (1 - arm) * .8
    up, fore = seg(t, (.135, .040))
    b = 1 - arm - clav
    hips, spine, chest, nk = seg(z, (.455, .045), (.555, .05), (.775, .035))
    W['hips'], W['spine'] = b * hips, b * spine
    W['chest'] = b * (chest + nk * .62); W['neck'] = b * nk * .38
    for s, n in ((1, 'L'), (-1, 'R')):
        m = (x * s > 0)
        W['clav.' + n] = clav * m; W['arm.' + n] = arm * up * m; W['fore.' + n] = arm * fore * m
    return W


def w_pants(P):
    W = {}
    x, y, z = P.T
    leg = step(.405, .325, z + .10 * np.clip(y, -.1, .1))
    sd = step(-.022, .022, x)
    th, sh = seg(-z, (-B.KN[2], .040))
    W['hips'] = 1 - leg
    for s, n in ((1, 'L'), (-1, 'R')):
        m = sd if s > 0 else 1 - sd
        W['thigh.' + n] = leg * m * th; W['shin.' + n] = leg * m * sh
    return W


def w_sock(P, n):
    x, y, z = P.T
    up = step(.062, .088, z) * step(-.05, -.01, y)
    toe = step(-.052, -.082, y)
    return {'shin.' + n: up, 'toe.' + n: (1 - up) * toe, 'foot.' + n: (1 - up) * (1 - toe)}


def w_hand(P, n):
    s = 1 if n == 'L' else -1
    L = ((P * [s, 1, 1] - B.WR) @ Rl) / B.HS
    x, y, z = L.T
    W = {}
    D = []
    names = ('index', 'mid', 'ring', 'pinky')
    for k in range(4):
        b, a, ln, r = B.finger_axis(k)
        t = np.clip((L - b) @ a, -.02, ln)
        D.append(np.linalg.norm(L - b - t[:, None] * a, axis=1) / r)
    D = np.array(D); own = np.exp(-(D / .55) ** 2); own /= own.sum(0) + 1e-9
    def dseg(a, b):
        d = b - a; t = np.clip((L - a) @ d / (d @ d), 0, 1)
        return np.linalg.norm(L - a - t[:, None] * d, axis=1)
    tb = np.minimum(dseg(B.THUMB[0], B.THUMB[1]) , dseg(B.THUMB[1], B.THUMB[2]))
    fi = np.min(D * np.array([f[2] for f in F_])[:, None], 0)          # distance to the nearest finger bone
    isth = step(-.0015, .0035, fi - tb) * step(.020, .013, tb) * step(-.012, -.024, y)
    rest = 1 - isth
    fw = np.zeros(len(P))
    for k in range(4):
        b, a, ln, r = B.finger_axis(k)
        t = (L - b) @ a
        on = step(-.006, .006, t) * own[k] * rest
        m = step(ln * .48 - .005, ln * .48 + .005, t)
        W[f'{names[k]}1.{n}'] = on * (1 - m); W[f'{names[k]}2.{n}'] = on * m; fw += on
    tt = (L - B.THUMB[1]) @ (B.THUMB[2] - B.THUMB[1]) / np.linalg.norm(B.THUMB[2] - B.THUMB[1])
    base = step(-.0265, -.012, tt)
    m = step(-.004, .005, tt)
    W['thumb1.' + n] = isth * base * (1 - m); W['thumb2.' + n] = isth * base * m
    wr = step(-.012, .006, x)
    W['fore.' + n] = 1 - wr
    W['hand.' + n] = np.maximum(wr - fw - isth * base, 0)
    return W


def w_head(P):
    z = P[:, 2]
    y = P[:, 1]
    h = step(.795, .845, z + .25 * np.maximum(-y - .05, 0))
    c = step(.775, .735, z)
    return {'head': h, 'neck': (1 - h) * (1 - c), 'chest': (1 - h) * c}


def skin(parts, rig):
    for key, o in parts.items():
        P = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get('co', P); P = P.reshape(-1, 3).astype(float)
        n = 'L' if key.endswith('L') else 'R'
        one = np.ones(len(P))
        if key == 'head': W = w_head(P)
        elif key in ('hairbase', 'hair', 'teeth', 'tongue') or key.startswith('glint'): W = {'head': one}
        elif key.startswith('eye'): W = {'eye.' + n: one}
        elif key.startswith(('lidU', 'lash')): W = {'lidU.' + n: one}
        elif key.startswith('lidD'): W = {'lidD.' + n: one}
        elif key.startswith('brow'): W = {'brow.' + n: one}
        elif key.startswith('cuff'): W = {'fore.' + n: one}
        elif key.startswith('ankle'): W = {'shin.' + n: one}
        elif key.startswith('sock'): W = w_sock(P, n)
        elif key.startswith('hand'): W = w_hand(P, n)
        elif key == 'kada': W = {'fore.L': one * .5, 'hand.L': one * .5}
        elif key == 'pants': W = w_pants(P)
        else: W = w_jacket(P)
        tot = sum(W.values())
        for b, wt in W.items():
            wt = wt / np.maximum(tot, 1e-6)
            if wt.max() < .004: continue
            g = o.vertex_groups.new(name=b)
            q = np.round(wt, 2)
            for u in np.unique(q):
                if u > 0: g.add(np.nonzero(q == u)[0].tolist(), float(u), 'REPLACE')
        m = o.modifiers.new('Rig', 'ARMATURE'); m.object = rig
        o.parent = rig


# ---------------------------------------------------------------------------
# posing: world-axis rotations per joint, parents first
# ---------------------------------------------------------------------------
def R(x=0, y=0, z=0):
    return Euler((math.radians(x), math.radians(y), math.radians(z)), 'XYZ').to_matrix()


def aim(rest, d):
    """Rotation that takes the rest direction to d."""
    return Vector(rest).rotation_difference(Vector(d)).to_matrix()


REST_ARM = tuple(B.ARM)


class Pose:
    """rot: joint -> 3x3 in armature axes, relative to its parent. loc: hips offset."""
    def __init__(s):
        s.rot, s.loc, s.face = {}, Vector((0, 0, 0)), {}
        s.root = Matrix.Identity(4)
        s.scale = {}

    def r(s, k, x=0, y=0, z=0):
        s.rot[k] = R(x, y, z) @ s.rot.get(k, Matrix.Identity(3)); return s

    def arm(s, n, up, fore, twist=0, palm=0):
        """Upper arm / forearm directions, given for the left; mirrored for the right."""
        m = 1 if n == 'L' else -1
        u = Vector((up[0] * m, up[1], up[2])).normalized(); f = Vector((fore[0] * m, fore[1], fore[2])).normalized()
        rest = Vector((REST_ARM[0] * m, 0, REST_ARM[2]))
        A = Matrix.Rotation(math.radians(twist * m), 3, u) @ aim(rest, u)
        s.rot['arm.' + n] = A
        fl = A.inverted() @ f
        C = Matrix.Rotation(math.radians(palm * m), 3, fl) @ aim(rest, fl)
        s.rot['fore.' + n] = C
        return s

    def hand(s, n, curl=18, thumb=0, spread=0, wx=0, wy=0, wz=0, each=None):
        """curl in degrees per joint; each = per finger multipliers."""
        m = 1 if n == 'L' else -1
        ax = Vector((0, 1, 0))
        for k, f in enumerate(('index', 'mid', 'ring', 'pinky')):
            c = curl if each is None else each[k]
            b, a, ln, r = B.finger_axis(k)
            q = Matrix.Rotation(math.radians(c * m), 3, ax)
            up = Vector(tuple(B.OUTN * [m, 1, 1]))
            sp = Matrix.Rotation(math.radians(spread * (k - 1.4) * m), 3, up)
            s.rot[f'{f}1.{n}'] = sp @ q
            s.rot[f'{f}2.{n}'] = Matrix.Rotation(math.radians(c * 1.15 * m), 3, ax)
        # thumb folds across the palm
        d = Vector(tuple(B.ARM * [m, 1, 1])); up = Vector(tuple(B.OUTN * [m, 1, 1]))
        s.rot['thumb1.' + n] = Matrix.Rotation(math.radians(thumb * .6 * m), 3, up) @ Matrix.Rotation(math.radians(thumb * .5 * m), 3, ax)
        s.rot['thumb2.' + n] = Matrix.Rotation(math.radians(thumb * .8 * m), 3, up)
        s.rot['hand.' + n] = (Matrix.Rotation(math.radians(wx * m), 3, d) @ Matrix.Rotation(math.radians(wy * m), 3, ax) @ Matrix.Rotation(math.radians(wz * m), 3, up))
        return s


def leg_ik(pose, n, target, foot_pitch=0, foot_yaw=0, knee_out=6, hipsM=None):
    """Two-bone leg. target: ankle position in the world (before the root move)."""
    m = 1 if n == 'L' else -1
    M = hipsM
    hip = M @ Vector(tuple(B.HIP * [m, 1, 1]))
    Rh = M.to_3x3()
    a = (Vector(tuple(B.KN)) - Vector(tuple(B.HIP))).length; b = (Vector(tuple(B.AN)) - Vector(tuple(B.KN))).length
    v = Vector(target) - hip; L = min(v.length, (a + b) * .9995); u = v.normalized()
    cosA = max(-1, min(1, (a * a + L * L - b * b) / (2 * a * L)))
    fwd = Vector((math.sin(math.radians(knee_out + foot_yaw * .6)) * m, -1, 0))
    fwd = (Rh @ Vector((0, -1, 0)) * .5 + fwd * .5)
    side = (fwd - u * fwd.dot(u)).normalized()
    knee = hip + u * (a * cosA) + side * (a * math.sqrt(max(0, 1 - cosA * cosA)))
    t_rest = (Vector(tuple(B.KN)) - Vector(tuple(B.HIP))); t_rest.x *= m
    s_rest = (Vector(tuple(B.AN)) - Vector(tuple(B.KN))); s_rest.x *= m

    def frame(d, f):
        d = d.normalized(); x = f.cross(d).normalized(); y = d.cross(x)
        return Matrix((x, y, d)).transposed()
    f0 = Vector((0, -1, 0))
    Rt = frame(knee - hip, side) @ frame(t_rest, f0).inverted()
    Rs = frame(hip + v.normalized() * L - knee, side) @ frame(s_rest, f0).inverted()
    pose.rot['thigh.' + n] = Rh.inverted() @ Rt
    pose.rot['shin.' + n] = Rt.inverted() @ Rs
    pose.rot['foot.' + n] = Rs.inverted() @ (Matrix.Rotation(math.radians(foot_yaw * m), 3, 'Z') @ Matrix.Rotation(math.radians(foot_pitch), 3, 'X'))


def hips_matrix(pose):
    h = Vector((0, .004, .42))
    return Matrix.Translation(h + pose.loc) @ pose.rot.get('hips', Matrix.Identity(3)).to_4x4() @ Matrix.Translation(-h)


def face(p, smile=0, open=0, pucker=0, oh=0, lid=0, squint=0, brow=0, frown=0, look=(0, 0), wink=0, wide=0):
    p.face = dict(smile=smile, open=open, pucker=pucker, oh=oh)
    for n, m in (('L', 1), ('R', -1)):
        l = max(lid, wink if n == 'L' else 0)
        p.rot['lidU.' + n] = R(x=l * 47 - wide * 8 + look[1] * -.35)
        p.rot['lidD.' + n] = R(x=-(squint * 12 + (l > .5) * 3))
        p.rot['eye.' + n] = R(x=-look[1], z=look[0])
        p.loc_brow = getattr(p, 'loc_brow', {})
        p.loc_brow[n] = Vector((0, -.004 * brow, .0135 * brow - .006 * frown))
        p.rot['brow.' + n] = R(y=(frown * 11 - brow * 7) * m)
    return p


def apply(rig, p, frame=None, meshes=()):
    pb = rig.pose.bones
    for b in pb:
        b.rotation_mode = 'QUATERNION'
        rest = b.bone.matrix_local.to_3x3()
        r = p.rot.get(b.name, Matrix.Identity(3))
        b.rotation_quaternion = (rest.inverted() @ r @ rest).to_quaternion()
        b.location = (0, 0, 0)
        if b.name == 'hips':
            b.location = rest.inverted() @ p.loc
        if b.name == 'root':
            l, q, s = p.root.decompose()
            b.location = rest.inverted() @ l; b.rotation_quaternion = (rest.inverted() @ q.to_matrix() @ rest).to_quaternion()
        if b.name.startswith('brow'):
            b.location = rest.inverted() @ p.loc_brow[b.name[-1]] if hasattr(p, 'loc_brow') else (0, 0, 0)
    for o in meshes:
        for k, val in p.face.items():
            o.data.shape_keys.key_blocks[k].value = val


def stand(p, spread=0., yaw=7):
    M = hips_matrix(p)
    for n, m in (('L', 1), ('R', -1)):
        leg_ik(p, n, B.AN * [m, 1, 1] + np.array([spread * m, 0, 0]), 0, yaw, hipsM=M)
    return p


# ---- still poses for the sheet ----------------------------------------------
def neutral():
    p = Pose()
    for n in 'LR':
        p.arm(n, (.30, .02, -1), (.17, -.16, -1), twist=0, palm=8).hand(n, curl=17, thumb=16)
        p.r('clav.' + n, y=4 * (1 if n == 'L' else -1))
    face(p, smile=.25, squint=.15)
    return stand(p)


def wave():
    p = Pose().r('spine', y=-3).r('chest', y=-4, z=4).r('head', y=7, z=-3)
    p.loc = Vector((.012, 0, -.004)); p.r('hips', y=3)
    p.arm('R', (1, -.12, .02), (.50, -.26, 1), twist=0, palm=-70).hand('R', curl=4, spread=9, thumb=-12)
    p.r('clav.R', y=12)
    p.arm('L', (.34, .04, -1), (.16, -.20, -1), palm=8).hand('L', curl=20, thumb=16)
    face(p, smile=1, open=.85, squint=.8, brow=.7)
    return stand(p, .012)


def thumbs():
    p = Pose().r('spine', y=2).r('chest', z=-8).r('head', y=-8, x=3, z=6)
    p.arm('L', (.42, -.22, -1), (-.16, -1, .42), palm=-30).hand('L', curl=78, thumb=-46, each=(80, 82, 84, 84))
    p.arm('R', (.50, .12, -1), (-.30, -.42, -.75), palm=10).hand('R', curl=34, thumb=20)
    face(p, smile=1, open=.35, squint=.5, wink=1, brow=.5)
    return stand(p, .010)


def jump():
    p = Pose().r('spine', x=-6).r('chest', x=-6).r('head', x=-6)
    p.loc = Vector((0, 0, .17))
    for n, m in (('L', 1), ('R', -1)):
        p.arm(n, (1, -.05, .42), (.62, -.12, 1), palm=-60).hand(n, curl=3, spread=11, thumb=-14)
        p.r('clav.' + n, y=-16 * m)
    M = hips_matrix(p)
    leg_ik(p, 'L', (.120, .13, .255), 48, 10, 14, M); leg_ik(p, 'R', (-.105, -.03, .185), 22, 10, 14, M)
    face(p, smile=1, open=1, squint=.75, brow=1)
    return p


def proud():
    p = Pose().r('spine', x=-3).r('chest', x=-3, y=2).r('head', x=2, y=4, z=5)
    p.r('hips', y=-3); p.loc = Vector((-.010, 0, -.003))
    for n in 'LR':
        p.arm(n, (.92, .22, -.72), (-.62, -.42, -.55), palm=-14).hand(n, curl=46, thumb=8, wy=22)
    face(p, smile=.9, open=.12, squint=.45, brow=.3)
    return stand(p, .020, 12)


def think():
    p = Pose().r('spine', y=-2).r('chest', z=5).r('head', y=9, x=-3, z=-8)
    p.arm('R', (.26, -.40, -1), (-.38, -.60, .86), palm=30).hand('R', curl=62, thumb=-10, each=(12, 66, 72, 74))
    p.arm('L', (.30, -.12, -1), (-.95, -.62, .06), palm=20).hand('L', curl=28, thumb=10)
    face(p, smile=.1, pucker=.55, brow=.8, look=(16, 16), squint=.1)
    return stand(p, .006)


POSES = dict(neutral=neutral, wave=wave, thumbs=thumbs, jump=jump, proud=proud, think=think)
FACES = dict(
    calm=dict(smile=.25, squint=.15), happy=dict(smile=1, open=.55, squint=.7, brow=.4), laugh=dict(smile=1, open=1, lid=.93, squint=1, brow=.9),
    wow=dict(oh=.95, brow=1.35, wide=1), wink=dict(smile=1, wink=1, brow=.5, squint=.4), think=dict(pucker=.5, brow=.7, look=(17, 15)),
    cheeky=dict(smile=.95, lid=.22, frown=.7, squint=.8, look=(-12, 0)), sleepy=dict(lid=.62, brow=.5, smile=.1))
