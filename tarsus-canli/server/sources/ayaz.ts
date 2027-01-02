import type { Ayaz, Gece, Layer, Level } from '../../shared/contract.ts';
import { geceAdi, getJson, latest, layer, type Meta } from '../util.ts';
import { YERLER } from './hava.ts';

export const meta: Meta = {
  id: 'ayaz', ttl: 600,
  source: { name: 'Ayaz bülteni · Çukurova Defteri', url: 'https://www.cukurovadefteri.com/ayaz/', license: 'Kaynak gösterilerek. Hava verisi: MET Norway ve ECMWF, CC BY 4.0' },
  note: '2 metredeki hava sıcaklığı için model tahmini; tarladaki ölçümün yerini tutmaz, bitki seviyesi daha soğuk olabilir. Resmî uyarı değildir',
};
const SEVIYE: Level[] = ['dusuk', 'orta', 'yuksek'];
const sayi = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null);

/** Bültendeki Tarsus noktaları. Seviyeyi bülten verir, burada yeniden hesaplanmaz. */
export function parseAyaz(b: any, now: number): Ayaz[] {
  const bu = geceAdi(now), merkez = YERLER.get('tarsus');
  return (b?.iller ?? []).flatMap((il: any) => il.noktalar ?? []).filter((n: any) => n.ilce === 'Tarsus').flatMap((n: any): Ayaz[] => {
    const geceler = (n.don?.geceler ?? []).flatMap((g: any): Gece[] => {
      const c = sayi(g.en_dusuk_c); if (c === null || g.gece < bu) return [];
      return [{ gece: g.gece, enDusukC: c, saat: g.saat ?? null, donOlasilik: sayi(g.ens?.don_olasilik_yuzde), ayazOlasilik: sayi(g.ens?.ayaz_olasilik_yuzde), p10: sayi(g.ens?.p10_c), p90: sayi(g.ens?.p90_c), level: SEVIYE.includes(g.seviye) ? g.seviye : 'dusuk', guven: g.uyum?.guven ?? null }];
    });
    if (!geceler.length) return [];
    return [{ id: n.id, name: String(n.ad).replace(/^Tarsus.*/, 'Tarsus'), lon: n.boylam, lat: n.enlem, mah: YERLER.get(n.id)?.mah ?? merkez?.mah ?? '', level: geceler[0]!.level, geceler, sonraki: geceler.slice(1).find((g: Gece) => g.level !== 'dusuk') ?? null, polygons: [] }];
  });
}

export async function fetchAyaz(): Promise<Layer<Ayaz>> {
  const b = await getJson('https://www.cukurovadefteri.com/ayaz/gunluk.json'), items = parseAyaz(b, Date.now());
  if (!items.length) throw new Error('Bültende güncel Tarsus gecesi yok');
  return layer(meta, latest([b.uretildi]), items);
}
