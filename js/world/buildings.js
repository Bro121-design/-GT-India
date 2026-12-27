// Building shells and near detail. Styles: 0 large flats, 1-3 plaster/brick houses, 4 market block with verandah,
// 5 mall, 6 tower, 7 shed, 8 village house, 9 institution (exposed concrete).
import { ears, orient, inset, area, hash } from './geom.js';

const SH = [3.5, 3.1, 3.2, 3.2, 3.4, 3.6, 3.05, 4.6, 2.9, 3.5], storeys = (st, H) => { const par = st === 5 || st === 7 ? .25 : H > 4.5 ? .75 : .3, n = Math.max(1, Math.floor((H - par) / SH[st] + .45)); return [n, (H - par) / n]; };
const TANK = [[26, 26, 28], [26, 26, 28], [196, 196, 190], [40, 72, 120]], GATE = [[62, 44, 34], [38, 40, 44], [92, 92, 88], [70, 24, 20], [30, 48, 42]];
const PLASTER = [[226, 214, 190], [214, 200, 176], [232, 226, 214], [206, 178, 146], [196, 190, 178], [222, 196, 160], [168, 92, 66], [214, 214, 206]], CONC = [168, 162, 150], WHITE = [222, 218, 208];

export function building(X, i) {
  X.i = i;
  const { t, D, ox, oz, L } = X, M = X.M.bld, b = t.bld, k0 = b.off[i], R0 = []; for (let k = k0; k < b.off[i + 1]; k++) R0.push(b.pts[2 * k] / 100 + t.cx, b.pts[2 * k + 1] / 100 + t.cz);
  const R = orient(R0), n = R.length / 2; if (n < 3) return; const A = area(R); if (A < 8 || (L === 2 && A < 46)) return;
  let st = b.style[i]; if (st === 5 && !(R[0] > 3300 && R[1] < 1600)) st = 4;      // glass only in the IT park; the centre is concrete frames
  const sd = b.seed[i] / 255, H = b.h[i] / 10; let y0 = 1e9, yr = 0; for (let k = 0; k < n; k++) { const y = D.y(R[2 * k], R[2 * k + 1]); if (y < y0) y0 = y; } yr = y0; y0 -= .7;   // facade heights start at the lowest corner: v < 0 means roof in the shader
  const V = (x, y, z, nx, ny, nz, u, len) => M.v(x - ox, y, z - oz, nx, ny, nz, u, y - yr, st, sd, len, H);
  const wall = (ax, az, bx, bz, ya, yb, flip) => { const dx = bx - ax, dz = bz - az, l = Math.hypot(dx, dz); if (l < .02) return; let nx = dz / l, nz = -dx / l; if (flip) { nx = -nx; nz = -nz; } const p = V(bx, ya, bz, nx, 0, nz, 0, l), q = V(ax, ya, az, nx, 0, nz, l, l), r = V(ax, yb, az, nx, 0, nz, l, l), s = V(bx, yb, bz, nx, 0, nz, 0, l); if (flip) M.q(q, p, s, r); else M.q(p, q, r, s); };
  const cap = (P, y, down) => { const id = []; for (let k = 0; k < P.length; k += 2) id.push(V(P[k], y, P[k + 1], 0, down ? -1 : 1, 0, P[k], 0)); ears(P, (a, c, d) => down ? M.t(id[d], id[c], id[a]) : M.t(id[a], id[c], id[d])); };
  const top = yr + H, P = k => [R[2 * k], R[2 * k + 1], R[2 * ((k + 1) % n)], R[2 * ((k + 1) % n) + 1]], len = k => { const e = P(k); return Math.hypot(e[2] - e[0], e[3] - e[1]); };

  if (L === 2) { for (let k = 0; k < n; k++) wall(...P(k), y0, top); cap(R, top); return; }
  // pitched sheet roof on rectangular sheds
  if (st === 7 && n === 4) { const a = len(0) + len(2) > len(1) + len(3) ? 0 : 1, w = Math.min(len(a + 1), 60), rise = Math.min(4, w * .09), e = P((a + 1) % 4), f = P((a + 3) % 4), m1 = [(e[0] + e[2]) / 2, (e[1] + e[3]) / 2], m2 = [(f[0] + f[2]) / 2, (f[1] + f[3]) / 2], eave = top - rise; for (let k = 0; k < 4; k++) wall(...P(k), y0, eave);
    const s1 = P(a), s2 = P((a + 2) % 4), sl = (s, p, q) => { const dx = s[2] - s[0], dz = s[3] - s[1], l = Math.hypot(dx, dz), nn = Math.hypot(rise, w / 2), nx = dz / l * rise / nn, nz = -dx / l * rise / nn, ny = w / 2 / nn; const v1 = V(s[0], eave, s[1], nx, ny, nz, 0, l), v2 = V(s[2], eave, s[3], nx, ny, nz, l, l), v3 = V(p[0], top, p[1], nx, ny, nz, l, l), v4 = V(q[0], top, q[1], nx, ny, nz, 0, l); M.q(v2, v1, v4, v3); };
    sl(s1, m1, m2); sl(s2, m2, m1); for (const [s, m] of [[e, m1], [f, m2]]) { const dx = s[2] - s[0], dz = s[3] - s[1], l = Math.hypot(dx, dz), nx = dz / l, nz = -dx / l; M.t(V(s[2], eave, s[3], nx, 0, nz, 0, l), V(s[0], eave, s[1], nx, 0, nz, l, l), V(m[0], top, m[1], nx, 0, nz, l / 2, l)); } return; }

  // verandah: ground floor steps back behind columns on long free faces
  let rec = null; if (L === 0 && st === 4 && H > 6 && A > 90) { rec = []; let any = 0; const occ = X.occ, blocked = (x, z) => { const u = Math.floor((x - t.cx + 125) / 1.25), v = Math.floor((z - t.cz + 125) / 1.25); return u >= 0 && v >= 0 && u < 200 && v < 200 && occ[v * 200 + u] & 4; }; for (let k = 0; k < n; k++) { const e = P(k), l = len(k), nx = (e[3] - e[1]) / l, nz = -(e[2] - e[0]) / l, mx = (e[0] + e[2]) / 2, mz = (e[1] + e[3]) / 2; const on = l > 7.5 && A / l > 7 && !blocked(mx + nx * 2.4, mz + nz * 2.4); rec.push(on ? 2.5 : 0); any |= on; } if (!any) rec = null; }
  if (rec) {
    const G = inset(R, rec), gh = storeys(4, H)[1] - .02; if (area(G) > A * .3) { for (let k = 0; k < n; k++) { wall(...P(k), yr + gh - .45, top); const a = 2 * k, c = 2 * ((k + 1) % n); wall(G[a], G[a + 1], G[c], G[c + 1], y0, yr + gh); if (rec[k]) wall(R[c], R[c + 1], R[a], R[a + 1], yr + gh - .45, yr + gh); } cap(R, yr + gh, true); verandah(X, R, G, rec, n, yr, gh, P, len); } else { for (let k = 0; k < n; k++) wall(...P(k), y0, top); rec = null; }
  } else for (let k = 0; k < n; k++) wall(...P(k), y0, top);

  // roof with parapet
  const ph = st === 8 ? .45 : st === 5 || st === 6 ? 1.1 : .75; let I = A > 30 ? inset(R, st === 0 || st === 9 ? .24 : .16) : null; if (I && (area(I) < A * .55 || area(I) > A)) I = null;
  if (I) { cap(R, top - ph); for (let k = 0; k < n; k++) { const a = 2 * k, c = 2 * ((k + 1) % n); wall(I[a], I[a + 1], I[c], I[c + 1], top - ph, top, true); const p = V(R[a], top, R[a + 1], 0, 1, 0, 0, 0), q = V(R[c], top, R[c + 1], 0, 1, 0, 0, 0), r = V(I[c], top, I[c + 1], 0, 1, 0, 0, 0), s = V(I[a], top, I[a + 1], 0, 1, 0, 0, 0); M.q(s, r, q, p); } } else cap(R, top);
  if (A < 45) return;
  // stair head (mumty)
  const rs = m => hash(b.seed[i] + i * 7, m), long = longest(n, len), e = P(long), l = len(long), ux = (e[2] - e[0]) / l, uz = (e[3] - e[1]) / l; const spot = (f, g) => { const x = e[0] + ux * l * f + -uz * g, z = e[1] + uz * l * f + ux * g; return inR(R, x, z) && inR(R, x - ux * 1.6, z - uz * 1.6) && inR(R, x + ux * 1.6, z + uz * 1.6) ? [x, z] : null; };
  const rt = top - (I ? ph : 0), big = st === 0 || st === 4 || st === 6 || st === 9; const hx = big ? 2.4 : 1.35, hz = big ? 1.9 : 1.2, hh = 2.5; let sp = null; if (st !== 5 && (big || rs(1) < .85)) { const dep = A / l; sp = spot(.15 + .6 * rs(2), Math.min(dep * .7, dep - hz - .4)); if (sp) { const [x, z] = sp, c = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([p, q]) => [x + ux * hx * p - uz * hz * q, z + uz * hx * p + ux * hz * q]); const Q = c.flat(); if (area(Q) > 0) { const v2 = (ax, ay, az, nx, ny, nz) => M.v(ax - ox, ay, az - oz, nx, ny, nz, 0, H - .4, st, sd, 0, H); for (let k = 0; k < 4; k++) { const p = c[k], q = c[(k + 1) & 3], d = Math.hypot(q[0] - p[0], q[1] - p[1]), nx = (q[1] - p[1]) / d, nz = -(q[0] - p[0]) / d; M.q(v2(q[0], rt, q[1], nx, 0, nz), v2(p[0], rt, p[1], nx, 0, nz), v2(p[0], rt + hh, p[1], nx, 0, nz), v2(q[0], rt + hh, q[1], nx, 0, nz)); } const id = c.map(p => v2(p[0], rt + hh, p[1], 0, 1, 0)); M.q(id[3], id[2], id[1], id[0]); } if (L === 0) X.M.conc.box(x - ox, rt + hh + .06, z - oz, ux, uz, hx + .35, .07, hz + .35, CONC, 0); } }
  if (L > 0 || !X.detail) return; const m = X.M.det, W = PLASTER[(b.seed[i] >> 2) % PLASTER.length], C = X.M.conc;
  // water tanks
  const nt = st === 5 || st === 7 ? 0 : 1 + Math.floor(rs(3) * (big ? 4 : 2.4)); for (let k = 0; k < nt; k++) { const s = spot(.12 + .76 * rs(10 + k), 1 + rs(20 + k) * Math.max(0, A / l - 2.4)); if (!s || (sp && Math.hypot(s[0] - sp[0], s[1] - sp[1]) < hx + 1.2)) continue; const c = TANK[(rs(30 + k) * 4) | 0], r = .5 + .14 * rs(31), y = rt + .45; m.box(s[0] - ox, rt + .22, s[1] - oz, ux, uz, .55, .23, .55, CONC); m.cyl(s[0] - ox, y, y + 1.05, s[1] - oz, r, r, 9, c, false); m.cyl(s[0] - ox, y + 1.05, y + 1.27, s[1] - oz, r, r * .35, 9, c); }
  if (X.detail < 2) return;
  if (st >= 1 && st <= 3) house(X, R, P, len, n, H, yr, top, A, rs, W, m, C, b.seed[i]);
  else if ((st === 0 || st === 9) && A > 260) fins(X, P, len, n, H, yr, top, C, st, rec);
}
const longest = (n, len) => { let a = 0; for (let k = 1; k < n; k++) if (len(k) > len(a)) a = k; return a; };
const inR = (R, x, z) => { let c = false; for (let i = 0, n = R.length, j = n - 2; i < n; j = i, i += 2) if ((R[i + 1] > z) !== (R[j + 1] > z) && x < (R[j] - R[i]) * (z - R[i + 1]) / (R[j + 1] - R[i + 1]) + R[i]) c = !c; return c; };

function verandah(X, R, G, rec, n, yr, gh, P, len) {                  // square concrete columns at 3.6 m, plinth step
  const C = X.M.conc, { ox, oz } = X; for (let k = 0; k < n; k++) { if (!rec[k]) continue; const e = P(k), l = len(k), ux = (e[2] - e[0]) / l, uz = (e[3] - e[1]) / l, bays = Math.max(2, Math.round(l / 3.8)); for (let q = 0; q <= bays; q++) { const s = .26 + (l - .52) * q / bays, x = e[0] + ux * s - uz * .24, z = e[1] + uz * s + ux * .24; C.box(x - ox, yr + gh / 2 - .45, z - oz, ux, uz, .22, gh / 2 + .02, .22, CONC, 3); }
    const mx = (e[0] + e[2]) / 2 - uz * 1.25, mz = (e[1] + e[3]) / 2 + ux * 1.25; C.box(mx - ox, yr - .13, mz - oz, ux, uz, l / 2, .25, 1.32, CONC); }
}
function fins(X, P, len, n, H, yr, top, C, st) {                      // brise-soleil: slab edges and vertical blades
  const { ox, oz } = X, [fl, fh] = storeys(st, H); for (let k = 0; k < n; k++) { const l = len(k); if (l < 14) continue; const e = P(k), ux = (e[2] - e[0]) / l, uz = (e[3] - e[1]) / l, nx = uz, nz = -ux, d = st === 9 ? .55 : .4; const mx = (e[0] + e[2]) / 2 + nx * d / 2, mz = (e[1] + e[3]) / 2 + nz * d / 2; for (let f = 1; f < fl; f++) C.box(mx - ox, yr + f * fh, mz - oz, ux, uz, l / 2, .09, d / 2, CONC, 0);
    const nb = Math.min(40, Math.round(l / 3.4)); for (let q = 0; q <= nb; q++) { const s = .1 + (l - .2) * q / nb; C.box(e[0] + ux * s + nx * d / 2 - ox, yr + (fl + 1) * fh / 2, e[1] + uz * s + nz * d / 2 - oz, ux, uz, .075, (fl - 1) * fh / 2, d / 2, CONC, 1); } }
}
function house(X, R, P, len, n, H, yr, top, A, rs, W, m, C, seed) {
  const { ox, oz, t, B } = X; let cx = 0, cz = 0; for (let k = 0; k < n; k++) { cx += R[2 * k] / n; cz += R[2 * k + 1] / n; } const q = B.near(cx, cz, 52, 8); if (!q) return; const s = (cx - q.ax) * q.dx + (cz - q.az) * q.dz, tx = q.ax + q.dx * s - cx, tz = q.az + q.dz * s - cz, tl = Math.hypot(tx, tz) || 1, half = q.r.half, rank = q.r.rank;
  let f = -1, bs = 0; for (let k = 0; k < n; k++) { const e = P(k), c = ((e[3] - e[1]) * tx - (e[2] - e[0]) * tz) / tl; if (c > bs) { bs = c; f = k; } } if (f < 0) return; const e = P(f), l = len(f); if (l < 3.5 || bs < l * .8) return;
  const ux = (e[2] - e[0]) / l, uz = (e[3] - e[1]) / l, nx = uz, nz = -ux, mx = (e[0] + e[2]) / 2, mz = (e[1] + e[3]) / 2, [fl, fh] = storeys(X.t.bld.style[X.i], H); const gap = B.near(mx + nx * .1, mz + nz * .1, 52, 8), free = gap ? gap.dist - gap.r.half : 0; if (free < .9) return;
  // continuous sunshade slabs over the windows, and a balcony with a solid parapet
  const sd = Math.min(.55, free * .3); for (let k = 0; k < fl; k++) { const y = yr + (k + .5) * fh + .92; if (y > top - 1) break; C.box(mx + nx * sd / 2 - ox, y, mz + nz * sd / 2 - oz, ux, uz, l / 2 - .05, .05, sd / 2, WHITE, 0); }
  if (fl > 1 && free > 2.4 && rs(40) < .75) for (let k = 1; k < fl; k++) { const w = l * (.4 + .3 * rs(41)) / 2, o = (l / 2 - w) * (rs(42) < .5 ? -1 : 1), y = yr + k * fh, bx = mx + ux * o, bz = mz + uz * o, d = 1.15; C.box(bx + nx * d / 2 - ox, y - .06, bz + nz * d / 2 - oz, ux, uz, w, .08, d / 2, WHITE, 0); m.box(bx + nx * (d - .06) - ox, y + .46, bz + nz * (d - .06) - oz, ux, uz, w, .46, .06, W, 1); for (const g of [-1, 1]) m.box(bx + ux * g * (w - .05) + nx * d / 2 - ox, y + .46, bz + uz * g * (w - .05) + nz * d / 2 - oz, ux, uz, .05, .46, d / 2 - .08, W, 1); }
  // front compound wall with gate piers and a sheet gate
  if (free < 2.6 || free > 26 || rank > 7) return; const dw = Math.min(free - 1.1, rank <= 3 ? 9 : 5.5), wx = mx + nx * dw, wz = mz + nz * dw; const occ = (x, z) => { const u = Math.floor((x - t.cx + 125) / 1.25), v = Math.floor((z - t.cz + 125) / 1.25); return u >= 0 && v >= 0 && u < 200 && v < 200 && X.occ[v * 200 + u] & 7; }; for (const g of [-.5, -.25, 0, .25, .5]) if (occ(wx + ux * l * g, wz + uz * l * g)) return; const chk = B.near(wx, wz, 14, 8); if (chk && chk.dist < chk.r.half + .5) return;
  const h = 1.15 + .5 * rs(50), yw = X.D.y(wx, wz), gw = Math.min(1.7, l * .22), gs = rs(51) < .5 ? -1 : 1, gc = gs * (l / 2 - gw - .7), seg = (a, b) => { if (b - a < .3) return; const c = (a + b) / 2; m.box(wx + ux * c - ox, yw + h / 2 - .2, wz + uz * c - oz, ux, uz, (b - a) / 2, h / 2 + .2, .1, W); m.box(wx + ux * c - ox, yw + h + .04, wz + uz * c - oz, ux, uz, (b - a) / 2 + .04, .04, .15, WHITE, 0); };
  seg(-l / 2 + .06, gc - gw - .2); seg(gc + gw + .2, l / 2 - .06); for (const g of [-1, 1]) m.box(wx + ux * (gc + g * (gw + .2)) - ox, yw + h / 2 + .05, wz + uz * (gc + g * (gw + .2)) - oz, ux, uz, .2, h / 2 + .3, .2, W); const gcol = GATE[seed % 5]; for (const g of [-1, 1]) m.box(wx + ux * (gc + g * gw / 2) - ox, yw + h / 2 + .1, wz + uz * (gc + g * gw / 2) - oz, ux, uz, gw / 2 - .03, h / 2, .03, gcol, 0);
  for (const g of [-1, 1]) m.box(wx + ux * g * (l / 2 - .1) - nx * dw / 2 - ox, yw + h / 2 - .25, wz + uz * g * (l / 2 - .1) - nz * dw / 2 - oz, nx, nz, dw / 2, h / 2 + .2, .08, W);
  if (free > 4.5 && l > 6) { const g = -gs * l * .22; m.box(mx + nx * dw * .4 + ux * g - ox, yw - .02, mz + nz * dw * .4 + uz * g - oz, ux, uz, l * .2, .2, dw * .3, [96, 116, 58]); }
}
