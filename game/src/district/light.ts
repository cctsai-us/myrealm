// Illuminance on the ground (owner 12-04): sun, moon, starlight in lux from their real altitude, the moon's phase and
// the cloud cover. Constants are published values: clear-sky sun 128 000 lux, full moon 0.32 lux, starlight 0.002 lux.
import { moon } from './moon'; import { sun } from './sun';
const SUN_LX = 128000, MOON_LX = 0.32, STAR_LX = 0.002;               // published illuminances (lux)
const cloud = (c: number) => 1 - 0.75 * Math.pow(c / 100, 3.4);       // Kasten–Czeplak (1980): cloud cover % -> share left
export function light(lat: number, lon: number, t: Date, cover: number) {
  const s = sun(lat, lon, t), m = moon(lat, lon, t), k = cloud(cover);
  const sunLx = SUN_LX * Math.max(0, Math.sin(s.alt)) * k;            // direct + diffuse, scaled by height and clouds
  const moonLx = MOON_LX * m.lit * Math.max(0, Math.sin(m.alt)) * k;  // same law for the moon
  const lx = sunLx + moonLx + STAR_LX;                                // what lights the ground now
  const seen = Math.log10(lx / STAR_LX) / Math.log10(SUN_LX / STAR_LX);   // 0 starlight .. 1 full sun (Weber–Fechner: eyes see log)
  return { s, m, sunLx, moonLx, lx, seen, lamps: s.alt < -6 * Math.PI / 180 };   // windows on after civil dusk (−6°)
}
