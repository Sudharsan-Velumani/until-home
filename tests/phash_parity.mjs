import { readFileSync } from "fs";
import { phashFromGray32, hamming } from "../app/js/phash.js";
const cases = JSON.parse(readFileSync(new URL("./phash_cases.json", import.meta.url)));
let bad = 0, maxd = 0;
for (const c of cases) { const h = phashFromGray32(c.g); const d = hamming(h, c.h); if (d) bad++; maxd = Math.max(maxd, d); }
console.log(`phash parity: ${cases.length - bad}/${cases.length} identical, max distance ${maxd}`);
process.exit(bad ? 1 : 0);
