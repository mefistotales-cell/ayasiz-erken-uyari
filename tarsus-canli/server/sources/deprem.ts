import type { Deprem, Layer } from '../../shared/contract.ts';
import { WORLD_BBOX as B } from '../../shared/contract.ts';
import { getJson, latest, layer, type Meta } from '../util.ts';

const GUN = 10;
export const meta: Meta = {
  id: 'deprem', ttl: 300,
  source: { name: 'EMSC · Seismic Portal', url: 'https://www.seismicportal.eu', license: 'CC BY 4.0' },
  note: `Tarsus çevresinde son ${GUN} gün. İlk çözümler sonradan düzeltilebilir`,
};

export function parseDeprem(veri: any): Deprem[] {
  return (veri?.features ?? []).flatMap((f: any): Deprem[] => {
    const p = f.properties, [lon, lat] = f.geometry?.coordinates ?? [];
    if (!p || !Number.isFinite(p.mag) || !Number.isFinite(lon) || !Number.isFinite(lat) || (p.evtype && p.evtype !== 'ke' && p.evtype !== 'se')) return [];
    return [{ id: String(p.unid ?? f.id), lon, lat, mag: p.mag, depthKm: Number.isFinite(p.depth) ? p.depth : null, place: String(p.flynn_region ?? ''), at: new Date(p.time).toISOString() }];
  });
}

export async function fetchDeprem(): Promise<Layer<Deprem>> {
  const bas = new Date(Date.now() - GUN * 86_400_000).toISOString().slice(0, 19);
  const v = await getJson(`https://www.seismicportal.eu/fdsnws/event/1/query?format=json&limit=500&minlat=${B.south}&maxlat=${B.north}&minlon=${B.west}&maxlon=${B.east}&starttime=${bas}`);
  if (!Array.isArray(v?.features)) throw new Error('EMSC yanıtı beklenenden farklı');
  const items = parseDeprem(v);
  return layer(meta, latest(items.map((d) => d.at)), items);
}
