// Mock of the contract's world object: a sector grid (1200 x 800 m) with dual carriageways, roundabouts and local streets.
const NS = ['Purv Marg', 'Himalaya Marg', 'Jan Marg', 'Sukhna Path', 'Shanti Path', 'Vidya Path', 'Sarovar Path'], EW = ['Uttar Marg', 'Madhya Marg', 'Udyog Path', 'Dakshin Marg', 'Vikas Marg', 'Sector Path', 'Station Road', 'Chandi Path'];
const SX = 1200, SZ = 800, X0 = -3600, Z0 = -3200, NX = 7, NZ = 9;                      // grid lines
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
export const height = (x, z) => 6 * Math.sin(x / 900) * Math.cos(z / 1100) - (z * .006) + x * .003;
export function makeWorld({ dense = true } = {}) {
  seed = 7; const roads = [], nodes = [], key = new Map();
  const node = (x, z) => { const k = Math.round(x) + ',' + Math.round(z); if (!key.has(k)) { key.set(k, nodes.length); nodes.push({ x, z, out: [] }); } return key.get(k); };
  const add = (name, cls, half, oneway, pts) => {
    const n = pts.length, a = node(pts[0], pts[1]), b = node(pts[n - 2], pts[n - 1]), id = roads.length;
    roads.push({ id, name, cls, half, oneway: oneway ? 1 : 0, pts: Float32Array.from(pts), a, b }); nodes[a].out.push(id); if (!oneway) nodes[b].out.push(id); return id;
  };
  const seg = (x1, z1, x2, z2, step = 60) => { const l = Math.hypot(x2 - x1, z2 - z1), n = Math.max(1, Math.round(l / step)), o = []; for (let i = 0; i <= n; i++) o.push(x1 + (x2 - x1) * i / n, z1 + (z2 - z1) * i / n); return o; };
  const R = 26, SEP = 8, a0 = Math.asin(SEP / R), cos = R * Math.cos(a0);
  // roundabout at every grid crossing, dual carriageways between them, keep left, clockwise from above
  for (let i = 0; i < NX; i++) for (let j = 0; j < NZ; j++) {
    const cx = X0 + i * SX, cz = Z0 + j * SZ, P = [];
    // clockwise from above with z south: angle grows from +x (east) towards +z (south)
    for (const q of [0, 1, 2, 3]) for (const s of [-1, 1]) P.push(q * Math.PI / 2 + s * a0);
    P.sort((a, b) => a - b);
    for (let k = 0; k < 8; k++) { let a = P[k], b = P[(k + 1) % 8]; if (b < a) b += Math.PI * 2; const o = [], n = Math.max(2, Math.ceil((b - a) * R / 6)); for (let t = 0; t <= n; t++) { const g = a + (b - a) * t / n; o.push(cx + R * Math.cos(g), cz + R * Math.sin(g)); } add('', 'primary', 5, true, o); }
  }
  for (let i = 0; i < NX; i++) for (let j = 0; j < NZ; j++) {
    const cx = X0 + i * SX, cz = Z0 + j * SZ, ew = EW[j % EW.length], ns = NS[i], c1 = j % 3 === 1 ? 'primary' : 'secondary', c2 = i % 3 === 2 ? 'primary' : 'secondary';
    if (i < NX - 1) { add(ew, c1, 5.4, true, seg(cx + cos, cz - SEP, cx + SX - cos, cz - SEP)); add(ew, c1, 5.4, true, seg(cx + SX - cos, cz + SEP, cx + cos, cz + SEP)); }   // eastbound on the north side = left
    if (j < NZ - 1) { add(ns, c2, 5.4, true, seg(cx + SEP, cz + cos, cx + SEP, cz + SZ - cos)); add(ns, c2, 5.4, true, seg(cx - SEP, cz + SZ - cos, cx - SEP, cz + cos)); }       // southbound on the east side = left
    if (i < NX - 1 && j < NZ - 1 && dense) {                       // sector streets
      const gx = 12, gz = 11, x = q => cx + 60 + (SX - 120) * q / gx, z = q => cz + 50 + (SZ - 100) * q / gz;
      for (let a = 0; a <= gx; a++) for (let b = 0; b <= gz; b++) {
        const c = a === 6 || b === 5 ? 'tertiary' : rnd() < .8 ? 'residential' : 'service', h = c === 'tertiary' ? 4.6 : c === 'service' ? 2.4 : 2.9, w = () => (rnd() - .5) * 5;
        if (a < gx && rnd() > .12) add(b === 5 ? 'Sector market road' : '', b === 5 ? 'tertiary' : c, h, false, [x(a), z(b), (x(a) + x(a + 1)) / 2, z(b) + w(), x(a + 1), z(b)]);
        if (b < gz && rnd() > .12) add('', a === 6 ? 'tertiary' : c, h, false, [x(a), z(b), x(a) + w(), (z(b) + z(b + 1)) / 2, x(a), z(b + 1)]);
      }
    }
  }
  const secNo = (i, j) => { const row = j % 2 ? NX - 2 - i : i; return j * (NX - 1) + row + 1; };
  // spatial grid for nearestRoad
  const C = 100, cells = new Map(); roads.forEach((r, ri) => { for (let k = 0; k + 3 < r.pts.length; k += 2) { const x1 = r.pts[k], z1 = r.pts[k + 1], x2 = r.pts[k + 2], z2 = r.pts[k + 3], n = Math.ceil(Math.hypot(x2 - x1, z2 - z1) / 50) + 1; for (let t = 0; t <= n; t++) { const c = Math.floor((x1 + (x2 - x1) * t / n) / C) + ',' + Math.floor((z1 + (z2 - z1) * t / n) / C); let a = cells.get(c); if (!a) cells.set(c, a = []); const q = ri * 4096 + k; if (!a.includes(q)) a.push(q); } } });
  const world = {
    roads, nodes, X0: X0, Z0, bounds: { minX: X0 - 100, minZ: Z0 - 100, maxX: X0 + SX * (NX - 1) + 100, maxZ: Z0 + SZ * (NZ - 1) + 100 },
    ground(x, z, o) { o.y = height(x, z); const e = 2, dx = (height(x + e, z) - height(x - e, z)) / (2 * e), dz = (height(x, z + e) - height(x, z - e)) / (2 * e), l = Math.hypot(dx, 1, dz); o.nx = -dx / l; o.ny = 1 / l; o.nz = -dz / l; const r = world.nearestRoad(x, z, 14); o.surface = r && r.dist < r.half ? 0 : r && r.dist < r.half + 2.5 ? 1 : 2; return o; },
    colliders: (x, z, r, a) => a,
    nearestRoad(x, z, max) {
      let best = max, hit = null; const rr = Math.ceil(max / C), ci = Math.floor(x / C), cj = Math.floor(z / C);
      for (let i = ci - rr; i <= ci + rr; i++) for (let j = cj - rr; j <= cj + rr; j++) for (const q of cells.get(i + ',' + j) || []) {
        const r = roads[Math.floor(q / 4096)], k = q % 4096, ax = r.pts[k], az = r.pts[k + 1], ex = r.pts[k + 2] - ax, ez = r.pts[k + 3] - az, l2 = ex * ex + ez * ez, f = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / l2)), px = ax + ex * f, pz = az + ez * f, d = Math.hypot(x - px, z - pz);
        if (d < best) { best = d; const l = Math.sqrt(l2); hit = { name: r.name, cls: r.cls, dist: d, half: r.half, x: px, z: pz, dx: ex / l, dz: ez / l, oneway: r.oneway, id: r.id }; }
      } return hit;
    },
    sectorAt(x, z) { const i = Math.floor((x - X0) / SX), j = Math.floor((z - Z0) / SZ); return i < 0 || j < 0 || i >= NX - 1 || j >= NZ - 1 ? '' : 'Sector ' + secNo(i, j); }
  };
  world.routes = [
    route('capitol', 'Capitol sprint', 'Jan Marg north to the Capitol Complex. Long straights, four roundabouts.', false, 1, [[-1192, 2400], [-1192 + 0, 1600], [-1192, 0], [-1192, -1600], [-1192, -2400], [-1192, -3170]].reverse().reverse()),
    route('sector17', 'Sector 17 ring', 'Around the city centre on Madhya Marg and Himalaya Marg.', true, 3, [[-2300, -2392], [-1300, -2392], [-1192, -2300], [-1192, -1700], [-1300, -1592], [-2300, -1592], [-2392, -1700], [-2392, -2300]]),
    route('grand', 'Grand sector loop', 'Two sectors out, two sectors back. The long one.', true, 2, [[-1100, -2392], [1100, -2392], [1208, -2300], [1208, -100], [1100, 8], [-1100, 8], [-1192, -100], [-1192, -2300]]),
    route('lake', 'Sukhna run', 'Uttar Marg to the lake.', false, 1, [[-3500, -3192], [-200, -3192], [0, -3000], [8, -1700], [100, -1592], [2300, -1592]])
  ];
  return world;
}
function route(id, name, blurb, closed, laps, pts) {              // rounded corners, 4 m spacing
  const n = pts.length, out = []; const P = i => pts[(i + n) % n], rad = 38;
  const corner = i => { const a = P(i - 1), b = P(i), c = P(i + 1), u = [a[0] - b[0], a[1] - b[1]], v = [c[0] - b[0], c[1] - b[1]], lu = Math.hypot(...u), lv = Math.hypot(...v), r = Math.min(rad, lu / 2.2, lv / 2.2), p = [b[0] + u[0] / lu * r, b[1] + u[1] / lu * r], q = [b[0] + v[0] / lv * r, b[1] + v[1] / lv * r]; for (let t = 0; t <= 1.0001; t += .05) out.push([(1 - t) ** 2 * p[0] + 2 * t * (1 - t) * b[0] + t * t * q[0], (1 - t) ** 2 * p[1] + 2 * t * (1 - t) * b[1] + t * t * q[1]]); };
  for (let i = 0; i < n; i++) { if (!closed && (i === 0 || i === n - 1)) out.push(P(i)); else corner(i); }
  if (closed) out.push(out[0]);
  const res = []; let acc = 0; res.push(...out[0]); let L = 0;
  for (let i = 1; i < out.length; i++) { let [ax, az] = out[i - 1]; const [bx, bz] = out[i]; let l = Math.hypot(bx - ax, bz - az); L += l; while (acc + l >= 4) { const f = (4 - acc) / l; ax += (bx - ax) * f; az += (bz - az) * f; res.push(ax, az); l = Math.hypot(bx - ax, bz - az); acc = 0; } acc += l; }
  const points = Float32Array.from(res); return { id, name, blurb, laps, closed, length: L, points, half: new Float32Array(points.length / 2).fill(5.4) };
}
