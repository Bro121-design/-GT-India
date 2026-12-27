// the driver's seat with the detailed cabin, as a phone shows it: evening, noon, night, and back out again
const at = `const r=near('sector17'),p=r.points,i=40; await go(p[i],p[i+1],Math.atan2(-(p[i+2]-p[i]),-(p[i+3]-p[i+1])));`;
module.exports = [{ name: 'cb-day', js: `for(let k=0;k<120&&!G.cockpit;k++) await new Promise(r=>setTimeout(r,250)); G.input.setTouchVisible(true); ${at} while(G.cam.name!=='cockpit') G.cam.next(); step(10); G.hud.resize(); step(3); return [!!G.cockpit,G.gfx.stats.triangles,G.gfx.stats.calls]` },
  { name: 'cb-night', js: `G.gfx.setTime(21,true); step(6)` }, { name: 'cb-out', js: `G.cam.next(); G.gfx.setTime(12,true); step(6); return G.errors` }];
