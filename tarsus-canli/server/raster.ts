import { crc32, deflateSync, inflateSync } from 'node:zlib';
import { WORLD_BBOX, type RasterId } from '../shared/contract.ts';
import { get, getText } from './util.ts';

/** Kar açılıp kapanan bir katman değil, arazinin parçası. */
export type ServedRaster = RasterId | 'kar';
export const RASTERS: Record<ServedRaster, { ttl: number }> = { bulut: { ttl: 600 }, yagmur: { ttl: 600 }, simsek: { ttl: 300 }, kar: { ttl: 21_600 } };
const EUMETSAT: Record<RasterId, { layer: string; transparent: boolean }> = {
  bulut: { layer: 'ir105_hrfi', transparent: false }, // gri: açık ton = daha soğuk
  yagmur: { layer: 'h40b', transparent: true },
  simsek: { layer: 'li_afa', transparent: true },
};
/** taban: bulutta, açık zeminin gri tonu (geniş çevrenin %30'luk dilimi). Küçük kutu tümüyle bulutluyken eşik kaymasın diye sunucu hesaplar. */
export interface Raster { body: Uint8Array; type: string; time: string; taban?: number }

const mercX = (lon: number) => (6378137 * lon * Math.PI) / 180;
const mercY = (lat: number) => 6378137 * Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
const [x0, x1, y0, y1] = [mercX(WORLD_BBOX.west), mercX(WORLD_BBOX.east), mercY(WORLD_BBOX.south), mercY(WORLD_BBOX.north)];
export const WIDTH = 1024;
export const HEIGHT = Math.round((WIDTH * (y1 - y0)) / (x1 - x0));

function pngHead(png: Uint8Array) {
  const buf = Buffer.from(png.buffer, png.byteOffset, png.byteLength);
  const w = buf.readUInt32BE(16), h = buf.readUInt32BE(20), depth = buf[24]!, type = buf[25]!;
  const bpp = ({ 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 } as Record<number, number>)[type];
  if (!bpp || (depth !== 8 && !(depth < 8 && bpp === 1)) || buf[28] !== 0) throw new Error('Beklenmeyen PNG biçimi');
  return { buf, w, h, depth, type, bpp };
}

/** PNG'yi satır satır, süzgeçleri çözülmüş gezer. `line` satırlar arasında yeniden kullanılır. */
function eachRow(png: Uint8Array, row: (line: Uint8Array, y: number) => void) {
  const { buf, w, h, depth, bpp } = pngHead(png);
  const idat: Buffer[] = [];
  for (let p = 8; p < buf.length; p += 12 + buf.readUInt32BE(p))
    if (buf.toString('latin1', p + 4, p + 8) === 'IDAT') idat.push(buf.subarray(p + 8, p + 8 + buf.readUInt32BE(p)));
  const raw = inflateSync(Buffer.concat(idat));
  const stride = Math.ceil((w * bpp * depth) / 8);
  let prev = new Uint8Array(stride), line = new Uint8Array(stride);
  for (let y = 0; y < h; y++) {
    const f = raw[y * (stride + 1)]!, off = y * (stride + 1) + 1;
    for (let i = 0; i < stride; i++) {
      const a = i >= bpp ? line[i - bpp]! : 0, b = prev[i]!, c = i >= bpp ? prev[i - bpp]! : 0;
      let pred = 0;
      if (f === 1) pred = a;
      else if (f === 2) pred = b;
      else if (f === 3) pred = (a + b) >> 1;
      else if (f === 4) {
        const pa = Math.abs(b - c), pb = Math.abs(a - c), pc = Math.abs(a + b - 2 * c);
        pred = pa <= pb && pa <= pc ? a : pb <= pc ? b : c;
      }
      line[i] = raw[off + i]! + pred;
    }
    row(line, y);
    [prev, line] = [line, prev];
  }
}

/** Görüntünün tek bir değerle dolu payı: saydam (RGBA) ya da en sık görülen ton (palet/gri). */
export function blankFraction(png: Uint8Array): number {
  const { w, h, depth, type, bpp } = pngHead(png);
  const counts = new Array<number>(256).fill(0);
  eachRow(png, (line) => {
    for (let x = 0; x < w; x++) {
      if (type === 6) { if (line[x * 4 + 3] === 0) counts[0]!++; }
      else if (depth === 8) counts[line[x * bpp]!]!++;
      else counts[(line[(x * depth) >> 3]! >> (8 - depth - ((x * depth) % 8))) & ((1 << depth) - 1)]!++;
    }
  });
  return Math.max(...counts) / (w * h);
}

/** Gri tonların q'luk dilimi (0-255). */
export function griDilim(png: Uint8Array, q: number): number {
  const { buf, w, type, bpp, depth } = pngHead(png), hist = new Uint32Array(256); let n = 0;
  if (depth !== 8) throw new Error('Beklenmeyen PNG derinliği');
  const p = type === 3 ? buf.indexOf('PLTE', 0, 'latin1') + 4 : 0;
  eachRow(png, (line) => { for (let x = 0; x < w; x++) { const v = type === 3 ? buf[p + line[x]! * 3]! : line[x * bpp]!; if (v > 4) { hist[v]!++; n++; } } });
  let acc = 0, v = 0; while (acc < n * q && v < 255) acc += hist[v++]!;
  return v;
}

/** time boyutuna ("başlangıç/bitiş/PTnM") göre son anlar, en yenisi başta. */
export function latestTimes(capabilities: string, n = 3): string[] {
  const dim = /<Dimension name="time"[^>]*>([^<]+)</.exec(capabilities)?.[1]?.trim();
  const m = /([^,/]+)\/PT(\d+)M$/.exec(dim ?? '');
  if (!m) throw new Error('GetCapabilities içinde zaman boyutu yok');
  return Array.from({ length: n }, (_, i) => new Date(Date.parse(m[1]!) - i * Number(m[2]) * 60_000).toISOString());
}

/** 8 bitlik gri PNG. */
export function greyPng(px: Uint8Array, w: number, h: number): Uint8Array {
  const chunk = (name: string, data: Uint8Array) => {
    const body = Buffer.concat([Buffer.from(name, 'latin1'), data]), out = Buffer.alloc(body.length + 8);
    out.writeUInt32BE(data.length, 0); body.copy(out, 4); out.writeUInt32BE(crc32(body), body.length + 4);
    return out;
  };
  const head = Buffer.alloc(13); head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8;
  const raw = Buffer.alloc((w + 1) * h);
  for (let y = 0; y < h; y++) raw.set(px.subarray(y * w, (y + 1) * w), y * (w + 1) + 1);
  return Buffer.concat([Buffer.from('89504e470d0a1a0a', 'hex'), chunk('IHDR', head), chunk('IDAT', deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}

const SNOW_DAYS = 12, SNOW_W = 1024, SNOW_H = Math.round((SNOW_W * (y1 - y0)) / (x1 - x0));
/** Karlı günlerin toplamı (GIBS NDSI paleti): tek bir bulut koyu gri kalır, yinelenen kar beyaza ulaşır. */
export function sumSnow(days: Uint8Array[], w: number, h: number): Uint8Array {
  const acc = new Float32Array(w * h);
  for (const png of days) eachRow(png, (line, y) => {
    // Sarı (düşük NDSI, çoğu kez bulut kenarı) → pembe (yüksek). Değer arttıkça yeşil azalır.
    for (let x = 0; x < w; x++) if (line[x * 4 + 3]! > 200) acc[y * w + x]! += Math.min(1, Math.max(0.12, (225 - line[x * 4 + 1]!) / 80));
  });
  return Uint8Array.from(acc, (v) => Math.min(255, v * 105));
}
/** Uydunun son günlerde gördüğü kar (VIIRS NDSI, NASA GIBS); her ziyaretçi on iki değil bir görüntü indirsin diye burada birleştirilir. */
async function fetchSnow(): Promise<Raster> {
  const day = (k: number) => new Date(Date.now() - (k + 1) * 86_400_000).toISOString().slice(0, 10);
  const one = async (k: number) => {
    const res = await get(`https://gibs.earthdata.nasa.gov/wms/epsg3857/best/wms.cgi?service=WMS&version=1.3.0&request=GetMap&styles=&crs=EPSG:3857&bbox=${x0},${y0},${x1},${y1}`
      + `&width=${SNOW_W}&height=${SNOW_H}&format=image/png&transparent=true&layers=VIIRS_NOAA20_NDSI_Snow_Cover&time=${day(k)}`);
    const png = new Uint8Array(await res.arrayBuffer());
    if (!res.headers.get('content-type')?.startsWith('image/png') || pngHead(png).type !== 6) throw new Error('GIBS görüntü vermedi');
    return { png, time: `${day(k)}T00:00:00.000Z` };
  };
  const got = await Promise.allSettled(Array.from({ length: SNOW_DAYS }, (_, k) => one(k).catch(() => one(k))));
  const ok = got.flatMap((g) => (g.status === 'fulfilled' ? [g.value] : []));
  if (ok.length < SNOW_DAYS / 2) throw new Error('GIBS yanıt vermiyor');
  return { body: greyPng(sumSnow(ok.map((d) => d.png), SNOW_W, SNOW_H), SNOW_W, SNOW_H), type: 'image/png', time: ok[0]!.time };
}

export async function fetchRaster(id: ServedRaster): Promise<Raster> {
  if (id === 'kar') return fetchSnow();
  const cfg = EUMETSAT[id];
  const base = `https://view.eumetsat.int/geoserver/mtg_fd/${cfg.layer}/wms?service=WMS&version=1.3.0`;
  const times = latestTimes(await getText(`${base}&request=GetCapabilities`));
  const genis = [mercX(29), mercY(33), mercX(41), mercY(41)];
  const map = async (time: string, type = 'image/png', width = WIDTH, kutu = [x0, y0, x1, y1]): Promise<Raster> => {
    const res = await get(`${base}&request=GetMap&layers=${cfg.layer}&styles=&crs=EPSG:3857&bbox=${kutu}`
      + `&width=${width}&height=${Math.round((width * (kutu[3]! - kutu[1]!)) / (kutu[2]! - kutu[0]!))}&format=${type}&transparent=${cfg.transparent}&time=${time}`);
    // WMS hataları 200 durumuyla XML olarak gelir.
    if (!res.headers.get('content-type')?.startsWith(type)) throw new Error('EUMETSAT görüntü vermedi');
    return { body: new Uint8Array(await res.arrayBuffer()), type, time };
  };
  // Duyurulan an bazen henüz sunulmaz ya da yarımdır: geriye doğru denenir.
  let fallback: Raster | undefined, failure: unknown;
  for (const time of times) {
    try {
      if (id === 'bulut') {
        // Geniş kutunun yarısı tek tonsa görüntü eksiktir. Aynı küçük görüntüden açık zeminin tonu da okunur.
        const g = (await map(time, 'image/png', 256, genis)).body;
        if (blankFraction(g) < 0.5) return { ...(await map(time, 'image/jpeg', 768)), taban: griDilim(g, 0.3) };
        continue;
      }
      const img = await map(time);
      if (id === 'simsek') return img; // şimşeksiz görüntü olağandır
      if (blankFraction(img.body) < 1) return img;
      if (fallback) break; // arka arkaya iki boş an: yağmıyor
      fallback = img;
    } catch (error) {
      failure = error;
    }
  }
  if (fallback) return fallback;
  throw failure ?? new Error('Bulut görüntüsü eksik');
}
