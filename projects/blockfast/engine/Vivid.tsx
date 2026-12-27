// "Vivid" look for Minecraft-mode shots. Our own shaders plus MIT parts by Ray Ferric (rayferric.ts): directional light with
// crisp shadows, light shafts, lamp halos, a scattering sky, reflective water with foam, wind, wet ground, film tone.
// Switched on for a whole render with inputProps { vivid: true }; without it nothing here is used.
import React, { useLayoutEffect, useMemo } from "react";
import * as THREE from "three";
import { getInputProps } from "remotion";
import { useThree } from "@react-three/fiber";
import { EffectComposer, N8AO } from "@react-three/postprocessing";
import { BlendFunction, BloomEffect, Effect, EffectAttribute } from "postprocessing";
import { useMcFrame } from "./mcTime";
import type { LoadedWorld } from "./VoxelWorld";
import type { CBlock } from "./types";
import { RF_ACES, RF_PBR, RF_RELIEF, RF_SKY, rfSurface } from "./rayferric";

type V3 = [number, number, number];
export const vividOn = () => !!(getInputProps() as { vivid?: boolean; tap?: string }).vivid || !!(getInputProps() as { tap?: string }).tap;

export type VividLook = {
  sunDir: V3; sun: string; sunI: number; hemiSky: string; hemiGround: string; hemi: number; lamp: number;
  zenith: string; horizon: string; glow: string; glowI: number; fogNear: number; fogFar: number;
  shafts: number; haze: number; deep: string; exposure: number; sat: number; tintShadow: V3; tintLight: V3; vignette: number; stars: number; atmo: number; relief: number;
};
const LOOKS: Record<"day" | "sunset" | "night" | "storm", VividLook> = {
  day: { sunDir: [-0.62, 0.62, -0.48], sun: "#ffe9c4", sunI: 4.4, hemiSky: "#a9ccff", hemiGround: "#8f8468", hemi: 1.55, lamp: 2, zenith: "#2f74d8", horizon: "#a9d0f5", glow: "#fff0cc", glowI: 0.7, fogNear: 45, fogFar: 190, shafts: 0.0028, haze: 0.0015, deep: "#0a4a63", exposure: 1.12, sat: 1.02, tintShadow: [0.97, 0.99, 1.05], tintLight: [1.03, 1.0, 0.96], vignette: 0.2, stars: 0, atmo: 0.6, relief: 1.1 },
  sunset: { sunDir: [0.62, 0.34, 0.7], sun: "#ffb272", sunI: 4.6, hemiSky: "#b9aee0", hemiGround: "#94705e", hemi: 1.7, lamp: 6, zenith: "#4a4f9c", horizon: "#ff9c5e", glow: "#ffb35c", glowI: 1.5, fogNear: 35, fogFar: 170, shafts: 0.006, haze: 0.002, deep: "#1c3a5c", exposure: 1.12, sat: 1.02, tintShadow: [0.96, 0.96, 1.1], tintLight: [1.03, 1.0, 0.95], vignette: 0.28, stars: 0, atmo: 0.45, relief: 1.3 },
  night: { sunDir: [0.32, 0.46, 0.8], sun: "#c2d4ff", sunI: 2.2, hemiSky: "#8fa6e0", hemiGround: "#4a5078", hemi: 1.8, lamp: 20, zenith: "#070d26", horizon: "#24407c", glow: "#a9c6ff", glowI: 0.55, fogNear: 40, fogFar: 180, shafts: 0.0035, haze: 0.0015, deep: "#071a35", exposure: 1.15, sat: 1.1, tintShadow: [0.94, 0.98, 1.12], tintLight: [1.05, 1.0, 0.93], vignette: 0.32, stars: 1, atmo: 0, relief: 1.3 },
  storm: { sunDir: [-0.5, 0.8, -0.5], sun: "#c3d0de", sunI: 0.7, hemiSky: "#8ea2b8", hemiGround: "#4d545c", hemi: 1.5, lamp: 14, zenith: "#39444f", horizon: "#8597a6", glow: "#b7c6d2", glowI: 0.15, fogNear: 14, fogFar: 110, shafts: 0.004, haze: 0.012, deep: "#123a48", exposure: 0.95, sat: 0.92, tintShadow: [0.95, 1.0, 1.06], tintLight: [1.0, 1.0, 1.0], vignette: 0.34, stars: 0, atmo: 0, relief: 1.0 },
};
const mixS = (a: string, b: string, k: number) => "#" + new THREE.Color(a).lerp(new THREE.Color(b), k).getHexString();
export const vividLook = (preset: string, storm: number, over?: Partial<VividLook>): VividLook => {
  const a = LOOKS[(preset in LOOKS ? preset : "day") as "day"], b = LOOKS.storm, k = Math.min(1, storm * 1.5);
  const o = { ...a } as Record<string, unknown>;
  if (k > 0) for (const n of Object.keys(a) as (keyof VividLook)[]) {
    const x = a[n], y = b[n];
    o[n] = typeof x === "number" ? x + ((y as number) - x) * k : typeof x === "string" ? mixS(x, y as string, k) : (x as V3).map((v, i) => v + ((y as V3)[i] - v) * k);
  }
  return { ...(o as VividLook), ...over };
};

/** Turn the sun around the scene until it reaches the subject: a key light from the front quarter, past the buildings. */
const aimed = new WeakMap<object, Map<string, V3>>();
export const aimSun = (lw: LoadedWorld, dir: V3, cam: { pos: V3; look: V3 }): V3 => {
  let m = aimed.get(lw.world); if (!m) aimed.set(lw.world, (m = new Map()));
  const key = [...cam.pos, ...cam.look].map((v) => v.toFixed(1)).join(); const hit = m.get(key); if (hit) return hit;
  const solid = new Set<string>(); for (const b of lw.world.blocks) if (b.shape !== "cross" && b.shape !== "fluid" && !/glass|torch|lantern|chain|carpet/.test(b.id)) for (let i = 0; i < b.positions.length; i += 3) solid.add(`${b.positions[i]},${b.positions[i + 1]},${b.positions[i + 2]}`);
  const fx = cam.look[0] - cam.pos[0], fz = cam.look[2] - cam.pos[2], fa = Math.atan2(fx, fz), rx = Math.cos(fa), rz = -Math.sin(fa), h0 = Math.atan2(dir[1], Math.hypot(dir[0], dir[2]));
  let best = dir, top = -1e9;
  for (const up of [0, 0.12, 0.25, 0.4]) for (let a = 0; a < 32; a++) {
    const az = (a / 32) * Math.PI * 2, el = h0 + up, d: V3 = [Math.sin(az) * Math.cos(el), Math.sin(el), Math.cos(az) * Math.cos(el)]; let clear = 0;
    for (const sx of [-1.6, 0, 1.6]) for (const sy of [-0.6, 0.6]) { let ok = 1; for (let t = 0.6; t < 40 && ok; t += 0.4) if (solid.has(`${Math.floor(cam.look[0] + rx * sx + d[0] * t)},${Math.floor(cam.look[1] + sy + d[1] * t)},${Math.floor(cam.look[2] + rz * sx + d[2] * t)}`)) ok = 0; clear += ok; }
    const off = Math.abs(Math.atan2(Math.sin(az - fa - Math.PI), Math.cos(az - fa - Math.PI)));   // 0 = from behind the camera
    const sc = clear * 1.2 - Math.abs(off - 1.0) * 1.1 - up * 3; if (sc > top) { top = sc; best = d; }
  }
  m.set(key, best); return best;
};

// ------------------------------------------------------------------ shared uniforms
export const VU = {
  time: { value: 0 }, wind: { value: 1 }, wet: { value: 0 }, sunDir: { value: new THREE.Vector3(0, 1, 0) }, sunCol: { value: new THREE.Color() },
  zen: { value: new THREE.Color() }, hor: { value: new THREE.Color() }, glowCol: { value: new THREE.Color() }, glowI: { value: 1 }, stars: { value: 0 }, cover: { value: 0 }, atmo: { value: 0 }, relief: { value: 1 }, skyA: { value: 1 },
};
const NOISE = /* glsl */ `
float vh21(vec2 p){ p = fract(p * vec2(0.1031, 0.1137)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
float vn2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(vh21(i), vh21(i+vec2(1,0)), f.x), mix(vh21(i+vec2(0,1)), vh21(i+vec2(1,1)), f.x), f.y); }
float vfbm(vec2 p){ float a = 0.5, s = 0.0; for (int i = 0; i < 4; i++) { s += a * vn2(p); p = p * 2.03 + 17.1; a *= 0.5; } return s; }`;
const SKYFN = RF_SKY + /* glsl */ `
uniform float vAtmo;
uniform vec3 vZen, vHor, vGlowCol, vSunDir; uniform float vGlowI, vStars, vCover, vTime;
vec3 skyColor(vec3 d, float detail){
  float y = max(d.y, 0.0), mu = max(dot(d, vSunDir), 0.0);
  vec3 c = mix(vHor, vZen, pow(smoothstep(0.0, 0.75, y), 0.6));
  if (vAtmo > 0.0) c = mix(c, rfAtmosphere(vec3(d.x, y, d.z), vSunDir), vAtmo);
  float low = exp(-y * 5.0);
  c += vGlowCol * vGlowI * (0.35 * pow(mu, 5.0) * (0.4 + low) + 0.6 * pow(mu, 48.0));
  if (detail > 0.5 && d.y > 0.02) {
    vec2 q = d.xz / (d.y + 0.12);
    float n = vfbm(q * 1.6 + vec2(vTime * 0.012, 0.0)), th = mix(0.52, 0.2, vCover);
    float m = smoothstep(th, th + 0.28, n) * smoothstep(0.02, 0.22, d.y);
    float lit = clamp(0.55 + 1.6 * (n - vfbm(q * 1.6 + vec2(vTime * 0.012, 0.0) + vSunDir.xz * 0.16)), 0.0, 1.0);
    vec3 cl = mix(mix(vHor, vZen, 0.35) * 0.75, vHor * 0.75 + vGlowCol * (0.25 + 0.5 * vGlowI * pow(mu, 3.0)), lit);
    c = mix(c, cl, m * mix(0.6, 0.85, vCover));
    if (vStars > 0.0) { vec2 g = floor(d.xz / (abs(d.y) + 0.35) * 90.0); float s = step(0.9965, vh21(g)); c += s * vStars * (1.0 - m) * vec3(0.8, 0.88, 1.0) * (0.45 + 0.5 * sin(vTime * 2.0 + g.x * 7.0)); }
  }
  return c;
}`;
const skyU = () => ({ vZen: VU.zen, vHor: VU.hor, vGlowCol: VU.glowCol, vSunDir: VU.sunDir, vGlowI: VU.glowI, vStars: VU.stars, vCover: VU.cover, vAtmo: VU.atmo, vTime: VU.time });

export const VividSky: React.FC = () => {
  const m = useMemo(() => {
    const mat = new THREE.ShaderMaterial({ uniforms: { ...skyU(), uA: VU.skyA }, side: THREE.BackSide, depthWrite: false, depthTest: false, fog: false,
      vertexShader: "varying vec3 vDir; void main(){ vDir = position; vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * position, 1.0); gl_Position = p.xyww; }",
      fragmentShader: `varying vec3 vDir; uniform float uA; ${NOISE} ${SKYFN} void main(){ gl_FragColor = vec4(skyColor(normalize(vDir), 1.0), uA); \n#include <colorspace_fragment>\n }` });
    const s = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), mat); s.renderOrder = -10; s.frustumCulled = false; s.userData.tapSky = true; return s;
  }, []);
  return <primitive object={m} />;
};

// ------------------------------------------------------------------ blocks: wind, wet ground, light through leaves, lamp cores
const WINDY = /leaves|vine/, PLANT = /grass$|fern|poppy|dandelion|daisy|cornflower|tulip|orchid|allium|bluet|azure|wheat|carrots|potatoes|rose|lilac|peony|bush/;
export const vividBlock = (m: THREE.MeshLambertMaterial, b: CBlock) => {
  const leaf = WINDY.test(b.id), plant = b.shape === "cross" || (PLANT.test(b.id) && b.id !== "grass_block"), mode = leaf ? 1 : plant ? 2 : 0, sf = rfSurface(b.id);
  if (b.light > 0) m.emissiveIntensity = 3.4 * (b.light / 15);
  m.userData.vivid = { mode, rough: sf.rough, metal: sf.metal, light: b.light };
  m.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, { uT: VU.time, uW: VU.wind, uWet: VU.wet, uRelief: VU.relief }, skyU());
    sh.vertexShader = `uniform float uT, uW; varying vec3 vWP; varying vec3 vWN;\n` + sh.vertexShader.replace("#include <begin_vertex>", `#include <begin_vertex>
      vec4 wp0 = vec4(transformed, 1.0); vec3 wn0 = normal;
      #ifdef USE_INSTANCING
        wp0 = instanceMatrix * wp0; wn0 = mat3(instanceMatrix) * wn0;
      #endif
      wp0 = modelMatrix * wp0; vWN = normalize(mat3(modelMatrix) * wn0);
      ${mode ? `float gust = 0.55 + 0.45 * sin(uT * 0.9 + wp0.x * 0.11 + wp0.z * 0.07);
      float amt = uW * gust * ${mode === 2 ? "0.11 * clamp(position.y, 0.0, 1.0)" : "0.035"};
      transformed.x += amt * (sin(uT * 2.3 + wp0.x * 0.9 + wp0.y * 0.6 + wp0.z * 0.7) + 0.4 * sin(uT * 4.7 + wp0.z * 2.1));
      transformed.z += amt * 0.7 * cos(uT * 1.9 + wp0.z * 0.8 + wp0.y * 0.5 + wp0.x * 0.5);` : ""}
      vWP = wp0.xyz;`);
    sh.fragmentShader = `uniform float uWet, uRelief; varying vec3 vWP; varying vec3 vWN; ${NOISE} ${SKYFN} ${RF_PBR} ${RF_RELIEF}\n` + sh.fragmentShader
      .replace("#include <normal_fragment_maps>", "#include <normal_fragment_maps>\n" + (mode === 2 || b.light > 0 ? "" : "#ifdef USE_MAP\n{ float far = 1.0 - smoothstep(14.0, 34.0, length(vViewPosition)); if (far > 0.0) normal = rfRelief(map, vMapUv, normal, -vViewPosition, uRelief * far); }\n#endif"))
      // after this chunk directLight still holds the sun with its shadow already applied
      .replace("#include <lights_fragment_begin>", "#include <lights_fragment_begin>\nvec3 rfSpec = vec3(0.0);\n#if NUM_DIR_LIGHTS > 0\n" + (mode === 2 ? "" : `rfSpec = directLight.color * rfSpecular(diffuseColor.rgb, mix(${sf.rough.toFixed(2)}, ${(sf.rough * 0.55).toFixed(2)}, uWet), ${sf.metal.toFixed(1)}, normal, normalize(vViewPosition), directLight.direction);`) + "\n#endif")
      .replace("#include <emissivemap_fragment>", "#include <emissivemap_fragment>\n" + (b.light > 0 ? "{ float l = dot(totalEmissiveRadiance / max(emissive, vec3(1e-3)), vec3(0.3, 0.6, 0.1)); totalEmissiveRadiance *= smoothstep(0.22, 0.75, l); }" : ""))
      .replace("#include <opaque_fragment>", `
      outgoingLight += min(rfSpec, vec3(4.0));
      vec3 vv = normalize(cameraPosition - vWP); vec3 nn = normalize(vWN);
      ${mode ? "outgoingLight += diffuseColor.rgb * vGlowCol * pow(max(dot(-vv, vSunDir), 0.0), 4.0) * vGlowI * 0.55;" : `
      if (uWet > 0.001 && nn.y > 0.5) {
        vec2 px = floor(vWP.xz * 16.0) / 16.0;
        float pud = smoothstep(0.42, 0.62, vfbm(px * 0.45)) , fr = 0.04 + 0.96 * pow(1.0 - max(vv.y, 0.0), 5.0);
        vec2 rip = vec2(sin(vWP.x * 9.0 + vTime * 5.0), cos(vWP.z * 8.0 - vTime * 4.0)) * 0.02;
        vec3 r = reflect(-vv, normalize(vec3(rip.x, 1.0, rip.y)));
        outgoingLight = mix(outgoingLight * mix(1.0, 0.62, uWet), skyColor(r, 0.0), uWet * mix(0.12, 0.85, pud) * clamp(fr * 2.2 + 0.05, 0.0, 1.0));
      }`}
      #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => `vivid${mode}${b.light > 0 ? "e" : ""}${sf.rough}${sf.metal}`;
  return m;
};

// ------------------------------------------------------------------ light: a tight shadow box around what the camera sees
const LAMP: [RegExp, string][] = [[/soul/, "#58d6ff"], [/redstone/, "#ff4a30"], [/sea_lantern|beacon|conduit/, "#b9f2ff"], [/lava|magma|fire/, "#ff7a2a"], [/amethyst|portal/, "#b06bff"], [/froglight/, "#e9ffc0"], [/./, "#ffa650"]];
export type LampSrc = { p: V3; l: number; c: string };
export const lampState: { list: LampSrc[] } = { list: [] };
export const VividLights: React.FC<{ lw: LoadedWorld; look: VividLook; storm: number; cam: { pos: V3; look: V3 } }> = ({ lw, look, storm, cam }) => {
  const f = useMcFrame(), { scene } = useThree();
  const lamps = useMemo(() => { const L: LampSrc[] = []; for (const b of lw.world.blocks) if (b.light > 5) for (let i = 0; i < b.positions.length; i += 3) L.push({ p: [b.positions[i] + 0.5, b.positions[i + 1] + 0.5, b.positions[i + 2] + 0.5], l: b.light, c: LAMP.find(([r]) => r.test(b.id))![1] }); return L; }, [lw]);
  const target = useMemo(() => new THREE.Object3D(), []);
  const P = new THREE.Vector3(...cam.pos), F = new THREE.Vector3(...cam.look).sub(P), dist = F.length(); F.normalize();
  const R = Math.max(20, Math.min(44, dist * 1.15 + 10)), sd = new THREE.Vector3(...look.sunDir).normalize();
  const c = P.clone().addScaledVector(F, R * 0.62);
  // whole-texel steps, so shadow edges do not crawl when the camera moves
  const step = (2 * R) / 2048, z = sd.clone(), x = new THREE.Vector3(0, 1, 0).cross(z).normalize(), y = z.clone().cross(x);
  const snap = (v: THREE.Vector3) => Math.round(c.dot(v) / step) * step;
  const cc = x.clone().multiplyScalar(snap(x)).addScaledVector(y, snap(y)).addScaledVector(z, c.dot(z));
  target.position.copy(cc);
  const near = [...lamps].map((l) => { const q = new THREE.Vector3(...l.p).sub(P), a = q.dot(F); return { l, s: q.length() + (a < -2 ? 40 : 0) + Math.max(0, q.length() - a) * 0.8 }; }).sort((a, b) => a.s - b.s).slice(0, 12).map((q) => q.l);
  lampState.list = near.map((l) => ({ ...l, l: look.lamp * (l.l / 15) }));
  useLayoutEffect(() => {
    scene.background = new THREE.Color(look.horizon); scene.fog = new THREE.Fog(look.horizon, look.fogNear, look.fogFar);
    VU.time.value = f / 30; VU.wind.value = 1 + 2.2 * storm; VU.wet.value = Math.min(1, storm * 1.8); VU.sunDir.value.copy(sd); VU.sunCol.value.set(look.sun).multiplyScalar(look.sunI);
    VU.zen.value.set(look.zenith); VU.hor.value.set(look.horizon); VU.glowCol.value.set(look.glow); VU.glowI.value = look.glowI; VU.stars.value = look.stars; VU.atmo.value = look.atmo; VU.relief.value = look.relief; VU.cover.value = Math.min(1, storm * 1.6);
  });
  return (
    <>
      <primitive object={target} />
      <VividSky />
      <hemisphereLight args={[look.hemiSky, look.hemiGround, look.hemi]} />
      <directionalLight key={R.toFixed(0)} position={cc.clone().addScaledVector(sd, 90).toArray()} target={target} color={look.sun} intensity={look.sunI} castShadow userData={{ vividSun: true }}
        shadow-mapSize={[2048, 2048]} shadow-bias={-0.0004} shadow-normalBias={0.03} shadow-radius={2.2}
        shadow-camera-left={-R} shadow-camera-right={R} shadow-camera-top={R} shadow-camera-bottom={-R} shadow-camera-near={1} shadow-camera-far={200} />
      {near.map((g, i) => <pointLight key={i} position={g.p} color={g.c} intensity={look.lamp * (g.l / 15) * (0.94 + 0.06 * Math.sin(f * 0.31 + i * 2.1) * Math.sin(f * 0.17 + i))} distance={13} decay={1.7} />)}
    </>
  );
};

// ------------------------------------------------------------------ water: refraction, reflection, foam, a rolling wave
export type VividWave = { z: number; amp: number };
const WAVE = /* glsl */ `
uniform float vTime; uniform float uChop; uniform vec3 uWave; // crest z, height, on
float crest(vec2 p){ return uWave.x + 0.9 * sin(p.x * 0.55) + 0.5 * sin(p.x * 1.3 + 1.0); }
float swell(vec2 p){
  float t = vTime, h = 0.055 * sin(p.x * 0.7 + t * 1.3) + 0.05 * sin(p.y * 0.9 - t * 1.1 + p.x * 0.3) + 0.035 * sin((p.x + p.y) * 1.7 + t * 2.1);
  h *= uChop;
  if (uWave.z > 0.5) { float d = p.y - crest(p), w = exp(-(d * d) / (d > 0.0 ? 1.8 : 11.0)); h += uWave.y * w * (0.85 + 0.15 * sin(p.x * 0.9 + 2.0)); }
  return h;
}`;
export const VividWater: React.FC<{ level: number; look: VividLook; cam: { pos: V3; look: V3 }; wave?: VividWave | null; storm: number }> = ({ level, look, cam, wave, storm }) => {
  const mesh = useMemo(() => {
    const N = 200, pos = new Float32Array((N + 1) * (N + 1) * 3), idx: number[] = [], w = (s: number) => 22 * s + 178 * s ** 7;
    for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) { const k = (j * (N + 1) + i) * 3; pos[k] = w((i / N) * 2 - 1); pos[k + 1] = 0; pos[k + 2] = w((j / N) * 2 - 1); if (i < N && j < N) { const a = j * (N + 1) + i, b = a + 1, c = a + N + 1, d = c + 1; idx.push(a, c, b, b, c, d); } }
    const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setIndex(idx);
    const refl = new THREE.WebGLRenderTarget(16, 16, { type: THREE.HalfFloatType }), refr = new THREE.WebGLRenderTarget(16, 16, { type: THREE.HalfFloatType });
    refr.depthTexture = new THREE.DepthTexture(16, 16, THREE.UnsignedIntType);
    const u = { ...skyU(), uChop: { value: 1 }, uWave: { value: new THREE.Vector3() }, tRefl: { value: refl.texture }, tRefr: { value: refr.texture }, tDepth: { value: refr.depthTexture }, uTM: { value: new THREE.Matrix4() }, uRes: { value: new THREE.Vector2() }, uNF: { value: new THREE.Vector2() }, uDeep: { value: new THREE.Color() }, uSun: VU.sunCol, uFog: { value: new THREE.Vector2(40, 180) }, uRain: { value: 0 } };
    const mat = new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: true, blending: THREE.NoBlending, side: THREE.DoubleSide, fog: false,
      vertexShader: `${WAVE} uniform mat4 uTM; varying vec3 vP; varying vec4 vR; varying float vVZ;
        void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vec4 flatW = w; w.y += swell(w.xz); vP = w.xyz; vR = uTM * vec4(flatW.xyz + vec3(0.0, (w.y - flatW.y) * 0.4, 0.0), 1.0); vec4 v = viewMatrix * w; vVZ = v.z; gl_Position = projectionMatrix * v; }`,
      fragmentShader: `${NOISE} ${SKYFN} ${WAVE.replace("uniform float vTime;", "")}
        uniform sampler2D tRefl, tRefr, tDepth; uniform vec2 uRes, uNF, uFog; uniform vec3 uDeep, uSun; uniform float uRain; varying vec3 vP; varying vec4 vR; varying float vVZ;
        float lin(float d){ float z = d * 2.0 - 1.0; return 2.0 * uNF.x * uNF.y / (uNF.y + uNF.x - z * (uNF.y - uNF.x)); }
        float rip(vec2 p){ float t = vTime; return 0.5 * vn2(p * 1.3 + vec2(t * 0.5, t * 0.2)) + 0.3 * vn2(p * 2.9 - vec2(t * 0.6, -t * 0.4)) + 0.2 * vn2(p * 6.1 + vec2(-t * 0.9, t * 0.8)) * (1.0 + uRain); }
        void main(){
          vec2 p = vP.xz, px = (floor(p * 16.0) + 0.5) / 16.0; float e = 0.06; vec3 V = normalize(cameraPosition - vP); float dist = length(cameraPosition - vP);
          float calm = 1.0 / (1.0 + dist * 0.035), h0 = swell(p), r0 = rip(px);
          vec2 gs = vec2(swell(p + vec2(e, 0)) - h0, swell(p + vec2(0, e)) - h0) / e, gr = vec2(rip(px + vec2(e, 0)) - r0, rip(px + vec2(0, e)) - r0) / e;
          vec3 n = normalize(vec3(-gs.x - gr.x * 0.13 * calm * (1.0 + uRain), 1.0, -gs.y - gr.y * 0.13 * calm * (1.0 + uRain)));
          vec2 uv = gl_FragCoord.xy / uRes; float me = -vVZ, z0 = lin(texture2D(tDepth, uv).r), th0 = max(z0 - me, 0.0);
          vec2 uv2 = uv + n.xz * 0.05 * min(th0, 1.0) / (1.0 + me * 0.06); float z1 = lin(texture2D(tDepth, uv2).r); if (z1 < me) { uv2 = uv; z1 = z0; }
          float th = max(z1 - me, 0.0), sl = dist / max(me, 0.01), vert = th * sl * max(V.y, 0.0);
          vec3 tr = exp(-th * sl * vec3(0.34, 0.105, 0.075));
          float ca = pow(1.0 - abs(2.0 * vn2(px * 1.6 + vTime * 0.35) - 1.0), 5.0) * exp(-vert * 0.5);
          vec3 scat = uDeep * (0.35 + 0.65 * max(vSunDir.y, 0.0)) + vHor * uDeep * 1.1;
          vec3 c = texture2D(tRefr, uv2).rgb * (1.0 + ca * 0.7 * smoothstep(0.02, 0.5, vert)) * tr + scat * (1.0 - tr);
          if (uWave.z > 0.5) c += vec3(0.05, 0.28, 0.27) * smoothstep(0.6, 3.0, h0) * (0.4 + 0.6 * max(V.z, 0.0));
          float fr = 0.03 + 0.97 * pow(1.0 - clamp(dot(n, V), 0.0, 1.0), 4.6);
          vec2 ru = vR.xy / vR.w + n.xz * 0.055; vec3 R = reflect(-V, n); R.y = abs(R.y);
          vec4 re4 = texture2D(tRefl, clamp(ru, 0.002, 0.998)); vec3 re = re4.rgb; if (h0 > 0.8) re = mix(re, skyColor(R, 0.0), smoothstep(0.8, 1.6, h0));
          c = mix(c, re, clamp(fr, 0.0, 0.92));
          vec3 H = normalize(V + vSunDir); float g = min(pow(max(dot(n, H), 0.0), 700.0) * 0.8, 0.16) + pow(max(dot(n, H), 0.0), 110.0) * 0.07;
          c += uSun * g * (1.0 - re4.a) * step(0.0, vSunDir.y) * (1.0 - vCover * 0.85);
          // foam: shoreline lace, whitecaps, and the breaking front of the wave
          float fn = 0.7 * vn2(px * 1.1 + vec2(vTime * 0.25, -vTime * 0.12)) + 0.3 * vn2(px * 3.3 - vTime * 0.2), shore = (1.0 - smoothstep(0.0, 0.16, vert)) * step(0.001, th) * smoothstep(0.25, 0.7, vn2(px * 0.9 + vTime * 0.15));
          float foam = smoothstep(0.52, 0.66, fn + shore * 0.42 - 0.08);
          foam *= smoothstep(0.0, 0.25, shore + 0.0);
          if (uWave.z > 0.5) { float d = p.y - crest(p), rel = clamp((h0) / max(uWave.y, 0.1), 0.0, 1.0);
            float lace = vfbm(vec2(px.x * 2.6, px.y * 1.5 + h0 * 1.7 - vTime * 1.6));
            foam = max(foam, smoothstep(0.62, 0.95, rel + (lace - 0.5) * 0.9) * smoothstep(0.35, 0.9, uWave.y));
            foam = max(foam, smoothstep(0.5, 0.7, lace + 0.35 * exp(-abs(d + 5.0) * 0.28) * step(d, 0.0) - 0.05) * 0.8);
            foam = max(foam, smoothstep(0.42, 0.55, lace) * step(0.0, d) * (1.0 - smoothstep(0.6, 3.2, d)) * smoothstep(0.05, 0.3, h0)); }
          foam *= mix(smoothstep(0.5, 0.68, vn2(px * 3.7 + vTime * 0.3) * 0.6 + 0.4 * vn2(px * 8.0)), 1.0, smoothstep(0.05, 0.5, vert));
          vec3 fc = (vHor * 0.75 + uSun * 0.14 + 0.12) * (0.8 + 0.2 * vn2(px * 5.0));
          c = mix(c, fc, clamp(foam, 0.0, 1.0) * 0.92);
          c = mix(c, vHor, smoothstep(uFog.x, uFog.y, dist));
          gl_FragColor = vec4(c, 1.0);
        }` });
    const m = new THREE.Mesh(g, mat); m.frustumCulled = false; m.renderOrder = -2; m.receiveShadow = false;
    const rc = new THREE.PerspectiveCamera(), size = new THREE.Vector2(), clip = new THREE.Vector4(), q = new THREE.Vector4(), plane = new THREE.Plane(); let busy = false;
    m.onBeforeRender = (rd, scene, camera0) => {
      if (busy) return; busy = true;
      const camera = camera0 as THREE.PerspectiveCamera, prev = rd.getRenderTarget(), auto = rd.shadowMap.autoUpdate, ac = rd.autoClear;
      if (prev) size.set(prev.width, prev.height); else rd.getDrawingBufferSize(size);
      u.uRes.value.copy(size); u.uNF.value.set(camera.near, camera.far);
      const W = Math.max(2, Math.round(size.x * 0.6)), H = Math.max(2, Math.round(size.y * 0.6)); if (refl.width !== W || refl.height !== H) refl.setSize(W, H);
      if (refr.width !== size.x || refr.height !== size.y) refr.setSize(size.x, size.y);
      const Y = m.position.y;
      // the mirrored camera: position and view flipped about the water plane
      camera.updateMatrixWorld(); const e = new THREE.Vector3().setFromMatrixPosition(camera.matrixWorld), fw = new THREE.Vector3(0, 0, -1).transformDirection(camera.matrixWorld), up = new THREE.Vector3(0, 1, 0).transformDirection(camera.matrixWorld);
      rc.position.set(e.x, 2 * Y - e.y, e.z); rc.up.set(up.x, -up.y, up.z).negate(); rc.lookAt(e.x + fw.x, 2 * Y - e.y - fw.y, e.z + fw.z); rc.near = camera.near; rc.far = camera.far; rc.updateMatrixWorld(); rc.projectionMatrix.copy(camera.projectionMatrix);
      u.uTM.value.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(rc.projectionMatrix).multiply(rc.matrixWorldInverse.copy(rc.matrixWorld).invert());
      // oblique near plane at the surface, so nothing under water shows in the mirror
      plane.setFromNormalAndCoplanarPoint(new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, Y - 0.02, 0)).applyMatrix4(rc.matrixWorldInverse); clip.set(plane.normal.x, plane.normal.y, plane.normal.z, plane.constant);
      const pm = rc.projectionMatrix, E = pm.elements; q.set((Math.sign(clip.x) + E[8]) / E[0], (Math.sign(clip.y) + E[9]) / E[5], -1, (1 + E[10]) / E[14]); clip.multiplyScalar(2 / clip.dot(q)); E[2] = clip.x; E[6] = clip.y; E[10] = clip.z + 1; E[14] = clip.w; rc.projectionMatrixInverse.copy(pm).invert();
      m.visible = false; rd.shadowMap.autoUpdate = false; rd.autoClear = true;
      rd.setRenderTarget(refr); rd.clear(); rd.render(scene, camera);
      VU.skyA.value = 0; rd.setRenderTarget(refl); rd.clear(); rd.render(scene, rc); VU.skyA.value = 1;
      m.visible = true; rd.shadowMap.autoUpdate = auto; rd.autoClear = ac; rd.setRenderTarget(prev); busy = false;
    };
    return m;
  }, []);
  const u = (mesh.material as THREE.ShaderMaterial).uniforms;
  const d = Math.min(24, Math.hypot(cam.look[0] - cam.pos[0], cam.look[2] - cam.pos[2]) * 0.8);
  const a = Math.atan2(cam.look[0] - cam.pos[0], cam.look[2] - cam.pos[2]);
  mesh.position.set(cam.pos[0] + Math.sin(a) * d, level, cam.pos[2] + Math.cos(a) * d);
  u.uDeep.value.set(look.deep); u.uChop.value = 1 + storm * 1.6; u.uRain.value = storm; u.uFog.value.set(look.fogNear, look.fogFar);
  u.uWave.value.set(wave?.z ?? 0, wave?.amp ?? 0, wave && wave.amp > 0.02 ? 1 : 0);
  return <primitive object={mesh} />;
};

// ------------------------------------------------------------------ air: shafts through the shadow map, lamp halos
const airFrag = /* glsl */ `
uniform mat4 invProj, camWorld, shMat; uniform vec3 camPos, sunDir, sunCol, hazeCol; uniform float dens, haze, time; uniform highp sampler2D shMap; uniform vec4 lamps[12]; uniform vec3 lampC[12];
float lit(vec3 p){ vec4 s = shMat * vec4(p, 1.0); vec3 q = s.xyz / s.w; if (q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0 || q.z > 1.0) return 1.0; return step(q.z - 0.0008, unpackRGBAToDepth(texture2D(shMap, q.xy))); }
void mainImage(const in vec4 inputColor, const in vec2 uv, const in float depth, out vec4 outputColor) {
  vec4 v = invProj * vec4(uv * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0); v /= v.w;
  vec3 d = (camWorld * vec4(v.xyz, 1.0)).xyz - camPos; float L = length(d); vec3 dir = d / L; float T = min(L, 46.0);
  float j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))), acc = 0.0;
  for (int i = 0; i < 28; i++) { float t = T * (float(i) + j) / 28.0; vec3 p = camPos + dir * t; acc += lit(p) * exp(-max(p.y, 0.0) * 0.07); }
  acc *= T / 28.0;
  float mu = dot(dir, sunDir), g = 0.62, ph = (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * mu, 1.5) * 0.35 + 0.12;
  float fog = depth >= 0.99999 ? 0.0 : 1.0 - exp(-L * haze);
  vec3 c = mix(inputColor.rgb, hazeCol, fog) + sunCol * dens * ph * acc;
  for (int i = 0; i < 12; i++) { if (lamps[i].w <= 0.0) continue; vec3 q = lamps[i].xyz - camPos; float b = dot(q, dir), h = sqrt(max(dot(q, q) - b * b, 0.004)); c += lampC[i] * lamps[i].w * 0.0042 * (atan((L - b) / h) - atan(-b / h)) / h * exp(-h * 0.55); }
  outputColor = vec4(c, inputColor.a);
}`;
class AirEffect extends Effect {
  constructor() {
    const u = (v: unknown) => new THREE.Uniform(v);
    super("VividAir", airFrag, { blendFunction: BlendFunction.NORMAL, attributes: EffectAttribute.DEPTH, uniforms: new Map<string, THREE.Uniform>([["invProj", u(new THREE.Matrix4())], ["camWorld", u(new THREE.Matrix4())], ["shMat", u(new THREE.Matrix4())], ["camPos", u(new THREE.Vector3())], ["sunDir", u(VU.sunDir.value)], ["sunCol", u(VU.sunCol.value)], ["hazeCol", u(new THREE.Color())], ["dens", u(0)], ["haze", u(0)], ["time", u(0)], ["shMap", u(null)], ["lamps", u(Array.from({ length: 12 }, () => new THREE.Vector4()))], ["lampC", u(Array.from({ length: 12 }, () => new THREE.Color()))]]) });
  }
  scene: THREE.Scene | null = null; cam: THREE.PerspectiveCamera | null = null; on = 0;
  update() {
    const c = this.cam!, U = this.uniforms; c.updateMatrixWorld();
    U.get("invProj")!.value.copy(c.projectionMatrixInverse); U.get("camWorld")!.value.copy(c.matrixWorld); U.get("camPos")!.value.setFromMatrixPosition(c.matrixWorld);
    let s: THREE.DirectionalLight | null = null; this.scene!.traverse((o) => { if (o.userData.vividSun) s = o as THREE.DirectionalLight; });
    const sh = (s as THREE.DirectionalLight | null)?.shadow; U.get("shMap")!.value = sh?.map?.texture ?? null; if (sh) U.get("shMat")!.value.copy(sh.matrix);
    U.get("dens")!.value = sh?.map ? this.on : 0;
    lampState.list.forEach((l, i) => { U.get("lamps")!.value[i].set(...l.p, l.l); U.get("lampC")!.value[i].set(l.c); });
    for (let i = lampState.list.length; i < 12; i++) U.get("lamps")!.value[i].w = 0;
  }
}
// ------------------------------------------------------------------ film: exposure, tone curve, split tint, vignette
const filmFrag = /* glsl */ `
uniform float expo, sat, vig; uniform vec3 tS, tL;
float hsh(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
${RF_ACES}
void mainImage(const in vec4 i, const in vec2 uv, out vec4 o) {
  vec3 c = rfAces(max(i.rgb, 0.0) * expo * 0.82);
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722)); c = max(mix(vec3(l), c, sat), 0.0); c *= mix(tS, tL, smoothstep(0.02, 0.5, l));
  vec2 d = (uv - 0.5) * vec2(0.75, 1.0); c *= 1.0 - vig * smoothstep(0.12, 0.62, dot(d, d) * 1.7);
  o = vec4(clamp(c + (hsh(gl_FragCoord.xy) - 0.5) / 400.0, 0.0, 1.0), i.a);
}`;
class FilmEffect extends Effect { constructor() { super("VividFilm", filmFrag, { blendFunction: BlendFunction.NORMAL, uniforms: new Map<string, THREE.Uniform>([["expo", new THREE.Uniform(1)], ["sat", new THREE.Uniform(1)], ["vig", new THREE.Uniform(0.2)], ["tS", new THREE.Uniform(new THREE.Vector3())], ["tL", new THREE.Uniform(new THREE.Vector3())]]) }); } }

export const VividPost: React.FC<{ look: VividLook }> = ({ look }) => {
  const { camera, scene } = useThree();
  const fx = useMemo(() => {
    const bloom = new BloomEffect({ blendFunction: BlendFunction.ADD, intensity: 0.7, luminanceThreshold: 1.05, luminanceSmoothing: 0.5, mipmapBlur: true, levels: 6, radius: 0.72 });
    const mip = bloom.mipmapBlurPass, set = mip.setSize.bind(mip); mip.setSize = (w: number, h: number) => set(Math.round((960 * w) / Math.max(h, 1)), 960);
    return { air: new AirEffect(), bloom, film: new FilmEffect() };
  }, []);
  useLayoutEffect(() => {
    fx.air.scene = scene; fx.air.cam = camera as THREE.PerspectiveCamera; fx.air.on = look.shafts;
    fx.air.uniforms.get("haze")!.value = look.haze; fx.air.uniforms.get("hazeCol")!.value.set(look.horizon);
    const U = fx.film.uniforms; U.get("expo")!.value = look.exposure; U.get("sat")!.value = look.sat; U.get("vig")!.value = look.vignette; U.get("tS")!.value.set(...look.tintShadow); U.get("tL")!.value.set(...look.tintLight);
  });
  return (
    <EffectComposer multisampling={4} autoClear={false}>
      <>
        <N8AO aoRadius={1.1} distanceFalloff={0.6} intensity={2.6} aoSamples={16} denoiseSamples={8} denoiseRadius={8} halfRes={false} />
        <primitive object={fx.air} dispose={null} />
        <primitive object={fx.bloom} dispose={null} />
        <primitive object={fx.film} dispose={null} />
      </>
    </EffectComposer>
  );
};
