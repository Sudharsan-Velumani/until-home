import { readFileSync } from "fs";
import { encode } from "../app/js/features.js";
const c = JSON.parse(readFileSync(new URL("./features_cases.json", import.meta.url)));
let bad = 0;
c.forms.forEach((f, i) => { const x = encode(f, c.names); x.forEach((v, j) => { if (Math.abs(v - c.X[i][j]) > 1e-9) { if (bad < 8) console.log("row", i, c.names[j], "js", v, "py", c.X[i][j]); bad++; } }); });
console.log(`features parity: ${c.forms.length} rows x ${c.names.length} features, mismatches ${bad}`);
process.exit(bad ? 1 : 0);
