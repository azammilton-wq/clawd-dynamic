// Lighting set-ups shared by the viewer and the light baker. World is Y-up, street front faces +Z, units are metres.
const n = v => { const l = Math.hypot(...v); return v.map(c => c / l); };
export const PRESETS = [
  { name: 'Day', sun: n([-0.55, 0.80, 0.62]), sunCol: [7.4, 6.7, 5.7], top: [0.30, 0.68, 1.55], hor: [0.80, 1.05, 1.42], gnd: [0.42, 0.38, 0.40], lamp: 0.35, emi: 0.8, hdri: 'sky-day.exr', fog: 0.22, skySun: n([-0.55, 0.80, 0.62]), skyK: 1.0 },
  { name: 'Sunset', sun: n([0.74, 0.27, 0.62]), sunCol: [9.5, 4.3, 1.75], top: [0.17, 0.25, 0.58], hor: [0.95, 0.42, 0.36], gnd: [0.34, 0.20, 0.20], lamp: 1.2, emi: 1.3, hdri: 'sky-sunset.exr', fog: 0.7, skySun: n([0.93, 0.10, -0.35]), skyK: 0.42 },
  { name: 'Evening', sun: n([-0.50, 0.62, 0.55]), sunCol: [0.42, 0.50, 0.92], top: [0.026, 0.036, 0.125], hor: [0.092, 0.040, 0.088], gnd: [0.045, 0.030, 0.06], lamp: 1.9, emi: 1.7, hdri: 'sky-evening.exr', fog: 0.8, skySun: n([0.55, -0.045, -0.80]), skyK: 0.35 },
];
// x, y, z, radius of the glowing body, linear r g b, strength
export const LAMPS = [
  [-2.7, 2.58, -0.35, .07, 1, .56, .25, 1.5], [-1.7, 2.58, -0.35, .07, 1, .56, .25, 1.5], [-0.7, 2.58, -0.35, .07, 1, .56, .25, 1.5], [0.0, 4.35, 1.85, .08, 1, .62, .32, 3.2],
  [-3.68, 2.12, 1.36, .24, 1, .17, .06, 1.5], [1.08, 2.12, 1.36, .24, 1, .17, .06, 1.5], [3.70, 2.12, 1.36, .24, 1, .17, .06, 1.5],
  [4.6, 2.75, 1.55, .2, 1, .38, .38, 1.4], [5.9, 2.75, 1.55, .2, 1, .38, .38, 1.4], [6.25, 1.05, 0.55, .1, 1, .56, .22, 1.6],
  [5.3, 0.45, -2.1, .1, 1, .42, .42, 2.2], [8.9, 0.42, 2.45, .1, 1, .52, .30, 1.6],
];
export const GRID = { min: [-5.2, -0.4, -4.4], step: 0.42, dim: [38, 21, 22] };
// Emitted light per glowing material, relative to its colour
export const GLOW = { bulb: 14, shoji: 0.95, shoji_pink: 0.9, lantern_red: 1.7, lantern_pink: 1.9, sign_lit: 0.7 };
export const NOT_IN_PROXY = /^(blossom|blossom_light|blossom_deep|ink_\w+|gold|noodle|scallion|naruto\w*|nori|yolk|egg_white|chashu|glass\w*|whisker|straw_pink|koi|pinwheel\w*|cat_eye|toon_ink|toon_gold|lacquer|bubble)$/;
