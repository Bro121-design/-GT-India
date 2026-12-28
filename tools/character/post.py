"""Finishing: moving part over the clean plate, slow push-ins, steam, confetti, titles, then the mp4.
python post.py film_dir sound.wav font.ttf out.mp4 [--scale .5] [--still t1,t2,.. sheet.png]"""
import json, math, os, subprocess, sys
import numpy as np
import cv2
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont

FPS = 24; W, H = 1080, 1920
SHOTS = [('hello', 2.6), ('crack', 3.7), ('whisk', 2.5), ('pour', 3.3), ('flip', 4.6), ('tada', 3.8)]
START = {}; T = 0
for n_, d_ in SHOTS: START[n_] = T; T += d_
N = round(T * FPS); DIR, WAV, FONT, OUT = sys.argv[1:5]
BOX = json.load(open(f'{DIR}/plan.json')); cv2.setNumThreads(1); PL = {}


def ease(a, b, x): x = min(1, max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x)
def locate(t):
    for n, d in SHOTS:
        if t < START[n] + d - 1e-6: return n, t - START[n], d
def back(x): x = min(1, max(0, x)); c = 2.2; return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def plate(n):
    if n not in PL:
        PL.clear(); PL[n] = cv2.resize(cv2.imread(f'{DIR}/plate_{n}.png'), (W, H)).astype(np.float32)
    return PL[n]


def base(j, n):
    """The picture as filmed, 1080 x 1920."""
    bg = plate(n); im = cv2.imread(f'{DIR}/{j:04d}.png')
    if im is None: return None
    x0, x1, y0, y1 = BOX[n]; X0, X1, Y0, Y1 = round(x0 * W), round(x1 * W), round((1 - y1) * H), round((1 - y0) * H); w, h = X1 - X0, Y1 - Y0
    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
    im += .75 * (im - cv2.GaussianBlur(im, (0, 0), 1.7)); f = 34.
    ax = np.ones(w, np.float32); ay = np.ones(h, np.float32); r = np.arange(int(f)) / f; r = r * r * (3 - 2 * r)
    if X0 > 0: ax[:len(r)] = r                       # soft edges, except at the edge of the picture
    if X1 < W: ax[-len(r):] = r[::-1]
    if Y0 > 0: ay[:len(r)] = r
    if Y1 < H: ay[-len(r):] = r[::-1]
    a = (ay[:, None] * ax)[..., None]; out = bg.copy(); out[Y0:Y1, X0:X1] = out[Y0:Y1, X0:X1] * (1 - a) + im * a
    return out


def camera(im, n, u, d):
    z = {'hello': 1.005 + .035 * ease(0, d, u), 'crack': 1.0 + .06 * ease(0, d, u), 'whisk': 1.02 + .035 * u / d, 'pour': 1.0 + .045 * u / d, 'flip': 1.004 + .07 * ease(3.0, 4.4, u), 'tada': 1.0 + .075 * ease(0, d, u)}[n]
    cx, cy = {'hello': (.45, .42), 'crack': (.55, .50), 'whisk': (.5, .5), 'pour': (.44, .60), 'flip': (.48, .40), 'tada': (.48, .40)}[n]; dx = dy = 0
    if n == 'flip' and u > 2.95: k = math.exp(-(u - 2.95) * 8) * 13; dy = k * math.sin((u - 2.95) * 62); z += .010 * math.exp(-(u - 2.95) * 5)
    if n == 'tada': z += .022 * math.exp(-max(0, u - .40) * 6) * (u > .36)
    M = np.array([[z, 0, cx * W * (1 - z) + dx], [0, z, cy * H * (1 - z) + dy]], np.float32)
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT), M


# steam: wisps that rise, curl and thin out
rs = np.random.RandomState(5); WISP = [(rs.uniform(-1, 1), rs.uniform(0, 6.28), rs.uniform(.8, 1.2), rs.uniform(0, 1)) for _ in range(5)]


def steam(im, M, t, at, amt, size=1.):
    if amt <= .01: return im
    q = 3; x0, y0 = M @ np.array([at[0] * W, at[1] * H, 1]); L = 400 * size; j0, j1 = max(0, int((y0 - L) / q)), int((y0 + 6) / q); X = np.arange(W // q)[None] * q
    k = ((y0 - np.arange(j0, j1) * q) / L).clip(0, 1)[:, None]; lay = np.zeros((j1 - j0, W // q), np.float32)
    for i, (sx, ph, sp, off) in enumerate(WISP):
        c = x0 + ((i - 2) * 38 + sx * 14) * size + size * (46 * k ** .8 * np.sin(k * 7.5 - t * 2.6 * sp + ph) + 20 * k * np.sin(k * 15 - t * 3.7 * sp + ph * 2)); w = size * (7 + 30 * k)
        puff = .5 + .5 * np.sin(k * 9 - t * 4.2 * sp + off * 6.28); lay += np.exp(-((X - c) / w) ** 2) * (k / .12).clip(0, 1) * (1 - k) ** 1.3 * (.25 + .75 * puff) * (1.25 - .5 * k)
    a = np.zeros((H // q, W // q), np.float32); a[j0:j1] = lay; a = (1 - np.exp(-cv2.resize(cv2.GaussianBlur(a, (0, 0), 1.6 * size), (W, H), interpolation=cv2.INTER_CUBIC).clip(0) * .95 * amt))[..., None]
    return im * (1 - a) + np.array([244, 249, 252], np.float32) * a


CONF = []
for i in range(150):
    side = -1 if i % 2 else 1; CONF.append((side, rs.uniform(0, .22) if i < 100 else rs.uniform(.5, 1.0), rs.uniform(90, 470) if i % 4 else rs.uniform(470, 1150), rs.uniform(1750, 2850), rs.uniform(0, 6.28), rs.uniform(3, 9), rs.uniform(9, 20), [(66, 82, 235), (70, 200, 252), (190, 120, 245), (150, 200, 70), (240, 190, 90), (245, 250, 255)][i % 6], rs.uniform(0, 1)))


def clear(M):
    """1 where confetti may show: it passes behind his face and the plate."""
    m = np.zeros((H // 4, W // 4), np.float32); z = M[0, 0]
    for cx, cy, rx, ry in ((.447, .388, .215, .118), (.437, .628, .175, .092)):
        x, y = M @ np.array([cx * W, cy * H, 1]); cv2.ellipse(m, (int(x / 4), int(y / 4)), (int(rx * W * z / 4), int(ry * H * z / 4)), 0, 0, 360, 1., -1)
    return 1 - cv2.resize(cv2.GaussianBlur(m, (0, 0), 4), (W, H))[..., None]


def confetti(im, u, M):
    if u < 0: return im
    ov = im.copy()
    for side, dly, vx, vy, ph, sp, s, col, shp in CONF:
        a = u - dly
        if a < 0: continue
        dr = 1.55; x = W / 2 - side * (W / 2 + 30) + side * vx * (1 - math.exp(-dr * a)) / dr * 1.0; y = H * .80 - vy * (1 - math.exp(-dr * a)) / dr + 210 * a * a * .5 + 170 * a
        x += 26 * math.sin(ph + a * 4) * min(1, a)
        if y > H + 40 or not -40 < x < W + 40: continue
        f = math.cos(ph + a * sp); r = ph + a * sp * .4; c = tuple(float(q * (.72 + .28 * abs(f))) for q in col)
        if shp < .7: pts = [(x + s * (p * math.cos(r) - q * f * .62 * math.sin(r)), y + s * (p * math.sin(r) + q * f * .62 * math.cos(r))) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; cv2.fillPoly(ov, [np.int32(np.array(pts) * 16)], c, cv2.LINE_AA, 4)
        else: cv2.ellipse(ov, (int(x), int(y)), (max(2, int(s * .7)), max(2, int(s * .7 * abs(f)))), math.degrees(r), 0, 360, c, -1, cv2.LINE_AA)
    k = clear(M); return im * (1 - k) + ov * k


GL = {}


def glyph(ch, size, fill):
    k = (ch, size, fill)
    if k not in GL:
        ft = ImageFont.truetype(FONT, size); p = 70; w = int(ft.getlength(ch)); S = (w + 2 * p, int(size * 1.5) + 2 * p); o = (p, p)
        a = Image.new('RGBA', S, (0, 0, 0, 0)); d = ImageDraw.Draw(a); d.text((o[0], o[1] + 12), ch, font=ft, fill=(74, 14, 38, 255), stroke_width=17, stroke_fill=(74, 14, 38, 255)); d.text(o, ch, font=ft, fill=(74, 14, 38, 255), stroke_width=17, stroke_fill=(74, 14, 38, 255))
        b = Image.new('RGBA', S, (0, 0, 0, 0)); d = ImageDraw.Draw(b); d.text(o, ch, font=ft, fill=fill)
        GL[k] = (np.array(a), np.array(b), ft.getlength(ch), p)
    return GL[k]


def title(im, text, u, end, cy, size, fills):
    """Letters pop up one after the other, sit with a small wave, and drop away."""
    if u < 0 or u > end + .3: return im
    gs = [glyph(c, size, fills[i % len(fills)]) for i, c in enumerate(text)]; tot = sum(g[2] for g in gs); lays = [np.zeros((H, W, 4), np.float32), np.zeros((H, W, 4), np.float32)]; x = (W - tot) / 2
    for i, (c, g) in enumerate(zip(text, gs)):
        s = back((u - i * .045) / .30) * (1 - ease(end + i * .008, end + .16 + i * .008, u)); X = x + g[2] / 2; x += g[2]
        if c == ' ' or s <= .02: continue
        r = math.sin(u * 5 + i * .7) * 2.2 * 0 + (1 - min(1, (u - i * .045) / .30)) * -16; y = cy + 7 * math.sin(u * 4.4 - i * .55)
        for L, a in zip(lays, g[:2]):
            h, w = a.shape[:2]; ca, sa = s * math.cos(math.radians(r)), s * math.sin(math.radians(r)); mx, my = w / 2, g[3] + size * .80
            m = np.array([[ca, -sa, X - ca * mx + sa * my], [sa, ca, y - sa * mx - ca * my]], np.float32); y0, y1 = max(0, int(cy - size * 1.6)), min(H, int(cy + size * 1.3)); m[1, 2] -= y0
            q = a.astype(np.float32); q[..., :3] *= q[..., 3:] / 255; wq = cv2.warpAffine(q, m, (W, y1 - y0), flags=cv2.INTER_LINEAR); al = wq[..., 3:] / 255; L[y0:y1] = L[y0:y1] * (1 - al) + wq
    for L in lays: al = L[..., 3:] / 255; im = im * (1 - al) + L[..., 2::-1]
    return im


yy, xx = np.mgrid[0:H, 0:W]; VIG = (1 - .20 * np.clip(np.hypot((xx / W - .5) * 1.15, (yy / H - .47)) / .72, 0, 1) ** 2.6)[..., None].astype(np.float32)
CREAM, YOLK = (255, 247, 226, 255), (255, 205, 64, 255)


def frame(j):
    t = j / FPS; n, u, d = locate(t); im = base(j, n)
    if im is None: return None
    im, M = camera(im, n, u, d)
    if n == 'pour': im = steam(im, M, t, (.43, .765), .85 * ease(1.1, 2.4, u), 1.15)
    if n == 'flip': im = steam(im, M, t, (.44, .695), .75 * ((u < 1.3) * (1 - ease(1.0, 1.3, u)) + ease(3.0, 3.5, u)), .62)
    if n == 'tada': im = steam(im, M, t, (.43, .58), .50 * ease(.5, 1.2, u), .62)
    im = im * VIG
    if n == 'tada': im = confetti(im, u - .42, M)
    if n == 'hello': im = title(im, 'Omelette time!', u - .35, 1.85, 1640, 128, [CREAM])
    if n == 'tada': im = title(im, 'Ta-da!', u - .42, 9, 1640, 230, [YOLK, CREAM])
    if j < 4: im = im * (.25 + .75 * j / 4)
    if j > N - 7: im = im * (max(0, N - 1 - j) / 6) ** .8
    g = np.random.RandomState(j).normal(0, 1.5, (H // 2, W // 2)).astype(np.float32); im = im + cv2.resize(g, (W, H))[..., None]
    return np.clip(im + .5, 0, 255).astype(np.uint8)


def small(j): f = frame(j); return j, None if f is None else cv2.resize(f, (W // 3, H // 3), interpolation=cv2.INTER_AREA)


if __name__ == '__main__':
    if '--still' in sys.argv:
        i = sys.argv.index('--still'); js = [int(round(float(q) * FPS)) for q in sys.argv[i + 1].split(',')]
        with Pool(3) as p: r = [f for _, f in p.imap(small, js) if f is not None]
        c = 7; rows = [np.hstack(r[k:k + c] + [np.zeros_like(r[0])] * (c - len(r[k:k + c]))) for k in range(0, len(r), c)]; cv2.imwrite(sys.argv[i + 2], np.vstack(rows)); print(len(r), 'of', len(js))
    else:
        miss = [j for j in range(N) if not os.path.exists(f'{DIR}/{j:04d}.png')]; assert not miss, f'{len(miss)} frames missing: {miss[:9]}'
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', WAV, '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-vf', 'scale=out_color_matrix=bt709:out_range=tv', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', '-shortest', OUT], stdin=subprocess.PIPE)
        with Pool(4) as p:
            for f in p.imap(frame, range(N), chunksize=4): ff.stdin.write(f.tobytes())
        ff.stdin.close(); assert ff.wait() == 0; print('done', OUT)
