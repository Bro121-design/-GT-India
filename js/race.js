// Race logic: route geometry, racing line, rivals, laps, positions, ghost. No three.js, runs in Node.
// Lateral convention used everywhere here: + = right of the direction of travel.
const G = 9.81, TAU = Math.PI * 2;
const clamp = (v, a, b) => v < a ? a : v > b ? b : v;
const lerp = (a, b, t) => a + (b - a) * t;
const wrapPi = a => { a %= TAU; return a > Math.PI ? a - TAU : a < -Math.PI ? a + TAU : a; };
const yawOf = (dx, dz) => Math.atan2(-dx, -dz);              // 0 = north (-z), + = left

export function fmtTime(t, d = 3) {
  if (t == null || !isFinite(t)) return '–:––.–––'.slice(0, d ? 5 + d : 4);
  const p = 10 ** d; let n = Math.round(t * p); const m = Math.floor(n / (60 * p)); n -= m * 60 * p;
  const s = Math.floor(n / p), f = n - s * p;
  return m + ':' + String(s).padStart(2, '0') + (d ? '.' + String(f).padStart(d, '0') : '');
}

/* ------------------------------------------------------------------ route geometry */
export class RouteLine {
  constructor(route) {
    const P = route.points; let n = P.length >> 1;
    this.closed = !!route.closed;
    if (this.closed && n > 3 && Math.hypot(P[0] - P[2 * n - 2], P[1] - P[2 * n - 1]) < 1) n--;
    this.n = n;
    this.x = new Float64Array(n); this.z = new Float64Array(n); this.half = new Float32Array(n);
    this.s = new Float64Array(n + 1); this.tx = new Float32Array(n); this.tz = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      this.x[i] = P[2 * i]; this.z[i] = P[2 * i + 1];
      this.half[i] = (route.half && route.half[i]) || 5;
    }
    const nx = i => this.closed ? (i + 1) % n : Math.min(i + 1, n - 1), pv = i => this.closed ? (i + n - 1) % n : Math.max(i - 1, 0);
    for (let i = 0; i < n; i++) {
      const j = nx(i), d = Math.hypot(this.x[j] - this.x[i], this.z[j] - this.z[i]);
      this.s[i + 1] = this.s[i] + ((this.closed || i < n - 1) ? d : 0);
      const a = pv(i); let dx = this.x[j] - this.x[a], dz = this.z[j] - this.z[a]; const l = Math.hypot(dx, dz) || 1;
      this.tx[i] = dx / l; this.tz[i] = dz / l;
    }
    this.length = this.s[n];
    this._next = nx; this._prev = pv;
    this.off = new Float32Array(n);
    this._raceLine();
    this.k = this._curv(this.off); const raw = this._curv(new Float32Array(n)); this.kc = new Float32Array(n);   // kc: smoothed centreline curvature, + = right
    for (let i = 0; i < n; i++) { let q = 0, c = 0; for (let d = -3; d <= 3; d++) { const j = this.closed ? (i + d + n) % n : i + d; if (j >= 0 && j < n) { q += raw[j]; c++; } } this.kc[i] = q / c; }
  }
  wrap(s) { return this.closed ? ((s % this.length) + this.length) % this.length : clamp(s, 0, this.length); }
  index(s) {                                                   // segment index holding s
    s = this.wrap(s); let lo = 0, hi = this.n - 1;
    while (lo < hi) { const m = (lo + hi + 1) >> 1; if (this.s[m] <= s) lo = m; else hi = m - 1; }
    return lo;
  }
  at(s, lat, out) {                                            // world position on the route, lat metres right of centre
    s = this.wrap(s); const i = this.index(s), j = this._next(i), l = this.s[i + 1] - this.s[i];
    const f = l > 1e-6 ? (s - this.s[i]) / l : 0;
    let tx = lerp(this.tx[i], this.tx[j], f), tz = lerp(this.tz[i], this.tz[j], f); const q = Math.hypot(tx, tz) || 1; tx /= q; tz /= q;
    out.x = lerp(this.x[i], this.x[j], f) - tz * lat; out.z = lerp(this.z[i], this.z[j], f) + tx * lat;
    out.dx = tx; out.dz = tz; out.yaw = yawOf(tx, tz); out.half = lerp(this.half[i], this.half[j], f); out.i = i; out.f = f;
    return out;
  }
  sample(arr, i, f) { return lerp(arr[i], arr[this._next(i)], f); }
  // nearest point; hint < 0 searches everything, otherwise only [back, fwd] metres around segment `hint`
  project(x, z, hint, back, fwd, out) {
    let i0 = 0, cnt = this.closed ? this.n : this.n - 1;
    if (hint >= 0) {
      const step = this.length / this.n, b = Math.ceil(back / step), w = b + Math.ceil(fwd / step) + 1;
      i0 = hint - b; cnt = Math.min(cnt, w);
    }
    let best = 1e18, bi = 0, bf = 0;
    for (let c = 0; c < cnt; c++) {
      let i = i0 + c;
      if (this.closed) i = ((i % this.n) + this.n) % this.n; else if (i < 0 || i >= this.n - 1) continue;
      const j = this._next(i), ax = this.x[i], az = this.z[i], ex = this.x[j] - ax, ez = this.z[j] - az, l2 = ex * ex + ez * ez || 1e-9;
      const f = clamp(((x - ax) * ex + (z - az) * ez) / l2, 0, 1), dx = x - ax - ex * f, dz = z - az - ez * f, d = dx * dx + dz * dz;
      if (d < best) { best = d; bi = i; bf = f; }
    }
    const j = this._next(bi), tx = lerp(this.tx[bi], this.tx[j], bf), tz = lerp(this.tz[bi], this.tz[j], bf);
    const cx = lerp(this.x[bi], this.x[j], bf), cz = lerp(this.z[bi], this.z[j], bf);
    out.i = bi; out.f = bf; out.s = this.s[bi] + (this.s[bi + 1] - this.s[bi]) * bf; out.dist = Math.sqrt(best);
    out.lat = -(x - cx) * tz + (z - cz) * tx; out.half = lerp(this.half[bi], this.half[j], bf); out.dx = tx; out.dz = tz;
    return out;
  }
  _raceLine() {                                                // relax lateral offsets towards minimum curvature
    const { n, x, z, tx, tz, off } = this, m = i => Math.max(0, this.half[i] - 1.75);
    for (const st of [16, 8, 4, 2, 1]) {
      const it = st > 4 ? 60 : 50;
      for (let k = 0; k < it; k++) for (let i = 0; i < n; i++) {
        let a = i - st, b = i + st;
        if (this.closed) { a = (a + n) % n; b %= n; } else if (a < 0 || b >= n) continue;
        const px = (x[a] - tz[a] * off[a] + x[b] - tz[b] * off[b]) / 2 - x[i], pz = (z[a] + tx[a] * off[a] + z[b] + tx[b] * off[b]) / 2 - z[i];
        const w = -px * tz[i] + pz * tx[i], lim = m(i);
        off[i] = clamp(off[i] + (w - off[i]) * .6, -lim, lim);
      }
    }
  }
  _curv(off) {
    const { n, x, z, tx, tz } = this, k = new Float32Array(n), st = 2;
    const X = i => x[i] - tz[i] * off[i], Z = i => z[i] + tx[i] * off[i];
    for (let i = 0; i < n; i++) {
      let a = i - st, b = i + st;
      if (this.closed) { a = (a + n) % n; b %= n; } else { a = Math.max(a, 0); b = Math.min(b, n - 1); if (a === i || b === i) continue; }
      const ux = X(i) - X(a), uz = Z(i) - Z(a), vx = X(b) - X(i), vz = Z(b) - Z(i), wx = X(b) - X(a), wz = Z(b) - Z(a);
      k[i] = 2 * (ux * vz - uz * vx) / ((Math.hypot(ux, uz) * Math.hypot(vx, vz) * Math.hypot(wx, wz)) || 1e9);
    }
    return k;
  }
  // speed profile in m/s along the racing line for a grip multiplier (1 = GT3 RS on dry asphalt)
  speeds(grip = 1, vmax = 82) {
    const { n, s, k } = this, v = new Float32Array(n), mu = 1.25 * grip, aero = .00013 * grip;   // lateral g = mu + aero v^2
    for (let i = 0; i < n; i++) {
      const c = Math.abs(k[i]), d = c - aero * G;               // v^2 c = g (mu + aero v^2)
      v[i] = d > 1e-5 ? Math.min(vmax, Math.sqrt(mu * G / d)) : vmax;
    }
    const passes = this.closed ? 2 : 1;
    for (let p = 0; p < passes; p++) for (let i = n - 1; i >= 0; i--) {
      if (!this.closed && i === n - 1) continue;
      const j = this._next(i), d = s[i + 1] - s[i], a = (mu + aero * v[j] * v[j]) * G * .82; v[i] = Math.min(v[i], Math.sqrt(v[j] * v[j] + 2 * a * d));
    }
    for (let p = 0; p < passes; p++) for (let i = 0; i < n; i++) {
      if (!this.closed && i === n - 1) continue;
      const j = this._next(i), d = s[i + 1] - s[i], a = accel(v[i]); v[j] = Math.min(v[j], Math.sqrt(v[i] * v[i] + 2 * a * d));
    }
    return v;
  }
}
const accel = v => Math.max(.4, Math.min(9.2, 250 / Math.max(v, 1)) - .00034 * v * v - .15);   // GT3 RS: about 3.2 s to 100, 296 km/h

/* ------------------------------------------------------------------ car contact */
const HL = 2.29, HW = .95;                                      // 992 GT3 RS half length and width
export function carsOverlap(ax, az, ayaw, bx, bz, byaw, out, bl = HL, bw = HW) {
  const dx = bx - ax, dz = bz - az; if (dx * dx + dz * dz > (HL + bl + 1.6) ** 2) return false;
  let best = 1e9, nx = 0, nz = 0;
  const fa = [-Math.sin(ayaw), -Math.cos(ayaw)], fb = [-Math.sin(byaw), -Math.cos(byaw)];
  for (let k = 0; k < 4; k++) {
    const f = k < 2 ? fa : fb, ux = k & 1 ? -f[1] : f[0], uz = k & 1 ? f[0] : f[1];
    const ra = HL * Math.abs(fa[0] * ux + fa[1] * uz) + HW * Math.abs(-fa[1] * ux + fa[0] * uz);
    const rb = bl * Math.abs(fb[0] * ux + fb[1] * uz) + bw * Math.abs(-fb[1] * ux + fb[0] * uz);
    const d = dx * ux + dz * uz, pen = ra + rb - Math.abs(d);
    if (pen <= 0) return false;
    if (pen < best) { best = pen; const g = d < 0 ? -1 : 1; nx = ux * g; nz = uz * g; }
  }
  out.nx = nx; out.nz = nz; out.depth = best; return true;     // normal points from a to b
}

/* ------------------------------------------------------------------ light rival */
const RATIO = [0, 15.2, 10.6, 8.0, 6.35, 5.2, 4.35, 3.75], WR = .36;     // overall ratios, only for sound and the wheels
const NAMES = ['Arjun Sandhu', 'Meera Kapoor', 'Jaspreet Gill', 'Kabir Malhotra', 'Simran Bains', 'Rohan Dhillon', 'Tara Bedi'];
export const RIVAL_COLOURS = ['#F2B705', '#1B4F9C', '#16794B', '#F6F4EC', '#6E7276', '#C9301C', '#7FB4C9'];
const mkState = () => ({
  x: 0, y: 0, z: 0, qx: 0, qy: 0, qz: 0, qw: 1, vx: 0, vy: 0, vz: 0, yaw: 0, yawRate: 0, speed: 0, kmh: 0, rpm: 1000, gear: 1, throttle: 0, brake: 0,
  steerAngle: 0, drsOpen: 0, gLat: 0, gLong: 0, downforce: 0, limiter: false, tcActive: false, absActive: false, impact: 0,
  wheels: [0, 1, 2, 3].map(i => ({ x: i & 1 ? .8 : -.8, y: i < 2 ? .345 : .36, z: i < 2 ? -1.228 : 1.228, spin: 0, steer: 0, camber: 0, load: 3600, slipRatio: 0, slipAngle: 0, contact: true, surface: 0, compression: 0, temp: 80 }))
});
export function quatFrom(yaw, nx, ny, nz, o) {                  // tilt(up -> normal) * yaw
  const cy = Math.cos(yaw / 2), sy = Math.sin(yaw / 2); let ax = nz, az = -nx, w = 1 + ny; const l = Math.hypot(ax, az, w) || 1; ax /= l; az /= l; w /= l;
  o.qx = ax * cy - az * sy; o.qy = w * sy; o.qz = az * cy + ax * sy; o.qw = w * cy; return o;
}
export class LightRival {
  constructor(line, world, o) {
    Object.assign(this, { line, world, name: o.name, colour: o.colour, skill: o.skill, id: o.id, light: true });
    this.state = mkState(); this.v = line.speeds((.62 + .38 * o.skill) ** 2 * (o.grip || 1), 60 + 24 * o.skill);
    this.p = {}; this.g = { y: 0, nx: 0, ny: 1, nz: 0, surface: 0 }; this.wob = o.id * 2.4; this.react = .12 + (1 - o.skill) * .7 + (o.id * 37 % 10) * .02;
    this.spin = 0; this.bump = 0; this.jam = 0; this.pw = 0; this.p0 = 0; this.held = false; this.side = 0; this.frame = o.id;
  }
  place(s, lat) { this.s = s; this.lat = lat; this.vlat = 0; this.speed = 0; this.prog = s; this._pose(0, true); }
  update(dt, race, go) {
    const { line } = this, st = this.state; let a = 0;
    const L = line.at(this.s, this.lat, this.p), i = L.i, f = L.f;
    let vt = line.sample(this.v, i, f) * race.pace(this), want = line.sample(line.off, i, f) * .9 + Math.sin(this.s * .011 + this.wob) * .35;
    // launch: hold the grid lane first, then drift to the line
    want = lerp(this.lat, want, clamp((this.prog - this.grid0) / 90, 0, 1));
    if ((this.pw += dt) > 1.2) { this.held = go > 3 && !this.done && this.prog - this.p0 < 2.5; this.p0 = this.prog; this.pw = 0; }
    this.jam = this.held ? Math.min(this.jam + dt, 6) : Math.max(0, this.jam - dt * .5);
    const lim = this.jam > 1.5 ? L.half + 2.4 : Math.max(.3, L.half - 1.35); let boxed = 1e9;   // blocked for good: use the verge
    for (const c of race.cars) {                                 // overtake or follow whoever is ahead
      if (c === this || c.done && !line.closed) continue;
      let ds = c.prog - this.prog; if (ds < -5.2 || ds > 9 + this.speed * 1.1) continue;
      const cl = c.lat, gap = ds - 4.8, dv = this.speed - c.speed, near = Math.abs(cl - this.lat);
      if (ds > 0 && near < 2.35 && (dv > -1.5 || gap < 4)) {
        const l = cl - 2.75, r = cl + 2.75, okL = l > -lim, okR = r < lim;
        if (!this.side) this.side = okL && okR ? (Math.abs(l - want) < Math.abs(r - want) ? -1 : 1) : okL ? -1 : okR ? 1 : 0;
        if (this.side < 0 && !okL || this.side > 0 && !okR) this.side = 0;
        if (this.side) want = this.side < 0 ? l : r;
        if (gap < Math.max(1.2, dv * dv / 14 + this.speed * .10) || !this.side) boxed = Math.min(boxed, Math.max(this.jam > 1.5 ? 2.5 : 0, c.speed + (gap - 2.5) * .9));
      } else if (Math.abs(ds) < 5.4 && near < 2.9) {              // side by side: leave a car's width
        const s = this.lat >= cl ? 1 : -1; if ((want - cl) * s < 2.45) want = cl + s * 2.45;
      }
    }
    if (boxed > 1e8 && this.side && Math.random() < dt * .8) this.side = 0;
    want = clamp(want, -lim, lim); vt = Math.min(vt, Math.max(0, boxed));
    if (go < this.react) vt = 0;
    if (this.done) {
      if (line.closed) vt = Math.min(vt, 26);
      else { this.park ??= { s: line.length - 6 - (race.parked = (race.parked || 0) + 1) * 6.5, lat: (race.parked & 1 ? 1 : -1) * lim * .8 }; want = this.park.lat; vt = Math.sqrt(15 * Math.max(0, this.park.s - this.prog)); }
    }
    a = clamp((vt - this.speed) * 3, -11.5, accel(this.speed) * lerp(.86, 1, this.skill)); if (vt === 0 && this.speed < .05) a = 0;
    this.speed = Math.max(0, this.speed + a * dt); if (this.bump > 0) { this.bump -= dt; this.speed *= 1 - dt * .5; }
    const vl = clamp((want - this.lat) * 1.6, -1, 1) * Math.min(3.4, this.speed * .16 + (this.jam > 1.5 ? .8 : 0)); this.vlat += clamp(vl - this.vlat, -7 * dt, 7 * dt);
    this.lat = clamp(this.lat + this.vlat * dt, -Math.max(lim, L.half + 1), Math.max(lim, L.half + 1));
    // the inside of a bend is shorter than the centreline
    const k = line.sample(line.kc, i, f), adv = this.speed * dt / clamp(1 - k * this.lat, .6, 1.4);
    this.s = line.wrap(this.s + adv); this.prog += adv;
    if (!line.closed && this.prog >= line.length) { this.prog = line.length; }
    st.gLong = a / G; st.gLat = this.speed * this.speed * k / G; st.throttle = a > 0 ? clamp(a / Math.max(1, accel(this.speed)), 0, 1) : this.speed > 1 && a > -1 ? .3 : 0; st.brake = a < -2 ? clamp(-a / 11, 0, 1) : 0;
    this._pose(dt, false, k);
  }
  _pose(dt, snap, k = 0) {
    const st = this.state, p = this.line.at(this.s, this.lat, this.p), px = st.x, pz = st.z;
    const slip = this.speed > 2 ? Math.atan2(this.vlat, this.speed) : 0, yaw = p.yaw - slip;
    if (snap || (this.frame++ & 1)) { this.world.ground(p.x, p.z, this.g); this.gy = this.g.y; }
    st.x = p.x; st.z = p.z; st.y = snap ? this.g.y : lerp(st.y, this.gy + (st.speed * dt) * 0, 1 - Math.exp(-dt * 18));
    st.yawRate = snap || dt <= 0 ? 0 : wrapPi(yaw - st.yaw) / dt; st.yaw = yaw; quatFrom(yaw, this.g.nx, this.g.ny, this.g.nz, st);
    st.vx = snap || dt <= 0 ? 0 : (p.x - px) / dt; st.vz = snap || dt <= 0 ? 0 : (p.z - pz) / dt; st.speed = this.speed; st.kmh = this.speed * 3.6;
    this.spin -= this.speed * dt / WR; st.steerAngle = Math.atan(2.457 * k);
    for (let i = 0; i < 4; i++) { const w = st.wheels[i]; w.spin = this.spin; w.steer = i < 2 ? -st.steerAngle : 0; }
    let g = st.gear < 1 ? 1 : st.gear; const rev = q => this.speed / WR * RATIO[q] * 60 / TAU;
    if (rev(g) > 8700 && g < 7) g++; else if (g > 1 && rev(g - 1) < 7400 && st.throttle < .9) g--; else if (g > 1 && rev(g) < 4200) g--;
    st.gear = g; st.rpm = clamp(Math.max(rev(g), st.throttle * 3000 * (this.speed < 8 ? 1 : 0)), 950, 9000);
  }
}
/* ------------------------------------------------------------------ rival on the real physics */
class PhysicsRival {                                             // physics.js: CarPhysics (lite) driven by its AIDriver
  constructor(line, world, o, ph, route) {
    Object.assign(this, { line, world, name: o.name, colour: o.colour, skill: o.skill, id: o.id, light: false, o: {}, hint: -1, stuck: 0, done: false });
    this.car = new ph.CarPhysics(world, ph.GT3RS, { lite: true }); this.car.wetness = o.wet || 0; this.state = this.car.state;
    this.driver = new ph.AIDriver(route, { skill: .30 + .62 * o.skill, offset: ((o.id % 3) - 1) * .5, seed: o.id + 1 }); this.idle = { throttle: 0, brake: 1, steer: 0, handbrake: 1, auto: true, reverse: false };
  }
  place(s, lat) {
    const p = this.line.at(s, lat, {}); this.car.reset(p.x, p.z, p.yaw, 0); this.driver.i = p.i; this.driver.lap = 0; this.driver.done = false; this.driver.side = lat - this.line.off[p.i]; this.s = s; this.lat = lat; this.prog = s; this.speed = 0; this.hint = p.i; this.stuck = 0;
  }
  update(dt, race, go) {
    const st = this.state; this.driver.pace = race.pace(this); const inp = go < .15 + (1 - this.skill) * .5 ? this.idle : this.driver.drive(this.car, dt, race.states);
    if (this.done && this.line.closed) { inp.throttle = Math.min(inp.throttle, st.speed > 26 ? 0 : .3); if (st.speed > 30) inp.brake = Math.max(inp.brake, .3); }
    this.car.step(dt, inp); const o = this.line.project(st.x, st.z, this.hint, 30, 60, this.o); this.hint = o.i;
    let d = o.s - this.line.wrap(this.prog); if (this.line.closed) d -= Math.round(d / this.line.length) * this.line.length; this.prog += d; this.s = o.s; this.lat = o.lat; this.speed = st.speed;
    this.stuck = !this.done && go > 3 && (st.speed < 1.5 || st.flipped || o.dist > 30) ? this.stuck + dt : 0;
    if (this.stuck > 5 && !race.near(st.x, st.z, 50)) { const p = this.line.at(o.s, 0, {}); this.car.reset(p.x, p.z, p.yaw, 10); this.stuck = 0; }
  }
}

/* ------------------------------------------------------------------ race */
const DIFF = { easy: .55, medium: .78, hard: .96 };
const store = s => { if (s !== undefined) return s; try { return globalThis.localStorage || null; } catch { return null; } };

export class Race {
  /* opts: mode 'race'|'trial', laps, opponents (0..7), difficulty 'easy'|'medium'|'hard'|0..1, wet 0..1, playerName, countdown (s), storage,
     physics: the physics.js module, to run the rivals on CarPhysics + AIDriver (about 10 times the CPU of the light ones) */
  constructor(world, route, opts = {}) {
    this.world = world; this.route = route; this.mode = opts.mode || 'race';
    this.line = opts.line || new RouteLine(route); const L = this.line;
    this.closed = L.closed; this.laps = L.closed ? (this.mode === 'trial' ? (opts.laps || Infinity) : (opts.laps || route.laps || 1)) : 1;
    this.store = store(opts.storage); this.key = 'cgt.best.' + (opts.key || route.id); this.playerName = opts.playerName || 'You';
    this.grip = 1 - .28 * (opts.wet || 0); this.diff = typeof opts.difficulty === 'number' ? clamp(opts.difficulty, 0, 1) : DIFF[opts.difficulty] ?? DIFF.medium;
    this.count0 = opts.countdown ?? 3; this.hold = opts.hold ?? 1.2;
    const n = this.mode === 'trial' ? 0 : clamp(Math.round(opts.opponents ?? 5), 0, 7);
    // grid: closed circuits line up before the line, open routes after the first metres
    this.s0 = L.closed ? 0 : Math.min(17 + n * 8, L.length * .2); this.runoff = L.closed ? 0 : Math.min(280, L.length * .06); this.finishS = L.length - this.runoff;
    this.gates = this._gates();
    this.opponents = [];
    for (let i = 0; i < n; i++) {
      const o = { id: i, name: NAMES[i % NAMES.length], colour: RIVAL_COLOURS[i % 7], skill: clamp(this.diff + ((n - 1) / 2 - i) * .035, .3, 1), grip: this.grip, wet: opts.wet || 0 };
      let r; try { r = opts.physics && opts.physics.AIDriver ? new PhysicsRival(L, world, o, opts.physics, route) : new LightRival(L, world, o); } catch (e) { console.warn('physics rival failed, using the light one', e); r = new LightRival(L, world, o); }
      this.opponents.push(r);
    }
    this.player = { isPlayer: true, name: this.playerName, colour: opts.colour || '#F6F4EC', s: 0, prog: 0, lat: 0, speed: 0 };
    this.cars = [this.player, ...this.opponents];
    this.o = {}; this.tr = []; this.best = this._load();
    this.state = {
      mode: this.mode, routeId: route.id, routeName: route.name, phase: 'grid', countdown: Math.ceil(this.count0), locked: true, go: 0, time: 0, lap: 1, laps: this.laps, lapTime: 0, lastLap: null,
      bestLap: this.best ? this.best.t : null, newBest: false, delta: null, position: 1, total: this.cars.length, progress: 0, distance: 0, remaining: this.finishS, wrongWay: false, offTrack: false, missedGate: false,
      split: 0, splits: [null, null, null], bestSplits: this.best ? this.best.sp : null, gate: 0, gates: this.gates.length, lateral: 0, halfWidth: 5, targetSpeed: 0, standings: [], events: [], respawn: null, gapAhead: null, gapBehind: null
    };
    this.reset();
  }
  _gates() {
    const L = this.line, end = this.finishS, sp = end / 3, out = [], step = Math.max(120, Math.min(260, sp / Math.max(1, Math.round(sp / 200))));
    const m = Math.max(3, Math.round(end / step / 3) * 3), p = {};
    for (let i = 1; i <= m; i++) {
      const s = this.closed || i < m ? end * i / m : end; L.at(s, 0, p);
      out.push({ x: p.x, z: p.z, dx: p.dx, dz: p.dz, half: p.half, s, split: i % (m / 3) === 0 ? i / (m / 3) : 0, finish: i === m });
    }
    return out;
  }
  gridPose(k) {                                                  // k = 0 pole
    const s = this.s0 - 7 - k * 8, lat = Math.min(this.line.half[0] * .45, 2.6) * (k & 1 ? 1 : -1); return { s, lat, ...this.line.at(this.closed ? s : Math.max(1, s), lat, {}) };
  }
  reset() {
    const n = this.opponents.length, st = this.state; this.parked = 0;
    this.opponents.forEach((o, i) => { const g = this.gridPose(i); o.done = false; o.finish = null; o.park = null; o.grid0 = g.s; o.place(this.line.wrap(g.s), g.lat); o.prog = this.closed ? g.s : Math.max(1, g.s); });
    const g = this.gridPose(n); this.start = { x: g.x, z: g.z, yaw: g.yaw };
    Object.assign(this.player, { s: this.line.wrap(g.s), prog: this.closed ? g.s : Math.max(1, g.s), lat: g.lat, speed: 0, done: false, finish: null, hint: g.i });
    this.t = -this.count0 - this.hold; this.gi = 0; this.lap0 = 0; this.tr = []; this.gh = []; this.wrongT = this.offT = this.missT = 0; this.goodS = this.player.prog; this.idx = 0; this.gt = 0;
    Object.assign(st, { phase: 'grid', countdown: Math.ceil(this.count0), locked: true, go: 0, time: 0, lap: 1, lapTime: 0, lastLap: null, delta: null, position: n + 1, wrongWay: false, offTrack: false, missedGate: false, splits: [null, null, null], split: 0, gate: 0, respawn: null, newBest: false });
    st.events.length = 0; this._rank(); return this.start;
  }
  pace(o) {                                                      // gentle catch-up so the field stays in touch
    if (this.mode !== 'race') return 1; const d = o.prog - this.player.prog; return clamp(1 - d / 2600, .93, 1.05);
  }
  near(x, z, r) { const p = this.pp; return p && Math.hypot(p.x - x, p.z - z) < r; }
  respawn() {                                                    // where to put the car after a reset
    const cap = this.gates[this.gi] ? this._gateProg() - 6 : 1e18, s = Math.min(this.goodS, cap), p = this.line.at(this.closed ? s : clamp(s, 1, this.line.length - 2), 0, {});
    this.player.prog = this.closed ? s : clamp(s, 1, this.line.length - 2); this.player.s = this.line.wrap(s); this.player.hint = p.i; this.offT = this.missT = this.wrongT = 0; this.state.missedGate = this.state.offTrack = this.state.wrongWay = false;
    return { x: p.x, z: p.z, yaw: p.yaw };
  }
  _gateProg() { return (this.state.lap - 1) * this.line.length * (this.closed ? 1 : 0) + this.gates[this.gi].s; }
  update(dt, ps) {
    const st = this.state, L = this.line, P = this.player; st.events.length = 0; st.respawn = null; dt = Math.min(dt, .1); this.pp = ps; const S = this.states ||= [ps, ...this.opponents.map(o => o.state)]; S[0] = ps;
    if (st.phase !== 'finished' || this.opponents.length) this.t += dt;
    // phases
    if (st.phase === 'grid' && this.t >= -this.count0) { st.phase = 'countdown'; st.countdown = Math.ceil(this.count0) + 1; }
    if (st.phase === 'countdown') {
      const c = Math.max(0, Math.ceil(-this.t)); if (c !== st.countdown) { st.countdown = c; if (c > 0) st.events.push({ type: 'count', n: c }); }
      if (this.t >= 0) { st.phase = 'racing'; st.countdown = 0; st.locked = false; st.events.push({ type: 'go' }); }
    }
    st.go = this.t;
    // player on the route
    const o = L.project(ps.x, ps.z, P.hint ?? -1, 60, 90, this.o); P.speed = ps.speed || Math.hypot(ps.vx || 0, ps.vz || 0);
    let ds = o.s - L.wrap(P.prog); if (this.closed) ds -= Math.round(ds / L.length) * L.length;
    P.prog += ds; P.s = o.s; P.lat = o.lat; P.hint = o.i; st.lateral = o.lat; st.halfWidth = o.half;
    if (st.phase === 'racing') {
      st.time = this.t; st.lapTime = this.t - this.lap0; const over = Math.max(0, o.dist - o.half);
      const along = ((ps.vx || 0) * o.dx + (ps.vz || 0) * o.dz);
      this.wrongT = along < -4 ? this.wrongT + dt : Math.max(0, this.wrongT - dt * 3); st.wrongWay = this.wrongT > .9;
      this.offT = over > 1.2 ? this.offT + dt : 0; st.offTrack = this.offT > .25;
      if (over < 1 && !st.missedGate) this.goodS = Math.max(this.goodS, Math.min(P.prog, this._gateProg() - 2));
      this._passGates(o, over); this._trace(ps, o);
      if (over > 60 && (this.farT = (this.farT || 0) + dt) > 3 || st.missedGate && (this.missT += dt) > 3.5) { this.farT = 0; st.events.push({ type: 'respawn' }); st.respawn = this.respawn(); } else if (over <= 60) this.farT = 0;
    } else st.wrongWay = false;
    for (const r of this.opponents) {
      r.update(dt, this, this.t);
      if (!r.done && this.t > 0 && r.prog >= this._total()) { r.done = true; r.finish = this.t; }
    }
    this._contacts(ps, dt); this._rank(); this._ghost(dt);
    const i = P.hint; this.v1 ||= L.speeds(this.grip); st.targetSpeed = this.v1[i];
    return st;
  }
  _total() { return this.closed ? this.laps * L_(this) : this.finishS; }
  _passGates(o, over) {
    const st = this.state, P = this.player; let guard = 0;
    while (st.phase === 'racing' && guard++ < 4) {
      const g = this.gates[this.gi], gp = this._gateProg(); if (P.prog < gp) break;
      const ok = Math.abs(o.lat) <= g.half + 9 && o.dist < g.half + 9;
      if (!ok) { if (!st.missedGate) { st.missedGate = true; this.missT = 0; st.events.push({ type: 'missed' }); } if (P.prog > gp + 25 || over > 0) break; }
      st.missedGate = false; this.gi++; st.gate = this.gi; st.events.push({ type: 'gate', i: this.gi });
      if (g.split) {
        const t = st.lapTime; st.splits[g.split - 1] = t; st.split = g.split % 3; const b = st.bestSplits && st.bestSplits[g.split - 1];
        st.events.push({ type: 'split', n: g.split, time: t, delta: b != null ? t - b : null });
      }
      if (g.finish) this._lapDone();
    }
  }
  _lapDone() {
    const st = this.state, t = st.lapTime, was = st.bestLap; st.lastLap = t; st.newBest = was == null || t < was;
    if (st.newBest) { st.bestLap = t; this.best = { t, sp: st.splits.slice(), tr: this.tr, gh: this.gh, step: 20 }; st.bestSplits = this.best.sp; this._save(); }
    const last = st.lap >= this.laps; st.events.push({ type: 'lap', n: st.lap, time: t, best: st.newBest, prev: was, final: last });
    this.gi = 0; st.gate = 0; this.lap0 = this.t; this.tr = []; this.gh = []; this.gt = 0;
    if (last) { st.phase = 'finished'; this.player.done = true; this.player.finish = this.t; this._rank(); st.finalPosition = st.position; st.events.push({ type: 'finish', position: st.position, time: this.t }); }
    else { st.lap++; if (st.lap === this.laps) st.events.push({ type: 'finalLap' }); st.splits = [null, null, null]; }
  }
  _trace(ps, o) {                                                 // time at every 20 m, for the live delta
    const st = this.state, d = this.player.prog - (st.lap - 1) * this.line.length * (this.closed ? 1 : 0); st.distance = Math.max(0, d); st.remaining = Math.max(0, this.finishS - d); st.progress = clamp(d / this.finishS, 0, 1);
    while (this.tr.length * 20 <= d && this.tr.length < 5000) this.tr.push(Math.round(st.lapTime * 1000));
    const b = this.best && this.best.tr; st.delta = null;
    if (b && b.length > 2 && d > 25) { const q = d / 20, i = Math.floor(q); if (i + 1 < b.length) st.delta = st.lapTime - lerp(b[i], b[i + 1], q - i) / 1000; }
    if (this.mode === 'trial' && st.lapTime >= this.gt && this.gh.length < 27000) { const yaw = ps.yaw ?? yawQ(ps); this.gh.push(Math.round(ps.x * 10), Math.round(ps.z * 10), Math.round(yaw * 500)); this.gt += .125; }
  }
  _ghost(dt) {                                                    // best lap replayed at the current lap time
    const g = this.mode === 'trial' && this.best && this.best.gh, st = this.state; if (!g || g.length < 9 || st.phase !== 'racing') { this.ghost = null; return; }
    const q = st.lapTime / .125, i = Math.floor(q), f = q - i; if ((i + 2) * 3 > g.length) { this.ghost = null; return; }
    const s = this._gs ||= mkState(), a = i * 3, b = a + 3, x = lerp(g[a], g[b], f) / 10, z = lerp(g[a + 1], g[b + 1], f) / 10, y0 = g[a + 2] / 500, yaw = y0 + wrapPi(g[b + 2] / 500 - y0) * f, n = this._gg ||= {};
    this.world.ground(x, z, n); s.vx = (g[b] - g[a]) / 1.25; s.vz = (g[b + 1] - g[a + 1]) / 1.25; s.speed = Math.hypot(s.vx, s.vz); s.kmh = s.speed * 3.6; s.x = x; s.y = n.y; s.z = z; s.yaw = yaw; quatFrom(yaw, n.nx, n.ny, n.nz, s);
    for (const w of s.wheels) w.spin -= s.speed * dt / WR; this.ghost = s;
  }
  _rank() {
    const st = this.state, P = this.player, tot = this._total(), arr = this.cars.slice().sort((a, b) => (a.finish != null || b.finish != null) ? (a.finish ?? 1e9) - (b.finish ?? 1e9) : b.prog - a.prog);
    const k = arr.indexOf(P); st.position = k + 1; const gap = (a, b) => (a.prog - b.prog) / Math.max(12, b.speed);
    st.gapAhead = k > 0 && !P.done ? gap(arr[k - 1], P) : null; st.gapBehind = k < arr.length - 1 && !P.done ? gap(P, arr[k + 1]) : null;
    st.standings = arr.map((c, i) => ({ position: i + 1, name: c.name, colour: c.colour, isPlayer: !!c.isPlayer, finished: c.finish != null, time: c.finish ?? (P.done ? this.t + (tot - c.prog) / Math.max(18, c.prog / Math.max(this.t, 1)) : null), gap: c.isPlayer ? 0 : (c.prog - P.prog) / Math.max(12, P.speed) }));
  }
  _contacts(ps) {                                                 // light rivals give way here; the player's car reacts in collide()
    const out = this.contacts ||= []; out.length = 0; const c = this._c ||= {}, yaw = ps.yaw ?? yawQ(ps);
    for (const r of this.opponents) {
      const s = r.state; if (!carsOverlap(ps.x, ps.z, yaw, s.x, s.z, s.yaw ?? yawQ(s), c)) continue;
      const rel = ((ps.vx || 0) - s.vx) * c.nx + ((ps.vz || 0) - s.vz) * c.nz; out.push({ nx: c.nx, nz: c.nz, depth: c.depth, rel, rival: r });
      if (r.light) {
        const e = this.line.at(r.s, r.lat, this._e ||= {}), al = c.nx * e.dx + c.nz * e.dz, side = -c.nx * e.dz + c.nz * e.dx;
        if (rel > 0) { r.speed = Math.max(0, r.speed + al * rel * .55); r.vlat += side * rel * .55; r.bump = .6; }
        r.lat += side * c.depth * .5; r.s = this.line.wrap(r.s + al * c.depth * .5); r.prog += al * c.depth * .5;
      }
    }
    return out;
  }
  // player against rivals. Call once per frame after car.step() and race.update(); car is the player's CarPhysics. Returns the impulse in N s
  collide(car) {
    let J = 0; const b = this._b ||= { mass: 1450, halfL: HL, halfW: HW };
    for (const r of this.opponents) {
      if (Math.abs(r.state.x - car.state.x) + Math.abs(r.state.z - car.state.z) > 9) continue; if (!r.light) { J = Math.max(J, car.collideCars(r.car)); continue; }
      const s = r.state; b.x = s.x; b.y = s.y; b.z = s.z; b.yaw = s.yaw; b.vx = s.vx; b.vz = s.vz; J = Math.max(J, car.collideCars(b));
    } return J;
  }
  _load() { try { const j = JSON.parse(this.store.getItem(this.key)); return j && j.t > 0 && Math.abs((j.len || 0) - this.line.length) < 2 ? j : null; } catch { return null; } }
  _save() { try { this.store.setItem(this.key, JSON.stringify({ ...this.best, len: this.line.length, gh: this.best.gh.length ? this.best.gh : undefined })); } catch { /* private mode or full */ } }
  static bestLap(id) { try { return JSON.parse(localStorage.getItem('cgt.best.' + id)).t || null; } catch { return null; } }
}
const L_ = r => r.line.length;
export const yawQ = q => Math.atan2(2 * (q.qw * q.qy + q.qx * q.qz), 1 - 2 * (q.qy * q.qy + q.qx * q.qx));
