"""Adoption wait model experiments (local, small data).

Target: AdoptionSpeed 0..4 (same day, 1-7 days, 8-30 days, 31-90 days, not adopted within 100 days).
Only features a rescuer's listing form (or the browser) can provide are used.
Validation: 5-fold GroupKFold by RescuerID (the original test set had disjoint rescuers).
Metrics: multiclass log loss, QWK (expected value rounded with tuned cut points, tuned in-fold),
AUC for "not adopted within 100 days", calibration of that probability.

usage: python wait_model.py [variant ...]
"""
import json
import re
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import cohen_kappa_score, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold

D = "data/petfinder-adoption-prediction"
tr = pd.read_csv(f"{D}/train/train.csv")
te = pd.read_csv(f"{D}/test/test.csv")
allp = pd.concat([tr, te], ignore_index=True)
rc = allp.RescuerID.value_counts()
y = tr.AdoptionSpeed.values
groups = tr.RescuerID.values
folds = list(GroupKFold(5).split(tr, y, groups))
GENERIC = re.compile(r"^(no name|none|nil|puppy|puppies|kitten|kittens|kitty|cat|dog|baby|unknown|-|\.)?$", re.I)


def base_features(df):
    f = pd.DataFrame(index=df.index)
    f["type"] = df.Type
    f["age"] = df.Age
    f["breed1"] = df.Breed1
    f["mixed"] = ((df.Breed1 == 307) | ((df.Breed2 != 0) & (df.Breed2 != df.Breed1))).astype(int)
    f["gender"] = df.Gender
    f["color1"] = df.Color1
    f["n_colors"] = (df[["Color1", "Color2", "Color3"]] > 0).sum(1)
    f["maturity"] = df.MaturitySize
    f["fur"] = df.FurLength
    f["vacc"] = df.Vaccinated
    f["dewormed"] = df.Dewormed
    f["sterilized"] = df.Sterilized
    f["health"] = df.Health
    f["quantity"] = df.Quantity
    f["fee"] = df.Fee
    f["state"] = df.State
    f["videos"] = df.VideoAmt
    f["photos"] = df.PhotoAmt
    desc = df.Description.fillna("")
    f["desc_len"] = desc.str.len()
    f["desc_words"] = desc.str.split().str.len().fillna(0)
    f["desc_cjk"] = desc.str.contains(r"[一-鿿]").astype(int)
    f["named"] = (~df.Name.fillna("").str.strip().str.match(GENERIC)).astype(int)
    f["rescuer_listings"] = df.RescuerID.map(rc).values
    return f


CAT = ["type", "breed1", "gender", "color1", "state"]


def tfidf_svd(k, fit_text):
    vec = TfidfVectorizer(min_df=5, max_features=5000, sublinear_tf=True, token_pattern=r"(?u)\b\w\w+\b")
    X = vec.fit_transform(fit_text)
    svd = TruncatedSVD(k, random_state=0).fit(X)
    return vec, svd


def qwk_cuts(pred, yy):
    """Cut points for rounding an expected value to 0..4, chosen to maximise QWK (coordinate search)."""
    cuts = np.array([0.5, 1.5, 2.5, 3.5])
    for _ in range(3):
        for i in range(4):
            best, bv = cuts[i], -1
            lo = cuts[i - 1] + 0.01 if i else 0.0
            hi = cuts[i + 1] - 0.01 if i < 3 else 4.0
            for c in np.linspace(lo, hi, 60):
                cc = cuts.copy()
                cc[i] = c
                v = cohen_kappa_score(yy, np.digitize(pred, cc), weights="quadratic")
                if v > bv:
                    best, bv = c, v
            cuts[i] = best
    return cuts


def run(variant):
    X = base_features(tr)
    extra = []
    if "text" in variant:
        k = 16
        txt_all = allp.Description.fillna("")
        vec, svd = tfidf_svd(k, txt_all)                 # unsupervised, fit on all descriptions
        Z = svd.transform(vec.transform(tr.Description.fillna("")))
        for j in range(k):
            X[f"txt{j}"] = Z[:, j]
    if "norescuer" in variant:
        X = X.drop(columns=["rescuer_listings"])
    if "ageonly" in variant:
        X = X[["type", "age"]]
    cats = [c for c in CAT if c in X.columns]
    params = dict(objective="multiclass", num_class=5, learning_rate=0.03, num_leaves=31, min_child_samples=40,
                  feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, seed=0)
    oof = np.zeros((len(tr), 5))
    iters = []
    for tri, vai in folds:
        dtr = lgb.Dataset(X.iloc[tri], y[tri], categorical_feature=cats)
        dva = lgb.Dataset(X.iloc[vai], y[vai], categorical_feature=cats)
        m = lgb.train(params, dtr, 3000, valid_sets=[dva], callbacks=[lgb.early_stopping(100, verbose=False)])
        oof[vai] = m.predict(X.iloc[vai], num_iteration=m.best_iteration)
        iters.append(m.best_iteration)
    ev = oof @ np.arange(5)
    # QWK with cut points tuned on the other folds only (honest)
    q_pred = np.zeros(len(tr), dtype=int)
    for tri, vai in folds:
        cuts = qwk_cuts(ev[tri], y[tri])
        q_pred[vai] = np.digitize(ev[vai], cuts)
    p4 = oof[:, 4]
    bins = pd.qcut(p4, 10, labels=False, duplicates="drop")
    calib = pd.DataFrame({"p": p4, "y": (y == 4)}).groupby(bins).mean().round(3)
    res = {"variant": variant, "n_features": X.shape[1], "best_iters": iters,
           "logloss": round(log_loss(y, oof), 4),
           "qwk": round(cohen_kappa_score(y, q_pred, weights="quadratic"), 4),
           "auc_not_adopted_100d": round(roc_auc_score(y == 4, p4), 4),
           "calibration_deciles": calib.values.tolist()}
    if variant == "base":
        imp = pd.Series(m.feature_importance("gain"), index=X.columns).sort_values(ascending=False)
        res["top_gain"] = (imp / imp.sum()).round(3).head(12).to_dict()
    return res, oof


prior = np.bincount(y, minlength=5) / len(y)
print("baseline prior: logloss", round(log_loss(y, np.tile(prior, (len(y), 1))), 4),
      "| majority QWK 0 | P(4) prior", round(prior[4], 3))
for v in (sys.argv[1:] or ["ageonly", "base", "base+text", "base+norescuer"]):
    r, oof = run(v)
    print(json.dumps(r))
    np.save(f"oof_{v.replace('+', '_')}.npy", oof)
