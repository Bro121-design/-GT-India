// Gfx: renderer, sky, shadows, reflections, post chain and materials behind one small interface (see CONTRACT.md).
import * as THREE from 'three';
import { install, G, I, set4, TEX, addUniforms } from './globals.js';
import { TextureLab } from './textures.js';
import { Sky } from './sky.js';
import { Cascades } from './shadows.js';
import { LampPool, Headlights } from './lamps.js';
import { PlanarReflection, CarProbe } from './reflection.js';
import { Post } from './post.js';
import { Materials, LAYER_BIAS, syncScale } from './materials.js';
import { TIERS, Governor, guessQuality } from './quality.js';

const _col = new THREE.Color();
export class Gfx {
  LAYER_NO_REFLECT = 1;
  constructor(canvas, { quality, hour = 17.25, base = new URL('../../assets/tex/', import.meta.url).href } = {}) {
    quality = TIERS[quality] ? quality : guessQuality(); const q = TIERS[quality]; this.quality = quality; this.tier = q; this.scale = 1; this.w = canvas.clientWidth || 960; this.h = canvas.clientHeight || 540; this.dpr = 1;
    const context = canvas.getContext('webgl2', { alpha: false, antialias: quality === 'low', depth: true, stencil: false, powerPreference: 'high-performance', preserveDrawingBuffer: false });
    if (!context) throw new Error('WebGL2 is not available');
    const r = this.renderer = new THREE.WebGLRenderer({ canvas, context }); r.info.autoReset = false; r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.CustomToneMapping; r.setClearColor(0x000000, 0);
    context.getExtension('EXT_color_buffer_float') || context.getExtension('EXT_color_buffer_half_float');
    this.scene = new THREE.Scene(); this.scene.fog = new THREE.Fog(0x808080, 1, 2); this.scene.matrixWorldAutoUpdate = true;
    this.camera = new THREE.PerspectiveCamera(58, this.w / this.h, 0.2, 14000); this.camera.layers.enable(1); this.camera.position.set(0, 2, 8);
    this.lab = new TextureLab(r, q.tex, Math.min(q.aniso, r.capabilities.getMaxAnisotropy())); this.sky = new Sky(r, this.lab.quad); this.csm = new Cascades(r, this.scene); this.lampPool = new LampPool(r, this.lab.quad); this.planar = new PlanarReflection(r); this.probe = new CarProbe(r);
    install();                                                        // patches three's shader chunks; needs every TEX entry above
    for (const _ of this.lab.bake());
    this.post = new Post(r, this.lab.quad); this.materials = new Materials(this); this.mats = this.materials.mats; this.scene.add(this.sky.mesh);
    this.focus = new THREE.Vector3(); this.vel = new THREE.Vector3(); this.time = 0; this.hour = hour; this.wet = 0; this.fog = 0; this.lights = []; this.car = null; this.frame = 0; this.debug = 0;
    this.settings = { exposure: 1, motionBlur: 1, bloom: 0.045, vignette: 0.22, ao: 1, shafts: 1, reflections: 1, wind: 1 };
    this.sunQ = new THREE.Vector3(0, 1, 0); this.clock = false; this.gov = new Governor(this); this.uniforms = addUniforms({}); this._bind = c => this.bind(c); this.applyTier(); this.setTime(hour, true);
    this.ready = this.lab.loadOverrides(base).then(async j => { syncScale(); if (j && j.hdri) await this.loadHDRI(base + j.hdri, j); return this; }).catch(() => this);
  }
  get envMap() { return this.sky.envRT.texture; }
  get sun() { return this.csm.lights[0]; }
  get sunDir() { return this.sky.sunDir; }
  get night() { return this.sky.night; }
  get stats() { return { calls: this._calls || 0, triangles: this._tris || 0, quality: this.quality, scale: this.scale, ms: this.gov.ms || 0 }; }

  applyTier() {
    const q = this.tier; this.csm.configure(q.cascades, q.shadow, q.splits, q.cadence); this.lampPool.max = q.lamps; this.lampPool.res = 512; this.sky.setSize(q.pano[0], q.pano[1], q.pano[2]); this.sky.strips = q.pano[3]; this.planar.scale = q.planar || 0.25; this.planar.far = this.quality === 'ultra' ? 700 : 420; this.probe.enabled = q.probe > 0; this.probe.ready = 0; G[I.PROBE * 4 + 3] = 0;
    this.post.configure(q); G[I.WET * 4 + 3] = q.post ? 1 : 0; for (const m of this.materials.all) if (m.alphaTest > 0 && m.alphaToCoverage !== (q.msaa > 0)) { m.alphaToCoverage = q.msaa > 0; m.needsUpdate = true; }
    this.resize(this.w, this.h, this.dpr);
  }
  setQuality(name) { if (!TIERS[name] || name === this.quality) return; this.quality = name; this.tier = TIERS[name]; const d = this.sky.dirty; this.applyTier(); if (this.sky.dirty || d) this.setTime(this.hour, true); this.gov.reset(); }
  setScale(s) { this.scale = s; this.resize(this.w, this.h, this.dpr); }
  /** autoQuality(true|false, {fps, max}): resolution scale first, then tier. Without arguments returns the current state. */
  autoQuality(on, { fps = 60, max } = {}) { if (on !== undefined) { this.gov.on = !!on; this.gov.target = 1000 / fps; if (max) this.gov.max = max; this.gov.reset(); } return { on: this.gov.on, quality: this.quality, scale: this.scale, ms: this.gov.ms }; }
  resize(w, h, dpr = 1) {
    this.w = Math.max(1, w | 0); this.h = Math.max(1, h | 0); this.dpr = dpr; const k = Math.min(dpr, this.tier.dpr) * this.scale; this.renderer.setPixelRatio(k); this.renderer.setSize(this.w, this.h);
    this.camera.aspect = this.w / this.h; this.camera.updateProjectionMatrix(); const c = this.renderer.domElement; this.rw = c.width; this.rh = c.height; if (this.tier.post) this.post.resize(this.rw, this.rh); if (this.tier.planar) this.planar.resize(this.rw, this.rh);
  }
  /** hour 0..24 local time. now = true bakes the clouds at once, otherwise they are spread over about ten frames. */
  setTime(hour, now = false) {
    const s = this.sky; s.setTime(((hour % 24) + 24) % 24, this.wet, this.fog, now || !s.envRT); if (s.envRT && s.strip < 0) this.scene.environment = s.envRT.texture; this.hour = ((hour % 24) + 24) % 24; this._light();
  }
  /** the city's own clock: day flows into night and back while clock is true */
  _tick(dt) {
    const s = this.sky; if (s.run(dt)) this.scene.environment = s.envRT.texture; if (s.jump || !s.A || (this.ck = (this.ck || 0) + 1) % 5) return; this.hour = s.visual % 24; s.apply(s.compute(this.hour, this.wet, this.fog)); this._light();
  }
  _light() {
    const s = this.sky, n = s.night; if (this.sunQ.distanceToSquared(s.sunDir) > 1.4e-5) this.sunQ.copy(s.sunDir);                                // shadows follow in steps of a fifth of a degree, or every map would be redrawn every frame
    this.scene.environmentIntensity = (1.12 + 0.30 * Math.max(0, 1 - Math.max(0, s.sunDir.y) * 2.4) * (1 - n)) * (s.envK || 1); this.mats.lampGlow.color.setRGB(0.55 + 16 * n, 0.55 + 14.2 * n, 0.52 + 11.6 * n); const mist = Math.exp(-(((this.hour - 6.6) / 1.1) ** 2)) * 0.0011;
    set4(I.SUN, s.sunDir.x, s.sunDir.y, s.sunDir.z, n); set4(I.FOG, 0.00026 + 0.0012 * this.fog + 0.00010 * this.wet, 1 / 1100, mist + 0.020 * this.fog * this.fog + 0.0010 * this.fog, 1 / (22 + 40 * this.fog));
    set4(I.FOG2, G[I.FOG2 * 4], 0, 1, 2.2e4); this.renderer.toneMappingExposure = s.exposure * this.settings.exposure; const ts = Math.max(0, s.sunDir.y); G[I.SH * 4 + 1] = 0.38 * (1 - n) * Math.min(1, ts * 9); G[I.SH * 4 + 2] = 0.0125; G[I.SH * 4 + 3] = 1;
  }
  setWeather({ wet = this.wet, fog = this.fog } = {}, now = false) { this.wet = Math.min(1, Math.max(0, wet)); this.fog = Math.min(1, Math.max(0, fog)); this.setTime(this.hour, now); }
  async loadHDRI(url, j = {}) { const { HDRLoader } = await import('three/addons/loaders/HDRLoader.js'); const t = await new HDRLoader().loadAsync(url); this.sky.hdri = { tex: t, gain: j.hdriGain || 1, rot: j.hdriRotation || 0 }; this.sky.bakeEnv(); this.scene.environment = this.sky.envRT.texture; }
  /** Dominant horizontal mirror plane near the camera: height at the focus point and surface normal. water = true for the lake (mirror even when dry). */
  setReflectionPlane(y, normal, { water = false } = {}) { const p = this.planar; p.set = true; p.y = y; if (normal) p.normal.set(normal.x, normal.y, normal.z).normalize(); else p.normal.set(0, 1, 0); p.water = water; }
  /** Object3D of the player car: gets its own motion-blur velocity, is the centre of the live reflection probe. */
  setPlayerCar(obj, { min, max } = {}) { this.car = obj; this.post.car = obj; this.csm.caster = obj; this.post.hasPrev = false; if (min) this.post.u.carMin.value.set(min.x, min.y, min.z); if (max) this.post.u.carMax.value.set(max.x, max.y, max.z); this.probe.ready = 0; }
  headlights(car) { const h = this.head = new Headlights(car); return h; }        // {on: null auto | bool, high: 0..1, intensity}
  makeGround(splat, x, z, size) { return this.materials.makeGround(splat, x, z, size); }
  makeBuilding() { return this.materials.makeBuilding(); }
  getPBR(name) { return this.lab.getPBR(name); }
  adopt(m) { if (m && m.isMeshStandardMaterial) { m.envMapIntensity = 1; m.dithering = false; } return m; }   // materials need no set-up; kept for callers
  /** Nudge a thin layer towards ('over') or away from ('ground') the camera with distance so it never z-fights. */
  biasLayer(m, kind = 'over') { const o = m.onBeforeCompile, k = m.customProgramCacheKey.call(m); m.onBeforeCompile = (s, r) => { o.call(m, s, r); s.vertexShader = s.vertexShader.replace('#include <project_vertex>', '#include <project_vertex>\n' + LAYER_BIAS[kind]); }; m.customProgramCacheKey = () => k + '|bias-' + kind; m.needsUpdate = true; return m; }

  update(dt, focus, vel) {
    this.time += dt; if (focus) this.focus.copy(focus); if (vel) this.vel.copy(vel); const s = this.sky; if (this.clock) this._tick(dt); else if (s.strip >= 0 && s.tick(false)) { this.scene.environment = s.envRT.texture; this._light(); } const t = this.time;
    set4(I.SUNCOL, s.sunCol[0], s.sunCol[1], s.sunCol[2], t); const gust = (0.55 + 0.45 * Math.sin(t * 0.23) * Math.sin(t * 0.071 + 1)) * this.settings.wind; set4(I.WIND, 0.83, 0.55, gust, t);
    const o = I.FOG2 * 4; G[o] += (this.focus.y - G[o]) * (Math.abs(this.focus.y - G[o]) > 20 ? 1 : Math.min(1, dt)); G[o + 1] = this.tier.shafts ? this.settings.shafts * (1 - s.night) : 0;
    G[I.WET * 4] = this.wet; G[I.WET * 4 + 1] = Math.max(0, (this.wet - 0.25) / 0.75);
  }
  bind(cam) {                                                         // camera-relative globals, called before every scene pass
    cam.updateMatrixWorld(); const e = cam.matrixWorld.elements, x = e[12], y = e[13], z = e[14]; this.csm.bind(x, y, z); this.lampPool.bind(x, y, z); if (this.head) this.head.bind(x, y, z); this.planar.bind(x, y, z, this._refl || 0);
  }
  render(dt = 1 / 60) {
    const r = this.renderer, cam = this.camera, q = this.tier, s = this.sky; if (!this.w || !this.h) return; r.info.reset(); this.frame++; const now = performance.now(); this.gov.tick(now);
    r.toneMappingExposure = s.exposure * this.settings.exposure; if (this.head) this.head.update(s.night); else G[I.HEADD * 4 + 3] = 0;
    this.csm.update(cam, this.sunQ, s.sunCol, this.frame < 3); this.lampPool.update(this.focus, s.night, now);
    const p = this.planar; this._refl = 0; if (q.planar && this.settings.reflections > 0 && (p.water || this.wet > 0.05)) { if (!p.set) p.y = this.focus.y; p.point.set(this.focus.x, p.y, this.focus.z); if (p.render(this.scene, cam, this._bind)) this._refl = this.settings.reflections; }
    if (this.probe.enabled && this.car) { const first = this.probe.ready < 6; this.probe.render(this.scene, this.car, first ? 6 : q.probe, this._bind); G[I.PROBE * 4 + 3] = 1; } else G[I.PROBE * 4 + 3] = 0;
    G[I.RES * 4] = 1 / this.rw; G[I.RES * 4 + 1] = 1 / this.rh; G[I.RES * 4 + 2] = 0; G[I.RES * 4 + 3] = this.frame % 64; this.bind(cam);
    r.setRenderTarget(q.post ? this.post.hdr : null); r.clear(); r.render(this.scene, cam); this._calls = r.info.render.calls; this._tris = r.info.render.triangles;
    if (q.post) { const c = this.settings; this.post.render(cam, dt, { exposure: s.exposure * c.exposure, motionBlur: c.motionBlur, bloom: c.bloom * (1 + 0.35 * s.night), vignette: c.vignette, ao: c.ao, debug: this.debug }); }
    r.setRenderTarget(null);
  }
  dispose() { this.renderer.dispose(); }
}
export { TIERS };
