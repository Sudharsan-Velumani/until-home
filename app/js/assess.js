// Ties the models together: photo analysis -> wait prediction -> care budget -> need score.
import { predictProba, expectedCareDays } from "./waitmodel.js?v=eba9fe4b";
import { encode } from "./features.js?v=7bc72ef5";
import { careBudget } from "./budget.js?v=32b1b41b";
import { analysePhoto } from "./photo.js?v=6b2d1d48";

let waitModel = null, labels = null;
export async function loadWaitModel() {
  if (!waitModel) {
    const [m, l] = await Promise.all([
      fetch(new URL("../models/wait_model.json?v=34535ee0", import.meta.url)).then(r => r.json()),
      fetch(new URL("../models/labels.json?v=ea49115f", import.meta.url)).then(r => r.json())]);
    waitModel = m; labels = l;
  }
  return { waitModel, labels };
}
export const getLabels = () => labels;

/** Wait prediction for a listing. appeal: cover-photo appeal from the photo model, or null (no photo). */
export async function predictWait(pet, rescuerListings, appeal) {
  const { waitModel } = await loadWaitModel();
  const form = { ...pet, ageMonths: pet.ageMonths, description: pet.story || "", photos: pet.photos || 0,
    rescuerListings, extra: { photo_appeal: appeal ?? null } };
  const p = predictProba(waitModel, encode(form, waitModel.features));
  return { p, pLong: p[4], careDays: expectedCareDays(p), likely: likelyText(p), likelyIdx: likelyIdx(p) };
}

function likelyIdx(p) { let c = 0; for (let i = 0; i < 5; i++) { c += p[i]; if (c >= 0.5) return i; } return 4; }
function likelyText(p) {
  const cum = [], names = ["the same day", "within a week", "within a month", "within 3 months", "more than 100 days"];
  p.reduce((s, v, i) => (cum[i] = s + v), 0);
  const median = cum.findIndex(c => c >= 0.5);
  return names[median];
}

let demoAn = null;
/** Photo analyses of the demo animals, precomputed in the browser (tests_local/precompute.html), so visitors who only
 *  browse or donate never download the 19 MB photo model. In production these are stored when a campaign is created. */
export async function demoAnalysis(id) {
  if (!demoAn) demoAn = await fetch(new URL("../models/demo_analysis.json?v=106e9e86", import.meta.url)).then(r => r.json()).catch(() => ({}));
  const d = demoAn[id];
  if (!d) return null;
  const q = new Int8Array(Uint8Array.from(atob(d.emb), ch => ch.charCodeAt(0)).buffer);
  const e = Array.from(q, v => v * d.embScale), n = Math.hypot(...e);
  return { appeal: d.appeal, pCat: d.pCat, phash: d.phash, flags: d.flags, embedding: e.map(v => v / n) };
}

/** Full assessment of a campaign; caches photo analysis on the object. */
export async function assess(c, rescuerListings, imgEl) {
  if (!c.analysis && c.demo) c.analysis = await demoAnalysis(c.id);
  if (!c.analysis && imgEl) c.analysis = await analysePhoto(imgEl);
  const appeal = c.analysis ? c.analysis.appeal : null;
  const wait = await predictWait(c, rescuerListings, appeal);
  const budget = careBudget(c, wait.careDays);
  return { wait, budget, appeal };
}

/** Need score used to rank animals and to steer sponsor matching: long-stay risk x unfunded share. */
export function needScore(pLong, raisedAmount, goal) {
  const unfunded = Math.max(0, 1 - raisedAmount / Math.max(1, goal));
  return pLong * (0.25 + 0.75 * unfunded);
}

/** How many of 14,993 PetFinder listings had a lower long-stay probability (for "riskier than X%"). */
export function riskPercentile(pLong, cuts = [0.071,0.102,0.135,0.176,0.226,0.29,0.368,0.466,0.587]) {
  let k = 0; while (k < cuts.length && pLong > cuts[k]) k++;
  return k * 10;   // cuts = out-of-fold decile edges of P(100+ days), printed by the competition notebook (risk_decile_edges)
}
