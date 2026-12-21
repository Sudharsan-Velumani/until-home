// In-browser photo model (DINOv2 ViT-S/14 + heads, int8 ONNX, ~21 MB, cached by the browser).
// Outputs: 384-d L2-normalised embedding (duplicate search), appeal (Pawpularity scale 1-100),
// 12 composition flags, P(cat). Preprocessing matches training: shorter side 224, centre crop.
import { phashImage } from "./phash.js?v=0c70a70a";

const ORT_URL = new URL("../vendor/ort/ort.wasm.min.mjs", import.meta.url).href;
export const FLAGS = ["Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory", "Group", "Collage",
  "Human", "Occlusion", "Info", "Blur"];
let sessionPromise = null;

export function loadPhotoModel(onStatus = () => {}) {
  if (!sessionPromise) sessionPromise = (async () => {
    onStatus("Loading the photo model (21 MB, once)...");
    const ort = await import(ORT_URL);
    ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, navigator.hardwareConcurrency || 1) : 1;
    ort.env.wasm.wasmPaths = ORT_URL.replace(/[^/]+$/, "");
    const s = await ort.InferenceSession.create(new URL("../models/photo_int8.onnx?v=29e061d2", import.meta.url).href,
      { executionProviders: ["wasm"], graphOptimizationLevel: "all" });
    onStatus("Photo model ready");
    return { ort, s };
  })();
  return sessionPromise;
}

function toTensorData(img) {
  const w = img.naturalWidth || img.width, h = img.naturalHeight || img.height, S = 224;
  const sc = S / Math.min(w, h), rw = Math.max(S, Math.round(w * sc)), rh = Math.max(S, Math.round(h * sc));
  const cv = document.createElement("canvas");
  cv.width = S; cv.height = S;
  const ctx = cv.getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, -Math.floor((rw - S) / 2), -Math.floor((rh - S) / 2), rw, rh);
  const px = ctx.getImageData(0, 0, S, S).data, out = new Float32Array(S * S * 3);
  for (let i = 0, j = 0; i < px.length; i += 4) { out[j++] = px[i]; out[j++] = px[i + 1]; out[j++] = px[i + 2]; }
  return out;
}

/** Analyse one loaded <img>. Returns {embedding, appeal, flags{}, pCat, phash, ms, width, height}. */
export async function analysePhoto(img) {
  const { ort, s } = await loadPhotoModel();
  const t = performance.now();
  const x = new ort.Tensor("float32", toTensorData(img), [1, 224, 224, 3]);
  const o = await s.run({ image: x });
  const flags = {};
  FLAGS.forEach((f, i) => { flags[f] = o.flags.data[i]; });
  return {
    embedding: Array.from(o.embedding.data), appeal: o.appeal.data[0], flags, pCat: o.cat.data[0],
    phash: phashImage(img), ms: Math.round(performance.now() - t),
    width: img.naturalWidth, height: img.naturalHeight,
  };
}

/** Plain-language tips, using only flags with validated AUC >= 0.85 (see notebook). */
export function photoTips(a, species) {
  const tips = [], f = a.flags;
  if (f.Blur > 0.5) tips.push({ level: "fix", key: "blur", text: "Looks blurry. Retake in good light and hold still." });
  if (f.Collage > 0.5) tips.push({ level: "fix", key: "collage", text: "Collages get fewer views. Use one clear photo as the cover." });
  if (f.Info > 0.5) tips.push({ level: "fix", key: "info", text: "Text or a poster in the photo. Put details in the description instead." });
  if (f.Face < 0.5) tips.push({ level: "fix", key: "face", text: "The face isn't clearly visible. Show the face, eyes towards the camera." });
  if (f.Near < 0.5) tips.push({ level: "tip", key: "near", text: "Get closer so the animal fills most of the frame." });
  if (f.Occlusion > 0.5) tips.push({ level: "tip", key: "occl", text: "Something blocks the view (bars, hands). Try an unobstructed shot." });
  if (f.Human > 0.5) tips.push({ level: "info", key: "human", text: "A person is in the photo; fine, but keep the animal the focus." });
  if (f.Group > 0.5) tips.push({ level: "info", key: "group", text: "Several animals in one photo; add a solo photo of each." });
  const sp = a.pCat > 0.5 ? "cat" : "dog", conf = Math.max(a.pCat, 1 - a.pCat);
  if (species && conf > 0.9 && sp !== species)
    tips.push({ level: "fix", key: "species", sp, species, text: `This looks like a ${sp}, but the listing says ${species}. Check the photo.` });
  if (!tips.some(t => t.level === "fix")) tips.unshift({ level: "good", key: "good", text: "Good cover photo." });
  return tips;
}

export function cosine(a, b) { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; }
export const EMBED_MATCH = 0.85;   // pair FPR 5e-6 on unrelated PetFinder photos; catches crops/mirrors/borders
