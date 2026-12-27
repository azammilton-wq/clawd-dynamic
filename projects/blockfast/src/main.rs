//! blockfast: draws recorded block-world frames on the CPU and pipes them to ffmpeg.
//!   blockfast <recording> <first>-<last> <out.mp4 | folder for PNGs> [--size WxH] [--crf N] [--preset P] [--every N (pictures only)] [--stats]
mod math; mod post; mod raster; mod scene; mod shade; mod water;
use math::*; use raster::*; use rayon::prelude::*; use scene::*; use shade::*; use std::{io::Write, path::Path, process::{Command, Stdio}, sync::Arc, time::Instant}; use water::*;

/// camera rays: ray(x, y) has length 1 along the view axis, so point = eye + ray * depth
pub struct Cx { r0: V3, pub dx: V3, dy: V3 }
impl Cx {
    fn new(c: &Cam, w: usize, h: usize, mirror: bool) -> Cx { let m = &c.w; let s = if mirror { -1.0 } else { 1.0 }; let (x, y, z) = (v3(m[0], m[1] * s, m[2]), v3(m[4], m[5] * s, m[6]), v3(m[8], m[9] * s, m[10])); let (dx, dy) = (x * (2.0 / (w as f32 * c.p[0])), y * (-2.0 / (h as f32 * c.p[5]))); Cx { r0: -z - x * (1.0 / c.p[0]) + y * (1.0 / c.p[5]), dx, dy } }
    #[inline(always)] pub fn ray(&self, x: f32, y: f32) -> V3 { self.r0 + self.dx * x + self.dy * y }
}
/// lets tiles write their own pixels of one shared image
#[derive(Clone, Copy)] pub struct Out<T>(pub *mut T); unsafe impl<T> Send for Out<T> {} unsafe impl<T> Sync for Out<T> {}
impl<T> Out<T> { #[inline(always)] #[allow(clippy::mut_from_ref)] pub unsafe fn at(&self, i: usize) -> &mut T { unsafe { &mut *self.0.add(i) } } }

type Depths = Vec<Box<TileBuf<4>>>;
struct Renderer { st: Arc<Store>, tick: u64, bufs: Depths, small: Vec<Box<TileBuf<1>>>, sun: Vec<Box<TileBuf<1>>>, spare: Vec<Vec<u8>>, sun_d: Vec<f32>, sun_key: Vec<usize>, redraws: u32, sun_hold: Vec<Arc<Mesh>>, behind: Vec<[f32; 4]>, col: Vec<[f32; 4]>, mir: Vec<[f32; 4]>, nrm: Vec<[i8; 4]>, w: usize, h: usize, times: Vec<(&'static str, f64)> }

fn cut<'a>(c: &'a Cold, h: &'a Hot, m: &'a Mat) -> Option<impl Fn(f32, f32, f32) -> bool + 'a> {
    if m.at <= 0.0 { return None; } let t = m.map.as_ref()?; let (x, y) = ((h.x[0] as f32 + h.x[1] as f32) * 0.5, (h.y[0] as f32 + h.y[1] as f32) * 0.5); let d = (h.d[0] * x + h.d[1] * y + h.d[2]).max(1e-6); let w = 1.0 / d; let (u, v) = ((c.u[0] * x + c.u[1] * y + c.u[2]) * w, (c.v[0] * x + c.v[1] * y + c.v[2]) * w);
    let g = |i: usize| { let (a, b) = ((c.u[i] - u * h.d[i]) * w * t.t.lv[0].0 as f32, (c.v[i] - v * h.d[i]) * w * t.t.lv[0].1 as f32); (a * a + b * b).sqrt() }; let l = (log2(g(0).min(g(1)).max(1.0)).round() as usize).min(t.t.lv.len() - 1); let cut = m.at / m.opacity;
    Some(move |x: f32, y: f32, d: f32| { let w = 1.0 / d; let (s, q) = t.st((c.u[0] * x + c.u[1] * y + c.u[2]) * w, (c.v[0] * x + c.v[1] * y + c.v[2]) * w); t.nearest(l, s, q)[3] >= cut })
}
fn fill<const S: usize>(b: &mut TileBuf<S>, ch: &[Chunk], t: usize, tw: usize, ms: &[[f32; 2]; S], mats: &[Mat], part_mat: &[usize]) {
    let (tx, ty) = (t % tw, t / tw); for (ci, c) in ch.iter().enumerate() { for &(_, i) in c.tile(t) { let h = &c.hot[i as usize]; if b.hidden(h, tx, ty) { continue; } let id = (ci as u32) << 21 | i; match cut(&c.cold[i as usize], h, &mats[part_mat[h.part as usize]]) { Some(f) => b.draw(h, id, tx, ty, ms, Some(&f)), None => b.draw(h, id, tx, ty, ms, None) } } }
}
/// the sun's view, moved and sized in coarse steps so that it stays the same for many frames
fn steady_sun(z: V3, p: V3, q: V3, r: f32, far: f32) -> View { let r = 1.08f32.powf((r * 1.07).log(1.08).ceil()); let x = v3(0.0, 1.0, 0.0).cross(z).norm(); let y = z.cross(x); let st = r / 8.0; let s = |a: V3, st: f32| a * ((q.dot(a) / st).round() * st); let c = s(x, st) + s(y, st) + s(z, 8.0); View::ortho(c + z * (p - q).len().round(), c, r, far, 2048) }
/// lamps that can reach the batch
fn near<'a>(b: &Batch, e: &'a Env) -> Vec<&'a Point> { let (mut lo, mut hi) = (v3(1e9, 1e9, 1e9), v3(-1e9, -1e9, -1e9)); for i in 0..b.n { let p = v3(b.px[i], b.py[i], b.pz[i]); lo = lo.min(p); hi = hi.max(p); } e.pts.iter().filter(|p| { let q = p.p.max(lo).min(hi) - p.p; p.dist <= 0.0 || q.dot(q) < p.dist * p.dist }).collect() }

/// solid things: nearest surface per sample, then colour once per pixel (more on edges)
#[allow(clippy::too_many_arguments)]
fn solid<const S: usize>(bufs: &mut [Box<TileBuf<S>>], ch: &[Chunk], vw: &View, cx: &Cx, e: &Env, sh: &Shadow, mats: &[Mat], pm: &[usize], ms: &[[f32; 2]; S], col: Out<[f32; 4]>, nrm: Option<Out<[i8; 4]>>, want: Option<&[bool]>) {
    let (tw, _) = vw.tiles(); let simple = S == 1;
    bufs.par_iter_mut().enumerate().for_each_init(Batch::new, |b, (t, buf)| {
        if want.is_some_and(|w| !w[t]) { return; }
        buf.clear(); fill(buf, ch, t, tw, ms, mats, pm); let (tx, ty) = ((t % tw) * TS, (t / tw) * TS);  let mut skies: Vec<(u32, f32, f32, f32)> = vec![];
        // SAFETY (all col/nrm writes): tiles do not overlap, each pixel belongs to one tile
        let flush = |b: &mut Batch| { if b.n == 0 { return; } let pts = near(b, e); b.light(e, &pts); for i in 0..b.n { let o = unsafe { col.at(b.at[i] as usize) }; o[0] += b.or[i] * b.w[i]; o[1] += b.og[i] * b.w[i]; o[2] += b.ob[i] * b.w[i]; } b.n = 0; };
        for y in 0..TS.min(vw.h - ty) { for x in 0..TS.min(vw.w - tx) {
            let k = y * TS + x; let at = (ty + y) * vw.w + tx + x; let ids: [u32; S] = std::array::from_fn(|s| buf.id[s][k]); let mut done = 0u32; let mut best = 0f32; let mut bn = v3(0.0, 0.0, 0.0); let o = unsafe { col.at(at) }; *o = [0.0, 0.0, 0.0, 1e9];
            if S > 1 && ids[0] != NONE && ids.iter().all(|q| *q == ids[0]) { // the common case
                let id = ids[0]; let c = &ch[(id >> 21) as usize]; let j = (id & 0x1f_ffff) as usize; let (h, cd) = (&c.hot[j], &c.cold[j]); let (px, py) = ((tx + x) as f32 + 0.5, (ty + y) as f32 + 0.5); let iw = h.d[0] * px + h.d[1] * py + h.d[2]; let d = 1.0 / iw; b.dw = h.d;
                b.gather(vw, cd, &mats[pm[cd.part as usize]], e, sh, iw, e.eye + cx.ray(px, py) * d, px, py, false); let n = b.n; b.at[n] = at as u32; b.w[n] = 1.0; b.n += 1; if b.n == N { flush(b); } o[3] = d; if let Some(q) = nrm { unsafe { *q.at(at) = [(cd.n.x * 127.0) as i8, (cd.n.y * 127.0) as i8, (cd.n.z * 127.0) as i8, 0]; } } continue;
            }
            for s in 0..S { if done >> s & 1 == 1 { continue; } let id = ids[s];
                if id == NONE { let mut c = 0; for (r, q) in ids.iter().enumerate().skip(s) { if *q == NONE { done |= 1 << r; c += 1; } } skies.push((at as u32, (tx + x) as f32 + 0.5, (ty + y) as f32 + 0.5, c as f32 / S as f32)); continue; }
                let c = &ch[(id >> 21) as usize]; let j = (id & 0x1f_ffff) as usize; let (h, cd) = (&c.hot[j], &c.cold[j]); let (mut cnt, mut sx, mut sy) = (0.0, 0.0, 0.0);
                for r in s..S { let q = ids[r]; let same = q == id || (q != NONE && { let d = &ch[(q >> 21) as usize].cold[(q & 0x1f_ffff) as usize]; d.part == cd.part && d.n == cd.n && d.flat && cd.flat && d.c == cd.c && (buf.d[r][k] - (h.d[0] * ((tx + x) as f32 + ms[r][0]) + h.d[1] * ((ty + y) as f32 + ms[r][1]) + h.d[2])).abs() < 1e-3 * buf.d[r][k] }); if same && done >> r & 1 == 0 { done |= 1 << r; cnt += 1.0; if q == id { sx += ms[r][0]; sy += ms[r][1]; } if buf.d[r][k] > best { best = buf.d[r][k]; bn = cd.n; } } }
                let own = (s..S).filter(|&r| ids[r] == id).count() as f32; let (px, py) = ((tx + x) as f32 + sx / own, (ty + y) as f32 + sy / own); let iw = h.d[0] * px + h.d[1] * py + h.d[2]; let pos = e.eye + cx.ray(px, py) * (1.0 / iw);
                b.dw = h.d; b.gather(vw, cd, &mats[pm[cd.part as usize]], e, sh, iw, pos, px, py, simple); let n = b.n; b.at[n] = at as u32; b.w[n] = cnt / S as f32; b.n += 1; if b.n == N { flush(b); }
            }
            if best > 0.0 { o[3] = 1.0 / best; if let Some(q) = nrm { unsafe { *q.at(at) = [(bn.x * 127.0) as i8, (bn.y * 127.0) as i8, (bn.z * 127.0) as i8, 0]; } } }
        } }
        flush(b);
        if !skies.is_empty() { // the sky is smooth: work it out on a grid of every 4th pixel, add the stars per pixel
            const G: usize = TS / 4 + 1; let mut g = [[0f32; 3]; G * G]; for (i, o) in g.iter_mut().enumerate() { let d = cx.ray((tx + i % G * 4) as f32, (ty + i / G * 4) as f32).norm(); let c = if simple { e.sky_base(d) } else { e.sky(d) }; *o = [c.x, c.y, c.z]; }
            for q in &skies { let (u, v) = ((q.1 - tx as f32) * 0.25, (q.2 - ty as f32) * 0.25); let (ix, iy) = (u as usize, v as usize); let (fx, fy) = (u - ix as f32, v - iy as f32); let k = iy * G + ix; let st = if simple || e.stars == 0.0 { 0.0 } else { e.star(cx.ray(q.1, q.2).norm()) }; let o = unsafe { col.at(q.0 as usize) }; for c in 0..3 { o[c] += (mix(mix(g[k][c], g[k + 1][c], fx), mix(g[k + G][c], g[k + G + 1][c], fx), fy) + st * [0.8, 0.88, 1.0][c]) * q.3; } } }
    });
}

impl Renderer {
    fn new(st: Arc<Store>, w: usize, h: usize) -> Renderer { let n = |w: usize, h: usize| w.div_ceil(TS) * h.div_ceil(TS); let v1 = |k: usize| (0..k).map(|_| TileBuf::new()).collect::<Vec<_>>();
        Renderer { st, tick: 0, bufs: (0..n(w, h)).map(|_| TileBuf::new()).collect(), small: v1(n(w / 2, h / 2)), sun: v1(n(2048, 2048)), spare: vec![], sun_d: vec![], sun_key: vec![], redraws: 0, sun_hold: vec![], behind: vec![], col: vec![[0.0; 4]; w * h], mir: vec![[0.0; 4]; (w / 2) * (h / 2)], nrm: vec![[0; 4]; w * h], w, h, times: vec![] } }
    fn mark(&mut self, t: &mut Instant, n: &'static str) { let d = t.elapsed().as_secs_f64() * 1e3; *t = Instant::now(); match self.times.iter_mut().find(|x| x.0 == n) { Some(x) => x.1 += d, None => self.times.push((n, d)) } }
    fn layer(&mut self, l: &Layer) -> Vec<u8> {
        let mut t = Instant::now(); let (w, h) = (self.w, self.h); self.mark(&mut t, "start"); let k = &l.look; let mats: Vec<Mat> = l.mats.iter().map(|m| Mat::new(&self.st, m)).collect(); let cw = &l.cam.w; let (eye, fwd) = (v3(cw[12], cw[13], cw[14]), v3(-cw[8], -cw[9], -cw[10]));
        let mut e = Env { eye, fwd, sun: V3::from(k.sun_dir).norm(), sun_c: V3::default(), sky_c: V3::default(), gnd_c: V3::default(), pts: vec![], fog_c: l.fog.as_ref().map_or(V3::default(), |f| f.c.into()), fog: l.fog.as_ref().map_or([1e8, 1e9], |f| [f.near, f.far]), zen: hex(&k.zenith), hor: hex(&k.horizon), glow: hex(&k.glow), glow_i: k.glow_i, stars: k.stars, cover: sat(l.storm * 1.6), atmo: k.atmo, time: l.time, wet: sat(l.storm * 1.8), relief: k.relief, storm: l.storm, deep: hex(&k.deep) }; let mut sun = None;
        for q in &l.lights { match q { Light::Hemi { c, g } => { e.sky_c = e.sky_c + V3::from(*c); e.gnd_c = e.gnd_c + V3::from(*g); } Light::Dir { p, q, c, shadow, r, far } => if sun.is_none() { e.sun_c = (*c).into(); sun = Some((V3::from(*p), V3::from(*q), *r, *far, *shadow)); }, Light::Point { p, c, dist, decay } => e.pts.push(Point { p: (*p).into(), c: (*c).into(), dist: *dist, decay: *decay }) } }
        // meshes, from the cache where nothing changed. solid first, then the see-through list in drawing order
        let parts = self.st.parts(l, self.tick); let mut pm: Vec<usize> = vec![]; let mut info: Vec<PartInfo> = vec![]; let (mut opaque, mut casters, mut glass): (Vec<u32>, Vec<u32>, Vec<(f32, f32, u32)>) = (vec![], vec![], vec![]);
        let mut add = |mesh: Arc<Mesh>, still: bool, mi: usize, it: &Item, pm: &mut Vec<usize>, info: &mut Vec<PartInfo>| { let m = &l.mats[mi]; if !m.cw || (m.transparent && m.opacity <= 0.001) { return; } let id = info.len() as u32; pm.push(mi); info.push(PartInfo { mesh, side: m.side, bias: m.bias, cutout: m.alpha_test > 0.0, still });
            if m.transparent || !m.dw || m.blend == 2 { let d = v3(it.w[12], it.w[13], it.w[14]) - eye; glass.push((it.ro, if m.transparent { -d.dot(d) } else { -1e18 }, id)); } else { opaque.push(id); if it.cs { casters.push(id); } } };
        for p in parts { add(p.mesh, p.still, p.mat, &l.items[p.item], &mut pm, &mut info); } let tan = 2.0 / (h as f32 * l.cam.p[5]);
        for it in l.items.iter().filter(|i| i.k != "mesh") { let prims = self.st.quads(l, it, tan); if prims.is_empty() { continue; } let (mut lo, mut hi) = (prims[0].p[0], prims[0].p[0]); for p in &prims { for q in p.p { lo = lo.min(q); hi = hi.max(q); } } let c = Cluster { a: 0, b: prims.len() as u32, lo, hi, n: None }; add(Arc::new(Mesh { prims, clusters: vec![c] }), false, it.mat[0], it, &mut pm, &mut info); }
        glass.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.total_cmp(&b.1))); let pick = |v: &[u32]| v.iter().map(|&i| (i, &info[i as usize])).collect::<Vec<_>>(); let wind = Wind { t: l.time, k: 1.0 + 2.2 * l.storm }; self.mark(&mut t, "scene");
        // sun
        let mut sh = match sun { Some((p, q, r, far, true)) if r > 0.0 => Shadow { vw: steady_sun(V3::from(k.sun_dir).norm(), p, q, r, far), d: vec![], lo: vec![], min: vec![], ok: true }, _ => Shadow { vw: View::ortho(v3(0.0, 1.0, 1.0), v3(0.0, 0.0, 0.0), 1.0, 1.0, 64), d: vec![], lo: vec![], min: vec![], ok: false } };
        if sh.ok {
            // things that cannot move this frame (cached meshes without wind) are drawn once and kept while the sun view stays the same
            let calm = |i: &u32| info[*i as usize].still && mats[pm[*i as usize]].mode == 0; let (fix, live): (Vec<u32>, Vec<u32>) = casters.iter().partition(|i| calm(i)); let key: Vec<usize> = fix.iter().map(|&i| Arc::as_ptr(&info[i as usize].mesh) as usize).chain([sh.vw.rx, sh.vw.ry].iter().flatten().map(|v| v.to_bits() as usize)).collect(); let tw = sh.vw.tiles().0;
            if key != self.sun_key { self.redraws += 1; let ch = geometry(&sh.vw, &pick(&fix), &wind, false); self.sun.par_iter_mut().enumerate().for_each(|(i, b)| { b.clear(); fill(b, &ch, i, tw, &MS1, &mats, &pm); }); self.sun_key = key; self.sun_hold = fix.iter().map(|&i| info[i as usize].mesh.clone()).collect(); }
            let ch = geometry(&sh.vw, &pick(&live), &wind, false); sh.d = std::mem::take(&mut self.sun_d); sh.d.resize(2048 * 2048, 0.0); let d = Out(sh.d.as_mut_ptr());
            // moving things go on a copy of each tile. larger is nearer, empty is 0
            self.sun.par_iter().enumerate().for_each_init(TileBuf::<1>::new, |tmp, (t, b)| { let any = ch.iter().any(|c| !c.tile(t).is_empty()); let b: &TileBuf<1> = if any { tmp.d[0].copy_from_slice(&b.d[0]); tmp.z = b.z; tmp.since = 0; fill(tmp, &ch, t, tw, &MS1, &mats, &pm); tmp } else { b }; let (tx, ty) = (t % tw * TS, t / tw * TS); for y in 0..TS { unsafe { std::ptr::copy_nonoverlapping(b.d[0][y * TS..].as_ptr(), d.at((ty + y) * 2048 + tx), TS) } } });
            sh.lo = (0..512 * 512).into_par_iter().with_min_len(8192).map(|i| sh.d[(i / 512 * 4 + 1) * 2048 + i % 512 * 4 + 1]).collect();
            sh.min = vec![0.0; 256 * 256]; sh.min.par_chunks_mut(256).enumerate().for_each(|(y, o)| { o.fill(f32::MAX); for r in sh.d[y * 8 * 2048..(y * 8 + 8) * 2048].chunks_exact(2048) { for (o, c) in o.iter_mut().zip(r.chunks_exact(8)) { *o = c.iter().fold(*o, |a, &b| if b < a { b } else { a }); } } }); } self.mark(&mut t, "sun");
        let vw = View::persp(&l.cam, w, h, None); let cx = Cx::new(&l.cam, w, h, false); let ch = geometry(&vw, &pick(&opaque), &wind, true); self.mark(&mut t, "project");
        let nrm = Out(self.nrm.as_mut_ptr()); solid(&mut self.bufs, &ch, &vw, &cx, &e, &sh, &mats, &pm, &MS4, Out(self.col.as_mut_ptr()), Some(nrm), None); drop(ch); self.mark(&mut t, "solid");
        let ao = post::ao(&cx, w, h, &self.col, &self.nrm); self.mark(&mut t, "ao calc"); post::apply_ao(w, h, &mut self.col, &ao); self.mark(&mut t, "ao");
        let sea = l.water.map(|y| Water { y, chop: 1.0 + l.storm * 1.6, wave: l.wave.as_ref().filter(|v| v.amp > 0.02).map(|v| (v.z, v.amp)), t: l.time }); let mut wch = vec![]; let mut wet: Vec<bool> = vec![]; let mut behind = std::mem::take(&mut self.behind); let (mw, mh) = (w / 2, h / 2);
        if let Some(s) = &sea { let m = PartInfo { mesh: Arc::new(s.mesh(eye, fwd)), side: 2, bias: 0.0, cutout: false, still: false }; wch = geometry(&vw, &[(0, &m)], &Wind { t: 0.0, k: 0.0 }, false);
            // is any of it on screen? then draw the world upside down as its mirror image
            let (tw, th) = vw.tiles(); wet = (0..tw * th).map(|t| wch.iter().any(|c| !c.tile(t).is_empty())).collect();
            if wch.iter().any(|c| !c.hot.is_empty()) && eye.y > s.y {
                // mirror tiles that some water tile (or its neighbour, for the ripples) looks into
                let mtw = mw.div_ceil(TS); let mut want = vec![false; self.small.len()]; for t in 0..tw * th { if wet[t] { let (x, y) = (t % tw, t / tw); for yy in y.saturating_sub(2)..=(y + 2).min(th - 1) { for xx in x.saturating_sub(2)..=(x + 2).min(tw - 1) { want[yy / 2 * mtw + xx / 2] = true; } } } }
                let mv = View::persp(&l.cam, mw, mh, Some(s.y)); let mc = Cx::new(&l.cam, mw, mh, true); let ch = geometry(&mv, &pick(&opaque), &wind, true); let keep = (e.eye, e.fwd, e.wet); e.eye = mv.eye; e.fwd.y = -e.fwd.y; e.wet = 0.0; solid(&mut self.small, &ch, &mv, &mc, &e, &sh, &mats, &pm, &MS1, Out(self.mir.as_mut_ptr()), None, Some(&want)); (e.eye, e.fwd, e.wet) = keep; } }
        self.mark(&mut t, "mirror");
        if !wch.is_empty() || !glass.is_empty() {
            let gl: Vec<Chunk> = { let (tw, th) = vw.tiles(); glass.par_iter().map(|&(_, _, i)| { let mut c = Chunk::default(); let p = &info[i as usize]; for q in &p.mesh.prims { c.tri(&vw, q, i, p.side, &wind, p.bias, true); } c.finish(tw * th); c }).collect() };
            if !wch.is_empty() { behind.resize(w * h, [0.0; 4]); let (tw, th) = vw.tiles(); behind.par_chunks_mut(w * TS).zip(self.col.par_chunks(w * TS)).enumerate().for_each(|(ty, (a, b))| for tx in 0..tw {
                if !(ty.saturating_sub(2)..=(ty + 2).min(th - 1)).any(|y| (tx.saturating_sub(1)..=(tx + 1).min(tw - 1)).any(|x| wet[y * tw + x])) { continue; } let (x0, x1) = (tx * TS, (tx * TS + TS).min(w)); for (a, b) in a.chunks_mut(w).zip(b.chunks(w)) { a[x0..x1].copy_from_slice(&b[x0..x1]); } }); } let bh = Behind { w, h, col: &behind, mw, mh, mirror: &self.mir }; let col = Out(self.col.as_mut_ptr()); let tw = vw.tiles().0;
            self.bufs.par_iter_mut().enumerate().for_each_init(|| (Sea::new(), Batch::new()), |(s, b), (t, buf)| {
                let (tx, ty) = ((t % tw) * TS, (t / tw) * TS); let (tx1, ty1) = (TS.min(w - tx), TS.min(h - ty)); 
                if let (Some(sea), true) = (&sea, wch.iter().any(|c| !c.tile(t).is_empty())) {
                    for q in &mut buf.id { q.fill(NONE); } for (ci, c) in wch.iter().enumerate() { for &(_, i) in c.tile(t) { buf.draw(&c.hot[i as usize], (ci as u32) << 21 | i, t % tw, t / tw, &MS4, None); } }
                    let flush = |s: &mut Sea| { if s.n == 0 { return; } s.shade(sea, &e, &bh); for i in 0..s.n { let o = unsafe { col.at(s.at[i] as usize) }; let k = s.w[i]; o[0] = mix(o[0], s.or[i], k); o[1] = mix(o[1], s.og[i], k); o[2] = mix(o[2], s.ob[i], k); if k > 0.4 { o[3] = s.me[i]; } } s.n = 0; };
                    for y in 0..ty1 { for x in 0..tx1 { let k = y * TS + x; let (mut c, mut d) = (0.0, 0.0f32); for q in 0..4 { if buf.id[q][k] != NONE { c += 0.25; d = d.max(buf.d[q][k]); } } if c == 0.0 { continue; } let (px, py) = ((tx + x) as f32 + 0.5, (ty + y) as f32 + 0.5); let me = 1.0 / d; let p = eye + cx.ray(px, py) * me; let i = s.n; s.px[i] = p.x; s.py[i] = p.y; s.pz[i] = p.z; s.me[i] = me; s.fx[i] = px; s.fy[i] = py; s.w[i] = c; s.at[i] = ((ty + y) * w + tx + x) as u32; s.n += 1; if s.n == N { flush(s); } } } flush(s);
                }
                for c in &gl { for &(_, i) in c.tile(t) { let (hh, cd) = (&c.hot[i as usize], &c.cold[i as usize]); let m = &mats[pm[cd.part as usize]]; let r = &l.mats[pm[cd.part as usize]]; if r.dt && buf.hidden(hh, t % tw, t / tw) { continue; } let test = cut(cd, hh, m); b.dw = hh.d; let mut al = [0f32; N];
                    let flush = |b: &mut Batch, al: &[f32; N]| { if b.n == 0 { return; } let pts = if m.lit { near(b, &e) } else { vec![] }; b.light(&e, &pts); for i in 0..b.n { let o = unsafe { col.at(b.at[i] as usize) }; let a = al[i] * b.w[i]; let q = if m.add { 1.0 } else { 1.0 - a }; o[0] = o[0] * q + b.or[i] * a; o[1] = o[1] * q + b.og[i] * a; o[2] = o[2] * q + b.ob[i] * a; } b.n = 0; };
                    for y in (hh.y[0] as usize).max(ty)..=(hh.y[1] as usize).min(ty + ty1 - 1) {
                        // the part of this row the triangle can touch, with a pixel to spare
                        let (mut lo, mut hi) = ((hh.x[0] as f32).max(tx as f32), (hh.x[1] as f32).min((tx + tx1 - 1) as f32)); for v in &hh.e { let q = (v[1] * y as f32).max(v[1] * (y as f32 + 1.0)) + v[2]; if v[0] > 0.0 { lo = lo.max(-q / v[0] - 1.0); } else if v[0] < 0.0 { hi = hi.min(-q / v[0]); } }
                        if lo > hi { continue; }
                        let yc = y as f32 + 0.5; let uv = |x: f32| { let w = 1.0 / (hh.d[0] * x + hh.d[1] * yc + hh.d[2]); (w, (cd.u[0] * x + cd.u[1] * yc + cd.u[2]) * w, (cd.v[0] * x + cd.v[1] * yc + cd.v[2]) * w) };
                        let quick = m.map.as_ref().filter(|q| [lo, hi].iter().all(|&x| { let (w, u, v) = uv(x + 0.5); (0..2).all(|i| ((cd.u[i] - u * hh.d[i]) * w).abs() * (q.t.at[0].0 as f32) < 0.7 && ((cd.v[i] - v * hh.d[i]) * w).abs() * (q.t.at[0].1 as f32) < 0.7) }));
                        for x in lo as usize..=hi as usize { if let Some(q) = quick { let (_, u, v) = uv(x as f32 + 0.5); let (s, v) = q.st(u, v); if q.blank(s, v) { continue; } }
                        let k = (y - ty) * TS + x - tx; let (mut n, mut mx, mut my) = (0.0, 0.0, 0.0);
                        for (q, s) in MS4.iter().enumerate() { let (px, py) = (x as f32 + s[0], y as f32 + s[1]); if hh.e.iter().any(|v| v[0] * px + v[1] * py + v[2] < 0.0) { continue; } let d = hh.d[0] * px + hh.d[1] * py + hh.d[2]; if (r.dt && d <= buf.d[q][k]) || test.as_ref().is_some_and(|f| !f(px, py, d)) { continue; } if r.dw { buf.d[q][k] = d; } n += 1.0; mx += s[0]; my += s[1]; }
                        if n == 0.0 { continue; } let (px, py) = (x as f32 + mx / n, y as f32 + my / n); let iw = hh.d[0] * px + hh.d[1] * py + hh.d[2]; let pos = eye + cx.ray(px, py) * (1.0 / iw); let a = b.gather(&vw, cd, m, &e, &sh, iw, pos, px, py, false); if a < 0.002 { continue; } let j = b.n; al[j] = a.min(1.0); b.at[j] = (y * w + x) as u32; b.w[j] = n * 0.25; b.n += 1; if r.dw && n > 1.5 { unsafe { col.at(y * w + x)[3] = 1.0 / iw; } } if b.n == N { flush(b, &al); } } } flush(b, &al); } }
            });
        } self.behind = behind; self.mark(&mut t, "water+glass");
        let g = post::air(&cx, w, h, &mut self.col, &e, &sh, k); self.sun_d = std::mem::take(&mut sh.d); self.mark(&mut t, "air"); let g = post::bloom(g); self.mark(&mut t, "glow"); let mut o = self.spare.pop().unwrap_or_else(|| vec![0; w * h * 3 / 2]); post::film(w, h, &self.col, &g, k, l.flash, &mut o); self.mark(&mut t, "film"); o
    }
    /// a whole frame: usually one shot, two while one dissolves into the next
    fn frame(&mut self, f: u32, ls: Vec<Layer>) -> Vec<u8> {
        self.tick = f as u64; let mut out: Option<Vec<u8>> = None; let mut ps = vec![];
        for l in &ls { ps.push((self.layer(l), l.opacity)); } let n = self.w * self.h;
        for (p, a) in ps { if a >= 1.0 { if let Some(o) = out.replace(p) { self.spare.push(o); } } else { let mut o = out.take().unwrap_or_else(|| (0..p.len()).map(|i| if i < n { 16 } else { 128 }).collect()); let k = (a * 256.0) as i32; o.par_iter_mut().with_min_len(1 << 18).zip(&p).for_each(|(x, y)| *x = ((*x as i32 * (256 - k) + *y as i32 * k + 128) >> 8) as u8); self.spare.push(p); out = Some(o); } }
        out.unwrap_or_else(|| panic!("frame {f} is empty"))
    }
}
fn main() {
    let a: Vec<String> = std::env::args().collect(); if a.len() < 4 { eprintln!("usage: blockfast <recording> <first>-<last> <out.mp4 | png folder> [--size WxH] [--crf N] [--preset P] [--fps N] [--stats]"); std::process::exit(2); }
    let opt = |n: &str| a.iter().position(|x| x == n).and_then(|i| a.get(i + 1)).cloned(); let (f0, f1) = { let mut p = a[2].split('-').map(|x| x.parse::<u32>().expect("frames: first-last")); let s = p.next().unwrap(); (s, p.next().unwrap_or(s)) };
    let (w, h) = opt("--size").map_or((1080, 1920), |s| { let (x, y) = s.split_once('x').expect("size: WxH"); (x.parse().unwrap(), y.parse().unwrap()) }); assert!(w % 4 == 0 && h % 4 == 0 && w >= 64 && h >= 64, "width and height must be multiples of 4"); let png = !a[3].ends_with(".mp4"); if png { std::fs::create_dir_all(&a[3]).unwrap(); }
    let st = Arc::new(Store::new(Path::new(&a[1]))); let t0 = Instant::now(); let size = format!("{w}x{h}"); let fps = opt("--fps").unwrap_or("30".into()); let crf = opt("--crf").unwrap_or("16".into()); let preset = opt("--preset").unwrap_or("veryfast".into());
    let yuv = ["-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-s", &size, "-r", &fps, "-i", "-"]; let n = f1 - f0 + 1; let mut warm = t0;
    let spawn = |extra: &[&str]| Command::new("ffmpeg").args(yuv).args(extra).stdin(Stdio::piped()).spawn().expect("ffmpeg is needed on the PATH");
    let mut times: Vec<(&'static str, f64)> = vec![]; let mut redraws = 0;
    if png { let mut r = Renderer::new(st, w, h); for f in (f0..=f1).step_by(opt("--every").map_or(1, |v| v.parse().expect("--every N"))) { let l = r.st.layers(f); let p = r.frame(f, l); let mut c = spawn(&["-pix_fmt", "rgb24", "-sws_flags", "accurate_rnd+full_chroma_int", &format!("{}/{f:05}.png", a[3])]); c.stdin.take().unwrap().write_all(&p).unwrap(); assert!(c.wait().unwrap().success(), "ffmpeg failed"); } }
    else { let mut c = spawn(&["-c:v", "libx264", "-preset", &preset, "-crf", &crf, "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", &a[3]]); let mut i = c.stdin.take().unwrap(); 
        // frames in flight: while one is in a serial step, the other keeps the cores busy. Finished pictures leave in order
        let lanes = opt("--lanes").map_or(2, |v| v.parse().expect("--lanes N")).clamp(1, 8u32).min(n); let mut done = vec![]; let mut jobs = vec![];
        for k in 0..lanes { let (tx, rx) = std::sync::mpsc::sync_channel::<Vec<u8>>(1); let (give, back) = std::sync::mpsc::channel::<Vec<u8>>(); let st = st.clone(); done.push((rx, give)); jobs.push(std::thread::spawn(move || { let mut r = Renderer::new(st, w, h);
            for f in (f0 + k..=f1).step_by(lanes as usize) { let l = r.st.layers(f); let p = r.frame(f, l); if tx.send(p).is_err() { break; } r.spare.extend(back.try_iter()); } (r.times, r.redraws) })); }
        for f in f0..=f1 { let (rx, give) = &done[((f - f0) % lanes) as usize]; let p = rx.recv().expect("a render thread stopped"); i.write_all(&p).expect("encoder stopped"); let _ = give.send(p); if f == f0 { warm = Instant::now(); } }
        drop(i); for j in jobs { let (t, d) = j.join().unwrap(); redraws += d; for (k, v) in t { match times.iter_mut().find(|x| x.0 == k) { Some(x) => x.1 += v, None => times.push((k, v)) } } } assert!(c.wait().unwrap().success(), "ffmpeg failed"); }
    let s = t0.elapsed().as_secs_f64(); println!("{n} frames in {s:.2}s = {:.0} ms each, {:.1} frames/s", s * 1e3 / n as f64, n as f64 / s); if a.iter().any(|x| x == "--stats") { println!("  {:.1} ms per frame after the first", warm.elapsed().as_secs_f64() * 1e3 / (n.max(2) - 1) as f64); println!("  sun redrawn {} times", redraws); for (k, v) in &times { println!("  {k:<18}{:7.1} ms", v / n as f64); } } 
}
