// node tests/physics/city.mjs [routeId=sector17] [skill=0.85] : AIDriver round a route on the real map, full and lite physics.
import fs from 'fs'; import { City, gunzip } from '../../site/js/data.js';
import { CarPhysics, GT3RS, AIDriver } from '../../site/js/physics.js'; import { finite } from './mock.mjs';
const D = new URL('../../site/data/', import.meta.url), id = process.argv[2] || 'sector17', skill = +(process.argv[3] || 0.85), dbg = process.argv[4];
const c = new City(await gunzip(fs.readFileSync(new URL('city.bin', D))), new Uint8Array(fs.readFileSync(new URL('tiles.bin', D))));
const route = c.routes.find((r) => r.id === id); if (!route) { console.log('routes:', c.routes.map((r) => r.id).join(' ')); process.exit(1); } let bad = 0;
for (const lite of [false, true]) {
  const car = new CarPhysics(c, GT3RS, { lite }), ai = new AIDriver(route, { skill }), s = car.state, L = ai.line, g = {}; await c.preload(L.x[2], L.z[2], 1); ai.place(car, route.closed ? 0 : 2);
  let t = 0, off = 0, wide = 0, imp = 0, top = 0, far = 0, slip = 0, lapT = 0, cpu = 0; const dt = 1 / 60, notes = [];
  while (t < 900 && !(route.closed ? ai.lap >= 1 : ai.done)) {
    if (Math.round(t * 60) % 20 === 0) await c.preload(s.x, s.z, 1);
    const t0 = performance.now(); car.step(dt, ai.drive(car, dt)); cpu += performance.now() - t0; t += dt; lapT = t;
    const n = s.wheels.filter((w) => w.contact && w.surface !== 0).length, i = ai.i, e = Math.abs((s.x - L.x[i]) * L.nx[i] + (s.z - L.z[i]) * L.nz[i] + L.off[i]) - route.half[i] + 0.95;
    c.ground(s.x, s.z, g); if (g.surface !== 0) { off += dt; if (dbg && notes.length < 12 && !(t - (notes.t || -9) < 1)) { notes.t = t; notes.push(`t ${t.toFixed(1)} i ${i} (${s.x.toFixed(0)},${s.z.toFixed(0)}) surf ${g.surface} ${s.kmh.toFixed(0)} km/h body over edge ${e.toFixed(1)} m half ${route.half[i].toFixed(1)} want ${ai.side.toFixed(2)}`); } }
    if (n >= 2) wide += dt; far = Math.max(far, e); top = Math.max(top, s.kmh); slip = Math.max(slip, Math.abs(s.sideSlip)); if (s.impact > imp) { imp = s.impact; if (dbg) notes.push(`HIT t ${t.toFixed(1)} i ${i} (${s.x.toFixed(0)},${s.z.toFixed(0)}) ${(imp / 1000).toFixed(1)} kN s`); }
  }
  const done = route.closed ? ai.lap >= 1 : ai.done, ok = done && s.hits === 0 && off === 0 && finite(car); if (!ok) bad++;
  console.log(ok ? 'ok  ' : 'FAIL', id, lite ? 'lite' : 'full', done ? `finished ${(L.length / 1000).toFixed(2)} km in ${lapT.toFixed(1)} s` : `NOT finished, i ${ai.i}/${L.n}`, `avg ${(L.length / lapT * 3.6).toFixed(0)} top ${top.toFixed(0)} km/h, hits ${s.hits}, centre off asphalt ${off.toFixed(2)} s, 2+ wheels off ${wide.toFixed(2)} s, furthest body past route edge ${far.toFixed(2)} m, slip ${(slip * 57.3).toFixed(1)} deg, ${(cpu / lapT).toFixed(2)} ms/s`); for (const n of notes) console.log('   ', n);
}
process.exit(bad ? 1 : 0);
