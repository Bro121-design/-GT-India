// Chandigarh city data: loads the baked map and answers world queries (height, surface, roads, colliders).
export const CLASSES = ['trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'service', 'unknown'];
// land classes: 0 urban mix, 1 grass, 2 soil, 3 paved, 4 farmland, 5 forest, 6 water, 7 scrub, 8 avenue verge/median, 9 golf, 10 airport apron/runway
// building styles: see CONTRACT / gfx. tree species: 0 neem 1 peepal 2 gulmohar 3 amaltas 4 eucalyptus 5 palm 6 shrub
// props: 0 single-arm lamp 1 double-arm lamp 2 traffic signal 3 sector sign 4 bus stop 5 water tower 6 power tower (yaw: local -z faces road/driver)
const T = 250, HALF = T / 2, TA = { i2: Int16Array, u2: Uint16Array, u1: Uint8Array, u4: Uint32Array, f4: Float32Array, i4: Int32Array };
const LAND_SURFACE = [3, 2, 3, 1, 3, 2, 4, 2, 2, 2, 0];

async function download(url, onBytes) {
  const r = await fetch(url); if (!r.ok) throw new Error(`${url}: ${r.status}`);
  if (!r.body) { const b = await r.arrayBuffer(); onBytes(b.byteLength); return new Uint8Array(b); }
  const rd = r.body.getReader(), parts = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; onBytes(value.length); }
  const out = new Uint8Array(n); let o = 0; for (const p of parts) { out.set(p, o); o += p.length; } return out;
}
export async function gunzip(u8) {
  const s = new Blob([u8]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(s).arrayBuffer());
}

/** Pure: raw tile bytes -> typed arrays. Positions are Int16 centimetres relative to the tile centre (x east, z south). */
export function decodeTile(raw) {
  const b = raw.buffer, o0 = raw.byteOffset, h = new Uint32Array(b.slice(o0, o0 + 64)); let p = o0 + 64;
  const i2 = n => { const a = new Int16Array(b, p, n); p += n * 2; return a; }, u2 = n => { const a = new Uint16Array(b, p, n); p += n * 2; return a; }, u1 = n => { const a = new Uint8Array(b, p, n); p += n; return a; };
  const [nav, nai, nkv, nki, nwv, nwi, nm, nmp, nz, nb, nbp, nt, np, nr] = h;
  const t = {
    asphalt: { pos: i2(nav * 2), idx: u2(nai) }, kerb: { pos: i2(nkv * 2), idx: u2(nki) }, walk: { pos: i2(nwv * 2), idx: u2(nwi) },
    marks: { n: u2(nm), pts: i2(nmp * 2) }, zebra: { pos: i2(nz * 2), dir: i2(nz * 2), half: u2(nz) },
    bld: { n: u2(nb), h: u2(nb), pts: i2(nbp * 2) }, trees: { pos: i2(nt * 2) }, props: { pos: i2(np * 2), yaw: i2(np) },
  };
  t.marks.type = u1(nm); t.zebra.flags = u1(nz); t.bld.style = u1(nb); t.bld.seed = u1(nb); t.trees.species = u1(nt); t.trees.seed = u1(nt); t.props.type = u1(np);
  const rle = u1(nr * 2), land = new Uint8Array(10000); let q = 0;
  for (let i = 0; i < rle.length; i += 2) { land.fill(rle[i], q, q + rle[i + 1]); q += rle[i + 1]; }
  t.land = land;                                   // 100 x 100 cells of 2.5 m, row = z, col = x
  const off = new Uint32Array(nb + 1), bb = new Float32Array(nb * 4);
  for (let i = 0; i < nb; i++) {
    off[i + 1] = off[i] + t.bld.n[i]; let a = 1e9, c = 1e9, d = -1e9, e = -1e9;
    for (let k = off[i]; k < off[i + 1]; k++) { const x = t.bld.pts[2 * k] / 100, z = t.bld.pts[2 * k + 1] / 100; a = Math.min(a, x); d = Math.max(d, x); c = Math.min(c, z); e = Math.max(e, z); }
    bb.set([a, c, d, e], i * 4);
  }
  t.bld.off = off; t.bld.bbox = bb; t.bld.hidden = new Uint8Array(nb); t.trees.hidden = new Uint8Array(nt); return t;
}

function triGrid(m) {                              // 20 x 20 cells of 12.5 m -> triangle lists
  const g = Array.from({ length: 400 }, () => []);
  for (let i = 0; i < m.idx.length; i += 3) {
    let a = 1e9, b = 1e9, c = -1e9, d = -1e9;
    for (let k = 0; k < 3; k++) { const v = m.idx[i + k], x = m.pos[2 * v], z = m.pos[2 * v + 1]; a = Math.min(a, x); c = Math.max(c, x); b = Math.min(b, z); d = Math.max(d, z); }
    const f = v => Math.max(0, Math.min(19, Math.floor((v + 12500) / 1250)));
    for (let z = f(b); z <= f(d); z++) for (let x = f(a); x <= f(c); x++) g[z * 20 + x].push(i);
  }
  return g;
}
function inTris(m, x, z) {
  const g = m.grid || (m.grid = triGrid(m)), cx = Math.max(0, Math.min(19, Math.floor((x + 12500) / 1250))), cz = Math.max(0, Math.min(19, Math.floor((z + 12500) / 1250)));
  const l = g[cz * 20 + cx], P = m.pos, I = m.idx;
  for (let n = 0; n < l.length; n++) {
    const a = I[l[n]] * 2, b = I[l[n] + 1] * 2, c = I[l[n] + 2] * 2, ax = P[a], az = P[a + 1], bx = P[b], bz = P[b + 1], cx_ = P[c], cz_ = P[c + 1];
    const u = (bx - ax) * (z - az) - (bz - az) * (x - ax), v = (cx_ - bx) * (z - bz) - (cz_ - bz) * (x - bx), w = (ax - cx_) * (z - cz_) - (az - cz_) * (x - cx_);
    if ((u <= 1 && v <= 1 && w <= 1) || (u >= -1 && v >= -1 && w >= -1)) return true;
  }
  return false;
}

const REG = 8;                                     // tiles per side of one download piece (2 x 2 km)
export class City {
  /** tiles: async (rx, rz) => bytes of data/t/<rx>_<rz>.bin */
  constructor(raw, tiles) {
    const jl = new DataView(raw.buffer, raw.byteOffset).getUint32(4, true), m = JSON.parse(new TextDecoder().decode(raw.subarray(8, 8 + jl))), base = raw.byteOffset + 8 + jl;
    const get = n => { const [o, c, t] = m.idx[n]; return new TA[t](raw.buffer.slice(base + o, base + o + c * TA[t].BYTES_PER_ELEMENT)); };
    this.meta = m; this.attribution = m.attribution; this.origin = { lat: m.origin[0], lon: m.origin[1] };
    const [minX, maxX, minZ, maxZ] = m.bounds; this.bounds = { minX, maxX, minZ, maxZ }; this.tileSize = T; [this.tx0, this.tx1] = m.tx; [this.tz0, this.tz1] = m.tz; this.ntx = this.tx1 - this.tx0;
    this.source = tiles; this.pieces = new Map(); this.fetched = 0; this.tileOff = get('tileOff'); this.cache = new Map(); this.pending = new Map(); this.edits = [];
    const te = get('terrain'); this.H = Float32Array.from(te, v => v * m.terrain.scale); this.tm = m.terrain;
    this.far = { ...m.far, H: Float32Array.from(get('far'), v => v * m.far.scale) };       // coarse hills to the horizon (Shivaliks), metres rel. origin
    this.sec = get('sector');
    const pts = get('rPts'), n = get('rN'), nmI = get('rName'), cls = get('rCls'), half = get('rHalf'), ow = get('rOw'), A = get('rA'), B = get('rB'), nd = get('nodes'), P = Float32Array.from(pts, v => v / 10);
    this.nodes = Array.from({ length: nd.length / 2 }, (_, i) => ({ x: nd[2 * i] / 10, z: nd[2 * i + 1] / 10, out: [], all: [] })); this.roads = new Array(n.length); let o = 0;
    for (let i = 0; i < n.length; i++) {
      this.roads[i] = { id: i, name: m.roadNames[nmI[i]], cls: CLASSES[cls[i]], rank: cls[i], half: half[i] / 20, oneway: !!ow[i], pts: P.subarray(o, o += n[i] * 2), a: A[i], b: B[i] };
      this.nodes[A[i]].out.push(i); this.nodes[A[i]].all.push(i); this.nodes[B[i]].all.push(i); if (!ow[i]) this.nodes[B[i]].out.push(i);
    }
    this.routes = m.routes.map(r => ({ ...r, points: get('route_' + r.id), half: get('rhalf_' + r.id) }));
    const wp = Float32Array.from(get('water'), v => v / 10); let w = 0; this.water = m.water.map(q => ({ ...q, rings: q.rings.map(c => wp.subarray(w, w += c * 2)) }));
    const rp = Float32Array.from(get('rail'), v => v / 10); w = 0; this.rail = m.rail.map(c => rp.subarray(w, w += c * 2));
    this._hash();
  }
  _hash() {                                        // road segment grid, 40 m cells, CSR
    const C = 40, nx = this.hx = Math.ceil((this.bounds.maxX - this.bounds.minX) / C), nz = this.hz = Math.ceil((this.bounds.maxZ - this.bounds.minZ) / C), cnt = new Uint32Array(nx * nz + 1);
    const each = f => { for (const r of this.roads) for (let k = 0; k + 3 < r.pts.length; k += 2) { const p = r.pts, a = this._c(Math.min(p[k], p[k + 2]) - 12, 0), b = this._c(Math.max(p[k], p[k + 2]) + 12, 0), c = this._c(Math.min(p[k + 1], p[k + 3]) - 12, 1), d = this._c(Math.max(p[k + 1], p[k + 3]) + 12, 1); for (let z = c; z <= d; z++) for (let x = a; x <= b; x++) f(z * nx + x, r.id, k); } };
    each(c => cnt[c + 1]++); for (let i = 1; i < cnt.length; i++) cnt[i] += cnt[i - 1];
    const it = this.hItem = new Uint32Array(cnt[cnt.length - 1] * 2), pos = cnt.slice(); each((c, r, k) => { const i = pos[c]++ * 2; it[i] = r; it[i + 1] = k; }); this.hOff = cnt;
  }
  _c(v, z) { const o = z ? this.bounds.minZ : this.bounds.minX, n = z ? this.hz : this.hx; return Math.max(0, Math.min(n - 1, Math.floor((v - o) / 40))); }

  /** smooth terrain height (uniform cubic B-spline, C2). `out` optional: {y, dx, dz}. */
  height(x, z, out) {
    const t = this.tm, u = Math.max(1, Math.min(t.nx - 3.001, (x - t.x0) / t.step)), v = Math.max(1, Math.min(t.nz - 3.001, (z - t.z0) / t.step)), i = u | 0, j = v | 0, a = u - i, b = v - j, H = this.H, w = t.nx;
    const a2 = a * a, a3 = a2 * a, b2 = b * b, b3 = b2 * b, p0 = (1 - 3 * a + 3 * a2 - a3) / 6, p1 = (4 - 6 * a2 + 3 * a3) / 6, p2 = (1 + 3 * a + 3 * a2 - 3 * a3) / 6, p3 = a3 / 6, q0 = (1 - 3 * b + 3 * b2 - b3) / 6, q1 = (4 - 6 * b2 + 3 * b3) / 6, q2 = (1 + 3 * b + 3 * b2 - 3 * b3) / 6, q3 = b3 / 6;
    let k = (j - 1) * w + i - 1; const r0 = H[k] * p0 + H[k + 1] * p1 + H[k + 2] * p2 + H[k + 3] * p3; let s0, s1, s2, s3; const e0 = -.5 * (1 - a) * (1 - a), e1 = 1.5 * a2 - 2 * a, e2 = -1.5 * a2 + a + .5, e3 = .5 * a2;
    if (out) s0 = H[k] * e0 + H[k + 1] * e1 + H[k + 2] * e2 + H[k + 3] * e3; k += w;
    const r1 = H[k] * p0 + H[k + 1] * p1 + H[k + 2] * p2 + H[k + 3] * p3; if (out) s1 = H[k] * e0 + H[k + 1] * e1 + H[k + 2] * e2 + H[k + 3] * e3; k += w;
    const r2 = H[k] * p0 + H[k + 1] * p1 + H[k + 2] * p2 + H[k + 3] * p3; if (out) s2 = H[k] * e0 + H[k + 1] * e1 + H[k + 2] * e2 + H[k + 3] * e3; k += w;
    const r3 = H[k] * p0 + H[k + 1] * p1 + H[k + 2] * p2 + H[k + 3] * p3; if (out) s3 = H[k] * e0 + H[k + 1] * e1 + H[k + 2] * e2 + H[k + 3] * e3;
    const y = r0 * q0 + r1 * q1 + r2 * q2 + r3 * q3;
    if (out) { out.y = y; out.dx = (s0 * q0 + s1 * q1 + s2 * q2 + s3 * q3) / t.step; out.dz = (r0 * -.5 * (1 - b) * (1 - b) + r1 * (1.5 * b2 - 2 * b) + r2 * (-1.5 * b2 + b + .5) + r3 * .5 * b2) / t.step; }
    return y;
  }
  ground(x, z, out) {
    const g = this._g || (this._g = {}); this.height(x, z, g); const l = 1 / Math.hypot(g.dx, 1, g.dz); out.nx = -g.dx * l; out.ny = l; out.nz = -g.dz * l; out.land = 0;
    const tx = Math.floor(x / T), tz = Math.floor(z / T), t = this.cache.get(this.key(tx, tz));
    if (!t) { const r = this.nearestRoad(x, z, 12); out.surface = r && r.dist < r.half ? 0 : 2; out.y = g.y - (out.surface ? .04 : 0); return out; }
    const cx = (x - tx * T - HALF) * 100, cz = (z - tz * T - HALF) * 100;
    if (inTris(t.asphalt, cx, cz)) { out.surface = 0; out.y = g.y; return out; }
    if (t.kerb.idx.length && inTris(t.kerb, cx, cz)) { out.surface = 1; out.y = g.y + .08; return out; }
    if (t.walk.idx.length && inTris(t.walk, cx, cz)) { out.surface = 1; out.y = g.y + .13; return out; }
    out.land = t.land[Math.min(99, Math.max(0, Math.floor((cz + 12500) / 250))) * 100 + Math.min(99, Math.max(0, Math.floor((cx + 12500) / 250)))];
    out.surface = LAND_SURFACE[out.land]; out.y = g.y - .04 - (out.surface === 4 ? .5 : 0); return out;
  }
  key(tx, tz) { return (tz - this.tz0) * this.ntx + tx - this.tx0; }
  has(tx, tz) { return tx >= this.tx0 && tx < this.tx1 && tz >= this.tz0 && tz < this.tz1; }
  /** one 2 x 2 km piece of the map, downloaded once when something near it is needed. Tries again when the signal drops */
  piece(rx, rz) {
    const k = rz * 100 + rx; let p = this.pieces.get(k); if (p) return p;
    const get = async () => { for (let n = 0; ; n++) try { const b = await this.source(rx, rz); this.fetched += b.length; return b; } catch (e) { if (n > 5) { this.pieces.delete(k); throw e; } await new Promise(r => setTimeout(r, 400 * 2 ** n)); } };
    this.pieces.set(k, p = get()); return p;
  }
  /** packed bytes of one tile */
  async tileBytes(tx, tz) {
    const i = tx - this.tx0, j = tz - this.tz0, rx = i / REG | 0, rz = j / REG | 0, b = await this.piece(rx, rz), O = this.tileOff, W = Math.min(this.ntx, rx * REG + REG); let o = 0;
    for (let q = rz * REG; q < j; q++) o += O[q * this.ntx + W] - O[q * this.ntx + rx * REG]; const k = j * this.ntx + i; o += O[k] - O[j * this.ntx + rx * REG]; return b.subarray(o, o + O[k + 1] - O[k]);
  }
  /** start downloading the pieces along a list of points [x, z, x, z ...], a few at a time */
  async prefetch(pts, r = 700, step = 60) {
    const want = new Set(); for (let i = 0; i + 1 < pts.length; i += 2 * step) for (const dx of [-r, r]) for (const dz of [-r, r]) { const a = Math.floor((pts[i] + dx) / T) - this.tx0, b = Math.floor((pts[i + 1] + dz) / T) - this.tz0; if (a >= 0 && b >= 0 && a < this.ntx && b < this.tz1 - this.tz0) want.add((b / REG | 0) * 100 + (a / REG | 0)); }
    for (const k of want) await this.piece(k % 100, k / 100 | 0).catch(() => { });
  }
  /** async decoded tile (cached, LRU). null outside the map. */
  tile(tx, tz) {
    if (!this.has(tx, tz)) return Promise.resolve(null); const k = this.key(tx, tz), c = this.cache.get(k);
    if (c) { this.cache.delete(k); this.cache.set(k, c); return Promise.resolve(c); }
    let p = this.pending.get(k);
    if (!p) { p = this.tileBytes(tx, tz).then(gunzip).then(r => { const t = decodeTile(r); t.tx = tx; t.tz = tz; t.cx = tx * T + HALF; t.cz = tz * T + HALF; t.extra = []; for (const e of this.edits) this._edit(t, e); this.cache.set(k, t); this.pending.delete(k); while (this.cache.size > 420) this.cache.delete(this.cache.keys().next().value); return t; }).catch(() => { this.pending.delete(k); return null; }); this.pending.set(k, p); }
    return p;
  }
  tileNow(tx, tz) { return this.has(tx, tz) ? this.cache.get(this.key(tx, tz)) : null; }
  /** keep the tiles around a point decoded so that ground()/colliders() are exact there. */
  preload(x, z, r = 1) { const a = Math.floor(x / T), b = Math.floor(z / T), l = []; for (let j = -r; j <= r; j++) for (let i = -r; i <= r; i++) l.push(this.tile(a + i, b + j)); return Promise.all(l); }
  /** hide mapped buildings/trees under a landmark: {x,z,r} circle, or {x,z,yaw,hx,hz} box. `walls:true` also adds the box or circle as a collider. Call before tiles load. */
  addEdit(e) { this.edits.push(e); for (const t of this.cache.values()) this._edit(t, e); }
  _edit(t, e) {
    const R = e.r || Math.hypot(e.hx, e.hz); if (Math.abs(e.x - t.cx) > HALF + R + 60 || Math.abs(e.z - t.cz) > HALF + R + 60) return;
    const c = Math.cos(e.yaw || 0), s = Math.sin(e.yaw || 0), ins = (x, z, m) => { const dx = x + t.cx - e.x, dz = z + t.cz - e.z; if (e.r) return dx * dx + dz * dz < (e.r + m) ** 2; return Math.abs(dx * c - dz * s) < e.hx + m && Math.abs(dx * s + dz * c) < e.hz + m; };
    for (let i = 0; i < t.bld.n.length; i++) { const b = t.bld.bbox; if (ins((b[4 * i] + b[4 * i + 2]) / 2, (b[4 * i + 1] + b[4 * i + 3]) / 2, 0)) t.bld.hidden[i] = 1; }
    for (let i = 0; i < t.trees.hidden.length; i++) if (ins(t.trees.pos[2 * i] / 100, t.trees.pos[2 * i + 1] / 100, 2)) t.trees.hidden[i] = 1;
    if (e.walls && Math.abs(e.x - t.cx) < HALF + R && Math.abs(e.z - t.cz) < HALF + R) {
      if (e.r) t.extra.push({ x: e.x, z: e.z, r: e.r }); else { const q = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([u, v]) => [e.x + u * e.hx * c + v * e.hz * s, e.z - u * e.hx * s + v * e.hz * c]); for (let i = 0; i < 4; i++) t.extra.push({ x1: q[i][0], z1: q[i][1], x2: q[(i + 1) % 4][0], z2: q[(i + 1) % 4][1] }); }
    }
  }
  colliders(x, z, r, arr = []) {
    for (let tz = Math.floor((z - r - 30) / T); tz <= Math.floor((z + r + 30) / T); tz++) for (let tx = Math.floor((x - r - 30) / T); tx <= Math.floor((x + r + 30) / T); tx++) {
      const t = this.tileNow(tx, tz); if (!t) continue; const lx = x - t.cx, lz = z - t.cz, b = t.bld, bb = b.bbox;
      for (let i = 0; i < b.n.length; i++) {
        if (b.hidden[i] || bb[4 * i] > lx + r || bb[4 * i + 2] < lx - r || bb[4 * i + 1] > lz + r || bb[4 * i + 3] < lz - r) continue;
        for (let k = b.off[i], e = b.off[i + 1]; k < e; k++) {
          const j = k + 1 < e ? k + 1 : b.off[i], x1 = b.pts[2 * k] / 100, z1 = b.pts[2 * k + 1] / 100, x2 = b.pts[2 * j] / 100, z2 = b.pts[2 * j + 1] / 100;
          if (Math.min(x1, x2) > lx + r || Math.max(x1, x2) < lx - r || Math.min(z1, z2) > lz + r || Math.max(z1, z2) < lz - r) continue; const ex = x2 - x1, ez = z2 - z1, u = Math.max(0, Math.min(1, ((lx - x1) * ex + (lz - z1) * ez) / (ex * ex + ez * ez + 1e-9))); if ((x1 + ex * u - lx) ** 2 + (z1 + ez * u - lz) ** 2 > r * r) continue; arr.push({ x1: x1 + t.cx, z1: z1 + t.cz, x2: x2 + t.cx, z2: z2 + t.cz });
        }
      }
      const tr = t.trees; for (let i = 0; i < tr.species.length; i++) { const dx = tr.pos[2 * i] / 100 - lx, dz = tr.pos[2 * i + 1] / 100 - lz; if (tr.species[i] !== 6 && !tr.hidden[i] && dx * dx + dz * dz < (r + .4) ** 2) arr.push({ x: dx + x, z: dz + z, r: .28 }); }
      const pr = t.props; for (let i = 0; i < pr.type.length; i++) { const dx = pr.pos[2 * i] / 100 - lx, dz = pr.pos[2 * i + 1] / 100 - lz, R = [.12, .14, .12, .15, 1.2, 5, 4][pr.type[i]]; if (dx * dx + dz * dz < (r + R) ** 2) arr.push({ x: dx + x, z: dz + z, r: R }); }
      for (const e of t.extra) if (e.r ? Math.hypot(e.x - x, e.z - z) < r + e.r : Math.min(e.x1, e.x2) < x + r && Math.max(e.x1, e.x2) > x - r && Math.min(e.z1, e.z2) < z + r && Math.max(e.z1, e.z2) > z - r) arr.push(e);
    }
    return arr;
  }
  nearestRoad(x, z, max = 30, minRank = 9) {
    let best = max * max, br = -1, bk = 0, bt = 0; const n = Math.max(0, Math.ceil((max - 12) / 40)), cx = this._c(x, 0), cz = this._c(z, 1);
    for (let j = Math.max(0, cz - n); j <= Math.min(this.hz - 1, cz + n); j++) for (let i = Math.max(0, cx - n); i <= Math.min(this.hx - 1, cx + n); i++) {
      const c = j * this.hx + i; for (let q = this.hOff[c]; q < this.hOff[c + 1]; q++) {
        const ri = this.hItem[2 * q], r = this.roads[ri]; if (r.rank > minRank) continue; const k = this.hItem[2 * q + 1], p = r.pts, ax = p[k], az = p[k + 1], dx = p[k + 2] - ax, dz = p[k + 3] - az, t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz + 1e-9))), ex = ax + dx * t - x, ez = az + dz * t - z, d = ex * ex + ez * ez;
        if (d < best) { best = d; br = ri; bk = k; bt = t; }
      }
    }
    if (br < 0) return null; const r = this.roads[br], p = r.pts, dx = p[bk + 2] - p[bk], dz = p[bk + 3] - p[bk + 1], l = Math.hypot(dx, dz) || 1;
    return { id: br, name: r.name, cls: r.cls, rank: r.rank, half: r.half, oneway: r.oneway, dist: Math.sqrt(best), x: p[bk] + dx * bt, z: p[bk + 1] + dz * bt, dx: dx / l, dz: dz / l };
  }
  sectorAt(x, z) { const s = this.meta.sector, i = Math.floor((x - this.bounds.minX) / s.step), j = Math.floor((z - this.bounds.minZ) / s.step); return i < 0 || j < 0 || i >= s.nx || j >= s.nz ? '' : s.names[this.sec[j * s.nx + i]]; }
  toLatLon(x, z) { return { lat: this.origin.lat - z / this.meta.mPerDeg[0], lon: this.origin.lon + x / this.meta.mPerDeg[1] }; }
  fromLatLon(lat, lon) { return { x: (lon - this.origin.lon) * this.meta.mPerDeg[1], z: -(lat - this.origin.lat) * this.meta.mPerDeg[0] }; }
}
export async function loadCity(base = './data/', onProgress = () => { }) {
  const total = 1.13e6; let n = 0; const cb = b => onProgress(Math.min(1, (n += b) / total));
  return new City(await download(base + 'city.bin', cb).then(gunzip), (rx, rz) => download(`${base}t/${rx}_${rz}.bin`, () => { }));
}
