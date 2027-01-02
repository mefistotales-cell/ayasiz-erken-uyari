import type { Ayaz, Hal } from '../../shared/contract';
import { el, replaceChildren, safeHref, setText, svgEl, type Child } from './dom';
import { derece, fmt1, fmtAge, fmtDate, fmtInt, geceYazi, ilkBuyuk, SEVIYE, yuzde } from './format';
import { uiIcon } from './icons';
import type { Actions, AppState } from './types';

/** Gecelere göre en düşük sıcaklık: çizgi en soğuk nokta, bant noktaların tamamı, kesik çizgi 0 °C. */
function grafik(all: Ayaz[]): HTMLElement | null {
  const ad = [...new Set(all.flatMap((a) => a.geceler.map((g) => g.gece)))].sort();
  const gun = ad.flatMap((gece) => {
    const v = all.flatMap((a) => { const g = a.geceler.find((x) => x.gece === gece); return g ? [{ c: g.enDusukC, name: a.name }] : []; }).sort((a, b) => a.c - b.c);
    return v.length >= all.length / 2 ? [{ gece, alt: v[0]!, ust: v.at(-1)!, risk: all.filter((a) => a.geceler.some((g) => g.gece === gece && g.level !== 'dusuk')).length }] : [];
  });
  if (gun.length < 2) return null;
  const W = 300, H = 118, L = 26, R = 8, T = 10, B = 22, lo = Math.min(-1, Math.floor(Math.min(...gun.map((g) => g.alt.c)) - 0.5)), hi = Math.ceil(Math.max(...gun.map((g) => g.ust.c)) + 0.5);
  const x = (i: number) => L + 12 + (i / (gun.length - 1)) * (W - L - R - 24), y = (c: number) => T + ((hi - c) / (hi - lo)) * (H - T - B);
  const pts = (f: (g: typeof gun[number]) => number) => gun.map((g, i) => `${x(i).toFixed(1)},${y(f(g)).toFixed(1)}`);
  const tip = el('div', { class: 'ev-en-tooltip', hidden: true }), cursor = svgEl('line', { y1: T, y2: H - B, stroke: 'var(--ev-accent)', 'stroke-width': 1, visibility: 'hidden' });
  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, class: 'ev-en-svg', role: 'img', 'aria-label': `Gecelerin en düşük sıcaklığı: ${gun.map((g) => `${fmtDate(g.gece)} ${derece(g.alt.c)}`).join('; ')}` },
    svgEl('line', { x1: L, x2: W - R, y1: T, y2: T, stroke: 'var(--ev-border)', 'stroke-width': 0.8 }),
    svgEl('text', { x: L - 5, y: T + 4, 'text-anchor': 'end', class: 'ev-svg-tick' }, `${hi}°`), svgEl('text', { x: L - 5, y: y(0) + 4, 'text-anchor': 'end', class: 'ev-svg-tick' }, '0°'),
    svgEl('path', { d: `M${pts((g) => g.ust.c).join('L')}L${pts((g) => g.alt.c).reverse().join('L')}Z`, fill: 'var(--ev-accent)', 'fill-opacity': 0.14 }),
    svgEl('line', { x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: 'var(--ev-border-strong)', 'stroke-width': 1, 'stroke-dasharray': '4 3' }), cursor,
    svgEl('path', { d: `M${pts((g) => g.alt.c).join('L')}`, fill: 'none', stroke: 'var(--ev-accent)', 'stroke-width': 2, 'stroke-linejoin': 'round' }),
    ...gun.map((g, i) => svgEl('circle', { cx: x(i).toFixed(1), cy: y(g.alt.c).toFixed(1), r: 4, fill: 'var(--ev-accent)', stroke: 'var(--ev-surface-solid)', 'stroke-width': 2 })),
    ...gun.map((g, i) => svgEl('text', { x: x(i).toFixed(1), y: H - 5, 'text-anchor': 'middle', class: 'ev-svg-tick' }, fmtDate(g.gece)!.replace(/(\d+ \S{3})\S*/, '$1'))));
  svg.addEventListener('pointermove', (e) => {
    const r = svg.getBoundingClientRect(), i = Math.max(0, Math.min(gun.length - 1, Math.round((((e.clientX - r.left) / r.width) * W - x(0)) / (x(1) - x(0))))), g = gun[i]!;
    cursor.setAttribute('x1', x(i).toFixed(1)); cursor.setAttribute('x2', x(i).toFixed(1)); cursor.setAttribute('visibility', 'visible');
    setText(tip, `${g.alt.name} ${derece(g.alt.c)}, ${g.risk ? `${g.risk} noktada risk` : 'risk düşük'}`); tip.hidden = false; tip.style.left = `${Math.max(30, Math.min(70, (x(i) / W) * 100))}%`;
  });
  svg.addEventListener('pointerleave', () => { cursor.setAttribute('visibility', 'hidden'); tip.hidden = true; });
  return el('div', null, el('div', { class: 'ev-en-subhead' }, el('span', { class: 'ev-en-sublabel' }, 'Gecelerin en düşüğü'), el('span', { class: 'ev-en-peek' }, 'çizgi en soğuk nokta')), el('div', { class: 'ev-en-chart-wrap' }, svg, tip));
}

const baslik = (...c: string[]) => el('thead', null, el('tr', null, ...c.map((x) => el('th', { scope: 'col' }, x))));
function noktalar(all: Ayaz[], s: AppState, actions: Actions): HTMLElement {
  return el('table', { class: 'ev-tablo' }, baslik('Nokta', 'En düşük', 'Don olasılığı'), el('tbody', null, ...[...all].sort((a, b) => a.geceler[0]!.enDusukC - b.geceler[0]!.enDusukC).map((a) => {
    const g = a.geceler[0]!, b = el('button', { type: 'button', class: 'ev-link-btn' }, el('span', { class: `ev-level-dot ev-nokta-${a.level}`, title: SEVIYE[a.level] }), el('span', { class: 'ev-sr' }, `${SEVIYE[a.level]}: `), a.name);
    // Haritada yalnız risk bekleyen noktalar boyalı; ötekilerde köyün kartı açılır
    b.addEventListener('click', () => { const y = s.yerler.find((c) => c.id === a.id); if (a.level !== 'dusuk' || a.sonraki || !y) actions.open({ kind: 'ayaz', data: a }, 170); else actions.visit(y); });
    return el('tr', null, el('td', null, b), el('td', null, derece(g.enDusukC)), el('td', null, g.donOlasilik === null ? 'yok' : yuzde(g.donOlasilik)));
  })));
}
function fiyatlar(items: Hal[]): HTMLElement {
  return el('table', { class: 'ev-tablo' }, baslik('Ürün', 'TL/kg', 'Ortalama'), el('tbody', null, ...items.map((h) => {
    const ek = [h.cins, h.tur].filter(Boolean).join(', ');
    return el('tr', null, el('td', null, h.urun, ek ? el('small', null, ` ${ek}`) : null), el('td', null, h.enAz === h.enCok ? fmt1(h.enAz) : `${fmt1(h.enAz)} – ${fmt1(h.enCok)}`), el('td', null, fmt1(h.ort)));
  })));
}
function kaynak(src: { name: string; url: string }, when: string): HTMLElement {
  const href = safeHref(src.url);
  return el('div', { class: 'ev-en-foot' }, href ? el('a', { class: 'ev-card-source-link', href, target: '_blank', rel: 'noopener noreferrer' }, src.name, uiIcon('external', 11)) : el('span', null, src.name), el('span', null, when));
}

export function createAyazPanel(actions: Actions): { element: HTMLElement; update(s: AppState): void } {
  const LAP = 2 * Math.PI * 17, wheel = svgEl('circle', { cx: 22, cy: 22, r: 17, class: 'ev-wheel-fill', 'stroke-dasharray': LAP, 'stroke-dashoffset': LAP, transform: 'rotate(-90 22 22)' });
  const main = el('span', { class: 'ev-en-main' }, 'Don tahmini'), peek = el('span', { class: 'ev-en-peek' }), body = el('div', { class: 'ev-en-body' });
  const root = el('section', { class: 'ev-energia', 'aria-label': 'Ayaz ve hal' },
    el('div', { class: 'ev-en-head' }, svgEl('svg', { viewBox: '0 0 44 44', width: 44, height: 44, 'aria-hidden': 'true', class: 'ev-wheel' }, svgEl('circle', { cx: 22, cy: 22, r: 17, class: 'ev-wheel-track' }), wheel, svgEl('path', { d: 'M22 13.5v17M14.6 17.8l14.8 8.5M29.4 17.8l-14.8 8.5', class: 'ev-wheel-bolt' })), el('span', { class: 'ev-en-head-text' }, main, peek)), body);
  let last = '';
  return { element: root, update(s) {
    const a = s.layers.ayaz, h = s.layers.hal, all = a?.items ?? [], key = [a?.status, a?.updatedAt, all[0]?.geceler[0]?.gece, all.length, h?.status, h?.updatedAt, s.yerler.length, Math.floor(Date.now() / 600_000)].join();
    if (key === last) return; last = key;
    const ilk = all[0]?.geceler[0], risk = all.filter((x) => x.level !== 'dusuk').length, soguk = [...all].sort((x, y) => x.geceler[0]!.enDusukC - y.geceler[0]!.enDusukC)[0];
    wheel.style.strokeDashoffset = String(LAP * (1 - (all.length ? risk / all.length : 0)));
    setText(main, ilk ? `${ilkBuyuk(geceYazi(ilk.gece))} ${fmtInt(all.length)} noktanın ${risk ? `${fmtInt(risk)} tanesinde` : 'hiçbirinde'} don riski ${risk ? 'var' : 'yok'}` : 'Don tahmini');
    setText(peek, ilk ? 'Ayaz bülteninin tahmini, 2 metredeki hava' : a?.status === 'error' ? 'Şu an veri yok' : 'Yükleniyor');
    const nodes: Child[] = [
      a?.status === 'stale' ? el('p', { class: 'ev-status-note' }, `Eski veri (${fmtAge(a.updatedAt)}), kaynak gecikti.`) : null,
      soguk ? el('div', { class: 'ev-en-demand-head' }, el('div', { class: 'ev-en-big' }, fmt1(soguk.geceler[0]!.enDusukC), el('span', { class: 'ev-en-unit' }, ' °C')), el('div', { class: 'ev-en-meta' }, el('span', null, 'en soğuk beklenen nokta'), el('span', null, `${soguk.name}${soguk.geceler[0]!.saat ? `, saat ${soguk.geceler[0]!.saat}` : ''}`))) : null,
      all.length ? grafik(all) : null, all.length ? noktalar(all, s, actions) : a ? el('p', { class: 'ev-en-empty' }, 'Don tahmini şu an alınamıyor.') : null,
      all.length ? el('p', { class: 'ev-parte-note' }, 'Bitki seviyesi 2 metredeki havadan daha soğuk olabilir. Resmî uyarı değildir.') : null, a && all.length ? kaynak(a.source, fmtAge(a.updatedAt) ?? '') : null,
      h?.items.length ? el('section', { class: 'ev-block' }, el('h3', { class: 'ev-block-title' }, `Tarsus hali, ${fmtDate(h.updatedAt)}`), fiyatlar(h.items)) : null, h?.items.length ? kaynak(h.source, 'toptan fiyat') : null,
    ];
    replaceChildren(body, ...nodes);
  } };
}
