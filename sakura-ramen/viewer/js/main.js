import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { loadModel } from './scene.js';
import { Renderer } from './renderer.js';
import { PRESETS } from './presets.js';
import { EFFECTS, GROUPS, VIEWS, NAV } from './effects.js';

const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)], calm = matchMedia('(prefers-reduced-motion: reduce)').matches, test = window.SHOP_TEST;
const cv = $('canvas'), status = t => { $('#load').textContent = t; };
let R, orbit, fly = null, view = 'Street', aper = .1, time = 0, last = 0, ema = 16, tune = 0;
const pose = n => { const [p, t, w, a] = VIEWS[n], T = new THREE.Vector3(...t), d = new THREE.Vector3(...p).sub(T), need = w / 2 / (Math.tan(R.cam.fov * Math.PI / 360) * R.cam.aspect); if (d.length() < need) d.setLength(Math.min(need, 60)); return { p: T.clone().add(d), t: T, a }; };
function go(n, jump) { const q = pose(n); orbit.maxDistance = Math.max(34, q.p.distanceTo(q.t)); view = n; if (jump || calm) { R.cam.position.copy(q.p); orbit.target.copy(q.t); aper = q.a; fly = null; R.reset = 1; R.expT = 9; R.shadowDirty = 3; } else fly = { p0: R.cam.position.clone(), t0: orbit.target.clone(), a0: aper, ...q, s: performance.now() }; mark(); }
// Slide the picture aside so the open panel does not cover its subject
function shift() { const w = innerWidth, h = innerHeight; if ($('#panel').hidden) R.cam.clearViewOffset(); else if (w > 760) R.cam.setViewOffset(w, h, 194, 0, w, h); else R.cam.setViewOffset(w, h, 0, h * .26, w, h); R.reset = 1; R.still = 0; }
const mark = () => $$('#views button').forEach(b => b.setAttribute('aria-pressed', b.textContent === view));
function setTime(i) { time = i; R.setPreset(i); $$('#time button').forEach((b, k) => b.setAttribute('aria-pressed', k === i)); document.documentElement.dataset.time = PRESETS[i].name; }
function setFx(n, on) { R.setFx(n, on); const b = $(`#fx${n}`); if (b) { b.setAttribute('aria-checked', !!on); } const off = R.fx.slice(1).filter(x => !x).length; $('#count').textContent = off ? `${100 - off} of 100 on` : 'All 100 on'; }
function size() { const w = innerWidth, h = innerHeight; R.size(w, h, test ? 1 : Math.min(devicePixelRatio, 1.75)); shift(); if (view) go(view, true); }

$('#views').innerHTML = NAV.map(v => `<button type="button" aria-pressed="false">${v}</button>`).join('');
$('#time').innerHTML = PRESETS.map(p => `<button type="button" aria-pressed="false">${p.name}</button>`).join('');
$('#list').innerHTML = GROUPS.map((g, i) => `<section><h3>${g}</h3>${EFFECTS.slice(i * 10, i * 10 + 10).map((e, k) => { const n = i * 10 + k + 1; return `<div class="row" data-q="${(n + ' ' + e[0] + ' ' + e[1]).toLowerCase()}"><button type="button" class="go" data-n="${n}"><b>${n}. ${e[0]}</b><span>${e[1]}</span></button><button type="button" class="sw" role="switch" aria-checked="true" id="fx${n}" data-n="${n}" aria-label="${e[0]}"><i></i></button></div>`; }).join('')}</section>`).join('');

async function start() {
  await document.fonts.load('40px "Yuji Syuku"', '桜祭り四月一日味番醤油らーめん').catch(() => {});
  R = new Renderer(cv); const model = await loadModel(b => status(`Loading the shop: ${(b / 1e6).toFixed(1)} MB`)); status('Preparing the light…'); await new Promise(r => setTimeout(r, 30)); await R.load(model);
  orbit = new OrbitControls(R.cam, cv); Object.assign(orbit, { enableDamping: !test, minDistance: .15, maxDistance: 34, maxPolarAngle: 1.60, zoomToCursor: true }); orbit.addEventListener('start', () => { fly = null; view = ''; mark(); });
  if (!test && (matchMedia('(pointer: coarse)').matches)) { R.lite = true; R.scale = .75; } size(); addEventListener('resize', size); setTime(2); go('Street', true);
  $$('#views button').forEach(b => b.onclick = () => go(b.textContent)); $$('#time button').forEach((b, i) => b.onclick = () => setTime(i));
  const flip = n => { setFx(n, !R.fx[n]); };
  $$('.sw').forEach(b => b.onclick = () => flip(+b.dataset.n)); $$('.go').forEach(b => b.onclick = () => { const e = EFFECTS[b.dataset.n - 1]; if (time !== e[3]) setTime(e[3]); go(e[2]); $$('.row').forEach(r => r.classList.toggle('sel', r.contains(b))); });
  $('#all').onclick = () => EFFECTS.forEach((_, i) => setFx(i + 1, true)); $('#none').onclick = () => EFFECTS.forEach((_, i) => setFx(i + 1, false));
  $('#find').oninput = e => { const q = e.target.value.trim().toLowerCase(); $$('.row').forEach(r => r.hidden = !r.dataset.q.includes(q)); $$('#list section').forEach(s => s.hidden = ![...s.querySelectorAll('.row')].some(r => !r.hidden)); };
  const open = o => { $('#panel').hidden = !o; document.body.classList.toggle('open', o); shift(); $('#open').setAttribute('aria-expanded', o); if (o) $('#find').focus({ preventScroll: true }); else $('#open').focus(); }; $('#open').onclick = () => open($('#panel').hidden); $('#close').onclick = () => open(false); addEventListener('keydown', e => { if (e.key === 'Escape' && !$('#panel').hidden) open(false); });
  const frame = dt => { if (!test) orbit.update(); else R.cam.lookAt(orbit.target); R.render(dt, orbit.target, { focus: R.cam.position.distanceTo(orbit.target), aper }); };
  if (test) { window.shop = { R, go: n => go(n, true), setTime, setFx, frame, EFFECTS, VIEWS }; R.buildRays(); $('#load').remove(); document.documentElement.dataset.ready = 1; return; }
  let first = true; R.gl.setAnimationLoop(now => {
    const ms = Math.min(now - last || 16, 100); last = now; if (fly) { let k = Math.min((now - fly.s) / 1500, 1); k = k * k * (3 - 2 * k); R.cam.position.lerpVectors(fly.p0, fly.p, k); orbit.target.lerpVectors(fly.t0, fly.t, k); aper = fly.a0 + (fly.a - fly.a0) * k; if (k === 1) fly = null; }
    frame(calm ? .0001 : ms / 1000); if (first) { first = false; $('#load').remove(); document.documentElement.dataset.ready = 1; setTimeout(() => { R.buildRays(); last = performance.now(); ema = 16; tune = 0; }, 400); return; }
    // Hold a smooth frame rate by drawing fewer pixels on slower machines
    ema += (ms - ema) * .05; if (++tune > 90) { tune = 0; const s = R.scale; if (ema > 34 && s > .4) R.scale = Math.max(.4, s * .8); else if (ema < 14 && s < 1 && !R.lite) R.scale = Math.min(1, s * 1.15); if (s !== R.scale) { const v = view; view = ''; size(); view = v; } }
  });
  cv.addEventListener('webglcontextlost', e => { e.preventDefault(); document.body.insertAdjacentHTML('beforeend', '<p id="load" role="alert">The 3D view stopped. Reload the page to start it again.</p>'); });
}
start().catch(e => { console.error(e); status(/floating/.test(e.message) ? e.message : 'The 3D shop did not load. Reload the page to try again.'); });
