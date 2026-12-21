# Third-party components

| Component | Where | Licence |
|---|---|---|
| onnxruntime-web 1.31.1 (Microsoft) | `app/vendor/ort/`, unmodified from npm | MIT |
| DINOv2 ViT-S/14 weights (Meta), via timm | basis of `app/models/photo_int8.onnx` (int8, with our linear heads) | Apache-2.0 |
| Oxford-IIIT Pet Dataset images (Parkhi et al. 2012) | `app/assets/demo/*.jpg`, resized; see `CREDITS.json` | CC BY-SA 4.0 |

The photo heads were trained on the PetFinder.my Pawpularity data and the wait model on the PetFinder.my Adoption Prediction data
(Kaggle). No rows, photos or files from those datasets are included in this repository; only trained weights, which the
competition hosts allow to be open-sourced.
