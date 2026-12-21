// Evaluates the exported LightGBM multiclass wait model (app/models/wait_model.json) in the browser.
function leaf(node, x) {
  while (node.v === undefined) {
    const v = x[node.f];
    let left;
    if (v === null || v === undefined || Number.isNaN(v)) left = node.dl;
    else if (node.cats) left = node.cats.includes(v);
    else left = v <= node.t;
    node = left ? node.l : node.r;
  }
  return node.v;
}

export function predictProba(model, x) {
  const K = model.num_class, raw = new Array(K).fill(0);
  model.trees.forEach((t, i) => { raw[i % K] += leaf(t, x); });
  const mx = Math.max(...raw), e = raw.map(r => Math.exp(r - mx)), s = e.reduce((a, b) => a + b, 0);
  return e.map(v => v / s);
}

// Expected days of care within the first 100 days: bucket midpoints, capped at 100.
export const BUCKET_DAYS = [0.5, 4, 19, 60, 100];
export const expectedCareDays = p => p.reduce((s, pk, k) => s + pk * BUCKET_DAYS[k], 0);
