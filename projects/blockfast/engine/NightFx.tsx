// The Night Chests: chests that move, open, flip over and float, items that rise out of them, and ropes between them.
import React, { useMemo } from "react";
import * as THREE from "three";
import { useThree } from "@react-three/fiber";
import { useMcFrame } from "./mcTime";
import { vividOn } from "./Vivid";
import { blockObject } from "./Actors";
import { itemMesh } from "./props/Item";
import { CHEST_TEX, chestElements } from "./geometry";
import { pathAt, type PathKey } from "./direction";
import type { FxTex } from "./fxTextures";
import { BlockMeshes, type LoadedWorld } from "./VoxelWorld";
import type { CBlock } from "./types";

type V3 = [number, number, number];
type Keys = [number, number][];
export type NightDir = {
  /** open = [frame, degrees]; pitch / roll = [frame, degrees] about the chest's middle; pop = frame it appears */
  chests?: { id: string; path: PathKey[]; open?: Keys; pitch?: Keys; roll?: Keys; pop?: number; scale?: number }[];
  /** a flat item: hovering at a path, turning slowly; show = [frame, 0..1] size keys */
  items?: { item: string; path: PathKey[]; show?: Keys; size?: number; spin?: number; yaw?: number }[];
  /** a blocky wave rolling toward +z over the sea wall: f0 -> f1, crest from z0 to z1, amp blocks high on top of `base` [frame, y] */
  wave?: { f0: number; f1: number; z0: number; z1: number; amp: number; base: Keys; x0: number; x1: number };
  /** another staged set drawn as one solid thing that can move, tilt and change size: its own (0,0,0) sits at the path's `at`.
   *  Rise it out of the ground to make it grow. roll / pitch in degrees about its origin; facing 0 = as built */
  movers?: { set: string; path: PathKey[]; pitch?: Keys; roll?: Keys; scale?: Keys }[];
  /** falling snow in a box around the camera: k = [frame, 0..1] amount, wind = blocks per second sideways */
  snow?: { k: Keys; wind?: number; n?: number };
  /** a rope between two points, or chest ids with an offset */
  ropes?: { a: V3 | { chest: string; off: V3 }; b: V3 | { chest: string; off: V3 }; sag?: number; f0?: number; r?: number }[];
};
const at = (k: Keys | undefined, f: number, d = 0) => {
  if (!k?.length) return d;
  if (f <= k[0][0]) return k[0][1];
  for (let i = 1; i < k.length; i++) if (f <= k[i][0]) { const u = (f - k[i - 1][0]) / Math.max(1e-6, k[i][0] - k[i - 1][0]), s = u * u * (3 - 2 * u); return k[i - 1][1] + (k[i][1] - k[i - 1][1]) * s; }
  return k[k.length - 1][1];
};
const RAD = Math.PI / 180;
const wood = new THREE.MeshLambertMaterial({ color: "#6b4a22" }), dark = new THREE.MeshLambertMaterial({ color: "#3a2710", side: THREE.DoubleSide });
const box = (w: number, h: number, d: number, x: number, y: number, z: number, m: THREE.Material) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w / 16, h / 16, d / 16), m); b.position.set(x / 16, y / 16, z / 16); b.castShadow = b.receiveShadow = true; return b; };
const part = (n: number[], fx: FxTex) => { const e = chestElements(); const b: CBlock = { key: "night:" + n.join(), id: "chest", shape: "model", layer: "cutout", tint: null, rotX: 0, rotY: 0, light: 0, positions: [], elements: n.map((i) => e[i]) }; return blockObject(b, fx.tex); };

const Chest: React.FC<{ s: NonNullable<NightDir["chests"]>[number]; fx: FxTex; f: number }> = ({ s, fx, f }) => {
  const o = useMemo(() => {
    const body = new THREE.Group(), lid = new THREE.Group();
    body.add(part([0], fx));
    // the hollow inside: a floor, four inner walls and the rim
    const fl = new THREE.Mesh(new THREE.PlaneGeometry(12 / 16, 12 / 16), dark); fl.rotation.x = -Math.PI / 2; fl.position.y = 1.2 / 16; fl.receiveShadow = true; body.add(fl);
    body.add(box(14, 8, 1, 0, 5.05, 6.45, wood), box(14, 8, 1, 0, 5.05, -6.45, wood), box(1, 8, 12, 6.45, 5.05, 0, wood), box(1, 8, 12, -6.45, 5.05, 0, wood));
    const L = part([1, 2], fx); L.position.set(0, -9 / 16, 7 / 16); lid.add(L);
    const u = new THREE.Mesh(new THREE.PlaneGeometry(13.6 / 16, 13.6 / 16), dark); u.rotation.x = Math.PI / 2; u.position.set(0, -0.02, 7 / 16); lid.add(u);
    lid.position.set(0, 9 / 16, -7 / 16);
    const inner = new THREE.Group(); inner.add(body, lid); inner.position.y = -0.45;
    const turn = new THREE.Group(); turn.add(inner); turn.position.y = 0.45;
    const g = new THREE.Group(); g.add(turn);
    return { g, lid, turn };
  }, [fx]);
  const p = pathAt(s.path, f)!;
  let sc = s.scale ?? 1;
  if (s.pop !== undefined) { const t = f - s.pop; if (t < 0) return null; sc *= t < 5 ? 0.3 + 0.85 * (t / 5) : t < 9 ? 1.15 - 0.15 * ((t - 5) / 4) : 1; }
  if (p.hidden) return null;
  o.lid.rotation.x = -at(s.open, f) * RAD;
  o.turn.rotation.set(at(s.pitch, f) * RAD, 0, at(s.roll, f) * RAD);
  return <group position={p.at} rotation={[0, -(p.facing ?? 180) * RAD, 0]} scale={sc}><primitive object={o.g} /></group>;
};

const Item: React.FC<{ s: NonNullable<NightDir["items"]>[number]; lw: LoadedWorld; f: number }> = ({ s, lw, f }) => {
  const tex = lw.textures[s.item];
  const o = useMemo(() => (tex ? itemMesh(tex, s.size ?? 0.6, [0, 0]) : null), [tex, s.size]);
  if (!o) throw new Error(`NightFx: item texture not in the set: ${s.item}`);
  const p = pathAt(s.path, f)!, k = at(s.show, f, 1);
  if (k <= 0.01 || p.hidden) return null;
  return <group position={[p.at[0], p.at[1] + 0.05 * Math.sin(f * 0.11), p.at[2]]} rotation={[0, (s.yaw ?? 0) * RAD + f * 0.03 * (s.spin ?? 1), 0]} scale={k}><primitive object={o} /></group>;
};

const ropeMat = new THREE.MeshLambertMaterial({ color: "#a9824f" });
const Rope: React.FC<{ a: V3; b: V3; sag: number; r: number; k: number }> = ({ a, b, sag, r, k }) => {
  const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b).lerp(A, 1 - k), M = A.clone().lerp(B, 0.5); M.y -= sag * 2;
  const g = new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(A, M, B), 14, r, 4);
  return <mesh geometry={g} material={ropeMat} castShadow />;
};

/** the wave as numbers for the Vivid water: crest z, height, water level */
export const waveAt = (s: NonNullable<NightDir["wave"]>, f: number) => { const u = Math.max(0, Math.min(1, (f - s.f0) / (s.f1 - s.f0))); return { z: s.z0 + (s.z1 - s.z0) * u, amp: s.amp * Math.sin(Math.PI * Math.min(1, u * 0.86 + 0.14)), base: at(s.base, f) }; };
const O3 = new THREE.Object3D(), DEEP = new THREE.Color("#2f62c4"), FOAM = new THREE.Color("#e4f2ff"), CC = new THREE.Color();
const Wave: React.FC<{ s: NonNullable<NightDir["wave"]>; f: number }> = ({ s, f }) => {
  const Z0 = -26, Z1 = 1, nx = s.x1 - s.x0, nz = Z1 - Z0;
  const m = useMemo(() => { const q = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshLambertMaterial(), nx * nz); q.frustumCulled = false; return q; }, [nx, nz]);
  const u = Math.max(0, Math.min(1, (f - s.f0) / (s.f1 - s.f0))), zc = s.z0 + (s.z1 - s.z0) * u, A = s.amp * Math.sin(Math.PI * Math.min(1, u * 0.86 + 0.14)), base = at(s.base, f);
  let i = 0;
  for (let a = 0; a < nx; a++) for (let b = 0; b < nz; b++) {
    const x = s.x0 + a, z = Z0 + b, c = zc + 0.9 * Math.sin(x * 0.55) + 0.5 * Math.sin(x * 1.3 + 1), d = z - c;
    const w = A * (0.85 + 0.15 * Math.sin(x * 0.9 + 2)) * Math.exp(-(d * d) / (d > 0 ? 1.6 : 9)), h = base + w + 0.12 * Math.sin(x * 0.8 + z * 0.6 + f * 0.13);
    const show = h > (z >= -8 && z <= -8 ? 0.95 : z > -8 ? 0.06 : -9), foam = (w > A * 0.86 && A > 0.4) || (d > 0 && d < 2 && w > 0.25);
    O3.position.set(x, h - 2.5, z); O3.scale.set(1, show ? 5 : 0.0001, 1); O3.updateMatrix(); m.setMatrixAt(i, O3.matrix);
    m.setColorAt(i, CC.copy(DEEP).lerp(FOAM, foam ? 0.72 : 0.1 * Math.abs(Math.sin(x * 12.9 + z * 78.2)) + 0.25 * Math.max(0, w / 4))); i++;
  }
  m.instanceMatrix.needsUpdate = true; if (m.instanceColor) m.instanceColor.needsUpdate = true;
  return <primitive object={m} />;
};

const Mover: React.FC<{ s: NonNullable<NightDir["movers"]>[number]; lw: LoadedWorld; f: number }> = ({ s, lw, f }) => {
  const p = pathAt(s.path, f)!; if (p.hidden) return null;
  return <group position={p.at} rotation={[at(s.pitch, f) * RAD, -(p.facing ?? 0) * RAD, at(s.roll, f) * RAD]} scale={at(s.scale, f, 1)}><BlockMeshes lw={lw} /></group>;
};
const S3 = new THREE.Object3D(), rnd = (i: number, k: number) => { const v = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return v - Math.floor(v); };
const Snow: React.FC<{ s: NonNullable<NightDir["snow"]>; f: number }> = ({ s, f }) => {
  const n = s.n ?? 900, { camera } = useThree();
  const m = useMemo(() => { const q = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshBasicMaterial({ color: "#eef4ff" }), n); q.frustumCulled = false; return q; }, [n]);
  const k = at(s.k, f), W = 26, H = 18, c = camera.position, t = f / 30, w = s.wind ?? 1.2, wrap = (v: number, o: number, z: number) => o + ((((v - o) % z) + z) % z) - z / 2;
  for (let i = 0; i < n; i++) {
    const v = 1.6 + 1.6 * rnd(i, 4), x = wrap(rnd(i, 1) * W + w * t * (0.8 + 0.4 * rnd(i, 5)) + 0.3 * Math.sin(t * 1.3 + i), c.x, W), y = wrap(rnd(i, 2) * H - v * t, c.y, H), z = wrap(rnd(i, 3) * W + 0.3 * Math.cos(t * 1.1 + i), c.z, W);
    const near = Math.hypot(x - c.x, y - c.y, z - c.z) < 1.4; S3.position.set(x, y, z); S3.scale.setScalar(i < n * k && !near ? 0.035 + 0.035 * rnd(i, 6) : 0.0001); S3.updateMatrix(); m.setMatrixAt(i, S3.matrix);
  }
  m.instanceMatrix.needsUpdate = true;
  return <primitive object={m} />;
};

export const NightFx: React.FC<{ d: NightDir; lw: LoadedWorld; fx: FxTex; worlds?: Record<string, LoadedWorld> }> = ({ d, lw, fx, worlds }) => {
  const f = useMcFrame();
  if (!fx.tex[CHEST_TEX]) return null;
  const end = (e: V3 | { chest: string; off: V3 }): V3 => {
    if (Array.isArray(e)) return e;
    const c = d.chests!.find((x) => x.id === e.chest)!, p = pathAt(c.path, f)!;
    return [p.at[0] + e.off[0], p.at[1] + e.off[1], p.at[2] + e.off[2]];
  };
  return (
    <>
      {d.movers?.map((s, i) => { const w = worlds?.[s.set]; if (!w) throw new Error(`NightFx: set not loaded: ${s.set}`); return <Mover key={`mv${i}`} s={s} lw={w} f={f} />; })}
      {d.snow && <Snow s={d.snow} f={f} />}
      {d.chests?.map((s) => <Chest key={s.id} s={s} fx={fx} f={f} />)}
      {d.wave && !vividOn() && <Wave s={d.wave} f={f} />}
      {d.items?.map((s, i) => <Item key={i} s={s} lw={lw} f={f} />)}
      {d.ropes?.map((s, i) => { const k = Math.min(1, (f - (s.f0 ?? -99)) / 7); return k <= 0 ? null : <Rope key={i} a={end(s.a)} b={end(s.b)} sag={s.sag ?? 0.1} r={s.r ?? 0.035} k={k} />; })}
    </>
  );
};
