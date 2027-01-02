import type { Layer, Olcum } from '../../shared/contract.ts';
import { getJson, getText, inWorld, latest, layer, type Meta } from '../util.ts';

export const meta: Meta = {
  id: 'olcum', ttl: 1800,
  source: { name: 'Tarsus Ticaret Borsası akıllı tarım istasyonları', url: 'https://www.tarsustb.org.tr/akilli_tarim.php', license: 'Kaynak gösterilerek. Havalimanı: METAR, aviationweather.gov, kamuya açık' },
  note: 'Gerçek ölçüm: 6 tarla istasyonu ve Çukurova Havalimanı. Ham değerler, denetimden geçmemiştir',
};
const s = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null);

/** Sayfanın içindeki `let allStations = [...]` listesi. Sayfa saatleri TSİ. */
export function parseBorsa(html: string): Olcum[] {
  const m = /let\s+allStations\s*=\s*(\[[\s\S]*?\]);/.exec(html);
  if (!m) throw new Error('Borsa sayfasında istasyon listesi bulunamadı');
  return (JSON.parse(m[1]!) as any[]).flatMap((x): Olcum[] => {
    const t = s(x.temp), at = typeof x.max_date === 'string' ? new Date(`${x.max_date.replace(' ', 'T')}+03:00`) : null;
    if (!x.id || t === null || t < -30 || t > 50 || !at || Number.isNaN(at.getTime()) || !inWorld(Number(x.lon), Number(x.lat))) return [];
    return [{ id: String(x.id), name: String(x.name).replace(/ İklim İstasyonu$/, ''), tur: 'tarla', lon: Number(x.lon), lat: Number(x.lat), rakimM: s(x.altitude), tempC: t, nemPct: s(x.humidity), ruzgarKmh: s(x.wind), yagisBugunMm: s(x.rain_today), yagis7gMm: s(x.rain7d), toprakKpa: s(x.soil_moisture), at: at.toISOString() }];
  });
}
/** METAR: sıcaklık tam derece yazılır; nem çiy noktasından (Magnus, WMO-No. 8 katsayıları) hesaplanır. */
export function parseMetar(v: any[]): Olcum[] {
  return (v ?? []).flatMap((x): Olcum[] => {
    const t = s(x.temp), d = s(x.dewp); if (t === null || !Number.isFinite(x.obsTime) || !inWorld(x.lon, x.lat)) return [];
    const e = (c: number) => Math.exp((17.62 * c) / (243.12 + c));
    return [{ id: x.icaoId, name: 'Çukurova Havalimanı', tur: 'havalimani', lon: x.lon, lat: x.lat, rakimM: s(x.elev), tempC: t, nemPct: d === null ? null : Math.round((e(d) / e(t)) * 100), ruzgarKmh: s(x.wspd) === null ? null : +(x.wspd * 1.852).toFixed(1), yagisBugunMm: null, yagis7gMm: null, toprakKpa: null, at: new Date(x.obsTime * 1000).toISOString() }];
  });
}

export async function fetchOlcum(): Promise<Layer<Olcum>> {
  const [b, m] = await Promise.allSettled([getText('https://www.tarsustb.org.tr/akilli_tarim.php').then(parseBorsa), getJson<any[]>('https://aviationweather.gov/api/data/metar?ids=LTDB&format=json').then(parseMetar)]);
  const items = [b, m].flatMap((x) => (x.status === 'fulfilled' ? x.value : []));
  if (!items.length) throw new Error('Hiçbir istasyon okunamadı');
  const eksik = b.status === 'rejected' ? 'Borsa istasyonları şu an okunamadı' : m.status === 'rejected' ? 'Havalimanı ölçümü şu an okunamadı' : undefined;
  return layer(meta, latest(items.map((i) => i.at)), items, eksik ? `${meta.note}. ${eksik}` : meta.note, eksik ? { text: eksik } : undefined);
}
