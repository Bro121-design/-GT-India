# Builds site/css/fonts/*.woff2 (OFL fonts from npm @fontsource, Indic ones subset to the sign vocabulary) and site/css/concrete.webp
# usage: python build_ui_assets.py <dir with node_modules/@fontsource*>
import sys, os, shutil, subprocess, numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d
F = sys.argv[1] + '/node_modules/'; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../site/css/')
HI = 'सेक्टर मध्य जन दक्षिण उत्तर पूर्व हिमालय पश्चिम विद्या मार्ग उद्योग उद्यान शांति सरोवर सुखना चंडी विज्ञान पथ चौक चंडीगढ़ ट्रिब्यून'
PA = 'ਸੈਕਟਰ ਮੱਧ ਜਨ ਦੱਖਣ ਉੱਤਰ ਪੂਰਬ ਹਿਮਾਲਿਆ ਪੱਛਮ ਵਿੱਦਿਆ ਮਾਰਗ ਉਦਯੋਗ ਉਦਿਆਨ ਸ਼ਾਂਤੀ ਸਰੋਵਰ ਸੁਖਨਾ ਚੰਡੀ ਵਿਗਿਆਨ ਪਥ ਚੌਕ ਚੰਡੀਗੜ੍ਹ ਟ੍ਰਿਬਿਊਨ'
for src, dst, text in [('@fontsource-variable/anek-devanagari/files/anek-devanagari-devanagari-wght-normal.woff2', 'anek-devanagari.woff2', HI), ('@fontsource-variable/anek-gurmukhi/files/anek-gurmukhi-gurmukhi-wght-normal.woff2', 'anek-gurmukhi.woff2', PA)]:
    subprocess.run([sys.executable, '-m', 'fontTools.subset', F + src, '--text=' + text, '--flavor=woff2', '--output-file=' + OUT + 'fonts/' + dst], check=True)
shutil.copy(F + '@fontsource-variable/anek-latin/files/anek-latin-latin-wdth-normal.woff2', OUT + 'fonts/anek-latin.woff2')
shutil.copy(F + '@fontsource/stardos-stencil/files/stardos-stencil-latin-700-normal.woff2', OUT + 'fonts/stardos-stencil.woff2')
shutil.copy(F + '@fontsource/stardos-stencil/LICENSE', OUT + 'fonts/OFL-stardos-stencil.txt'); shutil.copy(F + '@fontsource-variable/anek-latin/LICENSE', OUT + 'fonts/OFL-anek.txt')
# board-marked concrete, tileable, 768 px: planks of uneven Modulor widths, faint grain, pores
N = 768; r = np.random.default_rng(17); g = np.full((N, N), .0)
edges = [0]
for w in [70, 43, 86, 70, 53, 86, 43, 70, 86, 70, 53]:
    edges.append(edges[-1] + w)
edges = [int(round(e * N / edges[-1])) for e in edges]
for a, b in zip(edges, edges[1:]):
    w = b - a; grain = gaussian_filter(r.normal(size=(N, w)), (46, 1.1), mode='wrap'); grain /= grain.std(); g[:, a:b] += r.normal() * .016 + grain * .011
    j = r.integers(0, N); g[j:j + 2, a:b] -= .035                                     # end joint of a board
    g[:, a] -= .055; g[:, (a + 1) % N] += .022                                       # fin left between boards
blot = gaussian_filter(r.normal(size=(N, N)), 60, mode='wrap'); g += blot / blot.std() * .017
fine = gaussian_filter(r.normal(size=(N, N)), .8, mode='wrap'); g += fine / fine.std() * .011
for _ in range(260):                                                                  # bug holes
    x, y, s = r.integers(0, N), r.integers(0, N), r.choice([1, 1, 1, 2, 2, 3]); yy, xx = np.ogrid[-4:5, -4:5]; m = np.clip(s - np.hypot(xx, yy) + .5, 0, 1)
    ys, xs = (y + np.arange(-4, 5)) % N, (x + np.arange(-4, 5)) % N; g[np.ix_(ys, xs)] -= m * r.uniform(.05, .13)
base = np.array([180, 177, 167]) / 255; img = np.clip(base[None, None] * (1 + g[..., None] * 1.15), 0, 1)
Image.fromarray((img * 255).astype('uint8')).save(OUT + 'concrete.webp', quality=62, method=6)
for d, _, fs in os.walk(OUT):
    for f in fs: print(os.path.join(d, f).split('css/')[-1], os.path.getsize(os.path.join(d, f)))
