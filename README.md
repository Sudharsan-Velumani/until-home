# Until Home

**Sponsor a rescue animal's care until it is adopted, with the money steered to the animals likely to wait longest.**
An entry to the [PetFinder.my AI Fur Good](https://www.kaggle.com/competitions/petfinder-ai-fur-good) hackathon.

**Live demo:** https://sudharsan-velumani.github.io/until-home/
(Animals, rescuers and sponsors are invented; payments are simulated and nothing is charged.)

## What it does
1. **Wait model.** It predicts how long a listed animal is likely to wait for adoption. LightGBM, trained on 14,993 PetFinder.my
   listings and validated on rescuers it never saw: AUC 0.79 for "not adopted within 100 days", QWK 0.43, well calibrated.
2. **Care budget.** The prediction becomes itemised needs: missing vaccination, deworming and sterilisation at public Malaysian clinic
   prices, plus food and care per expected day. Donors sponsor single days or items.
3. **Steered matching.** A sponsor's 1:1 match goes to animals with a high predicted risk of a long wait. In a replay of past listings,
   76% of a pool worth 10% of all care budgets reached animals that really waited 100+ days. Random order reached 33%, and funding
   the most appealing photos first reached 12%.
4. **Photo coach.** A DINOv2-based photo model (int8 ONNX, 21 MB) scores cover-photo appeal and 12 quality checks in the browser.
   Comparing listings by the same rescuer, each +10 points of appeal went with 7 points lower risk of a 100+ day wait. Description
   length and vaccination showed no reliable effect, so the app does not claim they help.
5. **Trust check.** A perceptual hash plus image embeddings flag photos reused from other campaigns. 1.8% of PetFinder pets shared an
   identical photo with another rescuer's listing. Goal checks and card-testing limits protect checkout.

Everything runs in the visitor's browser. The site is static, inference costs nothing, and photos never leave the device.
Running costs come to about 9% of funds raised, mostly payment fees and staff time (see the app's **Costs** page).
How PetFinder.my would operate it, including a randomised rollout to measure the real effect, is in [OPERATIONS.md](OPERATIONS.md).

## Repository
| Path | Contents |
|---|---|
| `app/` | The web app (plain HTML/CSS/JS modules, no build step). Deployed to GitHub Pages by `.github/workflows/pages.yml` |
| `app/models/` | `wait_model.json` (LightGBM trees as JSON), `photo_int8.onnx`, `labels.json`, precomputed demo-photo results |
| `src/` | Data science: photo backbone benchmark, duplicate search, photo-model export, wait model, impact analyses |
| `notebook/` | Builds the competition notebook: it reproduces every number and exports `app/models/wait_model.json` (same SHA-1) |
| `kernels/build_nb.py` | Wraps scripts into Kaggle notebooks (all training ran on Kaggle's free CPU/GPU) |
| `tests/`, `tests_browser/` | Parity tests: the JavaScript ports match Python/LightGBM/PyTorch |
| `tools/` | `dev_server.py` (local server without caching), `stamp.py` (content-hash cache-busting; run after editing `app/`) |

Run locally: `python tools/dev_server.py 8765 app`, then open http://localhost:8765.

## Data
The models were trained on the Kaggle PetFinder.my Adoption Prediction and Pawpularity datasets. Following the competition rules,
**no competition data is in this repository**: no rows, photos or derived per-listing files. Only the trained weights are included.
Demo photos come from the Oxford-IIIT Pet Dataset (CC BY-SA 4.0, see `app/assets/demo/CREDITS.json`).

## Licence
Code: MIT ([LICENSE](LICENSE)). Documentation: CC BY 4.0. Third-party components: [THIRD_PARTY.md](THIRD_PARTY.md).
Not affiliated with PetFinder.my.
