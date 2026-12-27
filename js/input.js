// Keyboard, gamepad, touch and tilt, merged into one input object for CarPhysics.step().
//   const input = new Input(document.getElementById('ui')); each frame: const inp = input.update(dt, car.state);
// Held values: throttle, brake, steer (+ = right), handbrake, drs, lookX. True for one frame only: shiftUp, shiftDown, camera, pause, reset, map.
const clamp = (v, a, b) => v < a ? a : v > b ? b : v, lerp = (a, b, t) => a + (b - a) * t;
const curve = (v, p) => Math.sign(v) * Math.pow(Math.abs(v), p);
const KEYS = { KeyW: 'up', ArrowUp: 'up', KeyS: 'down', ArrowDown: 'down', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', Space: 'hand' };
const HITS = { KeyE: 'shiftUp', ShiftLeft: 'shiftUp', ShiftRight: 'shiftUp', KeyQ: 'shiftDown', ControlLeft: 'shiftDown', ControlRight: 'shiftDown', KeyC: 'camera', KeyR: 'reset', Escape: 'pause', KeyP: 'pause', KeyF: 'drsKey', KeyM: 'map', KeyT: 'traction' };
const PAD = { 0: null, 1: 'drsKey', 2: 'shiftDown', 3: 'camera', 4: 'shiftDown', 5: 'shiftUp', 8: 'map', 9: 'pause', 14: 'traction', 12: 'shiftUp', 13: 'shiftDown', 15: 'reset' };
const ICON = {                                                   // 24 px line drawings
  camera: '<path d="M3 7h4l2-3h6l2 3h4v13H3z"/><circle cx="12" cy="13" r="4"/>', pause: '<path d="M8 4v16M16 4v16" stroke-width="4"/>', reset: '<path d="M5 9a8 8 0 1 1-1 6"/><path d="M4 3v6h6"/>',
  hand: '<circle cx="12" cy="12" r="6"/><path d="M4 5a11 11 0 0 0 0 14M20 5a11 11 0 0 1 0 14M12 9v4M12 15v.5"/>', plus: '<path d="M12 5v14M5 12h14" stroke-width="3"/>', minus: '<path d="M5 12h14" stroke-width="3"/>', drs: '<path d="M3 17h18M4 9l16-4M6 17V9M18 17V6"/>'
};
const svg = k => `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[k]}</svg>`;

export class Input {
  /* el: the page's UI root (<div id="ui">). A canvas also works: the touch layer then goes into its parent. */
  constructor(el) {
    this.el = el || document.getElementById('ui') || document.body; this.enabled = true; this.source = 'keyboard'; this.held = {}; this.hits = {}; this.ks = 0; this.kt = 0; this.kb = 0; this.drsOn = false; this.look = 0; this.padPrev = [];
    this.opt = { transmission: 'auto', touchSteer: 'slider', drsAuto: true, vibration: true, sensitivity: 1 }; this.assists = { tc: 1, abs: true, esc: 1, steerAssist: 1 };
    this.t = { steer: 0, throttle: 0, brake: 0, hand: 0 }; this.tilt = { state: 'off', why: '', frame: '', on: false, lost: false, available: null, roll: 0, pitch: 0, zero: null, wait: 0, steer: 0, pos: 0, deg: 0, gas: 0, brk: 0, pedals: false, sens: 1, sign: 0, got: 0, quiet: 0 };
    this.out = { throttle: 0, brake: 0, steer: 0, handbrake: 0, shiftUp: false, shiftDown: false, reverse: undefined, auto: true, tc: 1, abs: true, esc: 1, drs: false, steerAssist: 1, camera: false, pause: false, reset: false, map: false, traction: false, lookX: 0 };
    this._off = []; const on = (t, e, f, o) => { t.addEventListener(e, f, o); this._off.push(() => t.removeEventListener(e, f, o)); };
    on(window, 'keydown', e => this._key(e, true)); on(window, 'keyup', e => this._key(e, false)); on(window, 'blur', () => this.release()); on(document, 'visibilitychange', () => { if (document.hidden) { this.release(); if (this.enabled) this.hits.pause = true; } });
    on(window, 'gamepaddisconnected', () => { if (this.source === 'gamepad' && this.enabled) this.hits.pause = true; });
    this._touch(on); const turned = () => { this.tilt.zero = null; this.tilt.wait = .4; this.tilt.last = 0; }; on(window, 'orientationchange', turned); if (screen.orientation?.addEventListener) on(screen.orientation, 'change', turned); this._frame(); this.touchSeen = matchMedia('(pointer: coarse)').matches; this.setTouchVisible(this.touchSeen);
    on(window, 'pointerdown', e => { if (e.pointerType === 'touch' && !this.touchSeen) { this.touchSeen = true; this.setTouchVisible(true); } }, true);
  }
  /* takes the object HUD.showMenu() resolves with */
  configure(c) {
    const a = c.assists || {}, tb = this.pad.querySelector('.tp-tc'); tb.setAttribute('aria-pressed', +(a.tc ?? 1) > 0); this.assists = { tc: +(a.tc ?? 1), abs: a.abs !== false, esc: +(a.esc ?? 1), steerAssist: +(a.steerAssist ?? 1) };
    const T = this.tilt, was = this.opt.touchSteer; Object.assign(this.opt, { transmission: c.transmission || 'auto', drsAuto: c.drsAuto !== false, vibration: c.vibration !== false, touchSteer: c.touchSteer || 'slider', sensitivity: c.sensitivity || 1 }); T.sens = c.tiltSens || 1; T.pedals = !!c.tiltPedals; this.drsOn = false;
    if (this.opt.touchSteer === 'tilt') { if (was !== 'tilt') T.zero = null; this._listen(); } else if (T.state !== 'asking') this._deaf('off'); T.on = this.opt.touchSteer === 'tilt' && T.state === 'live'; this._layout(); return this;
  }
  setTouchVisible(b) { this.touchVisible = !!b; this.pad.hidden = !b; this.pad.parentElement.dataset.touch = b ? '1' : '0'; if (!b) this._clearTouch(); }
  release() { this.held = {}; this.hits = {}; this._clearTouch(); this.tilt.zero = null; this.tilt.wait = .35; }   // also re-centres the tilt steering: the phone is seldom held as before
  dispose() { this._off.forEach(f => f()); this.pad.remove(); this._deaf('off'); }

  _key(e, down) {
    if (!this.enabled || e.altKey || e.metaKey || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target?.tagName || '')) { if (!down && KEYS[e.code]) this.held[KEYS[e.code]] = false; return; }
    // Ctrl+W closes the tab in every browser, so Ctrl is not a gear key while W is held
    if (e.ctrlKey && !/^Control/.test(e.code) && down && !KEYS[e.code]) return;
    const k = KEYS[e.code], h = HITS[e.code]; if (!k && !h) return; e.preventDefault(); if (k) this.held[k] = down; else if (down && !e.repeat) this.hits[h] = true; if (down) this.source = 'keyboard';
  }

  /* ---------------------------------------------------------------- touch */
  _touch(on) {
    const p = this.pad = document.createElement('div'); p.className = 'cg-touch'; p.hidden = true;
    p.innerHTML = `<div class="tp-steer" aria-label="Steering"><div class="tp-rail"><i></i><b></b></div><div class="tp-wheel"><svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="43"/><path d="M8 46h84M50 50v42"/><circle cx="50" cy="50" r="9" class="hub"/></svg></div></div><div class="tp-tilt" aria-hidden="true"><b></b></div>
      <div class="tp-pedals"><div class="tp-pedal brake" aria-label="Brake"><i></i><span>Brake</span></div><div class="tp-pedal throttle" aria-label="Throttle"><i></i><span>Gas</span></div></div>
      <button class="tp-btn tp-hand" data-hold="hand" aria-label="Handbrake">${svg('hand')}</button><button class="tp-btn tp-drs" data-hit="drsKey" aria-label="DRS"><span>DRS</span></button>
      <button class="tp-btn tp-down" data-hit="shiftDown" aria-label="Gear down">${svg('minus')}</button><button class="tp-btn tp-up" data-hit="shiftUp" aria-label="Gear up">${svg('plus')}</button>
      <div class="tp-top"><button class="tp-btn tp-tc" data-hit="traction" aria-label="Traction control" aria-pressed="true"><span>TC<i></i></span></button><button class="tp-btn" data-hit="reset" aria-label="Back to the road">${svg('reset')}</button><button class="tp-btn" data-hit="camera" aria-label="Change camera">${svg('camera')}</button><button class="tp-btn" data-hit="pause" aria-label="Pause">${svg('pause')}</button></div>`;
    (this.el.tagName === 'CANVAS' ? this.el.parentElement : this.el).appendChild(p); const q = s => p.querySelector(s); this.ui = { steer: q('.tp-steer'), rail: q('.tp-rail'), knob: q('.tp-rail b'), wheel: q('.tp-wheel'), wsvg: q('.tp-wheel svg'), lvl: q('.tp-tilt b'), ped: q('.tp-pedals'), brake: q('.brake'), thr: q('.throttle'), bi: q('.brake i'), ti: q('.throttle i') };
    // no scrolling, pinch zoom, double-tap zoom or long-press menu while driving
    on(p, 'touchstart', e => e.preventDefault(), { passive: false }); on(p, 'touchmove', e => e.preventDefault(), { passive: false }); on(p, 'contextmenu', e => e.preventDefault()); on(p, 'selectstart', e => e.preventDefault()); on(document, 'gesturestart', e => e.preventDefault(), { passive: false });
    const U = this.ui, S = this.sp = { id: null, x0: 0, a0: 0, v0: 0 }; const mark = () => { this.source = this.tilt.on ? 'tilt' : 'touch'; };
    const angle = e => { const r = U.wheel.getBoundingClientRect(); return Math.atan2(e.clientY - r.top - r.height / 2, e.clientX - r.left - r.width / 2); };
    on(U.steer, 'pointerdown', e => {
      if (S.id !== null || this.tilt.on) return; S.id = e.pointerId; grab(U.steer, e); mark(); const r = U.steer.getBoundingClientRect(); S.w = clamp(r.width * .3, 58, 100);
      if (this.opt.touchSteer === 'wheel') { S.a0 = angle(e); S.v0 = 0; S.a = 0; } else { S.x0 = clamp(e.clientX, r.left + S.w * .8, r.right - S.w * .55); U.rail.style.transform = `translate(${S.x0 - r.left}px,${clamp(e.clientY - r.top, 34, r.height - 34)}px)`; U.rail.style.setProperty('--w', S.w + 'px'); U.steer.classList.add('on'); this._steerTo((e.clientX - S.x0) / S.w); }
    });
    on(U.steer, 'pointermove', e => {
      if (e.pointerId !== S.id) return;
      if (this.opt.touchSteer === 'wheel') { let d = angle(e) - S.a0; d = Math.atan2(Math.sin(d), Math.cos(d)); S.a0 += d; S.a = clamp(S.a + d, -2.1, 2.1); this._steerTo(S.a / 1.9); }
      else { let d = (e.clientX - S.x0) / S.w; if (Math.abs(d) > 1.25) { S.x0 = e.clientX - Math.sign(d) * 1.25 * S.w; d = Math.sign(d) * 1.25; } this._steerTo(d); }
    });
    const up = e => { if (e.pointerId === S.id) { S.id = null; this.t.steer = 0; U.steer.classList.remove('on'); this._knob(0); } }; for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) on(U.steer, n, up);
    // pedals: one thumb can slide between them, two thumbs can press both. Higher on the pedal = more travel
    const P = this.pp = new Map(), ped = e => { const r = U.ped.getBoundingClientRect(), b = U.brake.getBoundingClientRect(), th = U.thr.getBoundingClientRect(), k = e.clientX < (b.right + th.left) / 2 ? 'brake' : 'throttle'; P.set(e.pointerId, { k, v: clamp(.3 + ((k === 'brake' ? b : th).bottom - e.clientY) / r.height * 1.05, .3, 1) }); this._pedals(); };
    on(U.ped, 'pointerdown', e => { grab(U.ped, e); mark(); ped(e); }); on(U.ped, 'pointermove', e => { if (P.has(e.pointerId)) ped(e); }); for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) on(U.ped, n, e => { if (P.delete(e.pointerId)) this._pedals(); });
    for (const b of p.querySelectorAll('button')) {
      on(b, 'pointerdown', e => { e.preventDefault(); grab(b, e); b.classList.add('on'); mark(); if (b.dataset.hit) this.hits[b.dataset.hit] = true; else this.t.hand = 1; if (this.opt.vibration) buzz(8); });
      for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) on(b, n, () => { b.classList.remove('on'); if (b.dataset.hold) this.t.hand = 0; });
      on(b, 'keydown', e => { if (e.code === 'Enter' && b.dataset.hit) this.hits[b.dataset.hit] = true; }); b.tabIndex = -1;
    }
    this._layout();
  }
  _steerTo(d) { d = clamp(d, -1, 1); const z = .04; d = Math.abs(d) < z ? 0 : (d - Math.sign(d) * z) / (1 - z); this.t.steer = curve(d, 1.35); this._knob(d); }
  _knob(d) { const U = this.ui; if (this.opt.touchSteer === 'wheel') U.wsvg.style.transform = `rotate(${d * 108}deg)`; else U.knob.style.transform = `translate(-50%,-50%) translateX(calc(var(--w,70px) * ${d}))`; }
  _pedals() { let b = 0, t = 0; for (const p of this.pp.values()) if (p.k === 'brake') b = Math.max(b, p.v); else t = Math.max(t, p.v); this.t.brake = b; this.t.throttle = t; this.ui.bi.style.transform = `scaleY(${b})`; this.ui.ti.style.transform = `scaleY(${t})`; this.fa = t; this.fb = b; }
  _clearTouch() { this.t.steer = this.t.throttle = this.t.brake = this.t.hand = 0; if (!this.ui) return; this.sp.id = null; this.pp.clear(); this._pedals(); this._knob(0); this.ui.steer.classList.remove('on'); }
  _layout() { if (!this.pad) return; const d = this.pad.dataset; d.steer = this.tilt.on ? 'tilt' : this.opt.touchSteer === 'tilt' ? 'slider' : this.opt.touchSteer; d.gears = this.opt.transmission; d.drs = this.opt.drsAuto ? 'auto' : 'manual'; this._knob(0); }

  /* ---------------------------------------------------------------- motion steering: only ever an option, touch steering never depends on it.
     tilt.state: 'off' | 'asking' | 'wait' (listening, nothing heard yet) | 'live' | 'none' (then tilt.why is 'denied' or 'none'). tilt.frame: what the page's host says, '' when it has no say */
  async _frame() {                                                // an embedding page may have to pass the sensor on
    if (!globalThis.claude?.use) return; const T = this.tilt; T.frame = 'asking'; const f = Promise.race([globalThis.claude.use('permissions'), new Promise(r => setTimeout(r, 5000))]).catch(() => null);
    this._perm = f.then(async p => { if (!p) { T.frame = ''; return null; } try { T.frame = String(await p.state?.('motion') || ''); } catch { T.frame = ''; } return p; }); await this._perm;
  }
  /* Call straight from a tap, with nothing awaited before it: iOS only asks then. Resolves true once data flows, false when refused or silent for a second.
     Allowing motion in an embedding page can reload it, so save the player's choice first. */
  requestTilt() {
    const T = this.tilt, D = globalThis.DeviceMotionEvent; if (T.state === 'live') return Promise.resolve(true); if (this._job) return this._job;
    const ask = () => { try { return Promise.resolve(D.requestPermission ? D.requestPermission() : 'granted'); } catch (e) { return Promise.reject(e); } }, no = why => { this._deaf('none'); T.why = why; T.available = false; T.on = false; this._layout(); return false; };
    const run = async () => {
      if (!D) return no('none'); let a; if (!T.frame || T.frame === 'granted') a = ask(); else {
        const p = await this._perm; if (p && T.frame !== 'granted') { if (T.frame === 'unavailable') return no('none'); try { await p.request?.(['motion']); T.frame = String(await p.state?.('motion') || ''); } catch { return no('denied'); } if (T.frame === 'unavailable') return no('none'); if (T.frame && T.frame !== 'granted') return no('denied'); } a = ask();
      }
      let yes = false, why = 'none'; try { yes = await a === 'granted'; if (!yes) why = 'denied'; } catch { /* no tap behind this call, or the frame has no sensor */ }
      this._listen(); T.got = 0; for (let i = 0; i < (yes ? 34 : 8) && T.got < 2; i++) await new Promise(r => setTimeout(r, 90));   // three seconds in many short waits: some phones need a while to wake the sensor. Data has the last word over the answer
      return T.got < 2 ? no(why) : true;
    }; T.state = 'asking'; T.why = ''; return this._job = run().finally(() => { this._job = null; });
  }
  /* the way the phone is held now becomes straight ahead. False if there is no data yet */
  calibrateTilt() { const T = this.tilt; if (T.state !== 'live') return false; T.zero = { roll: T.sroll, pitch: T.spitch }; this._aim(); return true; }
  _listen() {
    if (this._motion) return; const T = this.tilt; if (T.state !== 'asking') T.state = 'wait'; T.got = 0; T.last = 0; let n = 0, raw = null;
    // Android reports the reaction to gravity (up), iOS gravity itself (down). Orientation angles mean the same on both, so they settle the sign; until then go by the platform
    if (!T.sign) T.sign = /iP(hone|ad|od)/.test(navigator.userAgent) || /Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1 ? -1 : 1;
    this._orient = e => {
      if (e.beta == null || e.gamma == null) return; const b = e.beta * Math.PI / 180, c = e.gamma * Math.PI / 180, ux = -Math.cos(b) * Math.sin(c), uy = Math.sin(b), uz = Math.cos(b) * Math.cos(c);   // which way is up, worked out from the angles
      if (!raw) { if (performance.now() - t0 > 700) feed(ux, uy, uz); return; } if (settled) return;           // phones that send angles but no acceleration can steer with the angles
      const d = (raw.x * ux + raw.y * uy + raw.z * uz) / Math.hypot(raw.x, raw.y, raw.z); if (Math.abs(d) < .7) return; n = Math.sign(d) === Math.sign(n) ? n + Math.sign(d) : Math.sign(d); if (Math.abs(n) > 4) { settled = true; if (T.sign !== Math.sign(n)) { T.sign = Math.sign(n); T.last = 0; T.zero = null; T.wait = .2; } }
    };
    this._motion = e => { const g = e.accelerationIncludingGravity; if (!g || g.x == null || g.y == null || g.z == null) return; const m = Math.hypot(g.x, g.y, g.z) * T.sign; if (Math.abs(m) < 3) return; raw = g; feed(g.x / m, g.y / m, g.z / m); };
    const t0 = performance.now(); let settled = false; const feed = (gx, gy, z) => {
      const an = (screen.orientation?.angle ?? window.orientation ?? 0) * Math.PI / 180, co = Math.cos(an), si = Math.sin(an), x = gx * co - gy * si, y = gx * si + gy * co;   // which way is up, in screen axes: x right, y to the top edge, z to the player
      const f = clamp(y * 2.5, 0, 1) * .5, roll = Math.asin(clamp(-x, -1, 1)) * (1 - f) + Math.atan2(-x, y) * f, w = clamp(y * 1.5, 0, 1) * .5, pitch = Math.atan2(z, y) * (1 - w) + Math.atan2(z, Math.hypot(x, y)) * w;   // roll: half way between turning the phone like a wheel and dipping one end, as hands do both. pitch: 0 upright, 90 degrees flat on a table
      const now = performance.now() / 1000, dt = now - T.last; if (!T.last || dt > .5) { T.roll = T.sroll = roll; T.pitch = T.spitch = pitch; } else { const k = 1 - Math.exp(-dt / .065), q = 1 - Math.exp(-dt / .25); T.roll += (roll - T.roll) * k; T.pitch += (pitch - T.pitch) * k; T.sroll += (roll - T.sroll) * q; T.spitch += (pitch - T.spitch) * q; }
      if (!T.zero && (T.wait -= T.last ? Math.min(dt, .1) : 0) <= 0 && T.got > 0) T.zero = { roll: T.sroll, pitch: T.spitch }; T.last = now; T.quiet = 0; if (++T.got >= 2 && T.state !== 'live') { T.state = 'live'; T.available = true; T.why = ''; T.on = this.opt.touchSteer === 'tilt'; this._layout(); } this._aim();
    }; addEventListener('devicemotion', this._motion); addEventListener('deviceorientation', this._orient);
  }
  _deaf(state) { if (this._motion) { removeEventListener('devicemotion', this._motion); removeEventListener('deviceorientation', this._orient); this._motion = this._orient = null; } this.tilt.state = state; this.tilt.zero = null; this._aim(); }
  _aim() {                                                        // angles to controls: 27 degrees to full lock at normal sensitivity; pedals start 6 degrees from the neutral pitch and are full 16 further on
    const T = this.tilt, Z = T.zero, d = 180 / Math.PI; if (!Z) { T.steer = T.pos = T.deg = T.gas = T.brk = 0; return; } const full = 27 / T.sens, a = (T.roll - Z.roll) * d * (1 + .08 * Math.sin(2 * clamp(Z.pitch, 0, Math.PI / 2))), z = 1.2, l = (T.pitch - Z.pitch) * d;
    T.deg = a; T.pos = clamp(a / full, -1, 1); T.steer = Math.abs(a) < z ? 0 : curve(clamp((a - Math.sign(a) * z) / (full - z), -1, 1), 1.2); T.gas = clamp((l - 6) / 16, 0, 1); T.brk = clamp((-l - 6) / 16, 0, 1);
  }
  _awake() {                                                      // no finger on the glass while the phone itself is the pedals: keep the screen on
    if (this._wl || !navigator.wakeLock) return; this._wl = true; navigator.wakeLock.request('screen').then(w => w.addEventListener('release', () => { this._wl = null; })).catch(() => { /* not allowed here: do not ask again */ });
  }

  /* ---------------------------------------------------------------- per frame. car: the physics state (speed for the steering rates, impact for rumble) */
  update(dt, car) {
    const o = this.out, H = this.hits, h = this.held, t = this.t, v = car ? Math.abs(car.speed || 0) : 0; dt = Math.min(dt, .1);
    const pad = this._gamepad(H); this.hits = {};
    for (const k of ['shiftUp', 'shiftDown', 'camera', 'pause', 'reset', 'map', 'traction']) o[k] = !!H[k] && this.enabled;
    if (!this.enabled) { this.ks = this.kt = this.kb = 0; o.throttle = o.brake = o.steer = o.handbrake = o.lookX = 0; o.drs = false; return o; }
    // keys: steering builds more slowly at speed, returns faster than it builds. CarPhysics.maxSteer() already limits the lock for the speed
    const tg = (h.right ? 1 : 0) - (h.left ? 1 : 0), q = clamp(v / 70, 0, 1), up = lerp(4.6, 2.1, q) * this.opt.sensitivity, back = lerp(7.5, 5, q), r = tg === 0 ? back : Math.sign(tg) !== Math.sign(this.ks) && this.ks ? back + up : up;
    this.ks += clamp(tg - this.ks, -r * dt, r * dt); this.kt += clamp((h.up ? 1 : 0) - this.kt, -9 * dt, 5.5 * dt); this.kb += clamp((h.down ? 1 : 0) - this.kb, -10 * dt, 6 * dt);
    let steer = this.ks, thr = this.kt, brk = this.kb, hand = h.hand ? 1 : 0;
    if (this.touchVisible) {
      const T = this.tilt; if (T.on) {
        if ((T.quiet += dt) > 4) { T.lost = true; this._deaf('none'); T.why = 'none'; T.on = false; this._layout(); } steer += T.steer; if (Math.abs(T.steer) > .1) this.source = 'tilt'; if (this.lp !== T.pos) { this.lp = T.pos; this.ui.lvl.style.setProperty('--p', T.pos.toFixed(3)); }
        if (T.pedals) { this._awake(); const own = this.pp.size > 0, a = own ? t.throttle : T.gas, b = own ? t.brake : T.brk; thr = Math.max(thr, a); brk = Math.max(brk, b); if (!own && (Math.abs(a - (this.fa || 0)) > .01 || Math.abs(b - (this.fb || 0)) > .01)) { this.fa = a; this.fb = b; this.ui.ti.style.transform = `scaleY(${a.toFixed(3)})`; this.ui.bi.style.transform = `scaleY(${b.toFixed(3)})`; } }
      } else { const s = t.steer; this.ts = (this.ts || 0) + (s - (this.ts || 0)) * (1 - Math.exp(-dt * lerp(24, 12, q))); if (Math.abs(this.ts) < .002 && !s) this.ts = 0; steer += this.ts * Math.min(1.15, this.opt.sensitivity); }
      thr = Math.max(thr, t.throttle); brk = Math.max(brk, t.brake); hand = Math.max(hand, t.hand);
    }
    if (pad) { steer += pad.steer * this.opt.sensitivity; thr = Math.max(thr, pad.thr); brk = Math.max(brk, pad.brk); hand = Math.max(hand, pad.hand); }
    o.steer = clamp(steer, -1, 1); o.throttle = clamp(thr, 0, 1); o.brake = clamp(brk, 0, 1); o.handbrake = hand; o.lookX = pad ? pad.look : 0;
    if (H.drsKey) this.drsOn = !this.drsOn; if (o.brake > .08) this.drsOn = false; const fast = v > 27 && o.throttle > .9 && Math.abs(o.steer) < .14 && o.brake < .02; this.dT = fast ? (this.dT || 0) + dt : 0; o.drs = this.drsOn || this.opt.drsAuto && this.dT > .35;
    o.reverse = undefined; o.auto = this.opt.transmission !== 'manual'; Object.assign(o, this.assists); if (car) this._feel(car, dt); return o;
  }
  _gamepad(H) {
    let g = null; try { for (const p of navigator.getGamepads ? navigator.getGamepads() : []) if (p && p.connected && p.axes.length >= 2) { g = p; if (p.mapping === 'standard') break; } } catch { return null; } this.gp = g; if (!g) return null;
    const dz = (v, z) => Math.abs(v) < z ? 0 : (v - Math.sign(v) * z) / (1 - z), B = i => g.buttons[i] ? g.buttons[i].value || +g.buttons[i].pressed : 0;
    for (let i = 0; i < g.buttons.length; i++) { const d = g.buttons[i].pressed; if (d && !this.padPrev[i] && PAD[i]) H[PAD[i]] = true; this.padPrev[i] = d; if (d) this.source = 'gamepad'; }
    const s = dz(g.axes[0], .09); if (Math.abs(s) > .2) this.source = 'gamepad'; return { steer: curve(s, 1.6), thr: dz(B(7), .03), brk: dz(B(6), .03), hand: B(0) > .5 ? 1 : 0, look: dz(g.axes[2] || 0, .15) };
  }
  _feel(car, dt) {                                                // knocks, kerbs and lock-ups in the hands
    this.rt = Math.max(0, (this.rt || 0) - dt); if (!this.opt.vibration || this.rt > 0) { this.li = car.impact || 0; return; } const im = car.impact || 0, W = car.wheels || []; let rough = 0; for (const w of W) if (w.contact && w.surface >= 1) rough += .25;
    if (im > (this.li || 0) + 900) { const k = clamp(im / 14000, .25, 1); this.rumble(k, k * .7, 90 + 160 * k); this.rt = .25; } else if (this.source === 'gamepad' && car.speed > 4 && (rough > .2 || car.slide > .5 || car.absActive || car.limiter)) { this.rumble(rough * .35, car.limiter ? .5 : clamp(rough * .3 + (car.slide || 0) * .4 + (car.absActive ? .4 : 0), 0, .8), 70); this.rt = .06; } this.li = im;
  }
  rumble(strong, weak, ms) { if (this.source === 'gamepad') { try { this.gp?.vibrationActuator?.playEffect?.('dual-rumble', { duration: ms, strongMagnitude: clamp(strong, 0, 1), weakMagnitude: clamp(weak, 0, 1) })?.catch?.(() => {}); } catch { /* unsupported */ } } else if (this.source === 'touch' || this.source === 'tilt') buzz(Math.round(Math.min(ms, 60))); }
}
const buzz = ms => { try { navigator.vibrate?.(ms); } catch { /* unsupported */ } };
const grab = (el, e) => { try { el.setPointerCapture(e.pointerId); } catch { /* synthetic pointer in tests */ } };
