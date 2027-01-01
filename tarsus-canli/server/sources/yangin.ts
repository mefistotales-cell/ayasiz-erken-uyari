import type { Yangin, Layer } from '../../shared/contract.ts';
import { getText, inWorld, km, latest, layer, type Meta } from '../util.ts';

export const meta: Meta = {
  id: 'yangin', ttl: 1800,
  source: { name: 'NASA FIRMS (VIIRS 375 m)', url: 'https://firms.modaps.eosdis.nasa.gov', license: 'NASA FIRMS açık verisi (EOSDIS)' },
  note: 'Uydunun son 24 saatte gördüğü sıcak noktalar; doğrulanmış yangın değildir. Anız, baca ve sera da görünebilir',
};
const RANK: Record<string, number> = { low: 0, nominal: 1, high: 2 };
interface Pixel { lon: number; lat: number; frp: number; confidence: string; at: string; pass: string }

export function parseYangin(csvs: string[], now: Date): { items: Yangin[]; updatedAt: string | null } {
  const pixels = new Map<string, Pixel>();
  for (const csv of csvs) {
    const [head = '', ...rows] = csv.trim().split(/\r?\n/);
    const cols = head.split(',');
    const col = (n: string) => cols.indexOf(n);
    const [iLat, iLon, iDate, iTime, iSat, iConf, iFrp] = ['latitude', 'longitude', 'acq_date', 'acq_time', 'satellite', 'confidence', 'frp'].map(col) as number[];
    if (iLat! < 0 || iFrp! < 0) throw new Error('FIRMS CSV biçimi beklenenden farklı');
    for (const row of rows) {
      const f = row.split(',');
      const time = f[iTime!]!.padStart(4, '0');
      const at = `${f[iDate!]}T${time.slice(0, 2)}:${time.slice(2)}:00Z`;
      if (now.getTime() - Date.parse(at) > 86_400_000) continue; // «24h» dosyaları biraz daha eskisini de taşır
      const lat = Number(f[iLat!]), lon = Number(f[iLon!]);
      if (!inWorld(lon, lat)) continue;
      // Anahtar yinelenenleri eler: iki bölge dosyası örtüşür.
      pixels.set(`${lat},${lon},${at},${f[iSat!]}`, { lat, lon, frp: Number(f[iFrp!]), confidence: f[iConf!]!, at, pass: `${at}${f[iSat!]}` });
    }
  }
  // ~1 km içindeki pikseller aynı noktadır.
  const clusters: Pixel[][] = [];
  for (const p of pixels.values()) {
    const c = clusters.find((c) => c.some((q) => km(p.lon, p.lat, q.lon, q.lat) <= 1.1));
    if (c) c.push(p); else clusters.push([p]);
  }
  const items = clusters.map((c): Yangin => {
    const pass = c.reduce((a, b) => (b.pass > a.pass ? b : a)).pass;
    const last = c.filter((p) => p.pass === pass); // ayrı geçişlerin gücünü toplamak iki kez saymak olur
    const lon = last.reduce((s, p) => s + p.lon, 0) / last.length, lat = last.reduce((s, p) => s + p.lat, 0) / last.length;
    return {
      id: `${lat.toFixed(3)},${lon.toFixed(3)}`, lon: +lon.toFixed(5), lat: +lat.toFixed(5),
      frpMW: +last.reduce((s, p) => s + p.frp, 0).toFixed(2),
      confidence: c.reduce((a, b) => (RANK[b.confidence]! > RANK[a.confidence]! ? b : a)).confidence,
      at: last[0]!.at,
    };
  });
  return { items: items.sort((a, b) => b.frpMW - a.frpMW), updatedAt: latest(items.map((i) => i.at)) };
}

const BASE = 'https://firms.modaps.eosdis.nasa.gov/data/active_fire';
const SATS = ['noaa-20-viirs-c2/csv/J1_VIIRS', 'suomi-npp-viirs-c2/csv/SUOMI_VIIRS', 'noaa-21-viirs-c2/csv/J2_VIIRS'];
export async function fetchYangin(): Promise<Layer<Yangin>> {
  // Çukurova iki kesitin sınırında kalıyor; ikisi birden okunur, yinelenen noktalar elenir.
  const regions = ['Europe', 'Russia_Asia'];
  const got = await Promise.all(regions.map((r) => Promise.allSettled(SATS.map((s) => getText(`${BASE}/${s}_C2_${r}_24h.csv`)))));
  const csvs = got.map((g) => g.flatMap((x) => (x.status === 'fulfilled' ? [x.value] : [])));
  if (csvs.some((c) => c.length === 0)) throw new Error('FIRMS yanıt vermiyor');
  const r = parseYangin(csvs.flat(), new Date());
  const partial = csvs.flat().length < SATS.length * regions.length ? { text: 'Şu an bir uydunun verisi eksik' } : undefined;
  return layer(meta, r.updatedAt, r.items, partial ? `${meta.note}. ${partial.text}` : meta.note, partial);
}
