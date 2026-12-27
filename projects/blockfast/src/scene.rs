//! Recorded frames (written by Tap.tsx) and the world cache: meshes turned into world-space triangles, in clusters.
use crate::math::*;
use rayon::prelude::*;
use serde::Deserialize;
use std::{collections::HashMap, path::{Path, PathBuf}, sync::{Arc, Mutex}};

#[derive(Deserialize, Clone)] #[serde(rename_all = "camelCase")]
pub struct Look { pub sun_dir: [f32; 3], pub zenith: String, pub horizon: String, pub glow: String, pub glow_i: f32, pub shafts: f32, pub haze: f32, pub deep: String, pub exposure: f32, pub sat: f32, pub tint_shadow: [f32; 3], pub tint_light: [f32; 3], pub vignette: f32, pub stars: f32, pub atmo: f32, pub relief: f32 }
#[derive(Deserialize)] pub struct Wave { pub z: f32, pub amp: f32 }
#[derive(Deserialize)] pub struct Cam { pub w: M4, pub p: M4, pub near: f32 }
#[derive(Deserialize)] pub struct TexRef { pub p: String, pub m: [f32; 9], pub flip: bool, pub wrap: [bool; 2], pub linear: bool, pub mip: bool, pub srgb: bool }
#[derive(Deserialize)] pub struct Block { pub mode: u8, pub rough: f32, pub metal: f32, pub light: f32 }
#[derive(Deserialize)] pub struct MatRef { pub lit: bool, pub color: [f32; 3], pub map: Option<TexRef>, pub emissive: [f32; 3], pub emap: Option<TexRef>, pub opacity: f32, pub transparent: bool, #[serde(rename = "alphaTest")] pub alpha_test: f32, pub side: u8, pub vc: bool, pub fog: bool, pub dw: bool, pub dt: bool, pub blend: u8, pub cw: bool, pub size: Option<f32>, pub att: Option<bool>, pub rot: f32, pub bias: f32, pub v: Option<Block> }
#[derive(Deserialize)] pub struct Item { pub k: String, pub w: M4, pub mat: Vec<usize>, pub ro: f32, pub cs: bool, pub g: Option<String>, pub groups: Option<Vec<[u32; 3]>>, pub range: Option<[u32; 2]>, pub n: Option<u32>, pub i: Option<String>, pub ic: Option<String>, pub center: Option<[f32; 2]> }
#[derive(Deserialize)] #[serde(tag = "t", rename_all = "lowercase")]
pub enum Light { Hemi { c: [f32; 3], g: [f32; 3] }, Dir { p: [f32; 3], q: [f32; 3], c: [f32; 3], shadow: bool, r: f32, far: f32 }, Point { p: [f32; 3], c: [f32; 3], dist: f32, decay: f32 } }
#[derive(Deserialize)] pub struct Fog { pub c: [f32; 3], pub near: f32, pub far: f32 }
#[derive(Deserialize)] pub struct Layer { pub time: f32, pub opacity: f32, pub flash: f32, pub storm: f32, pub look: Look, pub water: Option<f32>, pub wave: Option<Wave>, pub cam: Cam, pub fog: Option<Fog>, pub mats: Vec<MatRef>, pub items: Vec<Item>, pub lights: Vec<Light> }
pub fn hex(s: &str) -> V3 { let n = u32::from_str_radix(s.trim_start_matches('#'), 16).unwrap_or(0); let f = |k: u32| srgb_to_lin(((n >> k) & 255) as f32 / 255.0); v3(f(16), f(8), f(0)) }

/// a texture with mip levels: linear light, premultiplied alpha
pub struct Tex { pub lv: Vec<(u32, u32, Vec<[f32; 4]>)>, /** brightness step to the next texel right and down */ pub relief: Vec<[f32; 2]>, /** all levels in one block of memory: width, height, start */ pub at: [(i32, i32, u32); 14], pub px: Vec<[f32; 4]>, /** texel and all its neighbours are fully see-through */ pub empty: Vec<bool> }
impl Tex {
    fn new(b: &[u8], srgb: bool) -> Tex {
        let r = |o: usize| u32::from_le_bytes(b[o..o + 4].try_into().unwrap()); let (w, h) = (r(0), r(4));
        let mut lut = [0f32; 256]; for (i, l) in lut.iter_mut().enumerate() { let c = i as f32 / 255.0; *l = if srgb { srgb_to_lin(c) } else { c }; }
        let px = b[8..].chunks_exact(4).map(|c| { let a = c[3] as f32 / 255.0; [lut[c[0] as usize] * a, lut[c[1] as usize] * a, lut[c[2] as usize] * a, a] }).collect();
        let mut lv = vec![(w, h, px)];
        loop { let (w, h, p): &(u32, u32, Vec<[f32; 4]>) = lv.last().unwrap(); let (w, h) = (*w, *h); if w == 1 && h == 1 { break; } let (nw, nh) = ((w / 2).max(1), (h / 2).max(1)); let mut o = Vec::with_capacity((nw * nh) as usize);
            for y in 0..nh { for x in 0..nw { let mut s = [0f32; 4]; for (dx, dy) in [(0, 0), (1, 0), (0, 1), (1, 1)] { let q = p[(((y * 2 + dy).min(h - 1)) * w + (x * 2 + dx).min(w - 1)) as usize]; for k in 0..4 { s[k] += q[k] * 0.25; } } o.push(s); } }
            lv.push((nw, nh, o)); }
        let (w, h, p) = &lv[0]; let l = |x: u32, y: u32| { let c = p[(y.min(h - 1) * w + x.min(w - 1)) as usize]; c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722 };
        let relief = (0..w * h).map(|i| { let (x, y) = (i % w, i / w); [l(x + 1, y) - l(x, y), l(x, y + 1) - l(x, y)] }).collect(); let mut at = [(1, 1, 0); 14]; let mut px = vec![]; assert!(lv.len() <= 14, "texture larger than 8192"); for (i, l) in lv.iter().enumerate() { at[i] = (l.0 as i32, l.1 as i32, px.len() as u32); px.extend_from_slice(&l.2); } let (w, h, p) = &lv[0]; let (w, h) = (*w as i32, *h as i32); let empty = (0..w * h).map(|i| (-1..2).all(|y| (-1..2).all(|x| p[((i / w + y).rem_euclid(h) * w + (i % w + x).rem_euclid(w)) as usize][3] == 0.0))).collect(); Tex { lv, relief, at, px, empty }
    }
}
/// unit-scaled surface gradients of u and v
fn along(p: [V3; 3], uv: [[f32; 2]; 3]) -> [V3; 2] {
    let (a, b) = (p[1] - p[0], p[2] - p[0]); let nn = a.cross(b); let d = nn.dot(nn).max(1e-20); 
    let g = |k: usize| (b.cross(nn) * (uv[1][k] - uv[0][k]) + nn.cross(a) * (uv[2][k] - uv[0][k])) * (1.0 / d); let (u, v) = (g(0), g(1)); let k = 1.0 / u.len().max(v.len()).max(1e-12); [u * k, v * k]
}
pub struct Geo { pub v: Vec<[f32; 11]>, pub ix: Vec<u32>, pub flags: u32 }

/// one world-space triangle
#[derive(Clone, Copy)] pub struct Prim { pub p: [V3; 3], pub n: V3, pub uv: [[f32; 2]; 3], pub c: [V3; 3], pub sway: [f32; 3], /** directions in which u and v grow on the surface */ pub t: [V3; 2] }
/// triangles that sit close together; `n` is set when they all face the same way
pub struct Cluster { pub a: u32, pub b: u32, pub lo: V3, pub hi: V3, pub n: Option<V3> }
pub struct Mesh { pub prims: Vec<Prim>, pub clusters: Vec<Cluster> }

#[derive(Hash, PartialEq, Eq, Clone)] struct Key(String, String, String, [u32; 16], u32, u32, u8, bool);
pub struct Store { dir: PathBuf, tex: Mutex<HashMap<(String, bool), Arc<Tex>>>, geo: Mutex<HashMap<String, Arc<Geo>>>, mesh: Mutex<HashMap<Key, (Arc<Mesh>, u64, u64)>> }
pub struct Part { pub mesh: Arc<Mesh>, pub mat: usize, pub item: usize, /** unchanged for some frames */ pub still: bool }
impl Store {
    pub fn new(dir: &Path) -> Store { Store { dir: dir.into(), tex: Default::default(), geo: Default::default(), mesh: Default::default() } }
    fn blob(&self, n: &str) -> Vec<u8> { std::fs::read(self.dir.join("blob").join(n)).unwrap_or_else(|e| panic!("recording is missing blob {n}: {e}")) }
    pub fn layers(&self, frame: u32) -> Vec<Layer> { let p = self.dir.join(format!("frame/{frame:05}.json")); let s = std::fs::read(&p).unwrap_or_else(|e| panic!("{}: {e}", p.display())); serde_json::from_slice(&s).unwrap_or_else(|e| panic!("{}: {e}", p.display())) }
    pub fn texture(&self, r: &TexRef) -> Arc<Tex> { let k = (r.p.clone(), r.srgb); if let Some(t) = self.tex.lock().unwrap().get(&k) { return t.clone(); } let t = Arc::new(Tex::new(&self.blob(&r.p), r.srgb)); self.tex.lock().unwrap().insert(k, t.clone()); t }
    fn geometry(&self, h: &str) -> Arc<Geo> {
        if let Some(g) = self.geo.lock().unwrap().get(h) { return g.clone(); }
        let b = self.blob(h); let u = |o: usize| u32::from_le_bytes(b[o..o + 4].try_into().unwrap()); let (nv, ni) = (u(0) as usize, u(4) as usize); let f = |o: usize| f32::from_bits(u(o));
        let g = Arc::new(Geo { v: (0..nv).map(|i| std::array::from_fn(|k| f(16 + (i * 11 + k) * 4))).collect(), ix: (0..ni).map(|i| u(16 + nv * 44 + i * 4)).collect(), flags: u(8) });
        self.geo.lock().unwrap().insert(h.into(), g.clone()); g
    }
    /// every mesh of the layer as world triangles; unchanged ones come from the cache
    pub fn parts(&self, l: &Layer, tick: u64) -> Vec<Part> {
        let jobs: Vec<(usize, usize, u32, u32)> = l.items.iter().enumerate().filter(|(_, it)| it.k == "mesh").flat_map(|(i, it)| { let (ra, rn) = it.range.map(|r| (r[0], r[1])).unwrap_or((0, u32::MAX)); let end = ra.saturating_add(rn);
            match &it.groups { Some(g) => g.iter().filter_map(|g| { let (a, b) = (g[0].max(ra), g[0].saturating_add(g[1]).min(end)); (a < b && (g[2] as usize) < it.mat.len()).then(|| (i, it.mat[g[2] as usize], a, b)) }).collect::<Vec<_>>(), None => vec![(i, it.mat[0], ra, end)] } }).collect();
        let r = jobs.par_iter().map(|&(i, m, a, b)| {
            let (it, mt) = (&l.items[i], &l.mats[m]); let mode = mt.v.as_ref().map_or(0, |v| v.mode);
            let k = Key(it.g.clone().unwrap(), it.i.clone().unwrap_or_default(), it.ic.clone().unwrap_or_default(), it.w.map(f32::to_bits), a, b, mode, mt.vc);
            if let Some(e) = self.mesh.lock().unwrap().get_mut(&k) { e.1 = tick; return Part { mesh: e.0.clone(), mat: m, item: i, still: e.2 + 2 <= tick }; }
            let mesh = Arc::new(self.build(it, a, b, mode, mt.vc)); self.mesh.lock().unwrap().insert(k, (mesh.clone(), tick, tick)); Part { mesh, mat: m, item: i, still: false }
        }).collect();
        self.mesh.lock().unwrap().retain(|_, e| e.1 + 12 > tick); r
    }
    fn build(&self, it: &Item, a: u32, b: u32, mode: u8, vc: bool) -> Mesh {
        let g = self.geometry(it.g.as_ref().unwrap()); let b = (b as usize).min(g.ix.len()); let a = a as usize; let n = it.n.unwrap_or(1) as usize;
        let read = |h: &String| -> Vec<f32> { self.blob(h).chunks_exact(4).map(|c| f32::from_le_bytes(c.try_into().unwrap())).collect() };
        let (inst, icol) = (it.i.as_ref().map(read), it.ic.as_ref().map(read)); let nt = b.saturating_sub(a) / 3; let mut prims = Vec::with_capacity(nt * n);
        for k in 0..n {
            let m = inst.as_ref().map_or(it.w, |q| mul(&it.w, q[k * 16..k * 16 + 16].try_into().unwrap())); let d = det3(&m); if d == 0.0 || !d.is_finite() { if v3(m[0], m[1], m[2]).len() + v3(m[4], m[5], m[6]).len() + v3(m[8], m[9], m[10]).len() < 1e-9 { continue; } }
            let tint = icol.as_ref().map_or(v3(1.0, 1.0, 1.0), |q| v3(q[k * 3], q[k * 3 + 1], q[k * 3 + 2]));
            for t in 0..nt {
                let mut vs = [0, 1, 2].map(|j| &g.v[g.ix[a + t * 3 + j] as usize]); if d < 0.0 { vs.swap(1, 2); }
                let p = vs.map(|v| xf(&m, v3(v[0], v[1], v[2]))); let f = (p[1] - p[0]).cross(p[2] - p[0]); if f.dot(f) < 1e-16 { continue; }
                let nn = if g.flags & 1 != 0 { vs.iter().fold(v3(0.0, 0.0, 0.0), |s, v| s + xn(&m, v3(v[3], v[4], v[5]))) * d.signum() } else { f }; let nn = if nn.dot(nn) < 1e-16 { f } else { nn };
                prims.push(Prim { p, n: nn.norm(), uv: vs.map(|v| [v[6], v[7]]), c: vs.map(|v| if vc { v3(v[8], v[9], v[10]) * tint } else { tint }), sway: vs.map(|v| match mode { 1 => 0.035, 2 => 0.11 * sat(v[1]), _ => 0.0 }), t: along(p, vs.map(|v| [v[6], v[7]])) });
            }
        }
        // sort by 8-block cell, then cut into clusters of one cell and one facing
        let cell = |p: &Prim| { let c = (p.p[0] + p.p[1] + p.p[2]) * (1.0 / 24.0); ((c.x.floor() as i32 + 512) as u64) << 40 | ((c.z.floor() as i32 + 512) as u64) << 20 | (c.y.floor() as i32 + 512) as u64 };
        let face = |p: &Prim| (p.n.x * 100.0).round() as i64 * 1_000_000 + (p.n.y * 100.0).round() as i64 * 1000 + (p.n.z * 100.0).round() as i64;
        if prims.len() > 64 { prims.sort_by_cached_key(|p| (cell(p), face(p))); }
        let mut clusters: Vec<Cluster> = vec![]; let mut s = 0;
        while s < prims.len() { let k = (cell(&prims[s]), face(&prims[s])); let mut e = s + 1; let small = prims.len() <= 64; while e < prims.len() && (small || (e - s < 512 && (cell(&prims[e]), face(&prims[e])) == k)) { e += 1; }
            let (mut lo, mut hi) = (prims[s].p[0], prims[s].p[0]); for p in &prims[s..e] { for q in p.p { lo = lo.min(q); hi = hi.max(q); } } let pad = if mode > 0 { 0.4 } else { 0.0 };
            let same = mode == 0 && prims[s..e].iter().all(|p| p.n.dot(prims[s].n) > 0.9999); clusters.push(Cluster { a: s as u32, b: e as u32, lo: lo - v3(pad, pad, pad), hi: hi + v3(pad, pad, pad), n: same.then_some(prims[s].n) }); s = e; }
        Mesh { prims, clusters }
    }
    /// sprites, points and lines become camera-facing quads
    pub fn quads(&self, l: &Layer, it: &Item, px: f32) -> Vec<Prim> {
        let c = &l.cam.w; let (r, u, b, eye) = (v3(c[0], c[1], c[2]), v3(c[4], c[5], c[6]), v3(c[8], c[9], c[10]), v3(c[12], c[13], c[14])); let m = &l.mats[it.mat[0]]; let one = v3(1.0, 1.0, 1.0);
        let quad = |o: V3, x: V3, y: V3, cx: f32, cy: f32, col: V3| { let p = |s: f32, t: f32| o + x * (s - cx) + y * (t - cy); let (a, b1, c1, d) = (p(0.0, 0.0), p(1.0, 0.0), p(1.0, 1.0), p(0.0, 1.0));
            [Prim { p: [a, b1, c1], n: b, uv: [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]], c: [col; 3], sway: [0.0; 3], t: [V3::default(); 2] }, Prim { p: [a, c1, d], n: b, uv: [[0.0, 0.0], [1.0, 1.0], [0.0, 1.0]], c: [col; 3], sway: [0.0; 3], t: [V3::default(); 2] }] };
        let mut out = vec![]; let o = v3(it.w[12], it.w[13], it.w[14]);
        if it.k == "sprite" { let (sx, sy) = (v3(it.w[0], it.w[1], it.w[2]).len(), v3(it.w[4], it.w[5], it.w[6]).len()); let (s, k) = m.rot.sin_cos(); let q = it.center.unwrap_or([0.5, 0.5]); out.extend(quad(o, (r * k + u * s) * sx, (u * k - r * s) * sy, q[0], q[1], one)); return out; }
        let g = self.geometry(it.g.as_ref().unwrap()); let pix = |p: V3| (eye - p).dot(b).max(0.01) * px;
        if it.k == "points" { for v in &g.v { let p = xf(&it.w, v3(v[0], v[1], v[2])); if (eye - p).dot(b) < 0.05 { continue; } let s = m.size.unwrap_or(1.0); let s = if m.att.unwrap_or(true) { s } else { s * pix(p) }; out.extend(quad(p, r * s, u * s, 0.5, 0.5, if m.vc { v3(v[8], v[9], v[10]) } else { one })); } }
        else { for e in g.ix.chunks_exact(2) { let [p, q] = [e[0], e[1]].map(|i| { let v = &g.v[i as usize]; xf(&it.w, v3(v[0], v[1], v[2])) }); let side = (q - p).cross(eye - p).norm() * pix(p) * 1.5; out.extend(quad(p, side, q - p, 0.5, 0.0, one)); } }
        out
    }
}
