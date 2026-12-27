// Planar reflection for the dominant horizontal plane (wet road or lake) and a small live cube probe for the car body.
import * as THREE from 'three';
import { TEX, proxy, G, I, setRows, set4 } from './globals.js';

const _n = new THREE.Vector3(), _v = new THREE.Vector3(), _t = new THREE.Vector3(), _q = new THREE.Vector4(), _c = new THREE.Vector4(), _pl = new THREE.Plane(), _m = new THREE.Matrix4();
const BIAS = new THREE.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1);

export class PlanarReflection {
  constructor(renderer) {
    this.r = renderer; this.cam = new THREE.PerspectiveCamera(); this.cam.matrixAutoUpdate = false; this.y = 0; this.normal = new THREE.Vector3(0, 1, 0); this.point = new THREE.Vector3(); this.water = false; this.scale = 0.5; this.far = 420; this.enabled = false; this.set = false;
    this.rt = new THREE.WebGLRenderTarget(256, 128, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter }); this.px = proxy(renderer, this.rt); TEX.gfxRefl = { value: this.px.tex }; this.matrix = new THREE.Matrix4();
  }
  resize(w, h) { const a = Math.max(64, Math.round(w * this.scale)), b = Math.max(32, Math.round(h * this.scale)); if (this.rt.width !== a || this.rt.height !== b) this.rt.setSize(a, b); }
  render(scene, camera, onCamera) {
    const c = this.cam; _n.copy(this.normal).normalize(); camera.updateMatrixWorld(); _v.setFromMatrixPosition(camera.matrixWorld); const h = _v.sub(this.point).dot(_n); if (h < 0.02) return false;
    // mirror position, forward and up
    _v.setFromMatrixPosition(camera.matrixWorld).addScaledVector(_n, -2 * h); c.position.copy(_v);
    _t.set(0, 0, -1).transformDirection(camera.matrixWorld); _t.addScaledVector(_n, -2 * _t.dot(_n)).add(c.position); c.up.set(0, 1, 0).transformDirection(camera.matrixWorld); c.up.addScaledVector(_n, -2 * c.up.dot(_n)); c.lookAt(_t);
    c.updateMatrix(); c.matrixWorld.copy(c.matrix); c.matrixWorldInverse.copy(c.matrixWorld).invert(); c.matrixWorldAutoUpdate = false;
    c.near = camera.near; c.far = this.far; c.fov = camera.fov; c.aspect = camera.aspect; c.updateProjectionMatrix(); c.layers.set(0);
    this.matrix.multiplyMatrices(BIAS, _m.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse));
    // oblique near plane so nothing under the surface leaks in
    _t.copy(this.point).addScaledVector(_n, -0.015); _pl.setFromNormalAndCoplanarPoint(_n, _t).applyMatrix4(c.matrixWorldInverse); _c.set(_pl.normal.x, _pl.normal.y, _pl.normal.z, _pl.constant); const p = c.projectionMatrix.elements;
    _q.set((Math.sign(_c.x) + p[8]) / p[0], (Math.sign(_c.y) + p[9]) / p[5], -1, (1 + p[10]) / p[14]); _c.multiplyScalar(2 / _c.dot(_q)); p[2] = _c.x; p[6] = _c.y; p[10] = _c.z + 1; p[14] = _c.w; c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
    G[I.RES * 4 + 2] = 1; onCamera(c); this.px.detach(); this.r.setRenderTarget(this.rt); this.r.clear(); this.r.render(scene, c); this.px.attach(); G[I.RES * 4 + 2] = 0; return true;
  }
  bind(cx, cy, cz, strength) { if (strength > 0) setRows(I.REFLM, this.matrix, cx, cy, cz, 'xyw'); set4(I.PLANE, this.normal.x, this.normal.y, this.normal.z, (cx - this.point.x) * this.normal.x + (cy - this.point.y) * this.normal.y + (cz - this.point.z) * this.normal.z); G[I.WET * 4 + 2] = strength; }
}

export class CarProbe {
  constructor(renderer) {
    this.r = renderer; this.size = 128; this.rt = new THREE.WebGLCubeRenderTarget(128, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter }); this.px = proxy(renderer, this.rt, true); TEX.gfxProbe = { value: this.px.tex };
    this.cube = new THREE.CubeCamera(0.4, 260, this.rt); this.cube.coordinateSystem = renderer.coordinateSystem; this.cube.updateCoordinateSystem(); this.face = 0; this.ready = 0; this.enabled = false; for (const c of this.cube.children) c.layers.set(0);
  }
  render(scene, car, faces, onCamera) {
    const cb = this.cube; car.updateMatrixWorld(); cb.position.set(0, 0.75, 0).applyMatrix4(car.matrixWorld); cb.updateMatrixWorld(true); const vis = car.visible; car.visible = false; const r = this.r; G[I.RES * 4 + 2] = 2; this.px.detach();
    for (let k = 0; k < faces; k++) { const c = cb.children[this.face]; this.rt.texture.generateMipmaps = k === faces - 1; onCamera(c); r.setRenderTarget(this.rt, this.face); r.clear(); r.render(scene, c); this.face = (this.face + 1) % 6; this.ready++; }
    this.px.attach(); G[I.RES * 4 + 2] = 0; car.visible = vis;
  }
}
