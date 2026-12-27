// Chandigarh GT: boot, menu -> session -> loop. Everything heavy lives in its own module.
import * as THREE from 'three';
import { loadCity } from './data.js';
import { CarPhysics, GT3RS } from './physics.js';
import * as Phys from './physics.js';
import { Gfx } from './gfx/index.js';
import { WorldView } from './world/index.js';
import { CarView, CarCamera, loadGLB, contactShadow } from './car.js';
import { Cockpit } from './cockpit.js';
import { Input } from './input.js';
import { HUD } from './hud.js';
import { EngineAudio } from './audio.js';
import { Race } from './race.js';
import { Traffic } from './traffic.js';

const $ = id => document.getElementById(id), boot = $('boot'), bar = $('bar'), msg = $('bootmsg');
const progress = (p, t) => { bar.style.width = (p * 100).toFixed(1) + '%'; if (t) msg.textContent = t; };
const idle = () => new Promise(r => setTimeout(r, 0));
const START = { x: 60, z: -1105, yaw: 0 };               // Jan Marg, beside Sector 17; set exactly from the first route once the map is in
const DRY = { wet: 0, fog: .12 };
const HOUR = 15.8;                                      // always day: a warm afternoon sun, low enough for long soft shadows

const G = globalThis.__gt = { THREE, ready: false, frames: 0, errors: [] };
addEventListener('error', e => G.errors.push(String(e.message))); addEventListener('unhandledrejection', e => G.errors.push(String(e.reason)));

async function main() {
  const canvas = $('view'), phone = matchMedia('(pointer:coarse)').matches;
  let q0 = 'auto'; try { q0 = JSON.parse(localStorage.getItem('cgt.settings') || '{}').quality || 'auto'; } catch { /* private mode */ }
  const city = G.city = await loadCity('./data/', p => progress(p * .45, 'Unfolding the city map'));
  progress(.46, 'Mixing asphalt, brick and concrete'); await idle();
  const gfx = G.gfx = new Gfx(canvas, { quality: q0 === 'auto' ? undefined : q0, hour: HOUR }); await gfx.ready;
  progress(.6, 'Rolling out the GT3 RS'); await idle();
  const [hero, lod] = await Promise.all([loadGLB(phone || q0 === 'low' ? './assets/gt3rs_mid.glb' : './assets/gt3rs.glb'), loadGLB('./assets/gt3rs_lod.glb')]);
  const props = await loadGLB('./assets/props.glb').catch(() => null);
  progress(.72, 'Planting the avenues'); await idle();
  { const p = city.routes[0].points; START.x = p[40]; START.z = p[41]; START.yaw = Math.atan2(-(p[42] - p[40]), -(p[43] - p[41])); }
  const world = G.world = new WorldView(gfx, city); await world.init(p => progress(.72 + p * .26, 'Planting the avenues'), START);
  const input = G.input = new Input($('ui')), hud = G.hud = new HUD($('ui'), city), audio = G.audio = new EngineAudio(); hud.input = input; hud.audio = audio; input.enabled = false;
  const car = G.car = new CarPhysics(city, GT3RS), view = G.view = new CarView(gfx, hero, { player: true, color: '#d9dcdc', caster: lod }); gfx.scene.add(view.root);
  const cam = G.cam = new CarCamera(gfx.camera); gfx.setPlayerCar(view.root); gfx.headlights(view.root);
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let cabin = null; const cabX = { paint: view.paint.color, still: calm, sector: '' };        // the detailed cabin exists only for the cockpit camera and arrives after the menu is up
  const loadCabin = () => loadGLB('./assets/interior.glb').then(g => { const c = G.cockpit = new Cockpit(gfx, g); view.root.add(c.root); c.setVisible(false); c.warm(); cabin = c; }).catch(e => console.warn('cabin', e));
  function cabinView(s, dt) {
    const on = !!ses && cam.name === 'cockpit'; hud.setCabin(on); if (!cabin) return;
    if (on !== cabin.on) { cabin.setVisible(on); for (const n of ['body_interior', 'steering_wheel']) { const o = view.anchor(n); if (o) o.visible = !on; } gfx.camera.near = on ? .1 : .2; gfx.camera.updateProjectionMatrix(); }
    if (on) { const d = new Date(); cabX.hour = d.getHours() + d.getMinutes() / 60 + .001; cabX.sector = hud.sector; cabin.update(s, gfx.night || 0, dt, cabX); }
  }
  let bay = null, bayT = 0, offs = false, ses = null, paused = false, acc = 0, last = performance.now(), menuT = 0; const vel = new THREE.Vector3(), focus = new THREE.Vector3(), nrm = new THREE.Vector3(), hg = {};

  const resize = () => gfx.resize(innerWidth, innerHeight, devicePixelRatio || 1); addEventListener('resize', resize); resize();
  document.addEventListener('visibilitychange', () => { if (document.hidden && ses && !paused) pause(); last = performance.now(); });

  // ---- traffic models: instanced per kind
  const fleet = {}; let fleetShade = null; const Sc = new THREE.Vector3(); const M = new THREE.Matrix4(), P = new THREE.Vector3(), Qn = new THREE.Quaternion(), S1 = new THREE.Vector3(1, 1, 1), HID = new THREE.Matrix4().makeScale(0, 0, 0), UP = new THREE.Vector3(0, 1, 0), N = new THREE.Vector3(), Qy = new THREE.Quaternion(), C = new THREE.Color();
  function buildFleet(max) {
    for (const k of ['hatchback', 'sedan', 'suv', 'auto_rickshaw', 'bus', 'scooter']) {
      const src = props?.getObjectByName(k); if (!src || fleet[k]) continue; src.updateWorldMatrix(true, true); const inv = src.matrixWorld.clone().invert(), parts = [];
      src.traverse(o => { if (!o.isMesh) return; const g = o.geometry.clone().applyMatrix4(M.multiplyMatrices(inv, o.matrixWorld)), body = /paint|body/i.test(o.material.name) && !/^paint_(red|yellow|green)$/.test(o.material.name) || o.material.name === 'vehicle_paint'; let mt = o.material.clone(); if (/glass/i.test(mt.name) && gfx.mats.carGlass) mt = gfx.mats.carGlass; else gfx.adopt?.(mt); const im = new THREE.InstancedMesh(g, mt, max); im.castShadow = true; im.receiveShadow = true; im.frustumCulled = false; im.userData.body = body; for (let i = 0; i < max; i++) im.setMatrixAt(i, HID); gfx.scene.add(im); parts.push(im); });
      fleet[k] = parts;
    }
    if (!fleetShade) { fleetShade = contactShadow(1, 1, null, 160); fleetShade.material.uniforms.box.value.set(.5, .5, 1, 1); fleetShade.material.fragmentShader = 'varying vec2 v; void main(){ vec2 q=abs(v)*2.; float d=length(max(q-vec2(.50,.66),0.)/vec2(.50,.34)); gl_FragColor=vec4(0.,0.,0.,.82*pow(1.-min(d,1.),1.35)); }'; gfx.scene.add(fleetShade); }
  }
  function drawFleet(list) {
    const n = {}; let sh = 0; for (const k in fleet) n[k] = 0;
    if (list) for (const v of list) { if (v.active === false || !fleet[v.kind]) continue; const i = n[v.kind]++; N.set(v.nx || 0, v.ny ?? 1, v.nz || 0); Qn.setFromUnitVectors(UP, N).multiply(Qy.setFromAxisAngle(UP, v.yaw)); M.compose(P.set(v.x, v.y, v.z), Qn, S1); for (const p of fleet[v.kind]) { p.setMatrixAt(i, M); if (p.userData.body) p.setColorAt(i, C.set(v.colour || '#ddd')); } if (sh < 160) { M.compose(P.set(v.x + N.x * .05, v.y + N.y * .05, v.z + N.z * .05), Qn, Sc.set((v.wid || 1.7) + .9, 1, (v.len || 4) + .9)); fleetShade.setMatrixAt(sh++, M); } }
    if (fleetShade) { fleetShade.count = sh; fleetShade.visible = sh > 0; fleetShade.instanceMatrix.needsUpdate = true; }
    for (const k in fleet) for (const p of fleet[k]) { p.count = n[k]; p.visible = n[k] > 0; p.instanceMatrix.needsUpdate = true; if (p.instanceColor) p.instanceColor.needsUpdate = true; }
  }

  // ---- sessions
  function endSession() { if (!ses) return; for (const r of ses.views) r.dispose(); ses.ghostView?.dispose(); ses = null; drawFleet(null); }
  function quality(q) { const auto = !q || q === 'auto'; if (!auto) { gfx.setQuality(q); if (gfx.scale !== 1) gfx.setScale(1); } gfx.autoQuality(auto); syncQ(); }
  function meter(on) { G.fps = !!on; hud.setMeter?.(!!on); }
  function syncQ() { if (gfx.quality !== G.q) { G.q = gfx.quality; world.setQuality?.(G.q); } }
  function apply(o) { const w = o.wet || o.fog ? { wet: o.wet || 0, fog: o.fog || 0 } : DRY; if (gfx.wet !== w.wet || gfx.fog !== w.fog) gfx.setWeather(w); car.wetness = w.wet; meter(o.fps); view.setColor(o.colour?.hex || o.colour); input.configure(o); audio.setVolume(o.volume); quality(o.quality); }
  async function startSession(o) {
    endSession(); apply(o); city.prefetch(o.route ? o.route.points : [o.start?.x ?? START.x, o.start?.z ?? START.z]); audio.start?.(); const mode = o.mode;
    let pose, race = null, traffic = null; const views = [];
    if (mode === 'free') { pose = o.start || { ...START }; if (o.traffic) { traffic = new Traffic(city, phone ? Math.min(o.traffic, 22) : o.traffic); buildFleet(60); } }
    else {
      race = new Race(city, o.route, { mode: mode === 'daily' ? 'trial' : mode, laps: o.laps, opponents: o.opponents, difficulty: o.difficulty, wet: o.wet, colour: o.colour?.hex, key: o.day && 'day-' + o.day.key, physics: phone ? undefined : Phys });
      pose = race.start; for (const r of race.opponents) { const v = new CarView(gfx, lod, { color: r.colour }); gfx.scene.add(v.root); views.push(v); }
    }
    await city.preload(pose.x, pose.z, 1); await world.teleport?.(pose.x, pose.z); car.reset(pose.x, pose.z, pose.yaw || 0, 0); cam.first = true; gfx.post.hasPrev = false; audio.ignite?.();
    ses = { o, mode, race, traffic, views, raceState: null }; paused = false; last = performance.now(); hud.setRoute(o.route || null); hud.setVisible(true); input.enabled = true; input.release(); input.setTouchVisible(phone || input.touchSeen); gfx.gov.start();
  }
  function respawn(p) {
    if (!p) { if (ses.race) p = ses.race.respawn(); else { const s = car.state, r = city.nearestRoad(s.x, s.z, 600, 6); if (!r) return; const f = -Math.sin(s.yaw) * r.dx - Math.cos(s.yaw) * r.dz >= 0 || r.oneway ? 1 : -1, off = r.oneway ? 0 : r.half * .5; p = { x: r.x + r.dz * f * off, z: r.z - r.dx * f * off, yaw: Math.atan2(-r.dx * f, -r.dz * f) }; } }
    car.reset(p.x, p.z, p.yaw || 0, 0); cam.first = true; gfx.post.hasPrev = false;
  }
  const still = b => { paused = b; input.enabled = !b; input.release(); input.setTouchVisible(!b && (phone || input.touchSeen)); if (b) audio.pause(); else audio.resume(); last = performance.now(); };
  async function pause() {
    if (paused || !ses) return; still(true); hud.onSettings = o => { Object.assign(ses.o, o, { route: ses.o.route, day: ses.o.day, laps: ses.o.laps, mode: ses.o.mode, start: ses.o.start }); apply(ses.o); };
    const a = await hud.showPause({ mode: ses.mode }); still(false);
    if (a.action === 'restart') await startSession(ses.o); else if (a.action === 'start') await startSession({ ...ses.o, start: a.start }); else if (a.action === 'menu') { endSession(); menu(); }
  }
  async function openMap() { if (paused || !ses) return; still(true); const p = await hud.openMap({ pick: ses.mode === 'free' }); still(false); if (p && ses.mode === 'free') await startSession({ ...ses.o, start: p }); }
  hud.onMapTap = openMap;
  async function finish() { if (!ses?.race) return; still(true); const a = await hud.showResults(ses.raceState, { day: ses.o.day, colour: ses.o.colour?.hex }); still(false); if (a.action === 'restart') startSession(ses.o); else { endSession(); menu(); } }
  async function menu() {
    input.enabled = false; input.setTouchVisible(false); hud.setVisible(false); car.reset(START.x, START.z, START.yaw, 0); gfx.gov.driving = gfx.gov.half = false; world.teleport?.(START.x, START.z);
    hud.onPreview = c => { view.setColor(c.colour.hex); if (c.quality !== G.wantQ) { G.wantQ = c.quality; quality(c.quality); } };
    const pick = hud.showMenu({ credit: city.attribution + ' Fan-made; not affiliated with Porsche.' }); bay = null;                    // frame the car in the window that has just opened
    await startSession(await pick);
  }

  // ---- frame
  const NOIN = { throttle: 0, brake: 1, steer: 0, handbrake: 1, auto: true, abs: true, tc: 1, esc: 1 };
  function frame(dt, now) {
    const s = car.state; let inp = NOIN;
    if (ses && !paused) {
      inp = input.update(dt, s) || input.state || NOIN; if (G.autopilot) inp = { ...inp, ...G.autopilot(car, dt) };
      if (inp.pause) { pause(); return; } if (inp.camera) { gfx.post.hasPrev = false; hud.toast({ chase: 'Chase camera', far: 'Far camera', hood: 'Bonnet camera', cockpit: 'Cockpit camera' }[cam.next()]); } if (inp.map) { openMap(); return; }
      if (inp.traction) { ses.o.assists = hud.traction(); input.configure(ses.o); }
      if (inp.reset) respawn();
      const lock = ses.race && ses.raceState?.locked !== false && ses.raceState?.phase !== 'racing' && ses.raceState?.phase !== 'finished', done = ses.raceState?.phase === 'finished';
      const drive = lock ? { ...inp, throttle: 0, brake: 1, handbrake: 1, reverse: false, shiftUp: false, shiftDown: false } : done ? { ...inp, throttle: 0, brake: .5, reverse: false } : inp;
      car.step(dt, drive); if (lock) s.revs = inp.throttle;
      if (!Number.isFinite(s.x + s.y + s.vx)) respawn();
      const b = city.bounds; if (s.x < b.minX + 60 || s.x > b.maxX - 60 || s.z < b.minZ + 60 || s.z > b.maxZ - 60) { hud.toast?.('Edge of the map'); respawn(); }
      if (ses.race) {
        const st = ses.raceState = ses.race.update(dt, s); ses.race.collide(car); if (st.respawn) respawn(st.respawn);
        ses.race.opponents.forEach((r, i) => ses.views[i].update(r.state, gfx.night || 0));
        const g = ses.race.ghost; if (g && !ses.ghostView) { ses.ghostView = new CarView(gfx, lod, { color: '#ffffff' }); ses.ghostView.root.traverse(o => { if (o.isMesh) { o.castShadow = false; o.material = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: .16, depthWrite: false }); } }); gfx.scene.add(ses.ghostView.root); }
        if (ses.ghostView) { ses.ghostView.root.visible = !!g; if (g) ses.ghostView.update(g, 0); }
        for (const e of st.events) if (e.type === 'finish') { const me = ses; const show = () => { if (ses !== me) return; if (paused) setTimeout(show, 500); else finish(); }; setTimeout(show, 2600); }
        s.draft = 0; for (const r of ses.race.opponents) { const dx = r.state.x - s.x, dz = r.state.z - s.z, d = Math.hypot(dx, dz), f = (-Math.sin(s.yaw) * dx - Math.cos(s.yaw) * dz) / (d || 1); if (d < 32 && f > .97) s.draft = Math.max(s.draft, 1 - d / 32); }
      }
      if (ses.traffic) { ses.traffic.update(dt, s); hitTraffic(s); drawFleet(ses.traffic.vehicles); }
    } else if (!ses) car.step(dt, NOIN);
    city.preload(s.x, s.z, 1); if (s.speed > 25) city.preload(s.x + s.vx * 2, s.z + s.vz * 2, 0);
    view.update(s, gfx.night || 0);
    cabinView(s, dt); if (ses) cam.update(s, view, dt, city, inp.lookX || 0, calm); else {                                                  // showroom: car framed inside the menu's window
      menuT += calm ? 0 : dt; const c = gfx.camera, W = innerWidth, H = innerHeight; bayT -= dt; if (bayT <= 0 || !bay) { bayT = .25; const e = document.querySelector('.cg-menu .bay'), q = e?.getBoundingClientRect(); bay = q && q.width > 40 && q.height > 30 ? { x: q.left + q.width / 2, y: q.top + q.height / 2, w: q.width, h: q.height } : { x: W / 2, y: H / 2, w: W, h: H }; }
      const a = s.yaw + 2.72 + Math.sin(menuT * .12) * .32, f = 30, need = Math.max(2.3 / Math.tan(f * Math.PI / 360) * H / bay.h * .5, 3.05 / Math.tan(f * Math.PI / 360) * H / bay.w), d = Math.min(26, Math.max(4.6, need));
      c.up.set(0, 1, 0); c.position.set(s.x + Math.sin(a) * d, s.y + .75 + d * .075, s.z + Math.cos(a) * d); c.lookAt(s.x, s.y + .62, s.z); c.fov = f; c.setViewOffset(W, H, W / 2 - bay.x, H / 2 - bay.y, W, H); offs = true;
    }
    if (ses && offs) { gfx.camera.clearViewOffset(); offs = false; }
    vel.set(s.vx || 0, s.vy || 0, s.vz || 0); focus.set(s.x, s.y, s.z);
    world.update(gfx.camera.position, dt, vel); city.height(s.x, s.z, hg); nrm.set(-hg.dx, 1, -hg.dz); if (!world.reflection?.(gfx, focus)) gfx.setReflectionPlane(hg.y, nrm); gfx.update(dt, focus, vel);
    if (ses && !paused) {
      const rv = ses.race ? ses.race.opponents : null; audio.update(s, inp, dt, { rivals: rv, listener: { x: gfx.camera.position.x, z: gfx.camera.position.z, yaw: s.yaw, vx: s.vx, vz: s.vz }, cabin: cam.name === 'cockpit' ? 1 : 0, wet: car.wetness, race: ses.raceState, traffic: ses.traffic, city });
      hud.update(s, ses.raceState, dt, { rivals: rv, ghost: ses.race?.ghost, traffic: ses.traffic?.vehicles });
    }
    gfx.render(dt); syncQ(); G.frames++;
  }
  const body = { x: 0, y: 0, z: 0, yaw: 0, vx: 0, vz: 0, halfW: .9, halfL: 2.2, mass: 1200 }, MASS = { bus: 11000, scooter: 210, auto_rickshaw: 480, suv: 1750, sedan: 1300, hatchback: 1000 };
  function hitTraffic(s) {                                // full box collision from physics.js; the traffic car gives way
    for (const v of ses.traffic.vehicles) {
      if (v.active === false || (v.x - s.x) ** 2 + (v.z - s.z) ** 2 > 110) continue;
      Object.assign(body, { x: v.x, y: v.y, z: v.z, yaw: v.yaw, vx: -Math.sin(v.yaw) * v.speed, vz: -Math.cos(v.yaw) * v.speed, halfW: v.wid / 2, halfL: v.len / 2, mass: MASS[v.kind] || 1200 });
      const J = car.collideCars(body); if (J) { v.speed = Math.max(0, v.speed * .3); v.x = body.x; v.z = body.z; ses.traffic.hit?.(v, J); }
    }
  }
  /* pace: screens of 120 or 144 Hz get every second picture (nobody sees the rest, but the phone heats up and slows down), a phone that cannot hold the rate gets an even 30,
     the menu rests at 30 once the quality is settled, and the pause screen barely draws */
  let raf = 0, calmT = 0, mN = 0, mT = 0; const loop = now => {
    raf = requestAnimationFrame(loop); const gap = now - last; const rest = gfx.gov.rest = !ses && calmT > 15000; if (gap < (paused ? 90 : gfx.gov.half || rest ? 26 : 10)) return; calmT = ses ? 0 : calmT + gap;
    if (G.fps) { mN++; if (now - mT > 500) { hud.meter?.(Math.round(mN * 1000 / (now - mT)), gfx.quality, gfx.scale); mN = 0; mT = now; } } const dt = Math.min(.05, Math.max(.001, (now - last) / 1000)); last = now; frame(dt, now); };
  G.Phys = Phys; G.start = startSession; G.menu = menu; G.stop = () => cancelAnimationFrame(raf); G.frame = frame; G.session = () => ses; G.pause = pause; G.respawn = respawn;
  progress(1, 'Ready'); globalThis.bootOk?.(); raf = requestAnimationFrame(loop); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); boot.classList.add('done'); setTimeout(() => boot.remove(), 700); G.ready = true;
  window.claude?.hot?.snapshot?.(() => ({})); menu(); setTimeout(loadCabin, 2500);
}
main().catch(e => { console.error(e); G.errors.push(String(e?.stack || e)); if (globalThis.bootFail && /fetch|network|load|import|\b(4|5)\d\d\b/i.test(String(e)) && !/WebGL/i.test(String(e))) { bootFail(); return; } msg.textContent = /WebGL/i.test(String(e)) ? 'This browser could not start WebGL 2. Turn on hardware acceleration or try Chrome.' : 'The game could not load: ' + (e?.message || e); bar.style.background = '#1d1c1a'; });
