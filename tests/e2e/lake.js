// Sukhna Lake: views from the road beside it, the promenade and the air
const cam = (x, y, z, tx, ty, tz, f) => `{ const C=G.gfx.camera; G.hud.setVisible(false); C.clearViewOffset(); C.fov=${f}; C.position.set(${x},${y},${z}); C.up.set(0,1,0); C.lookAt(${tx},${ty},${tz}); C.updateProjectionMatrix(); C.updateMatrixWorld(); const v=C.position.clone().set(0,0,0); for(let k=0;k<2;k++){ G.world.reflection?.(G.gfx); G.gfx.update(1/60,G.view.root.position,v); G.gfx.render(1/60); } }`;
const all = {
  a: { name: 'lk-road', js: `const s=G.hud.starts().find(s=>s.label==='Sukhna Lake'); await go(s.x,s.z,s.yaw); step(6);` },
  b: { name: 'lk-shore', js: `await go(2989,-1171,2.84); step(3); ` + cam(2948, 15.5, -1300, 4300, 24, -1750, 58) },
  c: { name: 'lk-air', js: `await go(2989,-1171,2.84); step(3); ` + cam(2560, 190, -500, 3900, 0, -1150, 60) },
};
module.exports = [all[process.env.V || 'a']];
