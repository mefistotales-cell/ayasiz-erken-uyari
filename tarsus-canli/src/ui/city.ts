import { BIOMES, type Yer } from '../../shared/contract';
import { nearest } from '../game/facts';
import { el, type Child } from './dom';
import { derece, fmt1, fmtAge, fmtInt, fmtTime, geceYazi, havaYazi, ilkBuyuk, SEVIYE, yuzde } from './format';
import { AYAZ_KM, cerca } from '../data/parte';
import { lineas } from './parte';
import { layerIcon, starIcon, uiIcon, weatherIcon } from './icons';
import type { Actions, AppState } from './types';

/** Değerine doğru sayarak çıkan rakam. Ekran okuyucu son değeri alır. */
function countUp(value: number, animate: boolean): HTMLElement {
  const shown = el('span', { 'aria-hidden': 'true' }, fmt1(animate ? 0 : value)), node = el('span', { class: 'ev-count' }, shown, el('span', { class: 'ev-sr' }, fmt1(value)));
  if (animate) {
    const t0 = performance.now() + 120, step = (t: number) => {
      const k = Math.min(1, Math.max(0, (t - t0) / 800)); shown.textContent = fmt1(value * (1 - (1 - k) ** 4));
      if (k < 1 && node.isConnected) requestAnimationFrame(step); else shown.textContent = fmt1(value);
    };
    requestAnimationFrame(step);
  }
  return node;
}

const tile = (icon: Child, value: Child, label: Child, extra = ''): HTMLElement =>
  el('div', { class: `ev-fact ${extra}` }, el('span', { class: 'ev-fact-icon' }, icon), el('span', { class: 'ev-fact-text' }, el('span', { class: 'ev-fact-value' }, value), el('span', { class: 'ev-fact-label' }, label)));
const waiting = (icon: Child, label: string) => tile(icon, el('span', { class: 'ev-shimmer', 'aria-label': 'Yükleniyor' }), label, 'is-loading');

/** 24 saatin sıcaklığı: saat başına bir çubuk, üstüne gelince değeri yazar. */
function saatler(t: { at: string; tempC: number }[]): HTMLElement | null {
  if (t.length < 6) return null;
  const min = Math.min(...t.map((x) => x.tempC)), max = Math.max(...t.map((x) => x.tempC)), ozet = `${fmt1(min)} ile ${fmt1(max)} °C arası`, say = el('span', { class: 'ev-en-pvpc-value' }, ozet);
  const bars = el('div', { class: 'ev-pvpc-bars', role: 'img', 'aria-label': `Önümüzdeki 24 saatte sıcaklık ${ozet}` }, ...t.map((x) => {
    const fill = el('span', { class: 'ev-pvpc-fill' }); fill.style.height = `${16 + (84 * (x.tempC - min)) / Math.max(1, max - min)}%`;
    const bar = el('span', { class: `ev-pvpc-bar${x.tempC <= 2 ? ' is-low' : ''}`, title: `${fmtTime(x.at)}: ${derece(x.tempC)}` }, fill);
    bar.addEventListener('pointerenter', () => { say.textContent = `${fmtTime(x.at)}, ${derece(x.tempC)}`; }); bar.addEventListener('pointerleave', () => { say.textContent = ozet; });
    return bar;
  }));
  return el('div', { class: 'ev-saat' }, el('div', { class: 'ev-en-subhead' }, el('span', { class: 'ev-en-sublabel' }, 'Önümüzdeki 24 saat'), say), bars,
    el('div', { class: 'ev-pvpc-axis', 'aria-hidden': 'true' }, el('span', null, fmtTime(t[0]!.at)), el('span', null, fmtTime(t[Math.floor(t.length / 2)]!.at)), el('span', null, fmtTime(t.at(-1)!.at))));
}

const SINIR = {
  osm: 'Bu mahallenin sınırı OpenStreetMap kaydından alındı.',
  yaklasik: 'Çizilen köy sınırı resmî değil. Açık veride köy sınırı bulunmadığı için alan, köy merkezlerine yürüme süresine göre hesaplandı.',
};
let moreOpen = false;

export function cityCard(d: Yer, state: AppState, actions: Actions, fresh: boolean): { title: string; kicker: string; nodes: Child[] } {
  const animate = fresh && !matchMedia('(prefers-reduced-motion: reduce)').matches, t = state.tahmin[d.id];
  const block = (title: string, body: HTMLElement | null) => (body?.childElementCount ? el('section', { class: 'ev-block' }, el('h3', { class: 'ev-block-title' }, title), body) : null);

  // --- O yerin sıcaklığı
  const w = t && havaYazi(t.simdi.code);
  const hero = el('section', { class: 'ev-wallet', 'aria-label': 'Sıcaklık' }, el('div', { class: 'ev-termo', 'aria-hidden': 'true' }, w ? weatherIcon(w.category, 32) : uiIcon('termo', 30)),
    el('div', { class: 'ev-wallet-main' },
      t ? el('p', { class: `ev-wallet-num${t.simdi.tempC <= 2 ? ' is-soguk' : ''}` }, countUp(t.simdi.tempC, animate), el('span', { class: 'ev-wallet-unit' }, ' °C')) : t === null ? el('p', { class: 'ev-wallet-num is-none' }, 'Alınamadı') : el('span', { class: 'ev-shimmer', 'aria-label': 'Yükleniyor' }),
      el('p', { class: 'ev-wallet-label' }, t ? `${w!.label.toLocaleLowerCase('tr')}, bu saatin tahmini` : t === null ? 'Hava tahmini şu an gelmiyor, yeniden denenecek.' : 'Hava tahmini geliyor')));

  // --- Bu gece ve yakındaki gerçek ölçüm
  const gece = t?.geceler[0], ol = state.layers.olcum, n = ol && ol.status !== 'error' ? nearest(ol.items, d, 12) : null;
  const ay = state.layers.ayaz, nokta = ay?.status !== 'error' && d.ayazKm <= AYAZ_KM ? ay?.items.find((a) => a.id === d.ayaz) : undefined, g0 = nokta?.geceler[0];
  const now = el('div', { class: 'ev-facts' },
    gece ? tile(uiIcon('termo', 20), derece(gece.enDusukC), `${geceYazi(gece.gece)} en düşük tahmin, saat ${fmtTime(gece.at)}`) : t === undefined ? waiting(uiIcon('termo', 20), 'gece en düşük') : null,
    g0 && g0.donOlasilik !== null ? tile(layerIcon('ayaz', 20), yuzde(g0.donOlasilik), `${geceYazi(g0.gece)} don olasılığı${nokta!.id === d.id ? '' : `, ${nokta!.name} noktası (${fmtInt(Math.max(1, Math.round(d.ayazKm)))} km)`}. ${SEVIYE[g0.level]}`) : null,
    !ol ? waiting(layerIcon('olcum', 20), 'yakın istasyon') : n ? tile(layerIcon('olcum', 20), derece(n.item.tempC), `ölçüldü: ${n.item.name}, ${fmtInt(Math.max(1, Math.round(n.km)))} km ötede, ${fmtAge(n.item.at)}`) : null,
    t ? tile(layerIcon('hava', 20), `${fmtInt(Math.round(t.simdi.windKmh))} km/sa`, 'rüzgâr, bu saatin tahmini') : null);

  // --- Yakında olanlar
  const c = cerca(state, d);
  const around = el('div', null, c.lines.length ? lineas(c.lines, actions) : null,
    el('p', { class: 'ev-parte-note' }, c.loading ? 'Don tahmini, sıcak noktalar ve depremler bakılıyor…' : [
      c.more ? `Çevrede ${fmtInt(c.more)} tane daha var.` : c.lines.length || c.unknown.length || c.gap ? '' : '25 km içinde sıcak nokta, 40 km içinde deprem kaydı yok.',
      c.unknown.length ? `Bakılamadı: ${c.unknown.join(', ')}.` : '', c.gap ? `${c.gap}.` : ''].filter(Boolean).join(' ') || null));

  // --- Yerin kendisi
  const ortu = Object.entries(d.ortu).sort((a, b) => b[1] - a[1]).slice(0, 2).flatMap(([id, p]) => { const b = BIOMES[Number(id) as 1]; return b ? [tile(layerIcon('ortu', 20), yuzde(p), b.name.toLocaleLowerCase('tr'))] : []; });
  const place = el('div', { class: 'ev-facts' },
    tile(uiIcon('monte', 20), `${fmtInt(d.rakim)} m`, 'merkezinin rakımı'),
    tile(uiIcon('casa', 20), fmtInt(d.bina), d.tur === 'merkez' ? '46 mahallede, haritadaki bina' : 'haritadaki bina'),
    tile(uiIcon('regla', 20), `${d.alanKm2 < 100 ? fmt1(d.alanKm2) : fmtInt(d.alanKm2)} km²`, d.sinir === 'osm' ? 'alan' : 'yaklaşık alan'),
    d.tur === 'merkez' ? null : tile(uiIcon('yol', 20), `${fmt1(d.merkezKm)} km`, 'ilçe merkezine, kuş uçuşu'),
    tile(uiIcon('su', 20), `${d.denizKm < 10 ? fmt1(d.denizKm) : fmtInt(Math.round(d.denizKm))} km`, 'denize, kuş uçuşu'),
    ...(d.tur === 'merkez' ? [] : ortu));

  // --- Önce en çok bakılan; gerisi katlı. Açılırsa sonraki yerde de açık kalır.
  const more = el('details', { class: 'ev-more', open: moreOpen }, el('summary', null, d.tur === 'koy' ? 'Köy bilgileri' : d.tur === 'sehir' ? 'Mahalle bilgileri' : 'Merkez bilgileri', el('span', { class: 'ev-chevron' }, uiIcon('chevron', 15))), block('Yer', place),
    d.tur === 'merkez' ? null : el('p', { class: 'ev-sinir' }, SINIR[d.sinir]));
  more.addEventListener('toggle', () => { moreOpen = more.open; });

  return {
    title: d.name, kicker: { merkez: 'İlçe merkezi', sehir: 'Şehir mahallesi', koy: 'Köy, mahalle statüsünde' }[d.tur],
    nodes: [hero, t ? saatler(t.saatler) : null, block(ilkBuyuk(gece ? `${geceYazi(gece.gece)} ve şimdi` : 'şimdi'), now), block('Yakında olanlar', around), more],
  };
}
export const visited = (on: boolean) => el('span', { class: on ? 'ev-seal is-on' : 'ev-seal', title: on ? 'Gidildi' : 'Henüz gidilmedi' }, starIcon(20));
