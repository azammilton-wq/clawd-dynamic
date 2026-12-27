// GLSL adapted from "OptiFine Shaders" by Ray Ferric, https://github.com/rayferric/optifine-shaders (commit 4a0a46d).
// Changes: ported from OptiFine to three.js, trimmed, renamed with an rf prefix. The ACES fit is Stephen Hill's
// (https://github.com/TheRealMJP/BakingLab), as credited in the original source.
//
// MIT License
//
// Copyright (c) 2021 Ray Ferric
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

/** sky.glsl: gradient sky that follows the height of the sun */
export const RF_SKY = /* glsl */ `
float rfSoft(float v){ return 1.0 - exp(-1.5 * v); }
vec3 rfAtmosphere(vec3 viewDir, vec3 lightDir){
  vec3 sky = mix(vec3(0.0, 0.3, 0.8), vec3(0.4, 0.8, 1.0), rfSoft(exp(-viewDir.y * 4.0)));
  sky *= smoothstep(-0.3, 0.2, lightDir.y);
  float fogView = pow(dot(viewDir, lightDir) * 0.5 + 0.5, 5.0) * 0.5;
  sky = mix(sky, mix(vec3(0.8, 0.6, 0.1), vec3(0.4, 0.8, 1.0), smoothstep(-0.1, 0.2, lightDir.y)), fogView);
  sky = mix(sky, vec3(dot(sky, vec3(0.2126, 0.7152, 0.0722))), rfSoft(exp(-lightDir.y * 10.0) * 0.25));
  float lightTime = 1.0 - smoothstep(0.2, 0.5, lightDir.y);
  sky = mix(sky, vec3(0.8, 0.6, 0.1), rfSoft(exp(-viewDir.y * 5.0)) * lightTime);
  sky = mix(sky, vec3(1.0, 0.3, 0.2), rfSoft(exp(-viewDir.y * 20.0) * 0.8) * lightTime);
  return sky * smoothstep(-0.3, 0.0, lightDir.y);
}`;

/** pbr.glsl: Cook-Torrance highlight (GGX, Smith, Schlick) */
export const RF_PBR = /* glsl */ `
vec3 rfFresnel(float c, vec3 s){ return mix(vec3(pow(1.0 - c, 5.0)), vec3(1.0), s); }
float rfGgx(float c, float rough){ float r2 = rough * rough, r4 = r2 * r2, d = mix(1.0, r4, c * c); return r4 / (3.141593 * d * d); }
float rfG1(float c, float k){ return c / mix(c, 1.0, k); }
float rfSmith(float nl, float ne, float rough){ float r = rough + 1.0, k = (r * r) / 8.0; return rfG1(nl, k) * rfG1(ne, k); }
vec3 rfSpecular(vec3 albedo, float rough, float metal, vec3 n, vec3 e, vec3 l){
  vec3 h = normalize(l + e); float nl = max(dot(n, l), 0.0), ne = max(dot(n, e), 0.0), nh = max(dot(n, h), 0.0), he = max(dot(h, e), 0.0);
  return rfFresnel(he, mix(vec3(0.04), albedo, metal)) * rfGgx(nh, rough) * rfSmith(nl, ne, rough) / max(4.0 * ne * nl, 0.001) * nl;
}`;

/** rp.glsl: surface relief from the brightness of the texture (here a whole-texel step, so each pixel gets a bevel) */
export const RF_RELIEF = /* glsl */ `
float rfHeight(sampler2D t, vec2 uv){ return dot(texture2D(t, uv).rgb, vec3(0.2126, 0.7152, 0.0722)); }
vec3 rfRelief(sampler2D t, vec2 uv, vec3 n, vec3 p, float k){
  vec2 s = 1.0 / vec2(textureSize(t, 0)); float h = rfHeight(t, uv);
  vec2 g = vec2(rfHeight(t, uv + vec2(s.x, 0.0)) - h, rfHeight(t, uv + vec2(0.0, s.y)) - h) * k;
  vec3 dx = dFdx(p), dy = dFdy(p); vec2 ux = dFdx(uv), uy = dFdy(uv);
  vec3 a = cross(dy, n), b = cross(n, dx), T = a * ux.x + b * uy.x, B = a * ux.y + b * uy.y; float m = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-12));
  return normalize(n - (T * g.x + B * g.y) * m);
}`;

/** tonemap.glsl: ACES film curve */
export const RF_ACES = /* glsl */ `
const mat3 rfAcesIn = mat3(0.59719, 0.07600, 0.02840, 0.35458, 0.90834, 0.13383, 0.04823, 0.01566, 0.83777);
const mat3 rfAcesOut = mat3(1.60475, -0.10208, -0.00327, -0.53108, 1.10813, -0.07276, -0.07367, -0.00605, 1.07602);
vec3 rfAces(vec3 c){ c = rfAcesIn * (c * 1.8); c = (c * (c + 0.0245786) - 0.000090537) / (c * (0.983729 * c + 0.4329510) + 0.238081); return clamp(rfAcesOut * c, 0.0, 1.0); }`;

/** rp.glsl sampleVanillaPBR: roughness and metal per kind of block (list extended for our worlds) */
export const rfSurface = (id: string): { rough: number; metal: number } =>
  /(iron|gold|copper|netherite)_(block|bars)|anvil|cauldron|chain|lantern|bell/.test(id) ? { rough: 0.35, metal: 1 }
  : /glass/.test(id) ? { rough: 0.12, metal: 0 } : /ice/.test(id) ? { rough: 0.25, metal: 0 }
  : /polished|quartz|glazed|prismarine|tiles/.test(id) ? { rough: 0.38, metal: 0 }
  : /stone|brick|andesite|diorite|granite|deepslate/.test(id) ? { rough: 0.55, metal: 0 }
  : /leaves/.test(id) ? { rough: 0.7, metal: 0 } : /planks|log|wood|stairs|slab|door|fence|barrel|chest/.test(id) ? { rough: 0.62, metal: 0 } : { rough: 0.8, metal: 0 };
