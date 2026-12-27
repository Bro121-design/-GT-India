// Stable cascaded shadow maps. three.js renders the casters (so alpha test, skinning, instancing just work);
// the maps are depth textures with hardware comparison and are sampled by the patched light chunk in globals.js.
import * as THREE from 'three';
import { TEX, shared, G, I, set4, setRows } from './globals.js';

const _z = new THREE.Vector3(), _x = new THREE.Vector3(), _y = new THREE.Vector3(), _c = new THREE.Vector3(), _f = new THREE.Vector3(), _up = new THREE.Vector3(0, 1, 0);

export class Cascades {
  constructor(renderer, scene) {
    this.r = renderer; this.lights = []; this.group = new THREE.Group(); this.group.name = 'gfx-sun'; scene.add(this.group);
    for (let i = 0; i < 4; i++) {
      const l = new THREE.DirectionalLight(0xffffff, 1); l.castShadow = true; l.shadow.autoUpdate = false; l.name = 'cascade' + i;
      const rt = new THREE.WebGLRenderTarget(1024, 1024, { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false });
      const d = new THREE.DepthTexture(1024, 1024, THREE.UnsignedIntType); d.compareFunction = THREE.LessEqualCompare; d.minFilter = d.magFilter = THREE.LinearFilter; rt.depthTexture = d;
      l.shadow.map = rt; l.shadow.mapSize.set(1024, 1024); l.userData = { center: new THREE.Vector3(1e9, 0, 0), sun: new THREE.Vector3(), r: 0 };
      this.lights.push(l); TEX['gfxShadow' + i] = { value: shared(d) };
      if (i === 0) TEX.gfxShadowRaw0 = { value: shared(rt.texture) };
    }
    this.n = 0; this.frame = 0;
    // casters are chosen with the main camera's layers whichever pass happens to trigger the update
    const sm = renderer.shadowMap; sm.enabled = true; sm.type = THREE.PCFShadowMap; sm.autoUpdate = false; const orig = sm.render; this.cam = null;
    sm.render = (lights, sc, cam) => { if (!this.cam || sc !== scene) return; const c = this.caster, v = c && c.visible; if (c) c.visible = true; orig.call(sm, lights, sc, this.cam); if (c) c.visible = v; };   // the probe pass hides the car
  }
  configure(n, size, splits, cadence) {
    this.n = n; this.splits = splits; this.cadence = cadence;
    this.lights.forEach((l, i) => {
      if (i < n) { if (!l.parent) { this.group.add(l); this.group.add(l.target); } const s = size[i]; if (l.shadow.map.width !== s) { l.shadow.map.setSize(s, s); l.shadow.mapSize.set(s, s); } l.userData.center.x = 1e9; }
      else if (l.parent) { this.group.remove(l); this.group.remove(l.target); }
    });
    G[I.SH * 4] = n;
  }
  update(camera, sunDir, sunCol, force) {
    this.frame++; this.cam = camera; camera.updateMatrixWorld();
    const fov = Math.ceil(camera.fov / 5) * 5 * Math.PI / 360, th = Math.tan(fov), diag = th * Math.sqrt(1 + camera.aspect * camera.aspect), d2 = diag * diag;
    _z.copy(sunDir); _x.crossVectors(_up, _z).normalize(); _y.crossVectors(_z, _x);
    _f.set(0, 0, -1).transformDirection(camera.matrixWorld); const e = camera.matrixWorld.elements; let any = false; let n0 = camera.near;
    for (let i = 0; i < this.n; i++) {
      const l = this.lights[i], u = l.userData, f1 = this.splits[i]; let c = (f1 + n0) / 2 * (1 + d2), R; if (c > f1) { c = f1; R = f1 * diag; } else R = Math.hypot(f1 - c, f1 * diag);
      n0 = f1 * 0.8; R = Math.ceil(R * 4) / 4 * 1.04; _c.set(e[12] + _f.x * c, e[13] + _f.y * c, e[14] + _f.z * c);
      const texel = 2 * R / l.shadow.mapSize.x; l.color.setRGB(sunCol[0], sunCol[1], sunCol[2]); l.intensity = i ? 0 : 1;
      const jump = _c.distanceTo(u.center) > R * 0.35 || u.sun.distanceTo(sunDir) > 1e-4 || u.r !== R;
      if (!(force || jump || (this.frame + i) % this.cadence[i] === 0)) continue;
      u.center.copy(_c); u.sun.copy(sunDir); u.r = R; any = true;
      const a = Math.round(_c.dot(_x) / texel) * texel, b = Math.round(_c.dot(_y) / texel) * texel, w = _c.dot(_z); const back = R + Math.min(650, 75 / Math.max(sunDir.y, 0.1));
      l.target.position.set(0, 0, 0).addScaledVector(_x, a).addScaledVector(_y, b).addScaledVector(_z, w); l.position.copy(l.target.position).addScaledVector(_z, back);
      const sc = l.shadow.camera; sc.left = sc.bottom = -R; sc.right = sc.top = R; sc.near = 0; sc.far = back + R; sc.updateProjectionMatrix();
      l.updateMatrixWorld(); l.target.updateMatrixWorld(); l.shadow.updateMatrices(l); l.shadow.needsUpdate = true;
      G[I.SHT * 4 + i] = texel; G[I.SHD * 4 + i] = sc.far;
    }
    if (any) this.r.shadowMap.needsUpdate = true;
  }
  bind(cx, cy, cz) { for (let i = 0; i < this.n; i++) setRows(I.SHM + i * 3, this.lights[i].shadow.matrix, cx, cy, cz); }
}
