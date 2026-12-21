Parity tests: the JavaScript ports must match the Python/LightGBM originals exactly.
The case files (`*_cases.json`) are generated from competition data by `src/export_wait.py` and the feature/pHash exporters
and are not redistributed. Generate them locally with the competition data, then run `node tests/wait_parity.mjs` etc.
Results we got: pHash 200/200 identical; wait model max difference 1.1e-16 on 500 rows; feature encoder 0 mismatches on 400 x 23.
