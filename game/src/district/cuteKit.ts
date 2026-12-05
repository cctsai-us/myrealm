// Cute building kit, merged (owner 12-05): the same parts as CuteBuilding.tsx, built as plain geometries so a whole town of
// them merges into a few draw calls (iPhone 11). Parts come out in metres around the building's foot, front = +z.
import * as THREE from 'three';                                         // geometries, matrices
export type Style = { wall: string; trim: string; awning: [string, string]; sign_bg: string; sign_fg: string; roof: string };   // Metros look.styles
export type Part = 'wall' | 'trim' | 'glass' | 'dark' | 'leaf' | 'awn' | 'sign';

export function cuteParts(floors: number, w: number, d: number, floorH: number, st: Style, add: (p: Part, g: THREE.BufferGeometry) => void) {
  const H = floors * floorH, f = d / 2, wins = Math.max(1, Math.floor(w / 2.4));
  const box = (p: Part, sx: number, sy: number, sz: number, x: number, y: number, z: number) => add(p, new THREE.BoxGeometry(sx, sy, sz).translate(x, y, z));
  const quad = (p: Part, sx: number, sy: number, x: number, y: number, z: number, rx = 0) => add(p, new THREE.PlaneGeometry(sx, sy).rotateX(rx).translate(x, y, z));
  box('wall', w, H, d, 0, H / 2, 0);                                     // the body
  quad('glass', w * 0.8, floorH * 0.7, 0, floorH * 0.45, f + 0.02);      // shop glass
  quad('trim', 1.1, floorH * 0.7, 0, floorH * 0.35, f + 0.03);           // door
  quad('awn', w * 0.9, 1.4, 0, floorH * 0.88, f + 0.6, -0.45);           // awning
  quad('sign', Math.min(w * 0.85, 2.7), 0.9, 0, floorH * 1.05, f + 0.9); // signboard (招租中 until someone leases it)
  for (let fl = 1; fl < floors; fl++) for (let i = 0; i < wins; i++) {   // upper floors: framed windows, balconies, AC
    const x = (i - (wins - 1) / 2) * (w / wins), y = fl * floorH + floorH * 0.55;
    quad('trim', 1.5, 1.5, x, y, f + 0.03); quad('glass', 1.2, 1.2, x, y, f + 0.05);
    if (i % 2 === 0) { box('trim', 1.9, 0.12, 1, x, y - 0.85, f + 0.5); add('leaf', new THREE.IcosahedronGeometry(0.3, 0).translate(x - 0.5, y - 0.6, f + 0.8)); }
    else box('dark', 0.8, 0.5, 0.5, x + 0.9, y - 0.5, f + 0.3); }
  if (st.roof === 'gable') add('trim', new THREE.ExtrudeGeometry(new THREE.Shape([new THREE.Vector2(-w / 2 - 0.4, 0), new THREE.Vector2(w / 2 + 0.4, 0),
    new THREE.Vector2(0, w * 0.4)]), { depth: d + 0.4, bevelEnabled: false }).translate(0, H + 0.3, -d / 2 - 0.2));   // pitched roof
  else if (st.roof === 'garden') for (let i = 0; i < 5; i++) add('leaf', new THREE.IcosahedronGeometry(0.7, 0).translate((i - 2) * w / 6, H + 0.5, ((i * 7) % 3 - 1) * d / 4));
  else box('dark', 1.4, 1.6, 1.4, w * 0.25, H + 0.8, 0);                // water tank
  box('trim', w + 0.3, 0.3, d + 0.3, 0, H + 0.15, 0);                   // roof edge
}

export function stripes(a: string, b: string) {                         // awning cloth
  const c = document.createElement('canvas'); c.width = 64; c.height = 8; const g = c.getContext('2d')!;
  for (let i = 0; i < 8; i++) { g.fillStyle = i % 2 ? b : a; g.fillRect(i * 8, 0, 8, 8); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.magFilter = THREE.NearestFilter; return t; }

export function board(text: string, bg: string, fg: string) {          // a horizontal signboard face
  const n = [...text].length, c = document.createElement('canvas'); c.width = 128 * Math.max(3, n); c.height = 128; const g = c.getContext('2d')!;
  g.fillStyle = bg; g.fillRect(0, 0, c.width, c.height); g.strokeStyle = fg; g.lineWidth = 10; g.strokeRect(8, 8, c.width - 16, c.height - 16);
  g.fillStyle = fg; g.font = 'bold 96px "Noto Sans TC", sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
  [...text].forEach((ch, i) => g.fillText(ch, c.width / 2 - (n - 1) * 64 + i * 128, 64));
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; }
