// Scene tap for the Rust renderer (blockfast). With inputProps { tap: "http://127.0.0.1:port" } the canvas gets this
// stand-in for THREE.WebGLRenderer: "drawing" a frame sends the scene (geometry, textures, instances, lights, camera)
// to a local collector. Nothing is drawn here. Big arrays are sent once, named by a hash of their bytes.
import React, { useLayoutEffect } from "react";
import * as THREE from "three";
import { getInputProps } from "remotion";
import { useThree } from "@react-three/fiber";

export const tapUrl = () => (getInputProps() as { tap?: string }).tap;
const post = (path: string, body: ArrayBuffer | string) => { const x = new XMLHttpRequest(); x.open("POST", `${tapUrl()}/${path}`, false); x.send(body); if (x.status !== 200) throw new Error("tap " + path + " " + x.status); };
const sent = new Set<string>();
const hash = (u: Uint8Array) => { // two 32-bit lanes over words, plus length
  const n = u.byteLength >> 2, w = new Uint32Array(u.buffer, u.byteOffset, n); let a = 0x811c9dc5, b = 0x9e3779b9;
  for (let i = 0; i < n; i++) { a = Math.imul(a ^ w[i], 0x01000193); a ^= a >>> 15; b = Math.imul(b + w[i], 0x85ebca6b); b = (b << 13) | (b >>> 19); }
  return (a >>> 0).toString(16) + (b >>> 0).toString(16) + u.byteLength.toString(16);
};
const blob = (kind: string, buf: ArrayBuffer) => { const h = kind + hash(new Uint8Array(buf)); if (!sent.has(h)) { post("blob/" + h, buf); sent.add(h); } return h; };

const geoCache = new WeakMap<THREE.BufferGeometry, { v: string; h: string }>();
const geo = (g: THREE.BufferGeometry) => {
  const P = g.attributes.position; if (!P) return null;
  const v = Object.values(g.attributes).map((a) => (a as THREE.BufferAttribute).version).join() + "/" + (g.index?.version ?? "") + "/" + P.count, c = geoCache.get(g); if (c?.v === v) return c.h;
  const nv = P.count, N = g.attributes.normal, U = g.attributes.uv, C = g.attributes.color, ix = g.index, ni = ix ? ix.count : nv;
  const f = new ArrayBuffer(16 + nv * 11 * 4 + ni * 4), hd = new Uint32Array(f, 0, 4); hd.set([nv, ni, (N ? 1 : 0) | (U ? 2 : 0) | (C ? 4 : 0), 0]);
  const F = new Float32Array(f, 16, nv * 11), I = new Uint32Array(f, 16 + nv * 44, ni);
  for (let i = 0; i < nv; i++) { const o = i * 11; F[o] = P.getX(i); F[o + 1] = P.getY(i); F[o + 2] = P.getZ(i); if (N) { F[o + 3] = N.getX(i); F[o + 4] = N.getY(i); F[o + 5] = N.getZ(i); } if (U) { F[o + 6] = U.getX(i); F[o + 7] = U.getY(i); } F[o + 8] = C ? C.getX(i) : 1; F[o + 9] = C ? C.getY(i) : 1; F[o + 10] = C ? C.getZ(i) : 1; }
  for (let i = 0; i < ni; i++) I[i] = ix ? ix.getX(i) : i;
  const h = blob("g", f); geoCache.set(g, { v, h }); return h;
};
const pxCache = new WeakMap<object, { v: number; h: string | null }>();
const cv = document.createElement("canvas");
const pixels = (t: THREE.Texture) => {
  const im = t.image as (HTMLImageElement & { data?: Uint8Array }) | null; if (!im || !im.width) return null;
  const c = pxCache.get(im); if (c && c.v === t.version) return c.h;
  const w = im.width, h = im.height; let d: Uint8ClampedArray | Uint8Array;
  if (im.data) d = im.data; else { cv.width = w; cv.height = h; const x = cv.getContext("2d", { willReadFrequently: true })!; x.clearRect(0, 0, w, h); x.drawImage(im, 0, 0); d = x.getImageData(0, 0, w, h).data; }
  if (d.length !== w * h * 4) return null;
  const b = new ArrayBuffer(8 + d.length); new Uint32Array(b, 0, 2).set([w, h]); new Uint8Array(b, 8).set(d); const k = blob("t", b); pxCache.set(im, { v: t.version, h: k }); return k;
};
const tex = (t: THREE.Texture | null | undefined) => {
  if (!t) return null; const p = pixels(t); if (!p) return null; if (t.matrixAutoUpdate) t.updateMatrix();
  return { p, m: t.matrix.elements.slice(), flip: t.flipY, wrap: [t.wrapS === THREE.RepeatWrapping, t.wrapT === THREE.RepeatWrapping], linear: t.magFilter === THREE.LinearFilter, mip: t.generateMipmaps && t.minFilter !== THREE.NearestFilter && t.minFilter !== THREE.LinearFilter, srgb: t.colorSpace === THREE.SRGBColorSpace };
};
type AnyMat = THREE.MeshLambertMaterial & { size?: number; sizeAttenuation?: boolean; rotation?: number };
const mat = (m0: THREE.Material) => {
  const m = m0 as AnyMat, lit = /Lambert|Phong|Standard|Physical/.test(m.type);
  return { type: m.type, lit, color: m.color ? m.color.toArray() : [1, 1, 1], map: tex(m.map), alphaMap: tex(m.alphaMap), emissive: m.emissive ? m.emissive.clone().multiplyScalar(m.emissiveIntensity ?? 1).toArray() : [0, 0, 0], emap: tex(m.emissiveMap), opacity: m.opacity, transparent: m.transparent, alphaTest: m.alphaTest, side: m.side, vc: m.vertexColors, fog: (m as { fog?: boolean }).fog !== false, dw: m.depthWrite, dt: m.depthTest, blend: m.blending, cw: m.colorWrite, size: m.size, att: m.sizeAttenuation, rot: m.rotation ?? 0, bias: m.polygonOffset ? m.polygonOffsetUnits + m.polygonOffsetFactor : 0, v: m.userData.vivid ?? null };
};
type Obj = Omit<THREE.Mesh, "type"> & Omit<THREE.InstancedMesh, "type" | "material"> & { type: string; isSprite?: boolean; isInstancedMesh?: boolean; isMesh?: boolean; color: THREE.Color; intensity: number; distance: number; decay: number; groundColor: THREE.Color; target: THREE.Object3D; shadow?: THREE.LightShadow };
const unknown = new Set<string>();
const draw = (scene: THREE.Scene, cam: THREE.PerspectiveCamera) => {
  scene.updateMatrixWorld(); if (!cam.parent) cam.updateMatrixWorld();
  const mats: object[] = [], mi = new Map<THREE.Material, number>(), items: object[] = [], lights: object[] = [];
  const M = (m: THREE.Material) => { let i = mi.get(m); if (i === undefined) { i = mats.length; mats.push(mat(m)); mi.set(m, i); } return i; };
  const walk = (o0: THREE.Object3D) => {
    const o = o0 as unknown as Obj; if (!o.visible) return;
    if ((o as { isLight?: boolean }).isLight) {
      const p = new THREE.Vector3().setFromMatrixPosition(o.matrixWorld).toArray(), c = o.color.clone().multiplyScalar(o.intensity).toArray();
      if ((o as { isPointLight?: boolean }).isPointLight) lights.push({ t: "point", p, c, dist: o.distance, decay: o.decay });
      else if ((o as { isHemisphereLight?: boolean }).isHemisphereLight) lights.push({ t: "hemi", c, g: (o.groundColor as THREE.Color).clone().multiplyScalar(o.intensity).toArray() });
      else if ((o as { isDirectionalLight?: boolean }).isDirectionalLight) { const q = new THREE.Vector3().setFromMatrixPosition(o.target.matrixWorld), S = o.shadow?.camera as THREE.OrthographicCamera; lights.push({ t: "dir", p, q: q.toArray(), c, shadow: o.castShadow, r: S?.right ?? 0, far: S?.far ?? 200 }); }
      else if ((o as { isAmbientLight?: boolean }).isAmbientLight) lights.push({ t: "hemi", c, g: c }); else unknown.add(o.type);
    } else if ((o.isMesh || o.isSprite || (o as { isPoints?: boolean }).isPoints || (o as { isLineSegments?: boolean }).isLineSegments) && o.material) {
      const ms = Array.isArray(o.material) ? o.material : [o.material];
      if (ms.some((m) => m.type === "ShaderMaterial" || m.type === "RawShaderMaterial")) { if (!o.userData.tapSky) unknown.add("ShaderMaterial"); }
      else if (ms.some((m) => m.visible) && !(o.isInstancedMesh && !o.count)) {
        const it: Record<string, unknown> = { k: o.isSprite ? "sprite" : (o as { isPoints?: boolean }).isPoints ? "points" : (o as { isLineSegments?: boolean }).isLineSegments ? "lines" : "mesh", w: o.matrixWorld.toArray(), mat: ms.map(M), ro: o.renderOrder, cs: o.castShadow, rs: o.receiveShadow };
        if (o.isSprite) it.center = [(o as unknown as { center: THREE.Vector2 }).center.x, (o as unknown as { center: THREE.Vector2 }).center.y]; else {
          it.g = geo(o.geometry); if (Array.isArray(o.material)) it.groups = o.geometry.groups.map((g) => [g.start, g.count, g.materialIndex ?? 0]); const dr = o.geometry.drawRange; if (dr.start || dr.count !== Infinity) it.range = [dr.start, Math.min(dr.count, 1e9)]; }
        if (o.isInstancedMesh) { const a = (o.instanceMatrix.array as Float32Array).slice(0, o.count * 16); it.n = o.count; it.i = blob("i", a.buffer as ArrayBuffer); if (o.instanceColor) it.ic = blob("c", (o.instanceColor.array as Float32Array).slice(0, o.count * 3).buffer as ArrayBuffer); }
        if (o.isSprite || it.g) items.push(it);
      }
    }
    for (const c of o.children) walk(c);
  };
  walk(scene);
  const t = scene.userData.tap; if (!t) return;
  post(`frame/${t.frame}/${t.index}`, JSON.stringify({ ...t, cam: { w: cam.matrixWorld.toArray(), p: cam.projectionMatrix.toArray(), near: cam.near, far: cam.far, fov: cam.fov }, fog: scene.fog ? { c: scene.fog.color.toArray(), near: (scene.fog as THREE.Fog).near, far: (scene.fog as THREE.Fog).far } : null, mats, items, lights, unknown: [...unknown] }));
};

export const tapRenderer = (p: { canvas: HTMLCanvasElement | OffscreenCanvas }) => {
  const no = () => undefined, sz = new THREE.Vector2(1080, 1920);
  return { domElement: p.canvas, render: (s: THREE.Scene, c: THREE.PerspectiveCamera) => draw(s, c), setSize: no, setPixelRatio: no, getPixelRatio: () => 1, getSize: (v: THREE.Vector2) => v.copy(sz), getDrawingBufferSize: (v: THREE.Vector2) => v.copy(sz), setClearColor: no, setClearAlpha: no, clear: no, dispose: no, forceContextLoss: no, setRenderTarget: no, getRenderTarget: () => null, compile: no, setAnimationLoop: no, getContext: () => null, initTexture: no,
    capabilities: { getMaxAnisotropy: () => 16, isWebGL2: true, maxTextureSize: 8192 }, extensions: { has: () => true, get: () => null }, info: { render: {}, memory: {}, autoReset: true }, renderLists: { dispose: no }, properties: { get: () => ({}) }, shadowMap: { enabled: true, type: 2, autoUpdate: true, needsUpdate: false }, xr: { enabled: false, isPresenting: false, addEventListener: no, removeEventListener: no, setAnimationLoop: no }, outputColorSpace: THREE.SRGBColorSpace, toneMapping: THREE.NoToneMapping, toneMappingExposure: 1, autoClear: true } as unknown as THREE.WebGLRenderer;
};
/** the numbers the Rust side needs that are not objects in the scene: look, water, wave, screen flash, dissolve */
export const TapInfo: React.FC<{ info: Record<string, unknown> }> = ({ info }) => { const { scene } = useThree(); useLayoutEffect(() => { scene.userData.tap = info; }); return null; };
