"""All-round view of the character. python poster.py font.ttf out.png"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
D = os.environ['CH_OUT'] + '/turn/'; W, H = 2880, 1620
yy, xx = np.mgrid[0:H, 0:W]; fl = 1290
top, bot = np.array([44, 132, 98]), np.array([18, 78, 58]); k = (yy / fl).clip(0, 1)[..., None]
g = top * (1 - k) + bot * k + 46 * np.exp(-(((xx - W / 2) / 1150) ** 2 + ((yy - 640) / 560) ** 2))[..., None]
f = np.array([232, 146, 190]) * (1 - ((yy - fl) / (H - fl)).clip(0, 1) * .16)[..., None]; m = 1 / (1 + np.exp(-((yy - fl) / 1.5).clip(-30, 30)))[..., None]
im = Image.fromarray(np.clip(g * (1 - m) + f * m, 0, 255).astype(np.uint8)).convert('RGBA')
def cut(n):
    a = np.array(Image.open(D + n + '.png')); al = a[..., 3]; ys, xs = np.where(al > 200)
    h, w = al.shape; x = np.minimum(np.arange(w), np.arange(w)[::-1]); y = np.arange(h)[::-1]; e = lambda q, r: (np.clip((q - 4) / r, 0, 1) ** 2 * (3 - 2 * np.clip((q - 4) / r, 0, 1)))
    solid = np.array(Image.fromarray(((al > 215) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) / 255; win = e(x, 190)[None] * e(y, 70)[:, None]; a = a.copy(); a[..., 3] = al * np.maximum(solid, win); return Image.fromarray(a), (xs.min(), ys.min(), xs.max(), ys.max())
hgt = 1090; base = 1470
for n, x in (('right', 330), ('quarter', 860), ('wave', 1440), ('back', 2020), ('left', 2550)):
    a, b = cut(n); s = hgt / 1285 * (1.0 if n != 'wave' else 1.0) * (1285 / (b[3] - b[1]) if n != 'wave' else 1)
    if n == 'wave': s = SW
    if n == 'right': SW = s
    q = a.resize((round(a.width * s), round(a.height * s)), Image.LANCZOS); cx = (b[0] + b[2]) / 2 * s if n != 'wave' else a.width / 2 * s; X = round(x - cx); Y = round(base - b[3] * s)
    sh = Image.new('L', (W, H), 0); ImageDraw.Draw(sh).ellipse((x - 215, base - 48, x + 215, base + 26), fill=120); sh = sh.filter(ImageFilter.GaussianBlur(20)); im.paste(Image.new('RGBA', (W, H), (92, 22, 58, 255)), (0, 0), sh)
    im.alpha_composite(q, (max(0, X), max(0, Y)), (max(0, -X), max(0, -Y)))
im.convert('RGB').save(sys.argv[2]); im.convert('RGB').resize((1440, 810)).save(os.environ['CH_OUT'] + '/_poster_s.png')
