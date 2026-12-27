import fs from 'fs'; import { City, gunzip } from '../../site/js/data.js';
const D = new URL('../../site/data/', import.meta.url), c = new City(await gunzip(fs.readFileSync(new URL('city.bin', D))), new Uint8Array(fs.readFileSync(new URL('tiles.bin', D))));
let n = 0; const kinds = {}; const near = {};
for (const r of c.routes) { let last = ''; for (let i = 0; i < r.points.length; i += 2) { const x = r.points[i], z = r.points[i + 1]; await c.preload(x, z, 0); for (const k of c.colliders(x, z, 1.2, [])) { n++; const id = k.r ? 'post' + k.r : 'wall'; kinds[id] = (kinds[id] || 0) + 1; const rd = c.nearestRoad(k.x ?? k.x1, k.z ?? k.z1, 20); const s = `${r.id} ${id} at ${(k.x ?? k.x1).toFixed(0)},${(k.z ?? k.z1).toFixed(0)} road ${rd?.name || rd?.cls} dist ${rd?.dist.toFixed(1)} half ${rd?.half} routeHalf ${r.half[i / 2].toFixed(1)}`; if (s !== last && Object.values(near).length < 26) near[s] = 1; last = s; } } }
console.log(n, kinds); console.log(Object.keys(near).join('\n'));
