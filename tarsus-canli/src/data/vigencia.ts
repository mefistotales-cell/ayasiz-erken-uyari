import type { Ayaz, Layer, LayerId, Level } from '../../shared/contract';
import { geceAdi } from '../../shared/zaman.ts';

const MIN = 60_000, H = 60 * MIN;
/** Bir yanıt ne kadar gecikince "eski" sayılır (sunucu önbelleğinin iki ömrünü kapsar). */
const SINCE_FETCH: Record<LayerId, number> = { ucak: 25 * MIN, ayaz: 45 * MIN, deprem: H, yangin: 3 * H, hava: 2 * H, olcum: 2 * H, hal: 48 * H };
/** Kaynağın sürekli ürettiği verinin kendi yaşı için üst sınır. */
const SINCE_DATA: Partial<Record<LayerId, number>> = { ucak: 15 * MIN, hava: 3 * H, olcum: 3 * H, ayaz: 30 * H };
/** Artık çizilmeyenler: eski konum yanlış konumdur, eski ölçüm "şu an" değildir. */
const DROP: Partial<Record<LayerId, number>> = { ucak: 15 * MIN, yangin: 24 * H, olcum: 3 * H };

const LEVEL: Record<Level, number> = { yuksek: 2, orta: 1, dusuk: 0 };
/** Önce bu gecesi ağır olan, sonra ileride en erken riske giren, sonra en soğuk. */
export const bySeverity = (a: Ayaz, b: Ayaz) => LEVEL[b.level] - LEVEL[a.level]
  || (a.sonraki?.gece ?? '9').localeCompare(b.sonraki?.gece ?? '9') || a.geceler[0]!.enDusukC - b.geceler[0]!.enDusukC;

/** Bir süre önce üretilmiş yanıtın ŞU AN geçerli hâli: biten geceyi düşürür, eskiyi çıkarır, gecikmeyi işaretler. */
export function settle<T>(layer: Layer<T>, now: number): Layer<T> {
  const { id } = layer; if (layer.status === 'error') return layer;
  let items = layer.items as unknown[];
  if (id === 'ayaz') {
    const bu = geceAdi(now);
    items = (items as Ayaz[]).flatMap((a) => {
      const geceler = a.geceler.filter((g) => g.gece >= bu); if (!geceler.length) return [];
      return geceler.length === a.geceler.length ? [a] : [{ ...a, geceler, level: geceler[0]!.level, sonraki: geceler.slice(1).find((g) => g.level !== 'dusuk') ?? null }];
    });
  }
  const drop = DROP[id]; if (drop) items = (items as { at: string }[]).filter((i) => !(now - Date.parse(i.at) > drop));
  const data = SINCE_DATA[id];
  const late = now - Date.parse(layer.fetchedAt) > SINCE_FETCH[id] || (!!data && !!layer.updatedAt && now - Date.parse(layer.updatedAt) > data);
  return { ...layer, status: late ? 'stale' : layer.status, items: items as T[] };
}

/** Uydu görüntüleri yaklaşık 30 dakika gecikmeyle yayımlanır; 75 dakikayı geçen "şu an" diye çizilmez. */
export const rasterStatus = (time: string | null | undefined, now: number): 'pending' | 'ok' | 'stale' | 'error' =>
  time === undefined ? 'pending' : time === null ? 'error' : now - Date.parse(time) > 75 * MIN ? 'stale' : 'ok';
