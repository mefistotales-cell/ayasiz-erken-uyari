import { rasterStatus } from '../data/vigencia';
import { BIOMES, type LayerId, type RasterId } from '../../shared/contract';
import { el, replaceChildren, setAttr, setClass, setText } from './dom';
import { fmtAge, fmtInt, fmt1 } from './format';
import { layerIcon, uiIcon } from './icons';
import type { AppState, ToggleId } from './types';

interface LayerDef { id: ToggleId; label: string; kind: 'live' | 'raster' | 'static'; what: string }

/** Katmanlar, konusuna göre dörder dörder. */
const GROUPS: { title: string; layers: LayerDef[] }[] = [
  { title: 'Gökyüzü', layers: [
    { id: 'bulut', label: 'Bulut', kind: 'raster', what: 'Meteosat uydusunun gördüğü bulutlar. Haritadaki yükseklikleri temsilîdir.' },
    { id: 'yagmur', label: 'Yağmur', kind: 'raster', what: 'Uydunun tahmin ettiği yağış: nerede ve ne kadar.' },
    { id: 'simsek', label: 'Şimşek', kind: 'raster', what: 'Uydunun gördüğü şimşekler.' },
    { id: 'hava', label: 'Hava', kind: 'live', what: 'Yerlerin şu anki sıcaklığı, rüzgârı ve gökyüzü; model tahmini.' },
  ] },
  { title: 'Uyarı ve ölçüm', layers: [
    { id: 'ayaz', label: 'Ayaz', kind: 'live', what: 'Ayaz bülteninin don tahmini. Dolu alan bu geceyi, yalnız çerçeve ileriki geceyi gösterir; boyanan alan noktanın mahallesidir, tahmin noktanın kendisi içindir.' },
    { id: 'olcum', label: 'İstasyon', kind: 'live', what: 'Tarladaki istasyonların ve havalimanının gerçek ölçümü.' },
    { id: 'yangin', label: 'Sıcak nokta', kind: 'live', what: 'Uydunun son 24 saatte gördüğü sıcak noktalar. Hepsi yangın değildir.' },
    { id: 'deprem', label: 'Deprem', kind: 'live', what: 'Son 10 günün depremleri.' },
  ] },
  { title: 'Arazi', layers: [
    { id: 'mahalleler', label: 'Sınırlar', kind: 'static', what: 'Mahalle ve köy sınırları. Düz çizgi OpenStreetMap kaydıdır; kesikli çizgi hesapla bulunmuş yaklaşık köy alanıdır, resmî sınır değildir.' },
    { id: 'yerler', label: 'Yer adları', kind: 'static', what: 'Mahalle ve köy adları. Birine dokun, oraya git.' },
    { id: 'ortu', label: 'Örtü', kind: 'static', what: 'Arazinin örtüsü: orman, maki, tarla, bahçe, yerleşim…' },
    { id: 'ucak', label: 'Uçak', kind: 'live', what: 'Havadaki uçaklar.' },
  ] },
];

export interface LayersPanelHandle {
  element: HTMLElement;
  /** İşaret edilen katmanın ne olduğu. */
  detail: HTMLElement;
  update(state: AppState, nowMs: number): void;
}
interface Info { status: 'loading' | 'ok' | 'stale' | 'error'; count: string; age: string; note: string }

function info(def: LayerDef, state: AppState, nowMs: number): Info {
  if (def.kind === 'raster') {
    const t = state.rasterTimes[def.id as RasterId], st = rasterStatus(t, nowMs);
    return { status: st === 'pending' ? 'loading' : st, count: '', age: t ? `Görüntü ${fmtAge(t, nowMs)} çekildi.` : '', note: st === 'stale' ? 'Çok eski olduğu için çizilmiyor.' : '' };
  }
  if (def.kind === 'live') {
    const l = state.layers[def.id as Exclude<LayerId, 'hal'>];
    if (!l) return { status: 'loading', count: '', age: '', note: '' };
    if (l.status === 'error') return { status: 'error', count: '', age: '', note: '' };
    const n = def.id === 'ayaz' ? state.layers.ayaz!.items.filter((a) => a.level !== 'dusuk' || a.sonraki).length : def.id === 'ucak' ? state.layers.ucak!.items.filter((a) => !a.onGround).length : l.items.length, age = fmtAge(l.updatedAt, nowMs);
    return { status: l.status, count: fmtInt(n), age: age ? `Veri ${age}.` : '', note: `${l.status === 'stale' ? 'Kaynak şu an yanıt vermiyor, son alınan gösteriliyor. ' : ''}${l.note ? `${l.note}.` : ''}`.trim() };
  }
  const n = def.id === 'yerler' ? state.yerler.length : def.id === 'mahalleler' ? state.mahalleler.length : 1;
  return { status: n ? 'ok' : 'loading', count: def.id === 'ortu' || !n ? '' : fmtInt(n), age: '', note: '' };
}
const STATUS = { loading: 'yükleniyor', ok: '', stale: 'eski veri', error: 'şu an veri yok' };

export function createLayersPanel(onToggle: (id: ToggleId, on: boolean) => void): LayersPanelHandle {
  const detailTitle = el('strong'), detailText = el('span'), detail = el('p', { class: 'ev-inv-detail', id: 'ev-inv-detail' }, detailTitle, ' ', detailText);
  const root = el('section', { class: 'ev-layers', 'aria-label': 'Haritada ne görünsün' });
  let latest: { state: AppState; now: number } | null = null, focus: LayerDef | null = null;

  const tiles = GROUPS.flatMap(({ title, layers }) => {
    const made = layers.map((def) => {
      const btn = el('button', { type: 'button', class: 'ev-tile', 'data-id': def.id, 'aria-pressed': 'false', 'aria-describedby': 'ev-inv-detail' }, el('span', { class: 'ev-tile-icon' }, layerIcon(def.id, 22)), el('span', { class: 'ev-tile-name' }, def.label));
      const show = () => { focus = def; describe(); };
      btn.addEventListener('pointerenter', show); btn.addEventListener('focus', show);
      btn.addEventListener('click', () => { show(); onToggle(def.id, btn.getAttribute('aria-pressed') !== 'true'); });
      return { def, btn };
    });
    root.append(el('div', { class: 'ev-inv', role: 'group', 'aria-label': title }, el('h3', { class: 'ev-inv-title' }, title), ...made.map((m) => m.btn)));
    return made;
  });
  root.addEventListener('pointerleave', () => { focus = null; describe(); });

  function describe(): void {
    if (!focus || !latest) { setText(detailTitle, ''); setText(detailText, 'Göstermek ya da gizlemek için bir katmana dokun.'); return; }
    const i = info(focus, latest.state, latest.now);
    setText(detailTitle, `${focus.label}${i.count ? `, ${i.count}` : ''}.`);
    setText(detailText, [focus.what, i.status === 'loading' ? 'Yükleniyor…' : i.status === 'error' ? 'Kaynak şu an yanıt vermiyor.' : i.age, i.note].filter(Boolean).join(' '));
  }
  describe();

  return {
    element: root, detail,
    update(state, now) {
      latest = { state, now };
      for (const { def, btn } of tiles) {
        const i = info(def, state, now), on = state.visible[def.id];
        setAttr(btn, 'aria-pressed', String(on)); setAttr(btn, 'data-status', i.status);
        setAttr(btn, 'aria-label', [def.label, i.count, STATUS[i.status]].filter(Boolean).join(', '));
      }
      if (focus) describe();
    },
  };
}

interface BiomeStat {
  id: number;
  name: string;
  areaKm2: number;
  pct: number;
}

export interface BiomeLegendHandle {
  element: HTMLElement;
  update(visible: boolean): void;
}

export function createBiomeLegend(): BiomeLegendHandle {
  const root = el('aside', { class: 'ev-legend ev-surface', 'aria-label': 'Örtü göstergesi', hidden: true });
  let collapsed = false;
  let fetched = false;
  let statsById = new Map<number, BiomeStat>();

  const headerBtn = el(
    'button',
    { type: 'button', class: 'ev-panel-header ev-legend-header', 'aria-expanded': 'true' },
    el('span', { class: 'ev-panel-title-wrap' }, layerIcon('ortu', 14), el('span', { class: 'ev-panel-title' }, 'Arazi örtüsü')),
    el('span', { class: 'ev-chevron' }, uiIcon('chevron', 13)),
  );
  const list = el('ul', { class: 'ev-legend-list' });
  root.append(headerBtn, list);

  function renderItems(): void {
    const items: HTMLElement[] = [];
    for (const b of BIOMES) {
      if (!b) continue;
      const stat = statsById.get(b.id);
      const swatch = el('span', { class: 'ev-biome-swatch' });
      swatch.style.backgroundColor = b.color;
      items.push(
        el(
          'li',
          { class: 'ev-legend-item' },
          swatch,
          el('span', { class: 'ev-legend-name' }, b.name),
          stat ? el('span', { class: 'ev-legend-pct' }, stat.pct > 0 && stat.pct < 0.05 ? '<%0,1' : `%${fmt1(stat.pct)}`) : null,
        ),
      );
    }
    replaceChildren(list, ...items);
  }

  headerBtn.addEventListener('click', () => {
    collapsed = !collapsed;
    list.hidden = collapsed;
    setClass(root, 'is-collapsed', collapsed);
    setAttr(headerBtn, 'aria-expanded', String(!collapsed));
  });

  renderItems();

  function loadStats(): void {
    if (fetched) return;
    fetched = true;
    fetch('geo/ortu-payi.json')
      .then((res) => (res.ok ? res.json() : null))
      .then((data: unknown) => {
        if (!Array.isArray(data)) return;
        const map = new Map<number, BiomeStat>();
        for (const row of data) {
          if (row && typeof row === 'object' && 'id' in row && 'pct' in row) {
            const s = row as BiomeStat;
            if (typeof s.id === 'number' && typeof s.pct === 'number') {
              map.set(s.id, s);
            }
          }
        }
        if (map.size > 0) {
          statsById = map;
          renderItems();
        }
      })
      .catch(() => {
        // Dosya yoksa paylar yazılmaz.
      });
  }

  return {
    element: root,
    update(visible: boolean) {
      if (root.hidden === !visible) return;
      root.hidden = !visible;
      if (visible) loadStats();
    },
  };
}
