const boxes = `const b=q=>{const r=document.querySelector(q)?.getBoundingClientRect(); return r&&r.width?[r.left,r.top,r.right,r.bottom].map(Math.round):null}; return Object.fromEntries(['.h-gauge','.h-map','.h-race','.h-sign','.tp-steer','.tp-rail i','.tp-pedal.brake','.tp-pedal.throttle','.tp-hand','.tp-top','.tp-tilt','.tp-up','.tp-down','.tp-drs'].map(q=>[q,b(q)]))`;
module.exports = [
  { name: 'h-phone', js: `G.input.setTouchVisible(true); G.hud.resize(); step(8); G.hud.resize(); step(2);` + boxes },
  { name: 'h-phone-manual', js: `G.input.pad.dataset.gears='manual'; G.input.pad.dataset.drs='manual'; G.gfx.setTime(21,true); step(12);` + boxes },
  { name: 'h-phone-tilt', js: `G.input.pad.dataset.steer='tilt'; G.input.pad.dataset.gears='auto'; G.input.pad.dataset.drs='auto'; step(4);` + boxes },
];
