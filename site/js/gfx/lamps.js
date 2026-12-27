// Night lighting: a capped pool of real per-pixel lamps near the car, a top-down light field for all the others, headlights.
import * as THREE from 'three';
import { TEX, shared, G, L, I, MAX_LAMPS, set4 } from './globals.js';

const MAX_FIELD = 2048;
export class LampPool {
  constructor(renderer, quad) {
    this.r = renderer; this.batches = new Map(); this.max = 4; this.gain = 2.4; this.size = 640; this.res = 512; this.intensity = 34; this.color = [1.0, 0.86, 0.66];
    this.rt = new THREE.WebGLRenderTarget(512, 512, { type: THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false }); TEX.gfxLampTex = { value: shared(this.rt.texture) };
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
    this.aP = new THREE.InstancedBufferAttribute(new Float32Array(MAX_FIELD * 4), 4).setUsage(THREE.DynamicDrawUsage); this.aC = new THREE.InstancedBufferAttribute(new Float32Array(MAX_FIELD * 4), 4).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('aP', this.aP); g.setAttribute('aC', this.aC); g.instanceCount = 0; this.geo = g; this.org = new THREE.Vector4();
    this.mat = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.AddEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneFactor, toneMapped: false, fog: false, uniforms: { o: { value: this.org } },
      vertexShader: 'attribute vec4 aP,aC; uniform vec4 o; varying vec2 v; varying vec4 c; varying float y; void main(){ v=position.xy*aP.w; c=aC; y=aP.y-o.w; vec2 p=(aP.xz+v-o.xy)*o.z; gl_Position=vec4(p*2.-1.,0.,1.); }',
      fragmentShader: 'varying vec2 v; varying vec4 c; varying float y; void main(){ float h2=c.a*c.a; float d2=dot(v,v)+h2; float e=c.a*c.a*c.a/(d2*sqrt(d2)); e=max(0.,e-.008); vec3 k=c.rgb*e; gl_FragColor=vec4(k,(k.r+k.g+k.b)*y); }' });
    this.mesh = new THREE.Mesh(g, this.mat); this.mesh.frustumCulled = false; this.cam = new THREE.Camera();
    this.near = []; for (let i = 0; i <= MAX_LAMPS; i++) this.near.push({ d: 1e9, x: 0, y: 0, z: 0, r: 0, g: 0, b: 0, i: -1 });
    this.poolN = 0; this.pool = new Float64Array(MAX_LAMPS * 8);
  }
  // positions: flat [x,y,z,...] of lamp heads. opts: {color:[r,g,b], intensity (candela-like, 34 = street lamp), height (above ground, 8.5)}
  addBatch(key, positions, opts = {}) { const c = opts.color || this.color, k = opts.intensity ?? this.intensity; this.batches.set(key, { p: positions, r: c[0] * k, g: c[1] * k, b: c[2] * k, h: opts.height || 8.5 }); }
  removeBatch(key) { this.batches.delete(key); }
  clear() { this.batches.clear(); }
  update(focus, night, tNow) {
    night *= this.gain;
    if (night <= 0.01 || !this.batches.size) { G[I.LAMPF * 4 + 3] = 0; G[I.LAMPR * 4 + 1] = 0; this.poolN = 0; return; }
    const N = this.max, near = this.near; for (let i = 0; i <= N; i++) near[i].d = 1e9;
    const half = this.size / 2 + 30, fx = focus.x, fz = focus.z;
    for (const b of this.batches.values()) { const p = b.p; for (let i = 0; i < p.length; i += 3) { const dx = p[i] - fx, dz = p[i + 2] - fz; const d = dx * dx + dz * dz; if (d < near[N].d && d < 14400) { let k = N; const e = near[N]; while (k > 0 && near[k - 1].d > d) { near[k] = near[k - 1]; k--; } near[k] = e; e.d = d; e.x = p[i]; e.y = p[i + 1]; e.z = p[i + 2]; e.r = b.r; e.g = b.g; e.b = b.b; } } }
    const Rm = Math.sqrt(Math.min(near[N].d, 3600)), R0 = Rm * 0.72; let n = 0;
    const w = (d) => { const t = Math.min(1, Math.max(0, (d - R0) / Math.max(Rm - R0, 1e-3))); return 1 - t * t * (3 - 2 * t); };
    if (N > 0) for (let i = 0; i < N; i++) { const e = near[i]; if (e.d > 1e8) break; const k = w(Math.sqrt(e.d)) * night, o = n * 8; this.pool[o] = e.x; this.pool[o + 1] = e.y; this.pool[o + 2] = e.z; this.pool[o + 3] = 34; this.pool[o + 4] = e.r * k; this.pool[o + 5] = e.g * k; this.pool[o + 6] = e.b * k; n++; }
    this.poolN = n; const tx = this.size / this.res, ox = Math.floor((fx - this.size / 2) / tx) * tx, oz = Math.floor((fz - this.size / 2) / tx) * tx; const yr = focus.y;
    let m = 0; const P = this.aP.array, C = this.aC.array;
    for (const b of this.batches.values()) { const p = b.p; for (let i = 0; i < p.length && m < MAX_FIELD; i += 3) { const dx = p[i] - fx, dz = p[i + 2] - fz; if (Math.abs(dx) > half || Math.abs(dz) > half) continue; let k = 1; if (N > 0) { const d = Math.sqrt(dx * dx + dz * dz); if (d < Rm) k = 1 - w(d); } if (k <= 0.002) continue;
      const o = m * 4; P[o] = p[i]; P[o + 1] = p[i + 1]; P[o + 2] = p[i + 2]; P[o + 3] = 34; const q = k / (b.h * b.h); C[o] = b.r * q; C[o + 1] = b.g * q; C[o + 2] = b.b * q; C[o + 3] = b.h; m++; } }
    this.geo.instanceCount = m; this.aP.clearUpdateRanges(); this.aP.addUpdateRange(0, m * 4); this.aP.needsUpdate = true; this.aC.clearUpdateRanges(); this.aC.addUpdateRange(0, m * 4); this.aC.needsUpdate = true;
    this.org.set(ox, oz, 1 / this.size, yr); const r = this.r; r.setRenderTarget(this.rt); r.setClearColor(0, 0); r.clear(true, false, false); if (m) { const ac = r.autoClear; r.autoClear = false; r.render(this.mesh, this.cam); r.autoClear = ac; }
    set4(I.LAMPF, ox, oz, 1 / this.size, night); G[I.LAMPR * 4] = yr; G[I.LAMPR * 4 + 1] = n;
  }
  bind(cx, cy, cz) { const p = this.pool; for (let i = 0; i < this.poolN; i++) { const o = i * 8; L[o] = p[o] - cx; L[o + 1] = p[o + 1] - cy; L[o + 2] = p[o + 2] - cz; L[o + 3] = p[o + 3]; L[o + 4] = p[o + 4]; L[o + 5] = p[o + 5]; L[o + 6] = p[o + 6]; } }
}

const _p = new THREE.Vector3(), _d = new THREE.Vector3(), _r = new THREE.Vector3(), _a = new THREE.Vector3();
export class Headlights {
  constructor(car) { this.car = car; this.on = null; this.high = 0; this.intensity = 950; this.pos = new THREE.Vector3(); this.half = 0.72; this.l = car && car.getObjectByName && car.getObjectByName('light_head_L'); this.rr = car && car.getObjectByName && car.getObjectByName('light_head_R'); }
  update(night) {
    const c = this.car; if (!c) { G[I.HEADD * 4 + 3] = 0; return; } const on = this.on === null ? night > 0.12 : this.on; c.updateMatrixWorld();
    if (this.l && this.rr) { this.l.getWorldPosition(_p); this.rr.getWorldPosition(_a); this.half = _p.distanceTo(_a) / 2; _p.add(_a).multiplyScalar(0.5); } else _p.set(0, 0.62, -2.05).applyMatrix4(c.matrixWorld);
    this.pos.copy(_p); _d.set(0, -0.004, -1).transformDirection(c.matrixWorld); _r.set(1, 0, 0).transformDirection(c.matrixWorld);
    // during the day the lamps are only an accent; at night they are the main light
    set4(I.HEADD, _d.x, _d.y, _d.z, on ? this.intensity * (1 + 0.5 * this.high) * Math.max(night, 0.02) : 0); set4(I.HEADR, _r.x, _r.y, _r.z, this.high);
  }
  bind(cx, cy, cz) { set4(I.HEADP, this.pos.x - cx, this.pos.y - cy, this.pos.z - cz, this.half); }
}
