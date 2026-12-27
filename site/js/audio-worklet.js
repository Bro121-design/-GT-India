// Flat-six engine synthesis. Runs in an AudioWorklet; the class is also imported by the Node tests.
// Six combustion pulses per 720 degrees feed two banks of three, each bank into its own header and tail pipe (feedback delays),
// joined in the rear silencer. Induction roar, cam noise, overrun pops, shift cut and the 9000 rpm limiter are separate parts.
const TAU = Math.PI * 2;
class Biquad {
  constructor() { this.b0 = 1; this.b1 = this.b2 = this.a1 = this.a2 = this.z1 = this.z2 = 0; }
  set(type, fs, f, q, db = 0) {
    const w = TAU * Math.min(f, fs * .45) / fs, c = Math.cos(w), al = Math.sin(w) / (2 * q), A = Math.pow(10, db / 40); let b0, b1, b2, a0, a1, a2;
    if (type === 'peak') { b0 = 1 + al * A; b1 = -2 * c; b2 = 1 - al * A; a0 = 1 + al / A; a1 = -2 * c; a2 = 1 - al / A; }
    else if (type === 'bp') { b0 = al; b1 = 0; b2 = -al; a0 = 1 + al; a1 = -2 * c; a2 = 1 - al; }
    else if (type === 'lp') { b0 = (1 - c) / 2; b1 = 1 - c; b2 = b0; a0 = 1 + al; a1 = -2 * c; a2 = 1 - al; }
    else { b0 = (1 + c) / 2; b1 = -(1 + c); b2 = b0; a0 = 1 + al; a1 = -2 * c; a2 = 1 - al; }
    this.b0 = b0 / a0; this.b1 = b1 / a0; this.b2 = b2 / a0; this.a1 = a1 / a0; this.a2 = a2 / a0; return this;
  }
  run(x) { const y = this.b0 * x + this.z1; this.z1 = this.b1 * x - this.a1 * y + this.z2; this.z2 = this.b2 * x - this.a2 * y; return y; }
}
class Pipe {                                                     // reflection from the open end, damped on each pass
  constructor(fs, sec, r, damp) { this.n = Math.max(2, Math.round(fs * sec)); this.b = new Float32Array(this.n); this.i = 0; this.r = r; this.d = damp; this.l = 0; }
  run(x) { const o = this.b[this.i]; this.l += (o - this.l) * this.d; const y = x + this.r * this.l; this.b[this.i] = y; if (++this.i === this.n) this.i = 0; return y; }
}
export class EngineDSP {
  constructor(fs = 48000, seed = 1) {
    this.fs = fs; this.ph = 0; this.seed = seed * 7919 + 1; this.last = -1; this.ev = 0;
    this.cyl = [1, .94, 1.05, .97, 1.03, .92]; this.jit = [1, 1, 1, 1, 1, 1]; this.fire = [1, 1, 1, 1, 1, 1];
    this.pa = [new Pipe(fs, .0041, -.46, .5), new Pipe(fs, .0049, -.42, .5)]; this.pb = [new Pipe(fs, .00172, -.38, .62), new Pipe(fs, .00193, -.36, .62)];
    const B = (...a) => new Biquad().set(a[0], fs, ...a.slice(1));
    this.f1 = [B('peak', 520, 1.1, 5), B('peak', 520, 1.1, 5)]; this.f2 = [B('peak', 1350, 1.2, 6), B('peak', 1410, 1.2, 6)]; this.f3 = [B('peak', 2900, 1, 4), B('peak', 3000, 1, 4)];
    this.lp = [B('lp', 5000, .6), B('lp', 5000, .6)]; this.hp = [B('hp', 34, .7), B('hp', 34, .7)];
    this.i1 = B('bp', 230, 1.6); this.i2 = B('bp', 760, 1.8); this.i3 = B('bp', 2100, 1.4); this.mech = B('bp', 3900, .9);
    this.rpm = 1000; this.load = 0; this.gain = 1; this.pop = [0, 0]; this.popN = [0, 0]; this.over = 0; this.bright = 0; this.cutS = 0; this.lpc = 0; this.nz = 0; this.prevLoad = 0;
  }
  rnd() { this.seed = (this.seed * 16807) % 2147483647; return this.seed / 1073741823.5 - 1; }
  // p: {rpm, load 0..1, cut 0..1 (ignition cut), limiter 0|1, crackle 0..1, cabin 0..1, gain}
  render(L, R, n, p) {
    const fs = this.fs, kS = 1 - Math.exp(-1 / (fs * .012)), kL = 1 - Math.exp(-1 / (fs * .022)), dPop = Math.exp(-1 / (fs * .0062)), cab = p.cabin || 0;
    if (this.prevLoad > .55 && p.load < .15 && this.rpm > 3600) this.over = 1; this.prevLoad += (p.load - this.prevLoad) * .25; if (p.load > .3) this.over *= .9;
    this.over *= Math.exp(-n / (fs * .75)); const hi = Math.min(1, Math.max(0, (this.rpm - 3500) / 5000));
    const fc = (900 + 7200 * (.25 + .75 * this.load) * (.3 + .7 * hi)) * (1 - .55 * cab); if (Math.abs(fc - this.lpc) > 20) { this.lpc += (fc - this.lpc) * .4; this.lp[0].set('lp', fs, this.lpc, .62); this.lp[1].set('lp', fs, this.lpc, .62); }
    for (let i = 0; i < n; i++) {
      this.rpm += (p.rpm - this.rpm) * kS; this.load += (p.load - this.load) * kL; this.cutS += ((p.cut || 0) - this.cutS) * kS * 2.2; this.gain += ((p.gain ?? 1) - this.gain) * kS;
      const rpm = this.rpm, ld = this.load; this.ph += rpm / 120 / fs; if (this.ph >= 1) this.ph -= 1;
      const e = Math.floor(this.ph * 6);
      if (e !== this.last) {                                      // a cylinder fires
        this.last = e; this.ev++; const idle = Math.max(0, 1 - rpm / 2600); this.jit[e] = 1 + this.rnd() * (.05 + .16 * idle);
        const lim = p.limiter ? (this.ev % 24) < 11 : false; this.fire[e] = lim ? .06 : 1 - .93 * this.cutS;
        const c = p.crackle ?? 1, pr = this.over * .34 * hi * c + (lim ? .16 * c : 0) + (this.cutS > .4 ? .3 * c : 0); if (this.rnd() * .5 + .5 < pr) this.pop[e & 1] = Math.max(this.pop[e & 1], (.35 + .65 * Math.abs(this.rnd())) * (lim ? .8 : 1));
      }
      const ex = [0, 0]; let intake = 0;
      const idl = Math.max(0, 1 - this.rpm / 3000), press = .27 + .30 * idl + (.73 - .3 * idl) * Math.pow(ld, .8), sharp = .017 + .012 * (1 - ld);
      for (let k = 0; k < 6; k++) {
        let x = this.ph - k / 6; if (x < 0) x += 1; const f = this.fire[k] * this.jit[k] * this.cyl[k];
        if (x < .2) { const q = x / sharp; ex[k & 1] += f * press * q * Math.exp(1 - q); }                                        // blow-down
        if (x > .02 && x < .3) { const w = (x - .02) / .28; ex[k & 1] += f * (.10 + .14 * press) * Math.sin(Math.PI * w) - .06 * press; }   // piston pushing the rest out
        let y = x - .5; if (y < 0) y += 1; if (y < .27) { const s = Math.sin(Math.PI * y / .27); intake -= s * s; }                    // induction stroke
      }
      const w = this.rnd(); this.nz += (w - this.nz) * .35; const roar = ld * ld * (.35 + .65 * hi);
      let out0 = 0, out1 = 0;
      for (let b = 0; b < 2; b++) {
        let x = ex[b]; this.pop[b] *= dPop; if (this.pop[b] > .002) x += this.pop[b] * (this.nz * 3.1 + .7) * 1.05; x += w * .05 * press * (.3 + hi);
        let y = this.pb[b].run(this.pa[b].run(x)); y = y * (1.1 + 1.5 * roar); y = y / (1 + Math.abs(y) * .42) + .12 * y * y / (1 + y * y);
        y = this.f3[b].run(this.f2[b].run(this.f1[b].run(y))); y = this.hp[b].run(this.lp[b].run(y)); if (b) out1 = y; else out0 = y;
      }
      const ii = (intake * .55 + .9) * (.2 + .8 * ld), inn = this.i1.run(ii * 1.7 + w * ld * .25 * (1 + intake * .4)) * 1.35 + this.i2.run(ii * 1.9 + w * ld * .5) * 1.15 + this.i3.run(ii * 1.2 + w * ld * .8) * .55 * hi;
      const mch = this.mech.run(w) * (.03 + .11 * hi) + Math.sin(this.ph * TAU * 24) * .006 * hi, com = inn * (.55 + .6 * cab) * ld ** .6 + mch, lv = (.62 - .08 * hi - .10 * ld) * this.gain * .80;
      L[i] = soft((out0 * .84 + out1 * .30 + com) * lv); R[i] = soft((out1 * .76 + out0 * .32 + com) * lv);
    }
  }
}
const soft = x => x > 1.2 ? 1 : x < -1.2 ? -1 : x - x * x * x * .2315;   // gentle knee, never above 1

if (typeof registerProcessor === 'function') registerProcessor('flat-six', class extends AudioWorkletProcessor {
  static get parameterDescriptors() { return [['rpm', 1000, 0, 14000], ['load', 0, 0, 1], ['cut', 0, 0, 1], ['limiter', 0, 0, 1], ['crackle', 1, 0, 1], ['cabin', 0, 0, 1], ['gain', 1, 0, 2]].map(a => ({ name: a[0], defaultValue: a[1], minValue: a[2], maxValue: a[3], automationRate: 'k-rate' })); }
  constructor(o) { super(); this.d = new EngineDSP(sampleRate, (o.processorOptions && o.processorOptions.seed) || 1); this.p = {}; this.on = true; this.port.onmessage = e => { if (e.data === 'stop') this.on = false; }; }
  process(_, out, pr) { const p = this.p; for (const k in pr) p[k] = pr[k][0]; p.limiter = p.limiter > .5; const o = out[0]; if (p.gain < .001 && this.d.gain < .001) { o[0].fill(0); if (o[1]) o[1].fill(0); return this.on; } this.d.render(o[0], o[1] || (this.t ||= new Float32Array(o[0].length)), o[0].length, p); return this.on; }
});
