// Quality tiers and the automatic governor (resolution scale first, then tier).
export const TIERS = {
  low: { post: false, cascades: 1, shadow: [1024], splits: [62], cadence: [2], tex: 512, aniso: 2, pano: [1024, 432, 16, 54], lamps: 0, planar: 0, probe: 0, dpr: 1.0, msaa: 0 },
  medium: { post: true, cascades: 2, shadow: [1536, 1024], splits: [34, 190], cadence: [1, 3], tex: 512, aniso: 4, pano: [1280, 512, 20, 48], lamps: 3, planar: 0.33, probe: 0, dpr: 1.25, msaa: 2, ao: true, aoSlices: 1, aoSteps: 4, aoScale: 0.5, shafts: true, shaftSteps: 6, mbTaps: 5, bloomMips: 4, fxaa: true },
  high: { post: true, cascades: 3, shadow: [2048, 2048, 2048], splits: [22, 85, 340], cadence: [1, 2, 5], tex: 1024, aniso: 8, pano: [2048, 800, 30, 40], lamps: 6, planar: 0.5, probe: 1, dpr: 1.5, msaa: 4, ao: true, aoSlices: 2, aoSteps: 5, aoScale: 0.5, shafts: true, shaftSteps: 10, mbTaps: 8, bloomMips: 5, fxaa: true },
  ultra: { post: true, cascades: 4, shadow: [2048, 2048, 2048, 2048], splits: [18, 58, 210, 900], cadence: [1, 1, 3, 8], tex: 1024, aniso: 16, pano: [3072, 1152, 44, 40], lamps: 8, planar: 0.75, probe: 2, dpr: 2, msaa: 4, ao: true, aoSlices: 3, aoSteps: 6, aoScale: 0.5, shafts: true, shaftSteps: 16, mbTaps: 12, bloomMips: 6, fxaa: true },
};
const ORDER = ['low', 'medium', 'high', 'ultra'], SCALES = [1, 0.92, 0.84, 0.76, 0.68, 0.6];

/* Keeps the picture smooth. First the resolution gives way, then the quality level, and if a phone still cannot hold about 45 pictures a second it
   settles on an even 30, which feels far calmer than a rate that jumps about. Quality only ever rises in the menu, never in the middle of a drive. */
export class Governor {
  constructor(gfx) { this.g = gfx; this.on = false; this.target = 1000 / 60; this.max = 'high'; this.driving = false; this.half = false; this.reset(); this.block = 0; }
  reset() { this.n = 0; this.sum = 0; this.good = 0; this.last = 0; this.skip = 20; }
  /** a new drive: another chance for the full rate */
  start() { this.driving = true; this.half = false; this.reset(); }
  tick(now) {
    const d = now - this.last; this.last = now; if (this.rest) { this.skip = 20; return; } if (this.skip > 0) { this.skip--; return; } if (d > 250 || d <= 0) return;      // tab switch, loading hitch
    this.sum += d; this.n++; if (this.n < (this.half ? 20 : 30)) return; const ms = this.sum / this.n; this.ms = ms; this.sum = this.n = 0; if (!this.on) return;
    const g = this.g, i = Math.max(0, SCALES.indexOf(g.scale)), t = ORDER.indexOf(g.quality), last = SCALES.length - 1, T = this.half ? 1000 / 30 : this.target, k = ms / T;
    if (k > 1.18) {
      this.good = 0; if (this.raised) { this.block = Math.min(40, (this.block || 4) * 2); this.raised = false; } const by = k > 2 ? 3 : k > 1.5 ? 2 : 1;                // far off: bigger steps, so it is over within a second or two
      if (i < last) g.setScale(SCALES[Math.min(last, i + by)]); else if (t > 0) { g.setQuality(ORDER[t - 1]); g.setScale(SCALES[2]); } else if (!this.half && ms > 22) { this.half = true; g.setScale(SCALES[3]); } this.skip = 14;
    } else if (k < 1.06) {
      if (++this.good > 14 + this.block * 8) { this.good = 0; if (i > 0) { this.raised = true; g.setScale(SCALES[i - 1]); } else if (!this.driving && !this.half && t < ORDER.indexOf(this.max)) { this.raised = true; g.setQuality(ORDER[t + 1]); g.setScale(SCALES[2]); } this.skip = 14; }
    } else this.good = 0;
  }
}
export function guessQuality() {
  const mob = /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 2 && Math.min(screen.width, screen.height) < 900); const mem = navigator.deviceMemory || 8;
  return mob ? (mem >= 6 ? 'medium' : 'low') : (mem >= 8 ? 'high' : 'medium');
}
