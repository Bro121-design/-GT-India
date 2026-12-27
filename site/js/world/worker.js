// Tile build worker: {init} once, then {job} -> {done} with transferred arrays.
import { Builder } from './build.js';
let B = null;
export const transfers = r => { const l = []; for (const k in r.meshes) { const m = r.meshes[k]; l.push(m.index.buffer); for (const a in m.attrs) l.push(m.attrs[a].a.buffer); } for (const k of ['trees', 'props', 'zebra', 'grass', 'splat']) if (r[k]) l.push(r[k].buffer); return l; };
self.onmessage = async ({ data }) => {
  if (data.init) { B = new Builder(data.init); self.postMessage({ ready: true }); return; }
  if (data.edits) { B.setEdits(data.edits); return; }
  try { const t = performance.now(), r = await B.job(data.job); r.ms = performance.now() - t; self.postMessage({ done: r }, transfers(r)); } catch (e) { self.postMessage({ fail: data.job.id, error: String(e && e.stack || e) }); }
};
