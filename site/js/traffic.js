// Free-roam traffic on the road graph: keep left, clockwise roundabouts, following distance, recycled around the player.
// No three.js. vehicles[] is a fixed pool: hidden slots have active=false.
const clamp = (v, a, b) => v < a ? a : v > b ? b : v, TAU = Math.PI * 2;
const wrapPi = a => { a %= TAU; return a > Math.PI ? a - TAU : a < -Math.PI ? a + TAU : a; };
// len, wid, hgt in metres; f = share of the class speed; acc/dec m/s2; w = share of the fleet; lane = extra shift towards the left kerb
export const KINDS = {
  hatchback: { len: 3.8, wid: 1.7, hgt: 1.5, f: 1, acc: 2.2, dec: 4.5, w: 30, lane: 0, max: 24 },
  sedan: { len: 4.5, wid: 1.8, hgt: 1.48, f: 1.05, acc: 2.4, dec: 4.8, w: 18, lane: 0, max: 26 },
  suv: { len: 4.6, wid: 1.88, hgt: 1.75, f: 1.05, acc: 2.2, dec: 4.5, w: 18, lane: 0, max: 26 },
  auto_rickshaw: { len: 2.7, wid: 1.35, hgt: 1.75, f: .72, acc: 1.4, dec: 3.6, w: 12, lane: .5, max: 12.5 },
  bus: { len: 11.5, wid: 2.5, hgt: 3.2, f: .8, acc: 1.1, dec: 3.2, w: 5, lane: .1, max: 16 },
  scooter: { len: 1.85, wid: .7, hgt: 1.55, f: .85, acc: 2.6, dec: 4.2, w: 17, lane: .7, max: 16 }
};
const PAINT = { hatchback: ['#e9e8e2', '#b9bcbd', '#a3231c', '#2f4d73', '#5b5f62', '#d8d2c0'], sedan: ['#efeee9', '#9aa0a3', '#23262a', '#6e1f23', '#39506b'], suv: ['#f2f1ec', '#1f2225', '#767b7e', '#4a3f35', '#7d1d1a'], auto_rickshaw: ['#2f7d3b', '#e3b21c'], bus: ['#c8d3d6', '#2c6a8f', '#b8412c'], scooter: ['#2a2c2f', '#a3231c', '#d9d9d4', '#27527d'] };
const MASS = { hatchback: 950, sedan: 1250, suv: 1700, auto_rickshaw: 420, bus: 9500, scooter: 190 };
const SPEED = { motorway: 22, trunk: 15.5, primary: 15, secondary: 13, tertiary: 10.5, unclassified: 8.5, residential: 7.5, living_street: 5, service: 5, unknown: 5 };
const BUSY = { motorway: 1, trunk: 1, primary: 1, secondary: .8, tertiary: .55, unclassified: .3, residential: .2, living_street: .06, service: .03, unknown: 0 };
const CELL = 128, kindList = Object.keys(KINDS);

export class Traffic {
  /* opts: seed, rOut (recycle distance), rMin/rMax (spawn ring), viewDist (closer than this, only spawn behind the player) */
  constructor(world, count = 30, opts = {}) {
    this.world = world; this.roads = world.roads; this.nodes = world.nodes; this.o = { rOut: 420, rMin: 90, rMax: 340, viewDist: 240, ...opts };
    let s = this.o.seed || 12345; this.rnd = () => (s = (s * 48271) % 2147483647) / 2147483647;
    this.len = new Float32Array(this.roads.length); this.cells = new Map();
    this.roads.forEach((r, i) => {
      const p = r.pts; let L = 0, last = null; if (!(BUSY[r.cls] > 0)) { this.len[i] = 0; return; }
      for (let k = 2; k < p.length; k += 2) {
        const dx = p[k] - p[k - 2], dz = p[k + 1] - p[k - 1], l = Math.hypot(dx, dz), n = Math.max(1, Math.ceil(l / 90));
        for (let t = 0; t < n; t++) { const c = this._cell(p[k - 2] + dx * (t + .5) / n, p[k - 1] + dz * (t + .5) / n); if (c !== last) { let a = this.cells.get(c); if (!a) this.cells.set(c, a = []); if (a[a.length - 1] !== i) a.push(i); last = c; } }
        L += l;
      } this.len[i] = L;
    });
    this.vehicles = []; this.events = []; this.g = { y: 0, nx: 0, ny: 1, nz: 0, surface: 0 }; this.p = { x: 0, z: 0, dx: 0, dz: 0 }; this.frame = 0; this.first = true; this.setCount(count);
  }
  setCount(n) {
    while (this.vehicles.length < n) {
      let q = (this.vehicles.length * 61.8 + 7) % 100, kind = kindList[0]; for (const k of kindList) { q -= KINDS[k].w; if (q <= 0) { kind = k; break; } }   // golden-ratio steps: even mix at any count
      const K = KINDS[kind], c = PAINT[kind];
      this.vehicles.push({ id: this.vehicles.length, kind, len: K.len, wid: K.wid, hgt: K.hgt, colour: c[Math.floor(this.rnd() * c.length)], active: false, x: 0, y: 0, z: 0, yaw: 0, nx: 0, ny: 1, nz: 0, vx: 0, vz: 0, speed: 0, spin: 0, steer: 0, brake: false, indicator: 0, hit: 0, K, f: .88 + this.rnd() * .24, stuck: 0, honk: 0, road: 0, dir: 1, s: 0, next: -1, ndir: 1, turn: 0, ex: 0, ez: 0, ed: 0, lane: 0 });
    } this.vehicles.length = n;
  }
  clear() { for (const v of this.vehicles) v.active = false; this.first = true; }
  _cell(x, z) { return (Math.floor(x / CELL) + 4096) * 8192 + Math.floor(z / CELL) + 4096; }
  // point at s metres along road r in direction dir, moved into the vehicle's lane (left of travel)
  _at(ri, dir, s, v, out) {
    const r = this.roads[ri], p = r.pts, n = p.length, L = this.len[ri]; let d = dir > 0 ? s : L - s, k = 2, l = 0, dx = 0, dz = 0; d = clamp(d, 0, L);
    for (; k < n; k += 2) { dx = p[k] - p[k - 2]; dz = p[k + 1] - p[k - 1]; l = Math.sqrt(dx * dx + dz * dz); if (d <= l || k === n - 2) break; d -= l; }
    const f = l > 1e-6 ? d / l : 0; if (l > 1e-6) { dx /= l; dz /= l; }
    const X = p[k - 2] + (p[k] - p[k - 2]) * f, Z = p[k - 1] + (p[k + 1] - p[k - 1]) * f;
    // near a vertex lean the lane normal towards the neighbouring segment, so the outer lane does not jump at kinks
    const B = Math.min(6, l * .5), e = l - d < B && k < n - 2 ? k : d < B && k > 2 ? k - 4 : -1;
    if (e >= 0) { const ex = p[e + 2] - p[e], ez = p[e + 3] - p[e + 1], q = Math.sqrt(ex * ex + ez * ez) || 1, t = .5 * (1 - (e === k ? l - d : d) / B); dx += (ex / q - dx) * t; dz += (ez / q - dz) * t; const m = Math.sqrt(dx * dx + dz * dz) || 1; dx /= m; dz /= m; }
    if (dir < 0) { dx = -dx; dz = -dz; }
    // lane centre, metres left of the centreline: two-way roads use the left half, one-way roads any of 2 to 3 lanes
    let lat; const h = r.half; if (r.oneway) { const lanes = Math.max(1, Math.round(2 * h / 3.5)), w = 2 * h / lanes; lat = h - w * (Math.min(v.lane, lanes - 1) + .5); } else lat = h > 6 ? h * (v.lane ? .28 : .72) : h * .5;
    lat = Math.min(lat + v.K.lane, h - v.wid / 2 - .15); out.x = X + dz * lat; out.z = Z - dx * lat; out.dx = dx; out.dz = dz; return out;
  }
  _pick(v) {                                                     // choose the next road at the end of the current one
    const r = this.roads[v.road], nid = v.dir > 0 ? r.b : r.a, node = this.nodes[nid]; v.next = -1; v.turn = 0; if (!node) return;
    this._at(v.road, v.dir, this.len[v.road], v, this.p); const dx = this.p.dx, dz = this.p.dz; let tot = 0, best = -1, bd = 1, bt = 0;
    for (const o of node.out) {
      const q = this.roads[o]; if (!q || this.len[o] < 1) continue;
      for (const dir of q.oneway ? (q.a === nid ? [1] : []) : q.a === nid && q.b === nid ? [1] : q.a === nid ? [1] : [-1]) {
        if (o === v.road && node.out.length > 1) continue;
        const p = q.pts, n = p.length, ax = dir > 0 ? p[2] - p[0] : p[n - 4] - p[n - 2], az = dir > 0 ? p[3] - p[1] : p[n - 3] - p[n - 1], l = Math.hypot(ax, az) || 1;
        const t = Math.atan2(dx * az - dz * ax, dx * ax + dz * az);                       // + = right
        let w = (BUSY[q.cls] || 0) * (Math.abs(t) > 2.3 ? .02 : Math.abs(t) < .5 ? 1.4 : .8) + .001; if (v.kind === 'bus' && !(SPEED[q.cls] >= 10)) w *= .02;
        tot += w; if (this.rnd() * tot < w) { best = o; bd = dir; bt = t; } void l;
      }
    } v.next = best; v.ndir = bd; v.turn = bt;
  }
  _spawn(v, P, wide) {
    const { rMin, rMax, viewDist } = this.o, a = this.rnd() * TAU, r = wide ? 25 + this.rnd() * (rMax - 25) : rMin + this.rnd() * (rMax - rMin), x = P.x + Math.cos(a) * r, z = P.z + Math.sin(a) * r, list = this.cells.get(this._cell(x, z)); if (!list) return false;
    const ri = list[Math.floor(this.rnd() * list.length)], R = this.roads[ri]; if (this.len[ri] < 8 || this.rnd() > (BUSY[R.cls] || 0) || (v.kind === 'bus' && !(SPEED[R.cls] >= 10))) return false;
    v.road = ri; v.dir = R.oneway || this.rnd() < .5 ? 1 : -1; v.lane = Math.floor(this.rnd() * 3); if (v.kind === 'bus' || v.kind === 'auto_rickshaw' || v.kind === 'scooter') v.lane = 0;
    v.s = this.rnd() * this.len[ri]; this._at(ri, v.dir, v.s, v, this.p); const p = this.p, dx = p.x - P.x, dz = p.z - P.z, d = Math.hypot(dx, dz); if (d > this.o.rOut - 20 || d < (wide ? 22 : rMin)) return false;
    if (!wide && d < viewDist && dx * P.fx + dz * P.fz > -.25 * d) return false;                             // would pop into view
    for (const o of this.vehicles) if (o.active && o !== v && Math.abs(o.x - p.x) + Math.abs(o.z - p.z) < 16) return false;
    v.x = p.x - p.dx * v.K.len * .4; v.z = p.z - p.dz * v.K.len * .4; v.yaw = Math.atan2(-p.dx, -p.dz); v.speed = this._limit(v, R) * .8; v.ed = 0; v.stuck = 0; v.hit = 0; v.w = 0; v.honk = 3 + this.rnd() * 20; v.spin = 0; v.active = true; this._pick(v);
    this.world.ground(v.x, v.z, this.g); v.y = this.g.y; v.nx = this.g.nx; v.ny = this.g.ny; v.nz = this.g.nz; return true;
  }
  _limit(v, R) { return Math.min(v.K.max, (SPEED[R.cls] || 6) * v.K.f * v.f); }
  /* P: {x, z, vx, vz, yaw?}: the player's physics state works as it is. view: optional {fx, fz} camera direction */
  update(dt, P, view) {
    dt = Math.min(dt, .05); this.events.length = 0; const vs = this.vehicles, n = vs.length, fr = ++this.frame, q = this._P ||= {}; q.x = P.x; q.z = P.z; q.vx = P.vx || 0; q.vz = P.vz || 0; const sp = Math.hypot(q.vx, q.vz);
    if (view) { q.fx = view.fx; q.fz = view.fz; } else if (sp > 1) { q.fx = q.vx / sp; q.fz = q.vz / sp; } else if (P.qw !== undefined) { q.fx = -2 * (P.qx * P.qz + P.qw * P.qy); q.fz = -(1 - 2 * (P.qx * P.qx + P.qy * P.qy)); } else if (q.fx === undefined) { q.fx = 0; q.fz = -1; }
    if (this.first) { this.first = false; for (const v of vs) for (let k = 0; k < 60 && !v.active; k++) this._spawn(v, q, true); }
    let tries = 5; const r2 = this.o.rOut * this.o.rOut;
    for (let i = 0; i < n; i++) {
      const v = vs[i]; if (!v.active) { while (tries > 0 && !v.active) { tries--; this._spawn(v, q, false); } if (!v.active) continue; }
      const px = v.x - q.x, pz = v.z - q.z, d2 = px * px + pz * pz; if (d2 > r2 || (v.stuck > 9 || v.hit > 6) && (d2 > 120 * 120 || px * q.fx + pz * q.fz < -20)) { v.active = false; continue; }
      if (v.hit) { this._crashed(v, dt); this._pose(v, fr, dt); continue; }
      const K = v.K, R = this.roads[v.road], L = this.len[v.road], fx = -Math.sin(v.yaw), fz = -Math.cos(v.yaw), v0 = v.speed; let vt = this._limit(v, R), a;
      // slow for the turn at the end of this road, and for bends (angle between the body and where the guide point is heading)
      const left = L - v.s, tv = v.next < 0 ? 0 : Math.max(3.2, 15 - Math.abs(v.turn) * 8.5), nv = v.next < 0 ? 0 : Math.min(tv, this._limit(v, this.roads[v.next]));
      if (nv < vt) vt = Math.min(vt, Math.sqrt(nv * nv + 2 * K.dec * .55 * Math.max(0, left - 2)));
      if (v.bend > .06) vt = Math.min(vt, Math.max(3.4, 13 - v.bend * 16));
      // whoever is in the lane ahead: other traffic, then the player
      let gap = 1e9, lv = 0; const look = 9 + v0 * 2.6;
      for (let j = 0; j < n; j++) {
        const o = vs[j]; if (j === i || !o.active) continue; const ox = o.x - v.x, oz = o.z - v.z, al = ox * fx + oz * fz; if (al < .5 || al > look) continue;
        const la = Math.abs(-ox * fz + oz * fx), w = (v.wid + o.wid) / 2 + .35 + al * .012; if (la > w) continue;
        const c = -Math.sin(o.yaw) * fx - Math.cos(o.yaw) * fz; if (c < -.35 && la > w * .55) continue;                 // oncoming, passing by
        if (c < .5 && c > -.5 && o.speed > .5 && i < j && al > 5) continue;                                          // crossing: lower id goes first
        const g = al - (v.len + o.len) / 2; if (g < gap) { gap = g; lv = Math.max(0, o.speed * c); }
      }
      { const ox = -px, oz = -pz, al = ox * fx + oz * fz; if (al > 0 && al < look + 6) { const la = Math.abs(-ox * fz + oz * fx); if (la < v.wid / 2 + 1.35 + al * .015) { const g = al - v.len / 2 - 2.3; if (g < gap) { gap = g; lv = Math.max(0, q.vx * fx + q.vz * fz); if (gap < 7 && v0 < 2 && lv < 1) { v.honk -= dt * 6; } } } } }
      // IDM car following
      const dv = v0 - lv, ss = 2.2 + Math.max(0, v0 * 1.15 + v0 * dv / (2 * Math.sqrt(K.acc * K.dec))), r = v0 / Math.max(vt, .3); a = K.acc * (1 - r * r * r * r); if (gap < 1e8) { const h = ss / Math.max(gap, .25); a -= K.acc * h * h; } a = clamp(a, -8.5, K.acc);
      if (vt <= 0.05) a = -K.dec; v.speed = Math.max(0, v0 + a * dt); v.brake = a < -.9 || v.speed < .3; v.stuck = v.speed < .25 ? v.stuck + dt : 0; if (v.stuck > 5 && gap > .8 && gap < 1e8 && lv < .5 && Math.hypot(px, pz) > 12) { v.speed = 1.2; v.stuck = 4; }
      v.indicator = v.next >= 0 && left < 35 && Math.abs(v.turn) > .5 ? Math.sign(v.turn) : 0;
      v.honk -= dt; if (v.honk < 0) { v.honk = 9 + this.rnd() * 30; if (d2 < 70 * 70 && (v.stuck > 1 || gap < 6)) this.events.push({ type: 'horn', kind: v.kind, x: v.x, z: v.z }); }
      this._advance(v, v.speed * dt, dt); this._pose(v, fr, dt);
    }
  }
  _advance(v, d, dt) {                                            // guide point moves along the lane, the body trails behind it
    v.s += d; let guard = 0;
    while (v.s > this.len[v.road] && guard++ < 3) {
      if (v.next < 0) { v.s = this.len[v.road]; break; }
      const p = this._at(v.road, v.dir, this.len[v.road], v, this.p), ox = p.x, oz = p.z; v.s -= this.len[v.road]; v.road = v.next; v.dir = v.ndir; if (!v.K.lane && v.kind !== 'bus' && this.rnd() < .15) v.lane = (v.lane + 1) % 3;
      const e = this._at(v.road, v.dir, 0, v, this.p), k = v.ed > 0 ? v.ed / v.e0 : 0; v.ex = v.ex * k + ox - e.x; v.ez = v.ez * k + oz - e.z; v.e0 = v.ed = Math.max(5, Math.hypot(v.ex, v.ez) * 1.7); this._pick(v);
    }
    const p = this._at(v.road, v.dir, v.s, v, this.p); let gx = p.x, gz = p.z; if (v.ed > 0) { v.ed -= d; const t = clamp(v.ed / v.e0, 0, 1), k = t; gx += v.ex * k; gz += v.ez * k; }
    const B = v.len * .4, dx = gx - v.x, dz = gz - v.z, l = Math.hypot(dx, dz) || 1, ox = v.x, oz = v.z; v.bend = Math.abs(wrapPi(Math.atan2(-p.dx, -p.dz) - v.yaw));
    if (l > B) { v.x = gx - dx / l * B; v.z = gz - dz / l * B; } if (d > 1e-5) { const y = Math.atan2(-dx, -dz), t = wrapPi(y - v.yaw); v.steer = clamp(t * 6, -.5, .5); v.yaw = wrapPi(v.yaw + clamp(t, -2.4 * dt - d * .3, 2.4 * dt + d * .3)); }
    if (dt > 0) { v.vx = (v.x - ox) / dt; v.vz = (v.z - oz) / dt; } v.spin -= d / .3;
  }
  _pose(v, fr, dt) {                                              // ground lookups are spread over four frames
    if (((v.id + fr) & 3) === 0) { this.world.ground(v.x, v.z, this.g); v.gy = this.g.y; v.nx = this.g.nx; v.ny = this.g.ny; v.nz = this.g.nz; } if (v.gy !== undefined) v.y += (v.gy - v.y) * (1 - Math.exp(-dt * 12));
  }
  _crashed(v, dt) { v.hit += dt; const k = Math.exp(-2.2 * dt); v.x += v.vx * dt; v.z += v.vz * dt; v.vx *= k; v.vz *= k; v.yaw = wrapPi(v.yaw + (v.w || 0) * dt); v.w = (v.w || 0) * k; v.speed = Math.hypot(v.vx, v.vz); v.brake = true; v.indicator = 2; }
  // Player against traffic. Call once per frame after car.step() and traffic.update(); car is the player's CarPhysics.
  // Hit vehicles slide, spin and are recycled once out of view. Returns the largest impulse in N s
  collide(car) {
    let J = 0; const st = car.state, b = this._b ||= {};
    for (const v of this.vehicles) {
      if (!v.active || Math.abs(v.x - st.x) + Math.abs(v.z - st.z) > v.len / 2 + 5) continue;
      b.x = v.x; b.y = v.y; b.z = v.z; b.yaw = v.yaw; b.vx = v.vx; b.vz = v.vz; b.halfL = v.len / 2; b.halfW = v.wid / 2; b.mass = MASS[v.kind];
      const j = car.collideCars(b); if (!j) continue; const dx = b.vx - v.vx, dz = b.vz - v.vz, rx = st.x - v.x, rz = st.z - v.z, l = Math.hypot(rx, rz) || 1, arm = Math.min(1, l / 3);
      v.vx = b.vx; v.vz = b.vz; if (j > 500 || v.hit) { v.w = clamp((v.w || 0) + (rz * dx - rx * dz) / l * arm * .55, -4, 4); v.hit = Math.max(v.hit, .001); this.events.push({ type: 'hit', v, x: v.x, z: v.z, impulse: j }); } J = Math.max(J, j);
    } return J;
  }
}
