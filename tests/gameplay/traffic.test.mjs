import test from 'node:test'; import assert from 'node:assert/strict'; import { Traffic } from '../../site/js/traffic.js'; import { makeWorld } from './mockworld.js';
const W = makeWorld(), DT = 1 / 60, wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
const hyp = Math.hypot;
test('40 vehicles for 3 minutes around a moving player: on their road, keep left, no pile-ups, cheap', () => {
  const T = new Traffic(W, 40, { seed: 5 }), P = { x: -1192, z: 1500, vx: 0, vz: -16 }; let ov = 0, pairs = 0, off = 0, left = 0, twoway = 0, act = 0, fr = 0, jump = 0, pop = 0, slow = 0, ms = 0, worst = 0, mv = 0; const last = T.vehicles.map(() => null), kinds = new Set(), rb = [];
  for (let t = 0; t < 180; t += DT) {
    P.z += P.vz * DT; if (P.z < -2300) P.vz = 16; if (P.z > 2300) P.vz = -16; const a = performance.now(); T.update(DT, P); const d = performance.now() - a; if (t > 1) { ms += d; worst = Math.max(worst, d); fr++; }
    if (t < 1) { T.vehicles.forEach((v, i) => last[i] = { x: v.x, z: v.z, on: v.active }); continue; }
    T.vehicles.forEach((v, i) => {
      const l = last[i]; if (v.active) {
        act++; kinds.add(v.kind); assert.ok(isFinite(v.x + v.y + v.z + v.yaw + v.speed)); if (l.on && hyp(v.x - l.x, v.z - l.z) > .8) jump++; if (v.speed > 1) mv++;
        if (!l.on) { const dx = v.x - P.x, dz = v.z - P.z, dd = hyp(dx, dz); if (dd < 235 && dz * Math.sign(P.vz) > 0) pop++; }
      } last[i] = { x: v.x, z: v.z, on: v.active };
    });
    if (Math.round(t / DT) % 30 === 0) for (let i = 0; i < 40; i++) { const v = T.vehicles[i]; if (!v.active || v.hit) continue; const r = W.nearestRoad(v.x, v.z, 20); if (!r || r.dist > r.half + .8) off++; const q = W.roads[v.road];
      if (r && !r.oneway && !q.oneway && r.dist < 3 && v.s > 12 && T.len[v.road] - v.s > 12) { twoway++; const side = (v.x - r.x) * -Math.cos(v.yaw) - (v.z - r.z) * -Math.sin(v.yaw); if (side > -.0 ) left++; }
      for (let j = i + 1; j < 40; j++) { const o = T.vehicles[j]; if (!o.active || o.hit) continue; pairs++; if (hyp(v.x - o.x, v.z - o.z) < (v.wid + o.wid) / 2 * .9) ov++; } if (v.speed < .3) slow++; }
  }
  const avg = act / fr; console.log({ msPerFrame: +(ms / fr).toFixed(4), worst: +worst.toFixed(2), avgActive: +avg.toFixed(1), overlaps: ov, off, twoway, left, jump, pop, stopped: slow, moving: +(mv / act).toFixed(2), kinds: [...kinds].join() });
  assert.ok(ms / fr < 1); assert.ok(avg > 34); assert.equal(jump, 0); assert.equal(pop, 0); assert.ok(off / (act / 30) < .02, 'off ' + off); assert.ok(kinds.size === 6); assert.ok(mv / act > .8, 'moving'); assert.ok(ov / (act / 30) < .02, 'ov ' + ov);
});
test('keeps left: lane side and roundabout direction', () => {
  const T = new Traffic(W, 1), v = T.vehicles[0], ri = W.roads.findIndex(r => !r.oneway && r.cls === 'tertiary'), r = W.roads[ri], p = {}; for (const dir of [1, -1]) { T._at(ri, dir, 20, v, p); const c = W.nearestRoad(p.x, p.z, 10), rx = -p.dz, rz = p.dx; assert.ok((p.x - c.x) * rx + (p.z - c.z) * rz < -.5, 'left of travel'); } void r;
  // clockwise from above with +z south means angle atan2(z, x) grows
  const vs = new Traffic(W, 40, { seed: 9 }); const P = { x: 0, z: 0, vx: 0, vz: 0 }; let cw = 0, ccw = 0; for (let t = 0; t < 60; t += DT) { vs.update(DT, P); for (const q of vs.vehicles) if (q.active && hyp(q.x, q.z) < 33 && q.speed > 2) (q.x * q.vz - q.z * q.vx > 0 ? cw++ : ccw++); } console.log('roundabout samples clockwise', cw, 'other', ccw); assert.ok(cw > 200 && ccw < cw * .05);
});
test('brakes for a stopped player and does not drive through', () => {
  const T = new Traffic(W, 40, { seed: 3 }), P = { x: -1192, z: 400, vx: 0, vz: 0, yaw: 0 }; let min = 99, hits = 0, waited = 0; for (let t = 0; t < 90; t += DT) { T.update(DT, P); hits += T.events.filter(e => e.type === 'hit').length; for (const v of T.vehicles) if (v.active) { const d = hyp(v.x - P.x, v.z - P.z); min = Math.min(min, d); if (d < 14 && v.speed < .4) waited++; } } console.log('closest', min.toFixed(2), 'hits', hits, 'waiting frames', waited); assert.equal(hits, 0); assert.ok(waited > 60);
});
test('player collision on the real physics: the vehicle is shoved, the car loses speed, nothing explodes', async () => {
  const { CarPhysics, GT3RS } = await import('../../site/js/physics.js'); const T = new Traffic(W, 30, { seed: 4 }), P = { x: 0, z: -2392, vx: 0, vz: 0 }; T.update(DT, P); const v = T.vehicles.find(q => q.active && q.kind === 'sedan'); v.speed = 0; const car = new CarPhysics(W, GT3RS); car.reset(v.x + Math.sin(v.yaw) * 14, v.z + Math.cos(v.yaw) * 14, v.yaw, 18); let J = 0;
  for (let k = 0; k < 150; k++) { car.step(DT, { throttle: 0, brake: 0, steer: 0, auto: true, abs: true, tc: 1, esc: 1 }); T.update(DT, car.state); J = Math.max(J, T.collide(car)); } console.log('J', J.toFixed(0), 'car', car.state.speed.toFixed(1), 'vehicle moved, hit', v.hit.toFixed(2)); assert.ok(J > 3000 && v.hit > 0 && car.state.speed < 14 && isFinite(v.x + v.yaw) && Math.abs(v.vx) < 40);
});
