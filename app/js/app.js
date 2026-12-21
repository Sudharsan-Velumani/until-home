import * as store from "./store.js?v=72d90a84";
import { assess, needScore, riskPercentile, loadWaitModel, getLabels, predictWait } from "./assess.js?v=1b71d12c";
import { analysePhoto, photoTips, loadPhotoModel, cosine, EMBED_MATCH } from "./photo.js?v=73546352";
import { hamming, PHASH_MATCH_MAX_DISTANCE } from "./phash.js?v=0c70a70a";
import { careBudget, goalCheck } from "./budget.js?v=bf25ba94";
import { give, RULES } from "./payments.js?v=4d0c89b9";
import { DEFAULTS as COST_DEFAULTS, model as costModel } from "./costs.js?v=3fcd6c0d";
import { t, itemText, LANGS, getLang, setLang } from "./i18n.js?v=343c1c14";

const view = document.getElementById("view");
const modal = document.getElementById("modal");
const esc = s => String(s ?? "").replace(/[&<>"']/g, ch => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
const rm = n => "RM" + Math.round(n).toLocaleString("en-MY");
const pct = x => Math.round(x * 100) + "%";
const rm2 = n => "RM" + n.toFixed(2);
const BCOL = ["#15803d", "#65a30d", "#ca8a04", "#ea580c", "#b91c1c"];

// ---------- helpers ------------------------------------------------------------------------
function loadImg(src) {
  return new Promise((res, rej) => { const i = new Image(); i.crossOrigin = "anonymous"; i.onload = () => res(i); i.onerror = rej; i.src = src; });
}
const photoHtml = (c, cls = "photo") => c.photoData || c.photo
  ? `<img class="${cls}" src="${esc(c.photoData || c.photo)}" alt="Photo of ${esc(c.name)}" onerror="this.outerHTML='<div class=&quot;${cls} placeholder&quot;>${c.type === "cat" ? "🐱" : "🐶"}</div>'">`
  : `<div class="${cls} placeholder">${c.type === "cat" ? "🐱" : "🐶"}</div>`;

async function ensureAssessed(c) {
  if (c._a) return c._a;
  let img = null;
  if (!c.analysis && !c.demo) try { if (c.photoData || c.photo) img = await loadImg(c.photoData || c.photo); } catch { img = null; }
  const r = store.rescuer(c.rescuer);
  try { c._a = await assess(c, r ? r.listings : 1, img); }
  catch (e) { console.warn("photo model unavailable, predicting without photo", e); c._a = await assess(c, r ? r.listings : 1, null); }
  c.pLong = c._a.wait.pLong;
  c.goal = c.goal || c._a.budget.total;
  return c._a;
}

function distBar(p) {
  const B = t("buckets");
  return `<div class="dist" role="img" aria-label="${B.map((b, i) => `${b} ${pct(p[i])}`).join(", ")}">
    ${p.map((v, i) => `<span style="width:${v * 100}%;background:${BCOL[i]}">${v > 0.09 ? pct(v) : ""}</span>`).join("")}</div>
    <div class="legend">${B.map((b, i) => `<span><i style="background:${BCOL[i]}"></i>${b}</span>`).join("")}</div>`;
}

function setActive() {
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("active", location.hash.startsWith(a.getAttribute("href")) && a.getAttribute("href") !== "#/" || (a.getAttribute("href") === "#/" && (location.hash === "#/" || location.hash === "" || location.hash.startsWith("#/pet")))));
}

function applyStatic() {
  document.documentElement.lang = getLang();
  document.querySelectorAll("[data-i18n]").forEach(el => { el.textContent = t(el.dataset.i18n); });
  const sel = document.getElementById("lang");
  if (sel && !sel.options.length) {
    sel.innerHTML = LANGS.map(([k, n]) => `<option value="${k}">${n}</option>`).join("");
    sel.onchange = () => { setLang(sel.value); applyStatic(); route(); };
  }
  if (sel) sel.value = getLang();
}
const species = c => t(c.type === "cat" ? "cat" : "dog");
const yn = v => t(v === "yes" ? "yes" : v === "unsure" ? "unsure" : "no");

// ---------- home -----------------------------------------------------------------------------
async function home() {
  const db = store.load(), sp = db.sponsors[0];
  view.innerHTML = `<h1>${t("home.h1")}</h1>
    <p class="muted">${t("home.lead")}</p>
    <div class="match">🤝 ${t("home.match", { sp: esc(sp.name), left: rm(sp.pool - sp.used), pool: rm(sp.pool) })} <span class="small">${t("invented")}</span></div>
    <div class="grid" id="cards"><p class="muted">${t("loading")}</p></div>`;
  const cs = store.campaigns().filter(c => c.status !== "hidden");
  for (const c of cs) await ensureAssessed(c);
  cs.sort((a, b) => (b.status === "live") - (a.status === "live") || needScore(b.pLong, store.raised(b), b.goal) - needScore(a.pLong, store.raised(a), a.goal));
  document.getElementById("cards").innerHTML = cs.map(c => {
    const raised = store.raised(c), share = Math.min(1, raised / c.goal);
    const badge = c.status === "adopted" ? `<span class="pill ok">${t("badge.adopted")}</span>` : c.status === "review" ? `<span class="pill warn">${t("badge.review")}</span>`
      : c.pLong >= 0.4 ? `<span class="pill bad">${t("badge.long")}</span>` : `<span class="pill">${t("badge.waiting")}</span>`;
    return `<a class="card pet-card" href="#/pet/${esc(c.id)}">${photoHtml(c)}
      <div class="body"><div class="row" style="justify-content:space-between"><b>${esc(c.name)}</b>${badge}</div>
      <div class="small muted">${species(c)} · ${t("months", { n: c.ageMonths })} · ${t("waitingDays", { n: store.daysWaiting(c) })}</div>
      <div class="bar"><span style="width:${share * 100}%"></span></div>
      <div class="small">${t("ofBudget", { raised: rm(raised), goal: rm(c.goal) })}</div></div></a>`;
  }).join("");
}

// ---------- campaign page ----------------------------------------------------------------------
async function petPage(id) {
  const c = store.campaign(id);
  if (!c) { view.innerHTML = `<p>Campaign not found. <a href="#/">Back</a></p>`; return; }
  view.innerHTML = `<p class="muted">${t("loading")}</p>`;
  const a = await ensureAssessed(c), r = store.rescuer(c.rescuer) || { name: "Rescuer" };
  const raised = store.raised(c), share = Math.min(1, raised / c.goal), w = a.wait, nm = esc(c.name);
  const today = new Date(); const days = [...Array(28)].map((_, i) => { const d = new Date(today); d.setDate(d.getDate() + i); return d.toISOString().slice(0, 10); });
  const perDay = a.budget.perDay;
  view.innerHTML = `<div class="hero">
    <div>${photoHtml(c)}
      <div class="facts">${[species(c), t("months", { n: c.ageMonths }), t(c.gender === 2 ? "female" : "male"),
        t("vacc", { v: yn(c.vaccinated) }), t("dew", { v: yn(c.dewormed) }), t("ster", { v: yn(c.sterilised) })].map(f => `<span class="pill">${esc(f)}</span>`).join("")}</div>
      <p>${esc(c.story)}</p>
      <p class="small muted">${t("listedBy", { name: esc(r.name) })} ${r.verified ? t("verified") : ""}. ${t("funds")}</p>
    </div>
    <div>
      <h1>${nm} ${c.status === "adopted" ? `<span class="pill ok">${t("badge.adopted")}</span>` : ""}</h1>
      <div class="row"><div><div class="stat">${store.daysWaiting(c)}</div><div class="small muted">${t("daysWaiting")}</div></div>
        <div style="margin-left:1.5rem"><div class="stat">${rm(raised)}</div><div class="small muted">${t("ofRaised", { goal: rm(c.goal) })}</div></div></div>
      <div class="bar"><span style="width:${share * 100}%"></span></div>
      ${c.status === "review" ? `<div class="notice warn">${t("inReview")}</div>` : ""}
      <h2>${t("howLong", { name: nm })}</h2>
      ${distBar(w.p)}
      <p class="small">${t("likelyLine", { likely: t("likely")[w.likelyIdx], p: pct(w.pLong), pc: riskPercentile(w.pLong) })}
        ${a.appeal ? t("appeal", { n: Math.round(a.appeal) }) : ""} <a href="#/how">${t("howLink")}</a></p>
      ${c.pLong >= 0.3 ? `<div class="match small">${t("doubled", { name: nm })}</div>` : ""}
      <h2>${t("budgetH", { name: nm })}</h2>
      <table class="items">${a.budget.items.map(it => {
        const funded = c.fundedItems.includes(it.key) || (it.key === "care" && share >= 1), tx = itemText(it, rm2);
        return `<tr><td>${esc(tx.label)}<div class="small muted">${esc(tx.note)}</div></td><td class="amt">${rm(it.amount)}</td>
          <td>${it.oneTime ? (funded ? `<span class="pill ok">${t("funded")}</span>` : `<button class="btn small" data-item="${it.key}" data-amt="${it.amount}" ${c.status !== "live" ? "disabled" : ""}>${t("fund")}</button>`) : ""}</td></tr>`;
      }).join("")}<tr><td><b>${t("total")}</b></td><td class="amt">${rm(a.budget.total)}</td><td></td></tr></table>
      <h2>${t("feed", { name: nm, amt: rm2(perDay) })}</h2>
      <div class="cal" id="cal">${days.map(d => `<button data-day="${d}" class="${c.claimedDays.includes(d) ? "claimed" : ""}" ${c.claimedDays.includes(d) || c.status !== "live" ? "disabled" : ""}
        aria-label="${d}">${c.claimedDays.includes(d) ? "🐾" : +d.slice(8)}</button>`).join("")}</div>
      <div class="row" style="margin-top:.7rem">
        <button class="btn" id="giveDays" disabled>${t("sponsorSel")}</button>
        <button class="btn secondary" id="giveAny" ${c.status !== "live" ? "disabled" : ""}>${t("giveAny")}</button>
      </div>
      <p class="small muted">${t("giftsSoFar", { n: c.gifts.length, name: nm })}</p>
    </div></div>`;
  const sel = new Set();
  view.querySelectorAll("#cal button:not([disabled])").forEach(b => b.onclick = () => {
    sel.has(b.dataset.day) ? sel.delete(b.dataset.day) : sel.add(b.dataset.day);
    b.classList.toggle("sel"); const btn = document.getElementById("giveDays");
    btn.disabled = !sel.size; btn.textContent = sel.size ? t("sponsorN", { n: sel.size, amt: rm(sel.size * perDay) }) : t("sponsorSel");
  });
  document.getElementById("giveDays").onclick = () => checkout(c, { amount: Math.max(RULES.minAmount, Math.round(sel.size * perDay)), kind: "day", days: [...sel] });
  document.getElementById("giveAny").onclick = () => checkout(c, { amount: 30, kind: "general" });
  view.querySelectorAll("[data-item]").forEach(b => b.onclick = () => checkout(c, { amount: +b.dataset.amt, kind: "item", itemKey: b.dataset.item }));
}

function checkout(c, { amount, kind, days = [], itemKey = null }) {
  const fixed = kind !== "general", nm = esc(c.name);
  let amt = amount, tipPct = 0.05, monthly = false;
  const render = (msg = "") => {
    const tip = Math.round(amt * tipPct * 100) / 100, matched = c.pLong >= 0.3 ? amt : 0;
    modal.innerHTML = `<div class="box" role="dialog" aria-modal="true" aria-labelledby="ckt">
      <h2 id="ckt" style="margin-top:0">${t("support", { name: nm })}</h2>
      <p class="small">${kind === "day" ? t("kindDay", { n: days.length }) : kind === "item" ? t("kindItem") : t("kindGeneral")}</p>
      ${fixed ? `<div class="stat">${rm(amt)}</div>` : `<div class="row amounts">${[10, 30, 50, 100].map(v => `<button class="btn secondary small ${v === amt ? "sel" : ""}" data-v="${v}">${rm(v)}</button>`).join("")}
        <input type="number" min="${RULES.minAmount}" value="${amt}" id="amtIn" aria-label="${t("amountAria")}" style="width:90px"></div>
        <label class="small"><input type="checkbox" id="monthly" ${monthly ? "checked" : ""}> ${t("monthly", { name: nm })}</label>`}
      ${matched ? `<div class="notice ok">${t("matched", { name: nm, amt: rm(amt + matched) })}</div>` : ""}
      <label class="small">${t("tip")}
        <select id="tip">${[0, 0.05, 0.1, 0.15].map(x => `<option value="${x}" ${x === tipPct ? "selected" : ""}>${x ? pct(x) + " (" + rm(Math.round(amt * x)) + ")" : t("noTip")}</option>`).join("")}</select></label>
      ${msg}
      <div class="row" style="margin-top:.8rem">
        <button class="btn" id="pay">${t("pay", { amt: rm(amt + tip) })}</button>
        <button class="btn secondary" id="cancel">${t("cancel")}</button></div>
      <p class="small muted">${t("simulated")}</p></div>`;
    modal.hidden = false;
    modal.querySelectorAll("[data-v]").forEach(b => b.onclick = () => { amt = +b.dataset.v; render(); });
    const ai = document.getElementById("amtIn"); if (ai) ai.onchange = () => { amt = Math.max(0, +ai.value || 0); render(); };
    const mo = document.getElementById("monthly"); if (mo) mo.onchange = () => { monthly = mo.checked; };
    document.getElementById("tip").onchange = e => { tipPct = +e.target.value; render(); };
    document.getElementById("cancel").onclick = () => { modal.hidden = true; };
    document.getElementById("pay").onclick = () => {
      const res = give({ campaignId: c.id, amount: amt, tip, kind, itemKey, days, monthly });
      if (!res.ok) { render(`<div class="notice bad">${esc(res.reason)}</div>`); return; }
      modal.innerHTML = `<div class="box"><h2 style="margin-top:0">${t("thanks")}</h2>
        <p>${t("received", { name: nm, amt: rm(res.gift.amount + res.gift.matched) })}${res.gift.matched ? t("inclMatch") : ""}.
        ${monthly ? t("monthlyStops", { name: nm }) : ""}</p>
        <p class="small muted">${t("update", { name: nm })}</p>
        <button class="btn" id="done">${t("done")}</button></div>`;
      document.getElementById("done").onclick = () => { modal.hidden = true; route(); };
    };
  };
  render();
}

// ---------- create campaign wizard -----------------------------------------------------------
async function newCampaign() {
  const { labels } = await loadWaitModel();
  const st = { photos: [], step: 1 };
  view.innerHTML = `<h1>Start a care campaign</h1>
    <p class="muted">For rescuers: add photos and the listing details. Everything is analysed in your browser.</p>
    <div class="steps"><span class="on">1 Photos</span><span>2 Details</span><span>3 Prediction &amp; budget</span><span>4 Trust check</span></div>
    <div class="drop"><p><b>Add 1-5 photos</b> of the animal</p><input type="file" id="files" accept="image/*" multiple aria-label="Choose photos">
      <p class="small muted" id="mstatus">The photo model (21 MB) loads once and is cached.</p></div>
    <div class="thumbs" id="thumbs"></div>
    <form class="listing" id="form" style="margin-top:1.2rem">
      <label>Name<input name="name" required value=""></label>
      <label>Species<select name="type"><option value="cat">Cat</option><option value="dog">Dog</option></select></label>
      <label>Age (months)<input name="ageMonths" type="number" min="0" max="240" value="6" required></label>
      <label>Sex<select name="gender"><option value="1">Male</option><option value="2">Female</option><option value="3">Group (mixed)</option></select></label>
      <label>Breed<select name="breed1"></select></label>
      <label>Main colour<select name="color1">${labels.colors.map(([i, n]) => `<option value="${i}">${n}</option>`).join("")}</select></label>
      <label>Size when grown<select name="size"><option value="1">Small</option><option value="2" selected>Medium</option><option value="3">Large</option><option value="4">Extra large</option></select></label>
      <label>Fur<select name="fur"><option value="1">Short</option><option value="2">Medium</option><option value="3">Long</option></select></label>
      ${["vaccinated", "dewormed", "sterilised"].map(k => `<label>${k[0].toUpperCase() + k.slice(1)}<select name="${k}"><option value="no">No</option><option value="yes">Yes</option><option value="unsure">Not sure</option></select></label>`).join("")}
      <label>Health<select name="health"><option value="healthy">Healthy</option><option value="minor">Minor injury</option><option value="serious">Serious injury</option></select></label>
      <label>How many animals in this listing<input name="quantity" type="number" min="1" max="20" value="1"></label>
      <label>Adoption fee (RM)<input name="fee" type="number" min="0" value="0"></label>
      <label>State<select name="state">${labels.states.map(([i, n]) => `<option value="${i}" ${n === "Selangor" ? "selected" : ""}>${n}</option>`).join("")}</select></label>
      <label>Your listings on PetFinder.my so far<input name="rescuerListings" type="number" min="1" value="1"></label>
      <label class="wide">Description<textarea name="story" rows="4" placeholder="Where you found them, personality, health, what they need"></textarea></label>
      <label class="wide">Fundraising goal (RM, optional: leave empty to use the estimate)<input name="goal" type="number" min="0"></label>
      <label class="wide"><span><input type="checkbox" name="vetQuote"> I can upload a vet quote for the goal (simulated)</span></label>
      <div class="wide"><button class="btn" type="submit">Predict wait and build the budget</button></div>
    </form>
    <div id="result"></div>`;
  const form = document.getElementById("form");
  const setBreeds = () => { const t = form.type.value; form.breed1.innerHTML = labels.breeds[t].map(([i, n]) => `<option value="${i}" ${(t === "cat" ? i === 266 : i === 307) ? "selected" : ""}>${n}</option>`).join("") + (t === "dog" ? "" : ""); };
  if (!labels.breeds.dog.some(b => b[0] === 307)) labels.breeds.dog.unshift([307, "Mixed Breed"]);
  setBreeds(); form.type.onchange = setBreeds;
  loadPhotoModel(m => { document.getElementById("mstatus").textContent = m; }).catch(() => { document.getElementById("mstatus").textContent = "Photo model unavailable; predictions will run without the photo."; });

  document.getElementById("files").onchange = async e => {
    const files = [...e.target.files].slice(0, 5);
    st.photos = [];
    const th = document.getElementById("thumbs"); th.innerHTML = files.map((_, i) => `<div class="card" id="ph${i}"><div class="photo placeholder">⏳</div><div class="body small">Analysing...</div></div>`).join("");
    for (const [i, f] of files.entries()) {
      const url = await new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.readAsDataURL(f); });
      const img = await loadImg(url);
      let an = null; try { an = await analysePhoto(img); } catch (err) { console.warn(err); }
      st.photos.push({ url: shrink(img), an });
    }
    renderThumbs();
  };
  function shrink(img) { const s = Math.min(1, 640 / Math.max(img.naturalWidth, img.naturalHeight)); const cv = document.createElement("canvas"); cv.width = img.naturalWidth * s; cv.height = img.naturalHeight * s; cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height); return cv.toDataURL("image/jpeg", 0.85); }
  function renderThumbs() {
    const best = st.photos.reduce((bi, p, i, arr) => (p.an && (!arr[bi].an || p.an.appeal - (p.an.flags.Blur > .5 ? 15 : 0) > arr[bi].an.appeal - (arr[bi].an.flags.Blur > .5 ? 15 : 0)) ? i : bi), 0);
    st.cover = best;
    document.getElementById("thumbs").innerHTML = st.photos.map((p, i) => `<div class="card ${i === best ? "cover" : ""}"><img class="photo" src="${p.url}" alt="Photo ${i + 1}">
      <div class="body small">${i === best ? "<b>✔ Suggested cover</b><br>" : ""}${p.an ? `Appeal ${Math.round(p.an.appeal)}/100 · ${p.an.ms} ms
      <ul class="tips" style="padding-left:1rem;margin:.3rem 0">${photoTips(p.an, form.type.value).map(t => `<li class="tip-${t.level}">${esc(t.text)}</li>`).join("")}</ul>` : "Not analysed"}</div></div>`).join("");
  }

  form.onsubmit = async e => {
    e.preventDefault();
    const fd = Object.fromEntries(new FormData(form));
    const pet = { name: fd.name.trim(), type: fd.type, ageMonths: +fd.ageMonths, gender: +fd.gender, breed1: +fd.breed1, breed2: 0,
      colors: [+fd.color1], size: +fd.size, fur: +fd.fur, vaccinated: fd.vaccinated, dewormed: fd.dewormed, sterilised: fd.sterilised,
      health: fd.health, quantity: +fd.quantity, fee: +fd.fee, state: +fd.state, photos: st.photos.length, story: fd.story };
    const cover = st.photos[st.cover], appeal = cover && cover.an ? cover.an.appeal : null;
    const w = await predictWait(pet, +fd.rescuerListings, appeal);
    const budget = careBudget(pet, w.careDays);
    const goal = +fd.goal || budget.total, gc = goalCheck(goal, budget.total, !!fd.vetQuote);
    const trust = await trustCheck(st.photos, pet.type);
    const verdict = trust.some(t => t.level === "hold") || gc.level === "hold" ? "hold" : trust.some(t => t.level === "review") || gc.level === "review" ? "review" : "ok";
    const res = document.getElementById("result");
    res.innerHTML = `<h2>Prediction for ${esc(pet.name || "this animal")}</h2>${distBar(w.p)}
      <p>Most likely adopted <b>${w.likely}</b>; chance of waiting more than 100 days <b>${pct(w.pLong)}</b>
      (higher than about ${riskPercentile(w.pLong)}% of PetFinder listings).${appeal ? ` Cover photo appeal ${Math.round(appeal)}/100.` : " No photo: adding a good photo usually shortens the wait."}</p>
      ${await whatIf(pet, +fd.rescuerListings, appeal, w.pLong)}
      <h2>Care budget</h2><table class="items">${budget.items.map(it => `<tr><td>${esc(it.label)}<div class="small muted">${esc(it.note)}</div></td><td class="amt">${rm(it.amount)}</td></tr>`).join("")}
      <tr><td><b>Estimated need</b></td><td class="amt">${rm(budget.total)}</td></tr><tr><td><b>Your goal</b></td><td class="amt">${rm(goal)}</td></tr></table>
      <div class="notice ${gc.level === "ok" ? "ok" : gc.level === "review" ? "warn" : "bad"}">${esc(gc.text)}</div>
      <h2>Trust check</h2>${trust.map(t => `<div class="notice ${t.level === "ok" ? "ok" : t.level === "review" ? "warn" : "bad"}">${esc(t.text)}</div>`).join("")}
      <button class="btn" id="publish">${verdict === "ok" ? "Publish campaign" : "Submit for review"}</button>`;
    document.getElementById("publish").onclick = () => {
      const id = (pet.name || "pet").toLowerCase().replace(/[^a-z0-9]+/g, "-") + "-" + Date.now().toString(36);
      store.addCampaign({ ...pet, id, rescuer: "r_you", createdAt: Date.now(), status: verdict === "ok" ? "live" : "review", goal,
        photoData: cover ? cover.url : null, analysis: cover ? cover.an : null, gifts: [], claimedDays: [], fundedItems: [], adoptedAt: null,
        trust: trust.filter(t => t.level !== "ok").map(t => t.text).concat(gc.level === "ok" ? [] : [gc.text]) });
      store.load().rescuers.r_you = { id: "r_you", name: "You (demo rescuer)", listings: +fd.rescuerListings, verified: false };
      store.save();
      location.hash = "#/pet/" + id;
    };
    res.scrollIntoView({ behavior: "smooth" });
  };
}

// Advice uses only what held up when comparing listings by the SAME rescuer (rescuer fixed effects,
// 9,000+ listings; see impact_analysis.py): photo appeal and having a photo at all. Longer descriptions and
// vaccination showed no reliable link with wait time within rescuers, so we do not promise it.
const EVIDENCE = { appealPer10: 7.4, appealPer10Se: 0.8, noPhoto: 10.3, noPhotoSe: 4.2, fee: 5.5, feeSe: 2.0 };
async function whatIf(pet, listings, appeal, base) {
  const out = [];
  if (appeal == null) out.push(`<li><b>Add a photo.</b> Among listings by the same rescuer, listings without a photo were
    ${EVIDENCE.noPhoto} percentage points (±${(1.96 * EVIDENCE.noPhotoSe).toFixed(0)}) more likely to wait over 100 days.</li>`);
  else if (appeal < 50) {
    const w = await predictWait(pet, listings, Math.min(100, appeal + 10));
    out.push(`<li><b>A better cover photo is the strongest lever we found.</b> Among listings by the same rescuer, each +10 points of
      photo appeal went with ${EVIDENCE.appealPer10} points (±${(1.96 * EVIDENCE.appealPer10Se).toFixed(1)}) lower risk of a 100+ day wait.
      For this listing the model gives ${pct(base)} → ${pct(w.pLong)} if the cover scored ${Math.round(Math.min(100, appeal + 10))}. Follow the photo tips above.</li>`);
  }
  if (pet.fee > 0) out.push(`<li><b>Consider waiving the fee.</b> Among listings by the same rescuer, listings that charged a fee were
    ${EVIDENCE.fee} percentage points (±${(1.96 * EVIDENCE.feeSe).toFixed(0)}) more likely to wait over 100 days.</li>`);
  out.push(`<li class="muted">Description length, vaccination and naming showed no reliable effect on wait time once we compared
    listings by the same rescuer. Vaccination still matters for the animal's health, so it stays in the care budget.</li>`);
  return `<p class="small"><b>What helps, according to past PetFinder.my listings:</b></p><ul class="small">${out.join("")}</ul>
    <p class="small muted">Observational data: these are associations after removing differences between rescuers, not guaranteed effects.</p>`;
}

async function trustCheck(photos, species) {
  const out = [];
  if (!photos.length) return [{ level: "review", text: "No photo. Campaigns need at least one photo of the animal." }];
  const others = [];
  for (const c of store.campaigns()) { try { await ensureAssessed(c); } catch {} if (c.analysis) others.push(c); }
  for (const [i, p] of photos.entries()) {
    if (!p.an) continue;
    let best = null;
    for (const c of others) {
      const d = hamming(p.an.phash, c.analysis.phash), s = cosine(p.an.embedding, c.analysis.embedding);
      if (d <= PHASH_MATCH_MAX_DISTANCE || s >= EMBED_MATCH) if (!best || s > best.s) best = { c, d, s };
    }
    if (best) out.push({ level: "hold", text: `Photo ${i + 1} matches a photo in "${best.c.name}" by another rescuer (similarity ${best.s.toFixed(2)}, hash distance ${best.d}). Held for review: reused photos are a common sign of fake rescue appeals.` });
    const conf = Math.max(p.an.pCat, 1 - p.an.pCat), sp = p.an.pCat > 0.5 ? "cat" : "dog";
    if (conf > 0.9 && sp !== species) out.push({ level: "review", text: `Photo ${i + 1} looks like a ${sp}, but the listing says ${species}.` });
  }
  if (!out.length) out.push({ level: "ok", text: `No reused photos found among ${others.length} campaigns (perceptual hash + image similarity).` });
  return out;
}

// ---------- trust & safety / admin -------------------------------------------------------------
function admin() {
  const db = store.load(), sp = db.sponsors[0];
  const flagged = db.campaigns.filter(c => c.status === "review");
  const blocked = db.events.filter(e => e.type === "attempt_blocked" || e.type === "attempt_declined").length;
  const ok = db.events.filter(e => e.type === "attempt_ok");
  view.innerHTML = `<h1>Trust &amp; safety (PetFinder.my view)</h1>
    <div class="grid">
      <div class="card"><div class="body"><div class="stat">${rm(ok.reduce((s, e) => s + e.amount, 0))}</div><div class="small muted">given in ${ok.length} gifts (+${rm(ok.reduce((s, e) => s + (e.matched || 0), 0))} matched)</div></div></div>
      <div class="card"><div class="body"><div class="stat">${rm(db.tips)}</div><div class="small muted">tips to PetFinder.my</div></div></div>
      <div class="card"><div class="body"><div class="stat">${blocked}</div><div class="small muted">payment attempts blocked or declined</div></div></div>
      <div class="card"><div class="body"><div class="stat">${rm(sp.pool - sp.used)}</div><div class="small muted">left in ${esc(sp.name)}'s match pool</div></div></div>
    </div>
    <h2>Campaigns held for review (${flagged.length})</h2>
    ${flagged.length ? flagged.map(c => `<div class="card" style="margin-bottom:.6rem"><div class="body"><b>${esc(c.name)}</b>
      ${(c.trust || []).map(t => `<div class="notice warn">${esc(t)}</div>`).join("")}
      <button class="btn small" data-approve="${esc(c.id)}">Approve</button> <button class="btn small secondary" data-reject="${esc(c.id)}">Reject</button></div></div>`).join("") : `<p class="muted">None.</p>`}
    <h2>Demo controls</h2>
    <div class="row"><button class="btn secondary" id="attack">Simulate a card-testing attack (20 x RM5)</button>
      <button class="btn secondary" id="adopt">Mark a demo animal adopted</button>
      <button class="btn secondary" id="reset">Reset demo data</button></div>
    <div id="attackOut"></div>
    <h2>Recent events</h2><div class="log">${db.events.slice(0, 40).map(e => `<div>${new Date(e.at).toLocaleTimeString()} · ${esc(e.type)} · ${e.amount != null ? rm(e.amount) : ""} ${e.reason ? "· " + esc(e.reason) : ""}</div>`).join("") || '<span class="muted">No events yet.</span>'}</div>`;
  view.querySelectorAll("[data-approve]").forEach(b => b.onclick = () => { store.campaign(b.dataset.approve).status = "live"; store.save(); admin(); });
  view.querySelectorAll("[data-reject]").forEach(b => b.onclick = () => { store.campaign(b.dataset.reject).status = "hidden"; store.save(); admin(); });
  document.getElementById("reset").onclick = () => { store.reset(); localStorage.removeItem("untilhome.device"); admin(); };
  document.getElementById("adopt").onclick = () => { const c = store.campaigns().find(x => x.status === "live"); if (c) { c.status = "adopted"; c.adoptedAt = Date.now(); store.save(); } admin(); };
  document.getElementById("attack").onclick = () => {
    const dev = "attacker_" + Date.now().toString(36); let okN = 0, blockedN = 0, declined = 0;
    for (let i = 0; i < 20; i++) {
      const r = give({ campaignId: store.campaigns()[0].id, amount: 5, device: dev, simulateDecline: i % 2 === 0 });
      if (r.ok) okN++; else if (/declined/i.test(r.reason)) declined++; else blockedN++;
    }
    document.getElementById("attackOut").innerHTML = `<div class="notice ${okN ? "warn" : "ok"}">20 attempts of RM5 from one device: ${okN} charged, ${declined} declined by the (simulated) bank, ${blockedN} blocked by our rules before reaching the bank.</div>`;
  };
}

function how() {
  view.innerHTML = `<h1>How it works</h1>
  <p>Until Home is a fundraising add-on for PetFinder.my listings. Three small models run inside the visitor's browser, so hosting is a static website and inference costs nothing.</p>
  <h2>1. Wait model</h2><p>Gradient-boosted trees trained on 14,993 PetFinder.my Adoption Prediction profiles predict the chance of each adoption-speed band from the listing fields and the cover photo's predicted appeal. Validated on rescuers the model never saw (5-fold, grouped by rescuer): AUC 0.80 for "not adopted within 100 days", quadratic weighted kappa 0.43, well calibrated.</p>
  <h2>2. Photo model</h2><p>DINOv2 ViT-S/14 (Apache-2.0) with linear heads, int8, 21 MB: predicted appeal (trained on 9,912 Pawpularity photos; RMSE 17.6 vs 20.6 for the mean), 12 photo-quality checks, cat/dog. Listings whose cover photo is in the lowest fifth of predicted appeal went unadopted after 100 days 42% of the time, against 13% for the top fifth.</p>
  <h2>3. Duplicate-photo check</h2><p>Perceptual hash plus image-embedding similarity against every campaign photo. On 72,776 PetFinder photos, 1.8% of pets shared an identical photo with another rescuer's listing. The embedding catches 97% of 10% crops and 98% of mirrored copies that the hash misses, at 5 false matches per million unrelated pairs.</p>
  <h2>Why steer the sponsor money</h2><p>In the 14,993 past listings, the 28% of animals still waiting after 100 days account for 62% of all food-and-care costs
  (about RM1,000 per listing against RM370 for animals adopted within a week). We replayed those listings with a sponsor pool worth 10% of all care budgets:
  given out in our model's order (predictions made without seeing the outcome), <b>75%</b>
  (71%-79%) of the money reached animals that really waited 100+ days, against 33% in random order and
  13% when the most appealing photos are funded first, which is where donors' attention naturally goes.</p>
  <h2>Budget</h2><p>Missing vaccination, deworming and sterilisation come from the listing's health fields; daily food and care cost x the expected days in care within the first 100 days. Prices: SPCA Selangor and government clinic fees and Malaysian pet-cost guides (see source code).</p>
  <h2>Safety</h2><p>Minimum gift RM${RULES.minAmount}, per-device attempt and decline limits (card-testing defence), sponsor matching only for animals with a predicted long wait, payouts against vet receipts, review queue for reused photos and goals far above the estimate.</p>
  <p class="small muted">Predictions describe patterns in past listings; they are not promises about any individual animal.</p>`;
}


// ---------- running costs per 1,000 users ----------------------------------------------------------------
function costs() {
  const p = Object.fromEntries(COST_DEFAULTS.map(d => [d.key, d.v]));
  view.innerHTML = `<h1>What it costs to run, per 1,000 users</h1>
    <p class="muted">Edit any value. <span class="pill ok">measured</span> comes from this app,
      <span class="pill">sourced</span> has a link, <span class="pill warn">assumption</span> is our estimate.</p>
    <div class="hero"><div><table class="items" id="cin">${COST_DEFAULTS.map(d => `<tr><td>${esc(d.label)}
        <div class="small muted"><span class="pill ${d.kind === "measured" ? "ok" : d.kind === "assumption" ? "warn" : ""}">${d.kind}</span>
        ${esc(d.note || "")} ${d.src ? `<a href="${esc(d.src)}" target="_blank" rel="noopener">source</a>` : ""}</div></td>
        <td class="amt"><input type="number" step="any" data-k="${d.key}" value="${d.v}" style="width:95px" aria-label="${esc(d.label)}"></td></tr>`).join("")}</table></div>
      <div id="cout"></div></div>`;
  const draw = () => {
    const r = costModel(p);
    document.getElementById("cout").innerHTML = `<div class="card"><div class="body">
      <h2 style="margin-top:0">Per 1,000 users a month</h2>
      <table class="items">${r.lines.map(l => `<tr><td>${esc(l.label)}</td><td class="amt">${rm2(l.rm)}</td></tr>`).join("")}
        <tr><td><b>Running cost</b></td><td class="amt">${rm2(r.cost)}</td></tr></table>
      <div class="row" style="margin-top:1rem;gap:2rem">
        <div><div class="stat">${rm(r.raised)}</div><div class="small muted">raised for animals (${r.gifts.toFixed(0)} gifts, before sponsor matching)</div></div>
        <div><div class="stat">${pct(r.costShare)}</div><div class="small muted">running cost as a share of funds raised</div></div>
        <div><div class="stat">${rm(r.tips)}</div><div class="small muted">optional tips to PetFinder.my</div></div></div>
      <p class="small">Most of the cost is payment fees and staff checking receipts, not computing. Because every model runs in the visitor's
        browser, serving 10 times more users adds no inference cost. Payment fees come out of each gift (shown at checkout).</p>
    </div></div>`;
  };
  view.querySelectorAll("[data-k]").forEach(i => i.oninput = () => { p[i.dataset.k] = +i.value || 0; draw(); });
  draw();
}

// ---------- router -----------------------------------------------------------------------------
async function route() {
  modal.hidden = true;
  const h = location.hash || "#/";
  setActive(); applyStatic();
  try {
    if (h.startsWith("#/pet/")) await petPage(decodeURIComponent(h.slice(6)));
    else if (h === "#/new") await newCampaign();
    else if (h === "#/admin") admin();
    else if (h === "#/how") how();
    else if (h === "#/costs") costs();
    else await home();
  } catch (e) { console.error(e); view.innerHTML = `<div class="notice bad">Something went wrong: ${esc(e.message)}</div>`; }
  view.focus({ preventScroll: true });
}
window.addEventListener("hashchange", route);
modal.addEventListener("click", e => { if (e.target === modal) modal.hidden = true; });
document.addEventListener("keydown", e => { if (e.key === "Escape") modal.hidden = true; });
route();
