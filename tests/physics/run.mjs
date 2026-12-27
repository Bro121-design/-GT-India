// node tests/physics/run.mjs   Numerical validation of site/js/physics.js. Exit code 1 if anything fails.
import { CarPhysics, GT3RS, AIDriver, RacingLine } from '../../site/js/physics.js';
import { flat, fromHeight, inp, ON, OFF, rng, finite } from './mock.mjs';
import { circle, radiusErr, slalom } from './driver.mjs';
const D = 180 / Math.PI, rows = []; let bad = 0;
const add = (name, value, target, ok) => { if (!ok) bad++; rows.push([ok ? 'ok  ' : 'FAIL', name, value, target]); };
const near = (name, v, t, tol, unit) => add(name, v.toFixed(2) + ' ' + unit, `${t} ${unit} (${((v / t - 1) * 100).toFixed(1)}%)`, Math.abs(v / t - 1) <= tol);
const range = (name, v, lo, hi, unit, d = 2) => add(name, v.toFixed(d) + ' ' + unit, `${lo} .. ${hi}`, v >= lo && v <= hi);
const run = (car, T, dt, fn, each) => { const n = Math.round(T / dt); for (let i = 0; i < n; i++) { car.step(dt, fn(i * dt)); if (each && each(i * dt) === false) return i * dt; } return T; };

function accel(lite, dt = 1 / 60) {
  const c = new CarPhysics(flat(), GT3RS, { lite }), m = {}; run(c, 1.2, dt, () => inp({ throttle: 1, brake: 1 })); // launch control
  let last = 0, tl = 0; run(c, 60, dt, () => inp({ throttle: 1 }), (t) => { const k = c.state.kmh; for (const g of [100, 160, 200]) if (k >= g && !m[g]) m[g] = tl + dt + (g - last) / (k - last) * dt - dt; last = k; tl = t + dt; });
  m.top = c.state.kmh; run(c, 25, dt, () => inp({ throttle: 1, drs: true })); m.drs = c.state.kmh; return m;
}
function brake(kmh, lite, base = ON, wet = 0) { const c = new CarPhysics(flat(), GT3RS, { lite }); c.wetness = wet; c.reset(0, 0, 0, kmh / 3.6); const z0 = c.state.z; run(c, 15, 1 / 120, () => inp({ brake: 1, reverse: false }, base), () => c.state.kmh > 0.4); return { d: z0 - c.state.z, dev: Math.abs(c.state.x) }; }
function skid(R, base = ON, lite = false) {
  const c = new CarPhysics(flat(), GT3RS, { lite }); let best = 0;
  for (let g = 1.1; g < 2.2; g += 0.04) { const v = Math.sqrt(g * 9.81 * R); if (v > 78) break; c.reset(0, 0, 0, v); let ok = true, s = 0, n = 0; run(c, 6, 1 / 60, () => circle(c, R, v, base), (t) => { if (t > 3) { s += c.state.speed ** 2 / R / 9.81; n++; if (Math.abs(radiusErr(c, R)) > Math.max(2, R * 0.025) || c.state.speed < v * 0.95) ok = false; } }); if (ok) best = Math.max(best, s / n); }
  return best;
}

// ---- published figures
for (const lite of [false, true]) {
  const L = lite ? ' (lite)' : '', a = accel(lite);
  near('0-100 km/h' + L, a[100], 3.2, 0.05, 's'); near('0-160 km/h' + L, a[160], 6.9, 0.05, 's'); near('0-200 km/h' + L, a[200], 10.6, 0.05, 's');
  near('top speed' + L, a.top, 296, 0.02, 'km/h'); if (!lite) range('top speed, DRS open (estimate)', a.drs, 300, 318, 'km/h', 0);
  range('100-0 km/h' + L, brake(100, lite).d, 31, 33, 'm'); if (!lite) range('200-0 km/h', brake(200, lite).d, 95, 122, 'm', 1);
  range('lateral g, 30 m radius' + L, skid(30, ON, lite), 1.4, 1.6, 'g'); range('lateral g, 60 m radius' + L, skid(60, ON, lite), 1.4, 1.6, 'g');
  range('lateral g, 150 m radius, 170+ km/h' + L, skid(150, ON, lite), 1.5, 1.9, 'g');
}
{ const c = new CarPhysics(flat()); for (const [k, t] of [[200, 409], [285, 860]]) { c.reset(0, 0, 0, k / 3.6); c.step(1 / 480, inp({ throttle: 0.3 })); near(`downforce at ${k} km/h`, c.state.downforce / 9.81, t, 0.05, 'kg'); } }
{ const w = brake(100, false, ON, 1); range('100-0 km/h, wetness 1', w.d, 44, 65, 'm', 1); const n = brake(100, false, { ...ON, abs: false }); range('100-0 km/h, ABS off, wheels locked', n.d, 33, 46, 'm', 1); }

// ---- frame rate independence
{ const t = [30, 60, 144].map((f) => accel(false, 1 / f)[200]); range('0-200 spread over 30/60/144 fps', Math.max(...t) - Math.min(...t), 0, 0.15, 's', 3); }

// ---- standing still
for (const [n, f, i] of [['5% uphill, no pedals (hold)', (x, z) => -0.05 * z, {}], ['5% downhill, brake', (x, z) => 0.05 * z, { brake: 0.6 }], ['5% side slope, no pedals', (x) => 0.05 * x, {}], ['5% uphill, handbrake only', (x, z) => -0.05 * z, { handbrake: 1, throttle: 0 }]]) {
  const c = new CarPhysics(fromHeight(f)); c.reset(3, 5, 0.3, 0); run(c, 1.5, 1 / 60, () => inp(i)); const s = c.state, x = s.x, y = s.y, z = s.z; let v = 0, w = 0;
  run(c, 10, 1 / 60, () => inp(i), () => { v = Math.max(v, s.speed); w = Math.max(w, Math.abs(s.yawRate)); }); const m = Math.hypot(s.x - x, s.y - y, s.z - z) * 1000;
  add('stand 10 s: ' + n, m.toFixed(3) + ' mm, max ' + (v * 1000).toFixed(2) + ' mm/s', '< 3 mm, < 3 mm/s', m < 3 && v < 0.003);
}
{ const c = new CarPhysics(flat()); c.reset(0, 0, 0, 20); run(c, 8, 1 / 60, () => inp({ brake: 1, reverse: false })); const z = c.state.z; run(c, 10, 1 / 60, () => inp({ brake: 1, reverse: false })); add('stays put after an ABS stop', (Math.abs(c.state.z - z) * 1000).toFixed(3) + ' mm', '< 2 mm', Math.abs(c.state.z - z) < 0.002); }

// ---- walls and posts
{
  const wall = [{ x1: -60, z1: -100, x2: 60, z2: -100 }]; // straight ahead
  for (const dt of [1 / 60, 1 / 20]) for (const deg of [0, 25, 60]) { const c = new CarPhysics(flat(wall)); let mz = 1e9, im = 0, up = 1; c.reset(-Math.tan(deg / D) * 70, -30, -deg / D, 300 / 3.6); run(c, 3, dt, () => inp({ throttle: 1 }), () => { mz = Math.min(mz, c.state.z); im = Math.max(im, c.state.impact); up = Math.min(up, c.uy1); });
    add(`300 km/h into a wall, ${90 - deg} deg, ${Math.round(1 / dt)} fps`, `min z ${mz.toFixed(2)}, ${(im / 1000).toFixed(0)} kN s, up ${up.toFixed(2)}, exit ${c.state.kmh.toFixed(0)} km/h`, 'z > -99, upright', mz > -99.2 && im > 10000 && up > 0.8 && finite(c)); }
  // chain of short segments: must slide along without snagging
  const seg = []; for (let z = 0; z > -900; z -= 3) seg.push({ x1: 2.2, z1: z, x2: 2.2 + 0.02 * ((z / 3) & 1), z2: z - 3 });
  const c = new CarPhysics(flat(seg)); c.reset(0, -5, -0.06, 50); run(c, 4, 1 / 60, () => inp({ throttle: 0.5, steer: 0.15 })); add('scrape along 300 wall joints at 180 km/h', `${c.state.kmh.toFixed(0)} km/h, x ${c.state.x.toFixed(2)}, yaw ${(c.state.yaw * D).toFixed(1)}`, '> 110 km/h, no snag', c.state.kmh > 110 && c.state.x < 1.6 && Math.abs(c.state.yaw) < 0.3);
  const s2 = c.state.scrape; add('scrape reported', s2.toFixed(2), '> 0', s2 > 0);
  const p = new CarPhysics(flat([{ x: 0.5, z: -60, r: 0.15 }])); p.reset(0, 0, 0, 83); let hit = 0; run(p, 2, 1 / 60, () => inp({ throttle: 1 }), () => { hit = Math.max(hit, p.state.impact); }); add('300 km/h into a post', `${(hit / 1000).toFixed(0)} kN s, z ${p.state.z.toFixed(1)}`, 'stopped by it', hit > 5e4 && p.state.z > -59);
  const q = new CarPhysics(flat([{ x1: -5, z1: -8, x2: 5, z2: -8 }])); q.reset(0, 0, 0, 0); run(q, 5, 1 / 60, () => inp({ throttle: 1 })); const v0 = q.state.speed; q.state.impact = 0; run(q, 3, 1 / 60, () => inp({ throttle: 0.6, reverse: true })); add('lean on a wall, then reverse away', `rest ${v0.toFixed(2)} m/s, now z ${q.state.z.toFixed(1)}`, 'rest < 0.3, z > 0', v0 < 0.3 && q.state.z > 0);
}
{ // two cars
  const w = flat(), a = new CarPhysics(w), b = new CarPhysics(w); a.reset(0, 0, 0, 40); b.reset(0.4, -30, Math.PI, 40); let im = 0, ov = 0; for (let i = 0; i < 120; i++) { a.step(1 / 60, inp({})); b.step(1 / 60, inp({})); im = Math.max(im, a.collideCars(b)); if (Math.hypot(a.state.x - b.state.x, a.state.z - b.state.z) < 1.2) ov++; }
  add('head-on, 2 x 144 km/h', `${(im / 1000).toFixed(0)} kN s, upright ${a.uy1.toFixed(2)}/${b.uy1.toFixed(2)}`, 'no overlap left', im > 3e4 && ov === 0 && finite(a) && finite(b));
  a.reset(0, 0, 0, 30); b.reset(1.95, 0, 0, 30); for (let i = 0; i < 180; i++) { a.step(1 / 60, inp({ throttle: 0.4, steer: 0.08 })); b.step(1 / 60, inp({ throttle: 0.4 })); a.collideCars(b); } add('side by side rubbing', `${a.state.kmh.toFixed(0)} and ${b.state.kmh.toFixed(0)} km/h, gap ${Math.hypot(a.state.x - b.state.x, a.state.z - b.state.z).toFixed(2)} m`, 'both keep going', a.state.speed > 20 && b.state.speed > 20);
}

// ---- kerbs, jumps, flips
for (const [h, v, yaw] of [[0.13, 60, 0], [0.13, 120, 0], [0.13, 200, 0], [0.13, 80, 1.2], [0.16, 280, 0.3]]) {
  const c = new CarPhysics(fromHeight(() => 0, 0, (x, z) => (z < -20 && z > -26 ? h : 0))); c.reset(yaw ? -8 * Math.tan(yaw) : 0, -10, -yaw, v / 3.6); let up = 1, top = 0, fz = 0; run(c, 3, 1 / 60, () => inp({ throttle: 0.2 }), () => { up = Math.min(up, c.uy1); top = Math.max(top, c.state.y); fz = Math.max(fz, ...c.state.wheels.map((w) => w.load)); });
  add(`${h * 100} cm kerb at ${v} km/h, ${Math.round(yaw * D)} deg`, `max height ${top.toFixed(2)} m, load ${(fz / 1000).toFixed(1)} kN, up ${up.toFixed(2)}`, 'stays upright, < 0.6 m', up > 0.9 && top < 0.6 && finite(c) && c.state.speed > v / 3.6 * 0.6);
}
{ const c = new CarPhysics(fromHeight((x, z) => (z < -20 && z > -40 ? (-20 - z) * 0.18 : 0))); c.reset(0, 0, 0, 45); let air = 0, up = 1, hi = 0; run(c, 6, 1 / 60, () => inp({ throttle: 0.4 }), () => { if (c.state.airborne) air += 1 / 60; hi = Math.max(hi, c.state.y); up = Math.min(up, c.uy1); }); add('ramp jump at 160 km/h', `${air.toFixed(2)} s in the air, ${hi.toFixed(1)} m high, up ${up.toFixed(2)}`, 'lands on its wheels, < 3 s', air < 3 && air > 0.4 && up > 0.7 && c.uy1 > 0.99 && finite(c)); }
{ const c = new CarPhysics(flat()); c.reset(0, 0, 0, 25); c.airAssist = false; c.y += 1.2; c.wz = 4; run(c, 8, 1 / 60, () => inp({ brake: 1, reverse: false })); const f = c.state.flipped, v = c.state.speed, y = c.uy1; c.recover(); run(c, 1, 1 / 60, () => inp({})); add('barrel roll, then recover()', `came to rest up ${y.toFixed(2)} at ${v.toFixed(2)} m/s, after recover up ${c.uy1.toFixed(3)}`, 'comes to rest', v < 1 && c.uy1 > 0.999 && typeof f === 'boolean'); }

// ---- handling with a driver
for (const [n, base] of [['assists on', ON], ['assists off', OFF]]) {
  const c = new CarPhysics(flat()); c.reset(0, 0, 0, 20); let e = 0, b = 0; run(c, 20, 1 / 60, (t) => circle(c, 60, Math.min(28, 20 + t), base), (t) => { if (t > 2) { e = Math.max(e, Math.abs(radiusErr(c, 60))); b = Math.max(b, Math.abs(c.state.sideSlip)); } }); add('60 m circle at 101 km/h, ' + n, `error ${e.toFixed(2)} m, side slip ${(b * D).toFixed(1)} deg`, '< 2 m, < 8 deg', e < 2 && b * D < 8);
  c.reset(0, 0, 0, 27); let mb = 0, mx = 0; run(c, 15, 1 / 60, () => slalom(c, 3.2, 72, 27, base), (t) => { mb = Math.max(mb, Math.abs(c.state.sideSlip)); if (t > 4) mx = Math.max(mx, Math.abs(c.state.x)); }); add('36 m slalom at 97 km/h, ' + n, `side slip ${(mb * D).toFixed(1)} deg, width ${mx.toFixed(2)} m`, 'no spin', mb * D < 10 && mx > 2 && mx < 4.5);
}
{ // clumsy keyboard player, assists on: full left/right stabs with full throttle must never spin
  let w = 0; for (const v of [12, 20, 30, 45, 60, 80]) { const c = new CarPhysics(flat()), r = rng(v); c.reset(0, 0, 0, v); let st = 0, th = 1, br = 0; run(c, 20, 1 / 60, (t) => { if (Math.round(t * 60) % 24 === 0) { st = Math.floor(r() * 3) - 1; const q = r(); th = q > 0.35 ? 1 : 0; br = q < 0.18 ? 1 : 0; } return inp({ steer: st, throttle: th, brake: br, reverse: false }); }, () => { w = Math.max(w, Math.abs(c.state.sideSlip)); }); } add('random full key stabs 40-290 km/h, assists on', `worst side slip ${(w * D).toFixed(1)} deg`, '< 25 deg, no spin', w * D < 25); }
{ const c = new CarPhysics(flat()); c.reset(0, 0, 0, 17); const cl = (x, a, b) => Math.max(a, Math.min(b, x)); let held = 0, mb = 0, dir = 0;
  run(c, 9, 1 / 60, (t) => { const s = c.state; if (t < 0.7) return inp({ steer: 1, throttle: t > 0.2 ? 1 : 0, auto: false }, OFF); const be = s.sideSlip, tb = 0.42, d = be * 0.95 + 0.9 * (be - tb) - 0.35 * (s.yawRate + 9.5 / Math.max(5, s.speed)); return t > 4.5 ? inp({ steer: cl(-be / c.maxSteer(s.speed, 0), -1, 1), throttle: 0.2, auto: false }, OFF) : inp({ steer: cl(-d / c.maxSteer(s.speed, 0), -1, 1), throttle: cl(0.8 + (tb - be) * 1.5, 0.15, 1), auto: false }, OFF); },
    () => { const b = Math.abs(c.state.sideSlip) * D; mb = Math.max(mb, b); if (b > 9) held += 1 / 60; if (c.state.steerAngle > 0.02 && b > 9) dir++; });
  add('power slide on countersteer, assists off', `${mb.toFixed(0)} deg, held ${held.toFixed(1)} s, then ${(Math.abs(c.state.sideSlip) * D).toFixed(1)} deg`, '> 2 s, recovers', held > 2 && dir > 60 && Math.abs(c.state.sideSlip) < 0.05); }
{ const c = new CarPhysics(flat()); c.reset(0, 0, 0, 15); let mb = 0, end = 0; run(c, 5, 1 / 60, (t) => inp({ steer: 0.8, throttle: t > 0.5 ? 1 : 0 }, OFF), () => { mb = Math.max(mb, Math.abs(c.state.sideSlip)); end = c.state.sideSlip; }); add('full lock + full throttle, assists off', `side slip ${(mb * D).toFixed(0)} deg`, 'spins (> 45)', mb * D > 45); void end;
  c.reset(0, 0, 0, 15); mb = 0; run(c, 5, 1 / 60, (t) => inp({ steer: 0.8, throttle: t > 0.5 ? 1 : 0 }, ON), () => { mb = Math.max(mb, Math.abs(c.state.sideSlip)); }); add('same, assists on', `side slip ${(mb * D).toFixed(1)} deg`, '< 10', mb * D < 10);
  c.reset(0, 0, 0, 16); mb = 0; let hold = 0; run(c, 5, 1 / 60, (t) => inp({ steer: 0.7, throttle: t > 0.4 ? 1 : 0, steerAssist: 1 }, OFF), () => { const b = Math.abs(c.state.sideSlip) * D; mb = Math.max(mb, b); if (b > 9 && b < 60) hold += 1 / 60; }); add('thumb drift: steer assist only, TC and ESC off', `max ${mb.toFixed(0)} deg, sliding ${hold.toFixed(1)} s`, 'holds, no spin', hold > 1.5 && mb < 70);
  c.reset(0, 0, 0, 25); run(c, 4, 1 / 60, (t) => inp({ steer: t < 1.2 ? 1 : 0, handbrake: t > 0.2 && t < 0.8 ? 1 : 0, throttle: t > 1.4 ? 0.4 : 0 })); add('handbrake turn, then settles', `yaw ${(c.state.yaw * D).toFixed(0)} deg, yaw rate ${c.state.yawRate.toFixed(3)}`, 'yaw rate ~ 0', Math.abs(c.state.yawRate) < 0.05 && Math.abs(c.state.yaw) > 0.5); }
{ const c = new CarPhysics(flat()); run(c, 3, 1 / 60, () => { const i = inp({ brake: 1 }); delete i.reverse; return i; }); const a = c.state.z, va = c.state.vz; run(c, 4, 1 / 60, () => { const i = inp({ throttle: 1 }); delete i.reverse; return i; }); add('brake at rest reverses, throttle goes forward', `z ${a.toFixed(1)} at ${va.toFixed(1)} m/s, then ${c.state.vz.toFixed(1)} m/s, gear ${c.state.gear}`, '+ then -', a > 3 && va > 3 && c.state.vz < -5 && c.state.gear > 0);
  c.reset(0, 0, 0, 0); let press = 0; const g = []; run(c, 6, 1 / 60, (t) => { const up = c.state.rpm > 8700; press += up; return inp({ throttle: 1, auto: false, shiftUp: up }); }, () => { if (g[g.length - 1] !== c.state.gear) g.push(c.state.gear); }); add('manual shifting, held paddle = one shift', 'gears ' + g.join(' '), '1 2 3 ..', g.join(' ').startsWith('1 2 3') && g.length <= 5); }

// ---- fuzz: 10 simulated minutes of nonsense on rough ground with walls, posts, surfaces, bad numbers and odd frame times
{
  const r = rng(12345), walls = []; for (let i = 0; i < 260; i++) { const x = (r() - 0.5) * 900, z = (r() - 0.5) * 900, a = r() * 6.28, l = 2 + r() * 30; if (Math.hypot(x, z) > 12) walls.push(r() < 0.3 ? { x, z, r: 0.1 + r() } : { x1: x, z1: z, x2: x + Math.cos(a) * l, z2: z + Math.sin(a) * l }); }
  for (const [x1, z1, x2, z2] of [[-460, -460, 460, -460], [460, -460, 460, 460], [460, 460, -460, 460], [-460, 460, -460, -460]]) walls.push({ x1, z1, x2, z2 });
  const w = fromHeight((x, z) => 1.6 * Math.sin(x * 0.045) * Math.cos(z * 0.05) + 0.08 * Math.sin(x * 0.9 + z * 0.4), (x, z) => Math.abs(Math.floor(x / 35) + Math.floor(z / 50) * 3) % 5, (x) => (((x / 40) | 0) & 1 ? 0.13 : 0)); w.colliders = (x, z, R, a) => { for (const c of walls) { const mx = c.r !== undefined ? c.x : Math.max(Math.min(c.x1, c.x2), Math.min(Math.max(c.x1, c.x2), x)), mz = c.r !== undefined ? c.z : Math.max(Math.min(c.z1, c.z2), Math.min(Math.max(c.z1, c.z2), z)); if (Math.hypot(mx - x, mz - z) < R + 1) a.push(c); } return a; };
  for (const lite of [false, true]) { const c = new CarPhysics(w, GT3RS, { lite }); let t = 0, n = 0, i = {}, nan = 0, flips = 0, out = 0, top = 0, hi = 0; const T = lite ? 300 : 600; while (t < T) {
    if (n % 20 === 0) { const f = r() < 0.03, soft = r() < 0.6 ? 0.12 : 1; i = { throttle: r() < 0.65 ? 1 : r(), brake: r() < 0.12 ? r() : 0, steer: f ? NaN : (r() * 2.4 - 1.2) * soft, handbrake: r() < 0.08 ? 1 : 0, shiftUp: r() < 0.2, shiftDown: r() < 0.2, auto: r() < 0.7, tc: f ? undefined : r(), abs: r() < 0.5, esc: r(), drs: r() < 0.3, steerAssist: r(), reverse: r() < 0.06 ? true : r() < 0.5 ? undefined : false }; c.wetness = r() < 0.3 ? r() : 0; c.state.draft = r(); }
    const dt = r() < 0.02 ? 0.1 * r() : 1 / (30 + r() * 110); c.step(dt, i); t += dt; n++; const s = c.state; if (!finite(c)) nan++; top = Math.max(top, s.kmh); hi = Math.max(hi, s.y); if (Math.abs(s.x) > 463 || Math.abs(s.z) > 463) out++; if (s.flippedTime > 1.5) { flips++; c.recover(); } if (n % 900 === 0) c.reset((r() - 0.5) * 20, (r() - 0.5) * 20, r() * 6, r() < 0.7 ? r() * 83 : 0); }
    add(`fuzz ${T / 60} min${lite ? ' (lite)' : ''}`, `${nan} NaN, ${c.nanRecoveries || 0} rescues, ${out} frames outside, ${flips} flips, top ${top.toFixed(0)} km/h, max y ${hi.toFixed(1)}`, '0 / 0 / 0', nan === 0 && !c.nanRecoveries && out === 0); }
}

// ---- rivals: 8 cars around a 3 km street circuit with 90 degree corners and a roundabout-like bend
{
  const P = [[0, 0], [0, -700], [400, -700], [430, -640], [500, -640], [530, -700], [900, -700], [900, -100], [600, -100], [600, 0]], pts = []; const rad = 14;
  const N = P.length; for (let i = 0; i < N; i++) { const a = P[(i + N - 1) % N], b = P[i], c = P[(i + 1) % N], l1 = Math.hypot(a[0] - b[0], a[1] - b[1]), l2 = Math.hypot(c[0] - b[0], c[1] - b[1]), p0 = [b[0] + (a[0] - b[0]) / l1 * rad, b[1] + (a[1] - b[1]) / l1 * rad], p1 = [b[0] + (c[0] - b[0]) / l2 * rad, b[1] + (c[1] - b[1]) / l2 * rad];
    for (let t = 0; t <= 1; t += 0.2) pts.push([(1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * b[0] + t * t * p1[0], (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * b[1] + t * t * p1[1]]); const d = [P[(i + 1) % N][0], P[(i + 1) % N][1]], L = l2 - 2 * rad, k = Math.floor(L / 4); for (let q = 1; q < k; q++) pts.push([p1[0] + (d[0] - b[0]) / l2 * L * q / k, p1[1] + (d[1] - b[1]) / l2 * L * q / k]); }
  const route = { closed: true, points: Float32Array.from(pts.flat()), half: new Float32Array(pts.length).fill(5.5) }, w = flat(), cars = [], ais = []; for (let i = 0; i < 8; i++) { const c = new CarPhysics(w, GT3RS, { lite: true }), a = new AIDriver(route, { skill: 0.55 + i * 0.05, offset: (i & 1 ? 1 : -1) * 0.8, seed: i + 1 }); a.place(c, 40 - i * 3, 0, i & 1 ? 1.6 : -1.6); cars.push(c); ais.push(a); }
  const st = cars.map((c) => c.state), rl = RacingLine.for(route), t0 = performance.now(), wide = new Array(8).fill(0), best = new Array(8).fill(0), lt = new Array(8).fill(0), lp = new Array(8).fill(0); let contacts = 0; const T = 200; for (let n = 0; n < T * 60; n++) { for (let i = 0; i < 8; i++) { cars[i].step(1 / 60, ais[i].drive(cars[i], 1 / 60, st)); const l = rl, k = ais[i].i, dx = st[i].x - l.x[k], dz = st[i].z - l.z[k], off = Math.abs(dx * l.nx[k] + dz * l.nz[k] + l.off[k]); if (off > 6.5) wide[i]++; if (ais[i].lap > lp[i]) { const t = n / 60; if (lp[i] > 0) best[i] = best[i] ? Math.min(best[i], t - lt[i]) : t - lt[i]; lt[i] = t; lp[i] = ais[i].lap; } } for (let i = 0; i < 8; i++) for (let j = i + 1; j < 8; j++) if (cars[i].collideCars(cars[j]) > 800) contacts++; }
  const ms = performance.now() - t0; add(`8 AI cars, ${(rl.length / 1000).toFixed(2)} km street lap`, `laps ${ais.map((a) => a.lap).join(' ')}, best ${Math.min(...best).toFixed(1)}..${Math.max(...best).toFixed(1)} s, off road ${(Math.max(...wide) / 60).toFixed(1)} s, bumps ${contacts}`, 'all lap, faster with skill', ais.every((a) => a.lap >= 2) && Math.max(...wide) < 240 && best[7] <= best[0] + 1);
  add('cost: 8 lite AI cars', (ms / T).toFixed(2) + ' ms per simulated second', '< 25', ms / T < 25);
}

// ---- cost
for (const lite of [false, true]) { const w = fromHeight((x, z) => 0.3 * Math.sin(x * 0.02) + 0.2 * Math.sin(z * 0.03)), c = new CarPhysics(w, GT3RS, { lite }); c.reset(0, 0, 0, 30); run(c, 20, 1 / 60, () => circle(c, 200, 45)); w.calls = 0; const t0 = performance.now(); run(c, 60, 1 / 60, () => circle(c, 200, 45)); const ms = (performance.now() - t0) / 60; add(`cost${lite ? ' (lite)' : ''}`, `${ms.toFixed(2)} ms per simulated second, ${(w.calls / 60).toFixed(0)} ground queries/s`, lite ? '< 2 ms' : '< 5 ms', ms < (lite ? 2 : 5)); }

const w1 = Math.max(...rows.map((r) => r[1].length)), w2 = Math.max(...rows.map((r) => r[2].length)); for (const r of rows) console.log(r[0], r[1].padEnd(w1), r[2].padEnd(w2), r[3]);
console.log(bad ? `\n${bad} of ${rows.length} checks FAILED` : `\nall ${rows.length} checks passed`); process.exit(bad ? 1 : 0);
