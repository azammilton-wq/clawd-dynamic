//! Triangle setup, binning into 64x64 tiles, and the tile rasteriser (visibility only: nearest depth and triangle id).
use crate::{math::*, scene::*};
use rayon::prelude::*;
pub const TS: usize = 64;
pub const NONE: u32 = u32::MAX;
/// sample positions inside a pixel
pub const MS4: [[f32; 2]; 4] = [[0.375, 0.125], [0.875, 0.375], [0.625, 0.875], [0.125, 0.625]];
pub const MS1: [[f32; 2]; 1] = [[0.5, 0.5]];

/// screen-space triangle. `e`: edge planes (inside >= 0). `d`: depth plane, larger is nearer (1/distance, or 1-z for the sun)
#[derive(Clone, Copy)] pub struct Hot { pub e: [[f32; 3]; 3], pub d: [f32; 3], pub top: f32, pub x: [i16; 2], pub y: [i16; 2], pub part: u32 }
/// what shading needs: perspective-correct planes of uv and colour, and the normal
#[derive(Clone, Copy)] pub struct Cold { pub u: [f32; 3], pub v: [f32; 3], pub c: [[f32; 3]; 3], pub flat: bool, pub n: V3, pub t: [V3; 2], pub part: u32 }
#[derive(Default)] pub struct Chunk { pub hot: Vec<Hot>, pub cold: Vec<Cold>, pub bins: Vec<(u32, u32)>, pub start: Vec<u32> }

/// a projection to a w x h image. rows map world to (x*w, y*w, w); ortho views keep w = 1 and a depth row
#[derive(Clone)] pub struct View { pub w: usize, pub h: usize, pub rx: [f32; 4], pub ry: [f32; 4], pub rw: [f32; 4], pub rz: Option<[f32; 4]>, pub near: f32, pub eye: V3, pub flip: bool, pub clip_y: Option<f32>, pub planes: Vec<[f32; 4]> }
#[inline(always)] fn row(r: &[f32; 4], p: V3) -> f32 { r[0] * p.x + r[1] * p.y + r[2] * p.z + r[3] }
impl View {
    pub fn persp(c: &Cam, w: usize, h: usize, mirror: Option<f32>) -> View {
        let m = &c.w; let mut ax = [[m[0], m[1], m[2]], [m[4], m[5], m[6]], [m[8], m[9], m[10]]]; let mut eye = v3(m[12], m[13], m[14]); let mut off = 0.0;
        if let Some(y) = mirror { for a in &mut ax { a[1] = -a[1]; } eye.y = 2.0 * y - eye.y; off = 0.0; }
        let t = |a: [f32; 3]| [a[0], a[1], a[2], -(a[0] * eye.x + a[1] * eye.y + a[2] * eye.z) + off]; let (x, y, z) = (t(ax[0]), t(ax[1]), t(ax[2])); let rw = z.map(|v| -v);
        let (hw, hh) = (w as f32 * 0.5, h as f32 * 0.5); let rx: [f32; 4] = std::array::from_fn(|i| hw * c.p[0] * x[i] + hw * rw[i]); let ry: [f32; 4] = std::array::from_fn(|i| -hh * c.p[5] * y[i] + hh * rw[i]);
        let sub = |a: &[f32; 4], b: &[f32; 4], k: f32| -> [f32; 4] { std::array::from_fn(|i| b[i] * k - a[i]) };
        let planes = vec![rx, ry, sub(&rx, &rw, w as f32), sub(&ry, &rw, h as f32), [rw[0], rw[1], rw[2], rw[3] - c.near]];
        View { w, h, rx, ry, rw, rz: None, near: c.near, eye, flip: mirror.is_some(), clip_y: mirror, planes }
    }
    /// the sun: looks from p to q, half-size r
    pub fn ortho(p: V3, q: V3, r: f32, far: f32, n: usize) -> View {
        let z = (p - q).norm(); let x = v3(0.0, 1.0, 0.0).cross(z).norm(); let y = z.cross(x); let (h, k) = (n as f32 * 0.5, n as f32 * 0.5 / r);
        let rx = [x.x * k, x.y * k, x.z * k, h - x.dot(p) * k]; let ry = [-y.x * k, -y.y * k, -y.z * k, h + y.dot(p) * k]; let f = 1.0 / far; let rz = [z.x * f, z.y * f, z.z * f, 1.0 - z.dot(p) * f];
        let nf = n as f32; let neg = |a: &[f32; 4]| [-a[0], -a[1], -a[2], nf - a[3]];
        View { w: n, h: n, rx, ry, rw: [0.0, 0.0, 0.0, 1.0], rz: Some(rz), near: 0.0, eye: p + z * 1e6, flip: false, clip_y: None, planes: vec![rx, ry, neg(&rx), neg(&ry), rz] }
    }
    #[inline(always)] pub fn map(&self, p: V3) -> [f32; 3] { [row(&self.rx, p), row(&self.ry, p), row(&self.rw, p)] }
    pub fn tiles(&self) -> (usize, usize) { (self.w.div_ceil(TS), self.h.div_ceil(TS)) }
    fn sees(&self, c: &Cluster) -> bool {
        for p in &self.planes { if row(p, v3(if p[0] > 0.0 { c.hi.x } else { c.lo.x }, if p[1] > 0.0 { c.hi.y } else { c.lo.y }, if p[2] > 0.0 { c.hi.z } else { c.lo.z })) < 0.0 { return false; } }
        self.clip_y.map_or(true, |y| c.hi.y > y)
    }
}
#[derive(Clone, Copy, Default)] struct Cv { x: f32, y: f32, w: f32, z: f32, uv: [f32; 2], c: V3, wy: f32 }
pub struct Wind { pub t: f32, pub k: f32 }
impl Wind { #[inline(always)] fn at(&self, p: V3, s: f32) -> V3 { if s == 0.0 { return p; } let a = s * self.k * (0.55 + 0.45 * sin(self.t * 0.9 + p.x * 0.11 + p.z * 0.07));
    v3(p.x + a * (sin(self.t * 2.3 + p.x * 0.9 + p.y * 0.6 + p.z * 0.7) + 0.4 * sin(self.t * 4.7 + p.z * 2.1)), p.y, p.z + a * 0.7 * cos(self.t * 1.9 + p.z * 0.8 + p.y * 0.5 + p.x * 0.5)) } }

impl Chunk {
    #[inline(always)] pub fn tri(&mut self, vw: &View, p: &Prim, part: u32, side: u8, wind: &Wind, bias: f32, cold: bool) {
        let v: [Cv; 3] = std::array::from_fn(|i| { let q = wind.at(p.p[i], p.sway[i]); let m = vw.map(q); Cv { x: m[0], y: m[1], w: m[2], z: vw.rz.map_or(0.0, |r| row(&r, q)), uv: p.uv[i], c: p.c[i], wy: q.y } });
        if vw.rz.is_none() {
            let (w, h) = (vw.w as f32, vw.h as f32);
            if v.iter().all(|a| a.w < vw.near) || v.iter().all(|a| a.x < 0.0) || v.iter().all(|a| a.y < 0.0) || v.iter().all(|a| a.x > w * a.w) || v.iter().all(|a| a.y > h * a.w) { return; }
            let under = |a: &Cv| vw.clip_y.is_some_and(|y| a.wy < y);
            if v.iter().any(|a| a.w < vw.near || under(a)) {
                let mut poly: Vec<Cv> = v.to_vec(); let dist: [&dyn Fn(&Cv) -> f32; 2] = [&|a| a.w - vw.near * 1.001, &|a| vw.clip_y.map_or(1.0, |y| a.wy - y)];
                for d in dist { let mut o = Vec::with_capacity(6); for i in 0..poly.len() { let (a, b) = (poly[i], poly[(i + 1) % poly.len()]); let (da, db) = (d(&a), d(&b)); if da >= 0.0 { o.push(a); } if (da >= 0.0) != (db >= 0.0) { let k = da / (da - db); o.push(Cv { x: mix(a.x, b.x, k), y: mix(a.y, b.y, k), w: mix(a.w, b.w, k), z: 0.0, uv: [mix(a.uv[0], b.uv[0], k), mix(a.uv[1], b.uv[1], k)], c: a.c.mix(b.c, k), wy: mix(a.wy, b.wy, k) }); } } poly = o; if poly.len() < 3 { return; } }
                for i in 1..poly.len() - 1 { self.setup(vw, [poly[0], poly[i], poly[i + 1]], p.n, p.t, part, side, bias, cold); } return;
            }
        }
        self.setup(vw, v, p.n, p.t, part, side, bias, cold);
    }
    #[inline(always)] fn setup(&mut self, vw: &View, v: [Cv; 3], n: V3, t: [V3; 2], part: u32, side: u8, bias: f32, cold: bool) {
        let ortho = vw.rz.is_some(); let iw = v.map(|a| 1.0 / a.w as f64); let x: [f64; 3] = std::array::from_fn(|i| a64(v[i].x) * iw[i]); let y: [f64; 3] = std::array::from_fn(|i| a64(v[i].y) * iw[i]);
        let mut ar = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0]); // y points down: front faces are negative
        if vw.flip { ar = -ar; } let front = ar < 0.0; if ar == 0.0 || !ar.is_finite() || (side == 0 && !front) || (side == 1 && front) { return; }
        let ar = if vw.flip { -ar } else { ar };
        let (xl, xh) = (x[0].min(x[1]).min(x[2]), x[0].max(x[1]).max(x[2])); let (yl, yh) = (y[0].min(y[1]).min(y[2]), y[0].max(y[1]).max(y[2]));
        // no sample can lie inside: skip early (tiny far-away triangles)
        let (x0, x1, y0, y1) = ((xl - 0.875).ceil().max(0.0), (xh - 0.125).floor().min(vw.w as f64 - 1.0), (yl - 0.875).ceil().max(0.0), (yh - 0.125).floor().min(vw.h as f64 - 1.0)); if x0 > x1 || y0 > y1 { return; }
        // edges stay unscaled: neighbours then share exactly the same (negated) edge, so there are no cracks
        let s = 1.0 / ar; let mut e = [[0f64; 3]; 3];
        for i in 0..3 { let (j, k) = ((i + 1) % 3, (i + 2) % 3); e[i] = [y[j] - y[k], x[k] - x[j], x[j] * y[k] - x[k] * y[j]]; }
        let plane = |a: [f64; 3]| -> [f32; 3] { std::array::from_fn(|k| ((e[0][k] * a[0] + e[1][k] * a[1] + e[2][k] * a[2]) * s) as f32) };
        let b = 1.0 - bias as f64 * 2e-5; let d = if ortho { plane(v.map(|a| a.z as f64)) } else { plane(iw.map(|i| i * b)) };
        let id = self.hot.len() as u32; self.hot.push(Hot { e: e.map(|r| r.map(|q| (q * s.signum()) as f32)), d, top: if ortho { v[0].z.max(v[1].z).max(v[2].z) } else { (iw[0].max(iw[1]).max(iw[2]) * b) as f32 }, x: [x0 as i16, x1 as i16], y: [y0 as i16, y1 as i16], part });
        if !cold { self.cold.push(Cold { u: [0.0; 3], v: [0.0; 3], c: [[0.0; 3]; 3], flat: true, n, t, part }); } else { let at = |f: &dyn Fn(&Cv) -> f32| plane(std::array::from_fn(|i| f(&v[i]) as f64 * iw[i])); let flat = v[0].c == v[1].c && v[0].c == v[2].c; let c = v[0].c;
            self.cold.push(Cold { u: at(&|a| a.uv[0]), v: at(&|a| a.uv[1]), c: if flat { [[c.x, c.y, c.z], [0.0; 3], [0.0; 3]] } else { [at(&|a| a.c.x), at(&|a| a.c.y), at(&|a| a.c.z)] }, flat, n: if front { n } else { -n }, t, part }); }
        let tw = vw.w.div_ceil(TS) as u32; let t = |v: f64| (v as u32) / TS as u32;
        for ty in t(y0)..=t(y1) { for tx in t(x0)..=t(x1) { self.bins.push((ty * tw + tx, id)); } }
    }
    /// group the bin list by tile, keeping the order inside a tile
    pub fn finish(&mut self, tiles: usize) {
        let mut st = vec![0u32; tiles + 1]; for b in &self.bins { st[b.0 as usize + 1] += 1; } for i in 0..tiles { st[i + 1] += st[i]; }
        let mut at = st.clone(); let mut o = vec![(0, 0); self.bins.len()]; for b in &self.bins { let k = &mut at[b.0 as usize]; o[*k as usize] = *b; *k += 1; } self.bins = o; self.start = st;
    }
    #[inline(always)] pub fn tile(&self, t: usize) -> &[(u32, u32)] { &self.bins[self.start[t] as usize..self.start[t + 1] as usize] }
}
#[inline(always)] fn a64(v: f32) -> f64 { v as f64 }

/// what the rasteriser needs to know per part
pub struct PartInfo { pub mesh: std::sync::Arc<Mesh>, pub side: u8, pub bias: f32, pub cutout: bool, pub still: bool }
/// project all visible clusters on all cores
pub fn geometry(vw: &View, parts: &[(u32, &PartInfo)], wind: &Wind, cold: bool) -> Vec<Chunk> {
    let mut vis: Vec<(u32, &PartInfo, u32, u32, f32)> = parts.iter().flat_map(|&(id, p)| p.mesh.clusters.iter().filter(move |c| {
        if !vw.sees(c) { return false; }
        match (c.n, p.side) { (Some(n), 0) => { let q = v3(if n.x > 0.0 { c.lo.x } else { c.hi.x }, if n.y > 0.0 { c.lo.y } else { c.hi.y }, if n.z > 0.0 { c.lo.z } else { c.hi.z }); n.dot(vw.eye - q) > 0.0 } _ => true }
    }).map(move |c| { let m = (c.lo + c.hi) * 0.5; (id, p, c.a, c.b, vw.rz.map_or_else(|| { let q = vw.eye.max(c.lo).min(c.hi) - vw.eye; q.dot(q) }, |r| -row(&r, m))) })).collect();
    vis.sort_unstable_by(|a, b| a.4.total_cmp(&b.4)); // nearest first, so hidden things are rejected early
    let total: usize = vis.iter().map(|v| (v.3 - v.2) as usize).sum(); let want = (total / (rayon::current_num_threads() * 6)).max(2000); let mut groups = vec![]; let (mut s, mut n) = (0, 0);
    for i in 0..vis.len() { n += (vis[i].3 - vis[i].2) as usize; if n >= want || i + 1 == vis.len() { groups.push(&vis[s..=i]); s = i + 1; n = 0; } }
    let (tw, th) = vw.tiles();
    groups.into_par_iter().map(|g| { let mut c = Chunk::default(); for &(id, p, a, b, _) in g { for q in &p.mesh.prims[a as usize..b as usize] { c.tri(vw, q, id, p.side, wind, p.bias, cold || p.cutout); } } c.finish(tw * th); c }).collect()
}

pub struct TileBuf<const S: usize> { pub d: [[f32; TS * TS]; S], pub id: [[u32; TS * TS]; S], /** farthest depth in each 16x16 block */ pub z: [f32; 16], pub since: u32 }
impl<const S: usize> TileBuf<S> {
    pub fn new() -> Box<Self> { Box::new(TileBuf { d: [[0.0; TS * TS]; S], id: [[NONE; TS * TS]; S], z: [0.0; 16], since: 0 }) }
    pub fn clear(&mut self) { for s in 0..S { self.d[s].fill(0.0); self.id[s].fill(NONE); } self.z = [0.0; 16]; self.since = 0; }
    fn blocks(&mut self) { self.since = 0; let mut z = [f32::MAX; 16]; for d in &self.d { for (y, r) in d.chunks_exact(TS).enumerate() { for (x, c) in r.chunks_exact(16).enumerate() { let k = y / 16 * 4 + x; z[k] = c.iter().fold(z[k], |a, &b| if b < a { b } else { a }); } } } self.z = z; }
    /// is the triangle behind everything already drawn where it would go?
    #[inline(always)] pub fn hidden(&mut self, h: &Hot, tx: usize, ty: usize) -> bool { let f = |v: i16, o: usize| ((v as i32 - (o * TS) as i32).clamp(0, TS as i32 - 1) / 16) as usize; for y in f(h.y[0], ty)..=f(h.y[1], ty) { for x in f(h.x[0], tx)..=f(h.x[1], tx) { if h.top > self.z[y * 4 + x] { self.since += 1; if self.since > 40 { self.blocks(); } return false; } } } true }
    /// draw one triangle. `alpha`: Some(test) for cut-out textures, called with (x, y, 1/w)
    #[inline(always)] pub fn draw(&mut self, h: &Hot, id: u32, tx: usize, ty: usize, ms: &[[f32; 2]; S], alpha: Option<&dyn Fn(f32, f32, f32) -> bool>) {
        let (ox, oy) = ((tx * TS) as i32, (ty * TS) as i32); let (x0, x1) = ((h.x[0] as i32 - ox).max(0), (h.x[1] as i32 - ox).min(TS as i32 - 1)); let (y0, y1) = ((h.y[0] as i32 - oy).max(0), (h.y[1] as i32 - oy).min(TS as i32 - 1));
        let ia: [f32; 3] = std::array::from_fn(|k| if h.e[k][0] != 0.0 { -1.0 / h.e[k][0] } else { 0.0 });
        for s in 0..S {
            let (fx, fy) = (ox as f32 + ms[s][0], oy as f32 + ms[s][1]); let (depth, ids) = (&mut self.d[s], &mut self.id[s]);
            let c: [f32; 3] = std::array::from_fn(|k| h.e[k][0] * fx + h.e[k][1] * fy + h.e[k][2]); let dc = h.d[0] * fx + h.d[1] * fy + h.d[2];
            for y in y0..=y1 {
                let (mut lo, mut hi) = (x0 as f32, x1 as f32); let yf = y as f32;
                for k in 0..3 { let r = c[k] + h.e[k][1] * yf; let a = h.e[k][0]; if a > 0.0 { lo = lo.max(r * ia[k]); } else if a < 0.0 { hi = hi.min(r * ia[k]); } else if r < 0.0 { hi = -1.0; } }
                let (a, b) = (lo.ceil() as i32, hi.floor() as i32); if a > b { continue; }
                let base = y as usize * TS; let r = base + a as usize..base + b as usize + 1; let d0 = dc + h.d[1] * yf;
                let (dr, ir) = (&mut depth[r.clone()], &mut ids[r]);
                match alpha {
                    None => for (i, (d, q)) in dr.iter_mut().zip(ir).enumerate() { let v = d0 + h.d[0] * (a + i as i32) as f32; let m = v > *d; *d = if m { v } else { *d }; *q = if m { id } else { *q }; },
                    Some(f) => for (i, (d, q)) in dr.iter_mut().zip(ir).enumerate() { let x = (a + i as i32) as f32; let v = d0 + h.d[0] * x; if v > *d && f(fx + x, fy + yf, v) { *d = v; *q = id; } },
                }
            }
        }
    }
}
