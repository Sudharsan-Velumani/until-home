"""Write tests/wait_cases.json (PRIVATE: competition rows) from the LightGBM text model exported by the public notebook.

The deployed app/models/wait_model.json is the notebook's JSON export; this script gives the JS parity test inputs and the
matching LightGBM predictions for that same model. Inputs are local listing rows with random cover-photo appeal values
(missing when the listing has no photo): any values work, the point is that JS and LightGBM agree on identical inputs.
Usage: python src/wait_cases_from_model.py <notebook output>/model/wait_model.txt
"""
import importlib.util
import json
import os
import sys

import lightgbm as lgb
import numpy as np
import pandas as pd

model_txt = sys.argv[1]
sys.argv = [sys.argv[0], "none"]
WM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wait_model.py")   # expects data/petfinder-adoption-prediction in the working directory
spec = importlib.util.spec_from_file_location("wm", WM)
wm = importlib.util.module_from_spec(spec)
src = open(WM, encoding="utf-8").read().split("prior = np.bincount")[0]
exec(compile(src, WM, "exec"), wm.__dict__)
X = wm.base_features(wm.tr)
X["photo_appeal"] = np.where(wm.tr.PhotoAmt.values > 0, np.random.default_rng(1).uniform(15, 70, len(X)), np.nan)
b = lgb.Booster(model_file=model_txt)
assert b.feature_name() == list(X.columns), (b.feature_name(), list(X.columns))
idx = np.concatenate([np.random.default_rng(0).choice(len(X), 480, replace=False), np.where(X.photo_appeal.isna())[0][:20]])
p = b.predict(X.iloc[idx])
json.dump({"X": [[None if v != v else v for v in r] for r in X.iloc[idx].values.tolist()], "p": p.tolist()},
          open("tests/wait_cases.json", "w"))
print("cases", len(idx), "trees", b.num_trees())
