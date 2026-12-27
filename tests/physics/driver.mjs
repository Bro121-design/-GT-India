// Simple closed-loop test drivers.
import { inp, ON } from './mock.mjs';
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
/** Hold a circle of radius R (clockwise, centre (R,0)) at target speed v. Start: car.reset(0,0,0,v). */
export function circle(car, R, v, base = ON) {
  const s = car.state, dx = s.x - R, dz = s.z, r = Math.hypot(dx, dz), th = Math.atan2(dz, dx);
  // clockwise from above with +z south: position angle grows. Tangent = (-sin, cos)
  const tx = -Math.sin(th), tz = Math.cos(th), sp = s.speed, course = sp > 0.5 ? Math.atan2(s.vx * tz - s.vz * tx, s.vx * tx + s.vz * tz) : 0; // + = heading outward (left)
  const err = r - R, g = Math.min(1, 22 / Math.max(sp, 1)), curv = 1 / R + (0.010 * err + 0.16 * course) * g * g, d = Math.atan(2.457 * curv) + curv * sp * sp * 0.0016;
  const e = v - sp;
  return inp({ steer: clamp(d / car.maxSteer(sp, base.steerAssist), -1, 1), throttle: clamp(0.12 + sp * 0.004 + e * 0.35, 0, 1), brake: e < -1.5 ? 0.15 : 0 }, base);
}
export const radiusErr = (car, R) => Math.hypot(car.state.x - R, car.state.z) - R;
/** Follow x = A sin(2 pi d / gate) heading north at speed v. */
export function slalom(car, A, wave, v, base = ON) {
  const s = car.state, k = 2 * Math.PI / wave, la = 4 + s.speed * 0.32, d = -s.z + la, tx = A * Math.sin(k * d) * Math.min(1, d / wave), fx = -Math.sin(s.yaw), fz = -Math.cos(s.yaw), ax = tx - s.x, az = -la;
  const lat = -ax * fz + az * fx, D = Math.hypot(ax, az), c = 2 * lat / (D * D), dl = Math.atan(2.457 * c) + c * s.speed * s.speed * 0.0016, e = v - s.speed;
  return inp({ steer: clamp(dl / car.maxSteer(s.speed, base.steerAssist), -1, 1), throttle: clamp(0.15 + e * 0.4, 0, 1), brake: e < -2 ? 0.15 : 0 }, base);
}
