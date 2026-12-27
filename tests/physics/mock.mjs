// Mock worlds and small helpers for the physics tests.
export function flat(walls = [], surface = 0) {
  return { calls: 0, ground(x, z, o) { this.calls++; o.y = 0; o.nx = 0; o.ny = 1; o.nz = 0; o.surface = typeof surface === 'function' ? surface(x, z) : surface; },
    colliders(x, z, r, a) { for (const w of walls) a.push(w); return a; } };
}
export function fromHeight(f, surface = 0, step = null) { // smooth height f with normals by differences, plus optional kerb steps (like the real map: they do not tilt the normal)
  return { calls: 0, ground(x, z, o) {
    this.calls++; const e = 0.05, y = f(x, z), gx = (f(x + e, z) - f(x - e, z)) / (2 * e), gz = (f(x, z + e) - f(x, z - e)) / (2 * e), l = 1 / Math.hypot(gx, 1, gz);
    o.y = y + (step ? step(x, z) : 0); o.nx = -gx * l; o.ny = l; o.nz = -gz * l; o.surface = typeof surface === 'function' ? surface(x, z) : surface;
  }, colliders(x, z, r, a) { return a; } };
}
export const ON = { throttle: 0, brake: 0, steer: 0, handbrake: 0, shiftUp: false, shiftDown: false, reverse: false, auto: true, tc: 1, abs: true, esc: 1, drs: false, steerAssist: 1 };
export const OFF = { ...ON, tc: 0, esc: 0, steerAssist: 0 };
export const inp = (o, base = ON) => ({ ...base, ...o });
export function rng(seed) { let a = seed >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
export const finite = (c) => { const s = c.state; for (const k of ['x', 'y', 'z', 'qx', 'qy', 'qz', 'qw', 'vx', 'vy', 'vz', 'rpm', 'yawRate']) if (!Number.isFinite(s[k])) return false; return s.wheels.every((w) => Object.values(w).every((v) => typeof v === 'boolean' || Number.isFinite(v))); };
