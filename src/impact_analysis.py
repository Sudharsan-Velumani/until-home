"""Impact analyses for the write-up (PetFinder.my Adoption Prediction train set, 14,993 profiles).

A. Which listing changes go with shorter waits, comparing listings by the SAME rescuer (rescuer fixed effects,
   linear probability model, standard errors clustered by rescuer), against the naive cross-rescuer comparison.
B. What waiting costs: care cost per listing from observed wait band x daily cost + missing vet care.
C. Who gets the sponsor money: fixed match pool given out by (i) random order, (ii) photo appeal (proxy for donor
   attention: Pawpularity is built from page-view statistics), (iii) our out-of-fold P(wait > 100 days), (iv) oracle.
D. Out-of-fold wait model quality with rescuer-bootstrap confidence intervals and calibration.

Observational data: A gives associations after removing rescuer-level confounding, not randomised effects.
usage: python impact_analysis.py        (QUICK=1 for a fast local dry run)
"""
import glob
import json
import os
import sys
import time

import numpy as np
import pandas as pd

T0 = time.time()
QUICK = os.environ.get("QUICK") == "1"
log = lambda *a: print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def find_dir(name):
    for root in ["data", "/kaggle/input/petfinder-ai-fur-good", "/kaggle/input/competitions/petfinder-ai-fur-good"]:
        if os.path.isdir(os.path.join(root, name)):
            return os.path.join(root, name)
    for root, dirs, _ in os.walk("/kaggle/input"):
        if name in dirs:
            return os.path.join(root, name)
        if root.count(os.sep) > 4:
            dirs[:] = []
    raise FileNotFoundError(name)


ADO = find_dir("petfinder-adoption-prediction")
if not os.path.isdir("data/petfinder-adoption-prediction"):           # wait_model.py reads this relative path
    os.makedirs("data", exist_ok=True)
    os.symlink(ADO, "data/petfinder-adoption-prediction")
sys.argv = [sys.argv[0], "none"]
wm = type(sys)("wm")
src = open("wait_model.py", encoding="utf-8").read().split("prior = np.bincount")[0]
exec(compile(src, "wait_model.py", "exec"), wm.__dict__)
import lightgbm as lgb
from sklearn.metrics import roc_auc_score

cand = glob.glob("kernels/pf-photo-export/output/cover_photo_features.csv") + \
    glob.glob("/kaggle/input/**/cover_photo_features.csv", recursive=True)
pf = pd.read_csv(cand[0]).set_index("PetID")
tr = wm.tr.copy()
tr["appeal"] = tr.PetID.map(pf.photo_appeal)
y = wm.y
long_ = (y == 4).astype(float)
log("rows", len(tr), "rescuers", tr.RescuerID.nunique(), "photo appeal available", int(tr.appeal.notna().sum()))
R = {}

# ---------------------------------------------------------------- D. out-of-fold wait model
X = wm.base_features(tr)
X["photo_appeal"] = tr.appeal.values
params = dict(objective="multiclass", num_class=5, learning_rate=0.03, num_leaves=31, min_child_samples=40,
              feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, seed=0)
oof = np.zeros((len(X), 5))
for k, (a, b) in enumerate(wm.folds):
    m = lgb.train(params, lgb.Dataset(X.iloc[a], y[a], categorical_feature=wm.CAT), 40 if QUICK else 110)
    oof[b] = m.predict(X.iloc[b])
plong = oof[:, 4]
rng = np.random.default_rng(0)
resc = tr.RescuerID.values
ur, inv = np.unique(resc, return_inverse=True)
members = [np.where(inv == g)[0] for g in range(len(ur))]


def boot(stat, n=100 if QUICK else 1000):
    vals = []
    for _ in range(n):
        idx = np.concatenate([members[g] for g in rng.integers(0, len(ur), len(ur))])
        vals.append(stat(idx))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


auc = roc_auc_score(long_, plong)
R["oof"] = {"auc_long": auc, "auc_long_ci": boot(lambda i: roc_auc_score(long_[i], plong[i])),
            "calibration_deciles": []}
dec = pd.qcut(plong, 10, labels=False)
for d in range(10):
    s = dec == d
    R["oof"]["calibration_deciles"].append({"decile": d + 1, "pred": float(plong[s].mean()), "obs": float(long_[s].mean()),
                                            "pred_max": float(plong[s].max())})
log("OOF AUC long", round(auc, 4), R["oof"]["auc_long_ci"])
for c in R["oof"]["calibration_deciles"]:
    log(f"  decile {c['decile']:2d} predicted {c['pred']:.3f} observed {c['obs']:.3f}")

# ---------------------------------------------------------------- B. cost of waiting (mirrors app/js/budget.js)
BUCKET_DAYS = np.array([0.5, 4, 19, 60, 100])
is_cat = tr.Type.values == 2
size = tr.MaturitySize.clip(1, 4).values - 1
daily = np.where(is_cat, np.array([3, 3, 4, 4])[size], np.array([2.5, 4, 7, 10])[size])
qty = tr.Quantity.values
vet = (np.where(tr.Vaccinated.values != 1, np.where(is_cat, 50, 60) * np.where(tr.Age.values < 4, 2, 1), 0)
       + np.where(tr.Dewormed.values != 1, 15, 0)
       + np.where(tr.Sterilized.values != 1, np.where(is_cat, 120, 250), 0)
       + np.where(tr.Health.values == 2, 150, np.where(tr.Health.values == 3, 800, 0))) * qty
care_obs = daily * qty * BUCKET_DAYS[y]
care_pred = daily * qty * (oof @ BUCKET_DAYS)
cost_obs = care_obs + vet
R["cost"] = {
    "total_rm": float(cost_obs.sum()), "care_rm": float(care_obs.sum()), "vet_rm": float(vet.sum()),
    "median_per_listing": float(np.median(cost_obs)), "mean_per_listing": float(cost_obs.mean()),
    "share_listings_long": float(long_.mean()),
    "share_care_cost_from_long": float(care_obs[y == 4].sum() / care_obs.sum()),
    "share_total_cost_from_long": float(cost_obs[y == 4].sum() / cost_obs.sum()),
    "mean_cost_long": float(cost_obs[y == 4].mean()), "mean_cost_week": float(cost_obs[y <= 1].mean()),
    "animals": int(qty.sum()),
    "pred_vs_obs_care_corr": float(np.corrcoef(care_pred, care_obs)[0, 1]),
}
log("cost:", {k: round(v, 3) for k, v in R["cost"].items()})

# ---------------------------------------------------------------- C. who gets the sponsor money
need = care_pred + vet                       # the campaign goal the app would show
pool_shares = [0.05, 0.10, 0.20]
appeal_f = tr.appeal.fillna(tr.appeal.min()).values      # no photo = least attention


def allocate(order, pool, nv=None):
    nv = need if nv is None else nv
    funded = np.zeros(len(nv), bool)
    spent = np.cumsum(nv[order])
    funded[order[spent <= pool]] = True
    return funded


R["allocation"] = []
for ps in pool_shares:
    pool = ps * need.sum()
    rows = {}
    for name, order in [("appeal_first", np.argsort(-appeal_f, kind="stable")), ("our_need_rank", np.argsort(-plong, kind="stable")),
                        ("oracle", np.argsort(-(long_ + 1e-6 * plong), kind="stable"))]:
        f = allocate(order, pool)
        rows[name] = {"animals_funded": int(f.sum()), "share_funded_long": float(long_[f].mean()),
                      "share_money_to_long": float(need[f & (y == 4)].sum() / need[f].sum())}
    rnd = [allocate(rng.permutation(len(need)), pool) for _ in range(50 if QUICK else 300)]
    rows["random"] = {"animals_funded": float(np.mean([f.sum() for f in rnd])),
                      "share_funded_long": float(np.mean([long_[f].mean() for f in rnd])),
                      "share_money_to_long": float(np.mean([need[f & (y == 4)].sum() / need[f].sum() for f in rnd]))}
    ours = np.argsort(-plong, kind="stable")
    rows["our_need_rank"]["share_money_to_long_ci"] = boot(
        lambda i: (lambda f: need[i][f & (y[i] == 4)].sum() / need[i][f].sum())(allocate(np.argsort(-plong[i], kind="stable"), ps * need[i].sum(), need[i])),
        n=50 if QUICK else 300)
    R["allocation"].append({"pool_share": ps, "pool_rm": float(pool), **rows})
    log(f"pool {ps:.0%} (RM{pool:,.0f}):", {k: (round(v["share_money_to_long"], 3), v["animals_funded"]) for k, v in rows.items()})

# ---------------------------------------------------------------- A. within-rescuer associations
def design(df):
    d = pd.DataFrame(index=df.index)
    has_photo = df.appeal.notna()
    d["appeal_per10"] = np.where(has_photo, (df.appeal - df.appeal.mean()) / 10, 0)
    d["no_photo"] = (~has_photo).astype(float)
    p = df.PhotoAmt
    d["photos_2_3"] = ((p >= 2) & (p <= 3)).astype(float)
    d["photos_4_5"] = ((p >= 4) & (p <= 5)).astype(float)
    d["photos_6plus"] = (p >= 6).astype(float)
    w = df.Description.fillna("").str.split().str.len().fillna(0)
    d["desc_20_49w"] = ((w >= 20) & (w < 50)).astype(float)
    d["desc_50_99w"] = ((w >= 50) & (w < 100)).astype(float)
    d["desc_100w_plus"] = (w >= 100).astype(float)
    for col, nm in [("Vaccinated", "vaccinated"), ("Dewormed", "dewormed"), ("Sterilized", "sterilised")]:
        d[nm + "_yes"] = (df[col] == 1).astype(float)
        d[nm + "_unsure"] = (df[col] == 3).astype(float)
    d["named"] = X.loc[df.index, "named"].astype(float)
    d["video"] = (df.VideoAmt > 0).astype(float)
    d["fee_charged"] = (df.Fee > 0).astype(float)
    # controls
    d["c_log_age"] = np.log1p(df.Age)
    d["c_cat"] = (df.Type == 2).astype(float)
    d["c_mixed"] = X.loc[df.index, "mixed"].astype(float)
    d["c_log_qty"] = np.log(df.Quantity)
    d["c_ncolors"] = X.loc[df.index, "n_colors"].astype(float)
    for col in ["Gender", "MaturitySize", "FurLength", "Health", "Color1", "State"]:
        dm = pd.get_dummies(df[col], prefix="c_" + col, drop_first=True, dtype=float)
        d = d.join(dm)
    return d


def ols_cluster(Xm, yv, g):
    XtX_inv = np.linalg.pinv(Xm.T @ Xm)
    beta = XtX_inv @ Xm.T @ yv
    u = yv - Xm @ beta
    G = len(np.unique(g))
    S = pd.DataFrame(Xm * u[:, None]).groupby(g).sum().values
    meat = S.T @ S
    n, k = Xm.shape
    V = XtX_inv @ meat @ XtX_inv * G / (G - 1) * (n - 1) / max(1, n - k)
    return beta, np.sqrt(np.clip(np.diag(V), 0, None))


LEVERS = ["appeal_per10", "no_photo", "photos_2_3", "photos_4_5", "photos_6plus", "desc_20_49w", "desc_50_99w",
          "desc_100w_plus", "vaccinated_yes", "vaccinated_unsure", "dewormed_yes", "dewormed_unsure", "sterilised_yes",
          "sterilised_unsure", "named", "video", "fee_charged"]
multi = tr.RescuerID.map(tr.RescuerID.value_counts()) >= 2
sub = tr[multi]
D = design(sub)
gid = sub.RescuerID.values
yl = long_[multi.values] * 100                 # percentage points
ys = y[multi.values].astype(float)             # adoption-speed band 0..4
R["within_rescuer"] = {"rows": int(len(sub)), "rescuers": int(sub.RescuerID.nunique()), "outcomes": {}}
Dc = D.copy()
keep = Dc.columns[Dc.std() > 0]
Dc = Dc[keep]
dm = Dc - Dc.groupby(gid).transform("mean")
dm = dm.loc[:, dm.abs().sum() > 1e-9]
for oname, yv in [("pp_not_adopted_100d", yl), ("speed_band", ys)]:
    out = {}
    # naive: same sample, no rescuer effects (intercept added)
    Xn = np.column_stack([np.ones(len(Dc)), Dc.values])
    bn, sn = ols_cluster(Xn, yv, gid)
    yd = yv - pd.Series(yv).groupby(gid).transform("mean").values
    bf, sf = ols_cluster(dm.values, yd, gid)
    for lv in LEVERS:
        rec = {}
        if lv in Dc.columns:
            j = list(Dc.columns).index(lv) + 1
            rec["naive"], rec["naive_se"] = float(bn[j]), float(sn[j])
        if lv in dm.columns:
            j = list(dm.columns).index(lv)
            rec["within"], rec["within_se"] = float(bf[j]), float(sf[j])
            rec["within_rows_varying"] = int((sub.assign(v=D[lv].values).groupby("RescuerID").v.transform("std") > 0).sum())
        out[lv] = rec
    R["within_rescuer"]["outcomes"][oname] = out
    log(f"{oname}: lever  naive (se)  ->  within-rescuer (se)")
    for lv, r in out.items():
        if "within" in r:
            log(f"  {lv:18s} {r['naive']:+7.2f} ({r['naive_se']:.2f})  ->  {r['within']:+7.2f} ({r['within_se']:.2f})"
                f"   rows with within-rescuer variation {r['within_rows_varying']}")

# photo appeal within rescuer, among pets that have a photo, by quintile (non-parametric check)
ph = sub[sub.appeal.notna()].copy()
ph["long"] = long_[multi.values][sub.appeal.notna().values]
ph["q"] = pd.qcut(ph.appeal, 5, labels=False)
ph["long_dm"] = ph.long - ph.groupby("RescuerID").long.transform("mean")
R["within_rescuer"]["appeal_quintile_long_dm_pp"] = (ph.groupby("q").long_dm.mean() * 100).round(2).tolist()
log("appeal quintile, within-rescuer deviation in % not adopted:", R["within_rescuer"]["appeal_quintile_long_dm_pp"])

json.dump(R, open("impact_results.json", "w"), indent=1)
pd.DataFrame({"PetID": tr.PetID, "plong_oof": plong.round(4), "need_rm": need.round(1)}).to_csv("oof_need_PRIVATE.csv", index=False)
log("done")
