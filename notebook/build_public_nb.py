"""Builds the competition notebook (Kaggle) from the cells below. Shows aggregates only: no rows, no competition photos.
usage: python notebook/build_public_nb.py   -> kernels/until-home/{until-home.ipynb, kernel-metadata.json}
"""
import json, os

CELLS = []
md = lambda s: CELLS.append(("markdown", s.strip("\n")))
code = lambda s: CELLS.append(("code", s.strip("\n")))

md(r"""
# Until Home: sponsoring rescue animals' care until adoption, steered by a wait-time model

**PetFinder.my AI Fur Good** entry. Rescuers in Malaysia pay for food and vet care while their animals wait for adopters,
and some animals wait for months. Until Home is a fundraising add-on for PetFinder.my listings:

1. a **wait model** predicts how long each listed animal is likely to wait;
2. the prediction becomes an **itemised care budget** (missing vaccination, deworming, sterilisation, food per day);
3. donors sponsor concrete items and days, and a sponsor's **matching money is steered to animals predicted to wait longest**;
4. a **photo model** coaches the rescuer on the cover photo and a **duplicate-photo check** stops reused-photo scam appeals.

All three models run in the visitor's browser (int8 ONNX + JSON trees), so inference costs nothing.
This notebook reproduces every number in the write-up from the competition data.

**Contents:** 1 data and the cost of waiting · 2 photo appeal · 3 wait model · 4 what rescuers can change (within-rescuer comparison)
· 5 where sponsor money goes (replay) · 6 duplicate photos · 7 browser export.
Inputs from our other notebooks (photo-model export, duplicate-photo search, backbone benchmark) are attached as notebook outputs;
they contain aggregates and model files only.

**Try it:** live demo <https://sudharsan-velumani.github.io/until-home/> · code (MIT) <https://github.com/Sudharsan-Velumani/until-home>
""")

code(r"""
import glob, json, os, re, numpy as np, pandas as pd, lightgbm as lgb, matplotlib.pyplot as plt
from sklearn.metrics import roc_auc_score, log_loss, cohen_kappa_score
from sklearn.model_selection import GroupKFold
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#e5e7eb", "grid.linewidth": 0.6, "axes.axisbelow": True, "font.size": 10})
ACCENT, GREY, INK = "#c2410c", "#9ca3af", "#1f2328"
os.makedirs("figures", exist_ok=True)
import contextlib, io, sys
@contextlib.contextmanager
def quiet_lgb():   # hides LightGBM's harmless note that breed and state codes are sparse integers (printed from C++ or Python)
    sys.stdout.flush(); saved, null = os.dup(1), os.open(os.devnull, os.O_WRONLY); os.dup2(null, 1)
    try:
        with contextlib.redirect_stdout(io.StringIO()): yield
    finally:
        os.dup2(saved, 1); os.close(saved); os.close(null)
def show(name):
    plt.tight_layout(); plt.savefig(f"figures/{name}.png", dpi=150); plt.show()

def find_dir(name):
    for root, dirs, _ in os.walk("/kaggle/input"):
        if name in dirs: return os.path.join(root, name)
    raise FileNotFoundError(name)
def find_file(name):
    hits = glob.glob(f"/kaggle/input/**/{name}", recursive=True)
    return hits[0]
ADO = find_dir("petfinder-adoption-prediction")
tr = pd.read_csv(f"{ADO}/train/train.csv"); te = pd.read_csv(f"{ADO}/test/test.csv")
y = tr.AdoptionSpeed.values; long_ = (y == 4).astype(float)
print(f"{len(tr):,} labelled listings, {tr.RescuerID.nunique():,} rescuers, {int(tr.Quantity.sum()):,} animals")
""")

md(r"""
**Cover-photo appeal.** Every listing's first photo is scored here with `photo_int8.onnx`, the same 21 MB file the web app
runs in the browser (built in the photo-model notebook). Scores stay in memory; nothing per listing is saved.
""")

code(r"""
import subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
try:
    import onnxruntime as ort
except ImportError:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "onnxruntime"], check=True); import onnxruntime as ort
so = ort.SessionOptions(); so.intra_op_num_threads = 4
sess = ort.InferenceSession(find_file("photo_int8.onnx"), so, providers=["CPUExecutionProvider"])
def prep(path):   # the app's preprocessing: shorter side to 224 (bicubic), centre crop, RGB 0-255
    try:
        im = Image.open(path).convert("RGB"); w, h = im.size; s = 224 / min(w, h)
        im = im.resize((max(224, round(w * s)), max(224, round(h * s))), Image.BICUBIC); w, h = im.size
        l, t = (w - 224) // 2, (h - 224) // 2
        return np.asarray(im.crop((l, t, l + 224, t + 224)), dtype=np.float32), True
    except Exception:
        return np.zeros((224, 224, 3), np.float32), False
def appeal_scores(df, folder):
    has = df[df.PhotoAmt > 0].PetID.values; out, t0 = {}, time.time()
    with ThreadPoolExecutor(4) as pool:
        for i in range(0, len(has), 32):
            ids = has[i:i + 32]; xs = list(pool.map(prep, [f"{ADO}/{folder}/{p}-1.jpg" for p in ids]))
            a = sess.run(["appeal"], {"image": np.stack([x for x, _ in xs])})[0]
            out.update({p: float(v) for p, v, (_, ok) in zip(ids, a, xs) if ok})
    print(f"{folder}: {len(out):,} cover photos scored in {time.time() - t0:.0f} s")
    return pd.Series(out)
pf = pd.DataFrame({"photo_appeal": pd.concat([appeal_scores(tr, "train_images"), appeal_scores(te, "test_images")])})
""")

md(r"""
## 1. The cost of waiting
Adoption speed bands: same day, 1-7 days, 8-30 days, 31-90 days, not adopted within 100 days.
Costs use public Malaysian prices (SPCA Selangor, government vet clinics, pet-food guides; sources in the app's `budget.js`):
vaccination RM50 (cat) / RM60 (dog) per dose with two doses under 4 months, deworming RM15, sterilisation RM120 / RM250,
minor or serious injury RM150 / RM800, and daily food and care of RM2.50-10 by species and size.
""")

code(r"""
BUCKET_DAYS = np.array([0.5, 4, 19, 60, 100])
is_cat = tr.Type.values == 2; size = tr.MaturitySize.clip(1, 4).values - 1; qty = tr.Quantity.values
daily = np.where(is_cat, np.array([3, 3, 4, 4])[size], np.array([2.5, 4, 7, 10])[size])
vet = (np.where(tr.Vaccinated != 1, np.where(is_cat, 50, 60) * np.where(tr.Age < 4, 2, 1), 0) + np.where(tr.Dewormed != 1, 15, 0)
       + np.where(tr.Sterilized != 1, np.where(is_cat, 120, 250), 0) + np.where(tr.Health == 2, 150, np.where(tr.Health == 3, 800, 0))) * qty
care = daily * qty * BUCKET_DAYS[y]
share_listings = np.bincount(y, minlength=5) / len(y)
share_care = np.array([care[y == k].sum() for k in range(5)]) / care.sum()
print(f"Care while waiting (first 100 days): RM{care.sum()/1e6:.2f}M; missing vet care: RM{vet.sum()/1e6:.2f}M")
print(f"Listings not adopted within 100 days: {share_listings[4]:.0%} of listings, {share_care[4]:.0%} of care cost")
print(f"Not sterilised or not sure {np.mean(tr.Sterilized != 1):.0%}, not vaccinated or not sure {np.mean(tr.Vaccinated != 1):.0%}, not dewormed or not sure {np.mean(tr.Dewormed != 1):.0%}")
labels = ["Same day", "1-7 d", "8-30 d", "31-90 d", "100+ d"]
fig, ax = plt.subplots(figsize=(7, 2.8))
x = np.arange(5)
ax.bar(x - 0.2, share_listings * 100, 0.38, color=GREY, label="share of listings")
ax.bar(x + 0.2, share_care * 100, 0.38, color=ACCENT, label="share of food-and-care cost")
ax.set_xticks(x, labels); ax.set_ylabel("%"); ax.legend(frameon=False)
ax.set_title("The 28% of animals still waiting after 100 days carry most of the care cost", loc="left", fontsize=10)
show("cost_of_waiting")
""")

md(r"""
## 2. Photo appeal
The photo model is DINOv2 ViT-S/14 (Apache-2.0) with linear heads trained on the 9,912 PetFinder Pawpularity photos
(appeal, 12 photo-quality flags) plus a cat/dog head. We compared seven backbones; DINOv2-S gave the best appeal error, the best
species accuracy and the strongest link with adoption speed. Pawpularity is computed from page-view statistics, so predicted
appeal is a proxy for the attention a listing will get.
""")

code(r"""
rows = []
for f in [find_file("photo_bench.json")] + glob.glob("/kaggle/input/**/photo_bench.json", recursive=True)[1:]:
    for k, v in json.load(open(f)).items():
        rows.append({"backbone": k.split(".")[0], "params (M)": v["params_M"], "appeal RMSE (ridge, deployed)": round(v["pawpularity"]["rmse_ridge"], 2), "appeal RMSE (SVR)": round(v["pawpularity"]["rmse_svr"], 2),
                     "mean flag AUC": round(np.mean(list(v["flags_auc"].values())), 3), "species acc": round(v["species"]["head_acc_grouped"], 3)})
print("Mean-prediction baseline RMSE: 20.59")
display(pd.DataFrame(rows).drop_duplicates("backbone").sort_values("appeal RMSE (ridge, deployed)").reset_index(drop=True))
tr["appeal"] = tr.PetID.map(pf.photo_appeal)
q = pd.qcut(tr.appeal, 5, labels=False)
by_q = pd.Series(long_).groupby(q.values).mean() * 100
fig, ax = plt.subplots(figsize=(6, 2.6))
ax.bar(range(5), by_q.values, color=[GREY] * 4 + [ACCENT], width=0.6)
for i, v in enumerate(by_q.values): ax.text(i, v + 1, f"{v:.0f}%", ha="center", fontsize=9)
ax.set_xticks(range(5), ["lowest", "2", "3", "4", "highest"]); ax.set_xlabel("predicted cover-photo appeal (fifths)")
ax.set_ylabel("% not adopted in 100 days"); ax.set_title("Listings with less appealing cover photos wait much longer", loc="left", fontsize=10)
show("appeal_quintiles")
""")

md(r"""
## 3. Wait model
LightGBM, five ordered classes, 24 features a listing form can provide (species, age, breed, colour, size, fur, health and vet status,
quantity, fee, state, photo and video counts, description length, named or not, rescuer's listing count) plus cover-photo appeal.
**Validation is grouped by rescuer** (5-fold GroupKFold), because the original test set had disjoint rescuers and a rescuer's own
habits are otherwise learned as a shortcut.
""")

code(r"""
allp = pd.concat([tr, te], ignore_index=True); rc = allp.RescuerID.value_counts()
GENERIC = re.compile(r"^(no name|none|nil|puppy|puppies|kitten|kittens|kitty|cat|dog|baby|unknown|-|\.)?$", re.I)
def features(df):
    f = pd.DataFrame(index=df.index)
    f["type"], f["age"], f["breed1"] = df.Type, df.Age, df.Breed1
    f["mixed"] = ((df.Breed1 == 307) | ((df.Breed2 != 0) & (df.Breed2 != df.Breed1))).astype(int)
    f["gender"], f["color1"] = df.Gender, df.Color1
    f["n_colors"] = (df[["Color1", "Color2", "Color3"]] > 0).sum(1)
    for a, b in [("maturity", "MaturitySize"), ("fur", "FurLength"), ("vacc", "Vaccinated"), ("dewormed", "Dewormed"),
                 ("sterilized", "Sterilized"), ("health", "Health"), ("quantity", "Quantity"), ("fee", "Fee"), ("state", "State"),
                 ("videos", "VideoAmt"), ("photos", "PhotoAmt")]: f[a] = df[b]
    d = df.Description.fillna("")
    f["desc_len"], f["desc_words"] = d.str.len(), d.str.split().str.len().fillna(0)
    f["desc_cjk"] = d.str.contains(r"[一-鿿]").astype(int)
    f["named"] = (~df.Name.fillna("").str.strip().str.match(GENERIC)).astype(int)
    f["rescuer_listings"] = df.RescuerID.map(rc).values
    return f
CAT = ["type", "breed1", "gender", "color1", "state"]
X = features(tr); X["photo_appeal"] = tr.appeal.values
folds = list(GroupKFold(5).split(X, y, tr.RescuerID))
params = dict(objective="multiclass", num_class=5, learning_rate=0.03, num_leaves=31, min_child_samples=40, feature_fraction=0.7,
              bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, seed=0)
def oof_pred(cols):
    o = np.zeros((len(X), 5))
    for a, b in folds:
        with quiet_lgb(): m = lgb.train(params, lgb.Dataset(X.iloc[a][cols], y[a], categorical_feature=[c for c in CAT if c in cols]), 110)
        o[b] = m.predict(X.iloc[b][cols])
    return o
def qwk(o):
    ev = o @ np.arange(5); cuts = np.quantile(ev, np.cumsum(np.bincount(y) / len(y))[:4])
    return cohen_kappa_score(y, np.digitize(ev, cuts), weights="quadratic")
res, base_cols = [], [c for c in X.columns if c != "photo_appeal"]
prior = np.tile(np.bincount(y) / len(y), (len(y), 1))
res.append(("class prior", log_loss(y, prior), 0.0, 0.5))
for name, cols in [("type + age", ["type", "age"]), ("listing fields (23)", base_cols), ("+ cover-photo appeal (24)", list(X.columns))]:
    o = oof_pred(cols); res.append((name, log_loss(y, o), qwk(o), roc_auc_score(long_, o[:, 4])))
oof = o
abl = pd.DataFrame(res, columns=["features", "log loss", "QWK", "AUC (not adopted in 100 d)"]).round(4); abl.to_csv("figures/ablation.csv", index=False); display(abl)
""")

code(r"""
plong = oof[:, 4]; dec = pd.qcut(plong, 10, labels=False)
cal = pd.DataFrame({"pred": plong, "obs": long_}).groupby(dec).mean()
fig, ax = plt.subplots(figsize=(3.6, 3.4))
ax.plot([0, 0.8], [0, 0.8], color=GREY, lw=1, ls="--")
ax.plot(cal.pred, cal.obs, "o-", color=ACCENT, lw=2, ms=6)
ax.set_xlabel("predicted P(not adopted in 100 d)"); ax.set_ylabel("observed share"); ax.set_title("Calibration, by decile (out of fold)", loc="left", fontsize=10)
show("calibration")
rng = np.random.default_rng(0); ur, inv = np.unique(tr.RescuerID, return_inverse=True); members = [np.where(inv == g)[0] for g in range(len(ur))]
boots = [roc_auc_score(long_[i], plong[i]) for i in (np.concatenate([members[g] for g in rng.integers(0, len(ur), len(ur))]) for _ in range(300))]
print(f"AUC {roc_auc_score(long_, plong):.3f}, rescuer-bootstrap 95% CI {np.percentile(boots, 2.5):.3f}-{np.percentile(boots, 97.5):.3f}")
""")

md(r"""
## 4. What can a rescuer change? Comparing listings by the same rescuer
Naive comparisons mix up listing choices with who the rescuer is (large shelters write long descriptions *and* have more reach).
We fit a linear probability model of "not adopted within 100 days" with **rescuer fixed effects** (only rescuers with 2+ listings),
controlling for age, species, breed mix, quantity, colours, sex, size, fur, health, colour and state, with standard errors clustered
by rescuer. This removes everything constant within a rescuer; it is still observational, so we treat results as associations.
""")

code(r"""
multi = (tr.RescuerID.map(tr.RescuerID.value_counts()) >= 2).values
sub, ys = tr[multi], long_[multi] * 100; g = sub.RescuerID.values
def design(df):
    d = pd.DataFrame(index=df.index); hp = df.appeal.notna(); p = df.PhotoAmt
    w = df.Description.fillna("").str.split().str.len().fillna(0)
    d["photo appeal +10"] = np.where(hp, (df.appeal - df.appeal.mean()) / 10, 0); d["no photo"] = (~hp).astype(float)
    d["2-3 photos"] = p.between(2, 3).astype(float); d["4-5 photos"] = p.between(4, 5).astype(float); d["6+ photos"] = (p >= 6).astype(float)
    d["description 20-49 words"] = ((w >= 20) & (w < 50)).astype(float); d["description 50-99 words"] = ((w >= 50) & (w < 100)).astype(float)
    d["description 100+ words"] = (w >= 100).astype(float)
    for c, n in [("Vaccinated", "vaccinated"), ("Dewormed", "dewormed"), ("Sterilized", "sterilised")]:
        d[n] = (df[c] == 1).astype(float); d[n + " (not sure)"] = (df[c] == 3).astype(float)
    d["named"] = X.loc[df.index, "named"].astype(float); d["video"] = (df.VideoAmt > 0).astype(float); d["fee charged"] = (df.Fee > 0).astype(float)
    levers = list(d.columns)
    d["c_log_age"] = np.log1p(df.Age); d["c_cat"] = (df.Type == 2).astype(float); d["c_mixed"] = X.loc[df.index, "mixed"].astype(float)
    d["c_log_qty"] = np.log(df.Quantity); d["c_ncol"] = X.loc[df.index, "n_colors"].astype(float)
    for c in ["Gender", "MaturitySize", "FurLength", "Health", "Color1", "State"]:
        d = d.join(pd.get_dummies(df[c], prefix="c_" + c, drop_first=True, dtype=float))
    return d, levers
def ols(Xm, yv, gid):
    XtXi = np.linalg.pinv(Xm.T @ Xm); b = XtXi @ Xm.T @ yv; u = yv - Xm @ b
    S = pd.DataFrame(Xm * u[:, None]).groupby(gid).sum().values; G = len(np.unique(gid)); n, k = Xm.shape
    return b, np.sqrt(np.clip(np.diag(XtXi @ (S.T @ S) @ XtXi) * G / (G - 1) * (n - 1) / max(1, n - k), 0, None))
D, LEVERS = design(sub); D = D.loc[:, D.std() > 0]
bn, sn = ols(np.column_stack([np.ones(len(D)), D.values]), ys, g)
Dm = D - D.groupby(g).transform("mean"); Dm = Dm.loc[:, Dm.abs().sum() > 1e-9]
bf, sf = ols(Dm.values, ys - pd.Series(ys).groupby(g).transform("mean").values, g)
tab = pd.DataFrame([{"lever": l, "naive": bn[list(D.columns).index(l) + 1], "naive_se": sn[list(D.columns).index(l) + 1],
                     "within rescuer": bf[list(Dm.columns).index(l)], "within_se": sf[list(Dm.columns).index(l)]} for l in LEVERS if l in Dm.columns])
print(f"{len(sub):,} listings from {sub.RescuerID.nunique():,} rescuers; percentage-point change in P(not adopted in 100 days)")
display(tab.round(2)); tab.round(3).to_csv("figures/within_rescuer.csv", index=False)
fig, ax = plt.subplots(figsize=(7, 5)); yy = np.arange(len(tab))[::-1]
ax.errorbar(tab.naive, yy + 0.15, xerr=1.96 * tab.naive_se, fmt="o", color=GREY, ms=4, lw=1, label="naive (across rescuers)")
ax.errorbar(tab["within rescuer"], yy - 0.15, xerr=1.96 * tab.within_se, fmt="o", color=ACCENT, ms=5, lw=1.5, label="same rescuer")
ax.axvline(0, color=INK, lw=0.8); ax.set_yticks(yy, tab.lever); ax.set_xlabel("percentage points (95% CI)"); ax.legend(frameon=False, loc="lower right")
ax.set_title("Same rescuer: the photo and the fee hold up; description and vet status do not", loc="left", fontsize=10); show("within_rescuer")
""")

md(r"""
**Reading:** each +10 points of predicted cover-photo appeal goes with about 7 points lower risk of a 100+ day wait among listings
by the same rescuer, and listings without a photo wait longer. Charging an adoption fee goes with about 5 points higher risk.
Description length, vaccination, deworming and naming lose most or all of their naive association. So the app's advice to rescuers is limited to the photo and the fee; vaccination stays in the budget for the animal's
health, not as a promise of faster adoption. (Sterilised animals wait longer, most likely because they are adults rather than kittens.)
""")

md(r"""
## 5. Where would sponsor money go? A replay
A sponsor pool worth a fixed share of all predicted care budgets is given out, campaign by campaign until it runs out, in four orders:
random; most appealing photo first (where donor attention naturally goes); our out-of-fold P(wait > 100 days), which never saw the
outcome; and an oracle that knows who waited. We measure the share of the money that reached animals that really waited 100+ days.
""")

code(r"""
need = daily * qty * (oof @ BUCKET_DAYS) + vet
appeal_f = tr.appeal.fillna(tr.appeal.min()).values
def alloc(order, pool, nv):
    f = np.zeros(len(nv), bool); f[order[np.cumsum(nv[order]) <= pool]] = True; return f
def to_long(f, nv, yy): return nv[f & (yy == 4)].sum() / nv[f].sum()
out = []
for ps in [0.05, 0.10, 0.20]:
    pool = ps * need.sum()
    r = {"pool": f"{ps:.0%} (RM{pool/1e6:.2f}M)",
         "random": np.mean([to_long(alloc(rng.permutation(len(need)), pool, need), need, y) for _ in range(300)]),
         "most appealing first": to_long(alloc(np.argsort(-appeal_f, kind="stable"), pool, need), need, y),
         "our model": to_long(alloc(np.argsort(-plong, kind="stable"), pool, need), need, y)}
    ci = []
    for _ in range(300):
        i = np.concatenate([members[k] for k in rng.integers(0, len(ur), len(ur))])
        ci.append(to_long(alloc(np.argsort(-plong[i], kind="stable"), ps * need[i].sum(), need[i]), need[i], y[i]))
    r["our model 95% CI"] = f"{np.percentile(ci, 2.5):.0%}-{np.percentile(ci, 97.5):.0%}"
    out.append(r)
alloc_tab = pd.DataFrame(out); alloc_tab.to_csv("figures/sponsor_replay.csv", index=False); display(alloc_tab.style.format({c: "{:.0%}" for c in ["random", "most appealing first", "our model"]}))
r = out[1]; names = ["most appealing first", "random", "our model"]
fig, ax = plt.subplots(figsize=(6, 2.2))
ax.barh(range(3), [r[n] * 100 for n in names], color=[GREY, GREY, ACCENT], height=0.55)
for i, n in enumerate(names): ax.text(r[n] * 100 + 1, i, f"{r[n]:.0%}", va="center", fontsize=9)
ax.set_yticks(range(3), names); ax.set_xlim(0, 100); ax.set_xlabel("% of sponsor money reaching animals that waited 100+ days")
ax.set_title("Pool = 10% of all care budgets", loc="left", fontsize=10); show("sponsor_replay")
""")

md(r"""
## 6. Reused photos: a fraud signal
Fake rescue appeals often reuse other people's photos. We hashed all 72,776 adoption-profile photos (perceptual hash) and found every
pair within Hamming distance 4. Embeddings from the photo model catch the edits that defeat the hash (crops, mirroring, borders).
""")

code(r"""
d = json.load(open(find_file("photo_dups.json"))); p4 = d["pairs_by_distance"]["4"]
print(f"{d['photos']:,} photos of {d['pets_with_photos']:,} pets. At distance <= 4: {p4['different rescuers']} photo pairs shared by different rescuers,"
      f" covering {p4['pets_in_cross_rescuer_pairs']} pets ({p4['share_of_pets_in_cross_rescuer_pairs']:.1%}) and {p4['rescuers_in_cross_rescuer_pairs']} rescuers.")
e = json.load(open(find_file("photo_export.json")))
print("Embedding duplicate check (int8 model), cosine threshold 0.85:", json.dumps(e["robustness"]["per_threshold"].get("0.85", {}))[:400])
""")

md(r"""
## 7. The model files the app runs
The final wait model is trained here on all 14,993 labelled listings with the same features and settings, using cover-photo appeal
from the same int8 photo model the browser runs (so the inputs at training time and in the app are computed the same way).
It is written as the compact JSON the app loads; `app/models/wait_model.json` in the repository is this file (compare the SHA-1).
The last cell prints every number quoted in the app, the write-up and the video, so each claim can be checked against this run.
""")

code(r"""
import hashlib, gzip
with quiet_lgb(): final = lgb.train(params, lgb.Dataset(X, y, categorical_feature=CAT), 110)
def slim(n):
    if "leaf_value" in n: return {"v": n["leaf_value"]}
    node = {"f": n["split_feature"], "l": slim(n["left_child"]), "r": slim(n["right_child"]), "dl": n["default_left"], "mt": n["missing_type"]}
    if n["decision_type"] == "==": node["cats"] = [int(c) for c in str(n["threshold"]).split("||")]
    else: node["t"] = n["threshold"]
    return node
wm = {"features": list(X.columns), "num_class": 5, "trees": [slim(t["tree_structure"]) for t in final.dump_model()["tree_info"]],
      "classes": ["same day", "1-7 days", "8-30 days", "31-90 days", "not adopted within 100 days"]}
os.makedirs("model", exist_ok=True)
wm_s = json.dumps(wm, separators=(",", ":")); open("model/wait_model.json", "w").write(wm_s); final.save_model("model/wait_model.txt")
print(f"wait_model.json: {len(wm['trees'])} trees, {len(wm_s)/1e6:.2f} MB ({len(gzip.compress(wm_s.encode()))/1e6:.2f} MB gzipped), "
      f"SHA-1 {hashlib.sha1(wm_s.encode()).hexdigest()}")
""")

code(r"""
wr = tab.set_index("lever"); top = cal.iloc[-1]; ar = alloc_tab.iloc[1]
numbers = {
  "listings": len(tr), "rescuers": int(tr.RescuerID.nunique()), "animals": int(tr.Quantity.sum()),
  "cost_total_RM_M": round((care.sum() + vet.sum()) / 1e6, 2), "care_RM_M": round(care.sum() / 1e6, 2), "vet_RM_M": round(vet.sum() / 1e6, 2),
  "long_share_listings": round(share_listings[4], 3), "long_share_care": round(share_care[4], 3),
  "wait_auc": round(roc_auc_score(long_, plong), 3), "wait_auc_ci": [round(np.percentile(boots, 2.5), 3), round(np.percentile(boots, 97.5), 3)],
  "wait_qwk": round(res[-1][2], 3), "wait_logloss": round(res[-1][1], 3),
  "top_decile_pred_obs": [round(top.pred, 3), round(top.obs, 3)],
  "risk_decile_edges": [round(v, 3) for v in np.quantile(plong, np.arange(0.1, 1.0, 0.1))],
  "appeal_quintile_long_pct": [round(v, 1) for v in by_q.values],
  "within_rescuer_pp_ci95": {k: [round(wr.loc[k, "within rescuer"], 2), round(1.96 * wr.loc[k, "within_se"], 2)] for k in ["photo appeal +10", "no photo", "fee charged"]},
  "within_rescuer_n": [len(sub), int(sub.RescuerID.nunique())],
  "replay_10pct": {"our model": round(ar["our model"], 3), "random": round(ar["random"], 3), "most appealing first": round(ar["most appealing first"], 3), "our model 95% CI": ar["our model 95% CI"]},
  "dup_pets_share": round(p4["share_of_pets_in_cross_rescuer_pairs"], 4),
}
print(json.dumps(numbers, indent=1))
""")

md(r"""
## 8. In the browser
- Wait model: the JSON trees above, evaluated in JavaScript; the repository's parity test checks JS against LightGBM to 1e-6.
- Photo model: int8 ONNX, 21.4 MB, about 230 ms per photo on one thread with onnxruntime-web; appeal within about 2 points of PyTorch.
- Photo analysis runs once, when a rescuer creates a campaign. Donors download about 1.1 MB.
- Cost: running costs are about 9% of funds raised in our default scenario, mostly payment fees and staff time; inference is free
  (see the app's Costs page, every assumption editable).

**Limits.** The data are 2019 PetFinder.my listings; the wait model should be retrained on current listings. The within-rescuer results
and the replay are observational; the rollout plan randomises matching to measure the real effect.
""")


def build(out_dir="kernels/until-home", slug="until-home"):
    nb = {"cells": [{"id": f"cell-{i:02d}", "cell_type": t, "metadata": {}, "source": s.splitlines(keepends=True),
                     **({"outputs": [], "execution_count": None} if t == "code" else {})} for i, (t, s) in enumerate(CELLS)],
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}, "nbformat": 4, "nbformat_minor": 5}
    os.makedirs(out_dir, exist_ok=True)
    json.dump(nb, open(f"{out_dir}/{slug}.ipynb", "w", encoding="utf-8"), indent=1)
    json.dump({"id": f"sudharsanvelumani/{slug}", "title": "until-home", "code_file": f"{slug}.ipynb",
               "language": "python", "kernel_type": "notebook", "is_private": True, "enable_gpu": False, "enable_internet": True,
               "dataset_sources": [], "competition_sources": ["petfinder-ai-fur-good"],
               "kernel_sources": ["sudharsanvelumani/until-home-photo-model", "sudharsanvelumani/until-home-duplicate-photos",
                                  "sudharsanvelumani/until-home-backbones-a", "sudharsanvelumani/until-home-backbones-b"], "model_sources": []},
              open(f"{out_dir}/kernel-metadata.json", "w"), indent=2)
    print("built", out_dir, len(CELLS), "cells")


if __name__ == "__main__":
    build()
