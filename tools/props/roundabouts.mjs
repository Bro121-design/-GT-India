// node tools/props/roundabouts.mjs: finds the true roundabouts of the map (closed clockwise one-way loops that are circles) and prints the
// ROUNDABOUTS table of site/js/world/details_place.js: [x, z, radius of the island up to the kerb]
import { openCity } from '../../tests/city.mjs';
const C = await openCity(), seen = new Set(), out = [];
for (const r0 of C.roads) {
  if (!r0.oneway || seen.has(r0.id) || r0.rank > 5) continue; let r = r0, len = 0, ok = false; const path = [r0];
  for (let k = 0; k < 24; k++) {                       // always the sharpest right turn: stays on the ring, never takes an exit
    const p = r.pts, m = p.length; for (let i = 0; i + 3 < m; i += 2) len += Math.hypot(p[i + 2] - p[i], p[i + 3] - p[i + 1]); if (len > 420) break; if (r.b === r0.a) { ok = true; break; }
    const dx = p[m - 2] - p[m - 4], dz = p[m - 1] - p[m - 3]; let best = -9, nb = null; for (const id of C.nodes[r.b].out) { const q = C.roads[id]; if (!q.oneway || q === r || q.a !== r.b) continue; const ex = q.pts[2] - q.pts[0], ez = q.pts[3] - q.pts[1], a = Math.atan2(dx * ez - dz * ex, dx * ex + dz * ez); if (a > best) { best = a; nb = q; } }
    if (!nb || best < -.9) break; r = nb; path.push(r);
  }
  if (!ok) continue; const X = []; for (const q of path) for (let i = 0; i + 1 < q.pts.length; i += 2) X.push([q.pts[i], q.pts[i + 1]]); let cx = 0, cz = 0, A = 0; for (let i = 0; i < X.length; i++) { const a = X[i], b = X[(i + 1) % X.length], c = a[0] * b[1] - b[0] * a[1]; A += c; cx += (a[0] + b[0]) * c; cz += (a[1] + b[1]) * c; } A /= 2; if (A < 60) continue; cx /= 6 * A; cz /= 6 * A;
  let r1 = 1e9; for (const p of X) r1 = Math.min(r1, Math.hypot(p[0] - cx, p[1] - cz)); for (const q of path) seen.add(q.id); if (4 * Math.PI * A / (len * len) < .97) continue;
  // the island really ends where the asphalt starts
  await C.preload(cx, cz, 1); const g = {}; let R = 1e9; for (let a = 0; a < 6.28; a += .1) { let d = 0; while (d < r1 && C.ground(cx + Math.cos(a) * d, cz + Math.sin(a) * d, g).surface !== 0) d += .25; R = Math.min(R, d); } if (R > 4) out.push([+cx.toFixed(1), +cz.toFixed(1), +R.toFixed(1)]);
}
console.log(out.length, JSON.stringify(out.sort((a, b) => b[2] - a[2])));
