"""Cabin textures, all procedural (numpy + PIL). Two images:
detail.webp 1024x1024, grey: 8 tileable materials, top half = height, bottom half = tone (cockpit.js turns them into a texture array with normals)
print.webp  1024x512 RGBA: gauge faces, button icons, labels, stickers, windscreen dot fade. ATLAS gives each cell in pixels."""
import numpy as np, os
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter
F = '/usr/share/fonts/opentype/inter/'
LAYERS = ['plastic', 'leather', 'suede', 'carbon', 'brushed', 'perf', 'seam', 'web']      # one tile = 128 mm = 256 px
N = 256


def noise(r, s, n=N):
    q = gaussian_filter(r.normal(size=(n, n)), s, mode='wrap'); return q / q.std()


def worley(r, cells):
    """tileable cell pattern: distance to nearest and second nearest point"""
    g = np.arange(cells); py, px = np.meshgrid(g, g, indexing='ij'); py = (py + .15 + .7 * r.random((cells, cells))); px = (px + .15 + .7 * r.random((cells, cells)))
    y, x = (np.mgrid[:N, :N] + .5) / N * cells; iy, ix = y.astype(int), x.astype(int); D = []
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            j, i = (iy + a) % cells, (ix + b) % cells; D.append(np.hypot(py[j, i] + (iy + a - j) - y, px[j, i] + (ix + b - i) - x))
    D = np.sort(np.array(D), 0); return D[0], D[1]


def detail():
    r = np.random.default_rng(7); y, x = np.mgrid[:N, :N] + .5; H, T = {}, {}
    H['plastic'] = .5 + .07 * noise(r, 1.0) + .02 * noise(r, 3); T['plastic'] = np.full((N, N), .5) + .012 * noise(r, 2)
    a, b = worley(r, 46); c = np.clip((b - a) / .55, 0, 1); c = c * c * (3 - 2 * c); H['leather'] = .18 + .62 * c + .05 * noise(r, 9) + .03 * noise(r, 1); T['leather'] = .40 + .12 * c + .015 * noise(r, 14)
    H['suede'] = .5 + .07 * noise(r, .7) + .012 * noise(r, 2.2); T['suede'] = .5 + .045 * noise(r, 14) + .035 * noise(r, 5) + .045 * noise(r, .9)
    s = 8; i, j = (x // s).astype(int), (y // s).astype(int); warp = ((i + j) % 4) < 2; fx, fy = (x % s) / s - .5, (y % s) / s - .5; ac = np.where(warp, fx, fy); al = np.where(warp, fy, fx)
    H['carbon'] = .75 - 1.6 * ac ** 2 - .5 * al ** 2; T['carbon'] = np.where(warp, .62, .33) * (1 - 1.3 * ac ** 2) + .05 * np.sin(np.where(warp, x, y) * 2 * np.pi / 2.67)
    q = gaussian_filter(r.normal(size=(N, N)), (.6, 26), mode='wrap'); q /= q.std(); H['brushed'] = .5 + .12 * q; T['brushed'] = .5 + .035 * q
    P = 16; d = np.minimum(np.hypot((x % P) - 8, (y % P) - 8), np.hypot(((x + 8) % P) - 8, ((y + 8) % P) - 8)) if False else np.minimum(np.hypot((x % P) - 4, (y % P) - 4), np.hypot((x % P) - 12, (y % P) - 12))
    k = np.clip((d - 1.9) / 1.3, 0, 1); H['perf'] = .1 + .7 * k + .03 * noise(r, 1.2); T['perf'] = .5 * (.05 + .95 * k)
    # seam: u along (4 stitches of 8 mm at uv x4), v = 16 mm across x 2 : groove in the middle, one row of thread on each side
    v = (y % 128) / 128; u = (x % 64) / 64; puff = 1 - np.abs(np.sin(np.pi * (v - 0.0))) ** 0; h = .30 + .34 * np.clip(np.abs(v - .5) / .13, 0, 1) ** .6; t = np.full((N, N), .045) * np.clip(np.abs(v - .5) / .05, .15, 1)
    for vc, sg in ((.27, 1), (.73, -1)):
        w = np.abs(v - vc - sg * (u - .5) * .035); l = np.abs(u - .5); th = np.sqrt(np.clip(1 - (w / .062) ** 2, 0, 1)) * np.clip((.43 - l) / .06, 0, 1); hole = np.exp(-((v - vc) / .05) ** 2 - ((.5 - l) / .05) ** 2)
        h = np.maximum(h - .12 * np.exp(-((v - vc) / .09) ** 2), .0) + .55 * th - .15 * hole; t = np.where(th > .02, .30 + .30 * th + .05 * np.sin((u * 9 + v * 30) * 2 * np.pi), t * (1 - .8 * hole))
    H['seam'] = h; T['seam'] = t
    z = np.abs(((x + np.abs((y % 32) - 16) * 1.0) % 8) / 8 - .5) * 2; H['web'] = .3 + .5 * z + .04 * noise(r, .8); T['web'] = .34 + .2 * z + .02 * noise(r, 1)
    im = np.zeros((1024, 1024))
    for n, k in enumerate(LAYERS):
        a, b = divmod(n, 4); im[a * N:(a + 1) * N, b * N:(b + 1) * N] = H[k]; im[(a + 2) * N:(a + 3) * N, b * N:(b + 1) * N] = T[k]
    return Image.fromarray((np.clip(im, 0, 1) * 255).round().astype(np.uint8))


# ---- printed atlas --------------------------------------------------------------------------
S = 4                                   # supersampling
W, HT = 1024, 512
ATLAS = {}
WHITE, GREY, RED, YEL = (238, 240, 240, 255), (150, 154, 156, 255), (226, 34, 26, 255), (247, 186, 30, 255)


def font(px, w='SemiBold'): return ImageFont.truetype(F + f'InterDisplay-{w}.otf', int(px * S))


class Sheet:
    def __init__(s): s.im = Image.new('RGBA', (W * S, HT * S), (0, 0, 0, 0)); s.d = ImageDraw.Draw(s.im); s.cx = 0; s.cy = 296; s.rh = 0
    def cell(s, name, x, y, w, h): ATLAS[name] = (x, y, w, h); return x, y
    def flow(s, name, w, h):
        if s.cx + w > W: s.cx = 0; s.cy += s.rh; s.rh = 0
        r = s.cell(name, s.cx, s.cy, w, h); s.cx += w; s.rh = max(s.rh, h); assert s.cy + h <= HT, name; return r
    def text(s, x, y, t, px, col=WHITE, w='SemiBold', a='mm'): s.d.text((x * S, y * S), t, font=font(px, w), fill=col, anchor=a)
    def line(s, p, col=WHITE, w=1.6, curve=True): s.d.line([(a * S, b * S) for a, b in p], fill=col, width=max(1, int(w * S)), joint='curve' if curve else None)
    def ell(s, x, y, r, col=None, fill=None, w=1.6, ry=None): ry = ry or r; s.d.ellipse([(x - r) * S, (y - ry) * S, (x + r) * S, (y + ry) * S], outline=col, fill=fill, width=int(w * S))
    def arc(s, x, y, r, a, b, col=WHITE, w=1.6): s.d.arc([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], a, b, fill=col, width=max(1, int(w * S)))
    def poly(s, p, col=WHITE): s.d.polygon([(a * S, b * S) for a, b in p], fill=col)
    def rect(s, x, y, w, h, r=0, col=None, fill=None, lw=1.6): s.d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], r * S, outline=col, fill=fill, width=int(lw * S))


def pol(cx, cy, r, deg): a = np.radians(deg); return cx + r * np.sin(a), cy - r * np.cos(a)      # 0 = up, clockwise


def dial(s, name, x, y, z, lo, hi, major, minor, a0, a1, label, unit='', num=.68, fs=.13, red=None, face=(9, 10, 11, 255), step=1, fmt=str):
    s.cell(name, x, y, z, z); c = z / 2; cx, cy = x + c, y + c; R = c - 1.5; s.ell(cx, cy, R, fill=face); s.arc(cx, cy, R * .985, 0, 360, (58, 61, 64, 255), z * .006)
    ang = lambda v: a0 + (a1 - a0) * (v - lo) / (hi - lo)
    if red is not None: s.arc(cx, cy, R * .93, ang(red) - 90, ang(hi) - 90, RED, z * .030)
    v = lo
    while v <= hi + 1e-6:
        mj = abs((v - lo) / major - round((v - lo) / major)) < 1e-6; col = RED if red is not None and v >= red - 1e-6 else WHITE
        s.line([pol(cx, cy, R * .94, ang(v)), pol(cx, cy, R * (.80 if mj else .87), ang(v))], col if mj else (GREY if col == WHITE else RED), z * (.014 if mj else .007), False)
        if mj and round((v - lo) / major) % step == 0: q = pol(cx, cy, R * num, ang(v)); s.text(q[0], q[1], fmt(int(round(v))), z * fs, col, 'Bold')
        v += minor
    if label: s.text(cx, cy + (R * .36 if name != 'tach' else -R * .34), label, z * (.052 if z > 200 else .075), GREY, 'SemiBold')
    if unit: s.text(cx, cy + R * .52, unit, z * (.05 if z > 200 else .07), GREY, 'Medium')
    s.ell(cx, cy, z * .055, fill=(22, 23, 24, 255), col=(70, 73, 76, 255), w=z * .006)


def icons(s):
    c = 44; m = c / 2
    def I(name, f): x, y = s.flow(name, c, c); f(x + m, y + m)
    def T(name, t, px=15, col=WHITE, sub=None): I(name, lambda x, y: (s.text(x, y - (5 if sub else 0), t, px, col, 'ExtraBold'), sub and s.text(x, y + 9, sub, 9, GREY, 'Bold')))
    def fan(x, y):
        for k in range(3): q = pol(x, y, 7, k * 120 + 20); s.ell(q[0], q[1], 5.2, fill=WHITE)
        s.ell(x, y, 3, fill=(0, 0, 0, 255), col=WHITE, w=1.4)
    I('fan', fan)
    I('hazard', lambda x, y: [s.line([pol(x, y + 2, r, a) for a in (0, 120, 240, 0, 120)], RED, 2.6) for r in (15, 7.5)])
    def screen(x, y, rear):
        s.line([(x - 13, y - 9), (x + 13, y - 9), (x + 15, y + 6), (x - 15, y + 6), (x - 13, y - 9)] if rear else [(x - 15, y - 5), (x - 8, y - 11), (x + 8, y - 11), (x + 15, y - 5), (x + 11, y + 6), (x - 11, y + 6), (x - 15, y - 5)], WHITE, 2)
        for d in (-6, 0, 6): s.line([(x + d + np.sin(t) * 2, y + 13 - t * 2.1) for t in np.linspace(0, 6.3, 10)], WHITE, 1.8)
    I('def_f', lambda x, y: screen(x, y, 0)); I('def_r', lambda x, y: screen(x, y, 1))
    I('recirc', lambda x, y: (s.arc(x, y, 11, 200, 520, WHITE, 2.4), s.poly([(x - 16, y - 2), (x - 5, y - 3), (x - 11, y - 11)])))
    def seatheat(x, y): s.line([(x - 10, y - 13), (x - 6, y + 6), (x + 9, y + 8)], WHITE, 3.6); [s.line([(x + d + np.sin(t) * 1.8, y + 3 - t * 2) for t in np.linspace(0, 6.3, 10)], RED, 1.8) for d in (1, 7)]
    I('seat', seatheat)
    I('lock', lambda x, y: (s.rect(x - 9, y - 2, 18, 13, 2, fill=WHITE), s.arc(x, y - 3, 6.5, 180, 360, WHITE, 2.6)))
    I('window', lambda x, y: (s.line([(x - 13, y + 10), (x - 13, y - 2), (x - 3, y - 11), (x + 13, y - 11), (x + 13, y + 10), (x - 13, y + 10)], WHITE, 2), s.line([(x, y - 5), (x, y + 5)], WHITE, 2), s.poly([(x - 4, y + 1), (x + 4, y + 1), (x, y + 7)])))
    I('mirror', lambda x, y: (s.rect(x - 11, y - 8, 22, 14, 5, WHITE, lw=2.2), s.line([(x, y + 6), (x, y + 12)], WHITE, 3)))
    def lamp(x, y, fog=0): s.arc(x + 3, y, 10, 270, 450, WHITE, 2.4); s.line([(x + 3, y - 10), (x + 3, y + 10)], WHITE, 2.4); [s.line([(x - 3, y + d), (x - 14, y + d + 3)], WHITE, 2) for d in (-7, -1, 5)]
    I('light', lamp)
    I('wiper', lambda x, y: (s.arc(x, y + 9, 17, 215, 325, WHITE, 2), s.line([(x, y + 9), (x + 9, y - 6)], WHITE, 2.4), s.arc(x, y + 9, 7, 215, 325, WHITE, 2)))
    I('turn', lambda x, y: (s.poly([(x - 16, y), (x - 6, y - 8), (x - 6, y + 8)]), s.poly([(x + 16, y), (x + 6, y - 8), (x + 6, y + 8)])))
    I('phone', lambda x, y: (s.arc(x + 6, y - 6, 15, 90, 180, WHITE, 5.4), s.ell(x - 8, y - 7, 4, fill=WHITE), s.ell(x + 7, y + 8, 4, fill=WHITE)))
    T('volp', '+', 26); T('volm', '\u2013', 26); I('next', lambda x, y: (s.poly([(x - 9, y - 9), (x + 3, y), (x - 9, y + 9)]), s.line([(x + 6, y - 9), (x + 6, y + 9)], WHITE, 3)))
    I('menu', lambda x, y: [s.line([(x - 9, y + d), (x + 9, y + d)], WHITE, 2.6) for d in (-7, 0, 7)])
    T('drs', 'DRS', 15); T('pit', 'PIT', 16, YEL); T('esc', 'ESC', 14, WHITE, 'OFF'); T('ac', 'A/C', 15); T('auto', 'AUTO', 13); T('tc', 'TC', 17); T('sport', 'SPORT', 11.5, YEL); T('park', '(P)', 17, RED)
    I('damper', lambda x, y: (s.line([(x, y - 14), (x, y - 7)], WHITE, 3), s.rect(x - 5, y - 7, 10, 12, 1, WHITE, lw=2.2), s.line([(x, y + 5), (x, y + 14)], WHITE, 3), [s.line([(x - 10, y - 8 + 5 * k), (x + 10, y - 5 + 5 * k)], WHITE, 1.6) for k in range(4)]))
    I('exhaust', lambda x, y: (s.ell(x - 7, y, 6.5, WHITE, w=2.4), s.ell(x + 9, y, 6.5, WHITE, w=2.4)))
    T('start', 'START', 12, WHITE, 'STOP'); I('hold', lambda x, y: (s.ell(x, y, 11, WHITE, w=2.2), s.text(x, y, 'A', 13)))
    T('plus', '+', 30); T('minus', '\u2013', 30); T('airbag', 'AIRBAG', 10, GREY)


def prints():
    s = Sheet(); d2 = lambda v: str(v)
    dial(s, 'tach', 0, 0, 288, 0, 10, 1, .5, -122, 112, '1/min x 1000', '', .66, .115, 9)
    s.rect(144 - 51, 184, 102, 46, 6, (64, 67, 70, 255), (3, 4, 5, 255), 1.4)                # window for the digital readout
    dial(s, 'speedo', 288, 0, 224, 0, 350, 50, 10, -130, 130, 'km/h', '', .67, .098)
    s.cell('oil', 512, 0, 224, 224); dial(s, 'oil', 512, 0, 224, 40, 160, 40, 10, -145, -35, '', '', .66, .10, 140)
    cx, cy, R = 624, 112, 110.5                                                           # right half of the same face: oil pressure
    for v in np.arange(0, 6.01, .5):
        q = 145 - 110 * v / 6; mj = v % 2 == 0; s.line([pol(cx, cy, R * .94, q), pol(cx, cy, R * (.80 if mj else .87), q)], WHITE if mj else GREY, 3 if mj else 1.6, False)
        if mj: p = pol(cx, cy, R * .66, q); s.text(p[0], p[1], str(int(v)), 22, WHITE, 'Bold')
    s.text(cx - 30, cy + 52, '\u00b0C', 13, GREY); s.text(cx + 32, cy + 52, 'bar', 13, GREY); s.text(cx, cy - 72, 'OIL', 15, GREY)
    s.ell(cx, cy, 12, fill=(22, 23, 24, 255), col=(70, 73, 76, 255), w=1.4)
    dial(s, 'fuel', 736, 0, 144, 0, 4, 2, 1, -120, 120, 'FUEL', '', .60, .17, None, fmt=lambda v: {0: 'E', 2: '\u00bd', 4: 'F'}[v])
    dial(s, 'water', 880, 0, 144, 50, 130, 40, 20, -120, 120, '\u00b0C', '', .60, .15, 115)
    x, y = s.cell('clock', 736, 144, 144, 144); cx, cy = x + 72, y + 72; s.ell(cx, cy, 70.5, fill=(9, 10, 11, 255)); s.arc(cx, cy, 69.5, 0, 360, (58, 61, 64, 255), 1)
    for k in range(60): s.line([pol(cx, cy, 66, k * 6), pol(cx, cy, 57 if k % 5 == 0 else 62, k * 6)], WHITE if k % 5 == 0 else GREY, 2.4 if k % 5 == 0 else 1, False)
    for k in (12, 3, 6, 9): q = pol(cx, cy, 44, k * 30); s.text(q[0], q[1], str(k), 21, WHITE, 'Bold')
    s.text(cx, cy + 22, 'CHRONO', 8.5, GREY)
    # mode ring, hub badge, tags to the right of the clock
    x, y = s.cell('mode', 880, 144, 96, 96); cx, cy = x + 48, y + 48
    for t, a, c in (('N', -60, WHITE), ('S', -20, WHITE), ('S+', 20, YEL), ('T', 60, RED), ('W', 100, (90, 170, 235, 255))): q = pol(cx, cy, 39, a); s.text(q[0], q[1], t, 14, c, 'ExtraBold')
    s.arc(cx, cy, 30, 0, 360, GREY, 1.2)
    x, y = s.cell('dots', 976, 144, 48, 144)                                                # ceramic dots, solid at the top
    for j in range(12):
        for i in range(4): r_ = 6.4 * (1 - j / 12) ** .9 + .3; s.ell(x + 6 + 12 * i, y + 6 + 12 * j, r_, fill=(6, 6, 7, 255))
    x, y = s.cell('ring', 880, 240, 48, 48); s.arc(x + 24, y + 24, 21, 0, 360, WHITE, 3); s.line([(x + 24, y + 3), (x + 24, y + 13)], WHITE, 4)
    x, y = s.cell('solid', 928, 240, 48, 48); s.d.rectangle([x * S, y * S, (x + 48) * S, (y + 48) * S], fill=(255, 255, 255, 255))
    x, y = s.cell('badge', 512, 224, 72, 72); cx, cy = x + 36, y + 36; s.ell(cx, cy, 34, col=(176, 179, 182, 255), fill=(12, 13, 14, 255), w=2.6); s.text(cx, cy - 1, 'GT', 29, (214, 217, 220, 255), 'Black')
    x, y = s.cell('gate', 584, 224, 152, 64)
    for k, t in enumerate('PRNDM'): s.text(x + 16 + 30 * k, y + 32, t, 22, RED if t == 'R' else WHITE, 'Bold')
    x, y = s.cell('plaque', 288, 224, 224, 44); s.text(x + 112, y + 22, 'C H A N D I G A R H', 19, (190, 193, 196, 255), 'SemiBold')
    icons(s)
    x, y = s.flow('toll', 132, 78); s.rect(x + 1, y + 1, 130, 76, 7, fill=(236, 238, 236, 255)); s.rect(x + 1, y + 1, 130, 22, 7, fill=(18, 88, 60, 255)); s.d.rectangle([(x + 1) * S, (y + 14) * S, (x + 131) * S, (y + 23) * S], fill=(18, 88, 60, 255)); s.text(x + 66, y + 12, 'TOLL PASS', 13, WHITE, 'ExtraBold')
    r = np.random.default_rng(3); b = x + 10
    while b < x + 118: w = r.choice([1.2, 2.2, 3.4]); s.d.rectangle([b * S, (y + 30) * S, (b + w) * S, (y + 57) * S], fill=(20, 20, 22, 255)); b += w + r.choice([1.4, 2.4])
    s.text(x + 66, y + 67, 'CH01 GT 0992', 11, (30, 30, 32, 255), 'Bold')
    x, y = s.flow('tax', 78, 78); s.ell(x + 39, y + 39, 37, fill=(240, 226, 170, 255), col=(150, 40, 34, 255), w=3); s.text(x + 39, y + 24, 'ROAD TAX', 10, (120, 30, 26, 255), 'ExtraBold'); s.text(x + 39, y + 42, '2027', 21, (40, 40, 42, 255), 'Black'); s.text(x + 39, y + 59, 'UT CHD', 9.5, (60, 60, 62, 255), 'Bold')
    x, y = s.flow('visor', 150, 50); s.rect(x + 1, y + 1, 148, 48, 4, fill=(206, 176, 40, 255)); s.d.rectangle([(x + 38) * S, (y + 5) * S, (x + 145) * S, (y + 45) * S], fill=(238, 238, 234, 255)); s.poly([(x + 20, y + 11), (x + 32, y + 35), (x + 8, y + 35)], (20, 20, 20, 255)); s.text(x + 20, y + 28, '!', 16, (206, 176, 40, 255), 'Black')
    for k, t in enumerate(('AIRBAG FITTED', 'WEAR YOUR BELT', 'NO REAR CHILD SEAT')): s.text(x + 92, y + 13 + 12 * k, t, 9, (30, 30, 30, 255), 'Bold')
    im = s.im.resize((W, HT), Image.LANCZOS); a = np.array(im)
    # colour under transparent pixels: spread it so mip levels do not get dark fringes
    m = a[..., 3] > 0; col = a[..., :3].astype(float) * (a[..., 3:] / 255.); w = a[..., 3] / 255.
    b = np.dstack([gaussian_filter(col[..., k], 3) for k in range(3)]) / np.maximum(gaussian_filter(w, 3)[..., None], 1e-4); a[..., :3] = np.where(m[..., None], a[..., :3], np.clip(b, 0, 255))
    return Image.fromarray(a)


def make(out):
    os.makedirs(out, exist_ok=True); detail().save(out + '/detail.webp', quality=52, method=6); prints().save(out + '/print.webp', quality=80, alpha_quality=85, method=6, exact=True)
    print({f: os.path.getsize(f'{out}/{f}') for f in ('detail.webp', 'print.webp')}); return ATLAS


if __name__ == '__main__':
    import sys; o = sys.argv[1]; make(o); Image.open(o + '/detail.webp').save(o + '/detail.png'); im = Image.open(o + '/print.webp'); bg = Image.new('RGBA', im.size, (40, 60, 80, 255)); bg.alpha_composite(im.convert('RGBA')); bg.save(o + '/print.png')
