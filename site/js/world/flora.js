// Trees (LOD0 / LOD1 instances near the camera, baked impostors beyond), and grass blades around the camera.
import * as THREE from 'three';
import { hash } from './geom.js';

export const SPECIES = ['neem', 'peepal', 'gulmohar', 'amaltas', 'eucalyptus', 'palm', 'shrub'];
// height, trunk radius, crown centre (fraction of h), crown half sizes, leaf cards, card size, tint, bloom tint, share in bloom
const SP = [
  { h: 11, r: .30, c: .64, rx: 4.6, ry: 3.6, n: 230, s: 2.0, t: [.92, 1.0, .75] },
  { h: 13, r: .52, c: .62, rx: 6.2, ry: 4.7, n: 290, s: 2.4, t: [.86, 1.06, .88] },
  { h: 9, r: .30, c: .72, rx: 5.8, ry: 2.1, n: 230, s: 1.9, t: [1.15, 1.10, .72], b: [5.2, .62, .32], bs: .22 },
  { h: 8.5, r: .20, c: .62, rx: 3.3, ry: 2.9, n: 160, s: 1.7, t: [1.12, 1.12, .8], b: [4.2, 2.6, .5], bs: .20 },
  { h: 19, r: .30, c: .68, rx: 2.9, ry: 6.2, n: 210, s: 1.9, t: [.95, .98, .98] },
  { h: 10, r: .22, c: .93, rx: 3.0, ry: 1.2, n: 0, s: 1, t: [1.0, 1.1, .8] },
  { h: 1.9, r: .05, c: .5, rx: 1.15, ry: .85, n: 60, s: 1.0, t: [.95, 1.06, .72] },
];
export const treeHeight = s => SP[s].h;

class G {                                                            // tiny indexed geometry writer with uv
  constructor() { this.p = []; this.n = []; this.u = []; this.i = []; }
  v(x, y, z, nx, ny, nz, u, v) { this.p.push(x, y, z); this.n.push(nx, ny, nz); this.u.push(u, v); return this.p.length / 3 - 1; }
  geo() { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(this.n, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(this.u, 2)); g.setIndex(this.i); g.computeBoundingSphere(); return g; }
  tube(P, R, k) { let base = -1; for (let j = 0; j < P.length; j++) { const a = P[Math.max(0, j - 1)], b = P[Math.min(P.length - 1, j + 1)], d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], l = Math.hypot(...d) || 1; d[0] /= l; d[1] /= l; d[2] /= l; let ux = d[1], uy = -d[0], uz = 0; const ul = Math.hypot(ux, uy); if (ul < .1) { ux = 1; uy = 0; } else { ux /= ul; uy /= ul; } const vx = d[1] * uz - d[2] * uy, vy = d[2] * ux - d[0] * uz, vz = d[0] * uy - d[1] * ux; const o = this.p.length / 3; for (let q = 0; q <= k; q++) { const t = q / k * 6.28318, c = Math.cos(t), s = Math.sin(t), nx = ux * c + vx * s, ny = uy * c + vy * s, nz = uz * c + vz * s; this.v(P[j][0] + nx * R[j], P[j][1] + ny * R[j], P[j][2] + nz * R[j], nx, ny, nz, q / k, j); } if (base >= 0) for (let q = 0; q < k; q++) this.i.push(base + q, o + q, base + q + 1, base + q + 1, o + q, o + q + 1); base = o; } }
  card(c, n, s, rnd) { const l = Math.hypot(...n) || 1, a = [n[0] / l, n[1] / l, n[2] / l]; const f = [a[0] + (rnd() - .5) * 1.1, a[1] + (rnd() - .5) * 1.1, a[2] + (rnd() - .5) * 1.1], fl = Math.hypot(...f) || 1; f[0] /= fl; f[1] /= fl; f[2] /= fl; const r = rnd() * 6.283, w = Math.abs(f[1]) > .9 ? [1, 0, 0] : [0, 1, 0]; let u = [f[1] * w[2] - f[2] * w[1], f[2] * w[0] - f[0] * w[2], f[0] * w[1] - f[1] * w[0]]; const ul = Math.hypot(...u); u = u.map(q => q / ul); const v = [f[1] * u[2] - f[2] * u[1], f[2] * u[0] - f[0] * u[2], f[0] * u[1] - f[1] * u[0]], C = Math.cos(r) * s / 2, S = Math.sin(r) * s / 2, X = u.map((q, k) => q * C + v[k] * S), Y = u.map((q, k) => -q * S + v[k] * C); const id = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([p, q]) => this.v(c[0] + X[0] * p + Y[0] * q, c[1] + X[1] * p + Y[1] * q, c[2] + X[2] * p + Y[2] * q, a[0], a[1], a[2], (p + 1) / 2, (q + 1) / 2)); this.i.push(id[0], id[1], id[2], id[0], id[2], id[3]); }
}
/** procedural tree: {bark, leaf} geometries. lod 0 full, 1 coarse */
export function makeTree(sp, lod) {
  const S = SP[sp]; let q = sp * 97 + 5; const rnd = () => hash(q++, sp + 11), B = new G(), L = new G(); const cy = S.h * S.c, k = lod ? 5 : 9;
  if (sp === 5) {                                                    // royal / date palm
    const P = [], R = []; for (let j = 0; j <= 7; j++) { P.push([Math.sin(j * .4) * .12, j / 7 * cy - .3 * !j, 0]); R.push(S.r * (j < 2 ? 1.25 - j * .1 : 1 - j * .05)); } B.tube(P, R, k); const nf = lod ? 9 : 16; for (let f = 0; f < nf; f++) { const a = f / nf * 6.283 + rnd(), up = .9 - 1.1 * (f % 4) / 3, c = Math.cos(a), s = Math.sin(a), seg = lod ? 2 : 4; let x = 0, y = cy, el = up, pr = null; for (let j = 0; j <= seg; j++) { const t = j / seg, w = .75 * Math.sin(.35 + t * 2.6), o = [c * x, y, s * x]; const row = [L.v(o[0] - s * w, o[1] - w * .35, o[2] + c * w, c * .3, .9, s * .3, .02, .05 + t * .9), L.v(o[0], o[1], o[2], 0, 1, 0, .5, .05 + t * .9), L.v(o[0] + s * w, o[1] - w * .35, o[2] - c * w, c * .3, .9, s * .3, .98, .05 + t * .9)]; if (pr) for (let e = 0; e < 2; e++) L.i.push(pr[e], row[e], pr[e + 1], pr[e + 1], row[e], row[e + 1]); pr = row; const st = 3.3 / seg; x += Math.cos(el) * st; y += Math.sin(el) * st; el -= 1.5 / seg; } }
    return { bark: B.geo(), leaf: L.geo() };
  }
  const nb = sp === 6 ? 3 : lod ? 9 : 13, blobs = []; for (let j = 0; j < nb; j++) { const a = j * 2.39996 + rnd(), e = (j + .5) / nb * 2 - 1, ce = Math.sqrt(1 - e * e), f = .62 + .12 * rnd(); blobs.push([Math.cos(a) * ce * S.rx * f, cy + e * S.ry * f, Math.sin(a) * ce * S.rx * f, (S.rx + S.ry) / 2 * (.40 + .14 * rnd())]); }
  if (sp !== 6) { const lean = (rnd() - .5) * .8, fork = S.h * S.c - S.ry * (sp === 4 ? .5 : .82); B.tube([[0, -.3, 0], [0, .15, 0], [lean * .1, fork * .5, 0], [lean * .4, fork, .1], [lean * .6, (fork + cy) / 2 + .3, .15], [lean, cy + S.ry * .35, 0]], [S.r * 1.6, S.r * 1.15, S.r * .92, S.r * .85, S.r * .5, S.r * .16], k); if (!lod) for (let j = 0; j < Math.min(8, nb); j++) { const b = blobs[j], f = .55 + .4 * rnd(); B.tube([[lean * .4, fork * (.92 + .08 * f), .05], [b[0] * .45, fork + (b[1] - fork) * .45 + .3, b[2] * .45], [b[0], b[1], b[2]]], [S.r * .5, S.r * .3, S.r * .1], 5); } }
  const n = lod ? Math.round(S.n * .30) : S.n, sz = lod ? S.s * 1.65 : S.s; for (let j = 0; j < n; j++) { const b = blobs[j % nb], a = rnd() * 6.283, e = rnd() * 1.75 - .75, ce = Math.sqrt(Math.max(0, 1 - e * e)), f = .72 + .3 * rnd(), d = [Math.cos(a) * ce, e, Math.sin(a) * ce], c = [b[0] + d[0] * b[3] * f, b[1] + d[1] * b[3] * f * .85, b[2] + d[2] * b[3] * f]; const o = [c[0] / S.rx, (c[1] - cy) / S.ry + .25, c[2] / S.rx]; L.card(c, [d[0] * .55 + o[0] * .8, d[1] * .55 + o[1] * .8, d[2] * .55 + o[2] * .8], sz * (.8 + .4 * rnd()), rnd); }
  return { bark: sp === 6 ? null : B.geo(), leaf: L.geo() };
}

/** dynamic instanced set made of several parts */
export class InstSet {
  constructor(scene, parts, cap, { cast = true, color = false, name = '', shadow = false } = {}) {
    this.cap = cap; this.n = 0; this.m = new THREE.InstancedBufferAttribute(new Float32Array(cap * 16), 16).setUsage(THREE.DynamicDrawUsage); this.c = color ? new THREE.InstancedBufferAttribute(new Float32Array(cap * 3), 3).setUsage(THREE.DynamicDrawUsage) : null;
    this.meshes = parts.map(p => { const g = p.geometry, im = new THREE.InstancedMesh(g, p.material, 1); im.instanceMatrix = this.m; if (color && p.color !== false) im.instanceColor = this.c; im.count = 0; im.frustumCulled = false; im.castShadow = cast && p.cast !== false; im.receiveShadow = true; im.matrixAutoUpdate = false; im.name = name; if (p.layer !== undefined) im.layers.set(p.layer); if (shadow) { im.onBeforeRender = () => { im.userData.n = im.count; im.count = 0; }; im.onAfterRender = () => { im.count = im.userData.n; }; } scene.add(im); return im; });
  }
  begin() { this.n = 0; }
  add(x, y, z, cs, sn, sx, sy = sx, r = 1, g = 1, b = 1, sz = sx) { if (this.n >= this.cap) return; const o = this.n * 16, A = this.m.array; A[o] = cs * sx; A[o + 1] = 0; A[o + 2] = -sn * sx; A[o + 3] = 0; A[o + 4] = 0; A[o + 5] = sy; A[o + 6] = 0; A[o + 7] = 0; A[o + 8] = sn * sz; A[o + 9] = 0; A[o + 10] = cs * sz; A[o + 11] = 0; A[o + 12] = x; A[o + 13] = y; A[o + 14] = z; A[o + 15] = 1; if (this.c) { const q = this.n * 3, C = this.c.array; C[q] = r; C[q + 1] = g; C[q + 2] = b; } this.n++; }
  end() { this.m.clearUpdateRanges(); this.m.addUpdateRange(0, this.n * 16); this.m.needsUpdate = true; if (this.c) { this.c.clearUpdateRanges(); this.c.addUpdateRange(0, this.n * 3); this.c.needsUpdate = true; } for (const m of this.meshes) { m.count = this.n; m.visible = this.n > 0; } }
  dispose() { for (const m of this.meshes) { m.parent?.remove(m); m.dispose(); } }
}

const tint = (sp, seed, o, S = SP[sp]) => { const v = .82 + .36 * ((seed * 37 & 255) / 255), w = (seed * 91 & 255) / 255; const t = S.b && w < S.bs ? S.b : S.t; o[0] = t[0] * v * (.94 + .12 * w); o[1] = t[1] * v; o[2] = t[2] * v; return o; };

export class Flora {
  constructor(gfx, props) {
    this.gfx = gfx; this.scene = gfx.scene; this.mat = gfx.mats; this.sets = []; this.tiles = new Map(); this.R0 = 60; this.R1 = 150; this.last = [1e9, 0, 0, 0]; this.glb = props || {}; this.pal = SP.map((s, i) => this.glb[SPECIES[i] + '_lod0'] ? { t: [1, 1, .94] } : s); this.c = [1, 1, 1]; this.quads = new THREE.PlaneGeometry(1, 1).translate(0, .5, 0);
    for (let s = 0; s < 7; s++) this.sets.push([0, 1].map(l => { const p = this.parts(s, l); return new InstSet(this.scene, p, l ? 900 : 260, { color: true, name: `tree-${SPECIES[s]}-${l}`, cast: !!l && s < 6 }); })); this.shade = this.sets.map((_, s) => new InstSet(this.scene, this.parts(s, 1), 260, { name: `treeshade-${SPECIES[s]}`, shadow: true }));      // near trees are drawn in full but cast the shadow of their light version
    this.bake(); this.impMat = this.impostorMaterial();
  }
  parts(s, l) {
    const g = this.glb[`${SPECIES[s]}_lod${l}`]; if (g) return g; const t = makeTree(s, l), o = [{ geometry: t.leaf, material: this.mat.treeLeaf }]; if (t.bark) o.push({ geometry: t.bark, material: this.mat.bark, color: false }); return o;
  }
  /** renders every species from three sides into an albedo and a normal atlas */
  bake() {
    const r = this.gfx.renderer, C = 192, V = 3, W = C * 7, H = C * V, mk = cs => new THREE.WebGLRenderTarget(W, H, { colorSpace: cs, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, anisotropy: 4 }); const A = this.rtA = mk(THREE.SRGBColorSpace), N = this.rtN = mk(THREE.NoColorSpace); this.size = [];
    const cam = new THREE.OrthographicCamera(), sc = new THREE.Scene(), prevT = r.getRenderTarget(), ac = r.autoClear, cc = r.getClearColor(new THREE.Color()), ca = r.getClearAlpha(), sm = r.shadowMap.autoUpdate, tm = r.toneMapping; r.toneMapping = THREE.NoToneMapping; r.shadowMap.autoUpdate = false; r.autoClear = false;
    const M = pass => (m, wood) => new THREE.ShaderMaterial({ side: THREE.DoubleSide, fog: false, toneMapped: false, vertexColors: !!m.vertexColors, uniforms: { map: { value: wood ? null : m.map }, has: { value: !wood && m.map ? 1 : 0 }, col: { value: wood ? new THREE.Color(.17, .135, .10) : m.color ? m.color.clone() : new THREE.Color(1, 1, 1) }, yr: { value: new THREE.Vector2(0, 1) } },
      vertexShader: 'varying vec2 u; varying vec3 n; varying vec3 p; varying vec3 vc; void main(){ vc=vec3(1.);\n#ifdef USE_COLOR\n vc=color.rgb;\n#endif\n#ifdef USE_COLOR_ALPHA\n vc=color.rgb;\n#endif\n u=uv; n=normalMatrix*normal; p=(modelMatrix*vec4(position,1.)).xyz; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
      fragmentShader: `uniform sampler2D map; uniform float has; uniform vec3 col; uniform vec2 yr; varying vec2 u; varying vec3 n; varying vec3 p; varying vec3 vc; void main(){ vec4 c=has>.5?texture2D(map,u):vec4(1.); if(c.a<.45) discard; vec3 m=normalize(n); float ao=mix(.55,1.05,smoothstep(yr.x,yr.y,p.y)); gl_FragColor=${pass ? 'vec4(m*.5+.5,1.)' : 'vec4(c.rgb*col*ao*vc,1.)'}; }` });
    for (const [rt, pass] of [[A, 0], [N, 1]]) {
      r.setRenderTarget(rt); if (pass) r.setClearColor(0x8080ff, 0); else r.setClearColor(0x1c260c, 0); r.clear(); const mm = M(pass);
      for (let s = 0; s < 7; s++) {
        const g = new THREE.Group(), tmp = [], sphere = new THREE.Box3(); for (const p of this.sets[s][0].meshes) { p.geometry.computeBoundingBox(); sphere.union(p.geometry.boundingBox); } const rad = Math.max(-sphere.min.x, sphere.max.x, -sphere.min.z, sphere.max.z) * 1.02, top = sphere.max.y * 1.01; this.size[s] = [rad * 2, top];
        for (const p of this.sets[s][0].meshes) { const wood = !p.instanceColor, m = mm(p.material, wood); m.uniforms.yr.value.set(top * .2, top * .8); tmp.push(m); g.add(new THREE.Mesh(p.geometry, m)); } sc.add(g);
        cam.left = -rad; cam.right = rad; cam.bottom = 0; cam.top = top; cam.near = 0; cam.far = 80; cam.position.set(0, 0, 40); cam.updateProjectionMatrix(); cam.updateMatrixWorld(); for (let v = 0; v < V; v++) { g.rotation.y = v * 2.1; g.updateMatrixWorld(true); rt.viewport.set(s * C + 2, v * C + 2, C - 4, C - 4); rt.scissor.copy(rt.viewport); rt.scissorTest = true; r.setRenderTarget(rt); r.render(sc, cam); } sc.remove(g); tmp.forEach(m => m.dispose());
      }
      rt.viewport.set(0, 0, W, H); rt.scissorTest = false; r.setRenderTarget(rt); r.setRenderTarget(null);
    }
    // mip chains: three only builds them for the last render call, which is the one above
    r.setRenderTarget(prevT); r.autoClear = ac; r.setClearColor(cc, ca); r.shadowMap.autoUpdate = sm; r.toneMapping = tm;
  }
  impostorMaterial() {
    const m = new THREE.MeshStandardMaterial({ map: this.rtA.texture, roughness: .8, metalness: 0, alphaTest: .4 }); m.name = 'treeImpostor'; m.defines = { ...m.defines, GFX_TRANSLUCENT: '', gfxTransCol: '(diffuseColor.rgb*vec3(1.1,1.25,.5))' }; const U = this.U = { impN: { value: this.rtN.texture }, impS: { value: this.size.map(s => new THREE.Vector2(s[0], s[1])) }, impF: { value: new THREE.Vector4(1, 2, 1e4, 1e4) }, impT: { value: this.pal.map(s => new THREE.Vector3(...s.t)) }, impB: { value: this.pal.map(s => new THREE.Vector4(...(s.b || s.t), s.bs || 0)) } };
    m.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, U); sh.vertexShader = sh.vertexShader.replace('#include <common>', `#include <common>
attribute vec4 iPos; attribute vec4 iVar; uniform vec2 impS[7]; uniform vec4 impF; uniform vec3 impT[7]; uniform vec4 impB[7]; varying vec3 vR,vF; varying vec3 vTint; varying float vK; vec3 impO; float impW;`)
        .replace('#include <beginnormal_vertex>', `int sp=int(iVar.x+.5); impO=(modelMatrix*vec4(iPos.xyz,1.)).xyz; vec3 toC=cameraPosition-impO; float dC=length(toC.xz); vF=normalize(vec3(toC.x,0.,toC.z)+vec3(1e-4,0.,0.)); vR=vec3(vF.z,0.,-vF.x); vK=mix(1.,smoothstep(impF.x,impF.y,dC),iVar.z)*smoothstep(impF.w,impF.z,dC);
vec3 objectNormal=vF; float sd=iVar.y; vTint=mix(impT[sp],impB[sp].rgb,step(fract(sd*91.),impB[sp].w))*(.82+.36*fract(sd*37.));`)
        .replace('#include <begin_vertex>', `float fl=fract(sd*7.)>.5?-1.:1.; vR*=fl; vec3 transformed=iPos.xyz+(vR*fl)*(position.x*impS[sp].x*iPos.w)+vec3(0.,position.y*impS[sp].y*iPos.w,0.); if(vK<=0.) transformed=iPos.xyz-vec3(0.,99.,0.);`)
        .replace('#include <uv_vertex>', '#include <uv_vertex>\n vMapUv=vec2((float(int(iVar.x+.5))+.5+((fract(iVar.y*7.)>.5?-1.:1.)*position.x)*.979)/7.,(floor(fract(iVar.y*13.)*2.99)+.0105+position.y*.979)/3.);');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D impN; varying vec3 vR,vF; varying vec3 vTint; varying float vK;')
        .replace('#include <map_fragment>', `vec4 iT=texture2D(map,vMapUv); diffuseColor=vec4(iT.rgb/max(iT.a,.35)*vTint,iT.a*1.25); if(vK<.999&&fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(0.06711056,0.00583715))))>vK) discard;`)
        .replace('#include <normal_fragment_maps>', `{ vec3 q=texture2D(impN,vMapUv).xyz*2.-1.; vec3 w=normalize(vR*q.x+vec3(0.,1.,0.)*q.y+vF*max(q.z,.05)); normal=normalize((viewMatrix*vec4(w,0.)).xyz); }`);
    }; m.customProgramCacheKey = () => 'world-impostor'; return m;
  }
  /** static billboards of one block. flagged ones hand over to real meshes close to the camera */
  billboards(trees, ox, oz, near, keep) {
    let n = 0; const N = trees.length / 7, step = keep < 1 ? 1 / keep : 1; if (!N) return null; const P = new Float32Array(N * 4), V = new Float32Array(N * 4); for (let i = 0; i < N; i++) { const o = i * 7, s = keep < 1 && (trees[o + 6] / 255) > keep ? 0 : 1; P[n * 4] = trees[o] - ox; P[n * 4 + 1] = trees[o + 1]; P[n * 4 + 2] = trees[o + 2] - oz; P[n * 4 + 3] = trees[o + 3] * s * (keep < 1 ? 1.12 : 1); V[n * 4] = trees[o + 5]; V[n * 4 + 1] = trees[o + 6] / 255; V[n * 4 + 2] = near ? 1 : 0; n++; }
    const g = new THREE.InstancedBufferGeometry(); g.index = this.quads.index; for (const a of ['position', 'normal', 'uv']) g.setAttribute(a, this.quads.attributes[a]); const ip = new THREE.InstancedBufferAttribute(P, 4); g.setAttribute('iPos', ip); g.setAttribute('iVar', new THREE.InstancedBufferAttribute(V, 4)); g.instanceCount = n; const m = new THREE.Mesh(g, this.impMat); m.position.set(ox, 0, oz); m.updateMatrix(); m.matrixAutoUpdate = false; m.userData.scale = P.slice(); m.name = 'billboards'; return m;
  }
  configure(q) { this.q = q; this.R0 = q.tree0; this.R1 = q.tree1; this.U.impF.value.set(q.tree1 - 34, q.tree1 - 8, q.r[2] * .8, q.r[2] * 1.02); this.last[0] = 1e9; this.grassConfigure(q); }
  addTile(k, t) { this.tiles.set(k, t); this.last[0] = 1e9; } removeTile(k) { this.tiles.delete(k); this.last[0] = 1e9; }
  update(cam, dir, vel) {
    const l = this.last; if (Math.hypot(cam.x - l[0], cam.z - l[1]) < 2.5 && dir.x * l[2] + dir.z * l[3] > .992) return; l[0] = cam.x; l[1] = cam.z; l[2] = dir.x; l[3] = dir.z;
    for (const s of this.sets) { s[0].begin(); s[1].begin(); } for (const s of this.shade) s.begin(); const R0 = this.R0, R1 = this.R1, r2 = R1 * R1, a2 = R0 * R0, C = this.c;
    for (const t of this.tiles.values()) { const dx = Math.max(0, Math.abs(cam.x - t.cx) - 125), dz = Math.max(0, Math.abs(cam.z - t.cz) - 125); if (dx * dx + dz * dz > r2) continue; const A = t.trees; for (let o = 0; o < A.length; o += 7) { const x = A[o] - cam.x, z = A[o + 2] - cam.z, d = x * x + z * z; if (d > r2) continue; const f = x * dir.x + z * dir.z; if (f < -26 && d > 2500 || f < 0 && f * f > d * .5 && d > 1600 && f < -45) continue; const sp = A[o + 5]; tint(sp, A[o + 6], C, this.pal[sp]); const s = A[o + 3]; const cs = Math.cos(A[o + 4]), sn = Math.sin(A[o + 4]), w = s * (.92 + .16 * ((A[o + 6] * 53 & 255) / 255)); if (d < a2) { this.sets[sp][0].add(A[o], A[o + 1], A[o + 2], cs, sn, w, s, C[0], C[1], C[2]); this.shade[sp].add(A[o], A[o + 1], A[o + 2], cs, sn, w, s); } else this.sets[sp][1].add(A[o], A[o + 1], A[o + 2], cs, sn, w, s, C[0], C[1], C[2]); } }
    for (const s of this.sets) { s[0].end(); s[1].end(); } for (const s of this.shade) s.end();
  }
  // ---- grass: 6 m cells wrapped around the camera, filled a few per frame
  grassConfigure(q) {
    this.gs?.dispose(); this.gs = null; if (!q.grass) return; const S = this.gCell = 6, n = this.gN = Math.ceil(q.grassR * 2 / S), k = this.gK = q.grass, g = new G(); for (let b = 0; b < 7; b++) { const a = b * 2.4, r = .16 * Math.sqrt(hash(b, 3)), x = Math.cos(a) * r, z = Math.sin(a) * r, h = .10 + .10 * hash(b, 5), w = .008 + .005 * hash(b, 6), d = hash(b, 7) * 6.28, c = Math.cos(d), s = Math.sin(d), bend = .05 + .06 * hash(b, 8); const p = [0, 1, 2].map(j => { const t = j / 2, ww = w * (1 - t * .55), ox = x + s * bend * t * t, oz = z + -c * bend * t * t; return [g.v(ox - c * ww, h * t, oz - s * ww, s, .5, -c, 0, t), g.v(ox + c * ww, h * t, oz + s * ww, s, .5, -c, 1, t)]; }); for (let j = 0; j < 2; j++) g.i.push(p[j][0], p[j][1], p[j + 1][1], p[j][0], p[j + 1][1], p[j + 1][0]); }
    this.gs = new InstSet(this.scene, [{ geometry: g.geo(), material: this.mat.grassBlade, cast: false, layer: this.gfx.LAYER_NO_REFLECT ?? 1 }], n * n * k, { name: 'grass', cast: false }); this.gs.meshes[0].castShadow = false; this.gKey = new Int32Array(n * n * 2).fill(1e8);
  }
  updateGrass(cam, city, budget = 24) {
    const G_ = this.gs; if (!G_) return; const S = this.gCell, n = this.gN, k = this.gK, cx = Math.floor(cam.x / S), cz = Math.floor(cam.z / S), h = n >> 1; let done = 0, lo = 1e9, hi = -1; G_.m.clearUpdateRanges(); const A = G_.m.array;
    for (let r = 0; r <= h && done < budget; r++) for (let j = -r; j <= r && done < budget; j++) for (let i = -r; i <= r; i++) { if (Math.max(Math.abs(i), Math.abs(j)) !== r || i >= n - h || j >= n - h) continue; const X = cx + i, Z = cz + j, u = ((X % n) + n) % n, v = ((Z % n) + n) % n, c = v * n + u; if (this.gKey[2 * c] === X && this.gKey[2 * c + 1] === Z) continue;
      const tx = Math.floor((X + .5) * S / 250), tz = Math.floor((Z + .5) * S / 250), t = this.tiles.get(tx + ',' + tz); if (!t || !t.grass) continue; this.gKey[2 * c] = X; this.gKey[2 * c + 1] = Z; done++;
      for (let q = 0; q < k; q++) { const a = hash(X * 131 + q, Z * 17), b = hash(X * 7 + q * 3, Z * 191), x = (X + a) * S, z = (Z + b) * S, gu = Math.floor((x - tx * 250) / 1.25), gv = Math.floor((z - tz * 250) / 1.25), o = (c * k + q) * 16, d = gu >= 0 && gv >= 0 && gu < 200 && gv < 200 ? t.grass[gv * 200 + gu] / 255 : 0, e = hash(q * 13 + X, Z * 29 + q), s = e < d ? .55 + .75 * hash(q + X * 3, Z * 5) : 0, an = e * 40, cs = Math.cos(an) * s * 1.15, sn = Math.sin(an) * s * 1.15; A[o] = cs; A[o + 2] = -sn; A[o + 5] = s; A[o + 8] = sn; A[o + 10] = cs; A[o + 12] = x; A[o + 13] = s ? city.height(x, z) - .055 : -999; A[o + 14] = z; A[o + 15] = 1; }
      G_.m.addUpdateRange(c * k * 16, k * 16); if (done >= budget) break; }
    if (done) G_.m.needsUpdate = true; for (const m of G_.meshes) { m.count = n * n * k; m.visible = true; }
  }
  dispose() { for (const s of this.sets) for (const i of s) i.dispose(); for (const s of this.shade) s.dispose(); this.gs?.dispose(); this.rtA.dispose(); this.rtN.dispose(); this.impMat.dispose(); }
}
