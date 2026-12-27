import test from 'node:test'; import assert from 'node:assert/strict';
import { Race, RouteLine, LightRival, fmtTime, yawQ, carsOverlap } from '../../site/js/race.js'; import { makeWorld } from './mockworld.js';
const W = makeWorld({ dense: false }), DT = 1 / 60;
const mem = () => { const m = new Map(); return { getItem: k => m.get(k) ?? null, setItem: (k, v) => m.set(k, v), m }; };
// a "player" that follows the racing line at the given fraction of the profile
class Bot { constructor(race, f = 1) { this.line = race.line; this.v = this.line.speeds(f * f); const s = race.start; this.x = s.x; this.z = s.z; this.o = {}; this.hint = -1; this.speed = 0; this.vx = this.vz = 0; this.yaw = s.yaw; }
  step(dt, locked) { const p = this.line.project(this.x, this.z, this.hint, 40, 80, this.o); this.hint = p.i; const vt = locked ? 0 : this.v[p.i]; this.speed += Math.max(-11 * dt, Math.min(8 * dt, vt - this.speed)); const a = this.line.at(p.s + 6 + this.speed * .25, this.line.off[p.i], {}), dx = a.x - this.x, dz = a.z - this.z, l = Math.hypot(dx, dz) || 1; this.vx = dx / l * this.speed; this.vz = dz / l * this.speed; this.x += this.vx * dt; this.z += this.vz * dt; this.yaw = Math.atan2(-dx, -dz); } }
const run = (race, bot, max, cb) => { const ev = []; let t = 0; while (t < max) { bot.step(DT, race.state.locked); const s = race.update(DT, bot); s.events.forEach(e => ev.push({ ...e, at: t })); if (cb && cb(s, t) === false) break; if (s.phase === 'finished') break; t += DT; } return ev; };

test('time format', () => { assert.equal(fmtTime(61.2345), '1:01.235'); assert.equal(fmtTime(59.9996), '1:00.000'); assert.equal(fmtTime(5, 1), '0:05.0'); assert.ok(fmtTime(null)); });
test('racing line stays on the road and speeds are sane', () => {
  for (const r of W.routes) { const L = new RouteLine(r), v = L.speeds(1); assert.ok(Math.abs(L.length - r.length) < 8, r.id + L.length); for (let i = 0; i < L.n; i++) { assert.ok(Math.abs(L.off[i]) <= L.half[i] - 1.7); assert.ok(v[i] > 5 && v[i] <= 82); } console.log(r.id, Math.round(L.length), 'm  vmin', Math.min(...v).toFixed(1), 'vmax', Math.max(...v).toFixed(1)); }
});
test('projection round trip, lateral sign: + is right', () => { const L = new RouteLine(W.routes[1]); for (let s = 3; s < L.length; s += 97) { const p = L.at(s, 2.5, {}), o = L.project(p.x, p.z, -1, 0, 0, {}); assert.ok(Math.abs(o.lat - 2.5) < .25 && Math.abs(o.s - s) < 3, `${s} ${o.s} ${o.lat}`); } });
test('closed race: countdown, laps, splits, best, ranks, finish', () => {
  const st = mem(), race = new Race(W, W.routes[1], { laps: 2, opponents: 5, storage: st }), bot = new Bot(race, .8); assert.equal(race.opponents.length, 5); assert.equal(race.state.position, 6);
  const t0 = performance.now(), ev = run(race, bot, 400), ms = performance.now() - t0, n = k => ev.filter(e => e.type === k);
  assert.deepEqual(n('count').map(e => e.n), [3, 2, 1]); assert.equal(n('go').length, 1); assert.equal(n('lap').length, 2); assert.equal(n('split').length, 6); assert.equal(n('finish').length, 1); assert.equal(n('finalLap').length, 1); assert.equal(n('missed').length, 0);
  const l = n('lap').map(e => e.time); assert.ok(l[0] > 40 && l[0] < 160 && l[1] < l[0], 'laps ' + l); assert.equal(race.state.bestLap, Math.min(...l)); assert.ok(st.getItem('cgt.best.sector17'));
  assert.ok(n('split').slice(3).every(e => e.delta != null)); const s = race.state.standings; assert.equal(s.length, 6); assert.ok(s.every(x => x.time > 0)); for (let i = 1; i < 6; i++) assert.ok(s[i].time >= s[i - 1].time);
  console.log('laps', l.map(x => fmtTime(x)), 'pos', race.state.finalPosition, 'sim ms/frame', (ms / (race.t * 60)).toFixed(4), s.map(x => x.name + ' ' + fmtTime(x.time)).join(' | '));
});
test('rivals: pace by difficulty, no lasting overlap, stay on the road', () => {
  const res = {}; for (const d of ['easy', 'hard']) {
    const race = new Race(W, W.routes[2], { laps: 1, opponents: 7, difficulty: d, storage: mem() }), still = { ...race.start, vx: 0, vz: 0, speed: 0 }; let olap = 0, frames = 0, out = 0; const c = {};
    still.x += 40; race.pace = () => 1;
    for (let t = 0; t < 300 && race.opponents.some(o => !o.done); t += DT) { race.update(DT, still); if (race.t > 2) { frames++; for (let i = 0; i < 7; i++) { const a = race.opponents[i]; if (Math.abs(a.lat) > a.p.half + .2) out++; for (let j = i + 1; j < 7; j++) { const b = race.opponents[j]; if (carsOverlap(a.state.x, a.state.z, a.state.yaw, b.state.x, b.state.z, b.state.yaw, c) && c.depth > .15) olap++; } } } }
    res[d] = Math.min(...race.opponents.map(o => o.finish || 1e9)); assert.ok(race.opponents.every(o => o.done), 'all finish'); assert.ok(olap / (frames * 21) < .004, 'overlap share ' + olap / (frames * 21)); assert.equal(out, 0); console.log(d, 'winner', fmtTime(res[d]), 'overlap', (olap / frames / 21 * 100).toFixed(3) + '%');
  } assert.ok(res.hard < res.easy * .93);
});
test('rival state is usable by the 3D view', () => { const race = new Race(W, W.routes[1], { opponents: 2, storage: mem() }), bot = new Bot(race, .5); run(race, bot, 20); for (const o of race.opponents) { const s = o.state, d = o.line.at(o.s, 0, {}); assert.ok(Math.abs(Math.hypot(s.qx, s.qy, s.qz, s.qw) - 1) < 1e-6); assert.ok(Math.cos(yawQ(s) - d.yaw) > .95); assert.ok(Math.abs(Math.hypot(s.vx, s.vz) - s.speed) < 2.5, s.vx + ' ' + s.speed); assert.ok(s.rpm >= 900 && s.rpm <= 9000 && s.gear >= 1); assert.ok(s.wheels[0].spin < 0); } });
test('overtakes a slow player without hitting it', () => {
  const race = new Race(W, W.routes[2], { laps: 1, opponents: 3, storage: mem() }), bot = new Bot(race, .25); race.opponents.forEach((o, i) => { o.place(o.line.wrap(-60 - i * 12), 0); o.prog = -60 - i * 12; }); let hit = 0, n = 0;
  run(race, bot, 60, () => { n++; if (race.contacts.some(c => c.rel > 2)) hit++; }); assert.ok(race.opponents.every(o => o.prog > race.player.prog), 'all passed'); assert.ok(hit < 4, 'hits ' + hit);
});
test('wrong way, off track, missed gate and respawn', () => {
  const race = new Race(W, W.routes[2], { laps: 1, opponents: 0, storage: mem() }), bot = new Bot(race, .8); run(race, bot, 14); const p0 = race.player.prog; assert.ok(p0 > 100);
  const L = race.line, p = L.at(race.player.s, 0, {}); let car = { x: p.x, z: p.z, yaw: p.yaw + Math.PI, speed: 15, vx: -p.dx * 15, vz: -p.dz * 15 }, s;
  for (let t = 0; t < 1.5; t += DT) { car.x += car.vx * DT; car.z += car.vz * DT; s = race.update(DT, car); } assert.ok(s.wrongWay); assert.ok(race.player.prog < p0);
  const q = L.at(race.player.s, 20, {}); car = { x: q.x, z: q.z, yaw: q.yaw, speed: 0, vx: 0, vz: 0 }; for (let t = 0; t < 1; t += DT) s = race.update(DT, car); assert.ok(s.offTrack && !s.wrongWay);
  // drive past the next gate 25 m off the road: no credit, then put back before it
  const g = race.gates[race.gi], gi = race.gi; let ev = [], back = null; for (let t = 0; t < 6 && !back; t += DT) { const w = L.at(Math.min(g.s - 30 + t * 30, g.s + 45), 30, {}); car = { x: w.x, z: w.z, yaw: w.yaw, vx: w.dx * 30, vz: w.dz * 30, speed: 30 }; s = race.update(DT, car); ev.push(...s.events.map(e => e.type)); back = s.respawn; }
  assert.ok(ev.includes('missed') && back, ev.join()); assert.equal(race.gi, gi); const o = L.project(back.x, back.z, -1, 0, 0, {}); assert.ok(o.s < g.s && o.dist < .5);
});
test('open route finishes once; time trial records and replays a ghost', () => {
  const race = new Race(W, W.routes[0], { opponents: 3, storage: mem() }), ev = run(race, new Bot(race, .9), 200); assert.equal(ev.filter(e => e.type === 'finish').length, 1); assert.equal(race.state.laps, 1);
  const st = mem(); let tt = new Race(W, W.routes[1], { mode: 'trial', storage: st }); run(tt, new Bot(tt, .8), 150, s => s.lap < 2); assert.ok(tt.best.gh.length > 300); const size = st.getItem('cgt.best.sector17').length; assert.ok(size < 60000, 'size ' + size);
  tt = new Race(W, W.routes[1], { mode: 'trial', storage: st }); const bot = new Bot(tt, .7); let far = 0; run(tt, bot, 30, s => { if (tt.ghost) far = Math.hypot(tt.ghost.x - bot.x, tt.ghost.z - bot.z); }); assert.ok(tt.ghost && far > 10 && far < 600, 'ghost gap ' + far); assert.ok(tt.state.delta > .5, 'delta ' + tt.state.delta); console.log('ghost bytes', size, 'gap', far.toFixed(0), 'delta', tt.state.delta.toFixed(2));
});
test('gates are exposed for the 3D side', () => { const r = new Race(W, W.routes[2], { opponents: 0, storage: mem() }); assert.ok(r.gates.length >= 6 && r.gates.length % 3 === 0); for (const g of r.gates) assert.ok(isFinite(g.x + g.z + g.dx + g.dz + g.half) && Math.abs(Math.hypot(g.dx, g.dz) - 1) < 1e-3); });
test('rivals on the real physics finish a lap; collide() pushes the player', async () => {
  const ph = await import('../../site/js/physics.js'), race = new Race(W, W.routes[1], { laps: 1, opponents: 3, difficulty: 'medium', storage: mem(), physics: ph }); assert.ok(race.opponents.every(o => !o.light)); const still = { ...race.start, vx: 0, vz: 0, speed: 0 }; still.x += 60; let ms = 0, n = 0;
  for (let t = 0; t < 170 && race.opponents.some(o => !o.done); t += DT) { const a = performance.now(); race.update(DT, still); ms += performance.now() - a; n++; } assert.ok(race.opponents.every(o => o.done), race.opponents.map(o => o.prog.toFixed(0)).join()); console.log('physics rivals', race.opponents.map(o => fmtTime(o.finish)).join(), 'ms per frame for 3:', (ms / n).toFixed(3));
  const r2 = new Race(W, W.routes[1], { opponents: 1, storage: mem() }), car = new ph.CarPhysics(W, ph.GT3RS), s = r2.opponents[0].state; car.reset(s.x + Math.sin(s.yaw) * 6, s.z + Math.cos(s.yaw) * 6, s.yaw, 15); let J = 0; for (let k = 0; k < 60; k++) { car.step(DT, { throttle: 0, brake: 0, steer: 0, auto: true }); r2.update(DT, car.state); J = Math.max(J, r2.collide(car)); } assert.ok(J > 1000, 'J ' + J); assert.ok(car.state.speed < 14);
});
