// Zero-download sky (owner 12-04 "0 MB"): Rayleigh + Mie single scattering computed per pixel on the GPU (the method of
// wwwtyro/glsl-atmosphere, MIT), plus the earth's shadow so the upper air stays lit after sunset. Same maths in JS for the
// exposure and the sun / sky light. Constants are published values for Earth's air (sea-level coefficients, scale heights).
export const AIR = {
  rPlanet: 6371e3, rAtmos: 6471e3,                                     // earth radius, top of the air (m)
  kRlh: [5.5e-6, 13.0e-6, 22.4e-6] as const,                            // Rayleigh scattering at 680 / 550 / 440 nm (1/m)
  kMie: 21e-6, shRlh: 8e3, shMie: 1.2e3, g: 0.758,                      // Mie scattering, scale heights (m), Mie anisotropy
  iSun: 22,                                                             // sun intensity in the method's units
};

export const SKY_FUNCS = /* glsl */ `
#define PI 3.141592653589793
uniform vec3 uSun; uniform float uExposure; uniform vec3 uKRlh; uniform float uKMie, uShRlh, uShMie, uG, uISun, uRP, uRA;
vec2 rsi(vec3 r0, vec3 rd, float sr) {                                  // ray-sphere hits (near, far); none = (1e5, -1e5)
  float l = length(r0), a = dot(rd, rd), b = 2.0 * dot(rd, r0), c = (l - sr) * (l + sr), d = b * b - 4.0 * a * c;   // (l-sr)(l+sr): no float32 loss
  if (d < 0.0) return vec2(1e5, -1e5);
  return vec2((-b - sqrt(d)) / (2.0 * a), (-b + sqrt(d)) / (2.0 * a));
}
vec3 atmosphere(vec3 r, vec3 r0, vec3 s) {
  vec2 p = rsi(r0, r, uRA); if (p.x > p.y) return vec3(0.0);
  vec2 g0 = rsi(r0, r, uRP); if (g0.x > 0.0) p.y = min(p.y, g0.x);    // stop at the ground
  p.x = max(p.x, 0.0);
  float iStep = (p.y - p.x) / 16.0, iT = p.x, iOdR = 0.0, iOdM = 0.0, mu = dot(r, s), gg = uG * uG;
  float pR = 3.0 / (16.0 * PI) * (1.0 + mu * mu);
  float pM = 3.0 / (8.0 * PI) * ((1.0 - gg) * (mu * mu + 1.0)) / (pow(1.0 + gg - 2.0 * mu * uG, 1.5) * (2.0 + gg));
  vec3 tR = vec3(0.0), tM = vec3(0.0);
  for (int i = 0; i < 16; i++) {
    vec3 ip = r0 + r * (iT + iStep * 0.5); float ih = length(ip) - uRP;
    float oR = exp(-ih / uShR) * iStep, oM = exp(-ih / uShM) * iStep; iOdR += oR; iOdM += oM;
    vec2 sh = rsi(ip, s, uRP);
    if (sh.x < 0.0 || sh.x > sh.y) {                                    // this point sees the sun (not in the earth's shadow)
      float jStep = rsi(ip, s, uRA).y / 8.0, jT = 0.0, jOdR = 0.0, jOdM = 0.0;
      for (int j = 0; j < 8; j++) { vec3 jp = ip + s * (jT + jStep * 0.5); float jh = length(jp) - uRP;
        jOdR += exp(-jh / uShR) * jStep; jOdM += exp(-jh / uShM) * jStep; jT += jStep; }
      vec3 at = exp(-(uKMie * (iOdM + jOdM) + uKRlh * (iOdR + jOdR)));
      tR += oR * at; tM += oM * at;
    }
    iT += iStep;
  }
  return uISun * (pR * uKRlh * tR + pM * uKMie * tM);
}`.replace(/uShR\b/g, 'uShRlh').replace(/uShM\b/g, 'uShMie');

export const SKY_GLSL = SKY_FUNCS + /* glsl */ `
varying vec3 vDir;
void main() {
  vec3 c = atmosphere(normalize(vDir), vec3(0.0, uRP + 10.0, 0.0), normalize(uSun)) * uExposure;
  gl_FragColor = vec4(1.0 - exp(-c), 1.0);                              // exposure tone curve (same as the method)
  #include <colorspace_fragment>
}`;

export const SKY_EQUIRECT = SKY_FUNCS + /* glsl */ `
varying vec2 vUv;
void main() {                                                          // one texel of the panorama (three's equirect layout)
  float th = (vUv.x - 0.5) * 6.283185307, la = (vUv.y - 0.5) * 3.141592653;
  vec3 r = normalize(vec3(cos(la) * cos(th), max(sin(la), 0.0), cos(la) * sin(th)));   // below the horizon: the horizon's colour
  vec3 c = atmosphere(r, vec3(0.0, uRP + 10.0, 0.0), normalize(uSun)) * uExposure;
  gl_FragColor = vec4(1.0 - exp(-c), 1.0);
}`;

type V = [number, number, number];
const dot = (a: V, b: V) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const rsi = (r0: V, rd: V, sr: number): [number, number] => { const a = dot(rd, rd), b = 2 * dot(rd, r0), c = dot(r0, r0) - sr * sr, d = b * b - 4 * a * c;
  return d < 0 ? [1e5, -1e5] : [(-b - Math.sqrt(d)) / (2 * a), (-b + Math.sqrt(d)) / (2 * a)]; };
const ext = (od: [number, number]) => AIR.kRlh.map((k) => Math.exp(-(AIR.kMie * od[1] + k * od[0]))) as V;   // optical depth -> transmittance
const depth = (p: V, d: V): [number, number] => { const L = rsi(p, d, AIR.rAtmos)[1] / 8; let r = 0, m = 0;   // air along a ray
  for (let j = 0; j < 8; j++) { const q: V = [p[0] + d[0] * L * (j + 0.5), p[1] + d[1] * L * (j + 0.5), p[2] + d[2] * L * (j + 0.5)];
    const h = Math.hypot(...q) - AIR.rPlanet; r += Math.exp(-h / AIR.shRlh) * L; m += Math.exp(-h / AIR.shMie) * L; } return [r, m]; };
const O: V = [0, AIR.rPlanet + 10, 0];                                 // the viewer, 10 m up
/** Sunlight reaching the ground (rgb, method units); 0 when the sun is below the horizon. */
export function sunAt(s: V): V { const g = rsi(O, s, AIR.rPlanet); if (g[0] > 0 && g[0] < g[1]) return [0, 0, 0];
  return ext(depth(O, s)).map((t) => t * AIR.iSun) as V; }
/** Sky light on flat ground (rgb): the sky's radiance over the dome, sampled at 24 directions. */
export function skyAt(s: V): V { const out: V = [0, 0, 0], n = 24;
  for (let i = 0; i < n; i++) { const el = Math.asin((i % 3 + 0.5) / 3), az = (Math.floor(i / 3) / 8) * 2 * Math.PI;
    const d: V = [Math.cos(el) * Math.cos(az), Math.sin(el), Math.cos(el) * Math.sin(az)], L = radiance(d, s);
    for (let k = 0; k < 3; k++) out[k] += L[k] * d[1] * 2 * Math.PI / n; } return out; }
function radiance(r: V, s: V): V {                                     // JS copy of the shader's atmosphere()
  const p = rsi(O, r, AIR.rAtmos), g0 = rsi(O, r, AIR.rPlanet); let far = p[1]; if (g0[0] > 0) far = Math.min(far, g0[0]);
  const st = far / 16, mu = dot(r, s), gg = AIR.g * AIR.g, pR = 3 / (16 * Math.PI) * (1 + mu * mu);
  const pM = 3 / (8 * Math.PI) * ((1 - gg) * (mu * mu + 1)) / (Math.pow(1 + gg - 2 * mu * AIR.g, 1.5) * (2 + gg));
  let oR = 0, oM = 0; const tR: V = [0, 0, 0], tM: V = [0, 0, 0];
  for (let i = 0; i < 16; i++) { const q: V = [O[0] + r[0] * st * (i + 0.5), O[1] + r[1] * st * (i + 0.5), O[2] + r[2] * st * (i + 0.5)];
    const h = Math.hypot(...q) - AIR.rPlanet, a = Math.exp(-h / AIR.shRlh) * st, b = Math.exp(-h / AIR.shMie) * st; oR += a; oM += b;
    const sh = rsi(q, s, AIR.rPlanet); if (sh[0] > 0 && sh[0] < sh[1]) continue;
    const j = depth(q, s), at = AIR.kRlh.map((k) => Math.exp(-(AIR.kMie * (oM + j[1]) + k * (oR + j[0]))));
    for (let k = 0; k < 3; k++) { tR[k] += a * at[k]; tM[k] += b * at[k]; } }
  return AIR.kRlh.map((k, i) => AIR.iSun * (pR * k * tR[i] + pM * AIR.kMie * tM[i])) as V;
}
