// Turns baked tiles into render-ready typed arrays. Pure code: runs in worker.js, or on the main thread as a fallback.
import { City, decodeTile, gunzip } from '../data.js';
import { Mesh, Drape, cutToGrid, ears, hash } from './geom.js';
import { building } from './buildings.js';

export const T = 250;
// splat per land class: grass, soil, paved, farmland (what gfx.makeGround blends)
const SPLAT = [[80, 120, 55, 0], [250, 5, 0, 0], [25, 230, 0, 0], [0, 25, 230, 0], [0, 0, 0, 255], [120, 135, 0, 0], [0, 255, 0, 0], [130, 125, 0, 0], [225, 30, 0, 0], [255, 0, 0, 0], [0, 10, 245, 0]];
const GRASS = [70, 255, 10, 0, 190, 110, 0, 150, 225, 255, 0];

export class Builder {
  constructor(d) {
    const c = this.C = Object.create(City.prototype); c.tm = d.tm; c.H = d.H; c.bounds = d.bounds; c.hx = d.hx; c.hz = d.hz; c.hItem = d.hItem; c.hOff = d.hOff; c.edits = d.edits; c.tileSize = T; let o = 0;
    c.roads = new Array(d.rN.length); this.cum = new Array(d.rN.length);
    for (let i = 0; i < d.rN.length; i++) c.roads[i] = { id: i, rank: d.rCls[i], half: d.rHalf[i], oneway: d.rOw[i], pts: d.rPts.subarray(o, o += d.rN[i] * 2) };
    this.lakes = d.lakes; this.q = {};
  }
  setEdits(e) { this.C.edits = e; }
  async tile(k) { if (!k.bytes || !k.bytes.length) return null; const t = decodeTile(await gunzip(k.bytes)); t.tx = k.tx; t.tz = k.tz; t.cx = k.tx * T + T / 2; t.cz = k.tz * T + T / 2; t.extra = []; for (const e of this.C.edits) this.C._edit(t, e); return t; }

  /** nearest road segment with lateral offset (+ right) and distance along; result object is reused */
  near(x, z, max = 30, maxRank = 9) {
    const C = this.C, n = Math.max(0, Math.ceil((max - 12) / 40)), cx = C._c(x, 0), cz = C._c(z, 1), q = this.q; let best = max * max, br = -1, bk = 0;
    for (let j = Math.max(0, cz - n); j <= Math.min(C.hz - 1, cz + n); j++) for (let i = Math.max(0, cx - n); i <= Math.min(C.hx - 1, cx + n); i++) { const c = j * C.hx + i; for (let w = C.hOff[c]; w < C.hOff[c + 1]; w++) {
      const ri = C.hItem[2 * w], r = C.roads[ri]; if (r.rank > maxRank) continue; const k = C.hItem[2 * w + 1], p = r.pts, ax = p[k], az = p[k + 1], dx = p[k + 2] - ax, dz = p[k + 3] - az, t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz + 1e-9))), ex = ax + dx * t - x, ez = az + dz * t - z, d = ex * ex + ez * ez; if (d < best) { best = d; br = ri; bk = k; }
    } }
    if (br < 0) return null; const r = C.roads[br], p = r.pts; let c = this.cum[br]; if (!c) { c = this.cum[br] = new Float32Array(p.length / 2); for (let i = 1; i < c.length; i++) c[i] = c[i - 1] + Math.hypot(p[2 * i] - p[2 * i - 2], p[2 * i + 1] - p[2 * i - 1]); }
    const dx = p[bk + 2] - p[bk], dz = p[bk + 3] - p[bk + 1], l = Math.hypot(dx, dz) || 1; q.id = br; q.k = bk; q.r = r; q.dist = Math.sqrt(best); q.ax = p[bk]; q.az = p[bk + 1]; q.dx = dx / l; q.dz = dz / l; q.s = c[bk / 2]; return q;
  }

  async job(j) {
    const L = j.level, o = L === 0 ? 0 : L; const out = { id: j.id, level: L, meshes: {}, trees: null, props: null }, n = j.n, S = n * T, x0 = j.tx * T, z0 = j.tz * T, ox = x0 + S / 2, oz = z0 + S / 2;
    const D = new Drape(this.C, x0, z0, S, [15.625, 31.25, 62.5][L]), M = { ground: new Mesh({}, 4096), asphalt: new Mesh(L ? {} : { aRoad: 4 }, 8192), bld: new Mesh({ aFacade: 4, aInfo: 2 }, 8192) };
    if (L < 2) M.walk = new Mesh({}, 2048); if (!L) { M.kerb = new Mesh({ aRoad: 4 }, 4096); M.marks = new Mesh({}, 2048); M.yellow = new Mesh({}, 256); M.det = new Mesh({ color: -4 }, 8192); M.conc = new Mesh({ color: -4 }, 4096); M.hedge = new Mesh({ color: -4 }, 1024); }
    const tr = [], pr = [], zb = [], tiles = await Promise.all(j.tiles.map(k => this.tile(k))); const tRange = [], per = L === 2 ? 25 : 100, SW = per * n, splat = out.splat = new Uint8Array(SW * SW * 4); out.splatSize = SW;
    for (let q = 0; q < tiles.length; q++) {
      const t = tiles[q]; const a = tr.length / 7;
      if (t) {
        const X = { B: this, t, D, ox, oz, M, L, detail: j.detail }; if (!L) X.occ = occupancy(t);
        const qx = q % n, qz = q / n | 0, f = 100 / per; for (let j2 = 0; j2 < per; j2++) for (let i2 = 0; i2 < per; i2++) { const w = SPLAT[t.land[(j2 * f + (f >> 1)) * 100 + i2 * f + (f >> 1)]], o2 = ((qz * per + j2) * SW + qx * per + i2) * 4; splat[o2] = w[0]; splat[o2 + 1] = w[1]; splat[o2 + 2] = w[2]; splat[o2 + 3] = w[3]; }
        this.yards(t, splat, SW, qx * per, qz * per, per);
        this.ground(X); this.paved(X, t.asphalt, M.asphalt, L === 2 ? .3 : L ? .03 : 0, !L ? 1 : 0, 0); if (L < 2) { this.paved(X, t.walk, M.walk, .13, 0, L ? 0 : 1); this.paved(X, t.kerb, L ? M.walk : M.kerb, .13, L ? 0 : 2, 1); }
        for (let i = 0; i < t.bld.n.length; i++) if (!t.bld.hidden[i]) building(X, i);
        if (!L) { this.marks(X); this.medians(X); out.grass = grassMask(t, X.occ, splat, SW, per / 100); }
        const T_ = t.trees; for (let i = 0; i < T_.species.length; i++) { if (T_.hidden[i]) continue; const x = T_.pos[2 * i] / 100 + t.cx, z = T_.pos[2 * i + 1] / 100 + t.cz, e = T_.seed[i], s0 = T_.species[i], sp = s0 === 2 || s0 === 3 ? (e % 5 < 3 ? (e & 1 ? 0 : 1) : s0) : s0; tr.push(x, D.y(x, z) - .06, z, .72 + (e & 63) / 63 * .62, (e * 7 & 255) / 255 * 6.2832, sp, e); }
        if (L < 2) { for (let i = 0; i < t.props.type.length; i++) { const x = t.props.pos[2 * i] / 100 + t.cx, z = t.props.pos[2 * i + 1] / 100 + t.cz; pr.push(x, D.y(x, z) - .04, z, t.props.yaw[i] / 10000, t.props.type[i]); } const Z = t.zebra; if (!L) for (let i = 0; i < Z.half.length; i++) zb.push(Z.pos[2 * i] / 100 + t.cx, Z.pos[2 * i + 1] / 100 + t.cz, Z.dir[2 * i] / 32000, Z.dir[2 * i + 1] / 32000, Z.half[i] / 100, Z.flags[i]); }
      }
      tRange.push(a, tr.length / 7 - a); for (const k in M) M[k].mark(q);
    }
    for (const k in M) { const m = M[k].finish(); if (m) out.meshes[k] = m; }
    out.origin = [ox, oz]; out.trees = Float32Array.from(tr); out.treeRanges = tRange; out.props = Float32Array.from(pr); out.zebra = Float32Array.from(zb); return out;
  }

  /** urban land is a patchwork: paving close to buildings, lawns and bare earth between */
  yards(t, S, W, ox, oz, n) {
    const vn = (x, z) => { const i = Math.floor(x), j = Math.floor(z), u = x - i, v = z - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v); return (hash(i, j) * (1 - a) + hash(i + 1, j) * a) * (1 - b) + (hash(i, j + 1) * (1 - a) + hash(i + 1, j + 1) * a) * b; }; const c = T / n, B = t.bld, bb = B.bbox, near = new Uint8Array(n * n), f = v => Math.max(0, Math.min(n - 1, Math.floor((v + 125) / c))); for (let i = 0; i < B.n.length; i++) if (!B.hidden[i]) for (let j = f(bb[4 * i + 1] - 1.6); j <= f(bb[4 * i + 3] + 1.6); j++) for (let k = f(bb[4 * i] - 1.6); k <= f(bb[4 * i + 2] + 1.6); k++) near[j * n + k] = 1;
    const q = 100 / n; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const l = t.land[(j * q | 0) * 100 + (i * q | 0)]; if (l !== 0 && l !== 3) continue; const o = ((oz + j) * W + ox + i) * 4, x = t.tx * n + i, z = t.tz * n + j, s = 8 / q, v = .5 + (vn(x / s * .55, z / s * .55) * .62 + vn(x / s * 1.9 + 40, z / s * 1.9) * .38 - .5) * 1.5; if (near[j * n + i]) { S[o] = 10; S[o + 1] = 60; S[o + 2] = 185; } else if (l === 3) { const cap = t.cx > 1800 && t.cx < 3000 && t.cz < -2500 && t.cz > -3400; if (v < (cap ? .74 : .16)) { S[o] = 200; S[o + 1] = 55; S[o + 2] = 0; } } else if (v < .58) { S[o] = 225; S[o + 1] = 30; S[o + 2] = 0; } else if (v < .80) { S[o] = 70; S[o + 1] = 185; S[o + 2] = 0; } else { S[o] = 15; S[o + 1] = 60; S[o + 2] = 180; } }
  }
  /** ground grid with land weights. Lakes are cut out, seasonal streams (choes) are sunk. Edges get a skirt against LOD cracks. */
  ground(X) {
    const { t, D, ox, oz, L } = X, M = X.M.ground, n = [48, 16, 8][L], s = T / n, c = 100 / n, x0 = t.cx - T / 2, z0 = t.cz - T / 2, W = n + 1, land = t.land; let wet = 0; for (let i = 0; i < 1e4; i += 1) if (land[i] === 6) { wet = 1; break; }
    let lake = null; if (wet) { const Ls = this.lakes.filter(l => l.bb[0] < x0 + T && l.bb[2] > x0 && l.bb[1] < z0 + T && l.bb[3] > z0); lake = new Uint8Array(1e4); if (Ls.length) for (let i = 0; i < 1e4; i++) if (land[i] === 6) { const x = x0 + (i % 100 + .5) * 2.5, z = z0 + ((i / 100 | 0) + .5) * 2.5; if (Ls.some(l => inside(l.ring, x, z))) lake[i] = 1; } }
    const Wt = new Float32Array(W * W * 2), r = Math.max(1, Math.round(c / 2)), no = [0, 0, 0];           // per vertex: lake, choe coverage
    if (wet) for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) {
      const o = (j * W + i) * 2; let k = 0; const u = Math.round(i * c), v = Math.round(j * c); for (let b = Math.max(0, v - r); b < Math.min(100, v + r); b++) for (let a = Math.max(0, u - r); a < Math.min(100, u + r); a++) { const q = b * 100 + a; if (land[q] === 6) Wt[o + (lake[q] ? 0 : 1)]++; k++; } Wt[o] /= k || 1; Wt[o + 1] /= k || 1;
      if (Wt[o + 1] && X.occ) { const a = Math.min(199, u * 2), b = Math.min(199, v * 2); let h = 0; for (let y = Math.max(0, b - 5); y < Math.min(200, b + 5); y++) for (let x = Math.max(0, a - 5); x < Math.min(200, a + 5); x++) h |= X.occ[y * 200 + x]; if (h) Wt[o + 1] = 0; }
    }
    const P = (x, z, w, dy = 0) => { D.nor(x, z, no); return M.v(x - ox, D.y(x, z) - .04 - .03 * L - w * 1.1 + dy, z - oz, no[0], no[1], no[2]); };
    const G = new Int32Array(W * W).fill(-1), at = (i, j) => { const k = j * W + i; return G[k] >= 0 ? G[k] : G[k] = P(x0 + i * s, z0 + j * s, Wt[k * 2 + 1]); }, F = (i, j) => Wt[(j * W + i) * 2];
    const tri = (a, b, d) => {                                       // up-facing corner triples in grid units, cut at the shore line
      const f = [F(...a), F(...b), F(...d)], w = f.map(v => v > .5); if (w[0] && w[1] && w[2]) return; if (!w[0] && !w[1] && !w[2]) { M.t(at(...a), at(...b), at(...d)); return; }
      const V = [a, b, d], O = []; for (let k = 0; k < 3; k++) { const e = (k + 1) % 3; if (!w[k]) O.push(at(...V[k])); if (w[k] !== w[e]) { const h = (.5 - f[k]) / (f[e] - f[k]), A = Wt[(V[k][1] * W + V[k][0]) * 2 + 1], B = Wt[(V[e][1] * W + V[e][0]) * 2 + 1], m = A + (B - A) * h; O.push(P(x0 + (V[k][0] + (V[e][0] - V[k][0]) * h) * s, z0 + (V[k][1] + (V[e][1] - V[k][1]) * h) * s, m)); } }
      for (let k = 1; k + 1 < O.length; k++) M.t(O[0], O[k], O[k + 1]);
    };
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { tri([i, j], [i, j + 1], [i + 1, j]); tri([i + 1, j], [i, j + 1], [i + 1, j + 1]); }
    const sk = (i, j, a, b) => { if (F(i, j) > .5 || F(a, b) > .5) return; const p = at(i, j), q = at(a, b), wp = Wt[(j * W + i) * 2 + 1], wq = Wt[(b * W + a) * 2 + 1], dy = -1.5 - L * 1.5; M.q(p, q, P(x0 + a * s, z0 + b * s, wq, dy), P(x0 + i * s, z0 + j * s, wp, dy)); };
    const st = L ? 1 : 3; for (let i = 0; i < n; i += st) { sk(i, 0, i + st, 0); sk(i + st, n, i, n); sk(0, i + st, 0, i); sk(n, i, n, i + st); }
  }

  /** road layer from a baked triangulation. road: 1 asphalt (only valid lanes), 2 kerb; side: extrude the outline */
  paved(X, m, M, lift, road, side) {
    if (!m.idx.length) return; const { t, D, ox, oz } = X, P = m.pos, I = m.idx, g = D.g, map = new Map(), E = side ? new Map() : null, no = [0, 0, 0], g2 = g, lvl2 = X.L === 2;
    const V = (x, z, k, R) => { const kx = Math.round((x - t.cx) * 100) + 13000, kz = Math.round((z - t.cz) * 100) + 13000, key = (kx * 26001 + kz) * 4096 + k; let v = map.get(key); if (v === undefined) { D.nor(x, z, no); v = R ? M.v(x - ox, D.y(x, z) + lift, z - oz, no[0], no[1], no[2], R[0], R[1], R[2], R[3]) : M.v(x - ox, D.y(x, z) + lift, z - oz, no[0], no[1], no[2]); map.set(key, v); } return v; };
    const slots = new Map(), ids = [];
    const poly = p => {
      const n = p.length; let R = null, slot = 0, q = null;
      if (road) {
        let cx = 0, cz = 0; for (let k = 0; k < n; k += 2) { cx += p[k]; cz += p[k + 1]; } cx /= n / 2; cz /= n / 2; q = this.near(cx, cz, 13, road === 2 ? 3 : 9);
        if (q) { const h = q.r.half; if (road === 1) for (let k = 0; k < n; k += 2) if (Math.abs((p[k + 1] - q.az) * q.dx - (p[k] - q.ax) * q.dz) > h + .45) { q = null; break; } }
        if (q && road === 1) { let a = 0, b = 0; const h = q.r.half; for (let k = 0; k < n; k += 2) { const l = (p[k + 1] - q.az) * q.dx - (p[k] - q.ax) * q.dz; if (l < a) a = l; if (l > b) b = l; } const u = (cx - q.ax) * q.dx + (cz - q.az) * q.dz, px = q.ax + q.dx * u, pz = q.az + q.dz * u, open = s => { const x = px - q.dz * s, z = pz + q.dx * s, i = Math.floor((x - t.cx + 125) / 1.25), j = Math.floor((z - t.cz + 125) / 1.25); return i >= 0 && j >= 0 && i < 200 && j < 200 && (X.occ[j * 200 + i] & 1) && !(X.occ[j * 200 + i] & 2); }; if ((b > h - .8 && open(h + 1.3)) || (a < .8 - h && open(-h - 1.3))) q = null; }
        if (q) { const key = q.id * 512 + q.k; slot = slots.get(key); if (slot === undefined) { slot = slots.size + 1; slots.set(key, slot); } slot &= 4095; }
      }
      ids.length = 0; for (let k = 0; k < n; k += 2) { const x = p[k], z = p[k + 1]; let r = null; if (road) r = q ? [(z - q.az) * q.dx - (x - q.ax) * q.dz, q.s + (x - q.ax) * q.dx + (z - q.az) * q.dz, q.r.half, Math.max(1, Math.round(2 * q.r.half / 3.3))] : [0, 0, 0, 0]; ids.push(V(x, z, slot, r)); }
      for (let k = 1; k + 1 < ids.length; k++) M.t(ids[0], ids[k], ids[k + 1]);
      if (E) for (let k = 0; k < ids.length; k++) { const j = (k + 1) % ids.length, a = p[2 * k], b = p[2 * k + 1], c = p[2 * j], d = p[2 * j + 1]; if (Math.hypot(a - c, b - d) < .03) continue; const w = v => { const r = v / g2; return Math.abs(r - Math.round(r)) * g2 < .03; }; if ((w(a) && Math.abs(a - c) < .03) || (w(b) && Math.abs(b - d) < .03) || (w(a + b) && Math.abs(a + b - c - d) < .04)) continue;
        const kk = (x, z) => (Math.round((x - t.cx) * 50) + 6500) * 13001 + Math.round((z - t.cz) * 50) + 6500, A = kk(a, b), B = kk(c, d), key = A < B ? A + ',' + B : B + ',' + A; if (E.has(key)) E.set(key, null); else E.set(key, [a, b, c, d, ids[k], ids[j]]); }
    };
    for (let i = 0; i < I.length; i += 3) { const a = I[i] * 2, b = I[i + 1] * 2, c = I[i + 2] * 2, A = P[a] / 100 + t.cx, B = P[a + 1] / 100 + t.cz, C = P[b] / 100 + t.cx, F = P[b + 1] / 100 + t.cz, G = P[c] / 100 + t.cx, H = P[c + 1] / 100 + t.cz; if (lvl2) poly([A, B, C, F, G, H]); else cutToGrid(A, B, C, F, G, H, g, poly); }
    if (E) for (const e of E.values()) if (e) {
      const [a, b, c, d, p, q] = e, l = Math.hypot(c - a, d - b), nx = -(d - b) / l, nz = (c - a) / l, y0 = D.y(a, b) + lift, y1 = D.y(c, d) + lift, w = .22, X2 = M.x[0]; const ex = (v, k) => { if (X2) for (let s = 0; s < 4; s++) X2.a[v * 4 + s] = X2.a[k * 4 + s]; return v; };
      M.q(ex(M.v(a - ox, y0 - w, b - oz, nx, 0, nz), p), ex(M.v(c - ox, y1 - w, d - oz, nx, 0, nz), q), ex(M.v(c - ox, y1, d - oz, nx, 0, nz), q), ex(M.v(a - ox, y0, b - oz, nx, 0, nz), p));
    }
  }

  marks(X) {
    const { t, D, ox, oz } = X, m = t.marks; let M = X.M.marks; const UP = .012; let o = 0;
    
    const quad = (ax, az, bx, bz, cx, cz, dx, dz) => { const f = (x, z) => M.v(x - ox, D.y(x, z) + UP, z - oz, 0, 1, 0); const a = f(ax, az), b = f(bx, bz), c = f(cx, cz), d = f(dx, dz); M.q(a, b, c, d); };   // a,b,c,d counter-clockwise from above
    const rect = (cx, cz, dx, dz, hl, hw) => { const rx = -dz, rz = dx; quad(cx - dx * hl + rx * hw, cz - dz * hl + rz * hw, cx + dx * hl + rx * hw, cz + dz * hl + rz * hw, cx + dx * hl - rx * hw, cz + dz * hl - rz * hw, cx - dx * hl - rx * hw, cz - dz * hl - rz * hw); };
    const line = (p, off, w) => { let pr = null; const n = p.length / 2; for (let i = 0; i < n; i++) { const a = Math.max(0, i - 1), b = Math.min(n - 1, i + 1); let dx = p[2 * b] - p[2 * a], dz = p[2 * b + 1] - p[2 * a + 1]; const l = Math.hypot(dx, dz) || 1; dx /= l; dz /= l; const x = p[2 * i] - dz * off, z = p[2 * i + 1] + dx * off, L = [x + dz * w, z - dx * w], R = [x - dz * w, z + dx * w]; if (pr) quad(pr[1][0], pr[1][1], R[0], R[1], L[0], L[1], pr[0][0], pr[0][1]); pr = [L, R]; } };
    for (let k = 0; k < m.n.length; k++) {
      const n = m.n[k], p = [], ty = m.type[k]; for (let i = 0; i < n; i++, o++) { const x = m.pts[2 * o] / 100 + t.cx, z = m.pts[2 * o + 1] / 100 + t.cz, l = p.length; if (l) { const a = p[l - 2], b = p[l - 1], d = Math.hypot(x - a, z - b), c = Math.ceil(d / 7.9); for (let q = 1; q <= c; q++) p.push(a + (x - a) * q / c, b + (z - b) * q / c); } else p.push(x, z); }
      if (ty === 0) line(p, 0, .07); else if (ty === 2) { M = X.M.yellow; line(p, -.13, .055); line(p, .13, .055); M = X.M.marks; } else {
        let s = 0, next = 1.5; for (let i = 0; i + 3 < p.length; i += 2) { const dx = p[i + 2] - p[i], dz = p[i + 3] - p[i + 1], l = Math.hypot(dx, dz); if (l < 1e-3) continue; while (next <= s + l) { const h = (next - s) / l; rect(p[i] + dx * h, p[i + 1] + dz * h, dx / l, dz / l, 1.5, .06); next += 9; } s += l; }
      }
    }
    const Z = t.zebra; for (let i = 0; i < Z.half.length; i++) {
      const x = Z.pos[2 * i] / 100 + t.cx, z = Z.pos[2 * i + 1] / 100 + t.cz, dx = Z.dir[2 * i] / 32000, dz = Z.dir[2 * i + 1] / 32000, h = Z.half[i] / 100, f = Z.flags[i], rx = -dz, rz = dx; const n = Math.floor((2 * h - .5) / 1.0); for (let k = 0; k < n; k++) { const q = (k - (n - 1) / 2) * 1.0; rect(x + rx * q, z + rz * q, dx, dz, 1.5, .25); }
      if (f & 2) { const one = f & 4, q = one ? 0 : h / 2, w = (one ? h : h / 2) - .35; rect(x + dx * 2.7 + rx * q, z + dz * 2.7 + rz * q, dx, dz, .15, w); if (f & 1) { const nl = Math.max(1, Math.round((one ? 2 : 1) * h / 3.3)); for (let k = 0; k < nl; k++) { const e = (one ? -h : 0) + ((one ? 2 : 1) * h) * (k + .5) / nl, ax = x + rx * e + dx * 12, az = z + rz * e + dz * 12; rect(ax + dx * .6, az + dz * .6, dx, dz, 1.5, .08); const tipx = ax - dx * 2, tipz = az - dz * 2; quad(tipx + dx * 1.2 + rx * .32, tipz + dz * 1.2 + rz * .32, tipx + dx * 1.2 - rx * .32, tipz + dz * 1.2 - rz * .32, tipx, tipz, tipx, tipz); } } }
    }
  }

  /** clipped hedges in the medians of dual carriageways */
  medians(X) {
    const { t, D, ox, oz } = X, C = this.C, M = X.M.hedge, seen = new Set(), x0 = t.cx - T / 2, z0 = t.cz - T / 2; const a = C._c(x0, 0), b = C._c(x0 + T, 0), c = C._c(z0, 1), d = C._c(z0 + T, 1);
    for (let j = c; j <= d; j++) for (let i = a; i <= b; i++) for (let w = C.hOff[j * C.hx + i]; w < C.hOff[j * C.hx + i + 1]; w++) { const r = C.roads[C.hItem[2 * w]]; if (r.rank <= 2 && r.oneway) seen.add(r); }
    const green = (x, z) => { const u = Math.floor((x - x0) / 1.25), v = Math.floor((z - z0) / 1.25); return u >= 0 && v >= 0 && u < 200 && v < 200 && !(X.occ[v * 200 + u] & 3); };
    for (const r of seen) {
      const p = r.pts; let s = 0, nx = 1, prev = null;
      for (let i = 0; i + 3 < p.length; i += 2) { const dx = p[i + 2] - p[i], dz = p[i + 3] - p[i + 1], l = Math.hypot(dx, dz); if (l < .01) continue; const ux = dx / l, uz = dz / l;
        for (; nx <= s + l; nx += 2.5) { const h = nx - s, x = p[i] + ux * h, z = p[i + 1] + uz * h; if (x < x0 - 1 || z < z0 - 1 || x > x0 + T + 1 || z > z0 + T + 1) { prev = null; continue; }
          const m = this.gap(x, z, ux, uz, r); let off = 0; if (m > 1.9) { off = r.half + (m > 7.5 ? 1.6 : m / 2); if (m <= 7.5 && this.gapId < r.id) off = 0; } const hx = x - uz * off, hz = z + ux * off; if (!off || !green(hx, hz)) { prev = null; continue; }
          const e = hash(Math.round(hx * 4), Math.round(hz * 4)), W = Math.min(.44, m * .19) + .06 * e, H = .78 + .14 * e, y = D.y(hx, hz) - .08, rx = -uz, rz = ux, q = [[-W, 0, -.95, .3], [-W * 1.02, H * .72, -.9, .45], [-W * .72, H, -.35, .94], [W * .72, H, .35, .94], [W * 1.02, H * .72, .9, .45], [W, 0, .95, .3]], g = 105 + 60 * hash(Math.round(nx), r.id);
          const ring = q.map(([o, u, nn, nu], k) => M.v(hx + rx * o - ox, y + u, hz + rz * o - oz, rx * nn, nu, rz * nn, g * (k % 5 ? .8 : .42), g * (k % 5 ? 1 : .55), g * (k % 5 ? .42 : .28), 255)); if (prev) for (let k = 0; k < 5; k++) M.q(prev[k], prev[k + 1], ring[k + 1], ring[k]); else for (let k = 1; k < 5; k++) M.t(ring[0], ring[k + 1], ring[k]); prev = ring; }
        s += l; }
    }
  }
  gap(x, z, dx, dz, self) {                                         // clear width between this carriageway and the opposite one on its right
    const C = this.C, cx = C._c(x, 0), cz = C._c(z, 1); let best = 1e9; for (let j = Math.max(0, cz - 1); j <= Math.min(C.hz - 1, cz + 1); j++) for (let i = Math.max(0, cx - 1); i <= Math.min(C.hx - 1, cx + 1); i++) { const c = j * C.hx + i; for (let w = C.hOff[c]; w < C.hOff[c + 1]; w++) {
      const r = C.roads[C.hItem[2 * w]]; if (r === self || !r.oneway || r.rank > 3) continue; const k = C.hItem[2 * w + 1], p = r.pts, ex = p[k + 2] - p[k], ez = p[k + 3] - p[k + 1], l = Math.hypot(ex, ez); if ((ex * dx + ez * dz) / l > -.9) continue; const t = ((x - p[k]) * ex + (z - p[k + 1]) * ez) / (l * l); if (t < -.05 || t > 1.05) continue; const lat = (p[k] + ex * t - x) * -dz + (p[k + 1] + ez * t - z) * dx; if (lat > 0 && lat < best) { best = lat; this.gapHalf = r.half; this.gapId = r.id; }
    } } return best > 34 ? 0 : best - self.half - this.gapHalf;
  }
}
function inside(R, x, z) { let c = false; for (let i = 0, n = R.length, j = n - 2; i < n; j = i, i += 2) if ((R[i + 1] > z) !== (R[j + 1] > z) && x < (R[j] - R[i]) * (z - R[i + 1]) / (R[j + 1] - R[i + 1]) + R[i]) c = !c; return c; }

/** 1.25 m raster: 1 asphalt, 2 kerb + sidewalk, 4 building */
function occupancy(t) {
  const O = new Uint8Array(40000); const tri = (P, a, b, c, bit) => { const ax = P[a], az = P[a + 1], bx = P[b], bz = P[b + 1], cx = P[c], cz = P[c + 1], f = v => Math.max(0, Math.min(199, Math.floor((v + 12500) / 125))), x0 = f(Math.min(ax, bx, cx)), x1 = f(Math.max(ax, bx, cx)), z0 = f(Math.min(az, bz, cz)), z1 = f(Math.max(az, bz, cz)); for (let j = z0; j <= z1; j++) for (let i = x0; i <= x1; i++) { const x = i * 125 - 12437, z = j * 125 - 12437, u = (bx - ax) * (z - az) - (bz - az) * (x - ax), v = (cx - bx) * (z - bz) - (cz - bz) * (x - bx), w = (ax - cx) * (z - cz) - (az - cz) * (x - cx); if ((u <= 0 && v <= 0 && w <= 0) || (u >= 0 && v >= 0 && w >= 0)) O[j * 200 + i] |= bit; } };
  for (const [m, b] of [[t.asphalt, 1], [t.kerb, 2], [t.walk, 2]]) for (let i = 0; i < m.idx.length; i += 3) tri(m.pos, m.idx[i] * 2, m.idx[i + 1] * 2, m.idx[i + 2] * 2, b);
  const B = t.bld; for (let i = 0; i < B.n.length; i++) { if (B.hidden[i]) continue; const R = B.pts.subarray(B.off[i] * 2, B.off[i + 1] * 2), bb = B.bbox, f = v => Math.max(0, Math.min(199, Math.floor((v + 125) / 1.25))); for (let j = f(bb[4 * i + 1]); j <= f(bb[4 * i + 3]); j++) for (let k = f(bb[4 * i]); k <= f(bb[4 * i + 2]); k++) if (inside(R, k * 125 - 12437, j * 125 - 12437)) O[j * 200 + k] |= 4; }
  return O;
}
function grassMask(t, O, S, W, f) { const G = new Uint8Array(40000); for (let j = 0; j < 200; j++) for (let i = 0; i < 200; i++) { let o = O[j * 200 + i]; if (i) o |= O[j * 200 + i - 1]; if (i < 199) o |= O[j * 200 + i + 1]; if (j) o |= O[j * 200 + i - 200]; if (j < 199) o |= O[j * 200 + i + 200]; if (!o) { const l = t.land[(j >> 1) * 100 + (i >> 1)], g = S[((j * f >> 1) * W + (i * f >> 1)) * 4]; G[j * 200 + i] = l === 0 || l === 3 ? (g > 150 ? 170 : g > 50 ? 60 : 0) : GRASS[l]; } } return G; }
