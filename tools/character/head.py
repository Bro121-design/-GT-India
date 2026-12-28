"""The head, in head units (skull radius = 1). Faces -Y, his left is +X, up is +Z."""
import numpy as np
from sdf import *

EYE = np.array([.365, -.585, -.05])
ER = .295                       # eyeball
MZ, MW = -.690, .275             # mouth height, half width


def mouth_line(x):
    """Smile curve of the lip line."""
    return MZ + .055 * (np.abs(x) / MW) ** 2


def mouth_open(x):
    """Half height of the sculpted (open) mouth."""
    a = np.clip(np.abs(x) / MW, 0, 1)
    return .125 * (1 - a ** 2.4) ** .75


def ear(q):
    # q is mirrored: x > 0. Local frame: plate normal ~ +X, tilted to stand out.
    c = (.93, .10, -.17)
    q = v(*c) + (q - v(*c)) * 1.19
    p = rot(q, c, (0, 0, 1), 24)
    p = rot(p, c, (1, 0, 0), -10)
    p = p - v(*c)
    x, y, z = p.T
    # outline: taller than wide, wider at the top
    w = .205 + .055 * np.clip(z / .3, -1, 1)
    r2 = np.sqrt((y / w) ** 2 + (z / .30) ** 2)
    rim = (r2 - 1) * .2
    plate = np.sqrt(np.maximum(rim, 0) ** 2 + (x - .16) ** 2 * 1.0) - .038
    plate = np.where(rim > 0, plate, np.abs(x - .16) - .038)
    helix = np.sqrt((rim + .030) ** 2 + (x - .205) ** 2) - .044
    helix = helix + .05 * step(-.12, -.3, z)
    d = su(plate, helix, .05)
    bowl = ell(p, (.235, -.04, -.02), (.125, .125, .185))
    d = ss(d, bowl, .06)
    anti = cone(p, (.17, .055, -.16), (.17, .045, .13), .036, .030)
    d = su(d, anti, .06)
    trag = sph(p, (.17, -.15, -.07), .05)
    d = su(d, trag, .05)
    lobe = ell(p, (.15, -.03, -.20), (.066, .105, .085))
    d = su(d, lobe, .08)
    root = ell(p, (.02, -.05, -.02), (.16, .13, .22))
    return su(d, root, .10)


def skull(q):
    d = ell(q, (0, .12, .20), (.955, 1.03, .95))
    d = su(d, ell(q, (0, -.20, -.36), (.745, .74, .76)), .35)
    d = su(d, ell(q, (.385, -.50, -.43), (.33, .34, .32)), .28)      # cheeks
    d = su(d, ell(q, (0, -.68, -.955), (.20, .20, .15)), .28)        # chin
    d = su(d, ell(q, (0, -.60, .30), (.62, .36, .36)), .30)         # forehead
    return d


YAW = np.radians(9)


def eye_angles(q):
    """Azimuth (outer +), elevation and radius in the eye's own frame (x > 0 side)."""
    e = q - v(*EYE)
    c, s = np.cos(YAW), np.sin(YAW)
    x = e[:, 0] * c + e[:, 1] * s
    y = -e[:, 0] * s + e[:, 1] * c
    r = np.linalg.norm(e, axis=1)
    l = np.arcsin(np.clip(x / np.maximum(r, 1e-6), -1, 1))
    return l, np.arctan2(e[:, 2], -y), r


def lid_curve(l, up, pad=0.):
    a = np.where(l < 0, l / np.radians(-49 - pad), l / np.radians(54 + pad))
    if up:
        return np.radians(2) + np.radians(29) * (1 - np.clip(np.abs(a + .02), 0, 1) ** 2.3) ** .72
    return np.radians(2) - np.radians(28) * (1 - np.clip(np.abs(a), 0, 1) ** 2.0) ** .85


def socket_skin(q):
    """Skin stretched over the eyeball: gives real lid folds."""
    return np.linalg.norm(q - v(*EYE), axis=1) - ER * 1.115


def aperture(q):
    l, e, r = eye_angles(q)
    fold = np.radians(8.5) * np.clip(1 - (np.abs(l) / np.radians(52)) ** 2.5, 0, 1)
    u = lid_curve(l, 1, 5) + fold
    b = lid_curve(l, 0, 5) - np.radians(2.5)
    cut = np.maximum(e - u, b - e) * ER * .9
    cut = np.maximum(cut, ER * .9 - r)
    out = np.maximum(l - np.radians(58), -l - np.radians(53))
    cut = np.maximum(np.maximum(cut, out * ER), r - ER * 1.30)
    return np.minimum(cut, r - ER * 1.03)


def head(p, mouth=True):
    q = mirror(p)
    x, y, z = q.T
    d = skull(q)
    f = step(-.3, -.6, y)
    # soft hollow around the eyes, then the brow ridge
    d = d + .055 * f * np.exp(-((x - EYE[0]) / .36) ** 2 - ((z + .03) / .30) ** 2)
    d = d - .020 * f * np.exp(-((x - .36) / .30) ** 2 - ((z - .36) / .10) ** 2)
    # nose
    n = cone(q, (0, -.83, .10), (0, -1.005, -.30), .07, .10)
    n = su(n, ell(q, (0, -1.045, -.315), (.130, .125, .108)), .08)
    n = su(n, ell(q, (.103, -.965, -.345), (.078, .095, .070)), .07)
    d = su(d, n, .15)
    d = ss(d, ell(q, (.060, -1.035, -.428), (.036, .058, .045)), .035)
    # philtrum
    d = d + .012 * f * gauss(x, .035) * np.exp(-((z + .52) / .05) ** 2)
    d = su(d, socket_skin(q), .10)
    if mouth:
        d = d - lips(x, y, z) * f
        ml = mouth_line(x)
        h = np.maximum(mouth_open(x), 1e-3)
        cav2 = np.maximum((np.abs(z - ml) - h) * .8, x - MW)
        cav = np.maximum(cav2, np.maximum(-(y + 1.3), y + .42))
        cav = np.maximum(cav, ell(q, (0, -.62, MZ), (.46, .42, .34)))
        d = ss(d, cav, .035)
        # dimple at the mouth corner
        d = d + .022 * f * np.exp(-((x - MW - .035) / .035) ** 2 - ((z - MZ - .06) / .06) ** 2)
    d = ss(d, aperture(q), .018)
    d = su(d, ear(q), .06)
    neck = cone(q, (0, .12, -.72), (0, .11, -1.65), .40, .39)
    return su(d, neck, .22)


def lip_dist(x, z):
    """Signed distance-ish from the mouth opening in the front view."""
    ml, h = mouth_line(x), mouth_open(x)
    a = np.abs(z - ml) - h
    b = x - MW
    return np.where(b > 0, np.sqrt(np.maximum(b, 0) ** 2 + (z - ml) ** 2), a * .92)


def lips(x, y, z):
    ml = mouth_line(x)
    ld = lip_dist(x, z)
    taper = np.sqrt(np.clip(1 - (x / (MW * 1.06)) ** 2, 0, 1))
    up = z > ml
    bow = 1 - .28 * gauss(x, .035) + .10 * gauss(x - .075, .05)
    wu = .050 * bow
    wl = .060
    w = np.where(up, wu, wl)
    amp = np.where(up, .038, .052) * taper
    return amp * np.exp(-((ld - w * .55) / (w * .95)) ** 2)


def lip_mask(p):
    x, y, z = mirror(p).T
    ml = mouth_line(x)
    up = z > ml
    taper = np.sqrt(np.clip(1 - (x / (MW * 1.05)) ** 2, 0, 1))
    bow = 1 - .30 * gauss(x, .035) + .12 * gauss(x - .075, .05)
    w = np.where(up, .070 * bow, .086) * taper + .004
    return (1 - step(w * .75, w * 1.15, lip_dist(x, z))) * step(-.5, -.62, y)


# ---- expressions: displacement of any head-space point ----------------------

def close_mouth(p):
    """Displacement that shuts the sculpted open mouth."""
    x, y, z = p.T
    ax = np.abs(x)
    m = mouth_line(ax) + .28 * mouth_open(ax)           # lips meet slightly above the middle
    hu = np.maximum(mouth_line(ax) + mouth_open(ax) - m, 0)
    hl = np.maximum(m - mouth_line(ax) + mouth_open(ax), 0)
    dz = z - m
    side = step(MW * 2.9, MW * 1.1, ax)
    front = step(-.30, -.55, y)
    inside = np.where(dz > 0, dz < hu, -dz < hl)
    ru, rl = .30, .62
    # close exactly at the lips, then ease into a smooth profile so the skin stays even
    soft = np.exp(-(ax / (MW * 1.25)) ** 2)
    pk = mouth_open(np.zeros(1))[0]
    eu, el = np.maximum(dz - hu, 0), np.maximum(-dz - hl, 0)
    du = hu + (soft * pk * .72 - hu) * step(0, .16, eu)
    dl = hl + (soft * pk * 1.05 - hl) * step(0, .24, el)
    up = -np.where(dz < hu, np.maximum(dz, 0) * .985, du * .985 * (1 - step(0, ru, eu)))
    lo = np.where(-dz < hl, np.maximum(-dz, 0) * .985, dl * .985 * (1 - step(0, rl, el)))
    out = np.zeros_like(p)
    out[:, 2] = np.where(dz > 0, up, lo) * front * side
    # chin comes slightly forward again
    out[:, 1] = -.02 * front * np.exp(-((x) / .4) ** 2 - ((z + .85) / .2) ** 2)
    return out


def smile(p):
    x, y, z = p.T
    ax, s = np.abs(x), np.sign(x)
    f = step(-.3, -.55, y)
    m = mouth_line(ax)
    c = np.exp(-((ax - MW) / .17) ** 2 - ((z - m) / .17) ** 2) * f
    lip = np.exp(-((z - m) / .16) ** 2) * step(0, MW, ax) * step(MW * 2, MW, ax) * f
    out = np.zeros_like(p)
    out[:, 0] = s * (.075 * c)
    out[:, 1] = .050 * c
    out[:, 2] = .085 * c + .0 * lip
    ch = np.exp(-((ax - .47) / .20) ** 2 - ((z + .40) / .17) ** 2) * f
    out[:, 0] += s * .025 * ch
    out[:, 1] += -.055 * ch
    out[:, 2] += .055 * ch
    return out


def pucker(p):
    x, y, z = p.T
    ax, s = np.abs(x), np.sign(x)
    f = step(-.45, -.65, y)
    m = mouth_line(ax)
    g = np.exp(-(ax / .34) ** 4 - ((z - m) / .19) ** 2) * f
    out = np.zeros_like(p)
    out[:, 0] = -x * .48 * g
    out[:, 1] = -.085 * np.exp(-(ax / .17) ** 2 - ((z - m) / .13) ** 2) * f
    return out


def round_o(p):
    """Turns the sculpted open mouth into a round 'oh'."""
    x, y, z = p.T
    ax = np.abs(x)
    f = step(-.25, -.60, y)
    g = np.exp(-(ax / .40) ** 4 - ((z - MZ) / .27) ** 4) * f
    out = np.zeros_like(p)
    out[:, 0] = -x * .47 * g
    out[:, 1] = -.060 * np.exp(-(ax / .22) ** 2 - ((z - MZ) / .20) ** 2) * f
    out[:, 2] = -.050 * np.minimum(ax / MW, 1.3) ** 2 * g + .02 * np.sign(MZ - z) * 0
    return out


def smirk(p):
    d = smile(p)
    d *= step(-.05, .12, p[:, 0])[:, None]
    return d


# ---- hairline and paint -----------------------------------------------------

AZ = np.radians([0, 25, 42, 50, 58, 66, 74, 82, 90, 100, 112, 125, 145, 165, 180])
HZ = np.array([.80, .79, .72, .58, .34, -.08, -.20, -.13, .10, .10, -.14, -.52, -.76, -.86, -1.02])
FW = np.array([.05, .05, .05, .05, .07, .12, .26, .34, .42, .55, .72, .85, .90, .84, .62])


def azim(p):
    return np.arctan2(np.abs(p[:, 0]), -(p[:, 1] - .12))


def hair_mask(p):
    """0 = bare skin, 1 = full hair. Follows his side fade and nape."""
    a = azim(p)
    z0 = np.interp(a, AZ, HZ)
    w = np.interp(a, AZ, FW)
    r = np.linalg.norm(p - v(0, .12, .2), axis=1)
    m = (p[:, 2] - z0) / w
    return np.clip(m, -1, 2)


def lin(r, g, b):
    c = np.array([r, g, b]) / 255.
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


SKIN = lin(224, 160, 120)
BLUSH = lin(218, 108, 82)
SHADE = lin(184, 112, 80)
LIP = lin(198, 104, 88)
DARKLIP = lin(150, 70, 62)
STUB = lin(30, 25, 25)
INNER = lin(92, 24, 26)


def mix(a, b, t):
    return a + (b - a) * np.clip(t, 0, 1)[:, None]


def paint(p, n):
    q = mirror(p)
    x, y, z = q.T
    f = step(-.35, -.65, y)
    c = np.tile(SKIN, (len(p), 1))
    c = mix(c, BLUSH, .42 * f * np.exp(-((x - .52) / .22) ** 2 - ((z + .40) / .19) ** 2))
    c = mix(c, BLUSH, .38 * f * np.exp(-(x / .16) ** 2 - ((z + .36) / .12) ** 2))
    c = mix(c, BLUSH, .15 * f * np.exp(-(x / .25) ** 2 - ((z + .95) / .15) ** 2))
    er = step(.92, 1.08, x) * step(.62, .40, z) * step(-.75, -.6, z)
    c = mix(c, BLUSH, .50 * er)
    # warm shade round the eyes and under the brow
    c = mix(c, SHADE, .40 * f * np.exp(-((x - .37) / .36) ** 2 - ((z + .03) / .30) ** 2))
    lm = lip_mask(p)
    c = mix(c, LIP, .92 * lm)
    c = mix(c, DARKLIP, .75 * lm * step(.035, .0, lip_dist(x, z)))
    deep = step(-.86, -.78, y) * (lip_dist(x, z) < .01) * (np.abs(x) < MW) * (y > -.9) * (y < -.3) * (z < -.4)
    c = mix(c, INNER, deep)
    # nostrils
    c = mix(c, lin(120, 56, 44), np.exp(-((x - .062) / .04) ** 2 - ((y + 1.03) / .06) ** 2 - ((z + .41) / .035) ** 2) * 1.2)
    # fade
    isear = step(.985, 1.03, x) * step(.5, .3, z)
    m = hair_mask(p)
    jag = .10 * noise(p, 26, 3) + .06 * noise(p, 60, 4)
    k = step(-.05, .85, m + jag * step(-.4, .3, m))
    grain = .10 * noise(p, 90, 7) * step(.05, .4, k) * step(1, .6, k)
    c = mix(c, STUB, np.clip(k ** .72 * .97 + grain, 0, 1) * (1 - isear))
    return c
