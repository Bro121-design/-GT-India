// the same places with and without the scanned materials: run once with PRE=n- (site) and once with PRE=o- on a build whose index.json is {}
const P = process.env.PRE || 'n-', at = (r, i) => `const r=near('${r}'); const p=r.points; const i=${i}; await go(p[i],p[i+1],Math.atan2(-(p[i+2]-p[i]),-(p[i+3]-p[i+1]))); G.hud.setVisible(false);`;
module.exports = [
  { name: P + 'road', js: at('sector17', 40) + 'step(6); return [G.gfx.lab.scanned, G.gfx.stats.triangles]' },
  { name: P + 'ground', js: 'look(-3.2,1.1,2.2,-1,0,-5,55)' },
  { name: P + 'verge', js: 'look(-6.5,1.5,0,-14,.6,-8,55)' },
  { name: P + 'capitol', js: `const L=G.city.landmarks||[]; await go(1957,-3040,0); step(4); look(0,3,14,0,9,-60,55)` },
  { name: P + 'shops', js: `await go(-10,-1000,1.2); step(4); look(0,2.2,6,0,3,-30,60)` },
];
