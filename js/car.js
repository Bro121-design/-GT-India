// Car visuals: loads the GT3 RS model, binds it to the engine's materials and follows a physics state.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// textures inside a model go through <img>: the page's security policy blocks fetch() of blob: addresses
export const imgTextures = parser => { parser.textureLoader = new THREE.TextureLoader(parser.options.manager); return { name: 'cgt_img' }; };
const loader = new GLTFLoader().register(imgTextures);
/** a .glb file, plain or gzip-packed (the packed game ships them gzip-packed, a good half smaller) */
const kept = new Map();
export function readGLB(url) { let p = kept.get(url); if (!p) { kept.set(url, p = fetchGLB(url)); p.finally(() => setTimeout(() => kept.delete(url), 20000)).catch(() => { }); } return p; }      // props.glb is asked for twice in a row: one download
async function fetchGLB(url) {
  const r = await fetch(url); if (!r.ok) throw new Error(`${url}: ${r.status}`); const b = await r.arrayBuffer(), h = new Uint8Array(b, 0, 2);
  return h[0] === 31 && h[1] === 139 ? new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() : b;
}
export async function loadGLB(url) { return (await loader.parseAsync(await readGLB(url), './')).scene; }

// model material name -> factory on gfx.mats (paint is made per car). Anything not listed keeps the model's own material.
const BIND = { carbon: 'carbon', glass: 'carGlass', glass_dark: 'carGlass', rubber: 'rubber', disc: 'brakeDisc' };
// lamp material -> emissive colour (c) and unlit colour (off)
const LAMP = { drl: { c: [1, .98, .94], off: [.75, .77, .8] }, headlight: { c: [1, .96, .88], off: [.5, .52, .55] }, taillight: { c: [1, .02, .012], off: [.28, .01, .01] }, brakelight: { c: [1, .015, .008], off: [.22, .01, .01] }, reverse: { c: [1, .97, .92], off: [.6, .6, .62] }, indicator: { c: [1, .42, .02], off: [.55, .4, .3] } };
const WH = ['FL', 'FR', 'RL', 'RR'];

/** soft contact shadow: sky light blocked by the body, plus the tight dark touch under each tyre. One quad, no shadow map needed.
    w, l: body size in metres. wheels: [[x, z] x 4] or null. count: instanced version for traffic (unit quad, scaled by the caller) */
export function contactShadow(w, l, wheels, count = 0) {
  const pad = .75, W = w + pad * 2, L = l + pad * 2, g = new THREE.PlaneGeometry(count ? 1 : W, count ? 1 : L).rotateX(-Math.PI / 2), t = new THREE.Vector4(0, 0, 0, 0); if (wheels) t.set(Math.abs(wheels[0][0]), wheels[0][1], Math.abs(wheels[2][0]), wheels[2][1]);
  const m = new THREE.ShaderMaterial({ name: 'contact', transparent: true, depthWrite: false, toneMapped: false, fog: false, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -60,
    uniforms: { box: { value: new THREE.Vector4(w / 2, l / 2, W, L) }, ty: { value: t }, k: { value: 1 } },
    vertexShader: `varying vec2 v; uniform vec4 box; void main(){ v=(uv-.5)*vec2(1.,-1.)*box.zw; vec4 p=vec4(position,1.);
      #ifdef USE_INSTANCING
      p=instanceMatrix*p;
      #endif
      gl_Position=projectionMatrix*modelViewMatrix*p; }`,
    fragmentShader: `varying vec2 v; uniform vec4 box,ty; uniform float k;
      float rb(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,q.y),0.)-r; }
      void main(){ float d=rb(v,box.xy-vec2(.06,.10),.42); float a=.80*smoothstep(.08,-.55,d)+.34*exp(-max(d,0.)*4.6)*smoothstep(.72,.35,d)*smoothstep(-.3,.05,d);
        if(ty.x>0.){ vec2 q=vec2(abs(v.x),v.y); vec2 f=(q-ty.xy)/vec2(.21,.27),r=(q-ty.zw)/vec2(.24,.29); float c=max(exp(-pow(dot(f,f),1.6)),exp(-pow(dot(r,r),1.6))); a=1.-(1.-min(a,.9))*(1.-.86*c); }
        gl_FragColor=vec4(vec3(0.),clamp(a,0.,.96)*k); }` });
  const o = count ? new THREE.InstancedMesh(g, m, count) : new THREE.Mesh(g, m); o.name = 'contact'; o.castShadow = o.receiveShadow = false; o.renderOrder = 1; o.frustumCulled = !count; o.userData.pad = pad; return o;
}
export class CarView {
  /** src: THREE.Group from loadGLB (cloned here). opts: {color, player} */
  constructor(gfx, src, { color = 0xd6dbe0, player = false, caster = null } = {}) {
    this.gfx = gfx; this.root = new THREE.Group(); this.root.name = player ? 'player' : 'rival'; const m = src.clone(true); this.root.add(m); this.player = player;
    this.paint = typeof gfx.mats.carPaint === 'function' ? gfx.mats.carPaint(color) : new THREE.MeshPhysicalMaterial({ color, metalness: .1, roughness: .38, clearcoat: 1, clearcoatRoughness: .03 });
    this.lamp = {}; const own = new Map();
    m.traverse(o => {
      if (!o.isMesh) return; o.castShadow = true; o.receiveShadow = true;
      const f = q => {
        const n = (q.name || '').toLowerCase().replace(/\.\d+$/, '');
        if (n === 'paint') return this.paint;
        if (BIND[n] && gfx.mats[BIND[n]] && !(gfx.mats[BIND[n]] instanceof Function)) { if (n.startsWith('glass')) o.castShadow = false; return gfx.mats[BIND[n]]; }
        if (!own.has(q)) { const c = q.clone(); own.set(q, c); if (LAMP[n]) { const L = LAMP[n]; c.emissive = new THREE.Color(...L.c); c.emissiveMap = null; c.color = new THREE.Color(...L.off); c.roughness = .25; c.metalness = 0; c.envMapIntensity = 1; (this.lamp[n] ||= []).push(c); } if (n === 'lens' || n === 'lens_red') { const g = new THREE.MeshPhysicalMaterial({ name: n, color: n === 'lens' ? 0x0a0b0c : 0x8a0508, roughness: .04, metalness: 0, transparent: true, opacity: n === 'lens' ? .14 : .42, clearcoat: 1, clearcoatRoughness: .02, depthWrite: false, side: THREE.FrontSide }); own.set(q, g); o.castShadow = false; o.renderOrder = 2; } gfx.adopt?.(own.get(q)); }
        return own.get(q);
      };
      o.material = Array.isArray(o.material) ? o.material.map(f) : f(o.material);
    });
    this.wheel = WH.map(k => m.getObjectByName('wheel_' + k)); this.caliper = WH.map(k => m.getObjectByName('caliper_' + k)); this.wheel.forEach(w => w && (w.rotation.order = 'YXZ'));
    this.capOff = WH.map((k, i) => this.caliper[i] && this.wheel[i] ? this.caliper[i].position.clone().sub(this.wheel[i].position) : null);
    this.steer = m.getObjectByName('steering_wheel'); this.steerQ = this.steer?.quaternion.clone(); this.flap = m.getObjectByName('drs_flap'); this.flapX = this.flap?.rotation.x || 0;
    this.anchor = n => m.getObjectByName(n); this.model = m;
    { const p = this.wheel.map(w => w ? [w.position.x, w.position.z] : [0, 0]); this.shade = contactShadow(1.88, 4.5, this.wheel[0] ? p : null); this.shade.position.y = .055; this.root.add(this.shade); }
    if (caster) {                                                  // the light model casts the shadow for the detailed one: a tenth of the triangles in every shadow map
      m.traverse(o => { if (o.isMesh) o.castShadow = false; }); const c = caster.clone(true), mt = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }); c.scale.setScalar(.985); c.position.y = .009; c.name = 'caster';
      c.traverse(o => { if (!o.isMesh) return; const n = [].concat(o.material)[0].name || ''; if (/glass|lens|decal/.test(n)) { o.visible = false; return; } o.material = mt; o.castShadow = true; o.receiveShadow = false; }); this.root.add(c);
    }
    this._q = new THREE.Quaternion(); this._ax = new THREE.Vector3(0, 0, 1);
  }
  /** light thrown on the road: a red pool behind every car, and a white one ahead of cars that have no per-pixel beam */
  _pools(night, braking) {
    if (night < .12) { if (this.pool) this.pool.visible = false; return; }
    if (!this.pool) {
      const mk = (w, l, z, col, fs) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, l).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, toneMapped: false, fog: false, blending: THREE.AdditiveBlending, premultipliedAlpha: true, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8, uniforms: { c: { value: new THREE.Color(...col) }, k: { value: 0 } }, vertexShader: 'varying vec2 v; void main(){ v=uv*2.-1.; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }', fragmentShader: 'varying vec2 v; uniform vec3 c; uniform float k; void main(){ ' + fs + ' gl_FragColor=vec4(c*k*max(a,0.),0.); }' })); m.position.set(0, .05, z); m.renderOrder = 3; m.layers.enableAll(); return m; };
      this.pool = new THREE.Group(); this.red = mk(6.5, 7, 4.9, [1, .035, .02], 'float y=(v.y+1.)*.5; float a=smoothstep(0.,.1,1.-y)*exp(-pow(max(0.,1.-y-.1),1.)*3.4)*exp(-v.x*v.x*3.2)*smoothstep(1.,.7,abs(v.x));'); this.pool.add(this.red);
      if (!this.player) { this.white = mk(9, 26, -15.3, [1, .95, .86], 'float y=(v.y+1.)*.5; float w=.22+.7*y; float a=exp(-pow(v.x/w,2.)*2.2)*smoothstep(0.,.1,y)*smoothstep(1.,.35,y)*smoothstep(1.,.75,abs(v.x));'); this.pool.add(this.white); }
      this.root.add(this.pool);
    }
    this.pool.visible = true; const e = this.red.material.uniforms.k; e.value += ((braking ? .085 : .022) * night - e.value) * .4; if (this.white) this.white.material.uniforms.k.value = .05 * night;
  }
  /** halo sprites for the tier that has no bloom pass (phones), so that lamps still read as light sources */
  _glow(night, braking, dark) {
    const need = !this.gfx.tier?.post; if (!need) { if (this.glow) for (const g of this.glow) g.visible = false; return; }
    if (!this.glow) {
      if (!CarView.halo) { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'), a = x.createRadialGradient(32, 32, 0, 32, 32, 32); a.addColorStop(0, 'rgba(255,255,255,1)'); a.addColorStop(.12, 'rgba(255,255,255,.62)'); a.addColorStop(.35, 'rgba(255,255,255,.17)'); a.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = a; x.fillRect(0, 0, 64, 64); CarView.halo = new THREE.CanvasTexture(c); }
      this.glow = ['light_head_L', 'light_head_R', 'light_tail_L', 'light_tail_R'].map((n, i) => { const a = this.anchor(n), h = i < 2, m = new THREE.Sprite(new THREE.SpriteMaterial({ map: CarView.halo, color: h ? 0xfff4e2 : 0xff1408, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false, toneMapped: false, fog: false })); if (a) { this.root.updateMatrixWorld(true); this.root.worldToLocal(a.getWorldPosition(m.position)); m.position.z += h ? -.22 : .2; } m.userData.h = h; m.renderOrder = 5; this.root.add(m); return m; });
    }
    const cam = this.gfx.camera.position, R = this.root, dx = cam.x - R.position.x, dz = cam.z - R.position.z, d = Math.hypot(dx, dz) || 1, y = R.matrixWorld.elements, front = -(dx * y[8] + dz * y[10]) / d;   // 1: camera ahead of the car, -1: behind
    for (const g of this.glow) { const h = g.userData.h, f = Math.max(0, (h ? front : -front) - .05), k = h ? (dark ? .95 : .3) : braking ? .85 : dark ? .4 : 0; g.material.opacity = k * Math.sqrt(f); g.visible = g.material.opacity > .02; g.scale.setScalar((h ? (dark ? 1.5 : .6) : braking ? 1 : .7) * (1 + Math.min(d, 120) * .014)); }
  }
  /** lamps by function: running lights always, beams in the dark, brakes on the pedal, reverse in R, amber as hazards after a heavy stop or crash */
  _lamps(s, night) {
    const now = performance.now() / 1000, dark = night > .12, braking = s.brake > .04 && !(s.gear < 0), v = s.speed || 0; if ((s.impact || 0) > 6000 || (s.absActive && v > 28 && s.gLong < -1.1)) this.haz = now + 4; const blink = this.haz > now && now * 1.5 % 1 < .5;
    const ex = this.gfx.sky?.exposure || 1, set = (n, k) => { const l = this.lamp[n]; k /= ex; if (l) for (const m of l) m.emissiveIntensity += (k - m.emissiveIntensity) * .45; };     // LEDs: fast, not instant, so bloom does not flicker
    set('drl', dark ? 12 : 7); set('headlight', dark ? 60 : 2); set('taillight', dark ? 2.1 : 1.3); set('brakelight', braking ? 9 : dark ? .8 : .08); set('reverse', s.gear < 0 ? 10 : 0); set('indicator', blink ? 7 : 0);
    this._glow(night, braking, dark); this._pools(night, braking); if (this.shade) { const W = s.wheels; let n = 4; if (W && W.length === 4 && W[0].contact !== undefined) { n = 0; for (const w of W) if (w.contact) n++; } const u = this.shade.material.uniforms.k; u.value += ((n > 0 ? 1 : .12) - u.value) * .25; }
    if (!this.lamp.brakelight && this.lamp.taillight) set('taillight', braking ? 7 : dark ? 2.1 : 1.3); if (!this.lamp.drl && this.lamp.headlight) set('headlight', dark ? 40 : 8);
  }
  setColor(c) { this.paint.color?.set(c); }
  update(s, night = 0) {
    this.root.position.set(s.x, s.y, s.z); this.root.quaternion.set(s.qx, s.qy, s.qz, s.qw);
    for (let i = 0; i < 4; i++) {
      const w = this.wheel[i], p = s.wheels?.[i]; if (!w || !p) continue;
      w.position.set(p.x, p.y, p.z); w.rotation.set(p.spin, p.steer, p.camber || 0);      // physics.js publishes three.js-ready signs
      const c = this.caliper[i]; if (c) { c.position.copy(w.position).add(this.capOff[i]); c.rotation.y = p.steer; }
    }
    if (this.steer) { this._q.setFromAxisAngle(this._ax, (s.steerAngle || 0) * 13); this.steer.quaternion.copy(this.steerQ).multiply(this._q); }
    if (this.flap) this.flap.rotation.x = this.flapX + (s.drsOpen || 0) * .25;
this._lamps(s, night);
  }
  /** simple kinematic vehicles: {x,y,z,yaw,speed}, optional pitch/roll from ground normal */
  updateSimple(v) { this.root.position.set(v.x, v.y, v.z); this.root.rotation.set(0, v.yaw, 0); }
  dispose() { this.root.removeFromParent(); this.paint.dispose?.(); }
}

const V = new THREE.Vector3(), Q = new THREE.Quaternion(), F = new THREE.Vector3(), UP = new THREE.Vector3(0, 1, 0);
/** Chase / far / hood / cockpit cameras with speed-dependent field of view and a little inertia. */
export class CarCamera {
  constructor(cam) { this.cam = cam; this.modes = ['chase', 'far', 'hood', 'cockpit']; this.mode = 0; this.yaw = 0; this.first = true; this.shake = 0; this.pos = new THREE.Vector3(); this.g = 0; this.look = 0; this.lift = 0; }
  next() { this.mode = (this.mode + 1) % this.modes.length; this.first = true; return this.modes[this.mode]; }
  get name() { return this.modes[this.mode]; }
  update(s, view, dt, world, lookX = 0, reduce = false) {
    const c = this.cam, sp = s.speed || Math.hypot(s.vx, s.vz); Q.set(s.qx, s.qy, s.qz, s.qw); F.set(0, 0, -1).applyQuaternion(Q); const heading = Math.atan2(-F.x, -F.z);
    let ty = heading; if (sp > 4 && this.mode < 2) { const vy = Math.atan2(-s.vx, -s.vz); let d = Math.atan2(Math.sin(vy - heading), Math.cos(vy - heading)); if (Math.abs(d) < 1.2) ty = heading + d * .45; }
    if (this.first) { this.yaw = ty; this.g = 0; }
    const d = Math.atan2(Math.sin(ty - this.yaw), Math.cos(ty - this.yaw)); this.yaw += d * (1 - Math.exp(-dt * 7)); this.look += (lookX * 2.6 - this.look) * (1 - Math.exp(-dt * 9)); this.g += ((s.gLong || 0) - this.g) * (1 - Math.exp(-dt * 5));
    let fov = 58; const k = Math.min(1, sp / 85);
    if (this.mode < 2) {
      const far = this.mode === 1, dist = (far ? 8.3 : 5.75) + k * .7 + Math.max(-.35, Math.min(.35, this.g * .28)), h = far ? 3.0 : 2.12, a = this.yaw + this.look; fov = (far ? 54 : 58) + k * 15;
      V.set(s.x + Math.sin(a) * dist, s.y + h, s.z + Math.cos(a) * dist); const gy = world.height(V.x, V.z) + .45; if (V.y < gy) V.y = gy;
      if (this.first) this.lift = V.y; this.lift += (V.y - this.lift) * (1 - Math.exp(-dt * 12)); c.position.set(V.x, Math.max(gy, this.lift), V.z);
      V.set(s.x - Math.sin(a) * 3.2, s.y + (far ? .95 : 1.0), s.z - Math.cos(a) * 3.2); c.up.copy(UP); c.lookAt(V);
    } else {
      const a = view.anchor(this.mode === 2 ? 'cam_hood' : 'cam_cockpit'); if (a) V.copy(a.position); else if (this.mode === 2) V.set(0, 1.08, -.75); else V.set(.36, 1.02, .12); fov = this.mode === 2 ? 62 + k * 12 : 66 + k * 8;
      V.x += -(s.gLat || 0) * .012; V.z += this.g * .012; V.applyQuaternion(Q); c.position.set(s.x + V.x, s.y + V.y, s.z + V.z); c.quaternion.copy(Q); c.rotateY(this.look); c.rotateX(-.045);
    }
    this.shake = Math.max(this.shake * Math.exp(-dt * 6), Math.min(1, (s.impact || 0) / 9000)); if (!reduce) { const q = this.shake * .03 + k * k * .0011, t = performance.now() / 1000; c.rotateZ(Math.sin(t * 53) * q); c.rotateX(Math.sin(t * 61 + 1) * q); }
    if (Math.abs(c.fov - fov) > .05) { c.fov += (fov - c.fov) * (this.first ? 1 : 1 - Math.exp(-dt * 4)); c.updateProjectionMatrix(); } this.first = false;
  }
}
