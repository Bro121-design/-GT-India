import * as THREE from 'three';
import { Gfx } from '../../site/js/gfx/index.js';
const P = new URLSearchParams(location.search), num = (k, d) => P.has(k) ? +P.get(k) : d;
const X0 = num('x', 0), Z0 = num('z', 0);                                       // far from the origin to test precision
const t0 = performance.now(); const gfx = new Gfx(document.getElementById('c'), { quality: P.get('q') || 'high', hour: num('hour', 17.25) }); window.gfx = gfx; window.THREE = THREE;
const { scene, mats } = gfx, world = new THREE.Group(); world.position.set(X0, 0, Z0); scene.add(world);
const slope = (x, z) => z * 0.006 + x * 0.003;
function strip(x0, x1, z0, z1, y, mat, opt = {}) {
  const nz = Math.max(1, Math.round((z1 - z0) / 20)), pos = [], idx = [], road = [], nor = [];
  for (let i = 0; i <= nz; i++) for (const x of [x0, x1]) { const z = z0 + (z1 - z0) * i / nz; pos.push(x, slope(x, z) + y, z); nor.push(0, 1, 0); road.push(x, -z, 7, 4); }
  for (let i = 0; i < nz; i++) { const a = i * 2; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); if (opt.road) g.setAttribute('aRoad', new THREE.Float32BufferAttribute(road, 4)); g.setIndex(idx);
  const m = new THREE.Mesh(g, mat); m.receiveShadow = true; if (opt.layer) m.layers.set(1); world.add(m); return m;
}
const road = !P.has('noroad');
strip(-7, 7, -3000, 200, 0, mats.asphalt, { road });
for (const x of [-6.7, 6.6]) strip(x, x + .12, -3000, 200, .006, mats.marking, { road, layer: 1 });
for (const x of [-.18, .06]) strip(x, x + .12, -3000, 200, .006, mats.markingYellow, { road, layer: 1 });
for (let z = 180; z > -900; z -= 9) for (const x of [-3.5, 3.4]) strip(x, x + .12, z - 3, z, .006, mats.marking, { road, layer: 1 });
for (let i = 0; i < 11; i++) strip(-6.4 + i * 1.2, -5.8 + i * 1.2, -34, -30, .006, mats.marking, { road, layer: 1 });
for (const s of [-1, 1]) { // kerbs and sidewalks
  const g = new THREE.BoxGeometry(.18, .32, 3200, 1, 1, 160), p = g.attributes.position, ar = new Float32Array(p.count * 4); for (let i = 0; i < p.count; i++) { const z = p.getZ(i) - 1400, x = p.getX(i) + s * 7.09; p.setXYZ(i, x, p.getY(i) + slope(x, z), z); ar.set([x, -z, 7, 4], i * 4); } if (road) g.setAttribute('aRoad', new THREE.BufferAttribute(ar, 4)); const m = new THREE.Mesh(g, mats.kerb); m.castShadow = true; world.add(m);
  strip(s > 0 ? 7.17 : -9.9, s > 0 ? 9.9 : -7.17, -3000, 200, .15, mats.sidewalk);
}
{ // ground with class splat
  const n = 256, d = new Uint8Array(n * n * 4), S = 4000; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const x = (i + .5) / n * S - S / 2, z = (j + .5) / n * S - 3000; let c = 0; const h = Math.sin(x * .021) + Math.cos(z * .017 + x * .01); if (h > .9) c = 1; if (x > 14 && x < 60 && z > -60 && z < 0) c = 2; if (x < -420) c = 3; d[(j * n + i) * 4 + c] = 255; }
  const t = new THREE.DataTexture(d, n, n); t.magFilter = t.minFilter = THREE.LinearFilter; t.needsUpdate = true; const g = new THREE.PlaneGeometry(S, S, 100, 100).rotateX(-Math.PI / 2), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i) - 1000; p.setXYZ(i, x, slope(x, z) - .04, z); }
  const m = new THREE.Mesh(g, gfx.makeGround(t, X0 - S / 2, Z0 - 3000, S)); m.receiveShadow = true; world.add(m);
}
function building(x, z, w, d, h, style, seed) {
  const pos = [], nor = [], fac = [], inf = [], idx = []; const y0 = slope(x, z) - .1; const c = [[-w / 2, d / 2], [w / 2, d / 2], [w / 2, -d / 2], [-w / 2, -d / 2]];
  for (let i = 0; i < 4; i++) { const a = c[i], b = c[(i + 1) % 4], L = Math.hypot(b[0] - a[0], b[1] - a[1]), n = [(b[1] - a[1]) / -L * -1 * -1, 0, 0]; const nx = (b[1] - a[1]) / L * -1, nz = (b[0] - a[0]) / L; const k = pos.length / 3; for (const [q, u] of [[a, 0], [b, L]]) for (const v of [0, h]) { pos.push(x + q[0], y0 + v, z + q[1]); nor.push(nx, 0, nz); fac.push(u, v, style, seed); inf.push(L, h); } idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  const k = pos.length / 3; for (const q of c) { pos.push(x + q[0], y0 + h, z + q[1]); nor.push(0, 1, 0); fac.push(0, -1, style, seed); inf.push(w, h); } idx.push(k, k + 1, k + 2, k, k + 2, k + 3);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute('aFacade', new THREE.Float32BufferAttribute(fac, 4)); g.setAttribute('aInfo', new THREE.Float32BufferAttribute(inf, 2)); g.setIndex(idx);
  const m = new THREE.Mesh(g, gfx.makeBuilding()); m.castShadow = m.receiveShadow = true; world.add(m);
}
const HT = [18, 7, 7, 10.5, 11.2, 30, 34, 9, 6.2, 11]; for (let i = 0; i < 20; i++) { const s = i % 10, side = i < 10 ? -1 : 1, k = i % 10; building(side * (24 + (s === 5 || s === 6 ? 6 : 0)), -8 - k * 27, side < 0 ? 22 : 18, 20, HT[s], side < 0 ? s : (s + 5) % 10 === 7 ? 4 : (s + 5) % 10, ((i * 37) % 97) / 97); }
{ const g = new THREE.PlaneGeometry(260, 300).rotateX(-Math.PI / 2); const m = new THREE.Mesh(g, mats.water); m.position.set(-200, .2, -80); world.add(m); }
{ // spheres of every material
  const list = ['asphalt', 'marking', 'markingYellow', 'sidewalk', 'kerb', 'buildingPlaster', 'buildingConcrete', 'buildingBrick', 'roof', 'bark', 'metal', 'glass', 'carGlass', 'carbon', 'rubber', 'brakeDisc', 'headlight', 'taillight']; const g = new THREE.SphereGeometry(.42, 48, 32);
  list.forEach((n, i) => { const m = new THREE.Mesh(g, mats[n]); m.position.set(-4.4 + (i % 9) * 1.1, .55 + Math.floor(i / 9) * 1.0, 40); m.castShadow = true; world.add(m); });
  [0xd6dbe0, 0x9b1112, 0x0c3b8c, 0x111214, 0xf0b400, 0x1f6b3a].forEach((c, i) => { const m = new THREE.Mesh(g, mats.carPaint(c)); m.position.set(-2.75 + i * 1.1, 2.55, 40); m.castShadow = true; world.add(m); });
  const orm = gfx.getPBR('brick'); const b = new THREE.Mesh(new THREE.BoxGeometry(1.6, 1.6, 1.6), new THREE.MeshStandardMaterial({ map: orm.map, normalMap: orm.normalMap, roughnessMap: orm.ormMap, aoMap: orm.ormMap })); b.position.set(8.8, .95, 40); b.castShadow = true; world.add(b);
}
const car = new THREE.Group(); { // stand-in car: smooth body, glass bubble, carbon wing, wheels
  const paint = mats.carPaint(num('paint', 0xd6dbe0)); const bg = new THREE.SphereGeometry(1, 72, 40), p = bg.attributes.position; const sp = (v, e) => Math.sign(v) * Math.pow(Math.abs(v), e);
  for (let i = 0; i < p.count; i++) p.setXYZ(i, sp(p.getX(i), .55) * .93, .58 + sp(p.getY(i), .62) * .36, sp(p.getZ(i), .6) * 2.25); bg.computeVertexNormals(); const add = (g, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = m !== mats.carGlass; car.add(o); return o; }; add(bg, paint);
  const c = new THREE.SphereGeometry(1, 48, 32); c.scale(.68, .42, 1.15); add(c, mats.glass, 0, .86, .15); add(new THREE.BoxGeometry(1.75, .04, .34), mats.carbon, 0, 1.24, 2.0); add(new THREE.BoxGeometry(1.86, .05, .5), mats.carbon, 0, .2, -2.05); for (const x of [-.45, .45]) add(new THREE.BoxGeometry(.05, .35, .2), mats.carbon, x, 1.05, 1.95);
  const w = new THREE.CylinderGeometry(.35, .35, .3, 40).rotateZ(Math.PI / 2), d = new THREE.CylinderGeometry(.2, .2, .31, 40).rotateZ(Math.PI / 2); for (const x of [-.86, .86]) for (const z of [-1.23, 1.23]) { add(w, mats.rubber, x, .35, z); add(d, mats.brakeDisc, x * 1.01, .35, z); } for (const x of [-.62, .62]) { add(new THREE.SphereGeometry(.13, 24, 16), mats.headlight, x, .66, -2.08); add(new THREE.BoxGeometry(.5, .05, .05), mats.taillight, x * .8, .72, 2.24); }
}
const cz = num('cz', 12); car.position.set(X0 - 1.75, slope(-1.75, cz), Z0 + cz); if (!P.has('nocar')) { scene.add(car); gfx.setPlayerCar(car); gfx.headlights(car); }
{ const l = []; for (let z = 40; z > -700; z -= 28) for (const s of [-1, 1]) { const y = slope(s * 8, z) + 8.6; l.push(X0 + s * 6.2, y, Z0 + z); const pole = new THREE.Mesh(new THREE.CylinderGeometry(.06, .09, 8.6, 8), mats.metal); pole.position.set(s * 8, y - 4.3, z); pole.castShadow = true; world.add(pole); const h = new THREE.Mesh(new THREE.BoxGeometry(.7, .08, .22), mats.lampGlow); h.position.set(s * 6.3, y, z); world.add(h); const a = new THREE.Mesh(new THREE.BoxGeometry(1.9, .07, .07), mats.metal); a.position.set(s * 7.1, y + .06, z); world.add(a); } gfx.lampPool.addBatch('t', l); }
{ // leaf-card trees and grass tufts
  const card = new THREE.PlaneGeometry(1.7, 1.7), im = new THREE.InstancedMesh(card, mats.treeLeaf, 260 * 8), o = new THREE.Object3D(); let k = 0; const R = (s => () => (s = (s * 16807) % 2147483647) / 2147483647)(77); im.castShadow = true; im.frustumCulled = false;
  for (let t = 0; t < 8; t++) { const x = t % 2 ? 11.6 : -11.6, z = 22 - t * 19; const tr = new THREE.Mesh(new THREE.CylinderGeometry(.16, .26, 3.6, 12), mats.bark); tr.position.set(x, 1.8 + slope(x, z), z); tr.castShadow = true; world.add(tr); for (let i = 0; i < 260; i++) { const a = R() * 6.283, b = Math.acos(2 * R() - 1), r = 2.6 * Math.cbrt(R() * .7 + .3); o.position.set(x + Math.sin(b) * Math.cos(a) * r, 5 + Math.cos(b) * r * .8 + slope(x, z), z + Math.sin(b) * Math.sin(a) * r); o.rotation.set(R() * 1.6 - .8, R() * 6.283, R() * 1.6 - .8); o.updateMatrix(); im.setMatrixAt(k++, o.matrix); } } world.add(im);
  const bg = new THREE.PlaneGeometry(.045, .34, 1, 3).translate(0, .17, 0), gm = new THREE.InstancedMesh(bg, mats.grassBlade, 9000); for (let i = 0; i < 9000; i++) { const s = R() < .5 ? -1 : 1, x = s * (10 + R() * 4), z = 26 - R() * 46; o.position.set(x, slope(x, z) - .05, z); o.rotation.set(R() * .7 - .35, R() * 6.283, 0); o.scale.setScalar(.5 + R() * .8); o.updateMatrix(); gm.setMatrixAt(i, o.matrix); } gm.layers.set(1); gm.frustumCulled = false; world.add(gm);
}
const V = { chase: [-1.75, 2.0, cz + 6.2, -1.75, .95, cz - 6], side: [3.6, 1.25, cz + 3.2, -1.6, .6, cz - .6], spheres: [0, 1.9, 45, 0, 1.4, 40], street: [3.2, 1.7, 26, -6, 3.4, -20], facade: [4, 3.2, -4, -14, 4.2, -30], left: [-1, 2.2, -92, -20, 5.2, -116], right: [1, 2.2, -2, 18, 6, -36], road: [1.5, .9, 10, .5, 0, 3], lake: [-66, 2.4, 30, -210, 1, -130], high: [0, 60, 120, 0, 0, -400], sun: [0, 1.7, 0, -30, 4.4, 1.5], far: [2.5, 1.5, 0, 2.2, 1.2, -100] };
const v = V[P.get('cam') || 'chase'] || P.get('cam').split(',').map(Number); gfx.camera.position.set(X0 + v[0], v[1] + slope(v[0], v[2]), Z0 + v[2]); gfx.camera.lookAt(X0 + v[3], v[4] + slope(v[3], v[5]), Z0 + v[5]); if (P.has('fov')) { gfx.camera.fov = num('fov'); gfx.camera.updateProjectionMatrix(); }
if (P.has('wet') || P.has('fog')) gfx.setWeather({ wet: num('wet', 0), fog: num('fog', 0) }, true);
if ((P.get('cam') || '') === 'lake') gfx.setReflectionPlane(.2, null, { water: true }); else gfx.setReflectionPlane(slope(v[0], v[2] - 6), { x: -.003, y: 1, z: -.006 });
gfx.debug = num('dbg', 0); for (const k of ['ao', 'shafts', 'motionBlur', 'bloom', 'exposure', 'vignette', 'reflections']) if (P.has(k)) gfx.settings[k] = num(k);
gfx.resize(innerWidth, innerHeight, num('dpr', 1)); const speed = num('v', 0), N = num('n', 3); let i = 0; window.log = { bake: performance.now() - t0 };
const f = new THREE.Vector3(); function step() { if (speed) { const d = speed / 60; gfx.camera.position.z -= d; car.position.z -= d; car.position.y = slope(-1.75, car.position.z - Z0); gfx.camera.position.y -= d * .006; } f.copy(car.position); if (P.has('nocar') || !['chase', 'side'].includes(P.get('cam') || 'chase')) { f.copy(gfx.camera.position); f.y -= 1.5; } gfx.update(1 / 60, f); gfx.render(1 / 60); if (++i < N) requestAnimationFrame(step); else { const px = new Uint8Array(4), gl = gfx.renderer.getContext(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); Object.assign(window.log, gfx.stats, { total: performance.now() - t0, programs: gfx.renderer.info.programs.length, err: gl.getError() }); window.done = true; if (P.has('loop')) requestAnimationFrame(step); } } step();
