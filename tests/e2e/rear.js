const at = `const r=near('sector17'); const p=r.points; const i=40; await go(p[i],p[i+1],Math.atan2(-(p[i+2]-p[i]),-(p[i+3]-p[i+1]))); document.querySelector('.cg-hud').hidden=true;`;
module.exports = [
  { name: 'r0', quiet: 1, js: at + `G.gfx.setTime(17.1,true); step(6);` },
  { name: 'r-chase', js: 'G.cam.mode=0;G.cam.first=true;step(4)' }, { name: 'r-low', js: 'look(-1.5,.55,4.6,0,.45,1,42)' }, { name: 'r-side', js: 'look(-6,.9,.4,0,.5,0,40)' },
  { name: 'r-noon', js: 'G.gfx.setTime(12.5,true); step(3); look(-2.6,1.5,5.6,0,.5,0,40)' },
];
