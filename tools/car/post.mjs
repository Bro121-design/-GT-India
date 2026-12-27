// raw.glb -> materials set explicitly, carbon weave attached, normals 16 bit, KHR_mesh_quantization, no decoder needed
import { createRequire } from 'module'; import fs from 'fs';
const req = createRequire(process.env.GLTF_MODULES + '/x.js');
const { NodeIO } = req('@gltf-transform/core'); const { ALL_EXTENSIONS, KHRMaterialsClearcoat, KHRMaterialsEmissiveStrength } = req('@gltf-transform/extensions');
const { quantize, prune, dedup } = req('@gltf-transform/functions');
const [, , src, out, mj, png, gpng] = process.argv; const M = JSON.parse(fs.readFileSync(mj));
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS); const doc = await io.read(src); const root = doc.getRoot();
const cc = doc.createExtension(KHRMaterialsClearcoat), es = doc.createExtension(KHRMaterialsEmissiveStrength);
const tex = doc.createTexture('carbon_weave').setImage(fs.readFileSync(png)).setMimeType('image/png');
const grain = doc.createTexture('trim_grain').setImage(fs.readFileSync(gpng)).setMimeType('image/png');
for (const m of root.listMaterials()) {
  const d = M[m.getName()]; if (!d) { console.log('unknown material', m.getName()); continue; }
  const c = m.getName() === 'carbon' ? [1, 1, 1] : d.c;
  m.setBaseColorFactor([...c, d.alpha ?? 1]).setMetallicFactor(d.m).setRoughnessFactor(d.r).setDoubleSided(false).setBaseColorTexture(m.getName() === 'carbon' ? tex : null);
  if (m.getName() === 'trim') m.setNormalTexture(grain).setNormalScale(.6);
  m.setAlphaMode(d.alpha ? 'BLEND' : 'OPAQUE');
  if (d.coat) m.setExtension('KHR_materials_clearcoat', cc.createClearcoat().setClearcoatFactor(d.coat).setClearcoatRoughnessFactor(d.coat_r));
  if (d.emit) { m.setEmissiveFactor(d.emit[0]); m.setExtension('KHR_materials_emissive_strength', es.createEmissiveStrength().setEmissiveStrength(d.emit[1])); }
}
for (const me of root.listMeshes()) for (const p of me.listPrimitives()) {
  if (!['carbon', 'trim'].includes(p.getMaterial()?.getName())) p.setAttribute('TEXCOORD_0', null);
  const c = p.getAttribute('COLOR_0');
  if (c) { const n = c.getCount(), a = new Uint8Array(n * 4), e = [0, 0, 0, 0]; for (let i = 0; i < n; i++) { c.getElement(i, e); for (let k = 0; k < 3; k++) a[i * 4 + k] = Math.round(Math.min(1, e[k]) * 255); a[i * 4 + 3] = 255; } c.setNormalized(false).setArray(a).setType('VEC4').setNormalized(true); }
}
// meshes go on a child node, so contract nodes keep a clean pivot (quantisation puts its scale/offset on the mesh node)
for (const n of root.listNodes()) if (n.getMesh()) { const c = doc.createNode(n.getName() + '_mesh').setMesh(n.getMesh()); n.setMesh(null).addChild(c); }
await doc.transform(prune({ keepLeaves: true, keepAttributes: true }), dedup(), quantize({ quantizePosition: 14, quantizeNormal: 12, quantizeTexcoord: 14, quantizeColor: 8, quantizationVolume: 'mesh' }));
await io.write(out, doc);
let t = 0; for (const me of root.listMeshes()) for (const p of me.listPrimitives()) t += p.getIndices().getCount() / 3;
console.log('GLB', out, 'tris', t, 'bytes', fs.statSync(out).size, 'nodes', root.listNodes().map(n => n.getName()).join(' '));
