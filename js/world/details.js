// The small things that make the city feel lived in: stalls, bicycles, bins, people, leaves in the gutter, boats on the lake, birds.
// Everything shares one 512 x 512 atlas and two materials. The surroundings are cut into cells of 62.5 m; each cell is worked out once
// (details_place.js), written into one vertex buffer a little per frame, and then costs one draw call for what stands and one for what lies flat.
// Boats, ducks and birds are two more meshes that move in the vertex shader. A steady frame does no work beyond picking visible cells.
import * as THREE from 'three';
import { loadGLB } from './props.js';
import { Placer, CELL, STRIDE, TINTS, hash } from './details_place.js';

// near: full models up to here, far: light models up to here, flat: decals. solid / decal: most cells drawn at once. shade: cells that throw shadows.
// tris: ceiling for everything together; the nearest cells get it first. fleetTris / fleetMax: the same for full boats and for the whole lake
export const DETAIL_TIERS = {
  low: { near: 16, far: 62, flat: 34, solid: 7, decal: 4, shade: 0, boat: 110, fleet: 700, fleetTris: 4500, fleetMax: 14000, tris: 23500, ms: .45 },
  medium: { near: 34, far: 92, flat: 58, solid: 7, decal: 5, shade: 2, boat: 170, fleet: 900, fleetTris: 11000, fleetMax: 26000, tris: 43000, ms: .6 },
  high: { near: 62, far: 160, flat: 95, solid: 12, decal: 8, shade: 2, boat: 280, fleet: 900, fleetTris: 30000, fleetMax: 45000, tris: 82000, ms: .8 },
};
DETAIL_TIERS.ultra = { ...DETAIL_TIERS.high, near: 90 };
const BIG = /^(booth|ticket|elecbox|hoard.|bench|cow|planter|bin2?|postbox|tap|chevron|fingerpost)$/, LEAN = 1.6;
const MOVE_PARS = '#include <common>\nattribute float aId; uniform highp sampler2D uMove; mat3 mvR; vec3 mvP;';
const MOVE = `{ int id=int(aId+.5); vec4 a=texelFetch(uMove,ivec2(0,id),0), b=texelFetch(uMove,ivec2(1,id),0); float t=gfxG[1].w, an=b.y+b.z*t, yw=a.w, ro=0., pt=0.; mvP=position; vec3 o=a.xyz;
  if(b.x>1.){ o.xz+=b.x*vec2(cos(an),sin(an)); float s=sign(b.z); yw=atan(sin(an)*s,-cos(an)*s); }
  if(b.w>.5&&b.w<1.5){ if(b.x<1.) yw+=.045*sin(t*.42+b.y); ro=.030*sin(t*.93+b.y*3.); pt=.018*sin(t*.71+b.y*5.); o.y+=.035*sin(t*1.13+b.y*2.); }
  else if(b.w>1.5&&b.w<2.5) o.y+=.012*sin(t*2.3+b.y*9.);
  else if(b.w>2.5){ ro=-.32*sign(b.z); float f=b.w>3.5?sin(t*17.+b.y*7.)*.75*smoothstep(-.35,.25,sin(t*.9+b.y*3.))+.18:.16+.05*sin(t*1.4+b.y*4.); mvP.y+=abs(mvP.x)*f; o.y+=(b.w>3.5?1.2:3.5)*sin(t*.23+b.y*2.); }
  float c=cos(yw),s=sin(yw),cr=cos(ro),sr=sin(ro),cp=cos(pt),sp=sin(pt); mvR=mat3(c,0.,-s,0.,1.,0.,s,0.,c)*mat3(1.,0.,0.,0.,cp,sp,0.,-sp,cp)*mat3(cr,sr,0.,-sr,cr,0.,0.,0.,1.); mvP=mvR*mvP+o; objectNormal=mvR*objectNormal; }`;

export class Details {
  constructor(gfx, city) { this.gfx = gfx; this.city = city; this.scene = gfx.scene; this.cells = new Map(); this.list = []; this.pool = []; this.jobs = []; this.gen = null; this.job = null; this.last = [1e9, 1e9]; this.lastFleet = [1e9, 1e9]; this.q = DETAIL_TIERS[gfx.quality] || DETAIL_TIERS.high; this.dir = new THREE.Vector3(); this.h = {}; this.stats = { ms: 0, worst: 0, step: 0, built: 0 }; this.loadT = -1e9; this.ready = false; }
  async load(base) {
    const root = await loadGLB(base + 'details.glb'); let src = null; root?.traverse(o => { if (o.isMesh) src = o; }); if (!src) return; const g = src.geometry, A = g.attributes, n = A.position.count, map = src.material.map; map.anisotropy = Math.min(4, this.gfx.renderer.capabilities.getMaxAnisotropy());
    // templates: plain arrays, shared by all copies
    const T = this.T = { p: new Float32Array(n * 3), n: new Int8Array(n * 3), c: new Uint8Array(n * 4), u: new Uint16Array(n * 2), i: g.index.array.slice() }; const lin = c => Math.round(255 * c ** 2.2); for (let i = 0; i < n; i++) { T.p[3 * i] = A.position.getX(i); T.p[3 * i + 1] = A.position.getY(i); T.p[3 * i + 2] = A.position.getZ(i); T.n[3 * i] = Math.round(A.normal.getX(i) * 127); T.n[3 * i + 1] = Math.round(A.normal.getY(i) * 127); T.n[3 * i + 2] = Math.round(A.normal.getZ(i) * 127); T.c[4 * i] = lin(A.color.getX(i)); T.c[4 * i + 1] = lin(A.color.getY(i)); T.c[4 * i + 2] = lin(A.color.getZ(i)); T.c[4 * i + 3] = Math.round(A.color.getW(i) * 255); T.u[2 * i] = Math.round(A.uv.getX(i) * 65535); T.u[2 * i + 1] = Math.round(A.uv.getY(i) * 65535); }
    this.ids = {}; this.parts = src.userData.parts.map(([name, v, nv, i, ni, k], id) => { this.ids[name] = id; for (let q = v; q < v + nv; q++) for (let e = 0; e < 3; e++) T.p[3 * q + e] *= k; return { name, v, nv, i, ni, flat: name.startsWith('d_'), big: BIG.test(name), low: null }; }); for (const p of this.parts) p.low = this.parts[this.ids[p.name + '_1']] || null; g.dispose();
    this.tint = TINTS.map(h => { const c = new THREE.Color(h); return [c.r, c.g, c.b]; }); this.materials(map); this.placer = new Placer(this.city); this.fleet(); this.flock(); this.warm(); this.ready = true;
  }
  materials(map) {
    const glow = s => { s.fragmentShader = s.fragmentShader.replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n { vec2 q=vMapUv*512.; if(q.x>500.&&q.y>500.) totalEmissiveRadiance+=vec3(1.,.72,.42)*(.25+11.*gNight); else if(q.y<224.) totalEmissiveRadiance+=diffuseColor.rgb*.16*gNight; }'); };
    const mk = move => { const m = new THREE.MeshStandardMaterial({ map, vertexColors: true, alphaTest: .4, roughness: .72, metalness: 0 }); m.name = move ? 'details-move' : 'details'; m.onBeforeCompile = s => { glow(s); if (!move) return; s.uniforms.uMove = m.userData.move; s.vertexShader = s.vertexShader.replace('#include <common>', MOVE_PARS).replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n' + MOVE).replace('#include <begin_vertex>', 'vec3 transformed=mvP;'); }; m.customProgramCacheKey = () => 'world-details' + (move ? '-move' : ''); return m; };
    this.solid = mk(false); this.boatMat = mk(true); this.birdMat = mk(true);
    const f = this.flat = this.gfx.materials.surface({ name: 'detailFlat', bias: 'over2', keepMap: true, refl: true, std: { map, vertexColors: true, transparent: true, depthWrite: false }, body: '{ sAlb=diffuseColor.rgb; sRough=.88; sAO=1.; gfxWetten(sAlb,sRough,sN,N,W,.6,.5,sPud); sReflMask=max(sPud,gWet*.7); }' }); f.blending = THREE.CustomBlending; f.blendSrc = THREE.SrcAlphaFactor; f.blendDst = THREE.OneMinusSrcAlphaFactor; f.blendSrcAlpha = THREE.ZeroFactor; f.blendDstAlpha = THREE.OneFactor;      // destination alpha carries the ambient share for the AO pass
  }

  // ---- buffers
  buffers(nv, ni, id) { const g = new THREE.BufferGeometry(), a = (k, A, s, n) => { const b = new THREE.BufferAttribute(A, s, n); b.setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, b); }; a('position', new Float32Array(nv * 3), 3, false); a('normal', new Int8Array(nv * 4), 4, true); a('color', new Uint8Array(nv * 4), 4, true); a('uv', new Uint16Array(nv * 2), 2, true); if (id) a('aId', new Uint8Array(nv * 4), 4, false); g.setIndex(new THREE.BufferAttribute(new Uint16Array(ni), 1)); g.index.setUsage(THREE.DynamicDrawUsage); g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1); return g; }
  take(nv, ni, flat) {                                                    // smallest free buffer that fits, or a new one: after a few minutes nothing is allocated any more
    let b = -1; for (let i = 0; i < this.pool.length; i++) { const p = this.pool[i], g = p.geometry; if (p.userData.flat === flat && g.attributes.position.count >= nv && g.index.count >= ni && (b < 0 || g.attributes.position.count < this.pool[b].geometry.attributes.position.count)) b = i; }
    if (b >= 0) { const m = this.pool[b]; this.pool[b] = this.pool[this.pool.length - 1]; this.pool.pop(); return m; }
    const up = (v, s) => Math.ceil(v / s) * s, m = new THREE.Mesh(this.buffers(flat ? up(nv, 256) : up(nv, 3072), flat ? up(ni, 384) : up(ni, 4608)), flat ? this.flat : this.solid); m.userData.flat = flat; m.name = flat ? 'details-flat' : 'details'; m.matrixAutoUpdate = false; m.matrixWorldAutoUpdate = false; m.receiveShadow = true; m.renderOrder = flat ? 4 : 0; m.layers.set(this.gfx.LAYER_NO_REFLECT ?? 1); m.visible = false; this.scene.add(m); return m;
  }
  /** copies one part into the buffers: turned, scaled, leaning with the ground, tinted */
  stamp(g, part, o, x, y, z, yaw, sx, sz, ta, tb, alpha, gx = 0, gz = 0, id = -1) {
    const T = this.T, P = g.attributes.position.array, N = g.attributes.normal.array, C = g.attributes.color.array, U = g.attributes.uv.array, I = g.index.array, D = id >= 0 ? g.attributes.aId.array : null, c = Math.cos(yaw), s = Math.sin(yaw), A = this.tint[ta] || this.tint[0], B = this.tint[tb] || this.tint[0]; let v = o.v;
    for (let k = part.v, e = k + part.nv; k < e; k++, v++) { const px = T.p[3 * k] * sx, pz = T.p[3 * k + 2] * sz, X = px * c + pz * s, Z = pz * c - px * s, nx = T.n[3 * k], nz = T.n[3 * k + 2], q = T.c[4 * k + 3]; P[3 * v] = x + X; P[3 * v + 1] = y + T.p[3 * k + 1] * sx + X * gx + Z * gz; P[3 * v + 2] = z + Z; N[4 * v] = nx * c + nz * s; N[4 * v + 1] = T.n[3 * k + 1]; N[4 * v + 2] = nz * c - nx * s; const t = q > 210 ? null : q > 120 ? A : B; C[4 * v] = t ? T.c[4 * k] * t[0] : T.c[4 * k]; C[4 * v + 1] = t ? T.c[4 * k + 1] * t[1] : T.c[4 * k + 1]; C[4 * v + 2] = t ? T.c[4 * k + 2] * t[2] : T.c[4 * k + 2]; C[4 * v + 3] = alpha; U[2 * v] = T.u[2 * k]; U[2 * v + 1] = T.u[2 * k + 1]; if (D) D[4 * v] = id; }
    const i0 = part.i, ni = part.ni; let i = o.i; for (let k = 0; k < ni; k++) I[i++] = T.i[i0 + k] + o.v; o.v = v; o.i = i;
  }
  push(m, nv, ni) { const g = m.geometry; for (const k in g.attributes) { const a = g.attributes[k]; a.clearUpdateRanges(); a.addUpdateRange(0, nv * a.itemSize); a.needsUpdate = true; } g.index.clearUpdateRanges(); g.index.addUpdateRange(0, ni); g.index.needsUpdate = true; }

  // ---- cells
  *build(cell) {
    const R = [], S = []; yield* this.placer.cell(cell.cx, cell.cz, this.ids, R, S); const n = R.length / STRIDE, P = this.parts; let nv = 0, i1 = 0, ib = 0, i0 = 0, is = 0, fv = 0, fi = 0, k; const ox = (cell.cx + .5) * CELL, oz = (cell.cz + .5) * CELL;
    for (k = 0; k < n; k++) { const p = P[R[k * STRIDE]]; if (p.flat) { fv += p.nv; fi += p.ni; } else { nv += p.nv; if (p.low) { nv += p.low.nv; i1 += p.low.ni; i0 += p.ni; } else if (p.big) ib += p.ni; else is += p.ni; } } if (nv > 65000) console.warn('details: cell too full', nv); yield;
    // index order: light models | large things | full models | small things. far = the first two, near = the last three
    const A = nv ? this.take(nv, i1 + ib + i0 + is, false) : null, F = fv ? this.take(fv, fi, true) : null, o = { v: 0, i: 0 }, f = { v: 0, i: 0 }; cell.solid = A; cell.flat = F; const at = [0, i1, i1 + ib, i1 + ib + i0]; let y0 = 1e9, y1 = -1e9, r2 = 0; yield;
    for (k = 0; k < n; k++) {
      const q = k * STRIDE, p = P[R[q]], x = R[q + 1], y = R[q + 2], z = R[q + 3], a = R[q + 7]; this.city.height(x, z, this.h); const gx = this.h.dx, gz = this.h.dz; r2 = Math.max(r2, Math.hypot(x - ox, z - oz)); y0 = Math.min(y0, y); y1 = Math.max(y1, y); const put = (g, w, t, s) => { t.i = s === undefined ? t.i : at[s]; this.stamp(g, w, t, x - ox, y, z - oz, R[q + 4], R[q + 5], R[q + 6], a, R[q + 8], a < 0 ? Math.round(-a * 255) : 255, gx, gz); if (s !== undefined) at[s] = t.i; };
      if (p.flat) put(F.geometry, p, f); else if (p.low) { put(A.geometry, p.low, o, 0); yield; put(A.geometry, p, o, 2); } else put(A.geometry, p, o, p.big ? 1 : 3); if (k % (p.flat ? 6 : 1) === 0) yield;
    }
    cell.a = i1; cell.b = i1 + ib; cell.c = i1 + ib + i0 + is; cell.r = r2 + 5; cell.y = (y0 + y1) / 2 + 1; for (const [m, v, i] of [[A, nv, cell.c], [F, fv, fi]]) if (m) { const s = m.geometry.boundingSphere; s.center.set(0, cell.y, 0); s.radius = Math.hypot(cell.r, (y1 - y0) / 2 + 5); m.position.set(ox, 0, oz); m.updateMatrix(); m.matrixWorld.copy(m.matrix); m.geometry.setDrawRange(0, i); this.push(m, v, i); yield; }
    // the large things stop a car: added once to the decoded tile
    for (let i = 0; i < S.length; i += 3) { const t = this.city.tileNow(Math.floor(S[i] / 250), Math.floor(S[i + 1] / 250)); if (!t?.extra) continue; const D = t.detailCells ||= new Set(), key = cell.key; if (i === 0 && D.has(key)) break; D.add(key); t.extra.push({ x: S[i], z: S[i + 1], r: S[i + 2] }); }
    cell.live = true; this.stats.built++;
  }
  drop(c) { for (const m of [c.solid, c.flat]) if (m) { m.visible = false; m.castShadow = false; this.pool.push(m); } c.solid = c.flat = null; c.live = false; this.cells.delete(c.key); if (this.job === c) { this.job = null; this.gen = null; } }
  dist(c, x, z) { const a = c.cx * CELL, b = c.cz * CELL; return Math.hypot(Math.max(a - x, 0, x - a - CELL), Math.max(b - z, 0, z - b - CELL)); }
  /** which cells belong around the camera: once each 15 m */
  gather(x, z) {
    const q = this.q, R = q.far + 24, c0 = Math.floor((x - R) / CELL), c1 = Math.floor((x + R) / CELL), d0 = Math.floor((z - R) / CELL), d1 = Math.floor((z + R) / CELL); for (const c of this.cells.values()) if (this.dist(c, x, z) > R + 30) this.drop(c);
    for (let j = d0; j <= d1; j++) for (let i = c0; i <= c1; i++) { const key = i + ',' + j; if (this.cells.has(key)) continue; const c = { key, cx: i, cz: j, solid: null, flat: null, live: false, d: 0, a: 0, b: 0, c: 0, r: 40, y: 0 }; if (this.dist(c, x, z) > R) continue; this.cells.set(key, c); }
    this.list.length = 0; this.jobs.length = 0; for (const c of this.cells.values()) { c.d = this.dist(c, x, z); if (c.live) this.list.push(c); else if (c !== this.job) this.jobs.push(c); } this.list.sort((a, b) => a.d - b.d); this.jobs.sort((a, b) => b.d - a.d);
  }
  next() { for (let i = this.jobs.length - 1; i >= 0; i--) { const c = this.jobs[i]; let ok = true; this.placer.tiles(c.cx, c.cz, (a, b) => { if (!this.city.tileNow(a, b)) { ok = false; if (this.asked !== a * 1000 + b) { this.asked = a * 1000 + b; this.city.tile(a, b); } } }); if (!ok) continue; this.jobs.splice(i, 1); this.job = c; this.gen = this.build(c); return true; } return false; }

  update(cam, dt = 1 / 60, time = 0, night = this.gfx.night || 0) {
    if (!this.ready) return; const t0 = performance.now(), q = this.q, load = dt >= .19, x = cam.x, z = cam.z; if (load) this.loadT = t0; else if (t0 - this.loadT < 500 && Math.hypot(x - this.last[0], z - this.last[1]) > 40) return;      // while a teleport loads, the old camera has no say
    if (Math.hypot(x - this.last[0], z - this.last[1]) > 15) { this.last[0] = x; this.last[1] = z; this.gather(x, z); this.birds(x, z); }
    const lim = t0 + (load ? 8 : q.ms); if (!this.gen && this.jobs.length && (load || (this.tick = (this.tick | 0) + 1) % 4 === 0)) this.next();                 // while the world loads there is time
    if (this.gen) { let t = performance.now(); while (t < lim) { const r = this.gen.next(), n = performance.now(); if (n - t > this.stats.step) this.stats.step = n - t; t = n; if (r.done) { this.list.push(this.job); this.job.d = this.dist(this.job, x, z); this.job = null; this.gen = null; if (!load || !this.next()) break; } } }
    this.fleetIndex(x, z); this.show(x, z); this.flockMesh.visible = night < .55; const ms = performance.now() - t0; this.stats.ms = this.stats.ms * .98 + ms * .02; if (!load && ms > this.stats.worst) this.stats.worst = ms; if (this.warmN > 0 && --this.warmN === 0) { for (const m of this.warmM) { this.scene.remove(m); m.geometry.dispose(); } this.warmM = null; }
  }
  /** nearest cells inside the view cone, at most as many as the tier allows */
  show(x, z) {
    const q = this.q, c = this.gfx.camera, d = this.dir; c.getWorldDirection(d); const l = Math.hypot(d.x, d.z) || 1, fx = d.x / l, fz = d.z / l, a = Math.atan(Math.tan(c.fov * Math.PI / 360) * c.aspect) + .06, cs = Math.cos(a), sn = Math.sin(a), wide = a > 1.4 || Math.abs(d.y) > .6; let ns = 0, nf = 0, nc = 0, left = q.tris - 1400 - (this.fleetMesh?.visible ? this.fleetMesh.geometry.drawRange.count / 3 : 0); const L = this.list;
    for (let i = 0; i < L.length; i++) {
      const e = L[i]; if (!e.live) continue; const ex = (e.cx + .5) * CELL - x, ez = (e.cz + .5) * CELL - z, r = e.r, along = ex * fx + ez * fz, side = Math.abs(ex * fz - ez * fx), see = wide || (along * sn - side * cs > -r && along > -r), D = e.now = this.dist(e, x, z);
      const m = e.solid; if (m) { m.castShadow = false; m.visible = see && ns < q.solid && (D < q.near || (D < q.far && e.b > 0)); if (m.visible) { ns++; left -= e.b / 3; } }
      const f = e.flat; if (f) { f.visible = see && D < q.flat && nf < q.decal; if (f.visible) nf++; }
    }
    for (let i = 0; i < L.length; i++) {                                    // what is left over goes to the full models of the nearest cells, then to their shadows
      const e = L[i], m = e.solid; if (!e.live || !m || !m.visible) continue; const more = (e.c - e.a - e.b) / 3, near = e.now < q.near && left >= more, i0 = near ? e.a : 0, i1 = near ? e.c : e.b; if (near) { left -= more; if (nc < q.shade && left >= (e.c - e.a)) { nc++; left -= e.c - e.a; m.castShadow = true; } }
      if (i1 === i0) m.visible = false; else if (m.geometry.drawRange.start !== i0 || m.geometry.drawRange.count !== i1 - i0) m.geometry.setDrawRange(i0, i1 - i0);
    }
  }
  setQuality(name) { const q = DETAIL_TIERS[name]; if (!q || q === this.q) return; this.q = q; this.last[0] = this.lastFleet[0] = 1e9; this.loadT = -1e9; }

  // ---- boats, ducks and birds: positions sit in a small texture, the shader moves them
  mover(n, mat) { const t = new THREE.DataTexture(new Float32Array(n * 8), 2, n, THREE.RGBAFormat, THREE.FloatType); t.needsUpdate = true; mat.userData.move = { value: t }; return t; }
  fleet() {
    if (!this.placer.lake) return; const L = this.placer.lakeSpots(), P = this.parts, id = n => P[this.ids[n]], all = [...L.still.map(s => ({ p: id(s[0]), x: s[1], y: L.y + s[2], z: s[3], yaw: s[4], r: 0, a: s[5] || 0, b: s[6] || 0, k: 0 })), ...L.boats.map(b => ({ p: id(b[0]), x: b[1], y: L.y, z: b[2], yaw: b[3], r: b[4], a: b[5] || 0, b: b[6] || 0, k: b[0] === 'duck' || b[0] === 'goose' ? 2 : 1 }))].filter(e => e.p).slice(0, 250);
    let nv = 0, ni = 0; for (const e of all) { nv += e.p.nv + (e.p.low ? e.p.low.nv : 0); ni += e.p.ni + (e.p.low ? e.p.low.ni : 0); } const g = this.buffers(nv, ni, true); if (nv > 65535) { g.setIndex(new THREE.BufferAttribute(new Uint32Array(ni), 1)); g.index.setUsage(THREE.DynamicDrawUsage); } const o = { v: 0, i: 0 }, tex = this.mover(all.length, this.boatMat), M = tex.image.data, cx = this.fx = 3300, cz = this.fz = -1150;
    all.forEach((e, i) => { const h = hash(e.x * 10, e.z * 10, 77), a = 8 * i; M[a] = e.x - cx; M[a + 1] = e.y; M[a + 2] = e.z - cz; M[a + 3] = e.yaw; M[a + 4] = e.r; M[a + 5] = h * 6.28; M[a + 6] = e.r > 1 ? (e.k === 2 ? .28 : .55) / e.r * (h < .5 ? -1 : 1) : 0; M[a + 7] = e.k; e.i0 = o.i; this.stamp(g, e.p, o, 0, 0, 0, 0, 1, 1, e.a, e.b, 255, 0, 0, i); e.n0 = o.i - e.i0; if (e.p.low) { e.i1 = o.i; this.stamp(g, e.p.low, o, 0, 0, 0, 0, 1, 1, e.a, e.b, 255, 0, 0, i); e.n1 = o.i - e.i1; } else { e.i1 = e.i0; e.n1 = e.n0; } e.R = e.k === 2 ? 160 : e.p.name === 'buoy' ? 400 : 5000; });
    this.fleetAll = all; this.fleetSrc = g.index.array.slice(); const m = this.fleetMesh = new THREE.Mesh(g, this.boatMat); m.name = 'boats'; m.position.set(cx, 0, cz); m.updateMatrix(); m.updateMatrixWorld(); m.matrixAutoUpdate = false; m.matrixWorldAutoUpdate = false; m.receiveShadow = true; g.boundingSphere.set(new THREE.Vector3(150, L.y, 0), 1100); m.visible = false; this.scene.add(m);
  }
  fleetIndex(x, z) {
    const m = this.fleetMesh; if (!m || Math.hypot(x - this.lastFleet[0], z - this.lastFleet[1]) < 15) return; this.lastFleet[0] = x; this.lastFleet[1] = z; const q = this.q, S = this.fleetSrc, I = m.geometry.index; let n = 0, x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9; if (Math.hypot(Math.max(2950 - x, 0, x - 4150), Math.max(-1560 - z, 0, z + 640)) < q.fleet) { for (const e of this.fleetAll) e.d = Math.hypot(e.x - x, e.z - z) - e.r; this.fleetAll.sort((a, b) => a.d - b.d); for (const e of this.fleetAll) { const d = e.d; if (n > q.fleetMax * 3) break; if (d > Math.min(e.R, q.fleet)) continue; const near = d < q.boat && n < q.fleetTris * 2, a = near ? e.i0 : e.i1, c = near ? e.n0 : e.n1; for (let k = a; k < a + c; k++) I.array[n++] = S[k]; x0 = Math.min(x0, e.x - e.r); x1 = Math.max(x1, e.x + e.r); z0 = Math.min(z0, e.z - e.r); z1 = Math.max(z1, e.z + e.r); } }
    m.visible = n > 0; if (!n) return; const s = m.geometry.boundingSphere; s.center.set((x0 + x1) / 2 - this.fx, s.center.y, (z0 + z1) / 2 - this.fz); s.radius = Math.hypot(x1 - x0, z1 - z0) / 2 + 6; m.geometry.setDrawRange(0, n); I.clearUpdateRanges(); I.addUpdateRange(0, n); I.needsUpdate = true;
  }
  /** each 420 m square of sky has two kites on a thermal and four pigeons; the nine squares round the camera are kept */
  flock() {
    const K = this.parts[this.ids.kite], G = this.parts[this.ids.pigeon], n = 54, g = this.buffers(n * Math.max(K.nv, G.nv), n * Math.max(K.ni, G.ni), true), o = { v: 0, i: 0 }; this.birdTex = this.mover(n, this.birdMat); for (let i = 0; i < n; i++) { const k = i % 6 < 2; this.stamp(g, k ? K : G, o, 0, 0, 0, 0, k ? 1.15 : 1.2, k ? 1.15 : 1.2, 0, 0, 255, 0, 0, i); } this.birdTri = o.i / n; const m = this.flockMesh = new THREE.Mesh(g, this.birdMat); m.name = 'birds'; m.frustumCulled = false; m.matrixAutoUpdate = false; m.matrixWorldAutoUpdate = false; g.setDrawRange(0, o.i); m.layers.set(this.gfx.LAYER_NO_REFLECT ?? 1); this.scene.add(m);
  }
  birds(x, z) {
    const S = 420, ci = Math.floor(x / S), cj = Math.floor(z / S), key = ci * 1000 + cj, m = this.flockMesh; if (this.birdKey === key) return; this.birdKey = key; const M = this.birdTex.image.data, mod = v => (v % 3 + 3) % 3; m.position.set(ci * S, 0, cj * S); m.updateMatrix(); m.matrixWorld.copy(m.matrix);
    for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) { const a = ci + i, b = cj + j, s = (mod(b) * 3 + mod(a)) * 6; for (let k = 0; k < 6; k++) { const h = hash(a, b, k), u = hash(a, b, k + 9), kite = k < 2, w = 8 * (s + k), hx = hash(a, b, kite ? 21 : 22), hz = hash(a, b, kite ? 23 : 24), X = (a + .1 + .8 * hx) * S, Z = (b + .1 + .8 * hz) * S, r = kite ? 16 + 14 * h : 13 + 3 * h, sg = hash(a, b, kite ? 25 + k : 27) < .5 ? -1 : 1; M[w] = X - ci * S; M[w + 1] = this.city.height(X, Z) + (kite ? 38 + 26 * u : 15 + 2.5 * u); M[w + 2] = Z - cj * S; M[w + 3] = 0; M[w + 4] = r; M[w + 5] = kite ? h * 6.28 : k * .13 + hx * 6.28; M[w + 6] = (kite ? 6.5 : 9) / (kite ? r : 14.5) * sg; M[w + 7] = kite ? 3 : 4; } } this.birdTex.needsUpdate = true;
  }
  /** one empty triangle with each material, so that the shaders are ready before the first stall comes into view */
  warm() { this.warmN = 6; this.warmM = [this.solid, this.flat].map(m => { const g = this.buffers(3, 3); const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.name = 'details-warm'; this.scene.add(o); return o; }); }
  dispose() { for (const c of [...this.cells.values()]) this.drop(c); for (const m of [...this.pool, this.fleetMesh, this.flockMesh, ...(this.warmM || [])]) if (m) { this.scene.remove(m); m.geometry.dispose(); } this.pool.length = 0; }
}
