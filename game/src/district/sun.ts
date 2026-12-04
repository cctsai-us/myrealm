// Sun position (owner 12-04): altitude + azimuth from lat/lon + time (NOAA low-precision formula), no hand values.
const R = Math.PI / 180;                                              // degrees -> radians
export function sun(lat: number, lon: number, t: Date): { alt: number; az: number } {   // radians; az from north, clockwise
  const d = t.getTime() / 86400000 - 10957.5;                         // days since J2000.0 (2000-01-01 12:00 UTC)
  const g = (357.529 + 0.98560028 * d) * R;                           // mean anomaly
  const q = 280.459 + 0.98564736 * d;                                 // mean longitude, degrees
  const L = (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * R;  // ecliptic longitude
  const e = (23.439 - 0.00000036 * d) * R;                            // obliquity of the ecliptic
  const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));      // right ascension
  const dec = Math.asin(Math.sin(e) * Math.sin(L));                   // declination
  const gmst = (18.697374558 + 24.06570982441908 * d) % 24;           // sidereal time at Greenwich, hours
  const H = (gmst * 15 + lon) * R - ra;                               // local hour angle
  const φ = lat * R;                                                  // latitude
  const alt = Math.asin(Math.sin(φ) * Math.sin(dec) + Math.cos(φ) * Math.cos(dec) * Math.cos(H));
  const az = Math.atan2(-Math.sin(H), Math.tan(dec) * Math.cos(φ) - Math.sin(φ) * Math.cos(H));   // from north, clockwise
  return { alt, az: (az + 2 * Math.PI) % (2 * Math.PI) };
}
