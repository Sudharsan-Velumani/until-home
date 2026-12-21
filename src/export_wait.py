"""Train the final wait model on all labelled profiles and export it for the browser (JSON trees)."""
import json, sys
import lightgbm as lgb, numpy as np
sys.argv = [sys.argv[0], "none"]
import importlib.util
spec = importlib.util.spec_from_file_location("wm", "wait_model.py"); wm = importlib.util.module_from_spec(spec)
src = open("wait_model.py", encoding="utf-8").read().split("prior = np.bincount")[0]   # reuse feature code without running experiments
exec(compile(src, "wait_model.py", "exec"), wm.__dict__)
import pandas as pd
pf = pd.read_csv("kernels/pf-photo-export/output/cover_photo_features.csv").set_index("PetID")
X = wm.base_features(wm.tr); X["photo_appeal"] = wm.tr.PetID.map(pf.photo_appeal).values; y = wm.y
params = dict(objective="multiclass", num_class=5, learning_rate=0.03, num_leaves=31, min_child_samples=40,
              feature_fraction=0.7, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, seed=0)
m = lgb.train(params, lgb.Dataset(X, y, categorical_feature=wm.CAT), 110)
dump = m.dump_model()
def slim(n):
    if "leaf_value" in n: return {"v": n["leaf_value"]}
    t = n["threshold"]
    node = {"f": n["split_feature"], "l": slim(n["left_child"]), "r": slim(n["right_child"]),
            "dl": n["default_left"], "mt": n["missing_type"]}
    if n["decision_type"] == "==": node["cats"] = [int(c) for c in str(t).split("||")]
    else: node["t"] = t
    return node
out = {"features": list(X.columns), "num_class": 5, "trees": [slim(t["tree_structure"]) for t in dump["tree_info"]],
       "classes": ["same day", "1-7 days", "8-30 days", "31-90 days", "not adopted within 100 days"]}
json.dump(out, open("app/models/wait_model.json", "w"), separators=(",", ":"))
idx = np.concatenate([np.random.default_rng(0).choice(len(X), 480, replace=False), np.where(X.photo_appeal.isna())[0][:20]])
json.dump({"X": [[None if v != v else v for v in r] for r in X.iloc[idx].values.tolist()], "p": m.predict(X.iloc[idx]).tolist()}, open("tests/wait_cases.json", "w"))
print("trees", len(out["trees"]), "features", len(out["features"]))
