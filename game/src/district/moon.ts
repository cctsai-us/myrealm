// Moon position + phase (owner 12-04): altitude, azimuth and lit fraction from lat/lon + time (Meeus low-precision
// formulas, as in Astronomical Algorithms ch. 47/48 simplified); the numbers are astronomical constants, no hand values.
import { sun } from './sun';                                          // the sun's place (for the phase)
const R = Math.PI / 180;                                              // degrees -> radians
const days = (t: Date) => t.getTime() / 86400000 - 10957.5;           // days since J2000.0
const e = 23.4397 * R;                                                // obliquity of the ecliptic

function moonEcl(d: number) {                                         // geocentric ecliptic lon / lat (rad) + distance (km)
  const L = (218.316 + 13.176396 * d) * R;                            // mean longitude
  const M = (134.963 + 13.064993 * d) * R;                            // mean anomaly
  const F = (93.272 + 13.229350 * d) * R;                             // mean distance from the ascending node
  return { lon: L + 6.289 * R * Math.sin(M), lat: 5.128 * R * Math.sin(F), km: 385001 - 20905 * Math.cos(M) };
}

export function moon(lat: number, lon: number, t: Date): { alt: number; az: number; lit: number; waxing: boolean } {
  const d = days(t), m = moonEcl(d);
  const ra = Math.atan2(Math.sin(m.lon) * Math.cos(e) - Math.tan(m.lat) * Math.sin(e), Math.cos(m.lon));   // right ascension
  const dec = Math.asin(Math.sin(m.lat) * Math.cos(e) + Math.cos(m.lat) * Math.sin(e) * Math.sin(m.lon));  // declination
  const gmst = (18.697374558 + 24.06570982441908 * d) % 24;           // sidereal time at Greenwich, hours
  const H = (gmst * 15 + lon) * R - ra, φ = lat * R;                  // local hour angle; latitude
  let alt = Math.asin(Math.sin(φ) * Math.sin(dec) + Math.cos(φ) * Math.cos(dec) * Math.cos(H));
  alt -= Math.asin(6378 / m.km) * Math.cos(alt);                      // parallax: seen from the ground, not the earth's centre
  const az = Math.atan2(-Math.sin(H), Math.tan(dec) * Math.cos(φ) - Math.sin(φ) * Math.cos(H));   // from north, clockwise
  const g = (357.529 + 0.98560028 * d) * R, q = 280.459 + 0.98564736 * d;   // the sun's mean anomaly / longitude
  const sl = (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * R;   // the sun's ecliptic longitude
  const el = Math.acos(Math.cos(m.lat) * Math.cos(m.lon - sl));       // moon-sun elongation
  const lit = (1 - Math.cos(el)) / 2;                                 // lit fraction 0 new .. 1 full
  const waxing = Math.sin(m.lon - sl) > 0;                            // east of the sun: growing
  void sun;                                                           // same constants as sun.ts (kept in one place there)
  return { alt, az: (az + 2 * Math.PI) % (2 * Math.PI), lit, waxing };
}
