const at = `const r=near('sector17'); const p=r.points; const i=40; await go(p[i],p[i+1],Math.atan2(-(p[i+2]-p[i]),-(p[i+3]-p[i+1]))); document.querySelector('.cg-hud').hidden=true;`;
module.exports = [
  { name: 'l0', quiet: 1, js: at + `G.gfx.setTime(17.1,true); step(4);` },
  { name: 'l-day-front', js: 'look(1.9,.95,-4.6,.15,.55,-1.2,40)' }, { name: 'l-day-lamp', js: 'look(1.25,.85,-3.4,.66,.62,-1.9,34)' }, { name: 'l-day-rear', js: 'look(-1.9,1.1,5,0,.7,1,40)' },
  { name: 'l1', quiet: 1, js: 'G.gfx.setTime(21,true); step(20);' },
  { name: 'l-night-front', js: 'look(1.9,.95,-6.6,.15,.55,-1.2,34)' }, { name: 'l-night-rear', js: 'look(-1.5,1.1,4.4,0,.7,1,42)' }, { name: 'l-night-drive', js: 'G.cam.mode=0;G.cam.first=true;step(3)' },
  { name: 'l-night-brake', js: `for(let i=0;i<25;i++) G.view.update({...G.car.state,brake:1},1); look(-1.9,1.1,5,0,.7,1,40)` },
];
