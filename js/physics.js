// Chandigarh GT: vehicle physics. Pure JS, no three.js, runs in the browser and in Node.
//
//   const car = new CarPhysics(world, GT3RS, {lite:false});
//   car.reset(x, z, yaw, speed);  car.step(dt, input);  car.state
//
// CONVENTIONS (all mesh-ready, three.js signs)
//   Car axes: forward -z, right +x, up +y. state.x/y/z = ground point midway between the axles (GLB origin).
//   input.steer + = right. state.steerAngle and wheels[i].steer are rotation.y values (+ = LEFT).
//   wheel mesh:  mesh.rotation.order = 'YXZ'; mesh.rotation.set(w.spin, w.steer, w.camber); mesh.position.set(w.x, w.y, w.z)
//   (rolling forwards makes w.spin DEcrease, which is the correct rotation.x). Calipers: same without spin.
//   gLat + = accelerating to the right, gLong + = accelerating forwards. vx,vy,vz = world velocity of the centre of gravity.
//   step(dt) advances exactly dt (sub-step length = dt/n), so no accumulator jitter and no interpolation is needed when
//   the caller steps once per frame. state.prevTransform holds the transform before the step for callers that do interpolate.
// REVERSE
//   input.reverse === true : selects R when nearly stopped; throttle then drives backwards, brake brakes.
//   input.reverse === false: forward gears only.
//   input.reverse undefined and input.auto: holding the brake at a standstill selects R and SWAPS the pedals until throttle.
//   Manual (auto:false): shiftDown from 1st at a standstill selects R, shiftUp selects 1st. shiftUp/Down are edge triggered.
// EXTRA INPUTS HELD OUTSIDE `input`
//   car.state.draft 0..1 (slipstream), car.wetness 0..1 (or world.wetness), car.gripScale (default 1).
//
// Figures marked [P] are published by Porsche or measured by magazines, [3P] third-party spec sites/forums, [E] our estimate.

const G0 = 9.81, RPM = 60 / (2 * Math.PI);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const sat = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
const num = (v, a, b) => (v === true ? b : v > a ? (v < b ? +v : b) : a); // NaN, undefined, null -> a

export const GT3RS = {
  name: '911 GT3 RS (992)',
  mass: 1450 + 75,              // [P] 1450 kg DIN + 75 kg driver
  frontWeight: 0.385,           // [P] sport auto measured 39/61; brief asks about 38/62
  cogHeight: 0.44,              // [E]
  inertia: { pitch: 2050, yaw: 2150, roll: 520 }, // [E] kg m2, rear-engined coupe
  wheelbase: 2.457,             // [P]
  trackF: 1.63, trackR: 1.582,  // [P]
  length: 4.572, width: 1.90, height: 1.322, // [P] body box
  boxOffsetZ: 0.05,             // [E] body centre is slightly behind the wheelbase centre
  front: {
    radius: 0.35025, width: 0.275,   // [P] 275/35 R20
    unsprung: 42, wheelInertia: 1.35, // [E] kg, kg m2 (forged wheel, PCCB disc)
    spring: 80e3, bump: 4600, rebound: 7000, arb: 26e3, // [E] at the wheel: N/m, N s/m
    droop: 0.055, travel: 0.105, bumpStop: 260e3,       // [E] m from full droop, stop stiffness N/m
    tyreK: 300e3, tyreC: 700,         // [E]
    camber: -0.036, camberGain: 0.45, // [E] rad static (about -2.1 deg), rad per m of bump
    muX: 1.55, muY: 1.90, load0: 2850, loadSens: 0.125, // [E] tuned to the test results below (Cup 2 R class tyre)
    peakKappa: 0.105, peakAlpha: 0.128, relaxX: 0.16, relaxY: 0.36, // [E]
  },
  rear: {
    radius: 0.3672, width: 0.335,    // [P] 335/30 R21
    unsprung: 48, wheelInertia: 1.95,
    spring: 122e3, bump: 6600, rebound: 9800, arb: 36e3,
    droop: 0.055, travel: 0.105, bumpStop: 300e3,
    tyreK: 330e3, tyreC: 800,
    camber: -0.031, camberGain: 0.40,
    muX: 1.55, muY: 1.90, load0: 4650, loadSens: 0.125,
    peakKappa: 0.105, peakAlpha: 0.112, relaxX: 0.18, relaxY: 0.38,
  },
  tyreC_: 1.42, tyreE_: -0.55,  // [E] Pacejka shape and curvature of the normalised curve
  engine: {
    // [P] 465 Nm at 6300, 525 PS (386 kW = 434 Nm) at 8500, limiter 9000. The rest of the curve is [E].
    curve: [[0, 150], [900, 240], [1500, 288], [2000, 322], [2500, 345], [3000, 366], [3500, 386], [4000, 404], [4500, 420],
      [5000, 437], [5500, 452], [6000, 463], [6300, 465], [6700, 463], [7000, 460], [7500, 454], [8000, 446], [8500, 433.7],
      [8750, 418], [9000, 400], [9600, 330]],
    idle: 900, limiter: 9000, inertia: 0.105, // [E] inertia kg m2 with the light flywheel and clutch pack
    friction0: 22, friction1: 0.0075,         // [E] engine braking Nm = f0 + f1*rpm
    response: 0.045,                          // [E] s, individual throttle bodies
  },
  gears: [3.75, 2.38, 1.72, 1.34, 1.11, 0.96, 0.84], // [P] first gear 3.75 and the GT3 PDK set, same gearbox
  reverseGear: 3.42,            // [P]
  finalDrive: 4.27,             // [3P] carfolio + Rennlist; Porsche only states "shorter than the GT3"
  efficiency: 0.885,            // [E] tuned to the published 0-200 km/h time and top speed
  shiftTime: 0.09,              // [E] PDK
  diff: { preload: 80, power: 0.42, coast: 0.22, speed: 45, max: 1900 }, // [E] electronic LSD: Nm, fractions of axle torque, Nm per rad/s of difference, limit
  brakes: { max: 11800, bias: 0.60, handbrake: 3200 }, // [E] Nm over the car, front share, Nm per rear wheel
  aero: {
    rho: 1.2,
    CdA: 0.39 * 2.21,           // [P] Cd 0.39, A 2.21 m2
    ClA: 2.22,                  // [P] fitted to 409 kg at 200 km/h and 860 kg at 285 km/h
    frontShare: 0.37,           // [E]
    drsDrag: 0.20, drsFront: 0.20, drsRear: 0.42, // [E] fractions removed with DRS open
    sideA: 1.9,                 // [E] side force area m2 (body and swan-neck end plates)
    copHeight: 0.50,            // [E]
  },
  steer: { lock: 0.62, ackermann: 0.55, rearMax: 0.026 }, // [E] rad; rear-axle steering about 1.5 deg [P: fitted, opposite <50, same >80 km/h]
  // surface: 0 asphalt 1 paved 2 grass 3 dirt 4 water. All [E].
  surfaceGrip: [1, 0.93, 0.50, 0.60, 0.32],
  surfaceWet: [0.36, 0.40, 0.30, 0.38, 0],       // fraction of grip lost at wetness 1
  surfaceRoll: [0.012, 0.014, 0.055, 0.050, 0.32],
  surfaceBump: [0, 0.0015, 0.010, 0.012, 0.004], // m
};

// ---- normalised tyre curve: F/Fpeak = f(s), peak 1 at s = 1. Stored as f(s)/s so there is no division at zero slip.
const TN = 640, TS = 64;
const tyreTables = new Map();
function tyreTable(C, E) {
  const key = C + '|' + E;
  let t = tyreTables.get(key);
  if (t) return t;
  const target = Math.tan(Math.PI / (2 * C));
  let lo = 0.1, hi = 10;
  for (let i = 0; i < 60; i++) { const B = (lo + hi) / 2, u = B - E * (B - Math.atan(B)); if (u < target) lo = B; else hi = B; }
  const B = (lo + hi) / 2;
  t = new Float64Array(TN + 2);
  t[0] = B * C;
  for (let i = 1; i < TN + 2; i++) { const s = i / TS, b = B * s; t[i] = Math.sin(C * Math.atan(b - E * (b - Math.atan(b)))) / s; }
  tyreTables.set(key, t);
  return t;
}
function engineTable(curve) {
  const t = new Float64Array(102); let k = 0;
  for (let i = 0; i < 102; i++) {
    const r = i * 100;
    while (k < curve.length - 2 && curve[k + 1][0] < r) k++;
    const a = curve[k], b = curve[k + 1];
    t[i] = Math.max(0, a[1] + (b[1] - a[1]) * clamp((r - a[0]) / (b[0] - a[0]), 0, 1));
  }
  return t;
}

class Plane { constructor() { this.x = 0; this.y = 0; this.z = 0; this.nx = 0; this.ny = 1; this.nz = 0; this.s = 0; } }
class GroundPath { // ground along the wheel's path between two queried planes; continuous in space, so nothing jitters at rest
  constructor() { this.a = new Plane(); this.b = new Plane(); this.dx = 0; this.dz = 0; this.inv = 0; this.ok = false; }
}

class Wheel {
  constructor(i, s, front) {
    this.i = i; this.front = front; this.left = (i & 1) === 0;
    this.px = (this.left ? -0.5 : 0.5) * (front ? s.trackF : s.trackR);
    this.pz = (front ? -0.5 : 0.5) * s.wheelbase;
    this.c = 0; this.hv = 0; this.w = 0; this.spin = 0;      // compression from full droop, hub speed along body up, omega
    this.kappa = 0; this.tanA = 0; this.steer = 0; this.sinS = 0; this.cosS = 1; this.camber = 0;
    this.fz = 0; this.fx = 0; this.fy = 0; this.tq = 0; this.tRoll = 0; this.s = 0; this.vs = 0; this.vy = 0;
    this.temp = 78; this.tGrip = 1; this.heat = 0; this.abs = 1; this.brk = 0; this.esc = 0; this.surf = 0; this.locked = false; this.gp = null;
    this.vxc = 0;
  }
}

export class CarPhysics {
  constructor(world, spec = GT3RS, opts = {}) {
    this.world = world; this.spec = spec; this.lite = !!opts.lite;
    this.rate = opts.rate || (this.lite ? 240 : 480);     // sub-steps per second
    this.chunk = this.lite ? 5 : 8;                        // sub-steps per ground query and assist update
    this.wetness = 0; this.gripScale = 1; this.airAssist = true;
    const s = spec;
    this.table = tyreTable(s.tyreC_, s.tyreE_); this.etab = engineTable(s.engine.curve);
    this.cz = (0.5 - s.frontWeight) * s.wheelbase;         // CoG behind the wheelbase centre
    this.w4 = [0, 1, 2, 3].map((i) => new Wheel(i, s, i < 2));
    const us = 2 * (s.front.unsprung + s.rear.unsprung);
    this.ms = s.mass - us;                                 // sprung mass
    // static loads: the sprung mass carries its own CoG so that the whole car has frontWeight
    const Wf = s.mass * G0 * s.frontWeight / 2, Wr = s.mass * G0 * (1 - s.frontWeight) / 2;
    for (const w of this.w4) {
      const a = w.front ? s.front : s.rear, W = w.front ? Wf : Wr;
      w.F0 = W - a.unsprung * G0; w.hub0 = a.radius - W / a.tyreK; w.c0 = a.droop;
    }
    this.sf = 0;
    this.gp = this.lite ? [new GroundPath()] : [0, 1, 2, 3].map(() => new GroundPath());
    for (const w of this.w4) w.gp = this.gp[this.lite ? 0 : w.i];
    this._g = { y: 0, nx: 0, ny: 1, nz: 0, surface: 0 };
    this._col = []; this._near = []; this._colX = 1e9; this._colZ = 1e9; this._colR = 0;
    this.halfL = s.length / 2; this.halfW = s.width / 2; this.boundR = Math.hypot(this.halfL, this.halfW) + 0.1;
    const hw = s.width / 2 - 0.06, hl = s.length / 2 - 0.12;
    // body hull points for floor and roof contact: x, y, z in car axes, wheel index whose ground is used
    this.hull = [[-hw, 0.11, -hl, 0], [hw, 0.11, -hl, 1], [-hw, 0.13, hl, 2], [hw, 0.13, hl, 3],
      [-0.56, 1.27, -0.15, 0], [0.56, 1.27, -0.15, 1], [-0.6, 1.2, 0.75, 2], [0.6, 1.2, 0.75, 3],
      [-0.85, 0.72, -1.5, 0], [0.85, 0.72, -1.5, 1], [-0.88, 1.24, 2.05, 2], [0.88, 1.24, 2.05, 3]];
    this.queries = 0; // ground queries made, for profiling
    const st = this.state = {
      x: 0, y: 0, z: 0, qx: 0, qy: 0, qz: 0, qw: 1, vx: 0, vy: 0, vz: 0, yaw: 0, yawRate: 0, speed: 0, kmh: 0, rpm: s.engine.idle, gear: 1,
      throttle: 0, brake: 0, steerAngle: 0, drsOpen: 0,
      wheels: [0, 1, 2, 3].map(() => ({ x: 0, y: 0, z: 0, spin: 0, steer: 0, camber: 0, load: 0, slipRatio: 0, slipAngle: 0, contact: true,
        surface: 0, compression: 0, temp: 78, omega: 0, slide: 0, slipSpeed: 0 })),
      gLat: 0, gLong: 0, downforce: 0, limiter: false, tcActive: false, absActive: false, escActive: false, impact: 0,
      prevTransform: { x: 0, y: 0, z: 0, qx: 0, qy: 0, qz: 0, qw: 1 },
      // extras
      draft: 0,            // input: slipstream 0..1, written by the caller
      sideSlip: 0,         // rad, body slip angle at the rear axle, + = tail out to the right
      slide: 0,            // 0..1+ how far the tyres are past their peak, for audio and smoke
      engineLoad: 0,       // -1 overrun .. 1 full load
      shifting: false, launch: false,
      steerTorque: 0,      // -1..1 self-aligning torque at the front, for rumble or wheel feedback
      scrape: 0,           // 0..1 rubbing along a wall
      hits: 0, impactX: 0, impactZ: 0, // number of hits, last contact point in car axes
      airborne: false, flipped: false, flippedTime: 0, distance: 0,
    };
    void st;
    this.reset(0, 0, 0, 0);
  }

  reset(x, z, yaw = 0, speed = 0) {
    x = Number.isFinite(x) ? x : 0; z = Number.isFinite(z) ? z : 0; yaw = Number.isFinite(yaw) ? yaw : 0; speed = Number.isFinite(speed) ? speed : 0;
    const s = this.spec, st = this.state;
    for (const p of this.gp) p.ok = false;
    const g = this._query(x, z);
    // orientation = tilt(up -> normal) * yaw
    let tx = g.nz, tz = -g.nx, tw = 1 + g.ny; const tl = 1 / Math.hypot(tx, tz, tw); tx *= tl; tz *= tl; tw *= tl;
    const sy = Math.sin(yaw / 2), cy = Math.cos(yaw / 2);
    this.qx = tx * cy - tz * sy; this.qy = tw * sy; this.qz = tz * cy + tx * sy; this.qw = tw * cy;
    this._basis();
    const h = s.cogHeight;
    this.x = x + this.uy0 * h + this.bz0 * this.cz; this.y = g.y + this.uy1 * h + this.bz1 * this.cz; this.z = z + this.uy2 * h + this.bz2 * this.cz;
    this.vx = -this.bz0 * speed; this.vy = -this.bz1 * speed; this.vz = -this.bz2 * speed;
    this.wx = this.wy = this.wz = 0;   // body-frame angular velocity
    for (const w of this.w4) {
      const a = w.front ? s.front : s.rear;
      w.c = w.c0; w.hv = 0; w.kappa = w.tanA = 0; w.w = speed / (a.radius - 0.004); w.abs = 1; w.esc = 0; w.heat = 0; w.fz = w.F0; w.fx = w.fy = w.tq = 0;
      w.temp = 78; w.tGrip = 1; w.steer = 0; w.sinS = 0; w.cosS = 1; w.locked = speed === 0; w.brk = 0; w.s = 0; w.vs = 0; w.vy = 0;
    }
    this.gear = 1; this.thr = 0; this.brkP = 0; this.steerA = 0; this.tcF = 1; this.escCut = 1; this.drs = 0; this.shiftT = 0; this.shiftDir = 0; this.cool = 0;
    this.thHold = 0; this.limT = false; this.revMode = false; this.revT = 0; this.manualT = 0; this.limTime = 0; this.hold = speed === 0;
    this._up = this._dn = false; this.launch = false; this._ax = this._ay = this._az = 0; this.gLat = this.gLong = 0;
    if (speed > 2) while (this.gear < 7 && this._rpmAt(this.gear, speed) > 6500) this.gear++;
    if (speed < -1) this.gear = -1;
    this.G = this._ratio(this.gear);
    const wi = speed / s.rear.radius * this.G;
    this.clutch = wi > 110; this.starting = false; this.we = Math.max(s.engine.idle / RPM, wi);
    this.absOn = this.tcOn = this.escOn = false; this.scr = 0; this._ok = null;
    st.impact = 0; st.scrape = 0; st.flippedTime = 0; st.draft = 0; st.hits = 0; st.distance = 0;
    this._colR = 0;
    this._sync(0);
    const p = st.prevTransform; p.x = st.x; p.y = st.y; p.z = st.z; p.qx = st.qx; p.qy = st.qy; p.qz = st.qz; p.qw = st.qw;
    return this;
  }

  /** Put the car back on its wheels where it is (or at x,z,yaw), stopped. Keeps tyre temperature out of it. */
  recover(x = this.state.x, z = this.state.z, yaw = this.state.yaw) { const hits = this.state.hits; this.reset(x, z, yaw, 0); this.state.hits = hits; return this; }

  /** Road-wheel angle (rad) that steer = 1 asks for at speed v. Used by AIDriver and by input smoothing. */
  maxSteer(v, assist = 1) {
    v = Math.abs(v);
    const s = this.spec, ay = 15 * (this._mu || 1) + 0.011 * v * v;
    const extra = lerp(0.15, 0.052, sat((v - 12) / 43)) * (1.35 - 0.35 * assist);
    return Math.min(s.steer.lock, s.wheelbase * ay / Math.max(v * v, 1) + extra);
  }

  _ratio(g) { return g === 0 ? 0 : (g < 0 ? -this.spec.reverseGear : this.spec.gears[g - 1]) * this.spec.finalDrive; }
  _rpmAt(g, v) { return Math.abs(v / (this.spec.rear.radius - 0.005) * this._ratio(g)) * RPM; }

  _basis() {
    const { qx: x, qy: y, qz: z, qw: w } = this;
    this.rx0 = 1 - 2 * (y * y + z * z); this.rx1 = 2 * (x * y + z * w); this.rx2 = 2 * (x * z - y * w);  // right
    this.uy0 = 2 * (x * y - z * w); this.uy1 = 1 - 2 * (x * x + z * z); this.uy2 = 2 * (y * z + x * w);  // up
    this.bz0 = 2 * (x * z + y * w); this.bz1 = 2 * (y * z - x * w); this.bz2 = 1 - 2 * (x * x + y * y);  // back
  }

  _query(x, z) {
    const g = this._g; g.y = 0; g.nx = 0; g.ny = 1; g.nz = 0; g.surface = 0;
    this.world.ground(x, z, g); this.queries++;
    if (!(g.ny > 0.2)) { g.nx = 0; g.ny = 1; g.nz = 0; }
    else if (g.ny < 0.8) { const k = 0.6 / Math.hypot(g.nx, g.nz); g.nx *= k; g.nz *= k; g.ny = 0.8; } // a normal taken across a step edge: do not extrapolate a cliff
    if (!Number.isFinite(g.y)) g.y = Number.isFinite(this.y) ? this.y - this.spec.cogHeight : 0;
    if (!(g.surface >= 0 && g.surface <= 4)) g.surface = 0;
    return g;
  }

  // Make sure the ground path under a point moving at (vx,vz) covers the next T seconds. At most one query.
  _path(p, x, z, vx, vz, T) {
    const ex = vx * T, ez = vz * T, sp = Math.hypot(ex, ez), a = p.a, b = p.b;
    if (p.ok) {
      const ux = x + ex - a.x, uz = z + ez - a.z, t = (ux * p.dx + uz * p.dz) * p.inv;
      const off = Math.abs(ux * p.dz - uz * p.dx) * Math.sqrt(p.inv);
      if (t <= 1.0001 && t > -0.35 && off < 0.35) return;
      // new start = ground as currently felt, so height never jumps
      const k = clamp(((x - a.x) * p.dx + (z - a.z) * p.dz) * p.inv, 0, 1);
      const ha = a.y - ((x - a.x) * a.nx + (z - a.z) * a.nz) / a.ny, hb = b.y - ((x - b.x) * b.nx + (z - b.z) * b.nz) / b.ny;
      a.y = ha + (hb - ha) * k; a.nx += (b.nx - a.nx) * k; a.ny += (b.ny - a.ny) * k; a.nz += (b.nz - a.nz) * k; if (k > 0.5) a.s = b.s;
      const l = 1 / Math.hypot(a.nx, a.ny, a.nz); a.nx *= l; a.ny *= l; a.nz *= l; a.x = x; a.z = z;
    } else {
      const g = this._query(x, z); a.x = x; a.z = z; a.y = g.y; a.nx = g.nx; a.ny = g.ny; a.nz = g.nz; a.s = g.surface | 0; p.ok = true;
    }
    const d = Math.max(sp * 2, 0.5), ux = sp > 1e-4 ? ex / sp : -this.bz0, uz = sp > 1e-4 ? ez / sp : -this.bz2, l = Math.hypot(ux, uz) || 1;
    p.dx = ux / l * d; p.dz = uz / l * d; p.inv = 1 / (p.dx * p.dx + p.dz * p.dz + 1e-12);
    const g = this._query(x + p.dx, z + p.dz); b.x = x + p.dx; b.z = z + p.dz; b.y = g.y; b.nx = g.nx; b.ny = g.ny; b.nz = g.nz; b.s = g.surface | 0;
  }

  step(dt, input) {
    if (!(dt > 1e-6)) return;
    if (dt > 0.1) dt = 0.1;
    const st = this.state, p = st.prevTransform, inp = input || {};
    p.x = st.x; p.y = st.y; p.z = st.z; p.qx = st.qx; p.qy = st.qy; p.qz = st.qz; p.qw = st.qw;
    this._controls(dt, inp);
    const n = Math.max(1, Math.round(dt * this.rate)), h = dt / n;
    for (let k = n; k > 0;) {
      const m = Math.min(k, this.chunk);
      this._prepare(m * h);
      for (let j = 0; j < m; j++) this._sub(h);
      k -= m;
    }
    // never let a bad number out
    const chk = this.x + this.y + this.z + this.vx + this.vy + this.vz + this.wx + this.wy + this.wz + this.qw + this.we + this.w4[0].w + this.w4[1].w + this.w4[2].w + this.w4[3].w
      + this.w4[0].c + this.w4[1].c + this.w4[2].c + this.w4[3].c;
    if (!Number.isFinite(chk)) { const o = this._ok || { x: 0, z: 0, yaw: 0 }; this.nanRecoveries = (this.nanRecoveries || 0) + 1; this.reset(o.x, o.z, o.yaw, 0); return; }
    this._sync(dt);
    if (this._ok) { this._ok.x = st.x; this._ok.z = st.z; this._ok.yaw = st.yaw; } else this._ok = { x: st.x, z: st.z, yaw: st.yaw };
  }

  _shift(g) {
    if (g === this.gear) return;
    this.shiftDir = g > this.gear && this.gear > 0 ? 1 : -1; this.shiftT = this.spec.shiftTime; this.cool = 0.2;
    this.gear = g; this.G = this._ratio(g); this.clutch = false;
  }

  _controls(dt, inp) { // pedals, steering and gearbox, once per step
    const s = this.spec, st = this.state;
    let thr = num(inp.throttle, 0, 1), brk = num(inp.brake, 0, 1); const hand = num(inp.handbrake, 0, 1);
    const steer = num(inp.steer, -1, 1) * (inp.steer === inp.steer && inp.steer != null ? 1 : 0), assist = num(inp.steerAssist, 0, 1);
    const auto = inp.auto !== false, tc = num(inp.tc, 0, 1), esc = num(inp.esc, 0, 1);
    this.tc = tc; this.esc = esc; this.absEn = inp.abs !== false;
    this._wet = clamp(typeof this.world.wetness === 'number' ? Math.max(this.world.wetness, this.wetness) : this.wetness, 0, 1);
    const v = -(this.vx * this.bz0 + this.vy * this.bz1 + this.vz * this.bz2), av = Math.abs(v);
    // reverse logic
    const fwdGear = this.gear >= 0;
    if (inp.reverse === true) { this.revMode = false; if (this.gear !== -1 && av < 1.2) this._shift(-1); }
    else if (inp.reverse === undefined && auto) {
      if (fwdGear) { if (av < 0.6 && brk > 0.4 && thr < 0.1) { this.revT += dt; if (this.revT > 0.35) { this._shift(-1); this.revMode = true; } } else this.revT = 0; }
      else { this.revMode = true; this.revT = 0; if (thr > 0.05 && v > -0.8) { this._shift(1); this.revMode = false; } }
    } else { this.revMode = false; if (this.gear === -1 && auto) { if (av < 1.5) this._shift(1); else if (v < 0 && thr > brk) { brk = thr; thr = 0; } } } // still rolling back: throttle brakes first
    if (this.revMode && this.gear === -1) { const t = thr; thr = brk; brk = t; }
    // paddles
    const up = !!inp.shiftUp, dn = !!inp.shiftDown, eu = up && !this._up, ed = dn && !this._dn; this._up = up; this._dn = dn;
    if (eu || ed) this.manualT = 4;
    if (eu) { if (this.gear < 1) { if (av < 3 && inp.reverse !== true) this._shift(1); } else if (this.gear < 7) this._shift(this.gear + 1); }
    if (ed) { if (this.gear > 1) { if (this._rpmAt(this.gear - 1, v) < s.engine.limiter * 1.01) this._shift(this.gear - 1); } else if (this.gear === 1 && !auto && av < 1.5) this._shift(-1); }
    // automatic
    this.cool = Math.max(0, this.cool - dt); this.manualT = Math.max(0, this.manualT - dt);
    this.thHold = Math.max(thr, this.thHold - dt * 0.22);
    this.limTime = this.limT ? this.limTime + dt : 0;
    const g = this.gear;
    if (auto && g > 0 && this.cool === 0 && (this.manualT === 0 || this.we * RPM > 8900)) {
      const rpm = this.we * RPM, rv = this._rpmAt(g, v);
      const upR = thr > 0.85 ? 8880 : 3200 + 5400 * Math.pow(this.thHold, 1.2);
      if (g < 7 && this.clutch && rpm > upR && brk < 0.1 && (rv > upR * 0.8 || this.limTime > 0.35) && this._rpmAt(g + 1, v) > 1500) this._shift(g + 1);
      else if (g > 1 && this.manualT === 0) {
        const lim = brk > 0.15 ? 5200 + 1900 * brk : thr > 0.85 ? 7500 : 2100 + 3400 * this.thHold;
        if (this._rpmAt(g - 1, v) < lim) this._shift(g - 1);
      }
    }
    // pedals
    this.thrIn = thr; this.brkP += (brk - this.brkP) * (1 - Math.exp(-dt / 0.035)); if (brk === 0 && this.brkP < 0.01) this.brkP = 0;
    this.hand = hand;
    this.hold = thr < 0.03 && av < (this.hold ? 0.6 : 0.3) && this.gear !== 0 && Math.hypot(this.vx, this.vz) < 1; // PDK hold function
    this.launch = thr > 0.3 && this.brkP > 0.3 && av < 1.5 && this.gear !== 0;
    this.drsT = inp.drs && brk < 0.05 && this.gear > 0 ? 1 : 0;
    this.drs += clamp(this.drsT - this.drs, -dt / 0.15, dt / 0.35); // [E] actuator times
    // steering: speed-sensitive lock, optional countersteer help, rate limit
    const vRx = this.vx * this.rx0 + this.vy * this.rx1 + this.vz * this.rx2 + this.wy * (s.wheelbase / 2 - this.cz); // sideways speed of the rear axle
    this.betaR = av > 2 ? Math.atan2(-vRx, Math.max(v, 1)) : 0; // + = travelling to the left of the nose
    if (v < -1) this.betaR = 0;
    let target = -steer * this.maxSteer(v, assist);
    if (assist > 0 && v > 4) {
      const f = sat((v - 4) / 6), db = 0.055, e = Math.abs(this.betaR) > db ? this.betaR - Math.sign(this.betaR) * db : 0;
      const rTgt = v * target / (s.wheelbase + 0.0045 * v * v);
      if (e * target < 0) target *= 1 - 0.85 * assist * sat(Math.abs(e) * 5); // already sliding: ease the lock that feeds the slide
      target += assist * f * (1.0 * e - 0.12 * clamp(this.yawR - rTgt, -1.5, 1.5) * sat((Math.abs(this.yawR) - Math.abs(rTgt)) * 3));
    }
    target = clamp(target, -s.steer.lock, s.steer.lock);
    const rate = lerp(3.2, 1.3, sat(av / 60)) * (target * this.steerA < 0 || Math.abs(target) < Math.abs(this.steerA) ? 1.6 : 1);
    this.steerA += clamp(target - this.steerA, -rate * dt, rate * dt);
    st.throttle = thr; st.brake = brk;
    // wheel angles: Ackermann on the front, rear-axle steering
    const d = this.steerA, t = Math.tan(d), k = s.steer.ackermann * s.trackF / (2 * s.wheelbase) * t;
    const rs = d * lerp(-0.09, 0.05, sat((av - 13.9) / 8.3)), rr = clamp(rs, -s.steer.rearMax, s.steer.rearMax);
    this._setSteer(0, Math.atan(t / (1 - k))); this._setSteer(1, Math.atan(t / (1 + k))); this._setSteer(2, rr); this._setSteer(3, rr);
    this.steerR = rr;
  }
  _setSteer(i, a) { const w = this.w4[i]; w.steer = a; w.sinS = Math.sin(a); w.cosS = Math.cos(a); }

  _prepare(T) { // ground paths, nearby walls, stability control: once per chunk (about 1/60 s)
    const s = this.spec; this._basis();
    const vx = this.vx, vz = this.vz;
    if (this.lite) {
      const x = this.x - this.bz0 * this.cz, z = this.z - this.bz2 * this.cz; this._path(this.gp[0], x, z, vx, vz, T);
    } else {
      const wyw = this.wx * this.rx1 + this.wy * this.uy1 + this.wz * this.bz1;
      for (let i = 0; i < 4; i++) {
        const w = this.w4[i], lz = w.pz - this.cz, ly = w.hub0 + w.c - w.c0 - s.cogHeight;
        const ox = this.rx0 * w.px + this.uy0 * ly + this.bz0 * lz, oz = this.rx2 * w.px + this.uy2 * ly + this.bz2 * lz;
        this._path(this.gp[i], this.x + ox, this.z + oz, vx + wyw * oz, vz - wyw * ox, T);
      }
    }
    // fell through the world (bad data, teleport): lift out
    const gp = this.gp[0].a; const gh = gp.y - ((this.x - gp.x) * gp.nx + (this.z - gp.z) * gp.nz) / gp.ny;
    if (this.y < gh - 0.35) { this.y = gh + 0.6; if (this.vy < 0) this.vy = 0; }

    // walls: refresh the list only after moving a few metres, then keep the ones that matter in this chunk
    const mx = this.x - this._colX, mz = this.z - this._colZ, reach = this.boundR + Math.hypot(vx, vz) * T + 0.3;
    if (this._colR === 0 || Math.hypot(mx, mz) + reach > this._colR) {
      this._col.length = 0; this._colR = reach + 6; this._colX = this.x; this._colZ = this.z;
      if (this.world.colliders) { const r = this.world.colliders(this.x, this.z, this._colR, this._col); if (r && r !== this._col) this._col = r.slice(); }
    }
    this._near.length = 0;
    for (let i = 0; i < this._col.length; i++) {
      const c = this._col[i]; let dx, dz, r = reach;
      if (c.r !== undefined) { dx = c.x - this.x; dz = c.z - this.z; r += c.r; }
      else {
        const sx = c.x2 - c.x1, sz = c.z2 - c.z1, l2 = sx * sx + sz * sz, t = l2 > 1e-9 ? clamp(((this.x - c.x1) * sx + (this.z - c.z1) * sz) / l2, 0, 1) : 0;
        dx = c.x1 + sx * t - this.x; dz = c.z1 + sz * t - this.z;
      }
      if (dx * dx + dz * dz < r * r) this._near.push(c);
    }

    // friction estimate for the assists
    let mu = 0; for (let i = 0; i < 4; i++) mu += this._grip(this.w4[i].surf); this._mu = mu / 4;

    // ESC: compare with a bicycle-model yaw rate, brake one wheel, trim the throttle
    const w4 = this.w4; let on = false; const e = this.esc;
    w4[0].esc = w4[1].esc = w4[2].esc = w4[3].esc = 0; let cut = 1;
    const v = -(vx * this.bz0 + this.vy * this.bz1 + vz * this.bz2), r = this.yawR || 0;
    if (e > 0 && v > 5) {
      const lim = (14.0 * this._mu * this.gripScale + 0.010 * v * v) / v;
      const ref = clamp(v * (this.steerA - this.steerR) / (s.wheelbase + 0.0042 * v * v), -lim, lim);
      const sg = r >= 0 ? 1 : -1, over = Math.abs(r) - ref * sg - lerp(0.55, 0.10, e), bs = Math.abs(this.betaR) - lerp(0.30, 0.10, e);
      const a = Math.max(0, over) * 5200 + (this.betaR * sg < 0 ? Math.max(0, bs) * 16000 : 0);
      if (a > 60) { w4[r > 0 ? 1 : 0].esc = Math.min(a, 3400) * e; cut = 1 - e * sat(a / 2600); on = true; }
      else {
        const sr = ref >= 0 ? 1 : -1, under = (ref - r) * sr - lerp(0.6, 0.22, e);
        if (under > 0 && Math.abs(ref) > 0.05) { w4[ref > 0 ? 2 : 3].esc = Math.min(under * 2200, 700) * e; cut = 1 - e * sat(under * 1.2) * 0.45; on = under > 0.05; }
      }
    }
    this.escCut += (cut - this.escCut) * (cut < this.escCut ? 0.6 : 0.18); this.escOn = on;

    // tyre temperature
    if (!this.lite) for (let i = 0; i < 4; i++) {
      const w = w4[i]; const amb = 32 - 10 * this._wet;
      w.temp += w.heat * (0.55 / 6500) - (w.temp - amb) * 0.009 * (1 + Math.abs(v) / 22) * (1 + 1.6 * this._wet) * T; w.heat = 0;
      if (w.temp < amb) w.temp = amb; else if (w.temp > 190) w.temp = 190;
      const d = (w.temp - 88) / 70; w.tGrip = Math.max(0.80, 1 - 0.13 * d * d);
    }
  }

  _grip(surf) {
    const s = this.spec, wet = this._wet || 0;
    let g = s.surfaceGrip[surf] * (1 - s.surfaceWet[surf] * wet);
    if (wet > 0.3 && surf < 2) g *= 1 - 0.30 * (wet - 0.3) * sat((this.state.speed - 28) / 40); // aquaplaning [E]
    return g;
  }

  _sub(h) {
    const s = this.spec, w4 = this.w4, table = this.table, lite = this.lite;
    this._basis();
    const { rx0, rx1, rx2, uy0, uy1, uy2, bz0, bz1, bz2, wx, wy, wz } = this;
    const vx = this.vx * rx0 + this.vy * rx1 + this.vz * rx2, vy = this.vx * uy0 + this.vy * uy1 + this.vz * uy2, vz = this.vx * bz0 + this.vy * bz1 + this.vz * bz2;
    const cg = s.cogHeight, scale = this.gripScale;
    let Fx = 0, Fy = 0, Fz = 0, Tx = 0, Ty = 0, Tz = 0, contacts = 0, hull = uy1 < 0.94;
    const arbF = s.front.arb * (w4[0].c - w4[1].c), arbR = s.rear.arb * (w4[2].c - w4[3].c);
    let absOn = false;

    for (let i = 0; i < 4; i++) {
      const w = w4[i], a = i < 2 ? s.front : s.rear;
      const lx = w.px, lz = w.pz - this.cz, ly = w.hub0 + w.c - w.c0 - cg;
      const X = this.x + rx0 * lx + uy0 * ly + bz0 * lz, Y = this.y + rx1 * lx + uy1 * ly + bz1 * lz, Z = this.z + rx2 * lx + uy2 * ly + bz2 * lz;
      // ground under the hub
      const gp = w.gp, A = gp.a, B = gp.b, ax = X - A.x, az = Z - A.z;
      let t = (ax * gp.dx + az * gp.dz) * gp.inv; t = t < 0 ? 0 : t > 1 ? 1 : t;
      let nx = A.nx + (B.nx - A.nx) * t, ny = A.ny + (B.ny - A.ny) * t, nz = A.nz + (B.nz - A.nz) * t;
      const nl = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz); nx *= nl; ny *= nl; nz *= nl;
      const ha = A.y - (ax * A.nx + az * A.nz) / A.ny, hb = B.y - ((X - B.x) * B.nx + (Z - B.z) * B.nz) / B.ny;
      let gy = ha + (hb - ha) * t;
      const surf = t > 0.5 ? B.s : A.s; w.surf = surf;
      if (surf > 0) { const b = s.surfaceBump[surf]; gy += b * Math.sin(X * 2.3 + Z * 0.7) * Math.sin(Z * 2.9 - X * 0.5); }
      const nbx = nx * rx0 + ny * rx1 + nz * rx2, nby = nx * uy0 + ny * uy1 + nz * uy2, nbz = nx * bz0 + ny * bz1 + nz * bz2;
      const an = w.cosS * nbx - w.sinS * nbz, aan = an < 0 ? -an : an;
      const sup = aan < 0.2 ? a.radius : a.radius * Math.sqrt(Math.max(0, 1 - an * an)) + 0.5 * a.width * (aan - 0.2);
      const dist = (Y - gy) * ny, defl = sup - dist;
      // corner velocity in the body frame
      const cvx = vx + wy * lz - wz * ly, cvy = vy + wz * lx - wx * lz, cvz = vz + wx * ly - wy * lx;
      const sd = w.hv - cvy;
      // suspension
      const x0 = w.c - w.c0; let fs = w.F0 + a.spring * x0; if (fs < 0) fs = 0;
      const cd = sd > 0 ? a.bump : a.rebound, asd = sd < 0 ? -sd : sd, fd = cd * (asd < 0.22 ? asd : 0.22 + (asd - 0.22) * 0.32);
      fs += sd < 0 ? -fd : fd;
      fs += i === 0 ? arbF : i === 1 ? -arbF : i === 2 ? arbR : -arbR;
      const bs = w.c - a.travel + 0.022; if (bs > 0) { fs += (a.bumpStop * bs + 1.6e7 * bs * bs) * (sd < 0 ? 0.45 : 1); if (bs > 0.02) hull = true; }
      if (w.c < 0) fs += 3e5 * w.c + 2500 * (sd < 0 ? sd : 0);
      // tyre normal load
      let N = 0, fxT = 0, fyT = 0, up = 0, tq = 0;
      if (defl > 0) {
        const vn = cvx * nbx + w.hv * nby + cvz * nbz;
        N = a.tyreK * defl - a.tyreC * vn; if (defl > 0.055) N += 1.2e6 * (defl - 0.055);
        N = N < 0 ? 0 : N > 24000 ? 24000 : N;
        if (vn > 0 && defl > 0.045) N *= defl > 0.065 ? 0.3 : 1 - 35 * (defl - 0.045); // hysteresis: a hard hit does not throw the car back up
      }
      if (N > 0) {
        contacts++;
        // wheel forward f and right r in the contact plane
        let fx = -w.sinS, fz = -w.cosS; const fn = fx * nbx + fz * nbz; let fy = -fn * nby; fx -= fn * nbx; fz -= fn * nbz;
        const fl = 1 / Math.sqrt(fx * fx + fy * fy + fz * fz + 1e-9); fx *= fl; fy *= fl; fz *= fl;
        const sx = fy * nbz - fz * nby, sy = fz * nbx - fx * nbz, sz = fx * nby - fy * nbx;
        const px = lx - nbx * dist, py = ly - nby * dist, pz = lz - nbz * dist;
        const pvx = vx + wy * pz - wz * py, pvy = vy + wz * px - wx * pz, pvz = vz + wx * py - wy * px;
        const Vx = pvx * fx + pvy * fy + pvz * fz, Vy = pvx * sx + pvy * sy + pvz * sz;
        const R = a.radius - 0.35 * defl, vs = w.w * R - Vx, aVx = Vx < 0 ? -Vx : Vx, aVy = Vy < 0 ? -Vy : Vy, avs = vs < 0 ? -vs : vs;
        // relaxation-length slip: rolls off with distance, behaves as a spring at standstill
        const relX = a.relaxX;
        let k = (w.kappa + h * vs / relX) / (1 + h * aVx / relX), q = (w.tanA - h * Vy / a.relaxY) / (1 + h * aVx / a.relaxY);
        const ld = N / a.load0, pk = 1 + 0.12 * (ld > 3 ? 2 : ld - 1), kp = a.peakKappa * pk, ap = a.peakAlpha * pk;
        const kl = kp + 0.35 * (aVx + avs), ql = ap + 0.35 * (aVx + aVy);
        k = k < -kl ? -kl : k > kl ? kl : k; q = q < -ql ? -ql : q > ql ? ql : q;
        w.kappa = k; w.tanA = q;
        const nsx = k / kp, nsy = q / ap, S = Math.sqrt(nsx * nsx + nsy * nsy); w.s = S;
        const ti = S * TS; let g; if (ti >= TN) g = table[TN] * TN / ti; else { const j = ti | 0; g = table[j] + (table[j + 1] - table[j]) * (ti - j); }
        // camber relative to the road
        const cam = (w.left ? -1 : 1) * an + a.camber + a.camberGain * -x0; w.camber = cam;
        const ce = (nsy > 0) === w.left ? cam + 0.03 : 0.02; // loaded (outside) wheel wants a little negative camber
        let mu = 1 - a.loadSens * (ld - 1); if (mu < 0.55) mu = 0.55; else if (mu > 1.12) mu = 1.12;
        const v2 = vs * vs + Vy * Vy; mu *= this._gripC[surf] * scale * w.tGrip * (1 - 0.2 * v2 / (v2 + 110)); // [E] rubber slides worse the faster it slides
        const D = mu * N; fxT = a.muX * D * g * nsx; fyT = a.muY * D * g * nsy * (1 - 2.2 * ce * ce);
        // carcass damping near standstill
        const slow = 1 - (aVx + aVy) * 0.3;
        if (slow > 0) {
          const cl = w.locked ? 9000 : 0.3 * a.wheelInertia / (R * R * h);
          fxT += cl * vs * slow; fyT -= 9000 * Vy * slow;
          const m = D * 1.6, f2 = fxT * fxT + fyT * fyT; if (f2 > m * m) { const c = m / Math.sqrt(f2); fxT *= c; fyT *= c; }
        }
        w.vs = vs; w.vy = Vy; w.vxc = Vx;
        if (!lite) w.heat += (Math.abs(fxT * vs) + Math.abs(fyT * Vy)) * h;
        tq = fxT * R; w.tRoll = s.surfaceRoll[surf] * N * R * (1 + Vx * Vx * 1.2e-4);
        // to the body: in-plane parts at the contact point; along body-up it goes into the hub
        const bx = fx * fxT + sx * fyT + nbx * N, bz = fz * fxT + sz * fyT + nbz * N; up = fy * fxT + sy * fyT + nby * N;
        Fx += bx; Fz += bz; Tx += py * bz; Ty += pz * bx - px * bz; Tz -= py * bx;
      } else { w.kappa *= 0.98; w.tanA *= 0.98; w.s = 0; w.vs = 0; w.vy = 0; w.tRoll = 0.5; }
      w.fz = N; w.fx = fxT; w.fy = fyT; w.tq = tq;
      Fy += fs; Tx -= lz * fs; Tz += lx * fs;
      // hub
      w.hv += h * ((up - fs) / a.unsprung - G0 * uy1 - cvx * wz + cvz * wx);
      w.c += h * (w.hv - cvy);
      if (w.c < -0.02) { w.c = -0.02; if (w.hv < cvy) w.hv = cvy; } else if (w.c > a.travel + 0.01) { w.c = a.travel + 0.01; if (w.hv > cvy) w.hv = cvy; hull = true; }

      // brakes with ABS and ESC
      const front = i < 2; let tb = this.brkP * s.brakes.max * 0.5 * (front ? s.brakes.bias : 1 - s.brakes.bias);
      const spd = w.vxc < 0 ? -w.vxc : w.vxc;
      const esc = w.esc; if (esc > 0) tb += esc;
      if (this.absEn && spd > 1.6 && tb > 0 && N > 0) {
        const nq = w.tanA / a.peakAlpha, lim = a.peakKappa * 0.98 * Math.sqrt(1 - Math.min(0.72, nq * nq * 0.6)), sl = -w.kappa * (w.vxc < 0 ? -1 : 1) / lim;
        w.abs += h * (sl > 1 ? -75 * Math.min(sl - 1, 1.5) : 26 * Math.min(1 - sl, 0.6)); w.abs = w.abs > 1 ? 1 : w.abs < 0.04 ? 0.04 : w.abs;
        if (w.abs < 0.93) absOn = true; tb *= w.abs;
      } else w.abs = 1;
      if (!front && this.hand > 0) tb = Math.max(tb, this.hand * s.brakes.handbrake);
      if (this.hold) tb = Math.max(tb, 2600);
      w.brk = tb + w.tRoll;
    }
    this.absOn = absOn;

    // aero (body frame, forward airspeed)
    const ae = s.aero, vf = -vz, q = 0.5 * ae.rho * vf * (vf < 0 ? -vf : vf), dr = this.drs, draft = this._draft;
    const drag = q * ae.CdA * (1 - ae.drsDrag * dr) * (1 - 0.32 * draft);
    const qd = vf > 0 && uy1 > 0 ? q : 0, dfF = qd * ae.ClA * ae.frontShare * (1 - ae.drsFront * dr) * (1 - 0.22 * draft), dfR = qd * ae.ClA * (1 - ae.frontShare) * (1 - ae.drsRear * dr) * (1 - 0.08 * draft);
    const side = -0.5 * ae.rho * ae.sideA * vx * Math.hypot(vx, vz), avf = vf < 0 ? -vf : vf;
    this.df = dfF + dfR;
    Fz += drag; Tx += (ae.copHeight - cg) * drag;
    Fx += side; Ty += side * 0.35 - 0.5 * ae.rho * 3.2 * wy * avf; // centre of side pressure behind the CoG, yaw damping
    const lf = -s.wheelbase / 2 - this.cz, lr = s.wheelbase / 2 - this.cz;
    Fy -= dfF + dfR; Tx += lf * dfF + lr * dfR;

    if (hull) { const H = this._hullContact(vx, vy, vz); Fx += H.fx; Fy += H.fy; Fz += H.fz; Tx += H.tx; Ty += H.ty; Tz += H.tz; }
    this.contacts = contacts;
    if (contacts === 0 && uy1 > 0.2 && this.airAssist) { // [E] game help: jumps land on their wheels. Set car.airAssist = false for the bare physics
      const I = s.inertia; Tx += I.pitch * (7 * bz1 - 2.6 * wx); Tz += I.roll * (-7 * rx1 - 2.6 * wz);
    }

    this._driveline(h);

    // integrate: in-plane forces move the whole car, body-up forces move the sprung mass (hubs have their own)
    const ibx = Fx / s.mass, iby = Fy / this.ms, ibz = Fz / s.mass;
    this.vx += h * (rx0 * ibx + uy0 * iby + bz0 * ibz); this.vy += h * (rx1 * ibx + uy1 * iby + bz1 * ibz - G0); this.vz += h * (rx2 * ibx + uy2 * iby + bz2 * ibz);
    const kf = h * 14; this.gLat += (ibx / G0 - this.gLat) * kf; this.gLong += (-ibz / G0 - this.gLong) * kf;
    const I = s.inertia;
    this.wx += h * (Tx - (I.roll - I.yaw) * wy * wz) / I.pitch; this.wy += h * (Ty - (I.pitch - I.roll) * wz * wx) / I.yaw; this.wz += h * (Tz - (I.yaw - I.pitch) * wx * wy) / I.roll;
    const w2 = this.wx * this.wx + this.wy * this.wy + this.wz * this.wz; if (w2 > 100) { const c = 10 / Math.sqrt(w2); this.wx *= c; this.wy *= c; this.wz *= c; }
    const v2 = this.vx * this.vx + this.vy * this.vy + this.vz * this.vz; if (v2 > 14400) { const c = 120 / Math.sqrt(v2); this.vx *= c; this.vy *= c; this.vz *= c; }
    this.x += h * this.vx; this.y += h * this.vy; this.z += h * this.vz;
    const { qx, qy, qz, qw } = this, hh = 0.5 * h, ox = this.wx * hh, oy = this.wy * hh, oz = this.wz * hh;
    let a0 = qx + qw * ox + qy * oz - qz * oy, a1 = qy + qw * oy + qz * ox - qx * oz, a2 = qz + qw * oz + qx * oy - qy * ox, a3 = qw - qx * ox - qy * oy - qz * oz;
    const ql = 1 / Math.sqrt(a0 * a0 + a1 * a1 + a2 * a2 + a3 * a3); this.qx = a0 * ql; this.qy = a1 * ql; this.qz = a2 * ql; this.qw = a3 * ql;
    this.yawR = this.wx * rx1 + this.wy * uy1 + this.wz * bz1;

    if (this._near.length) this._walls(h);
  }

  _hullContact(vx, vy, vz) { // floor pan, bumpers and roof touching the ground: penalty springs with friction
    const H = this._H || (this._H = { fx: 0, fy: 0, fz: 0, tx: 0, ty: 0, tz: 0 }); H.fx = H.fy = H.fz = H.tx = H.ty = H.tz = 0;
    const { rx0, rx1, rx2, uy0, uy1, uy2, bz0, bz1, bz2, wx, wy, wz } = this;
    for (let i = 0; i < this.hull.length; i++) {
      const p = this.hull[i], lx = p[0], ly = p[1] - this.spec.cogHeight, lz = p[2] - this.cz;
      const X = this.x + rx0 * lx + uy0 * ly + bz0 * lz, Y = this.y + rx1 * lx + uy1 * ly + bz1 * lz, Z = this.z + rx2 * lx + uy2 * ly + bz2 * lz;
      const A = this.w4[p[3]].gp.a, d = (A.y - Y) * A.ny - (X - A.x) * A.nx - (Z - A.z) * A.nz;
      if (d <= 0) continue;
      const nx = A.nx * rx0 + A.ny * rx1 + A.nz * rx2, ny = A.nx * uy0 + A.ny * uy1 + A.nz * uy2, nz = A.nx * bz0 + A.ny * bz1 + A.nz * bz2;
      const pvx = vx + wy * lz - wz * ly, pvy = vy + wz * lx - wx * lz, pvz = vz + wx * ly - wy * lx, vn = pvx * nx + pvy * ny + pvz * nz;
      const N = clamp(2.2e5 * d - 9000 * vn, 0, 4.5e4) * (vn > 0 ? 0.3 : 1), tx = pvx - vn * nx, ty = pvy - vn * ny, tz = pvz - vn * nz;
      const f = 0.42 * N / (Math.sqrt(tx * tx + ty * ty + tz * tz) + 0.35);
      const fx = N * nx - f * tx, fy = N * ny - f * ty, fz = N * nz - f * tz;
      H.fx += fx; H.fy += fy; H.fz += fz; H.tx += ly * fz - lz * fy; H.ty += lz * fx - lx * fz; H.tz += lx * fy - ly * fx;
      if (N > 3000) this.scr = Math.max(this.scr, sat(Math.hypot(tx, tz) / 20) * 0.7);
    }
    return H;
  }

  _driveline(h) {
    const s = this.spec, e = s.engine, w4 = this.w4, L = w4[2], R = w4[3], G = this.G;
    // front wheels: tyre torque, then brake friction that can stop but never reverse them
    for (let i = 0; i < 2; i++) {
      const w = w4[i], J = s.front.wheelInertia; let o = w.w - h * w.tq / J; const lim = w.brk * h / J;
      o = o > lim ? o - lim : o < -lim ? o + lim : 0; w.w = o; w.locked = o === 0;
    }
    const J = s.rear.wheelInertia; let wd = 0.5 * (L.w + R.w), dl = L.w - R.w;

    // traction control: trims torque so the driven wheels stay near a slip target that shrinks while cornering
    let tcOn = false;
    if (this.tc > 0 && this.gear !== 0) {
      const sg = this.gear < 0 ? -1 : 1, kt = lerp(0.24, 0.112, this.tc), ra = s.rear.radius;
      const qa = Math.min(0.82, Math.pow(Math.max(Math.abs(L.tanA), Math.abs(R.tanA)) / s.rear.peakAlpha, 2) * 0.75), tgt = kt * Math.sqrt(1 - qa);
      const sL = (L.w * ra - L.vxc) * sg / Math.max(Math.abs(L.vxc), 3.2), sR = (R.w * ra - R.vxc) * sg / Math.max(Math.abs(R.vxc), 3.2);
      const sl = (Math.max(sL, sR) * 0.7 + Math.min(sL, sR) * 0.3) / tgt;
      this.tcF += h * (sl > 1 ? -22 * Math.min(sl - 1, 2) : 7 * Math.min(1 - sl, 0.7)); this.tcF = clamp(this.tcF, 0.02, 1);
      tcOn = this.tcF < 0.92 && this.thrIn > 0.05;
    } else this.tcF = 1;
    this.tcOn = tcOn;

    // engine
    this.thr += (this.thrIn - this.thr) * Math.min(1, h / e.response);
    if (this.clutch || this.gear === 0) this.starting = false; else if (wd * G < 95 && this.shiftT <= 0) this.starting = true;
    const starting = this.starting; // clutch slipping from rest: TC works the clutch, not the engine
    const rpm = this.we * RPM, lim = this.launch || (starting && this.thr > 0.3) ? 6300 : e.limiter;
    if (this.limT) { if (rpm < lim - 90) this.limT = false; } else if (rpm > lim) this.limT = true;
    const ri = rpm < 0 ? 0 : rpm > 10000 ? 100 : rpm / 100, rj = ri | 0, full = this.etab[rj] + (this.etab[rj + 1] - this.etab[rj]) * (ri - rj);
    const th = this.limT ? 0 : starting ? this.thr : this.thr * this.tcF * this.escCut, fric = e.friction0 + e.friction1 * rpm;
    let Te = th * full - (1 - th) * fric;
    if (rpm < e.idle + 40) Te += clamp((e.idle + 40 - rpm) * 1.2, 0, 160);
    this.eload = th > 0.02 ? th : -Math.min(1, fric / 90) * (rpm > 1500 ? 1 : 0);

    const T0 = L.tq + R.tq; let Jm, Tw, win = wd * G;
    if (this.shiftT > 0) this.shiftT -= h;
    if (this.clutch && (win < 95 || this.gear === 0)) this.clutch = false;
    if (this.clutch) {
      Tw = Te * G * s.efficiency; Jm = 2 * J + e.inertia * G * G;
      wd += h * (Tw - T0) / Jm;
    } else {
      Jm = 2 * J; let cap = 0; const df = this.we - win;
      if (this.gear !== 0 && !(this.launch || (this.hold && this.thrIn < 0.03))) {
        if (this.shiftT > 0 && win > 100) {
          if (df > 0) { cap = th * full * 1.05 + 60; Te = Te > 0 ? Te * 0.15 : Te; }        // upshift: torque filled by the clutch and engine inertia
          else { Te = Math.max(Te, 390); cap = 60; }                                        // downshift: throttle blip
        } else if (win > 105 && !(starting && this.thrIn > 0.02)) cap = starting ? 250 : 750; // close
        else if (this.thrIn > 0.02) cap = clamp((this.we - lerp(115, 560, this.thr)) * 9, 0, 700) * (this.tcF < 1 ? Math.max(this.tcF, 0.1) : 1) * this.escCut; // slipping start
      }
      const tc = df > 0 ? cap : -cap; Tw = tc * G * s.efficiency;
      wd += h * (Tw - T0) / Jm; this.we += h * (Te - tc) / e.inertia; if (this.we < 40) this.we = 40;
      win = wd * G; const d2 = this.we - win;
      if (cap > 0 && win > 105 && (d2 * df <= 0 || Math.abs(d2) < 2)) { this.clutch = true; this.shiftT = 0; }
    }
    // electronic limited-slip differential
    dl += h * (R.tq - L.tq) / J;
    const lock = 2 * Math.min(s.diff.max, s.diff.preload + Math.abs(Tw) * (Tw * G > 0 ? s.diff.power : s.diff.coast) + s.diff.speed * Math.abs(dl)) * h / J;
    dl = dl > lock ? dl - lock : dl < -lock ? dl + lock : 0;
    // rear brakes through the coupled inertias
    const a = Jm * wd, b = J * dl, lL = L.brk * h, lR = R.brk * h;
    let iL = 0.5 * (a + b), iR = 0.5 * (a - b); const sL = iL >= -lL && iL <= lL, sR = iR >= -lR && iR <= lR;
    iL = clamp(iL, -lL, lL); iR = clamp(iR, -lR, lR);
    wd -= (iL + iR) / Jm; dl -= (iL - iR) / J;
    if (sL && sR) { wd = 0; dl = 0; }
    L.w = wd + 0.5 * dl; R.w = wd - 0.5 * dl; L.locked = R.locked = sL && sR;
    if (this.clutch) this.we = Math.max(40, wd * G);
  }

  // ---- collisions, solved in the ground plane against the car's oriented box ----
  _box() {
    let zx = this.bz0, zz = this.bz2, l = Math.hypot(zx, zz); if (l < 0.2) { zx = -this.rx2; zz = this.rx0; l = Math.hypot(zx, zz) || 1; }
    zx /= l; zz /= l; const o = this.spec.boxOffsetZ - this.cz, b = this._b || (this._b = { x: 0, z: 0, zx: 0, zz: 0 });
    b.x = this.x + zx * o; b.z = this.z + zz * o; b.zx = zx; b.zz = zz; return b; // right axis = (zz, -zx)
  }

  _walls(h) {
    const near = this._near, hw = this.halfW, hl = this.halfL;
    for (let i = 0; i < near.length; i++) {
      const c = near[i], b = this._box(), zx = b.zx, zz = b.zz, xx = zz, xz = -zx;
      if (c.r !== undefined) { // post
        const dx = c.x - b.x, dz = c.z - b.z, lx = dx * xx + dz * xz, lz = dx * zx + dz * zz, qx = clamp(lx, -hw, hw), qz = clamp(lz, -hl, hl);
        let ex = lx - qx, ez = lz - qz, d = Math.hypot(ex, ez), dep;
        if (d > c.r) continue;
        if (d > 1e-5) { ex /= d; ez /= d; dep = c.r - d; }
        else if (hw - Math.abs(lx) < hl - Math.abs(lz)) { ex = Math.sign(lx) || 1; ez = 0; dep = hw - Math.abs(lx) + c.r; }
        else { ex = 0; ez = Math.sign(lz) || 1; dep = hl - Math.abs(lz) + c.r; }
        const nx = -(ex * xx + ez * zx), nz = -(ex * xz + ez * zz);
        this._hit(nx, nz, b.x + qx * xx + qz * zx, b.z + qx * xz + qz * zz, dep, h);
        continue;
      }
      // wall segment: separating axes = box x, box z, wall normal
      const ax = c.x1 - b.x, az = c.z1 - b.z, bx = c.x2 - b.x, bz = c.z2 - b.z;
      const a0 = ax * xx + az * xz, a1 = ax * zx + az * zz, b0 = bx * xx + bz * xz, b1 = bx * zx + bz * zz;
      const ox = Math.min(hw - Math.min(a0, b0), Math.max(a0, b0) + hw); if (ox <= 0) continue;
      const oz = Math.min(hl - Math.min(a1, b1), Math.max(a1, b1) + hl); if (oz <= 0) continue;
      const sx = b0 - a0, sz = b1 - a1, sl = Math.hypot(sx, sz); if (sl < 1e-4) continue;
      let nx = -sz / sl, nz = sx / sl; const off = a0 * nx + a1 * nz; if (off > 0) { nx = -nx; nz = -nz; } // points from the wall to the car
      const dn = hw * Math.abs(nx) + hl * Math.abs(nz) - Math.abs(off); if (dn <= 0) continue;
      // part of the segment inside the box
      let t0 = 0, t1 = 1;
      if (Math.abs(sx) > 1e-9) { const p = (-hw - a0) / sx, q = (hw - a0) / sx; t0 = Math.max(t0, Math.min(p, q)); t1 = Math.min(t1, Math.max(p, q)); }
      if (Math.abs(sz) > 1e-9) { const p = (-hl - a1) / sz, q = (hl - a1) / sz; t0 = Math.max(t0, Math.min(p, q)); t1 = Math.min(t1, Math.max(p, q)); }
      if (t0 > t1) continue;
      const tm = 0.5 * (t0 + t1), cx = a0 + sx * tm, cz = a1 + sz * tm; let dep = dn;
      // the end of a wall poking into the car: use the car's own face, but only if clearly shallower (avoids snagging on joints)
      if (dn > 0.16 && (t0 === 0 || t1 === 1) && Math.min(ox, oz) < dn * 0.6) {
        if (ox < oz) { dep = ox; nx = hw - Math.min(a0, b0) < Math.max(a0, b0) + hw ? -1 : 1; nz = 0; }
        else { dep = oz; nx = 0; nz = hl - Math.min(a1, b1) < Math.max(a1, b1) + hl ? -1 : 1; }
      }
      this._hit(nx * xx + nz * zx, nx * xz + nz * zz, b.x + cx * xx + cz * zx, b.z + cx * xz + cz * zz, dep, h);
    }
  }

  // contact with something immovable. n points at the car.
  _hit(nx, nz, px, pz, depth, h) {
    const s = this.spec, m = s.mass, Iy = s.inertia.yaw, rx = px - this.x, rz = pz - this.z, wy = this.yawR;
    this.x += nx * depth * 0.9; this.z += nz * depth * 0.9;
    const ux = this.vx + wy * rz, uz = this.vz - wy * rx, vn = ux * nx + uz * nz; if (vn >= 0) return 0;
    const cn = rz * nx - rx * nz, e = vn < -1.2 ? clamp(0.30 + vn * 0.006, 0.08, 0.3) : 0; // [E] stiff bumps bounce less the harder they are
    const j = -(1 + e) * vn / (1 / m + cn * cn / Iy);
    const tx = -nz, tz = nx, vt = ux * tx + uz * tz, ct = rz * tx - rx * tz; let jt = -vt / (1 / m + ct * ct / Iy); const fm = 0.28 * j; jt = clamp(jt, -fm, fm);
    this._push(nx * j + tx * jt, nz * j + tz * jt, cn * j + ct * jt);
    this._impact(j, px, pz, Math.abs(vt), h);
    return j;
  }
  _push(jx, jz, jy) { // linear impulse and yaw impulse, plus a limited pitch/roll kick because the contact is below the CoG
    const s = this.spec; this.vx += jx / s.mass; this.vz += jz / s.mass;
    const dy = jy / s.inertia.yaw; this.wx += dy * this.rx1; this.wy += dy * this.uy1; this.wz += dy * this.bz1; this.yawR += dy;
    const fb = jx * this.bz0 + jz * this.bz2, lr = jx * this.rx0 + jz * this.rx2;
    this.wx -= clamp(0.06 * fb / s.inertia.pitch, -1.1, 1.1); this.wz += clamp(0.03 * lr / s.inertia.roll, -0.9, 0.9);
  }
  _impact(j, px, pz, vt, h) {
    const st = this.state;
    if (j > 700) { if (st.impact < j * 0.35) st.hits++; if (j > st.impact) { st.impact = j; const dx = px - this.x, dz = pz - this.z; st.impactX = dx * this.rx0 + dz * this.rx2; st.impactZ = dx * this.bz0 + dz * this.bz2 + this.cz; } }
    this.scr = Math.max(this.scr, sat(vt / 25) * sat(j / (h * 9000) + 0.2));
  }

  /** Car against car, or against a plain body {x,z,yaw,vx,vz,mass?,halfL?,halfW?,y?} (traffic). Call once per pair per frame after step().
   *  Both cars are pushed; a plain body gets vx,vz changed in place if it has them. Returns the impulse in N s (0 = no contact). */
  collideCars(other) {
    const oc = other instanceof CarPhysics ? other : null;
    if (oc) oc._basis(); this._basis();
    const oy = oc ? oc.y - oc.spec.cogHeight : (other.y !== undefined ? other.y : this.y - this.spec.cogHeight);
    if (Math.abs(oy - (this.y - this.spec.cogHeight)) > 1.35) return 0;
    const A = this._box(); let bx, bz, bzx, bzz, hw, hl;
    if (oc) { const B = oc._box(); bx = B.x; bz = B.z; bzx = B.zx; bzz = B.zz; hw = oc.halfW; hl = oc.halfL; }
    else { bx = other.x; bz = other.z; const y = other.yaw || 0; bzx = Math.sin(y); bzz = Math.cos(y); hw = other.halfW || 0.9; hl = other.halfL || 2.2; }
    const dx = bx - A.x, dz = bz - A.z, rr = Math.hypot(hw, hl) + this.boundR; if (dx * dx + dz * dz > rr * rr) return 0;
    const HW = this.halfW, HL = this.halfL;
    let best = 1e9, nx = 0, nz = 0;
    for (let k = 0; k < 4; k++) {
      const x = k === 0 ? A.zz : k === 1 ? A.zx : k === 2 ? bzz : bzx, z = k === 0 ? -A.zx : k === 1 ? A.zz : k === 2 ? -bzx : bzz;
      const ra = HW * Math.abs(A.zz * x - A.zx * z) + HL * Math.abs(A.zx * x + A.zz * z), rb = hw * Math.abs(bzz * x - bzx * z) + hl * Math.abs(bzx * x + bzz * z);
      const d = dx * x + dz * z, o = ra + rb - Math.abs(d); if (o <= 0) return 0;
      if (o < best) { best = o; const g = d > 0 ? -1 : 1; nx = x * g; nz = z * g; } // normal points at this car
    }
    // contact point: mean of corners of each box inside the other
    let px = 0, pz = 0, n = 0;
    for (let k = 0; k < 8; k++) {
      const sx = k & 1 ? 1 : -1, sz = k & 2 ? 1 : -1; let x, z, lx, lz, w, l;
      if (k < 4) { x = A.x + A.zz * HW * sx + A.zx * HL * sz; z = A.z - A.zx * HW * sx + A.zz * HL * sz; lx = (x - bx) * bzz - (z - bz) * bzx; lz = (x - bx) * bzx + (z - bz) * bzz; w = hw; l = hl; }
      else { x = bx + bzz * hw * sx + bzx * hl * sz; z = bz - bzx * hw * sx + bzz * hl * sz; lx = (x - A.x) * A.zz - (z - A.z) * A.zx; lz = (x - A.x) * A.zx + (z - A.z) * A.zz; w = HW; l = HL; }
      if (Math.abs(lx) <= w + 0.02 && Math.abs(lz) <= l + 0.02) { px += x; pz += z; n++; }
    }
    if (n) { px /= n; pz /= n; } else { px = (A.x + bx) / 2; pz = (A.z + bz) / 2; }
    const m1 = this.spec.mass, I1 = this.spec.inertia.yaw, m2 = oc ? oc.spec.mass : other.mass || 1300, I2 = oc ? oc.spec.inertia.yaw : m2 * 1.5;
    const ov = oc ? oc.vx : other.vx || 0, ow = oc ? oc.vz : other.vz || 0, o2x = oc ? oc.x : bx, o2z = oc ? oc.z : bz, w2 = oc ? oc.yawR || 0 : 0, w1 = this.yawR || 0;
    const f1 = m2 / (m1 + m2), push = Math.min(best, 0.6) * 0.9;
    this.x += nx * push * f1; this.z += nz * push * f1;
    if (oc) { oc.x -= nx * push * (1 - f1); oc.z -= nz * push * (1 - f1); }
    const r1x = px - this.x, r1z = pz - this.z, r2x = px - o2x, r2z = pz - o2z;
    const ux = this.vx + w1 * r1z - ov - w2 * r2z, uz = this.vz - w1 * r1x - ow + w2 * r2x, vn = ux * nx + uz * nz;
    let j = 0;
    if (vn < 0) {
      const c1 = r1z * nx - r1x * nz, c2 = r2z * nx - r2x * nz, e = vn < -1 ? 0.2 : 0; j = -(1 + e) * vn / (1 / m1 + 1 / m2 + c1 * c1 / I1 + c2 * c2 / I2);
      const tx = -nz, tz = nx, vt = ux * tx + uz * tz, t1 = r1z * tx - r1x * tz, t2 = r2z * tx - r2x * tz; const jt = clamp(-vt / (1 / m1 + 1 / m2 + t1 * t1 / I1 + t2 * t2 / I2), -0.2 * j, 0.2 * j);
      const jx = nx * j + tx * jt, jz = nz * j + tz * jt;
      this._push(jx, jz, c1 * j + t1 * jt); this._impact(j, px, pz, Math.abs(vt), 1 / 60);
      if (oc) { oc._push(-jx, -jz, -(c2 * j + t2 * jt)); oc._impact(j, px, pz, Math.abs(vt), 1 / 60); }
      else if (other.vx !== undefined) { other.vx -= jx / m2; other.vz -= jz / m2; }
    }
    this._sync(0); if (oc) oc._sync(0);
    return j;
  }

  _sync(dt) { // publish the state object
    const s = this.spec, st = this.state; this._basis();
    const h = s.cogHeight, cz = this.cz, { rx1, uy1, bz0, bz1, bz2 } = this;
    this.yawR = this.wx * rx1 + this.wy * uy1 + this.wz * bz1;
    st.x = this.x - this.uy0 * h - bz0 * cz; st.y = this.y - uy1 * h - bz1 * cz; st.z = this.z - this.uy2 * h - bz2 * cz;
    st.qx = this.qx; st.qy = this.qy; st.qz = this.qz; st.qw = this.qw; st.vx = this.vx; st.vy = this.vy; st.vz = this.vz;
    st.yaw = Math.atan2(bz0, bz2); st.yawRate = this.yawR;
    st.speed = Math.sqrt(this.vx * this.vx + this.vy * this.vy + this.vz * this.vz); st.kmh = st.speed * 3.6; st.distance += st.speed * dt;
    st.rpm = this.we * RPM; st.gear = this.gear; st.steerAngle = this.steerA || 0; st.drsOpen = this.drs;
    st.gLat = this.gLat; st.gLong = this.gLong; st.downforce = this.df || 0;
    st.limiter = this.limT && this.we * RPM > s.engine.limiter - 200; st.tcActive = this.tcOn; st.absActive = this.absOn; st.escActive = this.escOn; st.launch = !!this.launch; st.shifting = this.shiftT > 0;
    st.engineLoad = this.eload || 0; st.sideSlip = this.betaR || 0;
    if (dt > 0) { st.impact *= Math.exp(-dt / 0.25); if (st.impact < 1) st.impact = 0; st.scrape = Math.max(this.scr, st.scrape - dt * 6); this.scr = 0; }
    let slide = 0, air = 0, tq = 0;
    for (let i = 0; i < 4; i++) {
      const w = this.w4[i], o = st.wheels[i], f = i < 2, a = f ? s.front : s.rear, x0 = w.c - w.c0;
      if (dt > 0) { w.spin -= w.w * dt; if (w.spin < -6.283185307179586) w.spin += 6.283185307179586 * Math.floor(-w.spin / 6.283185307179586); else if (w.spin > 6.283185307179586) w.spin -= 6.283185307179586 * Math.floor(w.spin / 6.283185307179586); }
      o.x = w.px; o.y = w.hub0 + x0; o.z = w.pz; o.spin = w.spin; o.steer = w.steer; o.camber = (w.left ? 1 : -1) * (a.camber - a.camberGain * x0);
      o.load = w.fz; o.slipRatio = w.kappa; o.slipAngle = Math.atan(w.tanA); o.contact = w.fz > 0; o.surface = w.surf; o.compression = clamp(w.c / a.travel, 0, 1); o.temp = w.temp; o.omega = w.w;
      const ss = Math.hypot(w.vs, w.vy), sl = w.fz > 100 ? clamp(w.s - 0.85, 0, 2) * sat(ss / 1.5) : 0; o.slide = sl; o.slipSpeed = ss; if (sl > slide) slide = sl; if (w.fz <= 0) air++;
      if (f) tq += w.fy * Math.max(0, 1 - w.s * 0.8);
    }
    st.slide = slide; st.airborne = air === 4; st.steerTorque = clamp(tq / 4500, -1, 1);
    st.flipped = uy1 < 0.35; st.flippedTime = st.flipped && st.speed < 2 ? st.flippedTime + dt : 0;
    this._draft = num(st.draft, 0, 1);
    const gc = this._gripC || (this._gripC = new Float64Array(5)); for (let i = 0; i < 5; i++) gc[i] = this._grip(i);
  }
}

// ---- Rivals --------------------------------------------------------------------------------------------------------

const lineCache = new WeakMap();
/** Smooth driving line, curvature and speed limit along a route {points, half, closed}. Cached per route object. */
export class RacingLine {
  static for(route) { let l = lineCache.get(route); if (!l) lineCache.set(route, l = new RacingLine(route)); return l; }
  constructor(route, { margin = 2.4, iterations = 260 } = {}) {
    const P = route.points, n = P.length >> 1, closed = !!route.closed; this.n = n; this.closed = closed;
    const off = new Float64Array(n), nx = new Float64Array(n), nz = new Float64Array(n), lim = new Float64Array(n), X = this.x = new Float64Array(n), Z = this.z = new Float64Array(n);
    const ix = (i) => (closed ? (i + n) % n : clamp(i, 0, n - 1));
    for (let i = 0; i < n; i++) {
      const a = ix(i - 1), b = ix(i + 1), tx = P[b * 2] - P[a * 2], tz = P[b * 2 + 1] - P[a * 2 + 1], l = Math.hypot(tx, tz) || 1;
      nx[i] = -tz / l; nz[i] = tx / l; // right of travel
      lim[i] = Math.max(0.2, (route.half ? route.half[i] : 5) - margin); X[i] = P[i * 2]; Z[i] = P[i * 2 + 1];
    }
    for (let it = 0; it < iterations; it++) for (let i = closed ? 0 : 1; i < (closed ? n : n - 1); i++) { // minimise bending inside the road
      const a = ix(i - 1), b = ix(i + 1), a2 = ix(i - 2), b2 = ix(i + 2);
      const gx = (4 * (X[a] + X[b]) - X[a2] - X[b2]) / 6 - X[i], gz = (4 * (Z[a] + Z[b]) - Z[a2] - Z[b2]) / 6 - Z[i];
      off[i] = clamp(off[i] + 0.9 * (gx * nx[i] + gz * nz[i]), -lim[i], lim[i]);
      X[i] = P[i * 2] + nx[i] * off[i]; Z[i] = P[i * 2 + 1] + nz[i] * off[i];
    }
    this.nx = nx; this.nz = nz; this.off = off; this.lim = lim;
    const S = this.s = new Float64Array(n), K = this.k = new Float64Array(n), raw = new Float64Array(n);
    for (let i = 1; i < n; i++) S[i] = S[i - 1] + Math.hypot(X[i] - X[i - 1], Z[i] - Z[i - 1]);
    this.length = S[n - 1] + (closed ? Math.hypot(X[0] - X[n - 1], Z[0] - Z[n - 1]) : 0);
    for (let i = 0; i < n; i++) { // signed curvature through i-2, i, i+2; + = right
      const a = ix(i - 2), b = ix(i + 2), ux = X[i] - X[a], uz = Z[i] - Z[a], vx = X[b] - X[i], vz = Z[b] - Z[i], wx = X[b] - X[a], wz = Z[b] - Z[a];
      const d = Math.hypot(ux, uz) * Math.hypot(vx, vz) * Math.hypot(wx, wz); raw[i] = d > 1e-6 ? 2 * (ux * vz - uz * vx) / d : 0;
    }
    for (let i = 0; i < n; i++) K[i] = (raw[ix(i - 1)] + 2 * raw[i] + raw[ix(i + 1)]) / 4;
    this.prof = new Map();
  }
  /** Target speed at each point for a lateral g, braking g and top speed. */
  profile(latG = 1.25, brakeG = 1.0, vmax = 82) {
    const key = latG.toFixed(2) + brakeG.toFixed(2) + vmax.toFixed(0); let v = this.prof.get(key); if (v) return v;
    const n = this.n, K = this.k, ay = latG * G0, aero = 0.0075 * latG; v = new Float64Array(n);
    for (let i = 0; i < n; i++) { const k = Math.abs(K[i]) - aero * 0.001; v[i] = k > 1e-5 ? Math.min(vmax, Math.sqrt(ay / k)) : vmax; }
    const seg = (i, j) => Math.max(0.5, Math.hypot(this.x[i] - this.x[j], this.z[i] - this.z[j]));
    for (let pass = 0; pass < (this.closed ? 2 : 1); pass++) for (let q = n - 1; q >= 0; q--) {
      const j = q + 1; if (j >= n && !this.closed) continue; const b = j % n, use = Math.min(1, v[b] * v[b] * Math.abs(K[b]) / ay), ab = brakeG * G0 * Math.sqrt(Math.max(0.08, 1 - use * use)) * (1 + v[b] * v[b] * 9e-5);
      v[q] = Math.min(v[q], Math.sqrt(v[b] * v[b] + 2 * ab * seg(q, b)));
    }
    this.prof.set(key, v); return v;
  }
}

/** Drives a CarPhysics (or anything with the same state/step/maxSteer) along a route.
 *  const ai = new AIDriver(route, {skill, offset}); ai.place(car, index); car.step(dt, ai.drive(car, dt, others));
 *  skill 0..1; pace multiplies speed (rubber banding); offset = metres right of the line; others = cars whose .state to avoid. */
export class AIDriver {
  constructor(route, { skill = 0.85, offset = 0, pace = 1, seed = 1 } = {}) {
    this.route = route; this.line = RacingLine.for(route); this.skill = skill; this.offset = offset; this.pace = pace; this.i = 0; this.lap = 0; this.done = false;
    this.side = 0; this.stuck = 0; this.back = 0; this.tries = 0; this.stuckTime = 0; this.ax = NaN; this.az = NaN; this.phase = seed * 2.399; this.t = 0;
    this.input = { throttle: 0, brake: 0, steer: 0, handbrake: 0, shiftUp: false, shiftDown: false, reverse: false, auto: true, tc: 1, abs: true, esc: 1, drs: false, steerAssist: 1 };
  }
  get progress() { return this.lap * this.line.length + this.line.s[this.i]; }
  /** Reset the car onto the line at point index i, facing along it. */
  place(car, i = 0, speed = 0, offset = this.offset) {
    const l = this.line; i = l.closed ? (i % l.n + l.n) % l.n : clamp(i, 0, l.n - 2); this.i = i; const o = clamp(offset, -l.lim[i] - l.off[i], l.lim[i] - l.off[i]);
    const dx = l.nz[i], dz = -l.nx[i]; car.reset(l.x[i] + l.nx[i] * o, l.z[i] + l.nz[i] * o, Math.atan2(-dx, -dz), speed); this.side = o; return this;
  }
  _find(x, z) {
    const l = this.line, n = l.n; let best = 1e18, bi = this.i;
    for (let k = -4; k <= 14; k++) { let j = this.i + k; if (l.closed) j = (j + n) % n; else if (j < 0 || j >= n) continue; const dx = l.x[j] - x, dz = l.z[j] - z, d = dx * dx + dz * dz; if (d < best) { best = d; bi = j; } }
    if (best > 900) for (let j = 0; j < n; j++) { const dx = l.x[j] - x, dz = l.z[j] - z, d = dx * dx + dz * dz; if (d < best) { best = d; bi = j; } } // lost: search everything
    if (l.closed) { if (this.i > n * 0.75 && bi < n * 0.25) this.lap++; else if (this.i < n * 0.25 && bi > n * 0.75) this.lap--; } else if (bi >= n - 3) this.done = true;
    this.i = bi; return Math.sqrt(best);
  }
  drive(car, dt, others) {
    const st = car.state, l = this.line, inp = this.input, n = l.n; this.t += dt;
    this._find(st.x, st.z);
    const fx = -Math.sin(st.yaw), fz = -Math.cos(st.yaw), v = st.vx * fx + st.vz * fz, i = this.i;
    // give way or go around
    let kmax = 0; for (let q = 0, m = 4 + (Math.abs(v) * 0.45 | 0); q < m; q += 2) kmax = Math.max(kmax, Math.abs(l.k[l.closed ? (i + q) % n : Math.min(n - 1, i + q)]));
    const room = l.lim[i] > 2 && kmax < 0.014;
    let want = this.offset + Math.sin(this.t * 0.21 + this.phase) * 0.35, slow = 1e9;
    if (others) for (let k = 0; k < others.length; k++) {
      const o = others[k].state || others[k]; if (o === st) continue; const dx = o.x - st.x, dz = o.z - st.z, d = dx * dx + dz * dz; if (d > 1600) continue;
      const along = dx * fx + dz * fz, lat = -dx * fz + dz * fx, ov = (o.vx || 0) * fx + (o.vz || 0) * fz; // lat + = right
      if (along < -4.8 || along > 7 + Math.max(4, (v - ov) * 1.8) || Math.abs(lat) > 2.7) continue;
      const shift = (lat >= 0 ? -1 : 1) * (2.7 - Math.abs(lat));
      if (room) want = this.side + shift; else want = this.side + shift * (along < 4.8 ? 0.35 : 0); // no overtaking into narrow roads or corners
      if (along > 4 ? Math.abs(lat) < (room ? 1.8 : 2.3) : along > 0.8 && !room) slow = Math.min(slow, Math.max(1.5, ov - 0.6) + Math.max(0, along - 7) * 0.9);
    }
    want = clamp(want, -l.lim[i] - l.off[i], l.lim[i] - l.off[i]); this.side += clamp(want - this.side, -2.6 * dt, 2.6 * dt);
    // aim point
    const look = 4 + Math.abs(v) * (0.28 + 0.0022 * Math.abs(v)); let j = i, acc = 0; while (acc < look) { const q = l.closed ? (j + 1) % n : Math.min(j + 1, n - 1); if (q === j) break; acc += Math.hypot(l.x[q] - l.x[j], l.z[q] - l.z[j]); j = q; if (acc > 200) break; }
    const sh = this.side - clamp(l.k[(i + j) >> 1] * (j >= i ? 1 : 0) * look * look * 0.09, -0.9, 0.9); // shifted outwards by what a chord would cut off the corner
    const ax = l.x[j] + l.nx[j] * sh - st.x, az = l.z[j] + l.nz[j] * sh - st.z, D2 = Math.max(9, ax * ax + az * az);
    const lx = -ax * fz + az * fx, lz = ax * fx + az * fz; let curv = 2 * lx / D2; if (lz < 0) curv = Math.sign(lx || 1) * 0.2;
    const L = 2.457, u = Math.abs(v), delta = Math.atan(L * curv) + curv * u * u * 0.0021; // + right, with an understeer allowance
    inp.steer = clamp(delta / car.maxSteer(v, 1), -1, 1);
    // speed
    const sk = this.skill, prof = l.profile(lerp(0.75, 1.32, sk), lerp(0.6, 1.02, sk), lerp(55, 82, sk));
    const mu = car._mu ? clamp(car._mu, 0.3, 1) : 1, g = Math.sqrt(mu) * (mu < 0.95 ? 0.94 : 1), ahead = l.closed ? (i + 1 + (u * 0.06 | 0)) % n : Math.min(n - 1, i + 1 + (u * 0.06 | 0));
    let vt = Math.min(prof[ahead] * this.pace * g, slow); if (this.done) vt = 0;
    const e = vt - v; inp.throttle = e > 0 ? clamp(0.25 + e * 0.45, 0, 1) : clamp(0.25 + e * 0.5, 0, 1); inp.brake = e < -0.6 ? clamp((-e - 0.6) * 0.28, 0, 1) : 0; if (this.done && u < 1) { inp.throttle = 0; inp.brake = 1; }
    inp.drs = u > 45 && inp.throttle > 0.95 && Math.abs(inp.steer) < 0.12;
    // stuck (no 3 m of progress for a while): back out, longer each time. stuckTime lets the race put a hopeless car back on the road
    const mx = st.x - this.ax, mz = st.z - this.az; if (!(mx * mx + mz * mz < 9)) { this.ax = st.x; this.az = st.z; this.stuckTime = this.stuck = 0; if (v > 4) this.tries = 0; }
    inp.reverse = false;
    if (this.back > 0) { this.back -= dt; inp.reverse = true; inp.throttle = 0.5; inp.brake = 0; inp.steer = clamp(-inp.steer * 1.5, -1, 1); }
    else if (!this.done) { this.stuck += dt; this.stuckTime += dt; if (this.stuck > 1.8) { this.stuck = 0; this.back = 1.3 + 0.5 * Math.min(4, this.tries++) + (this.phase % 1) * 0.6; } if (v < -0.7) { inp.throttle = 0; inp.brake = 1; } }
    return inp;
  }
}
