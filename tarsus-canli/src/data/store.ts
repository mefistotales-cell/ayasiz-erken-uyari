import type { Layer, LayerId, LayerItems } from '../../shared/contract';
import { settle } from './vigencia';

/** Tarayıcının kaç saniyede bir sorduğu. Sunucu her kaynağı kendi dayanıklılığına göre önbellekte tutar. */
const EVERY: Record<LayerId, number> = { ucak: 60, deprem: 120, ayaz: 300, yangin: 900, olcum: 600, hava: 900, hal: 7200 };

/** Durmadan değişenler görünmezken daha seyrek sorulur; açılınca kendiliğinden güncellenir. */
const LAZY = (id: LayerId) => (id === 'ucak' ? 180_000 : 0);

type Sink = <K extends LayerId>(id: K, layer: Layer<LayerItems[K]>) => void;

export function poll(hidden: (id: LayerId) => boolean, sink: Sink) {
  // `good` = işe yarar son yanıt. Hata onu asla ezmez.
  const good = new Map<LayerId, Layer<unknown>>(), due = new Map<LayerId, number>(), busy = new Set<LayerId>(), shown = new Map<LayerId, string>();
  /** `force` ile her zaman; onsuz, yalnız geçen süre bir şeyi değiştirdiyse (gece biter, veri eskir). */
  const show = <K extends LayerId>(id: K, layer: Layer<LayerItems[K]>, force: boolean) => {
    const l = settle(layer, Date.now()), print = `${l.status}|${l.items.length}|${id === 'ayaz' ? (l.items as LayerItems['ayaz'][]).map((a) => a.geceler[0]!.gece).join() : ''}`;
    if (force || shown.get(id) !== print) { shown.set(id, print); sink(id, l); }
  };
  const load = async <K extends LayerId>(id: K) => {
    if (busy.has(id)) return;
    busy.add(id);
    let wait = EVERY[id];
    try {
      const r = await fetch(`api/katman?id=${id}`, { signal: AbortSignal.timeout(30_000) });
      if (!r.ok) throw new Error(String(r.status));
      const l = (await r.json()) as Layer<LayerItems[K]>;
      if (l.status === 'error') throw new Error('kaynakta veri yok');
      good.set(id, l); show(id, l, true);
    } catch {
      wait = 45;
      const old = good.get(id) as Layer<LayerItems[K]> | undefined;
      if (old) { const late = { ...old, status: 'stale' as const }; good.set(id, late); show(id, late, true); }
      else sink(id, { id, updatedAt: null, fetchedAt: new Date().toISOString(), status: 'error', source: { name: '', url: '', license: '' }, items: [] });
    } finally { busy.delete(id); due.set(id, Date.now() + wait * 1000); }
  };
  const ids = Object.keys(EVERY) as LayerId[];
  const tick = () => {
    if (document.hidden) return;
    for (const id of ids) { const l = good.get(id); if (l) show(id, l as never, false); if ((due.get(id) ?? 0) + (hidden(id) ? LAZY(id) : 0) <= Date.now()) void load(id); }
  };
  tick(); setInterval(tick, 5000); document.addEventListener('visibilitychange', tick);
}
