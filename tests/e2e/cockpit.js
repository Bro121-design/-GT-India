const at = `const r=near('sector17'); const p=r.points; const i=40; await go(p[i],p[i+1],Math.atan2(-(p[i+2]-p[i]),-(p[i+3]-p[i+1])));`;
module.exports = [
  { name: 'c-chase', js: at + `G.gfx.setTime(17.1,true); step(6); return G.gfx.stats` },
  { name: 'c-side', js: 'look(-4.6,1.2,3.6,0,.5,0,40)' },
  { name: 'c-cockpit', js: `G.cam.mode=3; G.cam.first=true; G.gfx.post.hasPrev=false; for(let k=0;k<5;k++){ const s=G.car.state; s.vx=-Math.sin(s.yaw)*30; s.vz=-Math.cos(s.yaw)*30; G.frame(1/60); }` },
];
