# Poly Haven (CC0) scans -> site/assets/tex/<layer>_{c,n,m}{,_1k}.webp + index.json
# usage: python build_textures.py <dir with <asset>_{diff,nor_gl,rough,ao,disp}.jpg> <layers.json> [comparison.png] [grain.json]
# both json files come from export_layers.cjs: every layer at 512, and asphalt alone at 1024 (its stone grain is finer than the scan's 4 mm per pixel)
# Colour, roughness and height are matched to the mean of the layer that each scan replaces, so the city keeps its light balance.
import sys, os, json, base64, numpy as np
from PIL import Image
SRC, REF = sys.argv[1], json.load(open(sys.argv[2])); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../site/assets/tex/'); PREV = sys.argv[3] if len(sys.argv) > 3 else None; GRAIN = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else None
# layer: asset, metres per tile, how far the scan's own hue and brightness are pulled to the old mean, normal strength
SETS = {'asphalt': ('asphalt_04', 2.56, 1.0, 1.2), 'paving': ('patterned_brick_floor', 1.8, .8, 2.0), 'grass': ('leafy_grass', 2.0, .9, 1.0), 'soil': ('forest_ground_04', 3.2, .7, 1.0),
        'bark': ('japanese_camphor_bark', 1.8, .9, 1.0), 'plaster': ('painted_plaster_wall', 2.8, 1.0, 1.0), 'concrete': ('concrete_layers_02', 2.4, .8, 1.3), 'brick': ('red_brick', 1.4, .6, 1.4)}
lin = lambda x: np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4); srgb = lambda x: np.where(x <= .0031308, x * 12.92, 1.055 * np.clip(x, 0, 1) ** (1 / 2.4) - .055)
rd = lambda a, m, mode: np.asarray(Image.open(f'{SRC}/{a}_{m}.jpg').convert(mode), np.float64) / 255
def ref(k): n = REF['sz']; g = lambda c: np.frombuffer(base64.b64decode(REF['out'][k][c]), np.uint8).reshape(n, n, 4).astype(np.float64) / 255; return g('a'), g('b')
def fit(x, m, s, lo=.15, hi=1.6): return np.clip((x - x.mean()) * np.clip(s / max(x.std(), 1e-4), lo, hi) + m, 0, 1)
idx, rows = {}, []
for k, (a, scale, pull, ns) in SETS.items():
    A, B = ref(k); c = lin(rd(a, 'diff', 'RGB')); t = lin(A[..., :3]).reshape(-1, 3).mean(0); m = c.reshape(-1, 3).mean(0); c = c * (t / m) ** pull
    n = rd(a, 'nor_gl', 'RGB') * 2 - 1; n[..., :2] *= ns; n /= np.linalg.norm(n, axis=-1, keepdims=True); r = fit(rd(a, 'rough', 'L'), B[..., 2].mean(), max(B[..., 2].std(), .05)); h = fit(rd(a, 'disp', 'L'), A[..., 3].mean(), A[..., 3].std()); o = rd(a, 'ao', 'L')
    if k == 'asphalt' and GRAIN:
        N = GRAIN['sz']; g = lambda q: np.frombuffer(base64.b64decode(GRAIN['out'][k][q]), np.uint8).reshape(N, N, 4)[::-1].astype(np.float64) / 255; ga, gb = g('a'), g('b'); L = lin(ga[..., :3]).mean(-1); c = c * ((L / L.mean()) ** .6)[..., None]
        n[..., :2] += (gb[..., :2] * 2 - 1) * .85; n /= np.linalg.norm(n, axis=-1, keepdims=True); r = np.clip(r + (gb[..., 2] - gb[..., 2].mean()) * .7, 0, 1); h = np.clip(h * .4 + ga[..., 3] * .6, 0, 1); o = o * (.4 + .6 * gb[..., 3])
    im = {'c': srgb(c), 'n': n * .5 + .5, 'm': np.stack([o, r, h], -1)}
    for q, u in im.items():
        I = Image.fromarray(np.uint8(np.clip(u, 0, 1) * 255 + .5))
        for px, suf in ((1024, '_1k'), (512, '')): I.resize((px, px), Image.LANCZOS).save(f'{OUT}{k}_{q}{suf}.webp', quality={'c': 84, 'n': 88, 'm': 80}[q], method=6)
    idx[k] = {'map': f'{k}_c', 'normalMap': f'{k}_n', 'ormMap': f'{k}_m', 'scale': scale, 'source': f'polyhaven.com/a/{a}'}; print(k, a, 'old', np.round(t, 3), 'scan', np.round(m, 3), 'rough', round(B[..., 2].mean(), 2), 'nxy std old/new', np.round(B[..., :2].std() * 2, 3), np.round(n[..., :2].std(), 3))
    if PREV: rows.append((k, a, Image.fromarray(np.uint8(A[::-1, :, :3] * 255)), Image.open(f'{OUT}{k}_c_1k.webp'), Image.fromarray(np.uint8(np.dstack([B[::-1, :, :2], np.ones(B.shape[:2])]) * 255)), Image.open(f'{OUT}{k}_n_1k.webp')))
json.dump(idx, open(OUT + 'index.json', 'w'), indent=1)
if PREV:
    from PIL import ImageDraw
    S = Image.new('RGB', (4 * 300, len(rows) * 164)); D = ImageDraw.Draw(S)
    for i, (k, a, *ims) in enumerate(rows):
        for j, m in enumerate(ims): S.paste(m.convert('RGB').resize((298, 298)).crop((0, 0, 298, 150)), (j * 300, i * 164))
        D.text((3, i * 164 + 151), f'{k}: old | {a} | old normal | new normal', fill='white')
    S.save(PREV)
