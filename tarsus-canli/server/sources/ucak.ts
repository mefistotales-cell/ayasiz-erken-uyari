import type { Ucak, Layer } from '../../shared/contract.ts';
import { getJson, inWorld, layer, type Meta } from '../util.ts';

export const meta: Meta = {
  id: 'ucak', ttl: 200, // tek daire, 200 sn'de bir: günde 432 istek; adsb.lol IP başına 500'e izin verir
  source: { name: 'adsb.lol', url: 'https://adsb.lol', license: 'adsb.lol verisi, ODbL 1.0' },
  note: 'Yalnız ADS-B yayını yapan ve yakınında yer alıcısı olan uçaklar. İki okuma arasında konum en çok 3 dakika tahmin edilir',
};

export function parseAdsb(payloads: any[]): Ucak[] {
  const out = new Map<string, Ucak>();
  for (const p of payloads) for (const a of p.ac ?? []) {
    // TWR ve C* sınıfı kule, araç ve engeldir; uçak değil.
    if (a.lat == null || !inWorld(a.lon, a.lat) || a.seen_pos > 60 || a.t === 'TWR' || String(a.category).startsWith('C')) continue;
    const onGround = a.alt_baro === 'ground';
    out.set(a.hex, {
      id: a.hex, callsign: String(a.flight ?? a.r ?? a.hex).trim(), lon: a.lon, lat: a.lat,
      altM: onGround ? 0 : Math.round((typeof a.alt_baro === 'number' ? a.alt_baro : a.alt_geom ?? 0) * 0.3048),
      headingDeg: a.track ?? a.true_heading ?? 0, speedMs: +((a.gs ?? 0) * 0.514444).toFixed(1), onGround,
      ...(a.t ? { type: a.t } : {}),
      at: new Date(p.now - (a.seen_pos ?? 0) * 1000).toISOString(),
    });
  }
  return [...out.values()];
}

/**
 * Kota kovası: 24 saatte en çok `burst + perDay` istek.
 * Kısayol: bellekte durur; her soğuk başlangıç sıfırlar, her sunucu örneği kendi kotasını tutar.
 * Çok ziyaretçi olursa ortak bir depoya taşınmalı ya da anahtar istenmeli.
 */
export function quota(burst: number, perDay: number, now = Date.now) {
  let tokens = burst, last = now();
  return (n: number) => {
    const t = now(); tokens = Math.min(burst, tokens + ((t - last) / 86_400_000) * perDay); last = t;
    if (tokens < n) return false;
    tokens -= n;
    return true;
  };
}
const adsbQuota = quota(60, 440); // IP başına günde 500 istek

/** Merkez Tarsus, yarıçap 100 deniz mili: dünya kutusunun tamamını örter. */
export async function fetchUcak(): Promise<Layer<Ucak>> {
  if (!adsbQuota(1)) throw new Error('Günlük uçak kotası doldu');
  const got: any = await getJson('https://api.adsb.lol/v2/lat/36.92/lon/34.95/dist/100');
  // Küçük bir kutuda gökyüzü gerçekten boş olabilir: boş liste hata değildir.
  if (!Array.isArray(got?.ac) || !Number.isFinite(got.now)) throw new Error('adsb.lol yanıtı beklenenden farklı');
  return layer(meta, new Date(got.now).toISOString(), parseAdsb([got]));
}
