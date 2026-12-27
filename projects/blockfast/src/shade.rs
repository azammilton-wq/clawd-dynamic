//! Materials, texture lookups, sky and lighting. Lighting works on batches of points, field by field, so it vectorises.
//! The sky gradient and the GGX highlight follow Ray Ferric's MIT-licensed OptiFine Shaders (see NOTICE).
use crate::{math::*, raster::*, scene::*};
use std::{f32::consts::PI, sync::Arc};

pub struct Map { pub t: Arc<Tex>, m: [f32; 6], wrap: [bool; 2], linear: bool, mip: bool }
impl Map {
    pub fn new(st: &Store, r: &TexRef) -> Map { let t = st.texture(r); let m = &r.m; let (mut a, b) = ([m[0], m[3], m[6]], [m[1], m[4], m[7]]); let b = if r.flip { [-b[0], -b[1], 1.0 - b[2]] } else { b }; for v in &mut a { *v += 0.0; }
        Map { t, m: [a[0], a[1], a[2], b[0], b[1], b[2]], wrap: r.wrap, linear: r.linear, mip: r.mip } }
    /// mesh uv to texture space (0..1, y down)
    #[inline(always)] pub fn st(&self, u: f32, v: f32) -> (f32, f32) { (self.m[0] * u + self.m[1] * v + self.m[2], self.m[3] * u + self.m[4] * v + self.m[5]) }
    #[inline(always)] fn grad(&self, u: f32, v: f32) -> (f32, f32) { (self.m[0] * u + self.m[1] * v, self.m[3] * u + self.m[4] * v) }
    #[inline(always)] fn at(&self, l: usize, x: i32, y: i32) -> [f32; 4] { let (w, h, o) = self.t.at[l]; let p = |x: i32, y: i32| self.t.px[(o as i32 + y * w + x) as usize]; if (x as u32) < w as u32 && (y as u32) < h as u32 { return p(x, y); } let x = if self.wrap[0] { x.rem_euclid(w) } else { x.clamp(0, w - 1) }; let y = if self.wrap[1] { y.rem_euclid(h) } else { y.clamp(0, h - 1) }; p(x, y) }
    #[inline(always)] pub fn nearest(&self, l: usize, s: f32, t: f32) -> [f32; 4] { let q = self.t.at[l]; self.at(l, (s * q.0 as f32).floor() as i32, (t * q.1 as f32).floor() as i32) }
    /// true when nothing is drawn around this point (only valid while a texel covers more than a pixel)
    #[inline(always)] pub fn blank(&self, s: f32, t: f32) -> bool { let (w, h, _) = self.t.at[0]; let (s, t) = (if self.wrap[0] { fract(s) } else { sat(s) }, if self.wrap[1] { fract(t) } else { sat(t) }); self.t.empty[(((t * h as f32) as i32).min(h - 1) * w + ((s * w as f32) as i32).min(w - 1)) as usize] }
    /// bilinear with the blend zone squeezed to `fw` texels: hard pixel art up close, but without jagged texel edges
    #[inline(always)] fn soft(&self, l: usize, s: f32, t: f32, fw: f32) -> [f32; 4] {
        let q = self.t.at[l]; let (x, y) = (s * q.0 as f32 - 0.5, t * q.1 as f32 - 0.5); let (ix, iy) = (x.floor(), y.floor()); let k = 1.0 / fw.max(1e-4); let (fx, fy) = (sat((x - ix - 0.5) * k + 0.5), sat((y - iy - 0.5) * k + 0.5)); let (ix, iy) = (ix as i32, iy as i32);
        let pick = |fx: f32, x: i32| if fx <= 0.0 { (x, x) } else if fx >= 1.0 { (x + 1, x + 1) } else { (x, x + 1) }; let (xa, xb) = pick(fx, ix); let (ya, yb) = pick(fy, iy);
        if xa == xb && ya == yb { return self.at(l, xa, ya); }
        let (a, b, c, d) = (self.at(l, xa, ya), self.at(l, xb, ya), self.at(l, xa, yb), self.at(l, xb, yb)); std::array::from_fn(|i| mix(mix(a[i], b[i], fx), mix(c[i], d[i], fx), fy))
    }
    /// filtered colour for a pixel footprint given by its two uv steps
    #[inline(always)] pub fn sample(&self, s: f32, t: f32, dx: (f32, f32), dy: (f32, f32)) -> [f32; 4] {
        let (w, h) = (self.t.at[0].0 as f32, self.t.at[0].1 as f32); let (a, b) = (self.grad(dx.0, dx.1), self.grad(dy.0, dy.1)); let (a, b) = ((a.0 * w, a.1 * h), (b.0 * w, b.1 * h));
        let (la, lb) = ((a.0 * a.0 + a.1 * a.1).sqrt(), (b.0 * b.0 + b.1 * b.1).sqrt()); let (maj, min, g) = if la > lb { (la, lb, (a.0 / w, a.1 / h)) } else { (lb, la, (b.0 / w, b.1 / h)) };
        if self.linear && maj <= 1.0 { return self.soft(0, s, t, 1.0); }
        if maj <= 1.0 || !self.mip { return if maj > 1.5 { self.nearest(0, s, t) } else { self.soft(0, s, t, maj.min(1.0)) }; }
        let n = (maj / min.max(0.35)).ceil().min(6.0).max(1.0); let l = log2((maj / n).max(1.0)).max(0.0); let top = self.t.lv.len() - 1; let l0 = (l as usize).min(top); let l1 = (l0 + 1).min(top); let f = l - l.floor(); let mut o = [0f32; 4];
        for i in 0..n as i32 { let k = (i as f32 + 0.5) / n - 0.5; let (s, t) = (s + g.0 * k, t + g.1 * k); let a = self.soft(l0, s, t, 1.0); if f > 0.02 && l1 != l0 { let b = self.soft(l1, s, t, 1.0); for j in 0..4 { o[j] += mix(a[j], b[j], f); } } else { for j in 0..4 { o[j] += a[j]; } } }
        o.map(|v| v / n)
    }
}
pub struct Mat { pub lit: bool, pub color: V3, pub map: Option<Map>, pub emis: V3, pub emap: Option<Map>, pub opacity: f32, pub at: f32, pub fog: bool, pub add: bool, pub mode: u8, pub rough: f32, pub metal: f32, pub spec: bool, pub relief: bool, pub block: bool, pub blocklight: bool }
impl Mat { pub fn new(st: &Store, m: &MatRef) -> Mat { let v = m.v.as_ref(); let mode = v.map_or(0, |v| v.mode); let bl = v.is_some_and(|v| v.light > 0.0); let black = m.emissive == [0.0; 3];
    Mat { lit: m.lit, color: m.color.into(), map: m.map.as_ref().map(|t| Map::new(st, t)), emis: m.emissive.into(), emap: if black { None } else { m.emap.as_ref().map(|t| Map::new(st, t)) }, opacity: if m.transparent { m.opacity } else { 1.0 }, at: m.alpha_test, fog: m.fog, add: m.blend == 2, mode, rough: v.map_or(0.8, |v| v.rough), metal: v.map_or(0.0, |v| v.metal), spec: v.is_some() && mode != 2, relief: v.is_some() && mode != 2 && !bl && m.map.is_some(), block: v.is_some(), blocklight: bl } } }

pub struct Point { pub p: V3, pub c: V3, pub dist: f32, pub decay: f32 }
/// everything constant during one image
pub struct Env { pub eye: V3, pub fwd: V3, pub sun: V3, pub sun_c: V3, pub sky_c: V3, pub gnd_c: V3, pub pts: Vec<Point>, pub fog_c: V3, pub fog: [f32; 2], pub zen: V3, pub hor: V3, pub glow: V3, pub glow_i: f32, pub stars: f32, pub cover: f32, pub atmo: f32, pub time: f32, pub wet: f32, pub relief: f32, pub storm: f32, pub deep: V3 }
/// the sun's depth image
pub struct Shadow { pub vw: View, pub d: Vec<f32>, /** every 4th texel, for the light shafts */ pub lo: Vec<f32>, /** farthest depth per 8x8 block */ pub min: Vec<f32>, pub ok: bool }
impl Shadow {
    #[inline(always)] fn get(&self, x: i32, y: i32) -> f32 { let n = self.vw.w as i32; if x < 0 || y < 0 || x >= n || y >= n { 0.0 } else { self.d[(y * n + x) as usize] } }
    #[inline(always)] pub fn uvz(&self, p: V3) -> (f32, f32, f32) { let m = self.vw.map(p); let r = self.vw.rz.as_ref().unwrap(); (m[0], m[1], r[0] * p.x + r[1] * p.y + r[2] * p.z + r[3]) }
    #[inline(always)] pub fn hard(&self, p: V3) -> f32 { if !self.ok { return 1.0; } let (x, y, z) = self.uvz(p); if self.get(x.floor() as i32, y.floor() as i32) > z + 0.0006 { 0.0 } else { 1.0 } }
    #[inline(always)] pub fn lit(&self, x: f32, y: f32, z: f32) -> bool { let (x, y) = (x * 0.25, y * 0.25); if !(x >= 0.0 && y >= 0.0 && x < 512.0 && y < 512.0) { return true; } self.lo[y as usize * 512 + x as usize] <= z + 0.0006 }
    /// 4x4 texel tent: smooth, about two texels wide
    #[inline(always)] pub fn soft(&self, p: V3, n: V3, nl: f32) -> f32 {
        if !self.ok { return 1.0; } let (x, y, z) = self.uvz(p + n * 0.035); let bias = 0.00025 + 0.0004 * (1.0 - nl); let (x, y) = (x - 0.5, y - 0.5); let (ix, iy) = (x.floor(), y.floor()); let (fx, fy) = (x - ix, y - iy); let (ix, iy) = (ix as i32, iy as i32);
        let wx = [1.0 - fx, 1.0, 1.0, fx]; let wy = [1.0 - fy, 1.0, 1.0, fy]; let mut s = 0.0; let n = self.vw.w as i32;
        if ix > 0 && iy > 0 && ix + 3 < n && iy + 3 < n { let q = z + bias; let m = |x: i32, y: i32| self.min[((y >> 3) * 256 + (x >> 3)) as usize] > q; if m(ix - 1, iy - 1) && m(ix + 2, iy + 2) && m(ix + 2, iy - 1) && m(ix - 1, iy + 2) { return 0.0; } for (j, wy) in wy.iter().enumerate() { let o = ((iy - 1 + j as i32) * n + ix - 1) as usize; let r: &[f32; 4] = self.d[o..o + 4].try_into().unwrap(); let mut k = 0.0; for i in 0..4 { k += if r[i] <= q { wx[i] } else { 0.0 }; } s += k * wy; } return s / 9.0; }
        for j in 0..4 { let mut r = 0.0; for i in 0..4 { if self.get(ix - 1 + i as i32, iy - 1 + j as i32) <= z + bias { r += wx[i]; } } s += r * wy[j]; } s / 9.0
    }
}

#[inline(always)] fn soft1(v: f32) -> f32 { 1.0 - exp(-1.5 * v) }
/// gradient sky that follows the height of the sun (after Ray Ferric)
#[inline(always)] fn atmosphere(d: V3, l: V3) -> V3 {
    let mut s = v3(0.0, 0.3, 0.8).mix(v3(0.4, 0.8, 1.0), soft1(exp(-d.y * 4.0))) * smooth(-0.3, 0.2, l.y); let q = d.dot(l) * 0.5 + 0.5; let q2 = q * q;
    s = s.mix(v3(0.8, 0.6, 0.1).mix(v3(0.4, 0.8, 1.0), smooth(-0.1, 0.2, l.y)), q2 * q2 * q * 0.5); let g = s.lum(); s = s.mix(v3(g, g, g), soft1(exp(-l.y * 10.0) * 0.25)); let t = 1.0 - smooth(0.2, 0.5, l.y);
    s = s.mix(v3(0.8, 0.6, 0.1), soft1(exp(-d.y * 5.0)) * t); s.mix(v3(1.0, 0.3, 0.2), soft1(exp(-d.y * 20.0) * 0.8) * t) * smooth(-0.3, 0.0, l.y)
}
impl Env {
    #[inline(always)] pub fn sky_base(&self, d: V3) -> V3 {
        let y = d.y.max(0.0); let mu = d.dot(self.sun).max(0.0); let c = self.hor.mix(self.zen, pow(smooth(0.0, 0.75, y), 0.6)); let c = c.mix(atmosphere(v3(d.x, y, d.z), self.sun), self.atmo); let m2 = mu * mu; let m5 = m2 * m2 * mu;
        c + self.glow * (self.glow_i * (0.35 * m5 * (0.4 + exp(-y * 5.0)) + 0.6 * pow(mu, 48.0)))
    }
    /// brightness of a star here, hidden behind clouds
    #[inline(always)] pub fn star(&self, d: V3) -> f32 { let g = 90.0 / (d.y.abs() + 0.35); let (gx, gz) = ((d.x * g).floor(), (d.z * g).floor()); if d.y <= 0.02 || hash21(gx, gz) <= 0.9965 { return 0.0; } let k = 1.6 / (d.y + 0.12); let th = mix(0.52, 0.2, self.cover); let m = smooth(th, th + 0.28, fbm(d.x * k + self.time * 0.012, d.z * k)) * smooth(0.02, 0.22, d.y); self.stars * (1.0 - m) * (0.45 + 0.5 * sin(self.time * 2.0 + gx * 7.0)) }
    #[inline(always)] pub fn sky(&self, d: V3) -> V3 {
        let c = self.sky_base(d); let k = 1.0 / (d.y.max(0.0) + 0.12); let (qx, qz) = (d.x * k * 1.6 + self.time * 0.012, d.z * k * 1.6); let n = fbm(qx, qz); let th = mix(0.52, 0.2, self.cover); let m = smooth(th, th + 0.28, n) * smooth(0.02, 0.22, d.y);
        let lit = sat(0.55 + 1.6 * (n - fbm(qx + self.sun.x * 0.16, qz + self.sun.z * 0.16))); let mu = d.dot(self.sun).max(0.0); let cl = (self.hor.mix(self.zen, 0.35) * 0.75).mix(self.hor * 0.75 + self.glow * (0.25 + 0.5 * self.glow_i * mu * mu * mu), lit);
        let c = c.mix(cl, m * mix(0.6, 0.85, self.cover)); c
    }
}

pub const N: usize = 256;
macro_rules! batch { ($($f:ident)*) => { #[repr(align(64))] pub struct Batch { pub n: usize, pub dw: [f32; 3],  $(pub $f: [f32; N],)* pub at: [u32; N], pub w: [f32; N] } impl Batch { pub fn new() -> Box<Batch> { Box::new(Batch { n: 0, dw: [0.0; 3],  $($f: [0.0; N],)* at: [0; N], w: [0.0; N] }) } } } }
batch!(px py pz nx ny nz ar ag ab er eg eb sh rough metal spec wet back lit fog or og ob);
impl Batch {
    /// light the batch: result in or/og/ob
    pub fn light(&mut self, e: &Env, pts: &[&Point]) {
        let n = self.n.next_multiple_of(16).min(N); let b = self; let (mut dr, mut dg, mut db) = ([0f32; N], [0f32; N], [0f32; N]); let (mut sr, mut sg, mut sb) = ([0f32; N], [0f32; N], [0f32; N]);
        for i in 0..n { let k = 1.0 / (b.nx[i] * b.nx[i] + b.ny[i] * b.ny[i] + b.nz[i] * b.nz[i] + 1e-12).sqrt(); b.nx[i] *= k; b.ny[i] *= k; b.nz[i] *= k; }
        for i in 0..n {
            let nl = (b.nx[i] * e.sun.x + b.ny[i] * e.sun.y + b.nz[i] * e.sun.z).max(0.0) * b.sh[i]; let k = b.ny[i] * 0.5 + 0.5;
            dr[i] = nl * e.sun_c.x + mix(e.gnd_c.x, e.sky_c.x, k); dg[i] = nl * e.sun_c.y + mix(e.gnd_c.y, e.sky_c.y, k); db[i] = nl * e.sun_c.z + mix(e.gnd_c.z, e.sky_c.z, k);
        }
        for p in pts { let (cut, dec) = (1.0 / p.dist.max(1e-3), -0.5 * p.decay); let lim = if p.dist > 0.0 { 1.0 } else { 0.0 };
            for i in 0..n { let (x, y, z) = (p.p.x - b.px[i], p.p.y - b.py[i], p.p.z - b.pz[i]); let d2 = x * x + y * y + z * z; let nl = (b.nx[i] * x + b.ny[i] * y + b.nz[i] * z).max(0.0); let q = d2 * cut * cut; let f = sat(1.0 - q * q); let a = pow(d2, dec).min(100.0) * mix(1.0, f * f, lim) * nl / (d2 + 1e-6).sqrt(); dr[i] += a * p.c.x; dg[i] += a * p.c.y; db[i] += a * p.c.z; } }
        for i in 0..n { // sun highlight: GGX, Smith, Schlick
            let (vx, vy, vz) = (e.eye.x - b.px[i], e.eye.y - b.py[i], e.eye.z - b.pz[i]); let il = 1.0 / (vx * vx + vy * vy + vz * vz + 1e-9).sqrt(); let (vx, vy, vz) = (vx * il, vy * il, vz * il); let (hx, hy, hz) = (vx + e.sun.x, vy + e.sun.y, vz + e.sun.z); let ih = 1.0 / (hx * hx + hy * hy + hz * hz + 1e-9).sqrt();
            let nl = (b.nx[i] * e.sun.x + b.ny[i] * e.sun.y + b.nz[i] * e.sun.z).max(0.0); let ne = (b.nx[i] * vx + b.ny[i] * vy + b.nz[i] * vz).max(0.0); let nh = ((b.nx[i] * hx + b.ny[i] * hy + b.nz[i] * hz) * ih).max(0.0); let he = ((vx * hx + vy * hy + vz * hz) * ih).max(0.0);
            let r = b.rough[i]; let r4 = r * r * r * r; let d = mix(1.0, r4, nh * nh); let g = r4 / (PI * d * d); let k = (r + 1.0) * (r + 1.0) / 8.0; let s = nl / mix(nl, 1.0, k) * (ne / mix(ne, 1.0, k)); let t = 1.0 - he; let t2 = t * t; let fr = t2 * t2 * t;
            let a = b.spec[i] * b.sh[i] * g * s * nl / (4.0 * ne * nl).max(0.001); let f = |c: f32| mix(fr, 1.0, mix(0.04, c, b.metal[i])); sr[i] = (a * e.sun_c.x * f(b.ar[i])).min(4.0); sg[i] = (a * e.sun_c.y * f(b.ag[i])).min(4.0); sb[i] = (a * e.sun_c.z * f(b.ab[i])).min(4.0);
            let m = (-(vx * e.sun.x + vy * e.sun.y + vz * e.sun.z)).max(0.0); let bk = b.back[i] * m * m * m * m * e.glow_i * 0.55; // leaves lit from behind
            sr[i] += b.ar[i] * e.glow.x * bk; sg[i] += b.ag[i] * e.glow.y * bk; sb[i] += b.ab[i] * e.glow.z * bk;
        }
        for i in 0..n { let l = b.lit[i]; let k = l / PI; b.or[i] = b.ar[i] * (dr[i] * k + 1.0 - l) + b.er[i] + sr[i]; b.og[i] = b.ag[i] * (dg[i] * k + 1.0 - l) + b.eg[i] + sg[i]; b.ob[i] = b.ab[i] * (db[i] * k + 1.0 - l) + b.eb[i] + sb[i]; }
        if e.wet > 0.001 && b.wet[..b.n].iter().any(|&w| w > 0.0) { for i in 0..n { // rain-wet ground with puddles
            let (vx, vy, vz) = (e.eye.x - b.px[i], e.eye.y - b.py[i], e.eye.z - b.pz[i]); let v = v3(vx, vy, vz).norm(); let (qx, qz) = ((b.px[i] * 16.0).floor() / 16.0, (b.pz[i] * 16.0).floor() / 16.0); let pud = smooth(0.42, 0.62, 0.53 * noise(qx * 0.45, qz * 0.45) + 0.27 * noise(qx * 0.91 + 17.1, qz * 0.91 + 17.1) + 0.14 * noise(qx * 1.85 + 5.3, qz * 1.85 + 5.3)); let t = 1.0 - v.y.max(0.0); let t2 = t * t; let fr = 0.04 + 0.96 * t2 * t2 * t;
            let r = v3(sin(b.px[i] * 9.0 + e.time * 5.0) * 0.02, 1.0, cos(b.pz[i] * 8.0 - e.time * 4.0) * 0.02).norm(); let r = r * (2.0 * r.dot(v)) - v; let s = e.hor.mix(e.zen, smooth(0.0, 0.9, r.y)) + e.glow * (e.glow_i * 0.14); let k = b.wet[i] * e.wet; let m = k * mix(0.12, 0.85, pud) * sat(fr * 2.2 + 0.05); let d = mix(1.0, 0.62, k);
            b.or[i] = mix(b.or[i] * d, s.x, m); b.og[i] = mix(b.og[i] * d, s.y, m); b.ob[i] = mix(b.ob[i] * d, s.z, m); } }
        for i in 0..n { let d = (b.px[i] - e.eye.x) * e.fwd.x + (b.py[i] - e.eye.y) * e.fwd.y + (b.pz[i] - e.eye.z) * e.fwd.z; let k = b.fog[i] * smooth(e.fog[0], e.fog[1], d); b.or[i] = mix(b.or[i], e.fog_c.x, k); b.og[i] = mix(b.og[i], e.fog_c.y, k); b.ob[i] = mix(b.ob[i], e.fog_c.z, k); }
    }
    /// fill slot n from a triangle at pixel position (x, y); returns the alpha
    #[inline(always)] pub fn gather(&mut self, vw: &View, c: &Cold, m: &Mat, e: &Env, sh: &Shadow, iw: f32, pos: V3, x: f32, y: f32, simple: bool) -> f32 {
        let i = self.n; let w = 1.0 / iw; let at = |p: &[f32; 3]| (p[0] * x + p[1] * y + p[2]) * w; let (u, v) = (at(&c.u), at(&c.v)); let mut n = c.n; let _ = vw;
        let mut col = if c.flat { v3(c.c[0][0], c.c[0][1], c.c[0][2]) } else { v3(at(&c.c[0]), at(&c.c[1]), at(&c.c[2])) } * m.color; let mut a = m.opacity; let mut em = m.emis; let gn = n;
        if m.map.is_some() || m.emap.is_some() {
            // uv steps to the next pixel, exact from the planes. d is close enough to 1/w for the derivative
            let dw = self.dw; let dx = ((c.u[0] - u * dw[0]) * w, (c.v[0] - v * dw[0]) * w); let dy = ((c.u[1] - u * dw[1]) * w, (c.v[1] - v * dw[1]) * w);
            if let Some(t) = &m.map { let (s, q) = t.st(u, v); let k = t.sample(s, q, dx, dy); let ia = if k[3] > 1e-3 { 1.0 / k[3] } else { 0.0 }; col = col * v3(k[0] * ia, k[1] * ia, k[2] * ia); a *= k[3]; if a < 0.002 { return 0.0; }
                if m.relief && !simple && w < 34.0 { let far = (1.0 - smooth(14.0, 34.0, w)) * e.relief; // surface relief from the texture's brightness, one bevel per texel (after Ray Ferric)
                    let (tw, th) = (t.t.at[0].0 as f32, t.t.at[0].1 as f32); let g = t.t.relief[((q * th).max(0.0).min(th - 1.0) as usize) * tw as usize + (s * tw).max(0.0).min(tw - 1.0) as usize]; let (gs, gt) = (g[0] * far, g[1] * far);
                    n = n - (c.t[0] * (t.m[0] * gs + t.m[3] * gt) + c.t[1] * (t.m[1] * gs + t.m[4] * gt)); } }
            if let Some(t) = &m.emap { let (s, q) = t.st(u, v); let k = t.sample(s, q, dx, dy); let l = k[0] * 0.3 + k[1] * 0.6 + k[2] * 0.1; em = em * v3(k[0], k[1], k[2]) * if m.blocklight { smooth(0.22, 0.75, l) } else { 1.0 }; }
        }
        let nl = gn.dot(e.sun); self.sh[i] = if m.lit && nl > 0.0 { if simple { sh.hard(pos + gn * 0.05) } else { sh.soft(pos, gn, nl) } } else { 0.0 };
        self.px[i] = pos.x; self.py[i] = pos.y; self.pz[i] = pos.z; self.nx[i] = n.x; self.ny[i] = n.y; self.nz[i] = n.z; self.ar[i] = col.x; self.ag[i] = col.y; self.ab[i] = col.z; self.er[i] = em.x; self.eg[i] = em.y; self.eb[i] = em.z;
        self.rough[i] = mix(m.rough, m.rough * 0.55, e.wet); self.metal[i] = m.metal; let b = |v: bool| if v { 1.0 } else { 0.0 }; self.spec[i] = b(m.spec && !simple); self.wet[i] = b(m.block && m.mode == 0 && gn.y > 0.5); self.back[i] = b(m.mode > 0); self.lit[i] = b(m.lit); self.fog[i] = b(m.fog); a
    }
}
