// node still.mjs bundle <new folder> | BUNDLE=<folder> node still.mjs <scale> sid[:frac,frac] ...
import path from "node:path"; import fs from "node:fs";
import { createRequire } from "node:module"; const R = createRequire(process.cwd() + "/x.js");
const { renderStill, selectComposition, openBrowser } = R("@remotion/renderer");
if (process.argv[2] === "bundle") { const { bundle } = R("@remotion/bundler"); const out = path.resolve(process.argv[3]); if (fs.existsSync(out)) throw new Error("choose a new folder"); await bundle({ entryPoint: path.resolve("src/index.ts"), outDir: out, publicDir: path.resolve("public"), symlinkPublicDir: true }); console.log("bundled", fs.readdirSync(out).join(" "), "public link:", fs.lstatSync(out + "/public").isSymbolicLink()); process.exit(0); }
const B = path.resolve(process.env.BUNDLE);
const scale = +process.argv[2], exe = process.env.CHROME_PATH, chromiumOptions = { gl: "swangle" }; fs.mkdirSync("out/board", { recursive: true });
const plans = [1, 2, 3].map((p) => JSON.parse(fs.readFileSync(`public/mc-preview/night/part${p}/plan.json`)));
const br = await openBrowser("chrome", { browserExecutable: exe, chromiumOptions });
for (const a of process.argv.slice(3)) { const [sid, fr] = a.split(":"); const p = plans.findIndex((x) => x.shots.some((s) => s.shotId === sid)), s = plans[p].shots.find((x) => x.shotId === sid);
  const inputProps = { base: `mc-preview/night/part${p + 1}`, only: [sid], tail: 0, plan: null, direction: null, outFps: null }, t0 = Date.now();
  const composition = await selectComposition({ serveUrl: B, id: `Night${p + 1}`, inputProps, puppeteerInstance: br, chromiumOptions });
  for (const [i, u] of (fr ?? ".12,.9").split(",").entries()) await renderStill({ composition, serveUrl: B, frame: Math.min(s.endFrame - 1, Math.round(s.startFrame + (s.endFrame - s.startFrame) * +u)), output: `out/board/${sid}_${i}.png`, scale, inputProps, puppeteerInstance: br, chromiumOptions, timeoutInMilliseconds: 90000, onBrowserLog: (l) => { if (l.type === "error" && !/404/.test(l.text)) console.log(sid, l.text.slice(0, 300)); } }).catch((e) => console.log("FAIL", sid, String(e.message).slice(0, 400)));
  console.log(sid, ((Date.now() - t0) / 1000).toFixed(1) + "s"); }
process.exit(0);
