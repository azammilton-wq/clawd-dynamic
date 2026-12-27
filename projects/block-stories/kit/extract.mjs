// BUNDLE=<dir> CHROME_PATH=<exe> node extract.mjs <out dir> <base> <first> <last> [pages] [every] [sid,sid] : record frames for blockfast
import path from "node:path"; import fs from "node:fs"; import http from "node:http"; import { createRequire } from "node:module";
const R = createRequire(process.cwd() + "/x.js"), { renderFrames, selectComposition } = R("@remotion/renderer");
const [out, base, a, b, pages = "4", every = "1", only] = process.argv.slice(2), O = path.resolve(out), have = new Set(), log = new Set(); fs.mkdirSync(O + "/blob", { recursive: true }); fs.mkdirSync(O + "/frame", { recursive: true });
for (const f of fs.readdirSync(O + "/blob")) have.add(f);
const layers = {};
const srv = http.createServer((q, r) => { const c = []; q.on("data", (d) => c.push(d)); q.on("end", () => { r.setHeader("Access-Control-Allow-Origin", "*"); r.setHeader("Access-Control-Allow-Headers", "*"); r.end("ok"); if (q.method !== "POST") return; const [, k, x, y] = q.url.split("/"), d = Buffer.concat(c);
  if (k === "blob") { if (/^[a-z0-9]+$/.test(x) && !have.has(x)) { have.add(x); fs.writeFileSync(`${O}/blob/${x}.tmp`, d); fs.renameSync(`${O}/blob/${x}.tmp`, `${O}/blob/${x}`); } } else (layers[+x] ??= {})[y] = d; }); });
await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
const inputProps = { base, only: only ? only.split(",") : null, tail: 0, plan: null, direction: null, outFps: null, tap: `http://127.0.0.1:${srv.address().port}` };
const o = { serveUrl: path.resolve(process.env.BUNDLE), inputProps, browserExecutable: process.env.CHROME_PATH, chromiumOptions: { gl: "swangle" } }, t0 = Date.now();
const say = (l) => { if (l.type === "error" && !/404/.test(l.text)) log.add(l.text.slice(0, 400)); };
const composition = await selectComposition({ ...o, id: "Night1" }), last = Math.min(+b, composition.durationInFrames - 1);
await renderFrames({ ...o, composition, frameRange: [+a, last], everyNthFrame: +every, concurrency: +pages, imageFormat: "none", outputDir: null, onStart: () => 0, muted: true, timeoutInMilliseconds: 120000, onFrameUpdate: () => 0, onBrowserLog: say }).catch((e) => { console.log("FAILED", String(e.message).slice(0, 900)); for (const l of log) console.log("LOG", l); process.exit(1); });
for (const f in layers) { if (+f < +a || +f > last || (+f - +a) % +every) continue; const s = Object.keys(layers[f]).sort(); const p = `${O}/frame/${String(f).padStart(5, "0")}.json`; fs.writeFileSync(p + ".tmp", "[" + s.map((k) => layers[f][k].toString()).join(",") + "]"); fs.renameSync(p + ".tmp", p); }
console.log(`recorded ${Object.keys(layers).length} frames in ${((Date.now() - t0) / 1000).toFixed(1)}s`); for (const l of log) console.log("LOG", l); process.exit(0);
