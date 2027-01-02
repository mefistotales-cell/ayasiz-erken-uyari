import * as T from 'three';

const img = async (url: string) => { const r = await fetch(url); if (!r.ok || !r.headers.get('content-type')?.startsWith('image')) throw new Error(`${url}: ${r.status}`); return { bmp: await createImageBitmap(await r.blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }), time: r.headers.get('x-data-time'), taban: Number(r.headers.get('x-taban')) || 0 }; };
const px = (b: ImageBitmap, w: number, h: number, blur = 0) => { const c = new OffscreenCanvas(w, h), x = c.getContext('2d', { willReadFrequently: true })!; if (blur) x.filter = `blur(${blur}px)`; x.drawImage(b, 0, 0, w, h); return x.getImageData(0, 0, w, h); };
export const tex = (d: Uint8Array, w: number, h: number, mips = true) => { const t = new T.DataTexture(d, w, h, T.RedFormat); t.unpackAlignment = 1; t.magFilter = T.LinearFilter; t.minFilter = mips ? T.LinearMipmapLinearFilter : T.LinearFilter; t.generateMipmaps = mips; t.needsUpdate = true; return t; };

/** Kızılötesi → bulut örtüsü. En açık ton en soğuk, yani en yüksek bulut. */
export async function clouds() {
  const { bmp, time, taban } = await img('api/raster?id=bulut');
  const w = 1536, h = Math.round((w * bmp.height) / bmp.width), d = px(bmp, w, h, 0.8).data, o = new Uint8Array(w * h);
  // Açık zeminin tonu geniş çevreden gelir (sunucu hesaplar): bu küçük kutu tümüyle bulutluyken eşik kaymaz.
  const base = taban || 62;
  const lo = Math.min(120, Math.max(base + 14, 62)), hi = Math.max(lo + 60, 185);
  for (let i = 0; i < o.length; i++) { const t = Math.min(1, Math.max(0, (d[i * 4]! - lo) / (hi - lo))); o[i] = 255 * Math.pow(t, 0.95); }
  return { texture: tex(o, w, h), time };
}
/** İşaretin olduğu yer. Yağmurda ayrıca ne kadar: paletin soluk yeşili en zayıf sınıf. */
export async function mask(id: 'yagmur' | 'simsek') {
  const { bmp, time } = await img(`api/raster?id=${id}`);
  const w = 1024, h = Math.round((w * bmp.height) / bmp.width), d = px(bmp, w, h).data, o = new Uint8Array(w * h);
  for (let i = 0; i < o.length; i++) { const r = d[i * 4]!, g = d[i * 4 + 1]!, b = d[i * 4 + 2]!, a = d[i * 4 + 3]!; o[i] = a < 20 || r + g + b < 24 || r + g + b > 750 ? 0 : id === 'simsek' ? 255 : Math.round(255 * Math.min(1, 0.3 + Math.max(0, 660 - r - g - b) / 330)); }
  return { texture: tex(o, w, h), time, data: o, w, h };
}
/** Son günlerin karı, sunucuda birleştirilmiş. */
export async function snow() {
  const { bmp } = await img('api/raster?id=kar'), w = bmp.width, h = bmp.height, d = px(bmp, w, h, 1.6).data, o = new Uint8Array(w * h);
  for (let i = 0; i < o.length; i++) o[i] = d[i * 4]!;
  return tex(o, w, h);
}
/** Kutunun tamamını kaplayan görüntü. */
export async function global(url: string, format: T.PixelFormat = T.RGBAFormat) {
  const { bmp } = await img(url), t = new T.Texture(bmp); t.format = format; t.flipY = false; t.minFilter = T.LinearMipmapLinearFilter; t.anisotropy = 8; t.needsUpdate = true;
  return t;
}
export async function relief(url: string) {
  const { bmp } = await img(url), w = bmp.width, h = bmp.height, d = px(bmp, w, h).data, m = new Float32Array(w * h), half = new Uint16Array(w * h);
  for (let i = 0; i < m.length; i++) { m[i] = Math.max(0, d[i * 4]! * 256 + d[i * 4 + 1]! + d[i * 4 + 2]! / 256 - 32768); }
  return { m, half, w, h };
}
export async function bytes(url: string) { const { bmp } = await img(url), d = px(bmp, bmp.width, bmp.height).data, o = new Uint8Array(bmp.width * bmp.height); for (let i = 0; i < o.length; i++) o[i] = d[i * 4]!; return { d: o, w: bmp.width, h: bmp.height }; }
