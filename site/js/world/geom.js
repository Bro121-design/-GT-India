// Small pure geometry kit shared by the tile builders. No three.js here: it runs in workers and in Node.

/** Growable mesh: position, normal (Int16 normalised) and up to three float/byte extras. */
export class Mesh {
  constructor(extras = {}, cap = 2048) {
    this.nv = 0; this.ni = 0; this.cap = cap; this.icap = cap * 3; this.p = new Float32Array(cap * 3); this.n = new Int16Array(cap * 4); this.i = new Uint32Array(this.icap);
    this.x = Object.entries(extras).map(([name, s]) => ({ name, s: Math.abs(s), u8: s < 0, a: s < 0 ? new Uint8Array(cap * -s) : new Float32Array(cap * s) })); this.ranges = [];
  }
  _grow() { const c = this.cap *= 2, g = (a, n) => { const b = new a.constructor(n); b.set(a); return b; }; this.p = g(this.p, c * 3); this.n = g(this.n, c * 4); for (const e of this.x) e.a = g(e.a, c * e.s); }
  /** add a vertex; a..d go to the first extra, e.. to the second */
  v(x, y, z, nx, ny, nz, a = 0, b = 0, c = 0, d = 0, e = 0, f = 0) {
    if (this.nv >= this.cap) this._grow(); const k = this.nv++, q = k * 3, r = k * 4, X = this.x; this.p[q] = x; this.p[q + 1] = y; this.p[q + 2] = z; this.n[r] = nx * 32767; this.n[r + 1] = ny * 32767; this.n[r + 2] = nz * 32767;
    if (X.length) { const s = X[0].s, A = X[0].a, o = k * s; A[o] = a; if (s > 1) A[o + 1] = b; if (s > 2) A[o + 2] = c; if (s > 3) A[o + 3] = d; if (X.length > 1) { const B = X[1].a, t = X[1].s, w = k * t; B[w] = e; if (t > 1) B[w + 1] = f; } }
    return k;
  }
  t(a, b, c) { if (this.ni + 3 > this.icap) { this.icap *= 2; const n = new Uint32Array(this.icap); n.set(this.i); this.i = n; } const I = this.i; I[this.ni++] = a; I[this.ni++] = b; I[this.ni++] = c; }
  q(a, b, c, d) { this.t(a, b, c); this.t(a, c, d); }
  mark(k) { this.ranges.push(k, this._r || 0, this.ni - (this._r || 0)); this._r = this.ni; }           // index range that belongs to tile k
  /** oriented box, centre (x,y,z), unit axis (ux,uz), half sizes along axis / up / across. col = [r,g,b] bytes. skip: 1 bottom, 2 top */
  box(x, y, z, ux, uz, hx, hy, hz, col, skip = 1) {
    const vx = -uz, vz = ux, [r, g, b] = col, y0 = y - hy, y1 = y + hy; const c = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, d]) => [x + ux * hx * a + vx * hz * d, z + uz * hx * a + vz * hz * d]);
    const N = [[-vx, -vz], [ux, uz], [vx, vz], [-ux, -uz]];
    for (let k = 0; k < 4; k++) { const p = c[k], o = c[(k + 1) & 3], n = N[k]; const a = this.v(p[0], y0, p[1], n[0], 0, n[1], r, g, b, 255), e = this.v(o[0], y0, o[1], n[0], 0, n[1], r, g, b, 255), f = this.v(o[0], y1, o[1], n[0], 0, n[1], r, g, b, 255), h = this.v(p[0], y1, p[1], n[0], 0, n[1], r, g, b, 255); this.q(e, a, h, f); }
    if (!(skip & 2)) { const k = c.map(p => this.v(p[0], y1, p[1], 0, 1, 0, r, g, b, 255)); this.q(k[3], k[2], k[1], k[0]); }
    if (!(skip & 1)) { const k = c.map(p => this.v(p[0], y0, p[1], 0, -1, 0, r, g, b, 255)); this.q(k[0], k[1], k[2], k[3]); }
  }
  /** vertical cylinder / cone */
  cyl(x, y0, y1, z, r0, r1, n, col, cap = true) {
    const [r, g, b] = col, o = this.nv; for (let k = 0; k <= n; k++) { const a = k / n * 6.2831853, c = Math.cos(a), s = Math.sin(a); this.v(x + c * r0, y0, z + s * r0, c, 0, s, r, g, b, 255); this.v(x + c * r1, y1, z + s * r1, c, 0, s, r, g, b, 255); }
    for (let k = 0; k < n; k++) { const i = o + k * 2; this.q(i + 2, i, i + 1, i + 3); }
    if (cap && r1 > .02) { const m = this.v(x, y1, z, 0, 1, 0, r, g, b, 255), f = this.nv; for (let k = 0; k <= n; k++) { const a = k / n * 6.2831853; this.v(x + Math.cos(a) * r1, y1, z + Math.sin(a) * r1, 0, 1, 0, r, g, b, 255); } for (let k = 0; k < n; k++) this.t(m, f + k + 1, f + k); }
  }
  finish() {
    if (!this.ni) return null; const nv = this.nv, P = this.p; let a = 1e9, b = 1e9, c = 1e9, d = -1e9, e = -1e9, f = -1e9;
    for (let k = 0; k < nv * 3; k += 3) { const x = P[k], y = P[k + 1], z = P[k + 2]; if (x < a) a = x; if (x > d) d = x; if (y < b) b = y; if (y > e) e = y; if (z < c) c = z; if (z > f) f = z; }
    const attrs = { position: { a: P.slice(0, nv * 3), s: 3 }, normal: { a: this.n.slice(0, nv * 4), s: 4, n: true } }; for (const x of this.x) attrs[x.name] = { a: x.a.slice(0, nv * x.s), s: x.s, n: x.u8 };
    const I = nv < 65536 ? Uint16Array.from(this.i.subarray(0, this.ni)) : this.i.slice(0, this.ni); return { attrs, index: I, ranges: this.ranges, sphere: [(a + d) / 2, (b + e) / 2, (c + f) / 2, Math.hypot(d - a, e - b, f - c) / 2] };
  }
}

/** Ear clipping of a simple ring [x,z,..] with positive area (see orient). Emits up-facing triangles through f(a,b,c). */
export function ears(R, f) {
  const n = R.length / 2, L = []; for (let i = 0; i < n; i++) L.push(i); const cr = (a, b, c) => (R[2 * b] - R[2 * a]) * (R[2 * c + 1] - R[2 * a + 1]) - (R[2 * b + 1] - R[2 * a + 1]) * (R[2 * c] - R[2 * a]);
  let g = 0, i = 0; while (L.length > 3 && g < L.length * 2 + 4) {
    const m = L.length; i %= m; const a = L[(i + m - 1) % m], b = L[i], c = L[(i + 1) % m]; let ok = cr(a, b, c) > 1e-7;
    if (ok) for (let k = 0; k < m; k++) { const p = L[k]; if (p === a || p === b || p === c) continue; if (cr(a, b, p) > -1e-9 && cr(b, c, p) > -1e-9 && cr(c, a, p) > -1e-9) { ok = false; break; } }
    if (ok || g > m + 2) { f(c, b, a); L.splice(i, 1); g = ok ? 0 : g; if (!ok) g = 0; } else { i++; g++; }
  }
  if (L.length === 3) f(L[2], L[1], L[0]);
}
export function area(R) { let s = 0; const n = R.length; for (let i = 0; i < n; i += 2) { const j = (i + 2) % n; s += R[i] * R[j + 1] - R[j] * R[i + 1]; } return s / 2; }
/** remove tiny edges and make the area positive: then outward normal of edge a->b is (dz,-dx). */
export function orient(R) {
  const o = []; const n = R.length; for (let i = 0; i < n; i += 2) { const m = o.length; if (m && Math.hypot(R[i] - o[m - 2], R[i + 1] - o[m - 1]) < .08) continue; o.push(R[i], R[i + 1]); }
  while (o.length > 6 && Math.hypot(o[0] - o[o.length - 2], o[1] - o[o.length - 1]) < .08) o.length -= 2;
  if (area(o) < 0) { const r = []; for (let i = o.length - 2; i >= 0; i -= 2) r.push(o[i], o[i + 1]); return r; } return o;
}
/** ring moved inwards, d = number or per-edge array */
export function inset(R, d) {
  const n = R.length / 2, o = new Array(n * 2), D = i => typeof d === 'number' ? d : d[i]; const E = i => { const a = i * 2, b = ((i + 1) % n) * 2, x = R[b] - R[a], z = R[b + 1] - R[a + 1], l = Math.hypot(x, z) || 1; return [x / l, z / l]; };
  for (let i = 0; i < n; i++) {
    const p = (i + n - 1) % n, [ax, az] = E(p), [bx, bz] = E(i), da = D(p), db = D(i), c = ax * bz - az * bx, x = R[2 * i], z = R[2 * i + 1];
    // inward normal of (dx,dz) is (-dz,dx)
    if (Math.abs(c) < .12) { const m = Math.max(da, db); o[2 * i] = x - (az + bz) / 2 * m; o[2 * i + 1] = z + (ax + bx) / 2 * m; continue; }
    const px = x - az * da, pz = z + ax * da, qx = x - bz * db, qz = z + bx * db, t = ((qx - px) * bz - (qz - pz) * bx) / c; let X = px + ax * t, Z = pz + az * t; const l = Math.hypot(X - x, Z - z), m = 2.5 * Math.max(da, db) + 1e-6; if (l > m) { X = x + (X - x) * m / l; Z = z + (Z - z) * m / l; } o[2 * i] = X; o[2 * i + 1] = Z;
  }
  return o;
}

/** Terrain as a regular grid of planar triangles: every road layer is evaluated on it, so layers never cross. */
export class Drape {
  constructor(city, x0, z0, size, g) {
    this.g = g; this.x0 = x0 - 2 * g; this.z0 = z0 - 2 * g; const n = this.n = Math.round(size / g) + 6; this.h = new Float32Array(n * n); this.gx = new Float32Array(n * n); this.gz = new Float32Array(n * n); const o = {};
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const k = j * n + i; this.h[k] = city.height(this.x0 + i * g, this.z0 + j * g, o); this.gx[k] = o.dx; this.gz[k] = o.dz; }
  }
  y(x, z) { const g = this.g, n = this.n, u = Math.max(0, Math.min(n - 1.001, (x - this.x0) / g)), v = Math.max(0, Math.min(n - 1.001, (z - this.z0) / g)), i = u | 0, j = v | 0, a = u - i, b = v - j, k = j * n + i, H = this.h, p = H[k + 1], q = H[k + n]; if (a + b < 1) { const o = H[k]; return o + a * (p - o) + b * (q - o); } const o = H[k + n + 1]; return o + (1 - a) * (q - o) + (1 - b) * (p - o); }
  nor(x, z, o) { const g = this.g, n = this.n, i = Math.max(0, Math.min(n - 1, Math.round((x - this.x0) / g))), j = Math.max(0, Math.min(n - 1, Math.round((z - this.z0) / g))), k = j * n + i, a = this.gx[k], b = this.gz[k], l = 1 / Math.hypot(a, 1, b); o[0] = -a * l; o[1] = l; o[2] = -b * l; return o; }
}

/** Cut a triangle (world metres) along the drape grid (lines and diagonals); f(poly [x,z,..]) gets convex pieces with unchanged winding. */
export function cutToGrid(ax, az, bx, bz, cx, cz, g, f) {
  const x0 = Math.floor(Math.min(ax, bx, cx) / g + 1e-6), x1 = Math.floor(Math.max(ax, bx, cx) / g - 1e-6), z0 = Math.floor(Math.min(az, bz, cz) / g + 1e-6), z1 = Math.floor(Math.max(az, bz, cz) / g - 1e-6);
  for (let j = z0; j <= z1; j++) for (let i = x0; i <= x1; i++) {
    let P = [ax, az, bx, bz, cx, cz]; const X = i * g, Z = j * g;
    if (x0 !== x1) { P = half(P, 1, 0, X); P = half(P, -1, 0, -X - g); } if (z0 !== z1 && P.length) { P = half(P, 0, 1, Z); P = half(P, 0, -1, -Z - g); } if (P.length < 6) continue;
    const s = X + Z + g; let lo = false, hi = false; for (let k = 0; k < P.length; k += 2) { const d = P[k] + P[k + 1] - s; if (d < -.005) lo = true; if (d > .005) hi = true; }
    if (lo && hi) { const A = half(P, -1, -1, -s), B = half(P, 1, 1, s); if (A.length >= 6) f(A); if (B.length >= 6) f(B); } else f(P);
  }
}
function half(P, a, b, c) { const o = [], n = P.length; for (let i = 0; i < n; i += 2) { const j = (i + 2) % n, p = a * P[i] + b * P[i + 1] - c, q = a * P[j] + b * P[j + 1] - c; if (p >= 0) o.push(P[i], P[i + 1]); if ((p > 0 && q < 0) || (p < 0 && q > 0)) { const t = p / (p - q); o.push(P[i] + (P[j] - P[i]) * t, P[i + 1] + (P[j + 1] - P[i + 1]) * t); } } return o; }

export const hash = (a, b = 0) => { let h = Math.imul(a | 0, 374761393) + Math.imul(b | 0, 668265263); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };
