"""Photo backbone benchmark for the PetFinder fundraising system (runs on a Kaggle CPU session).

For each candidate backbone (small, permissively licensed, runnable in a browser):
  * embeddings (and ImageNet cat/dog probabilities when the model has an ImageNet head) for
    Pawpularity training photos and Adoption Prediction cover photos (train + test);
  * Pawpularity RMSE, 5-fold CV: mean baseline, ridge, RBF-SVR on the embeddings;
  * AUC of the 12 Pawpularity photo flags (logistic regression, 5-fold);
  * cat-vs-dog accuracy on adoption covers: zero-shot from ImageNet classes, and a logistic head
    with folds grouped by RescuerID;
  * link to outcomes: Spearman correlation between predicted photo appeal of the cover photo and
    AdoptionSpeed, plus the share not adopted within 100 days by appeal quintile;
  * size and single-thread CPU latency (a proxy for in-browser cost).
Features are saved as float16 in feats/ so later kernels can reuse them.

usage: python photo_bench.py <backbone>[,<backbone>...]
"""
import glob
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import timm
import torch
from PIL import Image
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression, RidgeCV
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, KFold, StratifiedKFold
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from torch.utils.data import DataLoader, Dataset

BACKBONES = sys.argv[1].split(",")
SIZE = 224
WORKERS = int(os.environ.get("PF_WORKERS", "4"))   # 0 for local Windows dry runs
FLAGS = ["Subject Focus", "Eyes", "Face", "Near", "Action", "Accessory", "Group", "Collage",
         "Human", "Occlusion", "Info", "Blur"]
DOG = list(range(151, 269))           # ImageNet-1k dog classes
CAT = list(range(281, 286))           # tabby, tiger cat, Persian, Siamese, Egyptian cat
torch.manual_seed(0)
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.0f}s]", *a, flush=True)


def find_dir(name):
    for root in [os.environ.get("PF_ROOT", "/nonexistent"), "/kaggle/input/petfinder-ai-fur-good",
                 "/kaggle/input/competitions/petfinder-ai-fur-good"]:
        if os.path.isdir(os.path.join(root, name)):
            return os.path.join(root, name)
    for root, dirs, _ in os.walk("/kaggle/input"):
        if name in dirs:
            return os.path.join(root, name)
        if root.count(os.sep) > 4:
            dirs[:] = []
    raise FileNotFoundError(name)


PAW = find_dir("petfinder-pawpularity-score")
ADO = find_dir("petfinder-adoption-prediction")
paw = pd.read_csv(f"{PAW}/train.csv")
adtr = pd.read_csv(f"{ADO}/train/train.csv")
adte = pd.read_csv(f"{ADO}/test/test.csv")
adtr = adtr[adtr.PhotoAmt > 0].reset_index(drop=True)
adte = adte[adte.PhotoAmt > 0].reset_index(drop=True)
sets = {
    "paw": [f"{PAW}/train/{i}.jpg" for i in paw.Id],
    "adtr": [f"{ADO}/train_images/{p}-1.jpg" for p in adtr.PetID],
    "adte": [f"{ADO}/test_images/{p}-1.jpg" for p in adte.PetID],
}
log("photos:", {k: len(v) for k, v in sets.items()})


class Imgs(Dataset):
    """Shorter side to 224 (bicubic), centre crop 224, uint8 HWC. Unreadable files become black."""

    def __init__(self, paths):
        self.paths = paths

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        try:
            im = Image.open(self.paths[i]).convert("RGB")
            w, h = im.size
            s = SIZE / min(w, h)
            im = im.resize((max(SIZE, round(w * s)), max(SIZE, round(h * s))), Image.BICUBIC)
            w, h = im.size
            l, t = (w - SIZE) // 2, (h - SIZE) // 2
            im = im.crop((l, t, l + SIZE, t + SIZE))
            return torch.from_numpy(np.asarray(im, dtype=np.uint8).copy()), 1
        except Exception:
            return torch.zeros((SIZE, SIZE, 3), dtype=torch.uint8), 0


cache, ok = {}, {}
for k, paths in sets.items():
    dl = DataLoader(Imgs(paths), batch_size=128, num_workers=WORKERS)
    parts, oks = [], []
    for x, o in dl:
        parts.append(x)
        oks.append(o)
    cache[k] = torch.cat(parts)
    ok[k] = torch.cat(oks).numpy()
    log(f"decoded {k}: {cache[k].shape}, unreadable {int((ok[k] == 0).sum())}")


def embed(model, mean, std, x_uint8, has_head):
    feats, probs = [], []
    m = torch.tensor(mean).view(1, 3, 1, 1)
    s = torch.tensor(std).view(1, 3, 1, 1)
    with torch.inference_mode():
        for i in range(0, len(x_uint8), 64):
            x = x_uint8[i:i + 64].permute(0, 3, 1, 2).float().div(255).sub(m).div(s)
            f = model.forward_features(x)
            pre = model.forward_head(f, pre_logits=True)
            feats.append(pre.float().numpy())
            if has_head:
                p = model.forward_head(f).softmax(-1)
                probs.append(torch.stack([p[:, DOG].sum(1), p[:, CAT].sum(1)], 1).numpy())
    return np.concatenate(feats), (np.concatenate(probs) if has_head else None)


def latency(model, threads=1, runs=15):
    torch.set_num_threads(threads)
    x = torch.randn(1, 3, SIZE, SIZE)
    with torch.inference_mode():
        for _ in range(3):
            model(x)
        t = time.perf_counter()
        for _ in range(runs):
            model(x)
    torch.set_num_threads(4)
    return (time.perf_counter() - t) / runs * 1000


def paw_eval(X, y):
    kf = KFold(5, shuffle=True, random_state=0)
    oof_r, oof_s, alphas = np.zeros(len(y)), np.zeros(len(y)), []
    for tr, va in kf.split(X):
        sc = StandardScaler().fit(X[tr])
        a, b = sc.transform(X[tr]), sc.transform(X[va])
        r = RidgeCV(alphas=np.logspace(0, 5, 11)).fit(a, y[tr])
        alphas.append(float(r.alpha_))
        oof_r[va] = r.predict(b)
        oof_s[va] = SVR(C=20.0, epsilon=1.0).fit(a, y[tr]).predict(b)
    rmse = lambda p: float(np.sqrt(np.mean((np.clip(p, 1, 100) - y) ** 2)))
    base = float(np.sqrt(np.mean((y - y.mean()) ** 2)))
    return {"rmse_mean_baseline": base, "rmse_ridge": rmse(oof_r), "rmse_svr": rmse(oof_s),
            "ridge_alpha_median": float(np.median(alphas))}, oof_r, oof_s


def flag_eval(X, F):
    xs = StandardScaler().fit_transform(X)
    out = {}
    for j, name in enumerate(FLAGS):
        y = F[:, j]
        oof = np.zeros(len(y))
        for tr, va in StratifiedKFold(5, shuffle=True, random_state=0).split(xs, y):
            m = LogisticRegression(C=0.05, max_iter=3000).fit(xs[tr], y[tr])
            oof[va] = m.predict_proba(xs[va])[:, 1]
        out[name] = round(float(roc_auc_score(y, oof)), 4)
    return out


def species_eval(X, P, df):
    y = (df.Type.values == 2).astype(int)       # 1 = cat
    res = {}
    if P is not None:
        res["zero_shot_acc"] = float(((P[:, 1] > P[:, 0]).astype(int) == y).mean())
        res["share_pet_prob_below_0.5"] = float((P.sum(1) < 0.5).mean())
    xs = StandardScaler().fit_transform(X)
    oof = np.zeros(len(y))
    for tr, va in GroupKFold(5).split(xs, y, df.RescuerID.values):
        m = LogisticRegression(C=0.05, max_iter=3000).fit(xs[tr], y[tr])
        oof[va] = m.predict_proba(xs[va])[:, 1]
    res["head_acc_grouped"] = float(((oof > 0.5).astype(int) == y).mean())
    res["head_auc_grouped"] = float(roc_auc_score(y, oof))
    return res


def outcome_link(Xp, y, Xa, df, alpha):
    sc = StandardScaler().fit(Xp)
    from sklearn.linear_model import Ridge
    appeal = Ridge(alpha=alpha).fit(sc.transform(Xp), y).predict(sc.transform(Xa))
    rho = spearmanr(appeal, df.AdoptionSpeed.values).correlation
    q = pd.qcut(appeal, 5, labels=False)
    by_q = df.assign(q=q).groupby("q").AdoptionSpeed.agg(
        mean_speed="mean", share_not_adopted_100d=lambda s: (s == 4).mean())
    within = {}
    for t, name in [(1, "dog"), (2, "cat")]:
        mk = df.Type.values == t
        within[name] = float(spearmanr(appeal[mk], df.AdoptionSpeed.values[mk]).correlation)
    quint = {int(k): {c: round(float(v), 4) for c, v in row.items()} for k, row in by_q.iterrows()}
    return {"spearman_appeal_vs_speed": float(rho), "spearman_within_species": within,
            "by_appeal_quintile": quint}


PUBLIC = "--public" in sys.argv   # public runs write only photo_bench.json (no per-image features or IDs)
if not PUBLIC:
    os.makedirs("feats", exist_ok=True)
    np.save("feats/paw_ids.npy", paw.Id.values.astype(str))
    np.save("feats/adtr_ids.npy", adtr.PetID.values.astype(str))
    np.save("feats/adte_ids.npy", adte.PetID.values.astype(str))
y_paw = paw.Pawpularity.values.astype(float)
F_paw = paw[FLAGS].values
results = {}
for bb in BACKBONES:
    log("====", bb)
    try:
        model = timm.create_model(bb, pretrained=True, **({"img_size": SIZE} if "dinov2" in bb else {}))
    except Exception as e:
        log("could not load", bb, repr(e))
        continue
    model.eval()
    has_head = getattr(model, "num_classes", 0) == 1000
    cfg = model.pretrained_cfg
    n_params = sum(p.numel() for p in model.parameters())
    lat1 = latency(model, 1)
    lat4 = latency(model, 4)
    log(f"params {n_params / 1e6:.1f}M, latency 1 thread {lat1:.0f} ms, 4 threads {lat4:.0f} ms, head {has_head}")
    E, P = {}, {}
    for k in sets:
        E[k], P[k] = embed(model, cfg["mean"], cfg["std"], cache[k], has_head)
        if PUBLIC:
            continue
        np.save(f"feats/{bb}_{k}.npy", E[k].astype(np.float16))
        if P[k] is not None:
            np.save(f"feats/{bb}_{k}_dogcat.npy", P[k].astype(np.float16))
    log("embedded", {k: v.shape for k, v in E.items()})
    r = {"params_M": round(n_params / 1e6, 2), "fp32_MB": round(n_params * 4 / 2 ** 20, 1),
         "latency_ms_1thread": round(lat1, 1), "latency_ms_4threads": round(lat4, 1),
         "dim": int(E["paw"].shape[1]), "license": cfg.get("license", "?"), "hf_hub_id": cfg.get("hf_hub_id", "?")}
    pr, oof_r, oof_s = paw_eval(E["paw"], y_paw)
    r["pawpularity"] = pr
    if not PUBLIC:
        np.save(f"feats/{bb}_paw_oof.npy", np.stack([oof_r, oof_s], 1).astype(np.float32))
    log("pawpularity", pr)
    r["flags_auc"] = flag_eval(E["paw"], F_paw)
    log("flags", r["flags_auc"])
    r["species"] = species_eval(E["adtr"], P["adtr"], adtr)
    log("species", r["species"])
    r["outcome_link"] = outcome_link(E["paw"], y_paw, E["adtr"], adtr, pr["ridge_alpha_median"])
    log("outcome link", r["outcome_link"]["spearman_appeal_vs_speed"], r["outcome_link"]["spearman_within_species"])
    results[bb] = r
    json.dump(results, open("photo_bench.json", "w"), indent=1)

log("SUMMARY")
for bb, r in results.items():
    fa = r["flags_auc"]
    log(f"{bb:45s} {r['params_M']:6.1f}M {r['latency_ms_1thread']:6.0f}ms "
        f"RMSE ridge {r['pawpularity']['rmse_ridge']:.3f} svr {r['pawpularity']['rmse_svr']:.3f} "
        f"(mean {r['pawpularity']['rmse_mean_baseline']:.3f}) flags mean AUC {np.mean(list(fa.values())):.3f} "
        f"species {r['species'].get('zero_shot_acc', float('nan')):.3f}/{r['species']['head_acc_grouped']:.3f} "
        f"rho {r['outcome_link']['spearman_appeal_vs_speed']:.3f}")
