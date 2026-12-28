"""Painted textures: iris, hair strands, sock knit, fleece."""
import numpy as np, os
from PIL import Image, ImageDraw, ImageFilter

OUT = os.environ.get('CH_OUT', '/tmp/ch')
os.makedirs(OUT, exist_ok=True)


def save(a, n):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(f'{OUT}/{n}.png')


def st(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def mixc(a, b, t):
    return a * (1 - t[..., None]) + np.array(b) * t[..., None]


def iris(N=1024):
    y, x = np.mgrid[0:N, 0:N]
    x = (x + .5) / N * 2 - 1; y = 1 - (y + .5) / N * 2
    r = np.hypot(x, y); th = np.arctan2(y, x)
    c = np.ones((N, N, 3)) * [.955, .945, .935]
    c = mixc(c, [.90, .80, .77], st(.52, .98, r) * .75)
    I = .575                                   # iris radius on the ball
    rs = np.random.RandomState(1)
    fib = sum(np.sin(th * k + rs.uniform(0, 6.28) + 2.0 * np.sin(r * 9 + k)) for k in rs.randint(20, 90, 14)) / 14 * 1.8
    k = r / I
    deep, mid, warm = np.array([.085, .035, .018]), np.array([.27, .125, .055]), np.array([.62, .33, .14])
    low = st(.45, -.95, y / I)                 # light pooling in the lower half
    ir = mixc(np.ones((N, N, 3)) * deep, mid, st(1.0, .62, k) * (.62 + .38 * low))
    ir = mixc(ir, warm, np.clip(low * st(.35, .62, k) * st(.98, .72, k) * (.72 + .20 * fib), 0, 1))
    ir *= (1 + .12 * fib * st(.4, .6, k))[..., None]
    ir *= (1 - .55 * st(-.1, .9, y / I))[..., None]    # shade under the lid
    ir = mixc(ir, [.030, .014, .010], st(.84, .985, k))
    ir = mixc(ir, [.008, .006, .008], st(.53, .47, k))
    c = c * (1 - st(1.02, .975, k))[..., None] + ir * st(1.02, .975, k)[..., None]
    save(c, 'iris')


def strands(N=512):
    """Hair: colour streaks and a matching normal map. u across, v along."""
    rs = np.random.RandomState(2)
    f = np.fft.fftfreq(N) * N
    fy, fx = np.meshgrid(f, f, indexing='ij')
    sp = np.exp(-(fy / 3.0) ** 2) * (np.abs(fx) ** -.25 if False else 1 / (1 + (np.abs(fx) / 40) ** 1.2)) * (np.abs(fx) > 3)
    n = np.fft.ifft2(np.fft.fft2(rs.normal(size=(N, N))) * sp).real
    n /= n.std()
    h = n * .5
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .55
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .55
    z = np.ones_like(h); l = np.sqrt(dx ** 2 + dy ** 2 + 1)
    save(np.stack([-dx / l, dy / l, z / l], -1) * .5 + .5, 'hair_n')
    k = np.clip(.5 + n * .22, 0, 1)
    c = mixc(np.ones((N, N, 3)) * [.030, .022, .022], [.115, .082, .072], k)
    save(c, 'hair_c')


def fleece(N=512):
    rs = np.random.RandomState(5)
    f = np.fft.fftfreq(N) * N
    fy, fx = np.meshgrid(f, f, indexing='ij'); r = np.hypot(fx, fy)
    n = np.fft.ifft2(np.fft.fft2(rs.normal(size=(N, N))) * np.exp(-((r - 60) / 45) ** 2)).real
    n /= n.std()
    dx = (np.roll(n, -1, 1) - np.roll(n, 1, 1)) * .22; dy = (np.roll(n, -1, 0) - np.roll(n, 1, 0)) * .22
    l = np.sqrt(dx ** 2 + dy ** 2 + 1)
    save(np.stack([-dx / l, dy / l, 1 / l], -1) * .5 + .5, 'fleece_n')


# ---- socks: rows of knitting, painted stitch by stitch ----------------------

CREAM, MINT, TEAL, INK, BLUE = [np.array(c) / 255. for c in
    [(238, 234, 222), (164, 214, 207), (104, 172, 168), (44, 74, 74), (38, 96, 178)]]

STAR = ["......#......", ".##..###..##.", ".###.###.###.", ".####.#.####.", "..####.####..", "...###.###...",
        "###..#.#..###", "#.###...###.#", "###..#.#..###", "...###.###...", "..####.####..", ".####.#.####.", ".###.###.###.", ".##..###..##.", "......#......"]


def sock():
    """v runs toe (0) to ankle (1); u round the foot, 4 repeats of the star."""
    W, HH = 64, 96
    g = np.zeros((HH, W, 3)); g[:] = CREAM
    def band(a, b, c): g[a:b] = c
    band(0, 25, BLUE)
    band(25, 35, MINT)
    g[27, :] = INK; g[33, :] = INK
    for x in range(0, W, 8):
        for (dy, dx) in [(0, 0), (1, 1), (1, -1), (0, 1), (0, -1), (-1, 0), (1, 0)]:
            g[30 + dy, (x + dx) % W] = TEAL if abs(dx) else INK
    band(35, 57, CREAM)
    for x in range(0, W, 4):
        g[36, x] = TEAL; g[55, x + 2] = TEAL
    for rep in range(4):
        for i, row in enumerate(STAR):
            for j, ch in enumerate(row):
                if ch == '#':
                    g[38 + i, (rep * 16 + 1 + j) % W] = INK
        for i in (42, 46, 50):
            g[i:i + 2, (rep * 16 + 15) % W] = TEAL
    band(57, 60, MINT)
    band(60, 69, CREAM)
    for i in range(9):
        for x in range(0, W, 8):
            for k in range(3):
                g[60 + i, (x + i + k) % W] = TEAL if k == 2 else INK
    band(69, 77, MINT)
    g[69::2, ::2] *= .93
    band(77, 86, CREAM)
    for x in range(W):
        g[79 + (x % 4 if x % 8 < 4 else 3 - x % 4), x] = INK
        g[84, x] = TEAL if x % 2 else CREAM
    band(86, 96, MINT)
    # upsample to V-shaped stitches
    S = 16
    a = np.kron(g, np.ones((S, S, 1)))
    yy, xx = np.mgrid[0:HH * S, 0:W * S]
    skew = np.abs(((xx % S) + .5) / S - .5) * S * .9
    src = np.clip(((yy + skew).astype(int)) // S, 0, HH - 1)
    a = g[src, (xx // S)]
    ph = ((yy + skew) % S) / S
    hgt = np.sin(np.pi * ph) ** .6 * np.clip(np.abs(np.sin(np.pi * ((xx % S) + .5) / (S / 2))), 0, 1) ** .5
    rs = np.random.RandomState(3)
    a = a * (.70 + .34 * hgt)[..., None] * (1 + rs.normal(0, .035, hgt.shape))[..., None]
    save(a[::-1], 'sock_c')
    h = hgt[::-1] * 3.0
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5
    l = np.sqrt(dx ** 2 + dy ** 2 + 1)
    save(np.stack([-dx / l, dy / l, 1 / l], -1) * .5 + .5, 'sock_n')


def emblem(N=512):
    """His own badge: Himalayan peaks over woven bars."""
    K = 4
    im = Image.new('L', (N * K, N * K), 0); d = ImageDraw.Draw(im)
    P = lambda *a: [(x * N * K, y * N * K) for x, y in a]
    d.polygon(P((.05, .62), (.27, .28), (.40, .48), (.46, .62)), fill=255)
    d.polygon(P((.95, .62), (.73, .28), (.60, .48), (.54, .62)), fill=255)
    d.polygon(P((.20, .665), (.50, .08), (.80, .665)), fill=0)
    d.polygon(P((.235, .62), (.50, .13), (.765, .62)), fill=255)
    # snow line on the middle peak
    d.line(P((.36, .455), (.43, .40), (.49, .46), (.56, .39), (.64, .455)), fill=0, width=int(.028 * N * K), joint='curve')
    for i, y in enumerate((.685, .765, .845)):
        w = .43 - i * .085
        d.rounded_rectangle([(.5 - w) * N * K, y * N * K, (.5 + w) * N * K, (y + .045) * N * K], radius=.02 * N * K, fill=255)
    a = np.asarray(im.resize((N, N), Image.LANCZOS)) / 255.
    y, x = np.mgrid[0:N, 0:N]
    thr = .88 + .12 * np.sin((x + y * .35) * 1.3)
    c = np.ones((N, N, 4)); c[..., :3] = thr[..., None] * [.95, .95, .94]; c[..., 3] = a
    save(c, 'emblem')


if __name__ == '__main__':
    iris(); strands(); fleece(); sock()
