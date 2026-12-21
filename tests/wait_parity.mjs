import { readFileSync } from "fs";
import { predictProba } from "../app/js/waitmodel.js";
const model = JSON.parse(readFileSync(new URL("../app/models/wait_model.json", import.meta.url)));
const c = JSON.parse(readFileSync(new URL("./wait_cases.json", import.meta.url)));
let maxErr = 0;
c.X.forEach((x, i) => predictProba(model, x).forEach((p, k) => { maxErr = Math.max(maxErr, Math.abs(p - c.p[i][k])); }));
console.log(`wait model parity: ${c.X.length} rows, max |p_js - p_lgbm| = ${maxErr.toExponential(2)}`);
process.exit(maxErr < 1e-6 ? 0 : 1);
