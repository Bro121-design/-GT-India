"""The film's soundtrack, made from nothing but numpy: a small ukulele tune and kitchen sounds.
python sound.py out.wav"""
import sys
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile

SR = 44100; TOTAL = 20.5; TAIL = .6
S = dict(hello=0, crack=2.6, whisk=6.3, pour=8.8, flip=12.1, tada=16.7)
N = int((TOTAL + TAIL) * SR); rs = np.random.RandomState(7)
music, fx, wet = (np.zeros((N, 2)) for _ in range(3))


def tt(d): return np.arange(int(d * SR)) / SR
def filt(x, lo=None, hi=None, o=2):
    if lo and hi: return sosfilt(butter(o, [lo, hi], 'band', fs=SR, output='sos'), x)
    return sosfilt(butter(o, lo or hi, 'high' if lo else 'low', fs=SR, output='sos'), x)
def noise(d): return rs.normal(size=int(d * SR))
def env(d, a=.004, r=.05):
    t = tt(d); return np.minimum(1, t / a) * np.minimum(1, (d - t) / r).clip(0)
def put(bus, x, t, g=1., pan=0., send=0.):
    i = int(t * SR); x = x[:max(0, N - i)] * g; l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4); st = np.stack([x * l, x * r], 1) * 1.41
    bus[i:i + len(x)] += st
    if send: wet[i:i + len(x)] += st * send
def hz(m): return 440 * 2 ** ((m - 69) / 12)


# ---- instruments
def pluck(m, d=1.1, bright=.55):                    # Karplus-Strong string
    p = SR / hz(m); n = int(p); k = (n + .5) / p; L = int((d + .02) * SR * k) + 4
    out = np.zeros(L + n + 2); out[1:n + 1] = filt(rs.uniform(-1, 1, n + 60), hi=1500 + 5200 * bright)[60:]; out[1:n + 1] -= out[1:n + 1].mean(); out /= np.abs(out).max(); dec = .5 * .9965 ** (n / 200)
    for i in range(n + 2, L, n - 1):                  # one period at a time
        j = np.arange(i, min(i + n - 1, L)); out[j] = dec * (out[j - n] + out[j - n - 1])
    t = tt(d); return np.interp(np.arange(len(t)) * k, np.arange(L), out[:L]) * env(d, .001, .15)   # resampled so that it is in tune
def glock(m, d=1.3):
    f = hz(m); t = tt(d); return (np.sin(2 * np.pi * f * t) * np.exp(-t * 4.5) + .35 * np.sin(2 * np.pi * f * 2.756 * t) * np.exp(-t * 11) + .12 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 22)) * env(d, .0015)
def bass(m, d=.42):
    f = hz(m); t = tt(d); return np.tanh(1.6 * (np.sin(2 * np.pi * f * t) + .25 * np.sin(4 * np.pi * f * t))) * np.exp(-t * 4) * env(d, .006, .06)
def kick():
    t = tt(.22); return np.sin(2 * np.pi * (52 * t + 9 * (1 - np.exp(-t * 32)) / 3.2)) * np.exp(-t * 17)
def clap():
    x = filt(noise(.16), 900, 3800); t = tt(.16); return x * (np.exp(-t * 38) + .7 * np.exp(-((t - .011) * 420) ** 2) + .6 * np.exp(-((t - .022) * 420) ** 2))
def shaker(d=.06): return filt(noise(d), 6500) * np.exp(-((tt(d) - .018) * 70) ** 2)
def brass(m, d):
    f = hz(m); t = tt(d); v = 1 + .004 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1, t * 3); ph = 2 * np.pi * f * np.cumsum(v) / SR; b = np.minimum(1, t / .06) * (.55 + .45 * np.exp(-t * 3))
    return sum(np.sin(k * ph) / k * b ** (k * .55) for k in range(1, 9)) * env(d, .02, .25)


# ---- the tune: 120 beats a minute, C - Am - F - G
B = .5; CH = [(60, 64, 67, 72), (57, 64, 69, 72), (57, 65, 69, 72), (59, 62, 67, 74)]; ROOT = [36, 33, 41, 43]
MEL = [(0, 76), (.5, 79), (1, 84), (2, 83), (2.5, 79), (3, 76), (4, 72), (4.5, 76), (5, 81), (6, 79), (7, 76), (8, 77), (8.5, 81), (9, 84), (10, 86), (10.5, 84), (11, 81), (12, 79), (12.5, 83), (13, 86), (14, 83), (15, 79)]
CACHE = {}
def uke(m, br): return CACHE.setdefault((m, br), pluck(m, 1.0, br))
QUIET = (13.32, 15.05)                               # everything holds its breath while the omelette is in the air
def on(t): return not QUIET[0] <= t < QUIET[1]
for beat in range(0, 41):
    t = beat * B; bar = beat // 4 % 4; ch = CH[bar]
    if t >= S['tada'] + .35 and beat > 38: break
    lift = t >= 6.0
    for off, g, up in ((0, .9, 0), (.5, .45, 1), (.75, .55, 0)) if beat % 2 == 0 else ((0, .6, 0), (.5, .75, 1)):
        q = t + off * B
        if not on(q): continue
        for i, m in enumerate(ch[::-1] if up else ch): put(music, uke(m, .55 if not up else .75), q + i * .011, .17 * g, -.25 + .12 * i, .12)
    if on(t):
        if beat % 2 == 0: put(music, bass(ROOT[bar] + (7 if beat % 4 == 2 else 0)), t, .34)
        if lift and beat % 2 == 0: put(music, kick(), t, .5)
        if lift and beat % 2 == 1: put(music, clap(), t, .16, .1, .25)
    for h in range(2):
        if on(t + h * B / 2): put(music, shaker(), t + h * B / 2, .10 if h else .055, .35)
for rep in range(3):
    for b, m in MEL:
        t = (b + rep * 16) * B
        if on(t) and t < 19.0: put(music, glock(m), t, .075 if rep else .085, .2, .3)

# ---- kitchen sounds
def tap_shell():
    t = tt(.09); return (np.sin(2 * np.pi * 1850 * t) * np.exp(-t * 95) + .8 * np.sin(2 * np.pi * 3100 * t) * np.exp(-t * 130) + .5 * filt(noise(.09), 2500) * np.exp(-t * 160))
def ping(f, d=.5): t = tt(d); return sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * q) for k, a, q in ((1, 1, 9), (2.71, .5, 15), (5.1, .25, 26)))
def crackle():
    x = np.zeros(int(.22 * SR))
    for _ in range(26): i = rs.randint(0, len(x) - 400); x[i:i + 400] += filt(noise(400 / SR), 1800, 7500) * np.exp(-np.arange(400) / 45) * rs.uniform(.3, 1)
    return x
def plop(f=260, d=.2): t = tt(d); return np.sin(2 * np.pi * np.cumsum(f + 520 * (t / d) ** 1.4) / SR) * np.exp(-t * 15) * env(d)
def whoosh(d, f0, f1):
    n = noise(d); t = tt(d); X = np.zeros_like(n); K = 14
    for k in range(K):
        a, b = int(len(n) * k / K), int(len(n) * (k + 1) / K); f = f0 * (f1 / f0) ** (k / (K - 1)); X += filt(n, f * .7, f * 1.45) * np.interp(np.arange(len(n)), [a - (b - a), (a + b) / 2, b + (b - a)], [0, 1, 0])
    return X * np.sin(np.pi * t / d) ** 1.2
def slide(d, f0, f1, vib=0): t = tt(d); f = f0 * (f1 / f0) ** (t / d) * (1 + vib * np.sin(2 * np.pi * 7 * t)); p = 2 * np.pi * np.cumsum(f) / SR; return (np.sin(p) + .12 * np.sin(3 * p)) * env(d, .03, .06)


t0 = S['hello']                                      # hello: two happy whistles with the wave
put(fx, slide(.16, 900, 1500), t0 + .50, .10, 0, .4); put(fx, slide(.24, 1500, 1150), t0 + .70, .10, 0, .4)
t0 = S['crack']
for u, g in ((1.22, .75), (1.51, 1.)): put(fx, tap_shell(), t0 + u, .55 * g, .15, .15); put(fx, ping(1320, .4), t0 + u, .07 * g, .15, .2)
put(fx, crackle(), t0 + 2.12, .55, .1, .1); put(fx, plop(230, .24), t0 + 2.42, .5, .1, .15)
put(fx, ping(2093, .7), t0 + 3.02, .06, 0, .5)
t0 = S['whisk']
for k in range(12):                                   # 3.1 turns a second
    u = k / 6.2
    if u < 2.0: x = filt(noise(.13), 1700, 6500) * np.sin(np.pi * tt(.13) / .13) ** 2; put(fx, x, t0 + u, .16 if k % 2 else .22, .25 * (-1) ** k, .05); put(fx, ping(1650 + 160 * (k % 3), .16), t0 + u + .05, .035, .15)
t0 = S['pour']
x = np.zeros(int(1.2 * SR))
for k in range(30): b = plop(rs.uniform(220, 420), .09); i = int(rs.uniform(0, 1.08) * SR); x[i:i + len(b)] += b * rs.uniform(.2, .6)
put(fx, x, t0 + .58, .16, -.1, .1)


def sizzle(d, a, f=6500):                            # hiss plus fat popping
    n = filt(noise(d), 2600, 11000) * (.75 + .25 * filt(noise(d), hi=9) * 25).clip(.2, 1.6); t = tt(d); x = n * .16
    for _ in range(int(d * 34)): i = rs.randint(0, max(1, len(x) - 300)); x[i:i + 300] += filt(noise(300 / SR), 2500, 9000) * np.exp(-np.arange(300) / 28) * rs.uniform(.1, .9)
    return x * a(t)


put(fx, sizzle(S['flip'] + 1.3 - 9.45, lambda t: np.interp(t, [0, .25, 1.3, 2.4, 3.6, 3.95], [0, 1, .75, .5, .45, 0])), 9.45, .80, -.12, .05)
for _ in range(16): put(fx, filt(noise(.03), 3500, 9000) * np.exp(-tt(.03) * 190), t0 + rs.uniform(2.35, 3.0), .16, rs.uniform(-.3, .3))
t0 = S['flip']
put(fx, whoosh(.22, 500, 900), t0 + .38, .22); put(fx, whoosh(.30, 700, 350), t0 + .92, .20)
put(fx, whoosh(.55, 380, 2600), t0 + 1.18, .62, -.05, .2)
put(fx, slide(.80, 420, 1500), t0 + 1.32, .085, 0, .35); put(fx, slide(.78, 1500, 330, .012), t0 + 2.14, .085, 0, .35)
for k in range(5): put(fx, whoosh(.15, 700, 1500), t0 + 1.42 + k * .30, .13, .3 * (-1) ** k)
x = tt(.25); put(fx, np.sin(2 * np.pi * (70 * x + 5 * (1 - np.exp(-x * 40)))) * np.exp(-x * 16), t0 + 2.95, .75); put(fx, filt(noise(.12), 500, 2600) * np.exp(-tt(.12) * 45), t0 + 2.95, .55)
put(fx, sizzle(1.75, lambda t: np.interp(t, [0, .04, .5, 1.3, 1.75], [0, 1.25, .8, .5, 0])), t0 + 2.96, .70, -.1, .05)
for i, m in enumerate((72, 76, 79, 84, 88)): put(fx, glock(m), t0 + 3.24 + i * .07, .17, -.3 + .15 * i, .5)
for k in range(46): put(fx, clap(), t0 + 3.3 + rs.uniform(0, 1.25) , rs.uniform(.02, .06), rs.uniform(-.9, .9), .4)
t0 = S['tada']
put(fx, whoosh(.40, 500, 1900), t0 + .02, .35, 0, .1)
for m in (60, 67, 72, 76): put(fx, brass(m, .16), t0 + .22, .060, 0, .3); put(fx, brass(m, 1.05), t0 + .42, .070, 0, .4)
put(fx, kick(), t0 + .42, .6); c = filt(noise(1.6), 4200) * np.exp(-tt(1.6) * 3.2); put(fx, c, t0 + .42, .15, .1, .2)
for k in range(9): put(fx, glock(84 + [0, 4, 7, 12, 16, 19, 12, 24, 19][k], .8), t0 + .55 + k * .055, .055, rs.uniform(-.6, .6), .5)
put(fx, glock(96, 1.), t0 + 1.66, .17, .1, .6); put(fx, glock(100, 1.), t0 + 1.74, .13, .15, .6)   # the wink
for k in range(60): put(fx, clap(), t0 + .6 + rs.beta(1.3, 2.2) * 2.6, rs.uniform(.015, .05), rs.uniform(-.9, .9), .4)
for i, m in enumerate((48, 60, 64, 67, 72, 76)): put(music, pluck(m, 2.0, .6), 19.5 + i * .016, .22, -.3 + .12 * i, .3)
put(music, bass(36, .9), 19.5, .4); put(music, kick(), 19.5, .5); put(music, glock(84, 1.5), 19.5, .13, .1, .5)


def main(path):
    t = tt(.9); ir = np.stack([rs.normal(size=len(t)) * np.exp(-t * 6.5) for _ in range(2)], 1); ir = np.stack([filt(ir[:, k], 350, 6500) for k in range(2)], 1); ir /= np.sqrt((ir ** 2).sum(0))
    rev = np.stack([fftconvolve(wet[:, k], ir[:, k])[:N] for k in range(2)], 1)
    lvl = np.abs(fx).max(1); k = int(.12 * SR); lvl = np.convolve(lvl, np.ones(k) / k, 'same'); duck = 1 - .35 * np.clip(lvl * 5, 0, 1)
    x = music * .78 * duck[:, None] + fx * 1.25 + rev * .55
    x = np.stack([filt(x[:, k], 35) for k in range(2)], 1); x = np.tanh(x * 1.5 / np.percentile(np.abs(x), 99.7) * .62) / np.tanh(1.2)
    n = x[:int(TOTAL * SR)]; f = int(.25 * SR); n[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.5
    n = n * .89 / np.abs(n).max(); wavfile.write(path, SR, (n * 32767).astype(np.int16)); print('rms dB', 20 * np.log10(np.sqrt((n ** 2).mean())), 'secs', len(n) / SR)


if __name__ == '__main__': main(sys.argv[1])
