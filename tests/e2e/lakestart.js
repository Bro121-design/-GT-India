// choose "Sukhna Lake" in the real menu, press Drive, then drive: the car must leave the promenade under its own power without errors
module.exports = [
  { name: 'q0', quiet: 1, js: 'G.pause(); await new Promise(r=>setTimeout(r,300)); document.querySelector("[data-go=menu]").click(); await new Promise(r=>setTimeout(r,1200)); [...document.querySelectorAll("[data-start]")].find(b=>/Sukhna/.test(b.textContent)).click(); await new Promise(r=>setTimeout(r,200)); document.querySelector(".cg-menu .drive").click(); const t=performance.now(); while(!G.session()&&performance.now()-t<60000) await new Promise(r=>setTimeout(r,100)); G.stop();' },
  { name: 'lake-start', js: 'step(8); const s=G.car.state; return {x:Math.round(s.x),z:Math.round(s.z),yaw:+s.yaw.toFixed(2),scanned:G.gfx.lab.scanned?.length}' },
];
