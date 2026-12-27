//! Vectors and fast approximations written so that LLVM can vectorise loops over them.
use std::ops::*;
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct V3 { pub x: f32, pub y: f32, pub z: f32 }
#[inline(always)]
pub const fn v3(x: f32, y: f32, z: f32) -> V3 { V3 { x, y, z } }
macro_rules! op { ($t:ident $f:ident $o:tt) => { impl $t for V3 { type Output = V3; #[inline(always)] fn $f(self, b: V3) -> V3 { v3(self.x $o b.x, self.y $o b.y, self.z $o b.z) } } impl $t<f32> for V3 { type Output = V3; #[inline(always)] fn $f(self, b: f32) -> V3 { v3(self.x $o b, self.y $o b, self.z $o b) } } } }
op!(Add add +); op!(Sub sub -); op!(Mul mul *); op!(Div div /);
impl Neg for V3 { type Output = V3; #[inline(always)] fn neg(self) -> V3 { v3(-self.x, -self.y, -self.z) } }
impl From<[f32; 3]> for V3 { #[inline(always)] fn from(a: [f32; 3]) -> V3 { v3(a[0], a[1], a[2]) } }
impl V3 {
    #[inline(always)] pub fn dot(self, b: V3) -> f32 { self.x * b.x + self.y * b.y + self.z * b.z }
    #[inline(always)] pub fn cross(self, b: V3) -> V3 { v3(self.y * b.z - self.z * b.y, self.z * b.x - self.x * b.z, self.x * b.y - self.y * b.x) }
    #[inline(always)] pub fn len(self) -> f32 { self.dot(self).sqrt() }
    #[inline(always)] pub fn norm(self) -> V3 { self * (1.0 / self.dot(self).max(1e-20).sqrt()) }
    #[inline(always)] pub fn min(self, b: V3) -> V3 { v3(self.x.min(b.x), self.y.min(b.y), self.z.min(b.z)) }
    #[inline(always)] pub fn max(self, b: V3) -> V3 { v3(self.x.max(b.x), self.y.max(b.y), self.z.max(b.z)) }
    #[inline(always)] pub fn mix(self, b: V3, k: f32) -> V3 { self + (b - self) * k }
    #[inline(always)] pub fn lum(self) -> f32 { self.x * 0.2126 + self.y * 0.7152 + self.z * 0.0722 }
}
/// column-major 4x4, as three.js stores it
pub type M4 = [f32; 16];
#[inline(always)] pub fn xf(m: &M4, p: V3) -> V3 { v3(m[0] * p.x + m[4] * p.y + m[8] * p.z + m[12], m[1] * p.x + m[5] * p.y + m[9] * p.z + m[13], m[2] * p.x + m[6] * p.y + m[10] * p.z + m[14]) }
pub fn mul(a: &M4, b: &M4) -> M4 { let mut r = [0.0; 16]; for c in 0..4 { for i in 0..4 { r[c * 4 + i] = (0..4).map(|k| a[k * 4 + i] * b[c * 4 + k]).sum(); } } r }
pub fn det3(m: &M4) -> f32 { v3(m[0], m[1], m[2]).dot(v3(m[4], m[5], m[6]).cross(v3(m[8], m[9], m[10]))) }
/// normal transform (cofactors of the upper 3x3), not normalised
#[inline(always)] pub fn xn(m: &M4, n: V3) -> V3 { let (a, b, c) = (v3(m[0], m[1], m[2]), v3(m[4], m[5], m[6]), v3(m[8], m[9], m[10])); b.cross(c) * n.x + c.cross(a) * n.y + a.cross(b) * n.z }

#[inline(always)] pub fn sat(x: f32) -> f32 { x.max(0.0).min(1.0) }
#[inline(always)] pub fn mix(a: f32, b: f32, k: f32) -> f32 { a + (b - a) * k }
#[inline(always)] pub fn smooth(a: f32, b: f32, x: f32) -> f32 { let t = sat((x - a) / (b - a)); t * t * (3.0 - 2.0 * t) }
#[inline(always)] pub fn fract(x: f32) -> f32 { x - x.floor() }
#[inline(always)] pub fn exp2(x: f32) -> f32 {
    let x = x.max(-126.0).min(126.0); let i = x.floor(); let f = x - i;
    let p = 1.0 + f * (0.693_147_2 + f * (0.240_226_5 + f * (0.055_504_1 + f * (0.009_618_1 + f * 0.001_333_4))));
    // SAFETY: i is within [-126, 126]
    let e = unsafe { i.to_int_unchecked::<i32>() }; f32::from_bits(((e + 127) as u32) << 23) * p
}
#[inline(always)] pub fn exp(x: f32) -> f32 { exp2(x * std::f32::consts::LOG2_E) }
#[inline(always)] pub fn log2(x: f32) -> f32 {
    let b = x.max(1e-30).to_bits(); let e = ((b >> 23) as i32 - 127) as f32; let m = f32::from_bits((b & 0x7f_ffff) | 0x3f80_0000) - 1.0;
    e + m * (1.442_550_4 + m * (-0.718_181_3 + m * (0.457_507_8 + m * (-0.277_356_9 + m * (0.121_998_3 - m * 0.026_518_5)))))
}
#[inline(always)] pub fn pow(x: f32, p: f32) -> f32 { exp2(log2(x) * p) }
#[inline(always)] pub fn sin(x: f32) -> f32 { let t = x * std::f32::consts::FRAC_1_PI * 0.5; let t = t - (t + 0.5).floor(); let y = t * (8.0 - 16.0 * t.abs()); y * (0.775 + 0.225 * y.abs()) }
#[inline(always)] pub fn cos(x: f32) -> f32 { sin(x + std::f32::consts::FRAC_PI_2) }
#[inline(always)] pub fn atan(x: f32) -> f32 { let a = x.abs(); let inv = a > 1.0; let z = if inv { 1.0 / a } else { a }; let r = z * (0.785_398_2 + (1.0 - z) * (0.2447 + 0.0663 * z)); (if inv { std::f32::consts::FRAC_PI_2 - r } else { r }).copysign(x) }
#[inline(always)] pub fn hash21(x: f32, y: f32) -> f32 { let (px, py) = (fract(x * 0.1031), fract(y * 0.1137)); let d = px * (py + 33.33) + py * (px + 33.33); let (px, py) = (px + d, py + d); fract((px + py) * px) }
#[inline(always)] pub fn noise(x: f32, y: f32) -> f32 {
    let (ix, iy) = (x.floor(), y.floor()); let (fx, fy) = (x - ix, y - iy); let (ux, uy) = (fx * fx * (3.0 - 2.0 * fx), fy * fy * (3.0 - 2.0 * fy));
    mix(mix(hash21(ix, iy), hash21(ix + 1.0, iy), ux), mix(hash21(ix, iy + 1.0), hash21(ix + 1.0, iy + 1.0), ux), uy)
}
#[inline(always)] pub fn fbm(mut x: f32, mut y: f32) -> f32 { let (mut a, mut s) = (0.5, 0.0); for _ in 0..4 { s += a * noise(x, y); x = x * 2.03 + 17.1; y = y * 2.03 + 17.1; a *= 0.5; } s }
/// interleaved gradient noise, the per-pixel jitter
#[inline(always)] pub fn ign(x: f32, y: f32) -> f32 { fract(52.982_918 * fract(x * 0.067_110_56 + y * 0.005_837_15)) }
#[inline(always)] pub fn srgb_to_lin(c: f32) -> f32 { if c <= 0.04045 { c / 12.92 } else { ((c + 0.055) / 1.055).powf(2.4) } }
#[inline(always)] pub fn lin_to_srgb(c: f32) -> f32 { let hi = 1.055 * pow(c, 1.0 / 2.4) - 0.055; if c <= 0.003_130_8 { c * 12.92 } else { hi } }

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn approximations_are_close() {
        for i in -400..400 { let x = i as f32 * 0.031;
            assert!((sin(x) - x.sin()).abs() < 2e-3, "sin {x}"); assert!((exp2(x) / 2f32.powf(x) - 1.0).abs() < 1e-4, "exp2 {x}"); assert!((atan(x) - x.atan()).abs() < 3e-3, "atan {x}");
            let p = (i + 401) as f32 * 0.02; assert!((log2(p) - p.log2()).abs() < 1e-3, "log2 {p}"); assert!((lin_to_srgb(p / 17.0) - (1.055 * (p / 17.0).powf(1.0 / 2.4) - 0.055).max(if p / 17.0 <= 0.003_130_8 { p / 17.0 * 12.92 } else { 0.0 })).abs() < 1e-3); }
    }
}
