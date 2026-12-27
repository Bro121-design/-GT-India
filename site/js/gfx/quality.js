// Quality tiers and the automatic governor (resolution scale first, then tier).
export const TIERS = {
  low: { post: false, cascades: 1, shadow: [1024], splits: [62], cadence: [2], tex: 512, aniso: 2, pano: [1536, 640, 22], lamps: 0, planar: 0, probe: 0, dpr: 1.0, msaa: 0 },
  medium: { post: true, cascades: 2, shadow: [1536, 1024], splits: [34, 190], cadence: [1, 3], tex: 512, aniso: 4, pano: [2048, 768, 26], lamps: 3, planar: 0.33, probe: 0, dpr: 1.25, msaa: 2, ao: true, aoSlices: 1, aoSteps: 4, aoScale: 0.5, shafts: true, shaftSteps: 6, mbTaps: 5, bloomMips: 4, fxaa: true },
  high: { post: true, cascades: 3, shadow: [2048, 2048, 2048], splits: [22, 85, 340], cadence: [1, 2, 5], tex: 1024, aniso: 8, pano: [2560, 1024, 36], lamps: 6, planar: 0.5, probe: 1, dpr: 1.5, msaa: 4, ao: true, aoSlices: 2, aoSteps: 5, aoScale: 0.5, shafts: true, shaftSteps: 10, mbTaps: 8, bloomMips: 5, fxaa: true },
  ultra: { post: true, cascades: 4, shadow: [2048, 2048, 2048, 2048], splits: [18, 58, 210, 900], cadence: [1, 1, 3, 8], tex: 1024, aniso: 16, pano: [3072, 1152, 44], lamps: 8, planar: 0.75, probe: 2, dpr: 2, msaa: 4, ao: true, aoSlices: 3, aoSteps: 6, aoScale: 0.5, shafts: true, shaftSteps: 16, mbTaps: 12, bloomMips: 6, fxaa: true },
};
const ORDER = ['low', 'medium', 'high', 'ultra'], SCALES = [1, 0.88, 0.76, 0.66];

export class Governor {
  constructor(gfx) { this.g = gfx; this.on = false; this.target = 1000 / 60; this.max = 'high'; this.reset(); this.block = 0; }
  reset() { this.t = 0; this.n = 0; this.sum = 0; this.good = 0; this.last = 0; this.skip = 30; }
  tick(now) {
    if (!this.on) return; const d = now - this.last; this.last = now; if (this.skip > 0) { this.skip--; return; } if (d > 250 || d <= 0) return;      // tab switch, loading hitch
    this.sum += d; this.n++; if (this.n < 45) return; const ms = this.sum / this.n; this.ms = ms; this.sum = this.n = 0; const g = this.g, i = SCALES.indexOf(g.scale), t = ORDER.indexOf(g.quality);
    if (ms > this.target * 1.22) {
      this.good = 0; if (this.raised) { this.block = Math.min(40, (this.block || 4) * 2); this.raised = false; }
      if (i < SCALES.length - 1 && i >= 0) g.setScale(SCALES[i + 1]); else if (t > 0) { g.setQuality(ORDER[t - 1]); g.setScale(SCALES[1]); } this.skip = 30;
    } else if (ms < this.target * 1.06) {
      if (++this.good > 14 + this.block * 8) { this.good = 0; this.raised = true; if (i > 0) g.setScale(SCALES[i - 1]); else if (t < ORDER.indexOf(this.max)) { g.setQuality(ORDER[t + 1]); g.setScale(SCALES[2]); } this.skip = 30; }
    } else this.good = 0;
  }
}
export function guessQuality() {
  const mob = /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 2 && Math.min(screen.width, screen.height) < 900); const mem = navigator.deviceMemory || 8;
  return mob ? (mem >= 6 ? 'medium' : 'low') : (mem >= 8 ? 'high' : 'medium');
}
