// Write-up screenshots of interactive states, without the video overlays. Uses the installed Chrome over the
// DevTools protocol (Node's built-in WebSocket; nothing to install).
// usage: node tools/shots.mjs <chrome.exe> <site url> <out dir> <photos dir>
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const [chrome, SITE, OUT, PHOTOS] = process.argv.slice(2);
mkdirSync(OUT, { recursive: true });
const port = 9333, prof = resolve(OUT, "../.chrome-shots-profile");
const proc = spawn(chrome, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, "--hide-scrollbars",
  "--window-size=1440,900", "--force-device-scale-factor=1", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let targets;
for (let i = 0; i < 50; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); break; } catch { await sleep(200); } }
const ws = new WebSocket(targets.find(t => t.type === "page").webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener("open", r));
let id = 0; const pending = new Map();
ws.addEventListener("message", e => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async expr => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error(expr.slice(0, 80) + " -> " + JSON.stringify(r.result.exceptionDetails).slice(0, 300)); return r.result?.result?.value; };
const until = async (expr, ms = 90000) => { const t0 = Date.now(); while (!(await js(expr))) { if (Date.now() - t0 > ms) throw new Error("timeout: " + expr); await sleep(250); } };
const shot = async (name, sel = null) => {
  await sleep(500);
  let clip;
  if (sel) { const r = await js(`(() => { const r = document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return {x: r.x + scrollX, y: r.y + scrollY, w: r.width, h: r.height}; })()`);
    clip = { x: Math.max(0, r.x - 16), y: Math.max(0, r.y - 16), width: r.w + 32, height: r.h + 32, scale: 1 }; }
  const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: !!sel, ...(clip ? { clip } : {}) });
  writeFileSync(resolve(OUT, name + ".png"), Buffer.from(r.result.data, "base64")); console.log("saved", name);
};
const setFiles = async (files) => {
  const doc = await send("DOM.getDocument", {});
  const q = await send("DOM.querySelector", { nodeId: doc.result.root.nodeId, selector: "#files" });
  await send("DOM.setFileInputFiles", { nodeId: q.result.nodeId, files: files.map(f => resolve(PHOTOS, f)) });
};

await send("Page.enable"); await send("Runtime.enable"); await send("DOM.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
await send("Page.navigate", { url: SITE }); await sleep(2500);
await js("localStorage.clear(); localStorage.setItem('untilhome.lang','en'); location.reload()"); await sleep(3000);
await until("document.querySelectorAll('.pet-card').length >= 15");

// checkout with the sponsor match
await js("location.hash = '#/pet/tompok'"); await until("!!document.querySelector('#cal')");
await js("[...document.querySelectorAll('#cal button:not([disabled])')].slice(0, 3).forEach(b => b.click()); document.getElementById('giveDays').click()");
await until("!!document.querySelector('#pay')"); await shot("checkout", "#modal .box");
await js("document.getElementById('pay').click()"); await until("!!document.querySelector('#done')");
await js("document.getElementById('done').click()"); await sleep(800);

// rescuer wizard: blurry + good photo, fee charged
await js("location.hash = '#/new'"); await until("/ready/i.test(document.getElementById('mstatus')?.textContent || '')", 180000);
await js("const f0 = document.getElementById('form'); f0.type.value = 'dog'; f0.type.dispatchEvent(new Event('change'))");
await setFiles(["coklat_blurry.jpg", "coklat_good.jpg"]);
await until("document.querySelectorAll('#thumbs .tips').length >= 2");
await js("const f = document.getElementById('form'); f.name.value = 'Coklat'; f.fee.value = 100; f.requestSubmit()");
await until("!!document.querySelector('#result h2')");
await js("scrollTo(0, 0)"); await shot("wizard_photos", "#thumbs");
await shot("wizard_result", "#result");

// trust check: re-used photo of an existing campaign
await setFiles(["hitam.jpg"]); await until("document.querySelectorAll('#thumbs .tips').length === 1");
await js("document.getElementById('form').requestSubmit()");
await until("/matches a photo/.test(document.getElementById('result').innerText)");
await shot("trust_hold", "#result .notice.bad");
await js("document.getElementById('publish').click()"); await sleep(800);

// staff view after a simulated card-testing attack
await js("location.hash = '#/admin'"); await until("!!document.querySelector('#attack')");
await js("document.getElementById('attack').click()"); await sleep(500);
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false });
await js("scrollTo(0, 0)"); await shot("admin");

// Malay campaign page and Chinese home page
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
await js("localStorage.setItem('untilhome.lang','ms'); location.hash = '#/pet/milo'; location.reload()"); await sleep(3000);
await until("!!document.querySelector('#cal')"); await js("scrollTo(0, 0)"); await shot("pet_ms");
await js("localStorage.setItem('untilhome.lang','zh'); location.hash = '#/'; location.reload()"); await sleep(3000);
await until("document.querySelectorAll('.pet-card').length >= 15"); await js("scrollTo(0, 0)"); await shot("home_zh");
await js("localStorage.setItem('untilhome.lang','en')");
ws.close(); proc.kill();
