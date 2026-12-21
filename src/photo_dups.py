"""Photo reuse analysis for the campaign trust check (runs on a Kaggle CPU session).

1. 64-bit perceptual hash (pHash: 32x32 grey, 2-D DCT, 8x8 low frequencies > median) of every
   Adoption Prediction photo (train + test). The same algorithm is ported to JavaScript for the app.
2. All pairs within Hamming distance <= 12, split by relation: same pet, same rescuer (different
   pet), different rescuers. Cross-rescuer reuse is what a scam check would flag.
3. Robustness: Hamming distance between a photo and an edited copy (re-compression, resize, crops,
   rotation, flip, colour change, text banner, border) versus distances between unrelated photos,
   giving the true-positive rate at thresholds with a measured false-positive rate.
4. A contact sheet of sampled cross-rescuer pairs (private output, for checking only; never published).

usage: python photo_dups.py
"""
import glob
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageEnhance, ImageOps
from scipy.fft import dct

T0 = time.time()
rng = np.random.default_rng(0)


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


def phash_img(im):
    """pHash of a PIL image as a Python int (64 bits). Matches app/phash.js."""
    g = np.asarray(im.convert("L").resize((32, 32), Image.BILINEAR), dtype=np.float64)
    d = dct(dct(g, axis=0, norm="ortho"), axis=1, norm="ortho")[:8, :8].ravel()
    bits = d > np.median(d)
    return int("".join("1" if b else "0" for b in bits), 2)


def phash_file(path):
    try:
        with Image.open(path) as im:
            return f"{phash_img(im):016x}", im.size[0], im.size[1]
    except Exception:
        return "", 0, 0


_POP8 = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)


def popcount64(x):
    if hasattr(np, "bitwise_count"):
        return np.bitwise_count(x).astype(np.uint8)
    x = np.ascontiguousarray(x)
    return _POP8[x.view(np.uint8)].reshape(*x.shape, 8).sum(-1, dtype=np.uint8)


ADO = find_dir("petfinder-adoption-prediction")
pets = pd.concat([pd.read_csv(f"{ADO}/train/train.csv").assign(split="train"),
                  pd.read_csv(f"{ADO}/test/test.csv").assign(split="test")], ignore_index=True)
resc = dict(zip(pets.PetID, pets.RescuerID))
paths = sorted(glob.glob(f"{ADO}/train_images/*.jpg") + glob.glob(f"{ADO}/test_images/*.jpg"))
log("photos", len(paths))
if int(os.environ.get("PF_WORKERS", "4")) > 0:
    with Pool(4) as pool:
        out = pool.map(phash_file, paths, chunksize=256)
else:                                   # local Windows dry runs
    out = [phash_file(q) for q in paths]
ph = pd.DataFrame(out, columns=["hex", "w", "hgt"])
ph["path"] = paths
ph["file"] = ph.path.map(os.path.basename)
ph["PetID"] = ph.file.str.rsplit("-", n=1).str[0]
ph["RescuerID"] = ph.PetID.map(resc)
bad = int((ph.hex == "").sum())
ph = ph[ph.hex != ""].reset_index(drop=True)
ph["h"] = [int(x, 16) for x in ph.hex]
log(f"hashed {len(ph)} (unreadable {bad}); median size {int(ph.w.median())}x{int(ph.hgt.median())}")
PUBLIC = "--public" in sys.argv   # public runs write only aggregate results (no photos, IDs or hashes)
if not PUBLIC:
    ph[["file", "PetID", "RescuerID", "w", "hgt", "hex"]].to_csv("phash_PRIVATE.csv", index=False)

# --- all pairs within distance <= 12 -------------------------------------------------------
H = np.array(list(ph.h), dtype=np.uint64)
pet_codes = pd.factorize(ph.PetID)[0]
res_codes = pd.factorize(ph.RescuerID.fillna("?"))[0]
MAXD = 12
rows = []
for i0 in range(0, len(H), 500):
    blk = H[i0:i0 + 500]
    d = popcount64(blk[:, None] ^ H[None, :])
    ii, jj = np.nonzero(d <= MAXD)
    keep = jj > ii + i0
    ii, jj = ii[keep] + i0, jj[keep]
    rows.append(np.stack([ii, jj, d[ii - i0, jj]], 1))
pairs = pd.DataFrame(np.concatenate(rows), columns=["i", "j", "d"])
pairs["relation"] = np.where(pet_codes[pairs.i] == pet_codes[pairs.j], "same pet",
                             np.where(res_codes[pairs.i] == res_codes[pairs.j], "same rescuer", "different rescuers"))
log("pairs within", MAXD, len(pairs))
summary = {"photos": int(len(ph)), "unreadable": bad, "pets_with_photos": int(ph.PetID.nunique()),
           "pairs_by_distance": {}}
for t in [0, 2, 4, 6, 8, 10, 12]:
    sub = pairs[pairs.d <= t]
    cross = sub[sub.relation == "different rescuers"]
    pets_cross = set(ph.PetID.values[cross.i]) | set(ph.PetID.values[cross.j])
    resc_cross = set(ph.RescuerID.values[cross.i]) | set(ph.RescuerID.values[cross.j])
    summary["pairs_by_distance"][t] = {
        **{k: int(v) for k, v in sub.relation.value_counts().items()},
        "pets_in_cross_rescuer_pairs": len(pets_cross),
        "share_of_pets_in_cross_rescuer_pairs": round(len(pets_cross) / ph.PetID.nunique(), 5),
        "rescuers_in_cross_rescuer_pairs": len(resc_cross)}
    log("d <=", t, summary["pairs_by_distance"][t])
if not PUBLIC:
    pairs.to_csv("pairs_d12_PRIVATE.csv.gz", index=False)

# --- contact sheet of cross-rescuer pairs (private check) ----------------------------------
cross = pairs[(pairs.relation == "different rescuers")]
sheet_rows = []
for lo, hi in [(0, 0), (1, 4), (5, 8), (9, 12)]:
    sub = cross[(cross.d >= lo) & (cross.d <= hi)]
    sheet_rows += [(lo, hi, r) for r in sub.sample(min(6, len(sub)), random_state=0).itertuples()]
if sheet_rows and not PUBLIC:
    tw = 160
    sheet = Image.new("RGB", (2 * tw + 10, len(sheet_rows) * (tw + 18)), "white")
    dr = ImageDraw.Draw(sheet)
    for k, (lo, hi, r) in enumerate(sheet_rows):
        for c, idx in enumerate([r.i, r.j]):
            im = ImageOps.contain(Image.open(ph.path[idx]).convert("RGB"), (tw, tw))
            sheet.paste(im, (c * (tw + 10), k * (tw + 18) + 16))
        dr.text((2, k * (tw + 18) + 2), f"d={r.d} ({lo}-{hi})", fill="black")
    sheet.save("cross_rescuer_pairs_PRIVATE.jpg", quality=85)

# --- robustness to edits ---------------------------------------------------------------------
def edits(im):
    w, h = im.size
    out = {}
    buf = "tmp_edit.jpg"
    im.save(buf, quality=50)
    out["jpeg q50"] = Image.open(buf).convert("RGB")
    out["resize 50%"] = im.resize((max(1, w // 2), max(1, h // 2)), Image.BILINEAR)
    out["crop 10%"] = im.crop((int(w * .1), int(h * .1), int(w * .9), int(h * .9)))
    out["crop 20%"] = im.crop((int(w * .2), int(h * .2), int(w * .8), int(h * .8)))
    out["rotate 5deg"] = im.rotate(5, resample=Image.BILINEAR, expand=False, fillcolor=(0, 0, 0))
    out["mirror"] = ImageOps.mirror(im)
    out["colour +30%"] = ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1.3)).enhance(1.3)
    banner = im.copy()
    ImageDraw.Draw(banner).rectangle((0, int(h * .82), w, h), fill=(200, 30, 30))
    out["text banner 18%"] = banner
    out["border 8%"] = ImageOps.expand(im, border=int(min(w, h) * .08), fill=(255, 255, 255))
    return out


firsts = ph.groupby("PetID").head(1)
sample = firsts.sample(min(800, len(firsts)), random_state=1).reset_index(drop=True)
dist = {}
for p, h0 in zip(sample.path, sample.h):
    im = Image.open(p).convert("RGB")
    for name, e in edits(im).items():
        dist.setdefault(name, []).append(bin(phash_img(e) ^ h0).count("1"))
# null: unrelated photos (different rescuers), 2 million random pairs
a = rng.integers(0, len(H), 2_000_000)
b = rng.integers(0, len(H), 2_000_000)
m = res_codes[a] != res_codes[b]
null = popcount64(H[a[m]] ^ H[b[m]])
rob = {"null_pairs": int(m.sum()), "null_quantiles": {q: int(np.quantile(null, q)) for q in [1e-5, 1e-4, 1e-3, 1e-2, 0.5]},
       "per_edit": {}}
for t in [4, 6, 8, 10, 12]:
    fpr = float((null <= t).mean())
    rob["per_edit"][t] = {"fpr": fpr, **{k: round(float((np.array(v) <= t).mean()), 4) for k, v in dist.items()}}
    log("threshold", t, rob["per_edit"][t])
rob["median_distance"] = {k: float(np.median(v)) for k, v in dist.items()}
summary["robustness"] = rob
json.dump(summary, open("photo_dups.json", "w"), indent=1)
if os.path.exists("tmp_edit.jpg"):
    os.remove("tmp_edit.jpg")
log("done")
