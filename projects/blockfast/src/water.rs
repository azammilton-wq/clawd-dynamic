//! The sea: a displaced surface with refraction, mirror image, foam and an optional breaking wave.
use crate::{math::*, scene::*, shade::*};
pub struct Water { pub y: f32, pub chop: f32, pub wave: Option<(f32, f32)>, pub t: f32 }
impl Water {
    #[inline(always)] fn crest(&self, wz: f32, x: f32) -> f32 { wz + 0.9 * sin(x * 0.55) + 0.5 * sin(x * 1.3 + 1.0) }
    #[inline(always)] pub fn swell(&self, x: f32, z: f32) -> f32 { match self.wave { Some((wz, a)) => self.swell_at::<true>(wz, a, x, z), None => self.swell_at::<false>(0.0, 0.0, x, z) } }
    /// height of the surface. WAVE is a compile-time switch so the loops over it vectorise
    #[inline(always)] fn swell_at<const WAVE: bool>(&self, wz: f32, amp: f32, x: f32, z: f32) -> f32 {
        let t = self.t; let h = (0.055 * sin(x * 0.7 + t * 1.3) + 0.05 * sin(z * 0.9 - t * 1.1 + x * 0.3) + 0.035 * sin((x + z) * 1.7 + t * 2.1)) * self.chop;
        if !WAVE { return h; } let d = z - self.crest(wz, x); let k = if d > 0.0 { 1.0 / 1.8 } else { 1.0 / 11.0 }; h + amp * exp(-(d * d) * k) * (0.85 + 0.15 * sin(x * 0.9 + 2.0))
    }
    #[inline(always)] fn ripple(&self, x: f32, z: f32, rain: f32) -> f32 { let t = self.t; 0.5 * noise(x * 1.3 + t * 0.5, z * 1.3 + t * 0.2) + 0.3 * noise(x * 2.9 - t * 0.6, z * 2.9 + t * 0.4) + 0.2 * noise(x * 6.1 - t * 0.9, z * 6.1 + t * 0.8) * (1.0 + rain) }
    /// surface triangles, dense near the camera
    pub fn mesh(&self, eye: V3, fwd: V3) -> Mesh {
        const G: usize = 160; let f = v3(fwd.x, 0.0, fwd.z).norm(); let c = v3(eye.x + f.x * 12.0, 0.0, eye.z + f.z * 12.0); let w = |i: usize| { let s = i as f32 / G as f32 * 2.0 - 1.0; 20.0 * s + 200.0 * s.powi(7) };
        let v: Vec<V3> = (0..=G).flat_map(|j| (0..=G).map(move |i| (i, j))).map(|(i, j)| { let (x, z) = (c.x + w(i), c.z + w(j)); v3(x, self.y + self.swell(x, z), z) }).collect(); let mut prims = Vec::with_capacity(G * G * 2); let mut clusters = vec![];
        let up = v3(0.0, 1.0, 0.0); let hmax = 0.4 * self.chop + self.wave.map_or(0.0, |w| w.1.max(0.0));
        for j in 0..G { for bi in 0..G / 16 { let s = prims.len() as u32; let (a, b) = (j * (G + 1) + bi * 16, (j + 1) * (G + 1) + bi * 16 + 16); let (lo, hi) = (v3(v[a].x, self.y - hmax, v[a].z), v3(v[b].x, self.y + hmax, v[b].z));
            for i in bi * 16..bi * 16 + 16 { let a = j * (G + 1) + i; let q = [v[a], v[a + 1], v[a + G + 1], v[a + G + 2]]; for t in [[0, 2, 1], [1, 2, 3]] { prims.push(Prim { p: t.map(|k| q[k]), n: up, uv: [[0.0; 2]; 3], c: [up; 3], sway: [0.0; 3], t: [up; 2] }); } }
            clusters.push(Cluster { a: s, b: prims.len() as u32, lo, hi, n: None }); } }
        Mesh { prims, clusters }
    }
}
/// linear images the surface looks through and into
pub struct Behind<'a> { pub w: usize, pub h: usize, pub col: &'a [[f32; 4]], pub mw: usize, pub mh: usize, pub mirror: &'a [[f32; 4]] }
macro_rules! soa { ($($f:ident)*) => { #[repr(align(64))] pub struct Sea { pub n: usize, $(pub $f: [f32; N],)* pub at: [u32; N], pub w: [f32; N] } impl Sea { pub fn new() -> Box<Sea> { Box::new(Sea { n: 0, $($f: [0.0; N],)* at: [0; N], w: [0.0; N] }) } } } }
soa!(px py pz me fx fy h0 nx ny nz vx vy vz dist th rr rg rb mr mg mb ms or og ob);
impl Sea {
    /// slots px, py, pz (surface point), me (view depth), fx, fy (pixel) are filled in; result in or/og/ob
    pub fn shade(&mut self, w: &Water, e: &Env, b: &Behind) { if w.wave.is_some() { self.run::<true>(w, e, b) } else { self.run::<false>(w, e, b) } }
    fn run<const WAVE: bool>(&mut self, w: &Water, e: &Env, b: &Behind) { let (wz, wa) = w.wave.unwrap_or((0.0, 0.0));
        let n = self.n.next_multiple_of(16).min(N); let s = self; let ep = 0.06;
        for i in 0..n {
            let (x, z) = (s.px[i], s.pz[i]); let v = v3(e.eye.x - x, e.eye.y - s.py[i], e.eye.z - z); let d = v.len(); s.dist[i] = d; let v = v * (1.0 / d); s.vx[i] = v.x; s.vy[i] = v.y; s.vz[i] = v.z;
            let h = w.swell_at::<WAVE>(wz, wa, x, z); s.h0[i] = h; let (gx, gz) = ((w.swell_at::<WAVE>(wz, wa, x + ep, z) - h) / ep, (w.swell_at::<WAVE>(wz, wa, x, z + ep) - h) / ep); s.nx[i] = gx; s.nz[i] = gz;
        }
        for i in 0..n {
            let (qx, qz) = (((s.px[i] * 16.0).floor() + 0.5) / 16.0, ((s.pz[i] * 16.0).floor() + 0.5) / 16.0); let k = 0.13 * (1.0 + e.storm) / (1.0 + s.dist[i] * 0.035); let r = w.ripple(qx, qz, e.storm); let (rx, rz) = ((w.ripple(qx + ep, qz, e.storm) - r) / ep, (w.ripple(qx, qz + ep, e.storm) - r) / ep);
            let nn = v3(-s.nx[i] - rx * k, 1.0, -s.nz[i] - rz * k).norm(); s.nx[i] = nn.x; s.ny[i] = nn.y; s.nz[i] = nn.z;
        }
        for i in 0..s.n { // look through the surface and into the mirror
            let get = |x: f32, y: f32| b.col[(y as usize).min(b.h - 1) * b.w + (x as usize).min(b.w - 1)]; let (x, y, me) = (s.fx[i], s.fy[i], s.me[i]); let mut q = get(x, y); let t0 = (q[3] - me).max(0.0); let k = 0.05 * t0.min(1.0) / (1.0 + me * 0.06);
            let p = get((x + s.nx[i] * k * b.w as f32).max(0.0), (y - s.nz[i] * k * b.h as f32).max(0.0)); if p[3] >= me { q = p; } s.th[i] = (q[3] - me).max(0.0).min(1e4); s.rr[i] = q[0]; s.rg[i] = q[1]; s.rb[i] = q[2];
            let (u, v) = (((x / b.w as f32 + s.nx[i] * 0.055) * b.mw as f32 - 0.5).clamp(0.0, b.mw as f32 - 1.001), ((y / b.h as f32 - s.nz[i] * 0.055) * b.mh as f32 - 0.5).clamp(0.0, b.mh as f32 - 1.001)); let (iu, iv) = (u as usize, v as usize); let (fu, fv) = (u - iu as f32, v - iv as f32); let o = iv * b.mw + iu; let (a, bb, c, d) = (b.mirror[o], b.mirror[o + 1], b.mirror[o + b.mw], b.mirror[o + b.mw + 1]);
            let m: [f32; 3] = std::array::from_fn(|k| mix(mix(a[k], bb[k], fu), mix(c[k], d[k], fu), fv)); s.mr[i] = m[0]; s.mg[i] = m[1]; s.mb[i] = m[2]; s.ms[i] = if a[3] > 1e8 { 1.0 } else { 0.0 };
        }
        let wave = w.wave.unwrap_or((0.0, 0.0)); let won = if WAVE { 1.0 } else { 0.0 }; let t = w.t;
        let mut surf = [0f32; N];
        if WAVE { for i in 0..n { let (qx, qz) = (((s.px[i] * 16.0).floor() + 0.5) / 16.0, ((s.pz[i] * 16.0).floor() + 0.5) / 16.0); let h0 = s.h0[i]; let mut foam = 0f32;
            let d = s.pz[i] - w.crest(wz, s.px[i]); let rel = sat(h0 / wave.1.max(0.1)); let lace = fbm(qx * 2.6, qz * 1.5 + h0 * 1.7 - t * 1.6); let back = if d <= 0.0 { 1.0 } else { 0.0 };
            foam = foam.max(won * smooth(0.62, 0.95, rel + (lace - 0.5) * 0.9) * smooth(0.35, 0.9, wave.1)); foam = foam.max(won * smooth(0.5, 0.7, lace + 0.35 * exp(-(d + 5.0).abs() * 0.28) * back - 0.05) * 0.8);
            foam = foam.max(won * smooth(0.42, 0.55, lace) * (1.0 - back) * (1.0 - smooth(0.6, 3.2, d)) * smooth(0.05, 0.3, h0));
            surf[i] = foam; } }
        for i in 0..n {
            let (qx, qz) = (((s.px[i] * 16.0).floor() + 0.5) / 16.0, ((s.pz[i] * 16.0).floor() + 0.5) / 16.0); let (h0, dist) = (s.h0[i], s.dist[i]); let v = v3(s.vx[i], s.vy[i], s.vz[i]); let nn = v3(s.nx[i], s.ny[i], s.nz[i]);
            let len = s.th[i] * dist / s.me[i].max(0.01); let vert = len * v.y.max(0.0); let tr = v3(exp(-len * 0.34), exp(-len * 0.105), exp(-len * 0.075));
            let c1 = 1.0 - (2.0 * noise(qx * 1.6 + t * 0.35, qz * 1.6 + t * 0.35) - 1.0).abs(); let c2 = c1 * c1; let ca = c2 * c2 * c1 * exp(-vert * 0.5); // caustics
            let scat = e.deep * (0.35 + 0.65 * e.sun.y.max(0.0)) + e.hor * e.deep * 1.1; let mut c = v3(s.rr[i], s.rg[i], s.rb[i]) * (1.0 + ca * 0.7 * smooth(0.02, 0.5, vert)) * tr + scat * (v3(1.0, 1.0, 1.0) - tr);
            c = c + v3(0.05, 0.28, 0.27) * (won * smooth(0.6, 3.0, h0) * (0.4 + 0.6 * v.z.max(0.0)));
            let fr = 0.03 + 0.97 * pow(1.0 - sat(nn.dot(v)), 4.6); let r = nn * (2.0 * nn.dot(v)) - v; let r = v3(r.x, r.y.abs(), r.z); let re = v3(s.mr[i], s.mg[i], s.mb[i]).mix(e.sky_base(r), smooth(0.8, 1.6, h0)); c = c.mix(re, fr.min(0.92));
            let hh = (v + e.sun).norm(); let nh = nn.dot(hh).max(0.0); let g = (pow(nh, 700.0) * 0.8).min(0.16) + pow(nh, 110.0) * 0.07; c = c + e.sun_c * (g * s.ms[i] * (1.0 - e.cover * 0.85));
            // foam: shoreline lace and the breaking front of the wave
            let shore = (1.0 - smooth(0.0, 0.16, vert)) * (if s.th[i] > 0.001 { 1.0 } else { 0.0 }) * smooth(0.25, 0.7, noise(qx * 0.9 + t * 0.15, qz * 0.9 + t * 0.15)); let fnn = 0.7 * noise(qx * 1.1 + t * 0.25, qz * 1.1 - t * 0.12) + 0.3 * noise(qx * 3.3 - t * 0.2, qz * 3.3 - t * 0.2);
            let mut foam = smooth(0.52, 0.66, fnn + shore * 0.42 - 0.08) * smooth(0.0, 0.25, shore);
            foam = foam.max(surf[i]); foam *= mix(smooth(0.5, 0.68, noise(qx * 3.7 + t * 0.3, qz * 3.7 + t * 0.3) * 0.6 + 0.4 * noise(qx * 8.0, qz * 8.0)), 1.0, smooth(0.05, 0.5, vert));
            let fc = (e.hor * 0.75 + e.sun_c * 0.14 + v3(0.12, 0.12, 0.12)) * (0.8 + 0.2 * noise(qx * 5.0, qz * 5.0)); c = c.mix(fc, sat(foam) * 0.92); c = c.mix(e.hor, smooth(e.fog[0], e.fog[1], dist)); s.or[i] = c.x; s.og[i] = c.y; s.ob[i] = c.z;
        }
    }
}
