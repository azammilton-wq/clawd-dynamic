// Path-traces bounced light through the shop into a grid of light probes. Usage: node bake.mjs <shop.glb> <out.bin> <dir with node_modules>
import fs from 'node:fs'; import { Worker, isMainThread, workerData, parentPort } from 'node:worker_threads'; import { createRequire } from 'node:module'; import { pathToFileURL, fileURLToPath } from 'node:url'; import os from 'node:os';
import { PRESETS, LAMPS, GRID, GLOW, NOT_IN_PROXY } from '../viewer/js/presets.js';
const [glb, out, mods] = isMainThread ? process.argv.slice(2) : workerData.args, SLOTS = 21;   // 3 presets x (sky, bounce) x rgb, then 3 of lamp visibility
const [nx, ny, nz] = GRID.dim, NP = nx * ny * nz;
if (isMainThread) {
  const t0 = Date.now(), W = os.cpus().length, data = new Float32Array(new SharedArrayBuffer(NP * SLOTS * 16)), ok = new Uint8Array(new SharedArrayBuffer(NP));
  await Promise.all(Array.from({ length: W }, (_, i) => new Promise((res, rej) => new Worker(fileURLToPath(import.meta.url), { workerData: { args: [glb, out, mods], i, W, data, ok } }).on('exit', res).on('error', rej))));
  // Probes buried in walls borrow from their valid neighbours, so dark cells do not leak into rooms.
  const at = (x, y, z) => x + nx * (y + ny * z); let bad = 0;
  for (let pass = 0; pass < 6; pass++) { const add = [];
    for (let z = 0; z < nz; z++) for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) { const p = at(x, y, z); if (ok[p]) continue; if (!pass) bad++; const near = [];
      for (const [a, b, c] of [[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]) { const X = x + a, Y = y + b, Z = z + c; if (X >= 0 && Y >= 0 && Z >= 0 && X < nx && Y < ny && Z < nz && ok[at(X, Y, Z)]) near.push(at(X, Y, Z)); }
      if (near.length) add.push([p, near]); }
    for (const [p, near] of add) { for (let k = 0; k < SLOTS * 4; k++) data[p * SLOTS * 4 + k] = near.reduce((s, q) => s + data[q * SLOTS * 4 + k], 0) / near.length; ok[p] = 1; } }
  const { DataUtils } = await import(pathToFileURL(mods + '/node_modules/three/build/three.module.js')), h = new Uint16Array(NP * SLOTS * 4);
  for (let s = 0; s < SLOTS; s++) for (let p = 0; p < NP; p++) for (let c = 0; c < 4; c++) h[(s * NP + p) * 4 + c] = DataUtils.toHalfFloat(data[(p * SLOTS + s) * 4 + c]);
  fs.writeFileSync(out, Buffer.from(h.buffer)); console.log('probes', NP, 'buried', bad, 'seconds', (Date.now() - t0) / 1000);
} else {
  const T = await import(pathToFileURL(mods + '/node_modules/three/build/three.module.js')); createRequire(mods + '/x.js');
  const { MeshBVH } = await import(pathToFileURL(mods + '/node_modules/three-mesh-bvh/build/index.module.js'));
  const f = fs.readFileSync(glb), jl = f.readUInt32LE(12), j = JSON.parse(f.subarray(20, 20 + jl)), bin = f.subarray(28 + jl);
  const acc = i => { const a = j.accessors[i], v = j.bufferViews[a.bufferView], n = a.count * { SCALAR: 1, VEC3: 3 }[a.type], A = { 5126: Float32Array, 5125: Uint32Array, 5123: Uint16Array }[a.componentType], o = (v.byteOffset || 0) + (a.byteOffset || 0); return new A(bin.buffer.slice(bin.byteOffset + o, bin.byteOffset + o + n * A.BYTES_PER_ELEMENT)); };
  const pos = [], col = [];
  const walk = (i, M) => { const n = j.nodes[i], m = new T.Matrix4(); n.matrix ? m.fromArray(n.matrix) : m.compose(new T.Vector3(...(n.translation || [0,0,0])), new T.Quaternion(...(n.rotation || [0,0,0,1])), new T.Vector3(...(n.scale || [1,1,1]))); m.premultiply(M);
    if (n.mesh != null) for (const p of j.meshes[n.mesh].primitives) { const mt = j.materials[p.material]; if (NOT_IN_PROXY.test(mt.name)) continue; const P = acc(p.attributes.POSITION), I = p.indices != null ? acc(p.indices) : P.map((_, k) => k).subarray(0, P.length / 3), c = mt.pbrMetallicRoughness.baseColorFactor, g = GLOW[mt.name] || 0, v = new T.Vector3();
      for (const q of I) { v.fromArray(P, q * 3).applyMatrix4(m); pos.push(v.x, v.y, v.z); } for (let k = 0; k < I.length / 3; k++) col.push(c[0], c[1], c[2], g); }
    for (const c of n.children || []) walk(c, m); };
  for (const r of j.scenes[0].nodes) walk(r, new T.Matrix4());
  const geo = new T.BufferGeometry(); geo.setAttribute('position', new T.BufferAttribute(new Float32Array(pos), 3)); const bvh = new MeshBVH(geo, { indirect: true });
  const ray = new T.Ray(), { i: wi, W, data, ok } = workerData; let s = 1 + wi * 7919; const R = () => { s = (s + 0x6D2B79F5) | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  const cast = (o, d, far = Infinity) => { ray.origin.copy(o); ray.direction.copy(d); return bvh.raycastFirst(ray, T.DoubleSide, 0, far); };
  const sky = (P, d) => { const k = Math.min(1, Math.max(0, d.y * 1.5)); return d.y < 0 ? P.gnd : P.hor.map((h, c) => h + (P.top[c] - h) * k ** 0.6); };
  const suns = PRESETS.map(p => new T.Vector3(...p.sun)), lv = LAMPS.map(l => new T.Vector3(l[0], l[1], l[2])), o = new T.Vector3(), d = new T.Vector3(), q = new T.Vector3(), nn = new T.Vector3(), L = new T.Vector3(), RAYS = 96;
  const lampSeen = (from, k) => { L.copy(lv[k]).sub(from); const dist = L.length(); L.divideScalar(dist); return !cast(from, L, Math.max(0, dist - LAMPS[k][3] - 0.12)); };
  for (let p = wi; p < NP; p += W) { const x = p % nx, y = (p / nx | 0) % ny, z = p / nx / ny | 0; let back = 0; const base = p * SLOTS * 4, S = new Float64Array(SLOTS * 4), P0 = new T.Vector3(GRID.min[0] + x * GRID.step, GRID.min[1] + y * GRID.step, GRID.min[2] + z * GRID.step);
    for (let r = 0; r < RAYS; r++) { const u = 1 - 2 * (r + R()) / RAYS, a = r * 2.399963 + R() * 0.6, w = Math.sqrt(1 - u * u), D = [w * Math.cos(a), u, w * Math.sin(a)]; o.copy(P0); d.set(...D);
      const thr = [1, 1, 1], acc3 = PRESETS.map(() => [0, 0, 0]); let slot = 0;
      for (let b = 0; b < 4; b++) { const h = cast(o, d);
        if (!h) { PRESETS.forEach((pr, i) => { const c = sky(pr, d); for (let k = 0; k < 3; k++) acc3[i][k] += thr[k] * c[k]; }); if (!b) slot = -1; break; }
        const fc = h.faceIndex * 4; nn.copy(h.face.normal); if (nn.dot(d) > 0) { nn.negate(); if (!b) back++; }
        q.copy(h.point).addScaledVector(nn, 0.004); const em = col[fc + 3];
        const li = Math.random() * LAMPS.length | 0, l = LAMPS[li]; L.copy(lv[li]).sub(q); const dd = Math.max(L.length(), l[3]), cl = nn.dot(L) / dd, seen = cl > 0 && lampSeen(q, li) ? cl / (dd * dd) * LAMPS.length * l[7] : 0;
        PRESETS.forEach((pr, i) => { const cs = nn.dot(suns[i]), sv = cs > 0 && !cast(q, suns[i]) ? cs : 0; for (let k = 0; k < 3; k++) { const al = col[fc + k]; acc3[i][k] += thr[k] * (al * em * pr.emi * (em > 5 ? 0 : 1) + al / Math.PI * (pr.sunCol[k] * sv + l[4 + k] * seen * pr.lamp)); } });
        for (let k = 0; k < 3; k++) thr[k] *= col[fc + k]; if (Math.max(...thr) < 0.03) break;
        const v = 1 - 2 * R(), g = R() * 6.2832, e = Math.sqrt(1 - v * v); d.set(nn.x + e * Math.cos(g), nn.y + v, nn.z + e * Math.sin(g)).normalize(); o.copy(q); }
      PRESETS.forEach((_, i) => { for (let k = 0; k < 3; k++) { const m = ((i * 2 + (slot ? 0 : 1)) * 3 + k) * 4, v = Math.min(acc3[i][k], 12) / RAYS; S[m] += Math.PI * v; for (let c = 0; c < 3; c++) S[m + 1 + c] += 2 * Math.PI * v * D[c]; } }); }
    for (let k = 0; k < LAMPS.length; k++) { let c = 0; for (let e = 0; e < 6; e++) { o.copy(P0).add(d.set(R() - .5, R() - .5, R() - .5).multiplyScalar(GRID.step * 0.8)); c += lampSeen(o, k) ? 1 : 0; } S[18 * 4 + k] = c / 6; }
    for (let k = 0; k < SLOTS * 4; k++) data[base + k] = S[k]; ok[p] = back / RAYS < 0.22 ? 1 : 0; }
}
