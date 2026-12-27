// WorldView: streams the real city around the camera in three nested rings.
//   level 0  1 x 1 tile (250 m)  kerbs, markings, verandahs, balconies, compound walls, roof clutter, hedges
//   level 1  2 x 2 tiles         asphalt, paving, buildings with parapets, impostor trees
//   level 2  4 x 4 tiles (1 km)  draped roads, building blocks, impostor trees
//   beyond   one coarse sheet of the whole map and the hills to the horizon
// Every coarse mesh is ordered by tile, so a finer level simply blanks the index range it replaces: no overlap, no gap.
import * as THREE from 'three';
import { payload } from './payload.js';
import { Flora } from './flora.js';
import { Props, variant, loadGLB } from './props.js';
import { Terrain } from './terrain.js';
import { Landmarks } from './landmarks.js';
import { shopfronts } from './shops.js';
import { LAYERS } from '../gfx/textures.js';
import { Details } from './details.js';

const T = 250, SIZE = [1, 2, 4];
export const WORLD_TIERS = {
  low: { r: [90, 380, 1250], detail: 1, cast: 0, tree0: 20, tree1: 80, prop0: 40, grass: 0, grassR: 0, upload: .5e6, keep: .6 },
  medium: { r: [130, 560, 1700], detail: 2, cast: 1, tree0: 34, tree1: 125, prop0: 60, grass: 9, grassR: 24, upload: .9e6, keep: .8 },
  high: { r: [280, 1050, 3000], detail: 2, cast: 2, tree0: 70, tree1: 200, prop0: 90, grass: 22, grassR: 42, upload: 1.6e6, keep: 1 },
  ultra: { r: [400, 1500, 4000], detail: 2, cast: 2, tree0: 110, tree1: 300, prop0: 130, grass: 34, grassR: 60, upload: 2.4e6, keep: 1 },
};
// which meshes throw shadows: 0 walls near the camera, 1 with hedges, 2 everything incl. the middle ring
const casts = (c, l, k) => k === 'bld' ? l === 0 || (l === 1 && c > 1) : l === 0 && (k === 'det' ? c > 1 : k === 'conc' ? c > 1 : k === 'hedge' && c > 0);
const rectDist = (x, z, bx, bz, s) => Math.hypot(Math.max(bx - x, 0, x - bx - s), Math.max(bz - z, 0, z - bz - s));

export class WorldView {
  constructor(gfx, city) {
    this.gfx = gfx; this.city = city; this.scene = gfx.scene; this.tier = typeof gfx.quality === 'string' ? gfx.quality : 'high'; this.q = WORLD_TIERS[this.tier] || WORLD_TIERS.high; this.blocks = new Map(); this.pending = new Map(); this.ready = []; this.uploads = []; this.active = new Map(); this.pool = []; this.workers = []; this.nextId = 1; this.epoch = 0;
    this.dir = new THREE.Vector3(0, 0, -1); this.ahead = { x: 0, z: 0 }; this.scan = 1e9; this.vel = { x: 0, z: 0 }; this.stats = { built: [0, 0, 0], buildMs: 0, uploadBytes: 0, worst: 0, disposed: 0 }; this.assets = new URL('../../assets/', import.meta.url).href;
  }
  async init(onProgress = () => { }, start) {
    const g = this.gfx, M = g.mats; await g.ready?.catch?.(() => { }); this.props = new Props(g, this.city); await this.props.load(this.assets); onProgress(.12);
    this.bld = shopfronts(g.makeBuilding()); this.landmarks = new Landmarks(g, this.city, this.props, this.bld); await this.landmarks.load(this.assets); this.details = new Details(g, this.city); await this.details.load(this.assets).catch(e => console.warn('details', e)); onProgress(.2);
    for (const k of ['asphalt', 'kerb', 'marking']) { const m = M[k]; if (!m.defines?.GFX_ROADCOORD && m.defines && k !== 'marking') { m.defines.GFX_ROADCOORD = ''; m.needsUpdate = true; } }
    const hedge = g.materials?.surface?.({ name: 'hedge', body: `{ vec3 q=abs(N); float s=.62; vec2 uv=q.y>.55?gfxUV(vGfxRel.xz,cameraPosition.xz,s):(q.x>q.z?gfxUV(vGfxRel.zy,cameraPosition.zy,s):gfxUV(vGfxRel.xy,cameraPosition.xy,s)); Srf t=gfxTap(${LAYERS.grass},uv); float n=texture(gfxNoise,W.xz*.9+W.y).g; sAlb=t.a*vec3(.78,1.02,.80)*(.35+1.5*t.h)*mix(.7,1.3,n)*vColor.g*2.; vec3 T=normalize(cross(vec3(0.,1.,.01),N)),B=cross(N,T); sN=normalize(N+(T*t.n.x+B*t.n.y)*1.4); sRough=.7; sAO=t.o*mix(.6,1.,t.h); }` });
    if (hedge) { hedge.vertexColors = true; }
    this.mat = { asphalt: M.asphalt, walk: M.sidewalk, kerb: M.kerb, marks: M.marking, yellow: M.markingYellow || M.marking, bld: this.bld, det: this.props.plaster, conc: this.props.conc, hedge: hedge || this.props.plain };
    this.flora = new Flora(g, this.props.trees); this.terrain = new Terrain(g, this.city, this.props.conc); this.flora.configure(this.q); this.props.configure(this.q); onProgress(.3); this.startWorkers();
    const s = start || this.city.routes?.[0]?.points; const x = start ? start.x : s ? s[0] : 0, z = start ? start.z : s ? s[1] : 0; await this.teleport(x, z, p => onProgress(.3 + .7 * p));
  }
  startWorkers() {
    const pl = this.payload = payload(this.city), n = Math.max(1, Math.min(3, (navigator.hardwareConcurrency || 4) - 2)); this.editCount = this.city.edits.length;
    const local = async () => { if (this.localB) return; const { Builder } = await import('./build.js'); this.localB = new Builder(pl); };
    for (let i = 0; i < n; i++) { let w; try { w = new Worker(new URL('./worker.js', import.meta.url), { type: 'module' }); } catch { break; } w.jobs = 0; w.ok = false; w.onmessage = ({ data }) => { if (data.ready) { w.ok = true; return; } w.jobs--; if (data.done) this.arrive(data.done); else { console.warn('world: tile build failed', data.error); this.pending.delete(this.byId?.get(data.fail)); } }; w.onerror = e => { if (!w.ok) { this.workers = this.workers.filter(q => q !== w); w.terminate(); for (const [k, p] of this.pending) if (p.w === w) this.pending.delete(k); if (!this.workers.length) local(); } }; w.postMessage({ init: pl }); this.workers.push(w); }
    if (!this.workers.length) local();
  }
  setQuality(t) { t = typeof t === 'object' && t ? t.quality : t; if (!WORLD_TIERS[t] || t === this.tier) return; this.tier = t; this.q = WORLD_TIERS[t]; this.flora?.configure(this.q); this.props?.configure(this.q); this.details?.setQuality(t); this.scan = 1e9; for (const b of this.blocks.values()) for (const m of b.meshes) m.castShadow = casts(this.q.cast, b.l, m.userData.k); }
  setStartEdits() { if (this.editCount !== this.city.edits.length) { this.editCount = this.city.edits.length; for (const w of this.workers) w.postMessage({ edits: this.city.edits }); this.localB?.setEdits(this.city.edits); } }

  // ---- what should be on screen
  want(x, z, ax, az, scale = 1) {
    const C = this.city, L = [], r = this.q.r; for (let l = 0; l < 3; l++) { const n = SIZE[l], S = n * T, R = r[l] * scale; const lo = (v, t) => Math.max(Math.floor((v - R) / S), Math.floor(t / n)), hi = (v, t) => Math.min(Math.floor((v + R) / S), Math.ceil(t / n)), i0 = lo(Math.min(x, ax), C.tx0), i1 = hi(Math.max(x, ax), C.tx1), j0 = lo(Math.min(z, az), C.tz0), j1 = hi(Math.max(z, az), C.tz1);   // never beyond the map, wherever the camera is
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) { if ((i + 1) * n <= C.tx0 || i * n >= C.tx1 || (j + 1) * n <= C.tz0 || j * n >= C.tz1) continue; const a = rectDist(x, z, i * S, j * S, S), b = rectDist(ax, az, i * S, j * S, S); if (Math.min(a, b) > R) continue; L.push({ key: l + ':' + i + ',' + j, l, i, j, p: (Math.min(a, b + 5) + b * .4) / r[l] + (l === 2 ? -.25 : l === 1 ? .02 : .06) }); } }
    return L.sort((a, b) => a.p - b.p);
  }
  request(w) {
    const n = SIZE[w.l], tiles = []; for (let b = 0; b < n; b++) for (let a = 0; a < n; a++) { const tx = w.i * n + a, tz = w.j * n + b; tiles.push({ tx, tz, bytes: null }); }
    const id = this.nextId++, job = { id, level: w.l, n, tx: w.i * n, tz: w.j * n, tiles, detail: this.q.detail }; (this.byId ||= new Map()).set(id, w.key); const p = { id, w: null, l: w.l, i: w.i, j: w.j }; this.pending.set(w.key, p); const send = () => {
      if (this.pending.get(w.key) !== p) return; if (this.workers.length) { const k = this.workers.reduce((a, b) => b.jobs < a.jobs ? b : a); k.jobs++; p.w = k; k.postMessage({ job }, tiles.filter(t => t.bytes).map(t => t.bytes.buffer)); } else if (this.localB) this.localB.job(job).then(r => this.arrive(r)); else this.pending.delete(w.key);
    };
    Promise.all(tiles.map(async t => { if (this.city.has(t.tx, t.tz)) t.bytes = (await this.city.tileBytes(t.tx, t.tz)).slice(); })).then(send, () => { if (this.pending.get(w.key) === p) this.pending.delete(w.key); this.scan = 1e9; });   // no signal: asked again on the next look round
  }
  arrive(r) { const key = this.byId.get(r.id); this.byId.delete(r.id); const p = this.pending.get(key); if (!p || p.id !== r.id) return; r.key = key; r.i = p.i; r.j = p.j; this.stats.built[r.level]++; this.stats.buildMs += r.ms || 0; this.ready.push(r); }

  // ---- uploads: hidden meshes are pushed to the GPU a few per frame, then the whole block appears at once
  ground(r) {
    let m = this.pool.pop(); const tex = new THREE.DataTexture(r.splat, r.splatSize, r.splatSize); tex.magFilter = tex.minFilter = THREE.LinearFilter; tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping; tex.needsUpdate = true; const S = SIZE[r.level] * T, x = r.origin[0] - S / 2, z = r.origin[1] - S / 2;
    if (!m) { m = this.gfx.makeGround(tex, x, z, S); const all = this.gfx.materials?.all; if (all && all[all.length - 1] === m) all.pop(); } else { m.userData.splat.gfxSplat.value = tex; m.userData.splat.gfxSplatO.value.set(x, z, 1 / S); } return m;
  }
  begin(r) {
    const B = { key: r.key, l: r.level, i: r.i, j: r.j, n: SIZE[r.level], meshes: [], res: r, queue: Object.keys(r.meshes), group: new THREE.Group(), hidden: new Uint8Array(16), live: false }; B.group.matrixAutoUpdate = false; this.scene.add(B.group); this.blocks.set(r.key, B); this.pending.delete(r.key); return B;
  }
  step(B) {                                                          // creates one mesh; returns the bytes it will upload
    const r = B.res, k = B.queue.shift(), d = r.meshes[k]; let bytes = d.index.byteLength; const g = new THREE.BufferGeometry(); for (const a in d.attrs) { const t = d.attrs[a], A = new THREE.BufferAttribute(t.a, t.s, !!t.n); A.onUpload(function () { this.array = null; }); g.setAttribute(a, A); bytes += t.a.byteLength; } g.setIndex(new THREE.BufferAttribute(d.index, 1)); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(d.sphere[0], d.sphere[1], d.sphere[2]), d.sphere[3]); g.drawRange.count = 0;
    const m = new THREE.Mesh(g, k === 'ground' ? this.ground(r) : this.mat[k]); m.name = k + r.level; m.position.set(r.origin[0], 0, r.origin[1]); m.updateMatrix(); m.updateMatrixWorld(); m.matrixAutoUpdate = false; m.matrixWorldAutoUpdate = false; m.frustumCulled = false; m.receiveShadow = true; m.castShadow = casts(this.q.cast, r.level, k); m.userData.k = k; if (k === 'marks' || k === 'yellow') { m.renderOrder = 1; m.layers.set(this.gfx.LAYER_NO_REFLECT ?? 1); } if (k === 'ground') m.renderOrder = 3;
    m.userData.orig = r.level ? d.index.slice() : null; m.userData.ranges = d.ranges; B.group.add(m); B.meshes.push(m); return bytes;
  }
  finish(B) {
    for (const m of B.meshes) { m.geometry.drawRange.count = Infinity; m.frustumCulled = true; } const r = B.res, key = B.i + ',' + B.j; const t = this.flora.billboards(r.trees, r.origin[0], r.origin[1], B.l === 0, B.l === 2 ? this.q.keep : 1); if (t) { const S = SIZE[B.l] * T; t.geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, this.city.height(r.origin[0], r.origin[1]) + 8, 0), S * .72 + 12); B.group.add(t); B.trees = t; B.treeRanges = r.treeRanges; }
    if (B.l === 0) { this.flora.addTile(key, { cx: r.origin[0], cz: r.origin[1], trees: r.trees, grass: r.grass }); this.props.addZebra(key, r.zebra); }
    if (B.l < 2) { const by = new Map(), P = r.props; for (let i = 0; i < P.length; i += 5) { const k = Math.floor(P[i] / T) + ',' + Math.floor(P[i + 2] / T); let a = by.get(k); if (!a) by.set(k, a = []); a.push(P[i], P[i + 1], P[i + 2], P[i + 3], P[i + 4]); } B.propKeys = [...by.keys()]; for (const [k, a] of by) { const o = this.active.get(k); if (o) o.n++; else { this.active.set(k, { n: 1 }); this.props.addTile(k, a); } } }
    B.res = null; B.live = true; this.cover(B);
  }
  /** decide for every tile under a block which level shows it */
  cover(B) { const n = B.n; for (let b = 0; b < n; b++) for (let a = 0; a < n; a++) this.coverTile(B.i * n + a, B.j * n + b); if (B.l === 2) this.terrain.hideBase(B.i, B.j, B.live); }
  coverTile(tx, tz) {
    const l0 = this.blocks.get('0:' + tx + ',' + tz), i1 = tx >> 1, j1 = tz >> 1, l1 = this.blocks.get('1:' + i1 + ',' + j1), l2 = this.blocks.get('2:' + (tx >> 2) + ',' + (tz >> 2)); const z = l0?.live, y = l1?.live; if (y) this.blank(l1, (tz - j1 * 2) * 2 + tx - i1 * 2, z); if (l2?.live) this.blank(l2, (tz - (tz >> 2) * 4) * 4 + tx - (tx >> 2) * 4, z || y);
  }
  blank(B, k, hide) {
    hide = hide ? 1 : 0; if (B.hidden[k] === hide) return; B.hidden[k] = hide; for (const m of B.meshes) { const R = m.userData.ranges, s = R[k * 3 + 1], n = R[k * 3 + 2]; if (!n) continue; const I = m.geometry.index; if (hide) I.array.fill(0, s, s + n); else I.array.set(m.userData.orig.subarray(s, s + n), s); I.addUpdateRange(s, n); I.needsUpdate = true; }
    if (B.trees) { const s = B.treeRanges[k * 2], n = B.treeRanges[k * 2 + 1], A = B.trees.geometry.attributes.iPos, o = B.trees.userData.scale; if (n) { for (let q = s; q < s + n; q++) A.array[q * 4 + 3] = hide ? 0 : o[q * 4 + 3]; A.addUpdateRange(s * 4, n * 4); A.needsUpdate = true; } }
    let all = 1; for (let q = 0; q < B.n * B.n; q++) all &= B.hidden[q]; B.group.visible = !all;
  }
  drop(B) {
    this.blocks.delete(B.key); const live = B.live; B.live = false; if (live) this.cover(B); this.scene.remove(B.group); for (const m of B.meshes) { m.geometry.dispose(); m.userData.orig = null; if (m.name.startsWith('ground')) { m.material.userData.splat.gfxSplat.value.dispose(); this.pool.push(m.material); } }
    if (B.trees) { const g = B.trees.geometry; g.deleteAttribute('position'); g.deleteAttribute('normal'); g.deleteAttribute('uv'); g.index = null; g.dispose(); } if (B.l === 0) { const k = B.i + ',' + B.j; this.flora.removeTile(k); this.props.removeZebra(k); } for (const k of B.propKeys || []) { const o = this.active.get(k); if (o && --o.n <= 0) { this.active.delete(k); this.props.removeTile(k); } } this.stats.disposed++;
  }

  update(cam, dt = 1 / 60, vel, boost = 0) {
    const t0 = performance.now(), q = this.q; if (!this.flora) return; if (vel) { this.vel.x = vel.x; this.vel.z = vel.z; } const c = this.gfx.camera; c.getWorldDirection(this.dir); this.terrain.cull(cam, this.dir, c); const dl = Math.hypot(this.dir.x, this.dir.z) || 1; this.dir.x /= dl; this.dir.z /= dl;
    const sp = Math.hypot(this.vel.x, this.vel.z), k = Math.min(3.2, 340 / Math.max(sp, 1)), ax = cam.x + this.vel.x * k, az = cam.z + this.vel.z * k; this.scan += dt;
    if (this.scan > .15 || Math.hypot(cam.x - this.sx, cam.z - this.sz) > 25) {
      this.scan = 0; this.sx = cam.x; this.sz = cam.z; this.setStartEdits(); this.list = this.want(cam.x, cam.z, ax, az); let nr = 0; const max = Math.max(2, (this.workers.length || 1) * 2); let fl = this.pending.size - this.ready.length; for (const w of this.list) { if (fl >= max || this.ready.length > 8) break; if (this.blocks.has(w.key) || this.pending.has(w.key)) continue; this.request(w); fl++; if (++nr > 1) { this.scan = .14; break; } }
      for (const B of [...this.blocks.values()]) { const S = B.n * T, d = Math.min(rectDist(cam.x, cam.z, B.i * S, B.j * S, S), rectDist(ax, az, B.i * S, B.j * S, S)); if (d > q.r[B.l] * 1.12 + 70) this.drop(B); } if (this.ready.length > 1) { const pr = new Map(this.list.map((w, i) => [w.key, i])); this.ready = this.ready.filter(r => { if (pr.has(r.key)) return true; this.pending.delete(r.key); return false; }); this.ready.sort((a, b) => pr.get(a.key) - pr.get(b.key)); }
    }
    if (this.cur && !this.blocks.has(this.cur.key)) this.cur = null; let bytes = 0; const cap = boost || q.upload, lim = boost ? 50 : 1.4;
    if (this.cur && !this.cur.queue.length) { this.finish(this.cur); this.cur = null; } while (bytes < cap && performance.now() - t0 < lim) { if (!this.cur) { const r = this.ready.shift(); if (!r) break; this.cur = this.begin(r); } if (this.cur.queue.length) bytes += this.step(this.cur); if (!this.cur.queue.length) { if (this.cur.meshes.length && !boost) break; this.finishing = this.cur; break; } } this.stats.uploadBytes += bytes;
    this.flora.update(cam, this.dir, vel); this.flora.updateGrass(cam, this.city, boost ? 2000 : 14); this.props.update(cam, dt); this.terrain.update(cam); this.landmarks.update(cam, dt); this.details?.update(cam, dt); const lake = this.terrain.lakeNear(cam.x, cam.z); this.lake = lake; const ms = performance.now() - t0; this.stats.last = ms; if (!boost) this.stats.worst = Math.max(this.stats.worst, ms);
  }
  /** called by the main loop: true when a lake was made the mirror plane this frame */
  reflection(gfx = this.gfx) { if (!this.lake) return false; gfx.setReflectionPlane(this.lake.y, null, { water: true }); return true; }
  /** loads everything needed for a full view at (x,z) and resolves when it is ready to draw */
  async teleport(x, z, onProgress = () => { }) {
    const e = ++this.epoch, y = this.city.height(x, z) + 1.5, p = new THREE.Vector3(x, y, z); this.vel.x = this.vel.z = 0; this.scan = 1e9; const need = this.want(x, z, x, z, .92); const t0 = performance.now();
    for (;;) { if (e !== this.epoch) return; this.update(p, .2, { x: 0, z: 0 }, 6e7); if (this.cur && !this.cur.queue.length) { this.finish(this.cur); this.cur = null; } let n = 0; for (const w of need) if (this.blocks.get(w.key)?.live) n++; onProgress(n / need.length); if (n >= need.length || performance.now() - t0 > 60000) break; await new Promise(r => setTimeout(r, 4)); }
    this.flora.last[0] = 1e9; this.update(p, .2, { x: 0, z: 0 }, 1);
  }
  get info() { const n = [0, 0, 0]; for (const b of this.blocks.values()) if (b.live) n[b.l]++; return { tiles: n, pending: this.pending.size, ready: this.ready.length, ...this.stats }; }
  dispose() { for (const b of [...this.blocks.values()]) this.drop(b); for (const w of this.workers) w.terminate(); this.flora?.dispose(); this.props?.dispose(); this.terrain?.dispose(); this.landmarks?.dispose(); this.details?.dispose(); for (const m of this.pool) m.dispose(); this.pool.length = 0; }
}
