// Lighter copies of the models. node models.mjs <module dir> <what>
//  car: gt3rs.glb -> gt3rs_mid.glb, the same car for phones and the Low and Medium settings at about a quarter of the triangles
//  slim: 8 bit normals and no unused data for landmarks.glb and props.glb. Positions stay floats, because the game merges and instances these shapes
import { createRequire } from 'module'; import fs from 'fs'; import path from 'path'; import { fileURLToPath } from 'url';
const req = createRequire(process.argv[2] + '/x.js'), A = path.join(path.dirname(fileURLToPath(import.meta.url)), '../../site/assets/');
const { NodeIO } = req('@gltf-transform/core'), { ALL_EXTENSIONS, KHRMeshQuantization } = req('@gltf-transform/extensions'), F = req('@gltf-transform/functions'), { MeshoptSimplifier } = req('meshoptimizer'); await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS), tris = p => (p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3;
const total = d => d.getRoot().listMeshes().reduce((a, m) => a + m.listPrimitives().reduce((b, p) => b + tris(p), 0), 0);
if (process.argv[3] === 'car') {
  // share of triangles kept, by part. Paint, glass and wheels carry the outline; vents, screws and the cabin behind glass do not
  const KEEP = { paint: .34, black_plastic: .13, carbon: .24, glass: .42, glass_dark: .3, trim: .3, titanium: .35, lens: .4, lens_red: .4, chrome: .3, taillight: .4, brakelight: .5, drl: .5, headlight: .7, indicator: .5, decal: 1, underbody: .4, rubber: .17, rim: .4, disc: .3, alcantara: .12, interior: .3, caliper: .6 };
  const d = await io.read(A + 'gt3rs.glb'); const before = total(d), out = {};
  for (const m of d.getRoot().listMeshes()) for (const p of m.listPrimitives()) {
    const n = p.getMaterial().getName(), k = m.getName().includes('interior') ? Math.min(.14, KEEP[n] ?? .3) : KEEP[n] ?? .3, a = tris(p); if (k >= 1 || a < 60) continue;
    const pos = p.getAttribute('POSITION'), nor = p.getAttribute('NORMAL'), col = p.getAttribute('COLOR_0'), N = pos.getCount(), P = new Float32Array(N * 3), S = nor ? 3 + (col ? 1 : 0) : 0, T = new Float32Array(N * S), e = [], c4 = [];
    for (let i = 0; i < N; i++) { pos.getElement(i, e); P.set(e, i * 3); nor.getElement(i, e); T.set(e, i * S); if (col) { col.getElement(i, c4); T[i * S + 3] = c4[0]; } }
    const idx = Uint32Array.from(p.getIndices().getArray()), size = Math.max(...[0, 1, 2].map(q => { let lo = 1e9, hi = -1e9; for (let i = q; i < P.length; i += 3) { lo = Math.min(lo, P[i]); hi = Math.max(hi, P[i]); } return hi - lo; }));
    let [r, err] = MeshoptSimplifier.simplifyWithAttributes(idx, P, 3, T, S, col ? [.5, .5, .5, .25] : [.5, .5, .5], null, Math.floor(idx.length * k / 3) * 3, .02, []);
    p.setIndices(d.createAccessor().setType('SCALAR').setArray(N > 65535 ? r : Uint16Array.from(r)).setBuffer(d.getRoot().listBuffers()[0])); (out[n] ||= [0, 0, 0]); out[n][0] += a; out[n][1] += r.length / 3; out[n][2] = Math.max(out[n][2], err * size * 1000);
  }
  await d.transform(F.prune({ keepLeaves: true, keepAttributes: true }), F.compactPrimitive ? doc => { for (const m of doc.getRoot().listMeshes()) for (const p of m.listPrimitives()) F.compactPrimitive(p); } : F.dedup(), F.prune({ keepLeaves: true, keepAttributes: true }));
  await io.write(A + 'gt3rs_mid.glb', d); for (const k in out) console.log(k.padEnd(14), out[k][0], '->', out[k][1], ' error up to', out[k][2].toFixed(1), 'mm'); console.log(before, '->', total(d), fs.statSync(A + 'gt3rs_mid.glb').size, 'bytes');
} else for (const f of ['landmarks', 'props']) {
  const d = await io.read(A + f + '.glb'), was = fs.statSync(A + f + '.glb').size; d.createExtension(KHRMeshQuantization).setRequired(true); const done = new Set();
  for (const m of d.getRoot().listMeshes()) for (const p of m.listPrimitives()) { const a = p.getAttribute('NORMAL'); if (!a || done.has(a) || a.getComponentType() !== 5126) continue; done.add(a); const s = a.getArray(), o = new Int8Array(s.length); for (let i = 0; i < s.length; i++) o[i] = Math.round(Math.max(-1, Math.min(1, s[i])) * 127); a.setArray(o).setNormalized(true); }
  await io.write(A + f + '.glb', d); console.log(f, was, '->', fs.statSync(A + f + '.glb').size);
}
