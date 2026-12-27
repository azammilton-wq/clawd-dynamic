// BUNDLE=.. CHROME_PATH=.. node render.mjs <out dir> [sid ...] : every shot at 1080x1920, 30 fps, one file per shot; finished shots are skipped; run several at once and they share the list
import path from "node:path"; import fs from "node:fs"; import { createRequire } from "node:module";
const R = createRequire(process.cwd() + "/x.js"), { renderMedia, selectComposition } = R("@remotion/renderer");
const B = path.resolve(process.env.BUNDLE), out = path.resolve(process.argv[2]), want = process.argv.slice(3), chromiumOptions = { gl: "swangle" }, browserExecutable = process.env.CHROME_PATH; fs.mkdirSync(out, { recursive: true });
for (const p of [1, 2, 3]) { const plan = JSON.parse(fs.readFileSync(`public/mc-preview/night/part${p}/plan.json`)), inputProps = { base: `mc-preview/night/part${p}`, only: null, tail: 0, plan: null, direction: null, outFps: null };
  let comp; for (const s of plan.shots) { const f = `${out}/${s.shotId}.mp4`; if (want.length ? !want.includes(s.shotId) : fs.existsSync(f)) continue;
    try { fs.mkdirSync(`${out}/${s.shotId}.lock`); } catch { continue; } // another worker has this shot
    comp ??= await selectComposition({ serveUrl: B, id: `Night${p}`, inputProps, browserExecutable, chromiumOptions }); const t = Date.now(), tmp = f.replace(".mp4", ".part.mp4");
    for (let k = 0; ; k++) try { await renderMedia({ composition: comp, serveUrl: B, codec: "h264", muted: true, crf: 14, frameRange: [s.startFrame, s.endFrame - 1], concurrency: 1, inputProps, outputLocation: tmp, browserExecutable, chromiumOptions, timeoutInMilliseconds: 120000, logLevel: "error" }); break; } catch (e) { console.log("retry", s.shotId, String(e.message).slice(0, 200)); if (k > 1) throw e; }
    fs.renameSync(tmp, f); fs.rmdirSync(`${out}/${s.shotId}.lock`); const n = s.endFrame - s.startFrame; console.log(new Date().toISOString().slice(11, 19), s.shotId, n, "frames", ((Date.now() - t) / 1000 / n).toFixed(2), "s/frame"); } }
console.log("ALL DONE");
