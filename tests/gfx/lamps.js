// steps for tests/e2e/probe.cjs: lamp bloom by day, AO buffer in the real city, night view without HUD-relevant changes
const at = `const r=near('sector17'); const p=r.points; const i=40; await go(p[i],p[i+1],Math.atan2(-(p[i+2]-p[i]),-(p[i+3]-p[i+1])));`;
module.exports = [
  { name: 'g0', quiet: 1, js: at + `step(4); return {q:G.gfx.quality, night:G.gfx.night}` },
  { name: 'g-ao', js: 'G.gfx.debug=1; step(4)' },
  { name: 'g-dayfront', js: 'G.gfx.debug=0; if(G.gfx._hl){} look(2.6,1.1,-6.2,0,.55,0,38)' },
  { name: 'g-dayrear', js: 'look(-2.2,1.2,6.5,0,.7,0,34)' },
  { name: 'g-nightchase', js: 'G.gfx.setTime(21,true); step(4)' },
  { name: 'g-nightfront', js: 'look(2.6,1.1,-6.2,0,.55,0,38)' },
];
