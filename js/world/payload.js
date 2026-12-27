// What a tile builder needs from the City, as plain cloneable data.
export function payload(city) {
  const n = city.roads.length, rN = new Uint16Array(n), rCls = new Uint8Array(n), rHalf = new Float32Array(n), rOw = new Uint8Array(n); let t = 0; for (const r of city.roads) t += r.pts.length; const rPts = new Float32Array(t); t = 0;
  for (let i = 0; i < n; i++) { const r = city.roads[i]; rN[i] = r.pts.length / 2; rCls[i] = r.rank; rHalf[i] = r.half; rOw[i] = r.oneway ? 1 : 0; rPts.set(r.pts, t); t += r.pts.length; }
  const lakes = city.water.filter(w => w.level != null).map(w => { const R = w.rings[0]; let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (let i = 0; i < R.length; i += 2) { a = Math.min(a, R[i]); c = Math.max(c, R[i]); b = Math.min(b, R[i + 1]); d = Math.max(d, R[i + 1]); } return { bb: [a, b, c, d], ring: R.slice(), level: w.level }; });
  return { tm: city.tm, H: city.H, bounds: city.bounds, hx: city.hx, hz: city.hz, hItem: city.hItem, hOff: city.hOff, rN, rCls, rHalf, rOw, rPts, lakes, edits: city.edits.slice() };
}
