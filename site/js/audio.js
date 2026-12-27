// All sound is synthesised here: no files. The engine is an AudioWorklet (audio-worklet.js), with an oscillator fallback.
const clamp = (v, a, b) => v < a ? a : v > b ? b : v, sst = (a, b, v) => { v = clamp((v - a) / (b - a), 0, 1); return v * v * (3 - 2 * v); }, TAU = Math.PI * 2, C = 343;

class EngineVoice {                                               // one flat six: worklet, or three crossfaded wavetables
  constructor(ctx, out, worklet, seed) {
    this.ctx = ctx; this.pan = ctx.createStereoPanner ? ctx.createStereoPanner() : ctx.createGain(); this.lp = ctx.createBiquadFilter(); this.lp.type = 'lowpass'; this.lp.frequency.value = 18000; this.lp.connect(this.pan); this.pan.connect(out); this.lastGear = 1; this.cut = 0;
    if (worklet) { this.n = new AudioWorkletNode(ctx, 'flat-six', { numberOfInputs: 0, outputChannelCount: [2], processorOptions: { seed } }); this.n.connect(this.lp); this.p = {}; for (const k of ['rpm', 'load', 'cut', 'limiter', 'crackle', 'cabin', 'gain']) this.p[k] = this.n.parameters.get(k); this.p.gain.value = 0; return; }
    const wave = tilt => { const N = 73, re = new Float32Array(N), im = new Float32Array(N); for (let h = 1; h < N; h++) { const o = h / 2, a = (h % 6 === 0 ? 1 : h % 3 === 0 ? .32 : .05) * Math.pow(o / 3 + .4, -tilt); re[h] = a * Math.cos(h * 2.4); im[h] = a * Math.sin(h * 2.4); } return ctx.createPeriodicWave(re, im); };
    this.g = ctx.createGain(); this.g.gain.value = 0; this.g.connect(this.lp); this.o = [2.2, 1.1].map(t => { const o = ctx.createOscillator(), g = ctx.createGain(); o.setPeriodicWave(wave(t)); o.connect(g); g.connect(this.g); g.gain.value = 0; o.start(); return { o, g }; });
  }
  set(st, dt, gain, pitch, cabin, pan, cutoff) {
    const t = this.ctx.currentTime; if (st.gear !== this.lastGear) { if (st.gear > 0 && this.lastGear > 0) this.cut = st.gear > this.lastGear ? .06 : .035; this.lastGear = st.gear; } this.cut = Math.max(0, this.cut - dt);
    const rpm = clamp((st.rpm || 0) * pitch, 300, 13000), load = clamp(st.throttle || 0, 0, 1) * (this.cut > 0 ? .2 : 1), to = (p, v, k) => p.setTargetAtTime(v, t, k);
    if (this.pan.pan) to(this.pan.pan, pan, .05); to(this.lp.frequency, cutoff, .08);
    if (this.n) { const p = this.p; to(p.rpm, rpm, .014); to(p.load, load, .02); p.cut.setValueAtTime(this.cut > 0 ? 1 : 0, t); p.limiter.setValueAtTime(st.limiter ? 1 : 0, t); to(p.cabin, cabin, .1); to(p.gain, gain, .03); return; }
    const lim = st.limiter && (t * 17 % 1) < .45 ? .15 : 1, c = this.cut > 0 ? .15 : 1; to(this.g.gain, gain * lim * c * (.16 + .2 * load), .012); for (const x of this.o) to(x.o.frequency, rpm / 120, .014); to(this.o[0].g.gain, 1 - .6 * load, .03); to(this.o[1].g.gain, .15 + .85 * load, .03);
  }
  stop() { if (this.n) this.n.port.postMessage('stop'); this.pan.disconnect(); }
}

export class EngineAudio {
  /* opts: volume 0..1, rivalVoices (default 2, 1 on phones), context (an OfflineAudioContext in tests), worklet=false forces the fallback */
  constructor(opts = {}) { this.opts = opts; this.volume = opts.volume ?? .8; this.ready = false; this.muted = false; this.hitT = 0; this.lastImpact = 0; this.squeal = 0; }
  async start() {                                                 // call from a click or tap
    if (this.ctx) { if (this.ctx.state === 'suspended') await this.ctx.resume(); return this; }
    const AC = globalThis.AudioContext || globalThis.webkitAudioContext; if (!AC && !this.opts.context) return this;
    try {
      const c = this.ctx = this.opts.context || new AC({ latencyHint: 'interactive' }); if (c.state === 'suspended' && !this.opts.context) c.resume().catch(() => {});
      this.master = c.createGain(); this.master.gain.value = this.muted ? 0 : this.volume; const k = c.createDynamicsCompressor(); k.threshold.value = -13; k.knee.value = 10; k.ratio.value = 5; k.attack.value = .004; k.release.value = .16;
      this.engineBus = c.createGain(); this.sfx = c.createGain(); this.engineBus.connect(k); this.sfx.connect(k); this.trim = c.createGain(); this.trim.gain.value = .82; k.connect(this.trim); this.trim.connect(this.master); this.master.connect(c.destination);
      let wk = this.opts.worklet !== false && !!c.audioWorklet; if (wk) wk = await this._module(c); this.mode = wk ? 'worklet' : 'oscillator';
      this.me = new EngineVoice(c, this.engineBus, wk, 1); const touch = globalThis.matchMedia && matchMedia('(pointer: coarse)').matches; this.others = Array.from({ length: this.opts.rivalVoices ?? (touch ? 1 : 2) }, (_, i) => ({ v: new EngineVoice(c, this.engineBus, wk, i + 5), id: null }));
      this._noise(c); this.ready = true;
    } catch (e) { console.warn('audio off', e); this.ready = false; } return this;
  }
  async _module(c) {
    const url = new URL('./audio-worklet.js', import.meta.url); try { await c.audioWorklet.addModule(url.href); return true; } catch (e) { void e; }
    try { const s = await (await fetch(url.href)).text(), b = URL.createObjectURL(new Blob([s], { type: 'text/javascript' })); await c.audioWorklet.addModule(b); return true; } catch (e) { return false; }
  }
  _noise(c) {
    const len = c.sampleRate * 3, b = c.createBuffer(1, len, c.sampleRate), d = b.getChannelData(0), pk = c.createBuffer(1, len, c.sampleRate), q = pk.getChannelData(0); let s = 7, l0 = 0, l1 = 0, l2 = 0; for (let i = 0; i < len; i++) { s = s * 16807 % 2147483647; const w = s / 1073741823.5 - 1; d[i] = w; l0 = .997 * l0 + .03 * w; l1 = .96 * l1 + .08 * w; l2 = .6 * l2 + .2 * w; q[i] = (l0 * 2 + l1 + l2) * .9; }
    for (let i = 0; i < 2000; i++) { const f = i / 2000; q[i] = q[i] * f + q[len - 2000 + i] * (1 - f); } this.white = b; this.pink = pk;
    const loop = (buf, off, chain) => { const src = c.createBufferSource(); src.buffer = buf; src.loop = true; src.loopEnd = 3 - 2000 / c.sampleRate; const g = c.createGain(); g.gain.value = 0; let n = src; for (const [type, f, Q] of chain) { const x = c.createBiquadFilter(); x.type = type; x.frequency.value = f; x.Q.value = Q; n.connect(x); n = x; } n.connect(g); g.connect(this.sfx); src.start(0, off); return { src, g: g.gain, f: n.frequency, q: n.Q }; };
    this.wind = loop(pk, .2, [['highpass', 120, .5], ['bandpass', 500, .6]]); this.road = loop(pk, 1.1, [['lowpass', 420, .6]]); this.rough = loop(pk, .7, [['bandpass', 180, .7]]); this.spray = loop(b, 1.7, [['highpass', 2600, .5], ['lowpass', 7500, .5]]); this.scrub = loop(b, .9, [['bandpass', 1250, 3.2]]);
    // squeal: two rough tones that wander with a slow noise, through a resonance
    const mk = (type, f) => { const o = c.createOscillator(); o.type = type; o.frequency.value = f; o.start(); return o; }; this.sq = { a: mk('sawtooth', 640), b: mk('triangle', 955), g: c.createGain(), f: c.createBiquadFilter() }; this.sq.g.gain.value = 0; this.sq.f.type = 'bandpass'; this.sq.f.frequency.value = 1050; this.sq.f.Q.value = 2.6; const fm = c.createBufferSource(), fl = c.createBiquadFilter(), fg = c.createGain(); fm.buffer = b; fm.loop = true; fl.type = 'lowpass'; fl.frequency.value = 38; fg.gain.value = 900; fm.connect(fl); fl.connect(fg); fg.connect(this.sq.a.detune); fg.connect(this.sq.b.detune); fm.start(0, .4); this.sq.a.connect(this.sq.f); this.sq.b.connect(this.sq.f); this.sq.f.connect(this.sq.g); this.sq.g.connect(this.sfx);
    this.wh = { a: mk('sine', 300), b: mk('triangle', 520), g: c.createGain() }; this.wh.g.gain.value = 0; this.wh.a.connect(this.wh.g); this.wh.b.connect(this.wh.g); this.wh.g.connect(this.engineBus);
  }
  /* extra: {rivals:[{state}], listener:{x,z,yaw,vx,vz}, cabin 0..1, wet 0..1, race: raceState, traffic, paused} */
  update(st, input, dt, extra = {}) {
    if (!this.ready || !st) return; const c = this.ctx, t = c.currentTime, to = (p, v, k = .05) => p.setTargetAtTime(v, t, k), cab = extra.cabin || 0, v = Math.abs(st.speed || 0), wet = extra.wet || 0;
    this.me.set(st, dt, .92, 1, cab, 0, 18000);
    // gear whine follows the driveshaft, strongest off the throttle in the cabin
    const wf = v / .36 / TAU * 4.27; to(this.wh.a.frequency, clamp(wf * 23, 20, 6000)); to(this.wh.b.frequency, clamp(wf * 37, 20, 9000)); to(this.wh.g.gain, .012 * sst(4, 40, v) * (.5 + .5 * cab) * (1 - .5 * (st.throttle || 0)));
    const W = st.wheels || []; let slip = 0, soft = 0, paved = 0, n = 0; for (const w of W) { if (w.contact === false) continue; n++; const s = w.surface || 0, k = Math.hypot((w.slipRatio || 0) / .13, (w.slipAngle || 0) / .15) * clamp((w.load ?? 3500) / 3000, .3, 1.3); if (s >= 2) soft++; else { if (s === 1) paved++; slip = Math.max(slip, k); } } soft /= n || 1; paved /= n || 1; if (!n) slip = 0;
    const sq = sst(.95, 2.1, slip) * sst(3, 11, v) * (1 - soft); this.squeal += (sq - this.squeal) * Math.min(1, dt * (sq > this.squeal ? 14 : 9)); const S = this.squeal * (1 - .6 * wet);
    to(this.sq.g.gain, S * .20, .03); to(this.sq.a.frequency, 560 + 240 * S + v * 1.6, .06); to(this.sq.b.frequency, 860 + 330 * S + v * 2.2, .06); to(this.scrub.g, S * .22 + sst(.5, 1.4, slip) * .03 * sst(2, 10, v), .04);
    const v2 = clamp(v / 80, 0, 1.2); to(this.wind.g, v2 * v2 * .34 * (1 - .45 * cab)); to(this.wind.f, 330 + 900 * v2); to(this.road.g, clamp(v / 60, 0, 1) * (.23 + .2 * cab) * (1 - soft * .6)); to(this.road.f, 260 + 9 * v + paved * 500); to(this.rough.g, soft * sst(1, 18, v) * .8 + paved * sst(2, 20, v) * .3); to(this.rough.f, 110 + v * 5 + paved * 160); to(this.spray.g, (wet * sst(4, 50, v) * .10 + wet * .012 + soft * sst(2, 20, v) * .05));
    // impacts: rising edge of the physics' impact value
    const im = st.impact || 0; this.hitT -= dt; if (im > this.lastImpact + 350 && this.hitT <= 0) { this.impact(im); this.hitT = .12; } this.lastImpact = im;
    if (extra.race) for (const e of extra.race.events) { if (e.type === 'count') this.beep(440, .16, .2); else if (e.type === 'go') this.beep(880, .55, .22); else if (e.type === 'gate') this.beep(1320, .05, .07); else if (e.type === 'split') this.beep(e.delta != null && e.delta < 0 ? 1175 : 988, .12, .14); else if (e.type === 'lap' || e.type === 'finish') { this.beep(784, .12, .2); this.beep(1175, .3, .2, .12); } else if (e.type === 'missed') this.beep(220, .3, .22); }
    if (extra.traffic) for (const e of extra.traffic.events) { if (e.type === 'horn') this.horn(e, extra.listener || st); }
    this._rivals(extra.rivals || [], extra.listener || st, dt);
  }
  _rivals(list, L, dt) {                                          // the nearest engines, with distance, Doppler and pan
    if (!this.others.length) return; const near = this._near ||= []; near.length = 0; for (const r of list) { const s = r.state || r, dx = s.x - L.x, dz = s.z - L.z, d = Math.hypot(dx, dz); if (d < 170) near.push({ r, s, d, dx, dz }); } near.sort((a, b) => a.d - b.d); const pick = near.slice(0, this.others.length);
    for (const o of this.others) if (!pick.some(p => p.r === o.id)) o.id = null; for (const p of pick) if (!this.others.some(o => o.id === p.r)) { const f = this.others.find(o => !o.id); if (f) f.id = p.r; }
    const yaw = L.yaw ?? (L.qw !== undefined ? Math.atan2(2 * (L.qw * L.qy + L.qx * L.qz), 1 - 2 * (L.qy * L.qy + L.qx * L.qx)) : 0), rx = Math.cos(yaw), rz = -Math.sin(yaw);
    for (const o of this.others) { const p = pick.find(q => q.r === o.id); if (!p) { o.v.set({ rpm: 1000, throttle: 0, gear: o.v.lastGear }, dt, 0, 1, 0, 0, 2000); continue; } const ux = p.dx / (p.d || 1), uz = p.dz / (p.d || 1), vl = (L.vx || 0) * ux + (L.vz || 0) * uz, vs = p.s.vx * ux + p.s.vz * uz, dop = clamp((C + vl) / (C + vs), .6, 1.6); o.v.set(p.s, dt, .62 / (1 + p.d / 9) * sst(170, 90, p.d), dop, 0, clamp((ux * rx + uz * rz) * .85, -.85, .85), 13000 / (1 + p.d / 28)); }
  }
  beep(f, len, g, delay = 0) { if (!this.ready) return; const c = this.ctx, t = c.currentTime + delay, o = c.createOscillator(), o2 = c.createOscillator(), a = c.createGain(), b = c.createGain(); o.type = 'triangle'; o.frequency.value = f; o2.type = 'sine'; o2.frequency.value = f * 2; b.gain.value = .25; o2.connect(b); b.connect(a); a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(g, t + .006); a.gain.setValueAtTime(g, t + len * .7); a.gain.exponentialRampToValueAtTime(.0008, t + len + .08); o.connect(a); a.connect(this.sfx); o.start(t); o2.start(t); o.stop(t + len + .1); o2.stop(t + len + .1); }
  tick() { this.beep(1500, .015, .05); }                         // menu feedback
  impact(J) {                                                     // J in N s: 1000 = a tap, 15000 = a heavy hit
    if (!this.ready) return; const c = this.ctx, t = c.currentTime, k = clamp(Math.log10(Math.max(J, 100) / 300) / 1.9, .08, 1), n = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain(); n.buffer = this.white; f.type = 'lowpass'; f.frequency.setValueAtTime(900 + 5200 * k, t); f.frequency.exponentialRampToValueAtTime(260, t + .3); g.gain.setValueAtTime(.75 * k, t); g.gain.exponentialRampToValueAtTime(.001, t + .16 + .3 * k); n.connect(f); f.connect(g); g.connect(this.sfx); n.start(t, Math.random() * 2); n.stop(t + .6);
    const o = c.createOscillator(), h = c.createGain(); o.frequency.setValueAtTime(130, t); o.frequency.exponentialRampToValueAtTime(42, t + .16); h.gain.setValueAtTime(.8 * k, t); h.gain.exponentialRampToValueAtTime(.001, t + .24); o.connect(h); h.connect(this.sfx); o.start(t); o.stop(t + .3);
    if (k > .4) for (const q of [1870, 2930, 4410]) { const m = c.createOscillator(), z = c.createGain(); m.type = 'square'; m.frequency.value = q * (.9 + Math.random() * .2); z.gain.setValueAtTime(.035 * k, t); z.gain.exponentialRampToValueAtTime(.0005, t + .12 + Math.random() * .2); m.connect(z); z.connect(this.sfx); m.start(t); m.stop(t + .4); }
  }
  horn(e, L) {
    if (!this.ready) return; const d = Math.hypot(e.x - L.x, e.z - L.z), g0 = .12 / (1 + d / 12), c = this.ctx, t = c.currentTime, f = e.kind === 'bus' ? [262, 330] : e.kind === 'scooter' ? [620, 0] : e.kind === 'auto_rickshaw' ? [480, 0] : [410, 515], g = c.createGain(), lp = c.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 3200; g.connect(lp); lp.connect(this.sfx); g.gain.value = 0;
    let u = t; for (const len of Math.random() < .5 ? [.12, .22] : [.35]) { g.gain.setValueAtTime(0, u); g.gain.linearRampToValueAtTime(g0, u + .012); g.gain.setValueAtTime(g0, u + len); g.gain.linearRampToValueAtTime(0, u + len + .03); u += len + .09; } for (const q of f) if (q) { const o = c.createOscillator(); o.type = 'sawtooth'; o.frequency.value = q; o.connect(g); o.start(t); o.stop(u + .05); }
  }
  setVolume(v) { this.volume = clamp(v, 0, 1); if (this.master) this.master.gain.setTargetAtTime(this.muted ? 0 : this.volume, this.ctx.currentTime, .03); }
  setMuted(m) { this.muted = m; this.setVolume(this.volume); }
  pause() { if (this.ctx && this.ctx.state === 'running') this.ctx.suspend().catch(() => {}); }
  resume() { if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume().catch(() => {}); }
}
