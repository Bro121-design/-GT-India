// Landmarks from landmarks.glb at the true positions listed in landmarks.json. The mapped buildings beneath are hidden through city.addEdit.
import * as THREE from 'three';
import { loadGLB, variant, merge } from './props.js';
import { InstSet } from './flora.js';
import { bay } from './shops.js';
import { Mesh } from './geom.js';

const PLAIN = { vcol: [.7, 0], mosaic: [.45, 0], rock: [.9, 0], hand_steel: [.38, .75], metal: [.42, .8], enamel: [.3, .1], paint_red: [.5, 0], sign_white: [.45, 0], sign_blue: [.45, 0] };
export class Landmarks {
  constructor(gfx, city, props, bld) { this.gfx = gfx; this.bld = bld; this.city = city; this.props = props; this.items = []; this.rows = []; this.mats = {}; this.clock = 0; this.last = [1e9, 0]; }
  async load(base) {
    const r = await fetch(base + 'landmarks.json').then(r => r.ok ? r.json() : null).catch(() => null); if (!r) return; const root = await loadGLB(base + 'landmarks.glb'); if (!root) return; root.updateWorldMatrix(true, true);
    for (const L of r.landmarks) { const n = root.getObjectByName(L.node); if (!n) continue; for (const e of L.edits || []) this.city.addEdit(e); if (L.instances) this.repeat(L, n); else this.place(L, n, root); }
  }
  material(m) {
    if (this.mats[m.name]) return this.mats[m.name]; const M = this.gfx.mats, P = this.props; let o; const k = m.name;
    if (k === 'buildingConcrete') o = P.conc; else if (k === 'buildingPlaster') o = P.plaster; else if (k === 'water') o = M.water; else if (k === 'lamp_glow') o = M.lampGlow; else if (k === 'glass' && M.glass) o = M.glass; else if (M[k] && k !== 'metal') o = variant(M[k], { name: '-lm' });
    else if (k === 'water_jet') { o = new THREE.MeshStandardMaterial({ color: 0xdfe8ee, transparent: true, opacity: .42, roughness: .25, depthWrite: false, side: THREE.DoubleSide }); }
    else { const p = PLAIN[k] || [m.roughness ?? .7, m.metalness ?? 0]; o = new THREE.MeshStandardMaterial({ color: m.color.clone(), vertexColors: true, roughness: p[0], metalness: p[1], map: m.map || null, side: m.side }); }
    if (!o.name) o.name = k; return this.mats[k] = o;
  }
  /** primitives of a node merged per material, in the node's own frame */
  collect(n, skip) {
    const inv = n.matrixWorld.clone().invert(), by = new Map(); const walk = o => { if (o !== n && skip && skip.has(o.name)) return; if (o.isMesh) { let l = by.get(o.material.name); if (!l) by.set(o.material.name, l = { m: o.material, a: [] }); l.a.push({ g: o.geometry.clone().applyMatrix4(inv.clone().multiply(o.matrixWorld)), col: null }); } o.children.forEach(walk); }; walk(n);
    return [...by.values()].map(({ m, a }) => ({ geometry: merge(a), material: this.material(m), src: m.name }));
  }
  mesh(p) { const m = new THREE.Mesh(p.geometry, p.material); m.castShadow = !/water|glow/.test(p.src); m.receiveShadow = true; m.name = 'landmark'; return m; }
  place(L, n, root) {
    const g = new THREE.Group(); g.name = L.id; let y = this.city.height(L.x, L.z); if (L.in_water) y = this.city.height(L.x + 26, L.z) ; g.position.set(L.x, y, L.z); g.rotation.y = L.heading; for (const p of this.collect(n, new Set([L.rotor]))) g.add(this.mesh(p));
    if (L.rotor) { const v = root.getObjectByName(L.rotor); if (v) { const w = this.rotor = new THREE.Group(); for (const p of this.collect(v)) w.add(this.mesh(p)); const q = new THREE.Vector3().setFromMatrixPosition(v.matrixWorld).applyMatrix4(n.matrixWorld.clone().invert()); w.position.copy(q); g.add(w); } }
    this.gfx.scene.add(g); g.updateMatrixWorld(true); const R = Math.hypot(...L.footprint) / 2; this.items.push({ obj: g, x: L.x, z: L.z, R, far: 1200 + L.height * 60 + R * 6, id: L.id });
  }
  repeat(L, n) {
    const parts = this.collect(n); if (L.id.startsWith('s17_block')) for (const p of parts) if (p.src === 'glass' || p.src === 'sign_white') p.material = (this.bays ||= {})[p.src] ||= bay(p.material, p.src === 'glass' ? 'glass' : 'sign'); const S = new InstSet(this.gfx.scene, parts, L.instances.length, { name: L.id }), P = L.instances, H = new Float32Array(P.length); for (let i = 0; i < P.length; i++) H[i] = this.city.height(P[i][0], P[i][1]);
    // each row stands on one level: a terrace of bays must not step
    if (L.id === 's17_block_module') this.rowEdits = L.edits; if (L.id.startsWith('s17_block') && this.rowEdits) { for (const e of this.rowEdits) { let h = 1e9; const c = Math.cos(e.yaw), s = Math.sin(e.yaw), on = p => { const dx = p[0] - e.x, dz = p[1] - e.z; return Math.abs(dx * c - dz * s) < e.hx + 4 && Math.abs(dx * s + dz * c) < e.hz + 3; }; P.forEach((p, i) => { if (on(p)) h = Math.min(h, H[i]); }); P.forEach((p, i) => { if (on(p)) H[i] = Math.min(H[i], h + .5); }); } }
    let far = null; if (L.height > 8) { const m = new Mesh({ aFacade: 4, aInfo: 2 }, 32), [w, d] = L.footprint, h = L.height - 1.2; const side = (x0, z0, x1, z1, nx, nz, len) => { const a = m.v(x0, -1, z0, nx, 0, nz, 0, 0, 4, .3, len, h), b = m.v(x1, -1, z1, nx, 0, nz, len, 0, 4, .3, len, h), c = m.v(x1, h, z1, nx, 0, nz, len, h, 4, .3, len, h), e = m.v(x0, h, z0, nx, 0, nz, 0, h, 4, .3, len, h); m.q(a, b, c, e); }; if (w > 2) { side(w / 2, -d / 2, -w / 2, -d / 2, 0, -1, w); side(-w / 2, d / 2, w / 2, d / 2, 0, 1, w); const t = [[-1, 1], [1, 1], [1, -1], [-1, -1]].map(([a, b]) => m.v(a * w / 2, h, b * d / 2, 0, 1, 0, 0, h, 4, .3, w, h)); m.q(t[0], t[1], t[2], t[3]); const f = m.finish(), g = new THREE.BufferGeometry(); for (const k in f.attrs) g.setAttribute(k, new THREE.BufferAttribute(f.attrs[k].a, f.attrs[k].s, !!f.attrs[k].n)); g.setIndex(new THREE.BufferAttribute(f.index, 1)); far = new InstSet(this.gfx.scene, [{ geometry: g, material: this.bld }], P.length, { name: L.id + '-far' }); } }
    this.rows.push({ S, far, P, H, near: L.height > 8 ? 380 : 260, max: L.height > 8 ? 4000 : 260 });
  }
  update(cam, dt) {
    this.clock += dt; if (this.rotor) this.rotor.rotation.y = Math.sin(this.clock * .11) * .5 + Math.sin(this.clock * .043) * .7; if (Math.hypot(cam.x - this.last[0], cam.z - this.last[1]) < 15) return; this.last[0] = cam.x; this.last[1] = cam.z;
    for (const i of this.items) i.obj.visible = Math.hypot(cam.x - i.x, cam.z - i.z) - i.R < i.far;
    for (const r of this.rows) { r.S.begin(); r.far?.begin(); r.P.forEach((p, i) => { const d = Math.hypot(p[0] - cam.x, p[1] - cam.z), S = d < r.near ? r.S : d < r.max ? r.far : null; if (S) S.add(p[0], r.H[i], p[1], Math.cos(p[2]), Math.sin(p[2]), p[3], 1, 1, 1, 1, p[4]); }); r.S.end(); r.far?.end(); }
  }
  dispose() { for (const i of this.items) { this.gfx.scene.remove(i.obj); i.obj.traverse(o => o.geometry?.dispose()); } for (const r of this.rows) { r.S.dispose(); r.far?.dispose(); } }
}
