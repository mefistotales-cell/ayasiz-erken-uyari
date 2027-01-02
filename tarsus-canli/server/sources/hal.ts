import type { Hal, Layer } from '../../shared/contract.ts';
import { getJson, latest, layer, type Meta } from '../util.ts';

export const meta: Meta = {
  id: 'hal', ttl: 3600,
  source: { name: 'Mersin Büyükşehir Belediyesi hal fiyatları', url: 'https://www.mersin.bel.tr/hal-fiyatlari', license: 'Kaynak gösterilerek, Çukurova Defteri derlemesi' },
  note: 'Tarsus halinde toptan satış fiyatı, TL/kg',
};
const ad = (x: string) => x.toLocaleLowerCase('tr').replace(/(^|\s)\p{L}/gu, (h) => h.toLocaleUpperCase('tr'));

export function parseHal(v: any): Hal[] {
  const at = `${v.guncelleme}T00:00:00+03:00`;
  return (v.satirlar ?? []).filter((x: any) => x.sube === 'TARSUS' && [x.enAz, x.enCok, x.ort].every(Number.isFinite)).map((x: any): Hal => ({
    id: [x.urun, x.cins, x.tur].join('|'), urun: ad(x.urun), cins: x.cins === 'DİĞER' ? '' : ad(x.cins), tur: /İYİ TARIM/.test(x.tur) ? 'iyi tarım' : /ORGANİK/.test(x.tur) ? 'organik' : '', enAz: x.enAz, enCok: x.enCok, ort: x.ort, at,
  }));
}

export async function fetchHal(): Promise<Layer<Hal>> {
  const v = await getJson('https://www.cukurovadefteri.com/haber/hal.json'), items = parseHal(v);
  if (!items.length) throw new Error('Tarsus hali için fiyat yok');
  return layer(meta, latest(items.map((i) => i.at)), items);
}
