// Loads the Sculta model and builds the meshes, textures and ray-tracing copy the renderer needs.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { ConvexGeometry } from 'three/addons/geometries/ConvexGeometry.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { GLOW, NOT_IN_PROXY } from './presets.js';

// layer: 0 wood 1 stone 2 plaster 3 fabric 4 glaze 5 metal 6 brick 7 grunge 8 paper 9 organic
const M = (layer, tex, bump, extra = {}) => ({ layer, tex, bump, ...extra });
const WOOD = M(0, .9, .014), PINKSHEEN = [.5, .22, .28];
const MATS = {
  timber_dark: WOOD, timber_mid: WOOD, hinoki: M(0, .8, .002, { cc: .35, defs: ['DECALS'] }), sign_wood: M(0, .7, .005, { cc: .3 }), bamboo: M(0, 1.3, .003, { cc: .25 }), bark: M(9, 1.1, .035),
  stone_light: M(1, .8, .010, { wet: 1, defs: ['MIRROR', 'PAVING'] }), stone_warm: M(1, .8, .010, { wet: 1, defs: ['MIRROR', 'PAVING'] }), mortar: M(1, 1.2, .010, { wet: 1, defs: ['MIRROR', 'PAVING'] }), granite: M(1, 1.4, .004), rock: M(1, 1.1, .012), boulder: M(1, .8, .012), brick: M(6, 1, .03, { defs: ['BRICK'] }),
  plaster: M(2, .7, .018, { defs: ['DECALS'] }), plaster_warm: M(2, .7, .006), kawara: M(4, 1.6, .010), kawara_cap: M(4, 1.6, .003), moss: M(9, 2.6, .022, { sheen: [.05, .08, .02] }), leaf: M(9, 3.2, .03, { sss: .5 }),
  noren: M(3, 3.2, .0014, { sheen: [.45, .16, .22], sss: .6, trans: .35, defs: ['CLOTH', 'NOREN'] }), noren_navy: M(3, 3.2, .0014, { sheen: [.16, .20, .40], sss: .6, trans: .35, defs: ['CLOTH', 'NOREN'] }), seat_red: M(3, 3.4, .001, { sheen: [.42, .12, .12], sss: .4 }),
  steel: M(5, 1.2, .00008, { aniso: .85, rough: .30, metal: 1, defs: ['KITCHEN', 'LOCALCUBE'] }), iron: M(5, 1.5, .001, { rough: .5 }), chrome: M(5, 1, 0, { rough: .02, metal: 1, defs: ['MIRROR'] }), gold: M(5, 2, .0008, { metal: .35, rough: .33 }),
  bowl_red: M(4, 1.5, .0002, { cc: 1, rough: .42 }), lacquer: M(4, 1.5, .0002, { cc: 1, rough: .4 }), glaze_blue: M(4, 1.2, .001, { cc: 1, rough: .4 }), celadon: M(4, 1.5, .0004, { cc: 1, rough: .4 }), sake_green: M(4, 1, .0002, { cc: 1, trans: .4 }), sake_white: M(4, 1, .0003, { cc: .8 }),
  broth: M(4, 3, .0004, { rough: .1, cc: 1 }), noodle: M(4, 4, .0003, { cc: .5, sss: .8 }), egg_white: M(4, 3, .0003, { cc: .5, sss: 1 }), yolk: M(4, 3, .0002, { cc: 1, sss: 1 }), chashu: M(9, 9, .0012, { cc: .5 }), nori: M(9, 9, .0010, {}), scallion: M(9, 9, .0004, { cc: .4, sss: .7 }),
  lantern_red: M(8, 2.2, .002, { trans: .6, defs: ['LANTERN'] }), lantern_pink: M(8, 2.2, .002, { trans: .6, defs: ['LANTERN'] }), shoji: M(8, 1.1, .0012, { trans: .5 }), shoji_pink: M(8, 1.1, .0012, { trans: .5 }), sign_lit: M(8, 1.1, .001),
  straw: M(3, 1.6, .006), rope: M(3, 5, .006), chalkboard: M(2, 1, .001), blossom: M(8, 3, 0, { sss: 1, trans: .55, defs: ['BLOSSOM'] }), blossom_light: M(8, 3, 0, { sss: 1, trans: .55, defs: ['BLOSSOM'] }), blossom_deep: M(8, 3, 0, { sss: 1, trans: .55, defs: ['BLOSSOM'] }), blossom_core: M(9, 2.5, .02, { sss: 1, trans: .3, defs: ['BLOSSOM'] }),
  cat_fur: M(9, 6, 0, { defs: ['FUR', 'CATFUR'], shells: 22 }), cat_skin: M(9, 9, .0003, { sss: 1, defs: ['SKIN'] }), cat_eye: M(4, 1, 0, { rough: .04, defs: ['EYE'] }), whisker: M(4, 1, 0, { whisker: 1 }), koi: M(9, 9, .0008, { cc: .6, defs: ['KOI'] }), bed: M(1, 1.3, .012, { defs: ['BED'] }),
  pinwheel_pink: M(8, 2, 0, { trans: .4 }), pinwheel_white: M(8, 2, 0, { trans: .4 }), naruto_pink: M(8, 2, .0002, { sss: .6 }), naruto: M(4, 2, .0002, { sss: .8 }), straw_pink: M(4, 2, 0, { cc: .5 }),
};
const CLEAR = { glass: ['GLASS', .010], glass_water: ['GLASS', .115, 'LIQUID'], glass_chime: ['GLASS', .012, 'CHIME'] };
export const matInfo = n => MATS[n] || (n.startsWith('toon') ? M(4, 1, 0, { defs: ['TOON'] }) : n.startsWith('ink') ? M(4, 1, 0) : M(4, 1.5, .0006));

export function makeTextures(size = 512) {
  const n = 256, rnd = new Float32Array(n * n); let s = 77; for (let i = 0; i < n * n; i++) { s = (s * 1664525 + 1013904223) >>> 0; rnd[i] = s / 2 ** 32; }
  const vn = (x, y, p) => { const X = Math.floor(x), Y = Math.floor(y); let u = x - X, v = y - Y; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v); const w = (a, b) => rnd[(((a % p) + p) % p) * 7 % n + n * ((((b % p) + p) % p) * 13 % n)]; return (w(X, Y) * (1 - u) + w(X + 1, Y) * u) * (1 - v) + (w(X, Y + 1) * (1 - u) + w(X + 1, Y + 1) * u) * v; };
  const fb = (u, v, f, o = 5) => { let a = .5, r = 0, t = 0; for (let i = 0; i < o; i++) { r += a * vn(u * f, v * f, f); t += a; a *= .55; f *= 2; } return r / t; };
  const L = [
    (u, v) => { const g = fb(u * 1, v, 4, 3), k = vn(u * 48 + g * 9, v * 2, 48) * .6 + vn(u * 128, v * 4, 128) * .4; return [k, .35 + .6 * k * (.6 + .7 * g), g]; },
    (u, v) => { const a = fb(u, v, 6), b = fb(u + .3, v + .7, 40, 2), c = Math.max(0, .36 - vn(u * 34, v * 34, 34)) * 1.6; return [a * .55 + b * .45 - c, .30 + a * .6 + b * .15 - c * .5, a]; },
    (u, v) => { const a = fb(u, v, 5), b = fb(u, v, 64, 2); return [a * .55 + b * .45, .42 + a * .28 + b * .06, a]; },
    (u, v) => { const x = Math.sin(u * 64 * 2 * Math.PI), y = Math.sin(v * 64 * 2 * Math.PI), o = (Math.floor(u * 64) + Math.floor(v * 64)) % 2, k = o ? .5 + .5 * Math.abs(x) : .5 + .5 * Math.abs(y); return [k, .38 + .22 * k + .1 * fb(u, v, 8, 3), fb(u, v, 8, 3)]; },
    (u, v) => { const a = fb(u, v, 8); return [a, .42 + .2 * a, a]; },
    (u, v) => { const a = vn(u * 3, v * 250, 250), b = fb(u, v, 6, 3); return [a, .46 + .1 * a, b]; },
    (u, v) => { const rows = 8, cols = 4, r = Math.floor(v * rows), x = u * cols + (r % 2) * .5, c = Math.floor(x) % cols, fx = Math.abs((x % 1) - .5) * 2, fy = Math.abs((v * rows % 1) - .5) * 2, e = Math.max((fx - .90) / .06, (fy - .80) / .13), k = 1 - Math.min(1, Math.max(0, e)), a = fb(u, v, 24, 3); return [k * (.78 + .2 * a), .2 + .55 * rnd[(c * 31 + r * 97) % 900] + .25 * a, a]; },
    (u, v) => { const a = fb(u, v, 5); return [a, a, a]; },
    (u, v) => { const a = fb(u, v, 90, 2), f = vn(u * 6, v * 160, 160); return [a * .6 + f * .4, .44 + .12 * a, a]; },
    (u, v) => { const a = fb(u, v, 12), b = fb(u, v, 60, 2), r = Math.abs(vn(u * 22 + a * 4, v * 6, 22) - .5) * 2; return [b * .5 + r * .5, .28 + .35 * b + .3 * a, a]; },
  ];
  const d = new Uint8Array(size * size * 4 * L.length); let o = 0;
  for (const f of L) for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) { const [h, a, b] = f(x / size, y / size), g = fb(x / size + .5, y / size, 7, 4); d[o++] = h * 255; d[o++] = a * 255; d[o++] = b * 255; d[o++] = g * 255; }
  const t = new THREE.DataArrayTexture(d, size, size, L.length); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t;
}
export function makeDecals() {
  const S = 512, c = document.createElement('canvas'); c.width = S * 5; c.height = S; const g = c.getContext('2d'); let s = 5; const R = () => (s = (s * 16807) % 2147483647) / 2147483647, F = '"Yuji Syuku",serif';
  const poster = (x, bg, fg, big, small) => { g.fillStyle = bg; g.fillRect(x + 46, 8, S - 92, S - 16); g.strokeStyle = fg; g.lineWidth = 7; g.strokeRect(x + 62, 24, S - 124, S - 48); g.fillStyle = fg; g.textAlign = 'center'; g.font = '118px ' + F; g.fillText(big, x + S / 2, 180); g.font = '46px ' + F; g.fillText(small, x + S / 2, 440); for (let i = 0; i < 4; i++) { g.fillStyle = `rgba(90,60,30,${.05 + R() * .08})`; g.beginPath(); g.arc(x + 80 + R() * 350, R() * S, 30 + R() * 60, 0, 7); g.fill(); } };
  poster(0, '#f7dfe1', '#a81f3c', '桜祭り', '四月一日'); for (let k = 0; k < 5; k++) { g.save(); g.translate(S / 2, 300); g.rotate(k * 1.2566); g.fillStyle = '#e8819b'; g.beginPath(); g.ellipse(0, -44, 26, 42, 0, 0, 7); g.fill(); g.restore(); }
  poster(S, '#f3e3bd', '#1f2c55', '味一番', '醤油らーめん'); g.fillStyle = '#b3221d'; g.beginPath(); g.arc(S * 1.5, 262, 92, 0, Math.PI); g.fill(); g.strokeStyle = '#d9a441'; g.lineWidth = 8; for (let i = 0; i < 5; i++) { g.beginPath(); g.arc(S * 1.5 - 60 + i * 30, 256, 16, Math.PI, 0); g.stroke(); }
  g.save(); g.beginPath(); g.rect(S * 2, 0, S, S); g.clip(); const crack = (x, y, a, w) => { for (let i = 0; i < 26 && w > .6; i++) { const X = x + Math.cos(a) * 22, Y = y + Math.sin(a) * 22; g.strokeStyle = 'rgba(38,28,22,.85)'; g.lineWidth = w; g.beginPath(); g.moveTo(x, y); g.lineTo(X, Y); g.stroke(); x = X; y = Y; a += (R() - .5) * 1.1; w *= .93; if (R() < .22) crack(x, y, a + (R() - .5) * 2, w * .6); } }; crack(S * 2 + 60, 40, .9, 7); g.restore();
  for (let i = 0; i < 26; i++) { const x = S * 3 + 60 + R() * 390, h = 120 + R() * 330, q = g.createLinearGradient(0, 0, 0, h); q.addColorStop(0, `rgba(58,46,30,${.12 + R() * .2})`); q.addColorStop(1, 'rgba(58,46,30,0)'); g.fillStyle = q; g.fillRect(x, 0, 6 + R() * 26, h); }
  g.fillStyle = '#c4202f'; g.beginPath(); g.arc(S * 4.5, S / 2, 225, 0, 7); g.fill(); g.fillStyle = '#fff4e6'; g.textAlign = 'center'; g.font = '250px ' + F; g.fillText('桜', S * 4.5, S / 2 + 88);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 4;
  const D = (x, y, z, w, h, ry) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), ry), new THREE.Vector3(w, h, .3)).invert();
  const P = Math.PI / 2; return { tex: t, mats: [D(3.52, 1.86, -.32, .62, .62, P), D(-3.52, 1.80, -.30, .60, .60, -P), D(3.40, 2.75, -2.7, 1.0, 1.0, P), D(3.52, 2.80, -1.4, 1.7, 1.0, P), D(-2.05, 1.09, .98, .10, .10, 0)] };
}

const flower = () => { const p = [], n = 5, V = (r, a, y) => [r * Math.cos(a), y, r * Math.sin(a)]; for (let k = 0; k < n; k++) { const a = k * 1.25664, r = [V(.030, a - .60, .010), V(.082, a - .36, .030), V(.099, a - .12, .040), V(.084, a, .026), V(.099, a + .12, .040), V(.082, a + .36, .030), V(.030, a + .60, .010)]; for (let i = 0; i < 6; i++) p.push(0, 0, 0, ...r[i + 1], ...r[i]); } const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.computeVertexNormals(); return g; };
const one = new THREE.Matrix4();
function inst(geo, name, mats, colour = null) { const m = new THREE.InstancedMesh(geo, null, mats.length); mats.forEach((x, i) => m.setMatrixAt(i, x)); m.name = name; m.userData.color = colour; m.computeBoundingSphere(); return m; }
// "Vertex paint": how close each vertex is to the foot of its own part
function dirt(g) { const p = g.attributes.position; g.computeBoundingBox(); const { min, max } = g.boundingBox, h = Math.max(max.y - min.y, .001), a = new Float32Array(p.count); if (h > .12) for (let i = 0; i < p.count; i++) a[i] = 1 - (p.getY(i) - min.y) / h; g.setAttribute('aDirt', new THREE.BufferAttribute(a, 1)); }
const grain = g => { g.computeBoundingBox(); const s = g.boundingBox.getSize(new THREE.Vector3()); return s.x > s.y && s.x > s.z ? 0 : s.z > s.y ? 2 : 1; };

export async function loadModel(onProgress) {
  const L = new GLTFLoader(), [main, sharp] = await Promise.all([new Promise((r, j) => L.load('shop.glb', r, e => onProgress(e.loaded), j)), L.loadAsync('shop-sharp.glb')]);
  const gather = root => { root.updateMatrixWorld(true); const map = new Map(); root.traverse(o => { if (!o.isMesh) return; const k = o.geometry.uuid + o.material.uuid; map.has(k) ? map.get(k).push(o) : map.set(k, [o]); }); return [...map.values()]; };
  const meshes = [], fl = flower(), tri = [], col = [], v = new THREE.Vector3(), named = {};
  for (const list of gather(main.scene)) {
    let g = list[0].geometry; const mt = list[0].material, n = mt.name, isPetal = /^petals/.test(list[0].name) || /^petals/.test(list[0].parent.name), mats = list.map(o => o.matrixWorld);
    if (/^blossom(_light|_deep)?$/.test(n) && !isPetal) g = fl;
    if (!NOT_IN_PROXY.test(n)) { const p = g.attributes.position, ix = g.index, N = ix ? ix.count : p.count; for (const m of mats) for (let i = 0; i < N; i++) { v.fromBufferAttribute(p, ix ? ix.getX(i) : i).applyMatrix4(m); tri.push(v.x, v.y, v.z); col.push(mt.color.r, mt.color.g, mt.color.b, GLOW[n] || 0); } }
    if (!g.attributes.aDirt) { dirt(g); g.userData.grain = grain(g); }
    const base = list[0].name.replace(/_\d+$/, ''); let use = mats;
    if (n === 'cat_fur') use = Array.from({ length: matInfo(n).shells }, () => mats[0]);
    const m = inst(g, isPetal ? 'petal' : n, use, mt.color); m.userData.part = base; meshes.push(m); (named[n] ??= []).push(m); if (isPetal) named.petalGeo = [m];
  }
  for (const list of gather(sharp.scene)) { const g = list[0].geometry, n = list[0].material.name; dirt(g); g.userData.grain = grain(g); const m = inst(g, n, list.map(o => o.matrixWorld), list[0].material.color); m.userData.part = list[0].name.replace(/_\d+$/, ''); m.userData.sharp = true; meshes.push(m); }
  const sharpParts = new Set(meshes.filter(m => m.userData.sharp).map(m => m.userData.part)); for (const m of meshes) if (!m.userData.sharp && sharpParts.has(m.userData.part)) m.userData.bevelled = true;

  // pond bed, boulder, bubbles, crystal and dust are made here because they move or are generated
  const bed = new THREE.CircleGeometry(1, 96, 0, Math.PI * 2), rings = 26, P = [0, -.42, 0], I = []; bed.dispose(); const seg = 96;
  for (let r = 1; r <= rings; r++) for (let a = 0; a < seg; a++) { const t = r / rings, A = a / seg * Math.PI * 2, k = 1.035 * t, y = -.42 + .50 * Math.pow(t, 3.2) + .018 * Math.sin(A * 7 + r) * t; P.push(1.62 * k * Math.cos(A), y, 1.92 * k * Math.sin(A)); if (r === 1) I.push(0, 1 + (a + 1) % seg, 1 + a); else { const p = 1 + (r - 2) * seg, q = 1 + (r - 1) * seg, b = (a + 1) % seg; I.push(p + a, p + b, q + a, p + b, q + b, q + a); } }
  const bg = new THREE.BufferGeometry(); bg.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); bg.setIndex(I); bg.computeVertexNormals(); dirt(bg); bg.userData.grain = 1; const pond = new THREE.Matrix4().makeTranslation(8.5, 0, -.4);
  const bedM = inst(bg, 'bed', [pond], new THREE.Color(.45, .38, .26)); meshes.push(bedM);
  { const p = bg.attributes.position; for (const i of I) { tri.push(p.getX(i) + 8.5, p.getY(i), p.getZ(i) - .4); col.push(.32, .28, .18, 0); } }
  const B = new THREE.Matrix4().compose(new THREE.Vector3(9.72, .30, -2.75), new THREE.Quaternion().setFromEuler(new THREE.Euler(.1, .6, 0)), new THREE.Vector3(.72, .52, .60)); const smooth = d => { let g = new THREE.IcosahedronGeometry(1, d); g.deleteAttribute('uv'); g.deleteAttribute('normal'); g = mergeVertices(g); g.computeVertexNormals(); dirt(g); g.userData.grain = 1; return g; };
  const boulderHi = inst(smooth(44), 'boulder', [B], new THREE.Color(.17, .17, .18)), boulderLo = inst(smooth(2), 'boulder', [B], new THREE.Color(.17, .17, .18)); boulderLo.userData.low = boulderHi.userData.high = true; meshes.push(boulderHi, boulderLo);
  const clear = [];
  for (const n of Object.keys(CLEAR)) for (const m of named[n] || []) { meshes.splice(meshes.indexOf(m), 1); m.userData.clear = CLEAR[n]; clear.push(m); }
  const wg = new THREE.CircleGeometry(1, 80); wg.rotateX(-Math.PI / 2); wg.scale(1.62, 1, 1.92); dirt(wg); const water = inst(wg, 'water', [pond.clone().setPosition(8.5, -.06, -.4)], new THREE.Color(.05, .2, .2)); water.userData.clear = ['WATER', 0]; clear.unshift(water);
  const gp = []; const ring = (n, r, y, o) => { for (let i = 0; i < n; i++) { const a = (i + o) / n * Math.PI * 2; gp.push(new THREE.Vector3(r * Math.cos(a), y, r * Math.sin(a))); } }; ring(8, .021, .021, .5); ring(8, .036, .006, 0); gp.push(new THREE.Vector3(0, -.034, 0)); const gg = new ConvexGeometry(gp); gg.deleteAttribute('uv'); dirt(gg); const gemC = new THREE.Vector3(.12, 1.146 + .036, .76), gem = inst(gg, 'gem', [new THREE.Matrix4().setPosition(gemC)], new THREE.Color(.9, .95, 1)); const planes = []; { const q = gg.attributes.position, a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(); for (let i = 0; i < q.count; i += 3) { a.fromBufferAttribute(q, i); b.fromBufferAttribute(q, i + 1).sub(a); c.fromBufferAttribute(q, i + 2).sub(a); const n = b.cross(c).normalize(), w = n.dot(a); if (!planes.some(p => p.x * n.x + p.y * n.y + p.z * n.z > .9995)) planes.push(new THREE.Vector4(n.x, n.y, n.z, w)); } } gem.userData.clear = ['GEM', 0]; clear.push(gem);
  const bub = new THREE.SphereGeometry(1, 40, 26); bub.deleteAttribute('uv'); dirt(bub); const bubbles = inst(bub, 'bubble', Array.from({ length: 14 }, () => one), new THREE.Color(1, 1, 1)); bubbles.frustumCulled = false; bubbles.userData.clear = ['BUBBLE', 0]; bubbles.userData.moving = true; clear.push(bubbles);
  const petals = inst(named.petalGeo[0].geometry, 'petal', Array.from({ length: 150 }, () => one), new THREE.Color(.98, .45, .58)); petals.frustumCulled = false; petals.userData.moving = true; meshes.push(petals);
  const koiGeo = named.koi[0].geometry; meshes.splice(meshes.indexOf(named.koi[0]), 1); const koi = inst(koiGeo, 'koi', Array.from({ length: 5 }, () => one), new THREE.Color(1, 1, 1)); koi.frustumCulled = false; koi.userData.moving = true; meshes.push(koi);
  const wheel = []; for (const n of ['pinwheel_pink', 'pinwheel_white']) for (const m of named[n]) { m.setMatrixAt(0, one); m.frustumCulled = false; m.userData.spin = true; wheel.push(m); }
  const dp = new Float32Array(1400 * 3); for (let i = 0; i < 1400; i++) { dp[i * 3] = Math.random(); dp[i * 3 + 1] = Math.random(); dp[i * 3 + 2] = Math.random(); } const dg = new THREE.BufferGeometry(); dg.setAttribute('position', new THREE.BufferAttribute(dp, 3));
  return { meshes, clear, water, planes, gemC, bubbles, petals, koi, wheel, dust: dg, proxy: { tri: new Float32Array(tri), col: new Float32Array(col) } };
}
