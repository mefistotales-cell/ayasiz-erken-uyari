import type { Hava, Layer, Yer, YerTahmin } from '../../shared/contract.ts';
import { getJson, latest, layer, tsi, type Meta } from '../util.ts';
import yerler from '../../public/data/yerler.json' with { type: 'json' };

export const meta: Meta = {
  id: 'hava', ttl: 1800,
  source: { name: 'MET Norway (api.met.no)', url: 'https://api.met.no', license: 'CC BY 4.0' },
  note: 'Hava modeli tahmini, istasyon ölçümü değil',
};
export const YERLER = new Map((yerler as unknown as Yer[]).map((y) => [y.id, y]));
/** Haritada hava yazılan yerler: merkez, Ayaz noktaları ve dağ köyleri. */
const DAG = ['yenice', 'kahraman-gulek', 'olukkoyagi', 'inkoy', 'camalan', 'bogazpinar', 'sucular', 'kesli'];
export const NOKTALAR = [...YERLER.values()].filter((y) => y.onem > 0 || DAG.includes(y.id));

/** MET simgesi → WMO hava kodu (arayüz bu kodla simge ve yazı seçer). */
export function wmo(simge: string | undefined): number {
  const s = (simge ?? '').replace(/_(day|night|polartwilight)$/, '');
  if (s.includes('thunder')) return 95;
  const sabit: Record<string, number> = { clearsky: 0, fair: 1, partlycloudy: 2, cloudy: 3, fog: 45 };
  if (s in sabit) return sabit[s]!;
  const g = s.startsWith('light') ? 0 : s.startsWith('heavy') ? 2 : 1, sag = s.includes('showers');
  if (s.includes('sleet')) return 66;
  if (s.includes('snow')) return sag ? [85, 85, 86][g]! : [71, 73, 75][g]!;
  if (s.includes('rain')) return sag ? [80, 81, 82][g]! : [61, 63, 65][g]!;
  return 3;
}

interface Adim { at: string; t: number; ruzgar: number; yon: number; bulut: number; yagis: number | null; kod: number; saatlik: boolean }
export function adimlar(v: any): Adim[] {
  const s = v?.properties?.timeseries;
  if (!Array.isArray(s) || !s.length) throw new Error('MET Norway yanıtı beklenenden farklı');
  return s.map((x: any) => { const a = x.data.instant.details, n = x.data.next_1_hours ?? x.data.next_6_hours; return { at: x.time, t: a.air_temperature, ruzgar: a.wind_speed, yon: a.wind_from_direction, bulut: a.cloud_area_fraction, yagis: n?.details?.precipitation_amount ?? null, kod: wmo(n?.summary?.symbol_code), saatlik: !!x.data.next_1_hours }; });
}
const getir = async (y: Yer) => { const v = await getJson(`https://api.met.no/weatherapi/locationforecast/2.0/compact?lat=${y.lat.toFixed(4)}&lon=${y.lon.toFixed(4)}&altitude=${y.rakim}`); return { uretim: v?.properties?.meta?.updated_at as string | undefined, a: adimlar(v) }; };

/** Şu ana en yakın saat. */
export function simdi(y: Yer, a: Adim[], now: number): Hava {
  const k = a.reduce((p, q) => (Math.abs(Date.parse(q.at) - now) < Math.abs(Date.parse(p.at) - now) ? q : p));
  return { id: y.id, name: y.name, lon: y.lon, lat: y.lat, tempC: k.t, windKmh: +(k.ruzgar * 3.6).toFixed(1), windDeg: k.yon, precipMm: k.yagis ?? 0, cloudPct: k.bulut, code: k.kod, at: k.at };
}

/** 18.00–09.00 TSİ arası saatlik en düşük. Saatleri eksik gece (6 saatlik adımlar ya da büyük kısmı geçmiş gece) yazılmaz. */
export function geceler(a: Adim[]): YerTahmin['geceler'] {
  const g = new Map<string, Adim[]>();
  for (const k of a) {
    if (!k.saatlik) continue;
    const t = Date.parse(k.at), saat = Number(tsi(t).slice(11, 13));
    if (saat > 9 && saat < 18) continue;
    const ad = tsi(t - 10 * 3600e3).slice(0, 10); g.set(ad, [...(g.get(ad) ?? []), k]);
  }
  return [...g].filter(([, l]) => l.length >= 14).map(([gece, l]) => { const m = l.reduce((p, q) => (q.t < p.t ? q : p)); return { gece, enDusukC: m.t, at: m.at }; });
}

export async function fetchYer(y: Yer): Promise<YerTahmin> {
  const { uretim, a } = await getir(y), now = Date.now(), gun = a.filter((k) => k.saatlik && Date.parse(k.at) > now - 1800e3).slice(0, 24);
  return { id: y.id, fetchedAt: new Date().toISOString(), updatedAt: uretim ?? null, simdi: simdi(y, a, now), saatler: gun.map((k) => ({ at: k.at, tempC: k.t, precipMm: k.yagis ?? 0, code: k.kod })), geceler: geceler(a) };
}

export async function fetchHava(): Promise<Layer<Hava>> {
  const now = Date.now(), got = await Promise.allSettled(NOKTALAR.map(async (y) => { const r = await getir(y); return { h: simdi(y, r.a, now), u: r.uretim }; }));
  const ok = got.flatMap((g) => (g.status === 'fulfilled' ? [g.value] : []));
  if (ok.length < NOKTALAR.length / 2) throw new Error('MET Norway yanıt vermiyor');
  return layer(meta, latest(ok.map((o) => o.h.at)), ok.map((o) => o.h));
}
