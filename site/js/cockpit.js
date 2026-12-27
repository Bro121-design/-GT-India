// The detailed cabin, drawn only in the cockpit camera: instruments, screens, mirrors, wheel, paddles, pedals and the hanging tassel.
//   const cp = new Cockpit(gfx, await loadGLB('./assets/interior.glb')); view.root.add(cp.root); cp.setVisible(on); cp.update(state, night, dt, extra)
// Everything opaque shares one material: a small texture array of tileable surfaces, and colour, roughness, metal and glow packed per vertex.
import * as THREE from 'three';

const LAYERS = 8, N = 256, TILE = .128, D2R = Math.PI / 180;

/** grey sheet (4x4 cells: heights on top, tones below) -> array texture: tone, normal x, normal y, roughness offset */
function detailArray(img) {
  const c = document.createElement('canvas'); c.width = c.height = N * 4; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(img, 0, 0); const s = x.getImageData(0, 0, N * 4, N * 4).data, W = N * 4, d = new Uint8Array(N * N * 4 * LAYERS);
  const bump = [.35, .42, .5, .6, .3, 1.0, 1.2, .9], ro = [.10, .30, .06, .22, .30, .2, .1, .2];                   // strength of relief and how much tone moves the gloss
  for (let l = 0; l < LAYERS; l++) {
    const ox = (l % 4) * N, oy = (l >> 2) * N, h = (i, j) => s[((oy + (j & 255)) * W + ox + (i & 255)) * 4], o0 = l * N * N * 4, k = bump[l];
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const o = o0 + (j * N + i) * 4, t = s[((oy + j + N * 2) * W + ox + i) * 4], gx = (h(i + 1, j) - h(i - 1, j)) * k, gy = (h(i, j + 1) - h(i, j - 1)) * k;
      d[o] = t; d[o + 1] = Math.max(0, Math.min(255, 128 - gx)); d[o + 2] = Math.max(0, Math.min(255, 128 - gy)); d[o + 3] = Math.max(0, Math.min(255, 128 - (h(i, j) - 128) * ro[l]));
    }
  }
  const a = new THREE.DataArrayTexture(d, N, N, LAYERS); a.format = THREE.RGBAFormat; a.wrapS = a.wrapT = THREE.RepeatWrapping; a.minFilter = THREE.LinearMipmapLinearFilter; a.magFilter = THREE.LinearFilter; a.generateMipmaps = true; a.anisotropy = 4; a.needsUpdate = true; return a;
}

const VS_PARS = `attribute vec4 _base; attribute vec4 _mat; varying vec4 vBase; varying vec4 vPk; varying vec2 vDU;\n`;
const VS = `#include <begin_vertex>\n vBase = _base; vPk = _mat; vDU = (uv * 16. - 4.) / ${TILE};`;
// window light reaches each spot only in part: the baked share dims sky light, and mirror-like reflections a little more
const OCC = `{ float occ = vBase.a, dk = .22 + .78 * smoothstep( .05, .6, occ ); const vec3 LW = vec3( .3, .59, .11 ); vec3 al = material.diffuseColor + 1e-4, fill = uFill * ( .5 + .5 * occ );
  // seats, pillars and wing stand in the way of a low sun; warm light is held back a little so that black trim stays black at sunset
  vec3 ld = reflectedLight.directDiffuse / al, li = reflectedLight.indirectDiffuse / al; ld = mix( vec3( dot( ld, LW ) ), ld, .45 ) * dk; li = mix( vec3( dot( li, LW ) ), li, .6 ) * occ; reflectedLight.directDiffuse = ld * al; reflectedLight.indirectDiffuse = ( li + fill ) * al;
  reflectedLight.directSpecular *= dk * SUNSPEC; float so = saturate( pow( saturate( dot( geometryNormal, geometryViewDir ) ) + occ, exp2( -16. * material.roughness - 1. ) ) - 1. + occ ); reflectedLight.indirectSpecular = reflectedLight.indirectSpecular * so + fill * material.specularColor * .5; }`;

function cabinMaterial(u) {
  const m = new THREE.MeshStandardMaterial({ name: 'cabin', roughness: 1, metalness: 1, fog: false });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = VS_PARS + s.vertexShader.replace('#include <begin_vertex>', VS);
    s.fragmentShader = `uniform highp sampler2DArray uDetail; uniform float uGlow; uniform vec3 uFill; varying vec4 vBase; varying vec4 vPk; varying vec2 vDU;\n` + s.fragmentShader
      .replace('#include <color_fragment>', `vec4 dT = texture( uDetail, vec3( vDU, floor( vPk.x * 15.9375 + .5 ) ) ); vec3 cB = vBase.rgb * vBase.rgb; diffuseColor.rgb = cB * dT.r * 2.;`)
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor = clamp( vPk.y + ( dT.a - .502 ) * .9, .05, 1. );`)
      .replace('#include <metalnessmap_fragment>', `float metalnessFactor = vPk.z;`)
      .replace('#include <normal_fragment_maps>', `{ vec3 q0 = dFdx( vViewPosition ), q1 = dFdy( vViewPosition ); vec2 s0 = dFdx( vDU ), s1 = dFdy( vDU ); vec3 a = cross( q1, normal ), b = cross( normal, q0 ); vec3 T = a * s0.x + b * s1.x, B = a * s0.y + b * s1.y;
          float dt = max( dot( T, T ), dot( B, B ) ); if ( dt > 0. ) { dt = inversesqrt( dt ); vec2 nx = ( dT.gb - .502 ) * 2.; normal = normalize( normal - ( T * nx.x + B * nx.y ) * dt ); } }`)
      .replace('#include <emissivemap_fragment>', `totalEmissiveRadiance = cB * vPk.w * uGlow;`)
      .replace('#include <aomap_fragment>', OCC.replace('SUNSPEC', '.6'));
  };
  m.customProgramCacheKey = () => 'cabin-1'; return m;
}

function printMaterial(u, map) {
  const m = new THREE.MeshStandardMaterial({ name: 'cabin_print', map, transparent: true, roughness: 1, metalness: 0, fog: false, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u); s.vertexShader = VS_PARS + s.vertexShader.replace('#include <begin_vertex>', VS);
    s.fragmentShader = `uniform float uDials; uniform vec3 uFill; varying vec4 vBase; varying vec4 vPk;\n` + s.fragmentShader
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vPk.y;').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance = diffuseColor.rgb * diffuseColor.rgb * vPk.w * uDials;').replace('#include <aomap_fragment>', OCC.replace('SUNSPEC', '.06'));
  };
  m.customProgramCacheKey = () => 'cabin-print-1'; return m;
}

/* Mirrors do not draw the scene again. The glass shows the live sky, plus a road, verges and a tree line worked out per pixel from the
   mirrored view ray, all scrolling with the distance driven; the inner one looks out through the rear window past the wing. */
function mirrorMaterial(u) {
  const m = new THREE.MeshStandardMaterial({ name: 'cabin_mirror', color: 0xffffff, roughness: .04, metalness: 1, fog: false });
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u); s.vertexShader = 'varying vec3 vCP; varying vec3 vCN; uniform mat4 uInv;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n vCP = ( uInv * modelMatrix * vec4( position, 1. ) ).xyz; vCN = mat3( uInv ) * ( mat3( modelMatrix ) * normal );');
    s.fragmentShader = 'varying vec3 vCP; varying vec3 vCN; uniform mat4 uCar; uniform vec3 uEye, uPaint; uniform float uDist, uBrake;\n' + s.fragmentShader.replace('#include <opaque_fragment>', `{
      vec3 P = vCP, R = reflect( normalize( P - uEye ), normalize( vCN ) ); vec3 upV = normalize( ( viewMatrix * uCar * vec4( 0., 1., 0., 0. ) ).xyz ), hzV = normalize( ( viewMatrix * uCar * vec4( R.x, .05, R.z, 0. ) ).xyz );
      vec3 E = ( getIBLIrradiance( upV ) + gSunCol * max( gSunDir.y, 0. ) * .75 ) * RECIPROCAL_PI, haze = getIBLRadiance( hzV, hzV, .35 ) * mix( 1., .22, gNight ); E *= mix( 1., .4, gNight ); vec3 col = outgoingLight;
      float sd = R.x < 0. ? -1. : 1., tw = ( 12.5 * sd - P.x ) / ( abs( R.x ) < 1e-3 ? 1e-3 * sd : R.x ), z = P.z + R.z * tw, h = P.y + R.y * tw, tg = R.y < -1e-4 ? -P.y / R.y : 1e6;
      float n = textureLod( gfxNoise, vec2( ( z - uDist ) * .0065, sd * .31 ), 0. ).r, n2 = textureLod( gfxNoise, vec2( ( z - uDist ) * .021, h * .035 ), 0. ).g;
      if ( z > 0. && z < 900. && h > 0. ) { float top = 3.2 + 7. * smoothstep( .3, .75, n ); vec3 tr = mix( vec3( .045, .062, .022 ), vec3( .17, .135, .10 ), step( .62, n2 ) * step( h, 4. ) ) * ( .55 + .8 * n2 ) * E; col = mix( col, mix( haze, tr, exp( -z * .0045 ) ), smoothstep( top + .6, top - .6, h + n2 * 1.4 ) ); }
      if ( tg < min( abs( tw ), 700. ) || ( h <= 0. && tg < 1e5 ) ) { vec3 g = P + R * tg; float x = g.x - 1.6, zz = g.z - uDist, aa = .02 + tg * .004; vec3 al = mix( vec3( .10, .098, .095 ), vec3( .11, .10, .055 ), smoothstep( 6.6, 7.1, abs( x ) ) ); al *= .85 + .3 * textureLod( gfxNoise, vec2( g.x, zz ) * .09, 0. ).r;
        float ln = smoothstep( .08 + aa, .05, abs( x ) ) * step( .4, fract( zz / 9. ) ) + smoothstep( .09 + aa, .06, abs( abs( x ) - 6.2 ) ); al = mix( al, vec3( .55 ), clamp( ln, 0., 1. ) * .8 );
        vec3 gc = al * E + vec3( 1., .03, .015 ) * uBrake * al * exp( -max( g.z - 2.4, 0. ) * .28 - pow( g.x * .5, 2. ) ); col = mix( haze, gc, exp( -tg * .0045 ) ); }
      if ( abs( P.x ) < .3 ) {                                 // inner mirror: window opening, shoulders of the seats, wing
        vec3 q = P + R * ( ( 1.02 - P.z ) / max( R.z, .05 ) ); vec2 e = abs( q.xy - vec2( 0., 1.105 ) ) - vec2( .43, .082 ) + .05; float w = length( max( e, 0. ) ) - .05; vec3 k = P + R * ( ( 2.14 - P.z ) / max( R.z, .05 ) ); float dk = step( abs( k.y - 1.200 ), .013 ) * step( abs( k.x ), .92 );
        vec3 b = P + R * ( ( .54 - P.z ) / max( R.z, .05 ) ); dk = max( dk, step( abs( b.y - 1.182 ), .019 ) * .9 ); col *= .82; col = mix( col, E * .012, dk ); col = mix( col, E * .010, smoothstep( -.004, .004, w ) );
      } else { vec3 k = P + R * ( ( 1.25 - P.z ) / max( R.z, .05 ) ); float b = step( abs( k.x ), .945 - .5 * max( 0., k.y - .8 ) ) * step( k.y, .93 ); col = mix( col, uPaint * E * ( .35 + .5 * smoothstep( .5, .93, k.y ) ), b ); }
      outgoingLight = col * .86; }\n#include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => 'cabin-mirror-1'; return m;
}

const X = new THREE.Vector3(), Q = new THREE.Quaternion(), Z = new THREE.Vector3(0, 0, 1), M4 = new THREE.Matrix4(), SC = new THREE.Vector3(1, 1, 1);
const damp = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt)), clamp = (v, a, b) => v < a ? a : v > b ? b : v;
const FONT = '"Anek Latin","Inter Display","Inter","Roboto","Helvetica Neue",Arial,sans-serif', GEAR = ['R', 'N', '1', '2', '3', '4', '5', '6', '7'], ROSE = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];

export class Cockpit {
  /** group: the scene of interior.glb (loadGLB). Add .root to the car's group at identity. */
  constructor(gfx, group) {
    this.gfx = gfx; const root = this.root = group; root.name = 'cockpit'; const get = n => root.getObjectByName(n); let detail, print; root.traverse(o => { if (o.isMesh) { const m = o.material; if (m.name === 'cabin') detail = m.map; if (m.name === 'cabin_print') print = m.map; } });
    const u = this.u = { uDetail: { value: detailArray(detail.image) }, uGlow: { value: 0 }, uDials: { value: 1 }, uFill: { value: new THREE.Color(0, 0, 0) }, uInv: { value: new THREE.Matrix4() }, uCar: { value: new THREE.Matrix4() }, uEye: { value: new THREE.Vector3(.355, 1.085, .175) }, uPaint: { value: new THREE.Color(.5, .5, .5) }, uDist: { value: 0 }, uBrake: { value: 0 } };
    detail.dispose(); print.anisotropy = 4; print.generateMipmaps = true; print.minFilter = THREE.LinearMipmapLinearFilter;
    const cv = this.canvas = document.createElement('canvas'); cv.width = 512; cv.height = 256; this.cx = cv.getContext('2d', { alpha: false }); const tx = this.tex = new THREE.CanvasTexture(cv); tx.flipY = false; tx.colorSpace = THREE.SRGBColorSpace; tx.generateMipmaps = false; tx.minFilter = tx.magFilter = THREE.LinearFilter; tx.anisotropy = 2;
    const mats = this.mats = { cabin: cabinMaterial(u), cabin_print: printMaterial(u, print), mirrors: mirrorMaterial(u), screens: new THREE.MeshBasicMaterial({ name: 'cabin_screen', map: tx, fog: false }) };
    root.traverse(o => { if (!o.isMesh) return; o.material.dispose(); o.material = mats[o.material.name]; o.castShadow = false; o.receiveShadow = true; o.renderOrder = o.material === mats.cabin_print ? 1 : 0; });
    const mir = get('mirrors_mesh'); mir.onBeforeRender = (r, s, cam) => { u.uCar.value.copy(root.matrixWorld); u.uInv.value.copy(root.matrixWorld).invert(); u.uEye.value.setFromMatrixPosition(cam.matrixWorld).applyMatrix4(u.uInv.value); };
    // moving parts, by name
    const n = this.nodes = { wheel: get('steering_wheel'), paddleL: get('paddle_L'), paddleR: get('paddle_R'), gas: get('pedal_gas'), brake: get('pedal_brake'), charm: get('charm'), mirrors: get('mirrors'), screens: get('screens') };
    for (const [p, q] of [[n.paddleL, n.wheel], [n.paddleR, n.wheel]]) q.attach(p); this.q0 = {}; for (const k in n) this.q0[k] = n[k].quaternion.clone();
    // needles: one instanced draw. value -> angle comes with the model
    const G = root.userData.gauges, R = root.userData.radius, w = this.white = new THREE.Color(1.1, 1.1, 1.08), rd = new THREE.Color(1.5, .16, .05); this.needles = []; const add = (node, key, len, width, col, a) => this.needles.push({ m: (n2 => { n2.updateMatrix(); return n2.matrix.clone(); })(get(node)), len, width, col, map: a || G[key], a: 0, v: 0 });
    add('gauge_tach', 'tach', R.tach * .86, 1.5, rd); add('gauge_speedo', 'speedo', R.speedo * .86, 1.2, rd); add('gauge_oil', 'oilt', R.oil * .82, 1.05, rd); add('gauge_oil', 'oilp', R.oil * .82, 1.05, rd); add('gauge_water', 'water', R.water * .82, .95, rd); add('gauge_fuel', 'fuel', R.fuel * .82, .95, rd); add('gauge_clock', '', R.clock * .56, 1.5, w, [0, 12, 0, 360]); add('gauge_clock', '', R.clock * .84, 1.1, w, [0, 60, 0, 360]);
    const g = new THREE.BufferGeometry(), P = [], C = [], I = []; const v = (x, y, z, c) => { P.push(x, y, z); C.push(c, c, c); }; v(-.0011, -.22, 0, 1); v(.0011, -.22, 0, 1); v(.0005, 1, 0, 1); v(-.0005, 1, 0, 1); I.push(0, 1, 2, 0, 2, 3);
    for (let i = 0; i < 12; i++) { const a = i / 12 * 2 * Math.PI; v(Math.cos(a) * .0030, Math.sin(a) * .0030, .0008, .012); } for (let i = 1; i < 11; i++) I.push(4, 4 + i, 5 + i);
    g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(C, 3)); g.setIndex(I); this.needleMat = new THREE.MeshBasicMaterial({ name: 'cabin_needle', vertexColors: true, fog: false });
    this.needleMat.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n if ( gl_VertexID > 3 ) { float ny = length( instanceMatrix[1].xyz ); transformed.y /= ny; }'); }; this.needleMat.customProgramCacheKey = () => 'cabin-needle';      // the cap stays round while the needle is stretched to length
    const nm = this.needleMesh = new THREE.InstancedMesh(g, this.needleMat, this.needles.length); nm.name = 'needles'; nm.frustumCulled = false; nm.castShadow = false; this.needles.forEach((q, i) => { nm.setColorAt(i, q.col); nm.setMatrixAt(i, q.m); }); root.add(nm);
    Object.assign(this, { rpm: 900, kmh: 0, oilT: 78, oilP: 3, water: 84, fuel: 3.3, gear: 1, flick: [0, 0], gas: 0, brk: 0, cA: 0, cV: 0, cB: 0, cW: 0, t: 0, draw: 0, key: new Float64Array(24), road: '', sector: '', trip: 0, on: true }); this.jobs = new Float64Array(24); this.paint(null, 0);
  }
  get(name) { return this.root.getObjectByName(name); }
  /** compile the shaders ahead of time (call once behind the loading screen), so that the first switch to this camera does not stutter */
  warm() { const g = this.gfx, r = g.renderer, t = r.getRenderTarget(); r.setRenderTarget(g.tier?.post ? g.post.hdr : null); r.compile(this.root, g.camera, g.scene); r.setRenderTarget(t); }
  setVisible(b) { this.on = !!b; this.root.visible = this.on; }

  /** s: physics state. night 0..1. extra (all optional): {hour, road, sector, paint: THREE.Color, still: true for reduced motion} */
  update(s, night = 0, dt = 1 / 60, extra) {
    if (!this.on) return; const n = this.nodes, q0 = this.q0, u = this.u, ex = this.gfx?.sky?.exposure || 1, hour = extra?.hour ?? this.gfx?.hour ?? 12, still = extra?.still; dt = Math.min(dt, .1); this.t += dt; const speed = s.speed || 0, kmh = s.kmh ?? speed * 3.6, rev = s.rpm || 0;
    n.wheel.quaternion.copy(q0.wheel).multiply(Q.setFromAxisAngle(Z, (s.steerAngle || 0) * 13));                                             // same ratio as CarView
    if (s.gear !== this.gear) { if (s.gear > 0 && this.gear > 0) this.flick[s.gear > this.gear ? 1 : 0] = 1; this.gear = s.gear; }
    for (let i = 0; i < 2; i++) { const f = this.flick[i] = Math.max(0, this.flick[i] - dt * 6), k = i ? 'paddleR' : 'paddleL'; X.set(0, 1, 0); n[k].quaternion.copy(q0[k]).multiply(Q.setFromAxisAngle(X, (i ? -1 : 1) * Math.sin(f * Math.PI) * .16)); }
    this.gas = damp(this.gas, s.throttle || 0, 22, dt); this.brk = damp(this.brk, s.brake || 0, 22, dt); X.set(1, 0, 0); n.gas.quaternion.copy(q0.gas).multiply(Q.setFromAxisAngle(X, -this.gas * .30)); n.brake.quaternion.copy(q0.brake).multiply(Q.setFromAxisAngle(X, -this.brk * .16));
    // needles
    this.rpm = damp(this.rpm, rev, 26, dt); this.kmh = damp(this.kmh, Math.abs(kmh), 14, dt); this.oilT = damp(this.oilT, 86 + 26 * clamp(rev / 9000, 0, 1) * (.4 + .6 * (s.throttle || 0)), .02, dt); this.oilP = damp(this.oilP, 1.4 + 3.9 * clamp(rev / 6500, 0, 1), 3, dt); this.water = damp(this.water, 88 + 8 * clamp(rev / 9000, 0, 1), .03, dt); this.trip += speed * dt; this.fuel = 3.3 - (this.trip / 60000) % 2.9;
    const N0 = this.needles, m = (hour % 1) * 60; N0[0].v = this.rpm; N0[1].v = this.kmh; N0[2].v = this.oilT; N0[3].v = this.oilP; N0[4].v = this.water; N0[5].v = this.fuel; N0[6].v = hour % 12; N0[7].v = m;
    for (let i = 0; i < N0.length; i++) { const k = N0[i], a = k.map, t = clamp((k.v - a[0]) / (a[1] - a[0]), -.02, 1.03), z = -(a[2] + (a[3] - a[2]) * t) * D2R; if (Math.abs(z - k.a) < 5e-4 && this.set) continue; k.a = z; X.set(0, 0, i === 3 || i === 7 ? .0005 : 0); SC.set(k.width, k.len, 1); M4.compose(X, Q.setFromAxisAngle(Z, z), SC).premultiply(k.m); this.needleMesh.setMatrixAt(i, M4); this.needleMesh.instanceMatrix.needsUpdate = true; } this.set = true;
    // tassel: two damped pendulums pushed by the car, with a little engine and road tremble
    const T = this.t, tr = still ? 0 : (.006 + .010 * clamp(speed / 60, 0, 1)) * Math.sin(T * 41) * Math.sin(T * 7.3 + 1); this.cV += (-62 * (this.cA + Math.atan(clamp(s.gLat || 0, -2, 2)) * .8) - 2.6 * this.cV) * dt; this.cA += this.cV * dt; this.cW += (-62 * (this.cB - Math.atan(clamp(s.gLong || 0, -2, 2)) * .7) - 2.6 * this.cW) * dt; this.cB += this.cW * dt;
    this.cA = clamp(this.cA, -.9, .9); this.cB = clamp(this.cB, -.7, .7); X.set(this.cB, 0, this.cA + tr); const an = X.length() || 1e-6; n.charm.quaternion.copy(q0.charm).multiply(Q.setFromAxisAngle(X.multiplyScalar(1 / an), an));
    // light: dials keep an even brightness whatever the exposure of the picture is; rings and strips come up at dusk
    const nt = clamp(night, 0, 1); u.uDials.value = (.22 + .55 * nt) / ex; u.uGlow.value = (.05 + .9 * nt) / ex; u.uFill.value.setRGB(.30 - .16 * nt, .30 - .18 * nt, .31 - .19 * nt).multiplyScalar(1 / ex); this.needleMat.color.setScalar((.62 - .1 * nt) / ex); this.mats.screens.color.setScalar((.80 - .32 * nt) / ex); u.uDist.value = (u.uDist.value + speed * dt) % 9000; u.uBrake.value = (s.brake > .04 ? .9 : .22) * nt / ex; if (extra?.paint) u.uPaint.value.copy(extra.paint);
    this.draw -= dt; if (this.draw <= 0) { this.draw = .1; this.paint(s, hour, extra); }
  }

  /** the small canvas behind all displays: centre screen, digital speed and gear, shift lights */
  paint(s, hour, extra) {
    const K = this.jobs, O = this.key, W = s?.wheels; const kmh = Math.round(Math.abs(s?.kmh ?? (s?.speed || 0) * 3.6)), rpm = s?.rpm || 0, led = rpm > 5400 ? Math.min(12, Math.floor((rpm - 5400) / 290) + 1) : 0, yaw = s?.yaw || 0, dir = ((Math.round(-yaw / (Math.PI / 4)) % 8) + 8) % 8;
    K[0] = kmh; K[1] = s?.gear ?? 1; K[2] = led >= 12 || s?.limiter ? 12 + (Math.floor(this.t * 10) & 1) : led; K[3] = Math.floor(hour * 60); K[4] = Math.round((s?.gLat || 0) * 20); K[5] = Math.round((s?.gLong || 0) * 20); K[6] = dir; K[7] = Math.floor(this.trip / 100); K[8] = (s?.drsOpen || 0) > .5 ? 1 : 0; K[9] = s?.tcActive ? 1 : 0; K[10] = s?.absActive ? 1 : 0; for (let i = 0; i < 4; i++) K[11 + i] = Math.round(W?.[i]?.temp || 0);
    const road = extra?.road || '', sector = extra?.sector || ''; let same = road === this.road && sector === this.sector && this.painted; for (let i = 0; i < 15; i++) if (K[i] !== O[i]) { same = false; O[i] = K[i]; } if (same) return; this.road = road; this.sector = sector; this.painted = true;
    const c = this.cx, text = (t, x, y, f, col, al = 'left') => { c.font = f + ' ' + FONT; c.fillStyle = col; c.textAlign = al; c.fillText(t, x, y); }; c.textBaseline = 'alphabetic';
    c.fillStyle = '#05070a'; c.fillRect(0, 0, 512, 256);
    // left: G meter
    const g = c.createLinearGradient(0, 0, 0, 180); g.addColorStop(0, '#0d1218'); g.addColorStop(1, '#070a0d'); c.fillStyle = g; c.fillRect(0, 0, 512, 180); c.strokeStyle = '#33404c'; c.lineWidth = 2; for (const r of [22, 44, 62]) { c.beginPath(); c.arc(78, 96, r, 0, 7); c.stroke(); } c.beginPath(); c.moveTo(16, 96); c.lineTo(140, 96); c.moveTo(78, 34); c.lineTo(78, 158); c.stroke();
    c.fillStyle = '#ffc31f'; c.beginPath(); c.arc(78 - clamp((s?.gLat || 0) * 44, -60, 60), 96 + clamp((s?.gLong || 0) * 44, -60, 60), 8, 0, 7); c.fill(); text('G FORCE', 16, 24, '600 15px', '#8fa0ae'); text(Math.hypot(s?.gLat || 0, s?.gLong || 0).toFixed(1), 142, 172, '700 20px', '#eef3f6', 'right');
    // middle: tyre temperatures around a car outline
    text('TYRES °C', 172, 24, '600 15px', '#8fa0ae'); c.strokeStyle = '#4b5a67'; c.lineWidth = 3; c.beginPath(); c.roundRect(217, 40, 44, 118, 16); c.stroke(); c.beginPath(); c.moveTo(223, 80); c.quadraticCurveTo(239, 68, 255, 80); c.moveTo(225, 122); c.lineTo(253, 122); c.stroke();
    for (let i = 0; i < 4; i++) { const T = K[11 + i], x = i & 1 ? 266 : 200, y = i < 2 ? 50 : 118; c.fillStyle = T < 55 ? '#3f8fe0' : T < 105 ? '#46c46a' : '#ff4a2e'; c.beginPath(); c.roundRect(x, y, 12, 32, 4); c.fill(); text(T ? String(T) : '--', i & 1 ? 284 : 194, y + 23, '700 19px', '#eef3f6', i & 1 ? 'left' : 'right'); }
    // right: clock, place, trip
    c.fillStyle = '#1b242c'; c.fillRect(330, 14, 2, 152); const hh = Math.floor(hour) % 24, mm = Math.floor((hour % 1) * 60); text(hh + ':' + String(mm).padStart(2, '0'), 346, 62, '700 50px', '#ffffff'); text(ROSE[dir], 500, 164, '700 24px', '#ffc31f', 'right');
    text(sector || 'Chandigarh', 346, 98, '700 24px', '#eef3f6'); c.save(); c.beginPath(); c.rect(340, 100, 164, 34); c.clip(); text(road || 'City Beautiful', 346, 124, '500 18px', '#a9b7c2'); c.restore(); text('TRIP ' + (this.trip / 1000).toFixed(1) + ' km', 346, 162, '600 16px', '#8fa0ae');
    // digital speed and gear inside the rev counter
    text(String(kmh), 112, 240, '700 54px', '#ffffff', 'right'); text(GEAR[clamp((s?.gear ?? 1) + 1, 0, 8)], 150, 240, '800 54px', s?.gear < 0 ? '#ff4a2e' : '#ffc31f', 'center');
    // shift lights
    c.fillStyle = '#020303'; c.fillRect(176, 180, 336, 24); const flash = K[2] >= 12, lit = flash ? (K[2] === 12 ? 12 : 0) : led; for (let i = 0; i < 12; i++) { c.fillStyle = i < lit ? (flash ? '#4aa8ff' : i < 5 ? '#33e05a' : i < 9 ? '#ffc31f' : '#ff2f1c') : '#15191c'; c.beginPath(); c.roundRect(182 + i * 27.3, 186, 23, 12, 4); c.fill(); }
    // tell-tales use the spare strip only when something is on
    this.tex.needsUpdate = true;
  }
  dispose() { this.root.removeFromParent(); this.root.traverse(o => o.geometry?.dispose?.()); for (const k in this.mats) this.mats[k].dispose(); this.needleMat.dispose(); this.tex.dispose(); this.u.uDetail.value.dispose(); }
}
