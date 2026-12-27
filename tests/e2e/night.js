const at = `const r=near('sector17'); const p=r.points; const i=40; await go(p[i],p[i+1],Math.atan2(-(p[i+2]-p[i]),-(p[i+3]-p[i+1])));`;
module.exports = [
  { name: 'n0', quiet: 1, js: at + `G.gfx.setTime(21,true); step(4); return {night:G.gfx.night, lamps:[...G.gfx.lampPool.batches.values()].reduce((a,b)=>a+b.p.length/3,0), pool:G.gfx.lampPool.poolN, near:G.gfx.lampPool.near.slice(0,4).map(e=>Math.sqrt(e.d).toFixed(0)), exp:G.gfx.sky.exposure}` },
  { name: 'n-chase', js: 'step(4)' },
  { name: 'n-front', js: 'look(2.6,1.1,-6.2,0,.55,0,38)' },
  { name: 'n-rear', js: 'look(-2.2,1.2,6.5,0,.7,0,34)' },
  { name: 'n-brake', js: `const v=G.view, st={...G.car.state, brake:1, speed:10}; for(let i=0;i<20;i++) v.update(st,1); look(-2.2,1.2,6.5,0,.7,0,34)` },
];
