"""Final photo model: DINOv2 ViT-S/14 + linear heads -> one ONNX file for the browser (Kaggle CPU).

Heads (trained on the saved DINOv2 features from pf-photo-b):
  appeal  : ridge on Pawpularity (1-100)
  flags   : 12 logistic heads (Pawpularity composition flags)
  cat     : logistic P(cat) vs dog, trained on adoption cover photos
ONNX graph: input "image" float32 [N,224,224,3] RGB 0-255 (resized, centre-cropped by the app)
            outputs "embedding" [N,384] (L2-normalised), "appeal" [N], "flags" [N,12], "cat" [N].
Also: int8 dynamic quantisation + parity vs PyTorch; embedding near-duplicate robustness to edits
(the same edits as photo_dups.py); cover-photo features for the wait model.
"""
import glob
import subprocess
import sys
try:
    import onnxruntime  # noqa: F401
except ImportError:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "onnxruntime", "onnx"], check=True)
import json
import os
import time

import numpy as np
import onnx
import pandas as pd
import timm
import torch
import torch.nn as nn
from PIL import Image, ImageDraw, ImageEnhance, ImageOps
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import roc_auc_score

T0 = time.time()
BB = "vit_small_patch14_dinov2.lvd142m"
FLAGS = ["Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory", "Group", "Collage",
         "Human", "Occlusion", "Info", "Blur"]
torch.set_num_threads(4)


def log(*a):
    print(f"[{time.time() - T0:7.0f}s]", *a, flush=True)


def find(pattern):
    hits = glob.glob(f"/kaggle/input/**/{pattern}", recursive=True)
    assert hits, pattern
    return hits[0]


def find_dir(name):
    for root in ["/kaggle/input/petfinder-ai-fur-good", "/kaggle/input/competitions/petfinder-ai-fur-good"]:
        if os.path.isdir(os.path.join(root, name)):
            return os.path.join(root, name)
    raise FileNotFoundError(name)


PAW, ADO = find_dir("petfinder-pawpularity-score"), find_dir("petfinder-adoption-prediction")
PUBLIC = "--public" in sys.argv
if not PUBLIC:   # private run: reuse the DINOv2 features saved by the backbone benchmark (pf-photo-b)
    fdir = os.path.dirname(find(f"feats/{BB}_paw.npy"))
    E = {k: np.load(f"{fdir}/{BB}_{k}.npy").astype(np.float32) for k in ["paw", "adtr", "adte"]}
    ids = {k: np.load(f"{fdir}/{k}_ids.npy") for k in ["paw", "adtr", "adte"]}
    RIDGE_ALPHA = float(json.load(open(find("photo_bench.json")))[BB]["pawpularity"]["ridge_alpha_median"])
else:            # public run: self-contained; features are computed here (CPU) and never written to disk
    from concurrent.futures import ThreadPoolExecutor
    RIDGE_ALPHA = 3162.2776601683795   # median CV-chosen alpha in the backbone benchmark (photo_bench.py)
    _p, _r = pd.read_csv(f"{PAW}/train.csv"), pd.read_csv(f"{ADO}/train/train.csv")
    _e = pd.read_csv(f"{ADO}/test/test.csv")
    _r, _e = _r[_r.PhotoAmt > 0], _e[_e.PhotoAmt > 0]
    ids = {"paw": _p.Id.values.astype(str), "adtr": _r.PetID.values.astype(str), "adte": _e.PetID.values.astype(str)}
    paths = {"paw": [f"{PAW}/train/{i}.jpg" for i in ids["paw"]],
             "adtr": [f"{ADO}/train_images/{i}-1.jpg" for i in ids["adtr"]],
             "adte": [f"{ADO}/test_images/{i}-1.jpg" for i in ids["adte"]]}
    _bb = timm.create_model(BB, pretrained=True, img_size=224, num_classes=0).eval()
    _m = torch.tensor(_bb.pretrained_cfg["mean"]).view(1, 3, 1, 1)
    _s = torch.tensor(_bb.pretrained_cfg["std"]).view(1, 3, 1, 1)

    def _load(path):   # same preprocessing as photo_bench.py; unreadable files become black
        try:
            im = Image.open(path).convert("RGB"); w, h = im.size; sc = 224 / min(w, h)
            im = im.resize((max(224, round(w * sc)), max(224, round(h * sc))), Image.BICUBIC); w, h = im.size
            l, t = (w - 224) // 2, (h - 224) // 2
            return np.asarray(im.crop((l, t, l + 224, t + 224)), dtype=np.uint8)
        except Exception:
            return np.zeros((224, 224, 3), np.uint8)

    E = {}
    with ThreadPoolExecutor(4) as pool:
        for k, ps in paths.items():
            out = []
            for i in range(0, len(ps), 64):
                x = torch.from_numpy(np.stack(list(pool.map(_load, ps[i:i + 64]))))
                with torch.inference_mode():
                    x = x.permute(0, 3, 1, 2).float().div(255).sub(_m).div(_s)
                    out.append(_bb.forward_head(_bb.forward_features(x), pre_logits=True).numpy())
                if i % 3200 == 0:
                    log(f"features {k} {i}/{len(ps)}")
            E[k] = np.concatenate(out).astype(np.float16).astype(np.float32)   # same precision as the saved features
    del _bb
paw = pd.read_csv(f"{PAW}/train.csv").set_index("Id").loc[ids["paw"]].reset_index()
adtr = pd.read_csv(f"{ADO}/train/train.csv").set_index("PetID").loc[ids["adtr"]].reset_index()
adte = pd.read_csv(f"{ADO}/test/test.csv").set_index("PetID").loc[ids["adte"]].reset_index()
log("features", {k: v.shape for k, v in E.items()})

# ---- heads on standardised features (standardisation folded into the linear layers) ----------
mu, sd = E["paw"].mean(0), E["paw"].std(0) + 1e-6
Z = lambda x: (x - mu) / sd
ridge = Ridge(alpha=RIDGE_ALPHA)
ridge.fit(Z(E["paw"]), paw.Pawpularity.values)
flag_heads = [LogisticRegression(C=0.05, max_iter=3000).fit(Z(E["paw"]), paw[f].values) for f in FLAGS]
cat_head = LogisticRegression(C=0.05, max_iter=3000).fit(Z(E["adtr"]), (adtr.Type.values == 2).astype(int))


class PhotoModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.bb = timm.create_model(BB, pretrained=True, img_size=224, num_classes=0).eval()
        cfg = self.bb.pretrained_cfg
        self.register_buffer("mean", torch.tensor(cfg["mean"]).view(1, 3, 1, 1) * 255)
        self.register_buffer("std", torch.tensor(cfg["std"]).view(1, 3, 1, 1) * 255)
        W = np.concatenate([ridge.coef_[None], np.stack([h.coef_[0] for h in flag_heads]), cat_head.coef_]) / sd
        b = np.concatenate([[ridge.intercept_], [h.intercept_[0] for h in flag_heads], cat_head.intercept_])
        b = b - W @ mu
        self.head = nn.Linear(384, 14)
        self.head.weight.data = torch.tensor(W, dtype=torch.float32)
        self.head.bias.data = torch.tensor(b, dtype=torch.float32)

    def forward(self, image):                       # [N,224,224,3] RGB 0-255
        x = (image.permute(0, 3, 1, 2) - self.mean) / self.std
        f = self.bb.forward_head(self.bb.forward_features(x), pre_logits=True)
        o = self.head(f)
        emb = f / f.norm(dim=1, keepdim=True)
        return emb, o[:, 0].clamp(1, 100), torch.sigmoid(o[:, 1:13]), torch.sigmoid(o[:, 13])


model = PhotoModel().eval()
dummy = torch.zeros(1, 224, 224, 3)
torch.onnx.export(model, (dummy,), "photo_fp32.onnx", input_names=["image"],
                  output_names=["embedding", "appeal", "flags", "cat"], opset_version=17,
                  dynamic_axes={"image": {0: "n"}, "embedding": {0: "n"}, "appeal": {0: "n"}, "flags": {0: "n"}, "cat": {0: "n"}},
                  dynamo=False)
onnx.checker.check_model("photo_fp32.onnx")
from onnxruntime.quantization import QuantType, quantize_dynamic
quantize_dynamic("photo_fp32.onnx", "photo_int8.onnx", weight_type=QuantType.QInt8)
import onnxruntime as ort
sizes = {f: round(os.path.getsize(f) / 2 ** 20, 1) for f in ["photo_fp32.onnx", "photo_int8.onnx"]}
log("exported", sizes)


def prep(path):
    im = Image.open(path).convert("RGB") if isinstance(path, str) else path.convert("RGB")
    w, h = im.size
    s = 224 / min(w, h)
    im = im.resize((max(224, round(w * s)), max(224, round(h * s))), Image.BICUBIC)
    w, h = im.size
    l, t = (w - 224) // 2, (h - 224) // 2
    return np.asarray(im.crop((l, t, l + 224, t + 224)), dtype=np.float32)


sess = {k: ort.InferenceSession(f"photo_{k}.onnx", providers=["CPUExecutionProvider"]) for k in ["fp32", "int8"]}
run = lambda k, x: sess[k].run(None, {"image": x})

# ---- parity: torch vs fp32 vs int8 on 400 Pawpularity photos ------------------------------
rng = np.random.default_rng(0)
pi = rng.choice(len(paw), 400, replace=False)
X = np.stack([prep(f"{PAW}/train/{i}.jpg") for i in paw.Id.values[pi]])
with torch.inference_mode():
    tout = [t.numpy() for t in model(torch.from_numpy(X))]
par = {}
for k in ["fp32", "int8"]:
    t1 = time.perf_counter()
    o = [np.concatenate(z) for z in zip(*[run(k, X[i:i + 16]) for i in range(0, len(X), 16)])]
    par[k] = {"ms_per_image_4threads": round((time.perf_counter() - t1) / len(X) * 1000, 1),
              "emb_cos_min": float((o[0] * tout[0]).sum(1).min()),
              "appeal_max_abs_diff": float(np.abs(o[1] - tout[1]).max()),
              "flags_max_abs_diff": float(np.abs(o[2] - tout[2]).max()),
              "appeal_corr": float(np.corrcoef(o[1], tout[1])[0, 1])}
    if k == "int8":
        par[k]["flag_auc_int8_vs_labels_sample"] = {f: round(float(roc_auc_score(paw[f].values[pi], o[2][:, j])), 3)
                                                    for j, f in enumerate(FLAGS) if 0 < paw[f].values[pi].sum() < len(pi)}
log("parity", par)
if not PUBLIC:   # browser parity fixtures contain competition photos: private runs only
    np.save("parity_inputs_8.npy", X[:8].astype(np.uint8))
    json.dump([a[:8].tolist() for a in tout], open("parity_outputs_8.json", "w"))

# ---- embedding near-duplicate robustness (int8 model, as deployed) ------------------------
def edits(im):
    w, h = im.size
    im.save("tmp.jpg", quality=50)
    out = {"jpeg q50": Image.open("tmp.jpg").convert("RGB"),
           "resize 50%": im.resize((max(1, w // 2), max(1, h // 2)), Image.BILINEAR),
           "crop 10%": im.crop((int(w * .1), int(h * .1), int(w * .9), int(h * .9))),
           "crop 20%": im.crop((int(w * .2), int(h * .2), int(w * .8), int(h * .8))),
           "rotate 5deg": im.rotate(5, resample=Image.BILINEAR, fillcolor=(0, 0, 0)),
           "mirror": ImageOps.mirror(im),
           "colour +30%": ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1.3)).enhance(1.3)}
    banner = im.copy()
    ImageDraw.Draw(banner).rectangle((0, int(h * .82), w, h), fill=(200, 30, 30))
    out["text banner 18%"] = banner
    out["border 8%"] = ImageOps.expand(im, border=int(min(w, h) * .08), fill=(255, 255, 255))
    return out


def embed_int8(arr):
    return np.concatenate([run("int8", arr[i:i + 16])[0] for i in range(0, len(arr), 16)])


si = rng.choice(len(adtr), 300, replace=False)
orig_paths = [f"{ADO}/train_images/{p}-1.jpg" for p in adtr.PetID.values[si]]
orig = embed_int8(np.stack([prep(p) for p in orig_paths]))
edited = {}
for p in orig_paths:
    for name, e in edits(Image.open(p).convert("RGB")).items():
        edited.setdefault(name, []).append(prep(e))
edited = {k: embed_int8(np.stack(v)) for k, v in edited.items()}
# null: cosine between unrelated cover photos of different rescuers (from the saved fp32 features)
A = E["adtr"] / np.linalg.norm(E["adtr"], axis=1, keepdims=True)
a, b = rng.integers(0, len(A), 400_000), rng.integers(0, len(A), 400_000)
m = adtr.RescuerID.values[a] != adtr.RescuerID.values[b]
null = (A[a[m]] * A[b[m]]).sum(1)
rob = {"null_pairs": int(m.sum()), "null_quantiles": {q: round(float(np.quantile(null, q)), 4) for q in [0.5, 0.99, 0.999, 0.9999, 0.99999]},
       "per_threshold": {}}
for thr in [0.80, 0.85, 0.90, 0.93, 0.95]:
    rob["per_threshold"][thr] = {"pair_fpr": float((null >= thr).mean()),
                                 **{k: round(float(((v * orig).sum(1) >= thr).mean()), 3) for k, v in edited.items()}}
    log("cos >=", thr, rob["per_threshold"][thr])
rob["median_cos"] = {k: round(float(np.median((v * orig).sum(1))), 4) for k, v in edited.items()}

# ---- cover-photo features for the wait model -------------------------------------------------
rows = []
for name, df, emb in [("train", adtr, E["adtr"]), ("test", adte, E["adte"])]:
    z = Z(emb)
    feats = pd.DataFrame({"PetID": df.PetID.values, "photo_appeal": ridge.predict(z).clip(1, 100),
                          "photo_cat": cat_head.predict_proba(z)[:, 1]})
    for f, h in zip(FLAGS, flag_heads):
        feats["photo_" + f.lower().replace(" ", "_")] = h.predict_proba(z)[:, 1]
    rows.append(feats)
if not PUBLIC:   # one row per competition listing: private runs only
    pd.concat(rows).round(4).to_csv("cover_photo_features.csv", index=False)
json.dump({"sizes_MB": sizes, "parity": par, "robustness": rob, "flags": FLAGS,
           "preprocess": "shorter side to 224 (bicubic), centre crop 224, RGB 0-255 float32 NHWC"},
          open("photo_export.json", "w"), indent=1)
for f in ["tmp.jpg"]:
    if os.path.exists(f):
        os.remove(f)
log("done")
