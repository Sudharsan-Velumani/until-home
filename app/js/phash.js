// Perceptual hash (pHash), the same algorithm as photo_dups.py:
// 32x32 grey (ITU-R 601 luma), orthonormal 2-D DCT-II, 8x8 lowest frequencies, bit = value > median.
// Returns a 16-character hex string (64 bits).

const N = 32;
const COS = (() => {
  const c = new Float64Array(N * N);
  for (let k = 0; k < N; k++) {
    const s = k === 0 ? Math.sqrt(1 / N) : Math.sqrt(2 / N);
    for (let n = 0; n < N; n++) c[k * N + n] = s * Math.cos((Math.PI * (2 * n + 1) * k) / (2 * N));
  }
  return c;
})();

/** pHash of a 32x32 grey image given as a length-1024 array (row-major). */
export function phashFromGray32(g) {
  // DCT over rows (axis 0) then columns (axis 1); only the first 8 outputs of each are needed.
  const tmp = new Float64Array(8 * N); // tmp[k][x] = sum_y COS[k][y] * g[y][x]
  for (let k = 0; k < 8; k++)
    for (let x = 0; x < N; x++) {
      let s = 0;
      for (let y = 0; y < N; y++) s += COS[k * N + y] * g[y * N + x];
      tmp[k * N + x] = s;
    }
  const d = new Float64Array(64);
  for (let k = 0; k < 8; k++)
    for (let l = 0; l < 8; l++) {
      let s = 0;
      for (let x = 0; x < N; x++) s += COS[l * N + x] * tmp[k * N + x];
      d[k * 8 + l] = s;
    }
  const sorted = Array.from(d).sort((a, b) => a - b);
  const median = (sorted[31] + sorted[32]) / 2;
  let hex = "";
  for (let i = 0; i < 64; i += 4) {
    let nib = 0;
    for (let b = 0; b < 4; b++) nib = (nib << 1) | (d[i + b] > median ? 1 : 0);
    hex += nib.toString(16);
  }
  return hex;
}

/** Hamming distance between two 16-hex-digit hashes. */
export function hamming(a, b) {
  let d = 0;
  for (let i = 0; i < 16; i++) {
    let x = parseInt(a[i], 16) ^ parseInt(b[i], 16);
    while (x) { d += x & 1; x >>= 1; }
  }
  return d;
}

/** pHash of an image element/bitmap in the browser (box-filtered down to 32x32). */
export function phashImage(img) {
  const w = img.naturalWidth || img.width, h = img.naturalHeight || img.height;
  const S = 256; // smooth canvas downscale first, then an exact box filter to 32x32
  const cv = document.createElement("canvas");
  cv.width = S; cv.height = S;
  const ctx = cv.getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, 0, 0, w, h, 0, 0, S, S);
  const px = ctx.getImageData(0, 0, S, S).data;
  const g = new Float64Array(N * N), f = S / N;
  for (let y = 0; y < S; y++)
    for (let x = 0; x < S; x++) {
      const i = (y * S + x) * 4;
      g[((y / f) | 0) * N + ((x / f) | 0)] += (px[i] * 299 + px[i + 1] * 587 + px[i + 2] * 114) / 1000;
    }
  for (let i = 0; i < g.length; i++) g[i] /= f * f;
  return phashFromGray32(g);
}

export const PHASH_MATCH_MAX_DISTANCE = 4; // chosen on 72,776 PetFinder photos (see notebook)
