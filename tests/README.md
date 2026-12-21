Parity tests: the JavaScript ports must match the Python/LightGBM originals exactly.
The case files (`*_cases.json`) contain competition rows, so they are not redistributed. Generate them locally with the
competition data: `src/wait_cases_from_model.py <notebook output>/model/wait_model.txt` for the wait model (the competition
notebook exports `wait_model.json`, the file the app loads, and `wait_model.txt` for LightGBM), then `node tests/wait_parity.mjs`.
Results we got: pHash 200/200 identical; wait model max difference 1.1e-16 on 500 rows; feature encoder 0 mismatches on 400 x 23.
