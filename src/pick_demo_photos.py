"""Candidate demo photos from the Oxford-IIIT Pet Dataset (CC BY-SA 4.0), via the Hugging Face copy timm/oxford-iiit-pet.
Writes a few resized candidates per breed plus a contact sheet; the final ~15 are picked by eye.
"""
import io
import json
import os
import subprocess
import sys

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "datasets"], check=False)
from datasets import load_dataset
from PIL import Image, ImageDraw

WANT = ["bombay", "british_shorthair", "egyptian_mau", "abyssinian", "bengal", "russian_blue", "siamese", "birman",
        "beagle", "basset", "staffordshire", "pit_bull", "shiba", "samoyed", "german_shorthaired", "miniature_pinscher",
        "chihuahua", "english_cocker", "pomeranian"]
PER = 6
os.makedirs("cand", exist_ok=True)
picked, sheet = [], []
for split in ["test", "train"]:
    ds = load_dataset("timm/oxford-iiit-pet", split=split)
    print(split, ds.features, flush=True)
    names = ds.features["label"].names
    for i, ex in enumerate(ds):
        lab = names[ex["label"]].lower().replace(" ", "_")
        key = next((w for w in WANT if w in lab), None)
        if key is None or sum(p["key"] == key for p in picked) >= PER:
            continue
        im = ex["image"].convert("RGB")
        w, h = im.size
        if min(w, h) < 400 or not 0.7 <= w / h <= 1.6:
            continue
        s = 800 / max(w, h)
        if s < 1:
            im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
        fn = f"cand/{key}_{sum(p['key'] == key for p in picked)}.jpg"
        im.save(fn, quality=85)
        picked.append({"key": key, "file": fn, "split": split, "index": i, "label": names[ex["label"]],
                       "image_id": ex.get("image_id")})
    if all(sum(p["key"] == w for p in picked) >= PER for w in WANT):
        break
json.dump(picked, open("candidates.json", "w"), indent=1)
# contact sheet: one row per breed
th = 160
rows = [w for w in WANT if any(p["key"] == w for p in picked)]
cs = Image.new("RGB", (PER * th, len(rows) * (th + 14)), "white")
d = ImageDraw.Draw(cs)
for r, w in enumerate(rows):
    for c, p in enumerate([p for p in picked if p["key"] == w]):
        im = Image.open(p["file"]); im.thumbnail((th, th))
        cs.paste(im, (c * th, r * (th + 14) + 14))
        d.text((c * th + 2, r * (th + 14)), os.path.basename(p["file"]), fill="black")
cs.save("contact_sheet.jpg", quality=80)
print("candidates", len(picked), {w: sum(p["key"] == w for p in picked) for w in WANT})
