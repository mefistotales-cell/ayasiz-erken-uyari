/// <reference lib="webworker" />
/**
 * Decodifica teselas de relieve y devuelve, por tesela:
 *  - grid: (N+1)² alturas en metros para la malla
 *  - shade: 256² RGBA con pendiente x, pendiente z, agua (altura 0) y concavidad
 * Lee también las vecinas para que la luz no tenga costuras entre teselas.
 */
import { bitmap } from './bitmap';

const S = 256, N = 64, PAD = 2, P = S + PAD * 2;
export interface HeightReq { id: number; z: number; x: number; y: number; kmPerTile: number; /** ince ızgara da istenir */ fine: boolean; urls: (string | null)[] }
export interface HeightRes { id: number; grid?: Float32Array; fine?: Float32Array; shade?: Uint8Array; error?: string }

const cache = new Map<string, Promise<Float32Array | null>>(), files = new Map<string, Promise<ImageBitmap | null>>();
const canvas = new OffscreenCanvas(S, S);
const ctx = canvas.getContext('2d', { willReadFrequently: true })!;

/** Guarda lo último pedido; lo más antiguo sale, y lo que ha fallado también, para poder pedirlo otra vez. */
function keep<V>(m: Map<string, Promise<V>>, k: string, make: () => Promise<V>, max: number): Promise<V> {
  let v = m.get(k); if (v === undefined) { m.set(k, (v = make())); v.catch(() => m.delete(k)); if (m.size > max) m.delete(m.keys().next().value!); }
  return v;
}

function load(url: string | null): Promise<Float32Array | null> {
  if (!url) return Promise.resolve(null);
  return keep(cache, url, async () => {
    const [src, part] = url.split('#') as [string, string?], bmp = await keep(files, src, () => bitmap(src), 32); if (!bmp) return null;
    ctx.clearRect(0, 0, S, S);
    ctx.drawImage(bmp, part ? +part[0]! * S : 0, part ? +part[1]! * S : 0, S, S, 0, 0, S, S);
    const d = ctx.getImageData(0, 0, S, S).data, h = new Float32Array(S * S);
    for (let i = 0; i < h.length; i++) h[i] = Math.max(0, d[i * 4]! * 256 + d[i * 4 + 1]! + d[i * 4 + 2]! / 256 - 32768);
    return h;
  }, 220).catch(() => null); // sin respuesta: la tesela hereda el relieve de la anterior
}

const enc = (s: number) => Math.round(127.5 + 127.5 * Math.sign(s) * Math.sqrt(Math.min(1, Math.abs(s) / 1.5)));

self.onmessage = async (e: MessageEvent<HeightReq>) => {
  const { id, kmPerTile, urls, fine: wantFine } = e.data;
  // urls: 3×3, fila a fila, centro en 4
  const t = await Promise.all(urls.map(load));
  const c = t[4];
  if (!c) { self.postMessage({ id, error: 'sin relieve' } satisfies HeightRes); return; }
  const p = new Float32Array(P * P);
  for (let j = 0; j < P; j++) for (let i = 0; i < P; i++) {
    const x = i - PAD, y = j - PAD;
    const tx = x < 0 ? 0 : x >= S ? 2 : 1, ty = y < 0 ? 0 : y >= S ? 2 : 1;
    const n = t[ty * 3 + tx];
    p[j * P + i] = n ? n[((y + S) % S) * S + ((x + S) % S)]! : c[Math.min(S - 1, Math.max(0, y)) * S + Math.min(S - 1, Math.max(0, x))]!;
  }
  const at = (x: number, y: number) => p[(y + PAD) * P + x + PAD]!;
  const sample = (n: number) => { const grid = new Float32Array((n + 1) * (n + 1));
  for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) {
    // centros de píxel: el borde de la tesela cae entre dos píxeles
    const x = (i / n) * S - 0.5, y = (j / n) * S - 0.5, x0 = Math.floor(x), y0 = Math.floor(y), fx = x - x0, fy = y - y0;
    grid[j * (n + 1) + i] = (at(x0, y0) * (1 - fx) + at(x0 + 1, y0) * fx) * (1 - fy) + (at(x0, y0 + 1) * (1 - fx) + at(x0 + 1, y0 + 1) * fx) * fy;
  } return grid; };
  const grid = sample(N), fine = wantFine ? sample(N * 4) : undefined;
  const m = (kmPerTile * 1000) / S, shade = new Uint8Array(S * S * 4);
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    const h = at(x, y), o = (y * S + x) * 4;
    shade[o] = enc((at(x + 1, y) - at(x - 1, y)) / (2 * m));
    shade[o + 1] = enc((at(x, y + 1) - at(x, y - 1)) / (2 * m));
    shade[o + 2] = h <= 0.5 ? 255 : 0;
    const lap = (at(x - 2, y) + at(x + 2, y) + at(x, y - 2) + at(x, y + 2)) / 4 - h;
    shade[o + 3] = Math.max(0, Math.min(255, 128 + (lap / m) * 420));
  }
  self.postMessage({ id, grid, fine, shade } satisfies HeightRes, [grid.buffer, shade.buffer, ...(fine ? [fine.buffer] : [])]);
};
