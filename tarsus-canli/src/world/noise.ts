import * as T from 'three';

/** Ruido fractal repetible: R,G = fbm a dos escalas; B,A = celdas y grano. */
export function noiseTexture(size = 512): T.DataTexture {
  const rnd = mulberry(7), out = new Uint8Array(size * size * 4);
  const layer = (freqs: number[]) => {
    const f = new Float32Array(size * size);
    let amp = 1, sum = 0;
    for (const n of freqs) {
      const g = Float32Array.from({ length: n * n }, () => rnd());
      for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
        const u = (x / size) * n, v = (y / size) * n, i = Math.floor(u), j = Math.floor(v);
        const s = smooth(u - i), t = smooth(v - j), i1 = (i + 1) % n, j1 = (j + 1) % n;
        f[y * size + x]! += amp * ((g[j * n + i]! * (1 - s) + g[j * n + i1]! * s) * (1 - t) + (g[j1 * n + i]! * (1 - s) + g[j1 * n + i1]! * s) * t);
      }
      sum += amp; amp *= 0.55;
    }
    return f.map((v) => v / sum);
  };
  const ch = [layer([4, 8, 16, 32, 64, 128]), layer([8, 16, 32, 64, 128, 256]), layer([16, 32]), layer([256, 512])];
  ch.forEach((f, c) => f.forEach((v, i) => { out[i * 4 + c] = Math.max(0, Math.min(255, (v - 0.5) * 1.5 * 255 + 128)); }));
  const t = new T.DataTexture(out, size, size, T.RGBAFormat);
  t.wrapS = t.wrapT = T.RepeatWrapping;
  t.magFilter = T.LinearFilter; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}
const smooth = (t: number) => t * t * (3 - 2 * t);
const mulberry = (a: number) => () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
