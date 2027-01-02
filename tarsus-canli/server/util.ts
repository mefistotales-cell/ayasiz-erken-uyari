import { WORLD_BBOX, type Layer, type LayerId } from '../shared/contract.ts';

export { geceAdi, tsi } from '../shared/zaman.ts';

/** Kaynaklara gönderilen ad. MET Norway tanınabilir bir ad ister; yayında TARSUS_UA ile iletişim adresi eklenebilir. */
const UA = process.env.TARSUS_UA || 'canli-harita/0.1';

export async function get(url: string, timeoutMs = 20_000): Promise<Response> {
  const res = await fetch(url, { signal: AbortSignal.timeout(timeoutMs), headers: { 'User-Agent': UA } });
  if (!res.ok) throw new Error(`${new URL(url).host}: HTTP ${res.status}`);
  return res;
}
export const getText = async (url: string) => (await get(url)).text();
export const getJson = async <T = any>(url: string) => (await get(url)).json() as Promise<T>;

export const inWorld = (lon: number, lat: number) =>
  lon >= WORLD_BBOX.west && lon <= WORLD_BBOX.east && lat >= WORLD_BBOX.south && lat <= WORLD_BBOX.north;

export const km = (lon1: number, lat1: number, lon2: number, lat2: number) =>
  111.2 * Math.hypot(lat2 - lat1, (lon2 - lon1) * Math.cos((lat1 * Math.PI) / 180));

export const latest = (dates: (string | null | undefined)[]): string | null => {
  const t = Math.max(...dates.map((d) => (d ? Date.parse(d) : NaN)).filter(Number.isFinite));
  return Number.isFinite(t) ? new Date(t).toISOString() : null;
};

export interface Meta { id: LayerId; ttl: number; source: Layer<unknown>['source']; note?: string }

export const layer = <T>(meta: Meta, updatedAt: string | null, items: T[], note = meta.note, partial?: Layer<T>['partial']): Layer<T> => ({
  id: meta.id, updatedAt, fetchedAt: new Date().toISOString(), status: 'ok', source: meta.source,
  ...(note ? { note } : {}), ...(partial ? { partial } : {}), items,
});
