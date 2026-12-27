//! After the picture is drawn: contact shade, light in the air, glow, film tone, and the conversion for the encoder.
use crate::{math::*, scene::*, shade::*, Cx};
use rayon::prelude::*;
/// contact shade (AO) at half size, from depth and normals, then smoothed along surfaces. Returns (shade, half-size depth)
pub fn ao(cx: &Cx, w: usize, h: usize, col: &[[f32; 4]], nrm: &[[i8; 4]]) -> (Vec<[f32; 1]>, Vec<f32>) {
    let (hw, hh) = (w / 2, h / 2); let mut dep = vec![0f32; hw * hh]; dep.par_chunks_mut(hw).enumerate().for_each(|(y, r)| for (x, o) in r.iter_mut().enumerate() { *o = col[y * 2 * w + x * 2][3]; }); const R: f32 = 1.1; let px = 0.5 / cx.dx.len();
    // six sample directions for each of 16 jitter steps
    let tab: Vec<[(f32, f32); 6]> = (0..16).map(|j| std::array::from_fn(|i| { let j = (j as f32 + 0.5) / 16.0; let (r, a) = ((i as f32 + j) / 6.0, i as f32 * 2.4 + j * 6.283_185); (a.cos() * r.max(0.05), a.sin() * r.max(0.05)) })).collect();
    let mut raw = vec![1f32; hw * hh];
    raw.par_chunks_mut(hw).enumerate().for_each(|(y, row)| for (x, o) in row.iter_mut().enumerate() {
        let d = dep[y * hw + x]; if d > 90.0 { continue; } let rad = (R * px / d).min(80.0); if rad < 1.0 { continue; } let k = nrm[y * 2 * w + x * 2]; let n = v3(k[0] as f32, k[1] as f32, k[2] as f32) * (1.0 / 127.0); let r0 = cx.ray(x as f32 * 2.0 + 0.5, y as f32 * 2.0 + 0.5); let p = r0 * d;
        // dot(n, q - p) with q = ray * depth: the ray is linear in x and y, so its dot products are too
        let (nx, ny, n0, np) = (n.dot(cx.dx) * 2.0, n.dot(cx.dy) * 2.0, n.dot(r0), n.dot(p)); let t = &tab[(ign(x as f32, y as f32) * 16.0) as usize & 15]; let mut s = 0.0;
        for &(u, v) in t { let (dx, dy) = ((u * rad).round(), (v * rad).round()); let (qx, qy) = (x as i32 + dx as i32, y as i32 + dy as i32); if qx < 0 || qy < 0 || qx >= hw as i32 || qy >= hh as i32 { continue; } let e = dep[qy as usize * hw + qx as usize]; if (e - d).abs() > R * 1.6 { continue; }
            let up = (n0 + nx * dx + ny * dy) * e - np; if up <= 0.0 { continue; } let q = r0 * (e - d) + (cx.dx * (dx * 2.0) + cx.dy * (dy * 2.0)) * e; let il = 1.0 / (q.dot(q) + 1e-9).sqrt(); s += (up * il - 0.12).max(0.0) * (1.0 - 1.0 / (il * R * 1.6)).max(0.0); }
        *o = (1.0 - s * 0.433).max(0.0);
    });
    let mut out = vec![[1f32]; hw * hh];
    out.par_chunks_mut(hw).enumerate().for_each(|(y, row)| { let mut a = vec![0f32; hw]; let mut b = vec![1e-6f32; hw]; let dr = &dep[y * hw..y * hw + hw];
        for dy in 0..4 { let q = (y + dy).saturating_sub(2).min(hh - 1) * hw; for dx in 0..4usize { let off = dx as isize - 2; let (x0, x1) = ((-off).max(0) as usize, (hw as isize - off).min(hw as isize) as usize); let o = (q as isize + x0 as isize + off) as usize; let n = x1 - x0; let (rs, ds) = (&raw[o..o + n], &dep[o..o + n]); let (a, b, dr) = (&mut a[x0..x1], &mut b[x0..x1], &dr[x0..x1]);
            for i in 0..n { let k = if (ds[i] - dr[i]).abs() < 0.06 * dr[i] { 1.0 } else { 0.02 }; a[i] += rs[i] * k; b[i] += k; } } } for x in 0..hw { row[x][0] = a[x] / b[x]; } });
    (out, dep)
}
/// take a small image up to full size without bleeding over depth edges
#[inline(always)] fn up<const K: usize>(small: &[[f32; K]], dep: &[f32], sw: usize, sh: usize, x: f32, y: f32, d: f32) -> [f32; K] {
    let (x, y) = (x.max(0.0), y.max(0.0)); let (ix, iy) = ((x as usize).min(sw - 1), (y as usize).min(sh - 1)); let (fx, fy) = (x - ix as f32, y - iy as f32); let (jx, jy) = ((ix + 1).min(sw - 1), (iy + 1).min(sh - 1)); let mut o = [0f32; K]; let mut t = 1e-9;
    for (qx, qy, w) in [(ix, iy, (1.0 - fx) * (1.0 - fy)), (jx, iy, fx * (1.0 - fy)), (ix, jy, (1.0 - fx) * fy), (jx, jy, fx * fy)] { let i = qy * sw + qx; let k = (w + 1e-3) / (0.02 + (dep[i] - d).abs() / d); t += k; for c in 0..K { o[c] += small[i][c] * k; } } o.map(|v| v / t)
}
/// blend a small image into rows of the full one. Blocks at one depth take a plain bilinear path, only edges need the careful one
#[inline(always)] fn spread<const K: usize>(w: usize, st: usize, off: f32, small: &[[f32; K]], dep: &[f32], sw: usize, sh: usize, col: &mut [[f32; 4]], f: impl Fn(&mut [f32; 4], [f32; K]) + Sync, then: impl Fn(usize, &[[f32; 4]]) + Sync) {
    col.par_chunks_mut(w * st).enumerate().for_each(|(by, rows)| { let is = 1.0 / st as f32; for bx in 0..w.div_ceil(st) { let (x0, x1) = (bx * st, (bx * st + st).min(w)); let (jx, jy) = ((bx + 1).min(sw - 1), (by + 1).min(sh - 1)); let (px, py) = (bx.saturating_sub(1), by.saturating_sub(1)); let c = [dep[by * sw + bx], dep[by * sw + jx], dep[jy * sw + bx], dep[jy * sw + jx], dep[py * sw + px], dep[py * sw + bx], dep[by * sw + px]]; let (lo, hi) = c.iter().fold((f32::MAX, 0f32), |a, &d| (a.0.min(d), a.1.max(d)));
        let plain = hi < lo * 1.08 && rows.chunks(w).all(|r| r[x0..x1].iter().all(|p| p[3] < hi * 1.05 && p[3] * 1.05 > lo) || lo > 9e4);
        if plain { let g = |x: usize, y: usize| small[y * sw + x]; let (a, b, c, d) = (g(bx, by), g(jx, by), g(bx, jy), g(jx, jy)); for (y, r) in rows.chunks_mut(w).enumerate() { let fy = y as f32 * is; let l: [f32; K] = std::array::from_fn(|i| mix(a[i], c[i], fy)); let s: [f32; K] = std::array::from_fn(|i| (mix(b[i], d[i], fy) - l[i]) * is); for (x, p) in r[x0..x1].iter_mut().enumerate() { let x = x as i32 as f32; f(p, std::array::from_fn(|i| l[i] + s[i] * x)); } } }
        else { for (y, r) in rows.chunks_mut(w).enumerate() { let v = ((by * st + y) as f32 - off) * is; for (x, p) in r[x0..x1].iter_mut().enumerate() { let u = ((x0 + x) as f32 - off) * is; f(p, up(small, dep, sw, sh, u, v, p[3].min(1e5))); } } } } then(by, rows); });
}
pub fn apply_ao(w: usize, h: usize, col: &mut [[f32; 4]], ao: &(Vec<[f32; 1]>, Vec<f32>)) { spread(w, 2, 0.0, &ao.0, &ao.1, w / 2, h / 2, col, |c, k| if c[3] < 90.0 { for v in &mut c[..3] { *v *= k[0]; } }, |_, _| ()); }
/// sun shafts through the shadow map, lamp halos, haze
pub fn air(cx: &Cx, w: usize, h: usize, col: &mut [[f32; 4]], e: &Env, sh: &Shadow, look: &Look) -> Im {
    let (qw, qh) = (w.div_ceil(4), h.div_ceil(4)); let at = |x: usize, y: usize| (x * 4 + 1).min(w - 1) + (y * 4 + 1).min(h - 1) * w; let dep: Vec<f32> = (0..qw * qh).into_par_iter().with_min_len(4096).map(|i| col[at(i % qw, i / qw)][3].min(1e5)).collect(); let lamps: Vec<(V3, V3)> = e.pts.iter().filter(|p| p.dist == 13.0).map(|p| (p.p - e.eye, p.c * 0.0042)).collect();
    let dens = if sh.ok { look.shafts } else { 0.0 }; let mut s = vec![[0f32; 3]; qw * qh]; const ST: usize = 20;
    let (u0, k) = if sh.ok { (sh.uvz(e.eye), 1.0 / ST as f32) } else { ((0.0, 0.0, 0.0), 0.0) };
    s.par_chunks_mut(qw).enumerate().for_each_init(|| vec![[0f32; 4]; 0], |v, (y, row)| {
        // rays of this row: direction and length up to the surface
        v.clear(); v.extend((0..qw).map(|x| { let r = cx.ray(x as f32 * 4.0 + 1.5, y as f32 * 4.0 + 1.5); let l = r.len(); let d = r * (1.0 / l); [d.x, d.y, d.z, l * dep[y * qw + x]] }));
        if dens > 0.0 { for (x, o) in row.iter_mut().enumerate() { let dir = v3(v[x][0], v[x][1], v[x][2]); let t = v[x][3].min(46.0); let j = ign(x as f32, y as f32); let u1 = sh.uvz(e.eye + dir); let st = t * k; let du = ((u1.0 - u0.0) * st, (u1.1 - u0.1) * st, (u1.2 - u0.2) * st); let mut a = 0.0; let mut f = exp(-(e.eye.y + dir.y * st * j).max(0.0) * 0.07); let fs = exp(-dir.y * st * 0.07);
            for i in 0..ST { let q = i as f32 + j; if sh.lit(u0.0 + du.0 * q, u0.1 + du.1 * q, u0.2 + du.2 * q) { a += f.min(1.0); } f *= fs; }
            let g = 0.62f32; let ph = (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * dir.dot(e.sun), 1.5) * 0.35 + 0.12; let c = e.sun_c * (dens * ph * a * st); *o = [c.x, c.y, c.z]; } }
        for (q, k) in &lamps { for (o, r) in row.iter_mut().zip(v.iter()) { let b = q.x * r[0] + q.y * r[1] + q.z * r[2]; let hh = (q.dot(*q) - b * b).max(0.004).sqrt(); let ih = 1.0 / hh; let a = (atan((r[3] - b) * ih) + atan(b * ih)) * ih * exp(hh * -0.55); o[0] += k.x * a; o[1] += k.y * a; o[2] += k.z * a; } }
    });
    // smooth out the per-pixel jitter
    let b: Vec<[f32; 3]> = (0..qw * qh).into_par_iter().with_min_len(2048).map(|i| { let (x, y) = (i % qw, i / qw); let d = dep[i]; let mut o = [0f32; 3]; let mut t = 0.0; for dy in 0..4 { for dx in 0..4 { let q = (y + dy).saturating_sub(2).min(qh - 1) * qw + (x + dx).saturating_sub(2).min(qw - 1); let k = if (dep[q] - d).abs() < 0.1 * d { 1.0 } else { 0.01 }; t += k; for c in 0..3 { o[c] += s[q][c] * k; } } } o.map(|v| v / t) }).collect();
    let hw = w / 2; let mut src = vec![[0f32; 4]; hw * (h / 2)]; let glow = crate::Out(src.as_mut_ptr());
    spread(w, 4, 1.0, &b, &dep, qw, qh, col, |c, k| { let f = if c[3] > 1e8 { 0.0 } else { 1.0 - exp(-c[3] * look.haze) }; c[0] = mix(c[0], e.hor.x, f) + k[0]; c[1] = mix(c[1], e.hor.y, f) + k[1]; c[2] = mix(c[2], e.hor.z, f) + k[2]; }, |by, rows| {
        // everything brighter than white, at half size: the source of the glow. Bands do not overlap
        for y in 0..rows.len() / w / 2 { for x in 0..hw { let i = y * 2 * w + x * 2; let mut a = [0f32; 4]; for q in [i, i + 1, i + w, i + w + 1] { let c = rows[q]; let l = c[0] * 0.2126 + c[1] * 0.7152 + c[2] * 0.0722; if l > 1.05 { let k = smooth(1.05, 1.55, l) * 0.25 * (24.0 / l.max(24.0)); for j in 0..3 { a[j] += c[j] * k; } } } unsafe { *glow.at((by * 2 + y) * hw + x) = a; } } }
    }); Im { w: hw, h: h / 2, p: src }
}
pub struct Im { w: usize, h: usize, p: Vec<[f32; 4]> }
fn down(s: &Im) -> Im { let (w, h) = (s.w.div_ceil(2), s.h.div_ceil(2)); let mut p = vec![[0f32; 4]; w * h];
    p.par_chunks_mut(w).enumerate().for_each(|(y, r)| for (x, o) in r.iter_mut().enumerate() { let mut a = [0f32; 4]; for (dy, wy) in [(0usize, 1.0f32), (1, 3.0), (2, 3.0), (3, 1.0)] { let q = &s.p[(y * 2 + dy).saturating_sub(1).min(s.h - 1) * s.w..]; for (dx, wx) in [(0usize, 1.0f32), (1, 3.0), (2, 3.0), (3, 1.0)] { let c = q[(x * 2 + dx).saturating_sub(1).min(s.w - 1)]; for k in 0..4 { a[k] += c[k] * wx * wy; } } } *o = a.map(|v| v / 64.0); }); Im { w, h, p } }
/// glow: shrink the bright parts step by step, then blend back up
pub fn bloom(src: Im) -> Vec<[f32; 4]> {
    let mut lv = vec![src]; for _ in 0..6 { let n = down(lv.last().unwrap()); lv.push(n); }
    for i in (0..6).rev() { let (a, b) = lv.split_at_mut(i + 1); let (t, s) = (&mut a[i], &b[0]); let (tw, k) = (t.w, 0.72);
        t.p.par_chunks_mut(tw).enumerate().for_each(|(y, r)| { let v = (y as f32 * 0.5 - 0.25).max(0.0); let y0 = (v as usize).min(s.h - 1); let y1 = (y0 + 1).min(s.h - 1); let fy = v - y0 as f32; for (x, o) in r.iter_mut().enumerate() { let u = (x as f32 * 0.5 - 0.25).max(0.0); let x0 = (u as usize).min(s.w - 1); let x1 = (x0 + 1).min(s.w - 1); let fx = u - x0 as f32; let (a, b, c, d) = (s.p[y0 * s.w + x0], s.p[y0 * s.w + x1], s.p[y1 * s.w + x0], s.p[y1 * s.w + x1]); for j in 0..4 { o[j] = mix(o[j], mix(mix(a[j], b[j], fx), mix(c[j], d[j], fx), fy), k); } } }); }
    lv.swap_remove(0).p
}
/// exposure, ACES curve (Stephen Hill's fit), saturation, split tint, vignette, sRGB, and planar YUV 4:2:0 (BT.709 video range) in one go
pub fn film(w: usize, h: usize, col: &[[f32; 4]], glow: &[[f32; 4]], k: &Look, flash: f32, out: &mut [u8]) {
    let (hw, hh) = (w / 2, h / 2); let (ts, tl): (V3, V3) = (k.tint_shadow.into(), k.tint_light.into()); let (yp, uv) = out.split_at_mut(w * h); let (up, vp) = uv.split_at_mut(w * h / 4);
    let line = |y: usize, r: &mut [f32], g: &mut [f32], b: &mut [f32]| { let v = (y as f32 * 0.5 - 0.25).max(0.0); let y0 = (v as usize).min(hh - 1); let y1 = (y0 + 1).min(hh - 1); let fy = v - y0 as f32; let src = &col[y * w..y * w + w]; let (g0, g1) = (&glow[y0 * hw..y0 * hw + hw], &glow[y1 * hw..y1 * hw + hw]);
        let mut last = std::array::from_fn::<f32, 3, _>(|j| mix(g0[0][j], g1[0][j], fy));
        for x in 0..hw { let cur: [f32; 3] = std::array::from_fn(|j| mix(g0[x][j], g1[x][j], fy)); let nx = (x + 1).min(hw - 1); let nxt: [f32; 3] = std::array::from_fn(|j| mix(g0[nx][j], g1[nx][j], fy)); let (a, c) = (src[x * 2], src[x * 2 + 1]);
            r[x * 2] = a[0] + 0.7 * (0.75 * cur[0] + 0.25 * last[0]); g[x * 2] = a[1] + 0.7 * (0.75 * cur[1] + 0.25 * last[1]); b[x * 2] = a[2] + 0.7 * (0.75 * cur[2] + 0.25 * last[2]); r[x * 2 + 1] = c[0] + 0.7 * (0.75 * cur[0] + 0.25 * nxt[0]); g[x * 2 + 1] = c[1] + 0.7 * (0.75 * cur[1] + 0.25 * nxt[1]); b[x * 2 + 1] = c[2] + 0.7 * (0.75 * cur[2] + 0.25 * nxt[2]); last = cur; }
        let ev = k.exposure * 0.82 * 1.8; let vy = (y as f32 + 0.5) / h as f32 - 0.5; let iw = 1.0 / w as f32;
        for x in 0..w {
            let c = v3(r[x].max(0.0), g[x].max(0.0), b[x].max(0.0)) * ev; let c = v3(0.59719 * c.x + 0.35458 * c.y + 0.04823 * c.z, 0.076 * c.x + 0.90834 * c.y + 0.01566 * c.z, 0.0284 * c.x + 0.13383 * c.y + 0.83777 * c.z); let f = |c: f32| (c * (c + 0.0245786) - 0.000_090_537) / (c * (0.983_729 * c + 0.432_951) + 0.238_081); let c = v3(f(c.x), f(c.y), f(c.z));
            let c = v3(sat(1.60475 * c.x - 0.53108 * c.y - 0.07367 * c.z), sat(-0.10208 * c.x + 1.10813 * c.y - 0.00605 * c.z), sat(-0.00327 * c.x - 0.07276 * c.y + 1.07602 * c.z)); let l = c.lum(); let c = v3(l, l, l).mix(c, k.sat).max(v3(0.0, 0.0, 0.0)) * ts.mix(tl, smooth(0.02, 0.5, l));
            let dx = ((x as i32 as f32 + 0.5) * iw - 0.5) * 0.75; let c = c * (1.0 - k.vignette * smooth(0.12, 0.62, (dx * dx + vy * vy) * 1.7)); r[x] = mix(lin_to_srgb(sat(c.x)), 1.0, flash); g[x] = mix(lin_to_srgb(sat(c.y)), 1.0, flash); b[x] = mix(lin_to_srgb(sat(c.z)), 1.0, flash); }
    };
    yp.par_chunks_mut(w * 2).zip(up.par_chunks_mut(hw).zip(vp.par_chunks_mut(hw))).enumerate().for_each_init(|| vec![0f32; w * 6], |l, (y, (ys, (u, v)))| {
        let (a, c) = l.split_at_mut(w * 3); for (q, (l, yo)) in [&mut *a, &mut *c].into_iter().zip(ys.chunks_mut(w)).enumerate() { let (r, gb) = l.split_at_mut(w); let (g, b) = gb.split_at_mut(w); line(y * 2 + q, r, g, b); let yy = (y * 2 + q) as f32; for x in 0..w { yo[x] = (16.0 + 219.0 * (0.2126 * r[x] + 0.7152 * g[x] + 0.0722 * b[x]) + ign(x as i32 as f32, yy)) as i32 as u8; } }
        for x in 0..hw { let q = |o: usize| (a[o + x * 2] + a[o + x * 2 + 1] + c[o + x * 2] + c[o + x * 2 + 1]) * 0.25; let (r, g, b) = (q(0), q(w), q(w * 2)); let l = 0.2126 * r + 0.7152 * g + 0.0722 * b; u[x] = (128.5 + 224.0 * (b - l) / 1.8556) as i32 as u8; v[x] = (128.5 + 224.0 * (r - l) / 1.5748) as i32 as u8; }
    });
}
