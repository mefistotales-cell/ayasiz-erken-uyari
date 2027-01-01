import { crc32 } from 'node:zlib';
import type { Layer, LayerId, YerTahmin } from '../shared/contract.ts';
import type { Meta } from './util.ts';
import { fetchRaster, RASTERS, type Raster, type ServedRaster } from './raster.ts';
import * as ayaz from './sources/ayaz.ts';
import * as yangin from './sources/yangin.ts';
import * as deprem from './sources/deprem.ts';
import * as ucak from './sources/ucak.ts';
import * as hava from './sources/hava.ts';
import * as olcum from './sources/olcum.ts';
import * as hal from './sources/hal.ts';

export const LAYERS: Record<LayerId, { meta: Meta; load: () => Promise<Layer<unknown>> }> = {
  ayaz: { meta: ayaz.meta, load: ayaz.fetchAyaz },
  yangin: { meta: yangin.meta, load: yangin.fetchYangin },
  deprem: { meta: deprem.meta, load: deprem.fetchDeprem },
  ucak: { meta: ucak.meta, load: ucak.fetchUcak },
  hava: { meta: hava.meta, load: hava.fetchHava },
  olcum: { meta: olcum.meta, load: olcum.fetchOlcum },
  hal: { meta: hal.meta, load: hal.fetchHal },
};

const RETRY_MS = 30_000;

/** Bellek önbelleği: aynı anda gelen istekler tek çağrıyı paylaşır; hata olursa son iyi değer verilir. */
export function cached<T>(ttlS: number, load: () => Promise<T>, now = Date.now) {
  let good: T | undefined, fresh = 0, failedAt = -Infinity;
  let inflight: Promise<{ value: T | undefined; ok: boolean }> | null = null;
  return (): Promise<{ value: T | undefined; ok: boolean }> => {
    if (good !== undefined && now() < fresh) return Promise.resolve({ value: good, ok: true });
    if (now() - failedAt < RETRY_MS) return Promise.resolve({ value: good, ok: false });
    return (inflight ??= load().then(
      (value) => { good = value; fresh = now() + ttlS * 1000; failedAt = -Infinity; return { value, ok: true }; },
      (error) => { console.error(error instanceof Error ? error.message : error); failedAt = now(); return { value: good, ok: false }; },
    ).finally(() => { inflight = null; }));
  };
}

const layerCache = new Map<LayerId, ReturnType<typeof cached<Layer<unknown>>>>();
const rasterCache = new Map<ServedRaster, ReturnType<typeof cached<Raster>>>();
const yerCache = new Map<string, ReturnType<typeof cached<YerTahmin>>>();

/** `late`: yenisi gelirken süresi geçen kopya verilebilir. Uçaklarda verilmez: konumları 3 dakikada geçersizleşir. */
const cacheControl = (ok: boolean, ttl: number, late = true) =>
  ok ? `public, s-maxage=${ttl}, ${late ? `stale-while-revalidate=${ttl}, ` : ''}stale-if-error=86400` : 'public, s-maxage=30, stale-if-error=86400';

export async function getLayer(id: LayerId): Promise<Layer<unknown>> {
  const { meta, load } = LAYERS[id];
  let read = layerCache.get(id);
  if (!read) layerCache.set(id, (read = cached(meta.ttl, load)));
  const { value, ok } = await read();
  if (ok) return value!;
  if (value) return { ...value, status: 'stale' };
  return { id, updatedAt: null, fetchedAt: new Date().toISOString(), status: 'error', source: meta.source, ...(meta.note ? { note: meta.note } : {}), items: [] };
}

/** Damga aynıysa tarayıcı elindekini kullanır, yeniden indirmez. */
function reply(req: Request, tag: string, headers: Record<string, string>, body: () => string | Uint8Array, status = 200): Response {
  const h = { ...headers, ETag: `"${tag}"` };
  if (req.headers.get('if-none-match')?.includes(h.ETag)) return new Response(null, { status: 304, headers: h });
  return new Response(body() as string | Uint8Array<ArrayBuffer>, { status, headers: h });
}

export async function handle(req: Request): Promise<Response> {
  if (req.method !== 'GET' && req.method !== 'HEAD') return Response.json({ error: 'Yöntem desteklenmiyor' }, { status: 405 });
  const url = new URL(req.url);
  const id = url.searchParams.get('id') ?? '';
  // Dağıtım ağı adres başına bir kopya tutar: fazladan parametre onu atlatırdı.
  if (url.search !== `?id=${id}`) return Response.json({ error: 'Geçersiz id' }, { status: 400 });
  if (url.pathname === '/api/katman') {
    if (!Object.hasOwn(LAYERS, id)) return Response.json({ error: 'Geçersiz id' }, { status: 400 });
    const data = await getLayer(id as LayerId), { meta } = LAYERS[id as LayerId];
    // Dağıtım ağı yalnız burada kalan ömür kadar saklar: iki önbelleğin yaşı toplanmaz.
    const left = Math.max(30, Math.round(meta.ttl - (Date.now() - Date.parse(data.fetchedAt)) / 1000));
    return reply(req, `${id}-${data.status}-${data.fetchedAt}`, { 'Cache-Control': cacheControl(data.status === 'ok', left, id !== 'ucak'), 'Content-Type': 'application/json' }, () => JSON.stringify(data), data.status === 'error' ? 503 : 200); // boş bir 200 gelse dağıtım ağı son iyi kopyayı atardı
  }
  if (url.pathname === '/api/yer') {
    // Yalnız listedeki yerler: uç nokta serbest koordinat için vekil olmaz
    const yer = hava.YERLER.get(id);
    if (!yer) return Response.json({ error: 'Geçersiz id' }, { status: 400 });
    let read = yerCache.get(id);
    if (!read) yerCache.set(id, (read = cached(hava.meta.ttl, () => hava.fetchYer(yer))));
    const { value, ok } = await read(), headers = { 'Cache-Control': cacheControl(ok, hava.meta.ttl) };
    if (!value) return Response.json({ error: 'Tahmin alınamadı' }, { status: 502, headers });
    return reply(req, `${id}-${ok}-${value.fetchedAt}`, { ...headers, 'Content-Type': 'application/json' }, () => JSON.stringify(value));
  }
  if (url.pathname === '/api/raster') {
    if (!Object.hasOwn(RASTERS, id)) return Response.json({ error: 'Geçersiz id' }, { status: 400 });
    const rid = id as ServedRaster, { ttl } = RASTERS[rid];
    let read = rasterCache.get(rid);
    if (!read) rasterCache.set(rid, (read = cached(ttl, () => fetchRaster(rid))));
    const { value, ok } = await read();
    const headers = { 'Cache-Control': cacheControl(ok, ttl) };
    if (!value) return Response.json({ error: 'Görüntü alınamadı' }, { status: 502, headers });
    return reply(req, `${id}-${crc32(value.body)}`, { ...headers, 'Content-Type': value.type, 'X-Data-Time': value.time, ...(value.taban === undefined ? {} : { 'X-Taban': String(value.taban) }) }, () => value.body);
  }
  return Response.json({ error: 'Bulunamadı' }, { status: 404 });
}
