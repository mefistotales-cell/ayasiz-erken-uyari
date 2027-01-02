import { LEVELS, level, MEDALS, MISSIONS, TOPLAM, type GameEvent } from '../game/index';
import { el, replaceChildren, setAttr, setClass, setText, svgEl } from './dom';
import { fmtInt } from './format';
import { starIcon, starPath, uiIcon } from './icons';
import { project, SILUETA } from './silueta';
import type { Actions, AppState } from './types';

const RING = 2 * Math.PI * 27;
/** İlerlemeyi gösteren mühür: defteri açar. */
function createEmblem(open: () => void) {
  const ring = svgEl('circle', { cx: 32, cy: 32, r: 27, class: 'ev-emblem-ring', 'stroke-dasharray': RING, 'stroke-dashoffset': RING, transform: 'rotate(-90 32 32)' });
  const n = svgEl('text', { x: 32, y: 37, 'text-anchor': 'middle', class: 'ev-emblem-n' }, '0'), main = el('strong');
  const btn = el('button', { type: 'button', class: 'ev-emblem', 'aria-haspopup': 'dialog' },
    svgEl('svg', { viewBox: '0 0 64 64', width: 52, height: 52, 'aria-hidden': 'true' }, svgEl('circle', { cx: 32, cy: 32, r: 27, class: 'ev-emblem-track' }), ring, svgEl('path', { d: starPath(32, 32, 20), class: 'ev-emblem-star' }), n),
    el('span', { class: 'ev-emblem-text' }, main, el('span', { class: 'ev-emblem-sub' }, 'Gezi defterini aç')));
  btn.addEventListener('click', open);
  return { element: btn, update(s: AppState) {
    const p = s.game.mahalleler.length;
    ring.style.strokeDashoffset = String(RING * (1 - p / TOPLAM)); setText(n, String(p)); setText(main, p ? `${level(s.game).name}, ${p} / ${TOPLAM} mahalle` : `${TOPLAM} mahalle ve köyü gez`);
  } };
}

/** Günün üç görevi; ipucu, gereken katmanı açar. */
export function createMissions(actions: Actions, openNotebook: () => void) {
  const emblem = createEmblem(openNotebook), empty = el('p', { class: 'ev-card-subtitle' }, 'Bugünün görevleri ilk verilerle gelecek.');
  const list = el('ol', { class: 'ev-quests' }), root = el('section', { class: 'ev-missions', 'aria-label': 'Bugünün görevleri' }, el('h2', { class: 'ev-block-title' }, 'Bugünün görevleri'), empty, list, emblem.element);
  let key = ''; const open = new Set<string>();
  function update(s: AppState): void {
    const next = `${s.game.dia.ids}|${s.game.dia.hechas}|${[...open]}|${s.mahalleler.length}`; empty.hidden = !!s.game.dia.ids.length; emblem.update(s);
    if (next === key) return; key = next;
    const focused = list.contains(document.activeElement) ? (document.activeElement as HTMLElement).dataset.id : undefined;
    replaceChildren(list, ...s.game.dia.ids.map((id) => {
      const m = MISSIONS.find((x) => x.id === id)!, done = s.game.dia.hechas.includes(id);
      const hint = el('button', { type: 'button', class: 'ev-hint-btn', 'data-id': id, 'aria-expanded': String(open.has(id)) }, 'İpucu');
      hint.addEventListener('click', () => { if (open.has(id)) open.delete(id); else { open.add(id); if (m.layer) actions.toggle(m.layer, true); } update(s); });
      return el('li', { class: done ? 'ev-quest is-done' : 'ev-quest' }, el('span', { class: 'ev-quest-mark' }, starIcon(18, done), done ? el('span', { class: 'ev-sr' }, 'Tamam: ') : null),
        el('span', { class: 'ev-quest-text' }, m.text, open.has(id) && !done ? el('span', { class: 'ev-quest-hint' }, m.hint(s)) : null), done ? null : hint);
    }));
    if (focused) list.querySelector<HTMLElement>(`[data-id="${focused}"]`)?.focus();
  }
  return { element: root, update };
}

/** Gezi defteri: mahalle haritası, seviye, madalyalar ve tuşlar. */
export function createNotebook(actions: Actions) {
  const map = svgEl('svg', { viewBox: SILUETA.viewBox, class: 'ev-nb-map' }), caption = el('p', { class: 'ev-nb-caption', 'aria-live': 'polite' }), side = el('div', { class: 'ev-nb-side' });
  const close = el('button', { type: 'button', class: 'ev-icon-btn', 'aria-label': 'Defteri kapat' }, uiIcon('close', 18));
  const dialog = el('dialog', { class: 'ev-dialog ev-notebook ev-surface', 'aria-labelledby': 'ev-nb-title' },
    el('div', { class: 'ev-dialog-header' }, el('h2', { id: 'ev-nb-title', class: 'ev-dialog-title' }, 'Gezi defteri'), close),
    el('div', { class: 'ev-nb' }, el('div', { class: 'ev-nb-left' }, map, caption), side));
  close.addEventListener('click', () => dialog.close()); dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
  const paths = new Map<string, SVGPathElement>(); let latest: AppState | null = null;
  const idle = 'Gitmek için bir mahalleye ya da köye dokun.';
  function build(s: AppState): void {
    for (const b of s.mahalleler) {
      const d = b.rings.map((r) => `M${r.map(project).join('L')}Z`).join('');
      const p = svgEl('path', { d, class: 'ev-nb-prov', tabindex: 0, role: 'button' }); paths.set(b.code, p); map.append(p);
      const say = () => { const v = latest?.game.mahalleler.includes(b.code); caption.textContent = `${b.name}${v ? ', gidildi' : ', henüz gidilmedi'}`; };
      p.addEventListener('pointerenter', say); p.addEventListener('focus', say); p.addEventListener('pointerleave', () => { caption.textContent = idle; });
      const go = () => { const c = latest?.yerler.find((x) => x.id === b.code); if (c) { dialog.close(); actions.visit(c); } };
      p.addEventListener('click', go); p.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
    }
  }
  function fill(s: AppState): void {
    latest = s; if (!paths.size && s.mahalleler.length) build(s);
    for (const b of s.mahalleler) { const p = paths.get(b.code)!, v = s.game.mahalleler.includes(b.code); setClass(p, 'is-on', v); setAttr(p, 'aria-label', `${b.name}, ${v ? 'gidildi' : 'henüz gidilmedi'}`); }
    caption.textContent = idle;
    const l = level(s.game), from = LEVELS[l.index]!.at, k = l.next ? (l.stars - from) / (l.next.at - from) : 1;
    const bar = el('span', { class: 'ev-xp-fill' }); bar.style.transform = `scaleX(${k})`;
    const key = (k: string, t: string) => el('li', null, el('kbd', { class: 'ev-kbd' }, k), t);
    replaceChildren(side,
      el('section', null, el('p', { class: 'ev-nb-level' }, starIcon(26), l.name), el('div', { class: 'ev-xp', role: 'img', 'aria-label': `${l.stars} yıldız` }, bar),
        el('p', { class: 'ev-nb-note' }, l.next ? `${fmtInt(l.stars)} yıldız. «${l.next.name}» için ${l.next.at - l.stars} yıldız daha gerek.` : `${fmtInt(l.stars)} yıldız. Son seviyedesin.`),
        el('p', { class: 'ev-nb-note' }, `Her yeni mahalle ve her görev bir yıldız. Şimdiye dek ${fmtInt(s.game.mahalleler.length)} / ${TOPLAM} mahalle ve köye gittin.`)),
      el('section', null, el('h3', { class: 'ev-block-title' }, 'Madalyalar'), el('ul', { class: 'ev-medals' }, ...MEDALS.map((m) => { const on = s.game.medallas.includes(m.id); return el('li', { class: on ? 'ev-medal is-on' : 'ev-medal' }, starIcon(30, on), el('span', null, el('strong', null, m.name), el('span', null, m.text), on ? el('span', { class: 'ev-sr' }, 'Kazanıldı') : null)); }))),
      el('section', { class: 'ev-nb-keys' }, el('h3', { class: 'ev-block-title' }, 'Tuşlar'), el('ul', { class: 'ev-keys' }, key('W A S D', 'gez'), key('Q E', 'dön'), key('R F', 'eğ'), key('+ −', 'yakınlaş, uzaklaş'), key('/', 'ara'))),
      el('p', { class: 'ev-nb-note' }, s.saved ? 'Defter yalnız bu tarayıcıda saklanır.' : 'Bu tarayıcı kaydetmeye izin vermiyor: sayfayı kapatınca ilerleme silinir.'));
  }
  return { element: dialog, open(s: AppState) { fill(s); if (!dialog.open) dialog.showModal(); } };
}

/** Başarı yazıları: teker teker, üstte, tıklamayı engellemeden. */
export function createBanner() {
  const root = el('div', { class: 'ev-banner', role: 'status', 'aria-live': 'polite' }), queue: GameEvent[] = []; let busy = false;
  const text = (e: GameEvent): [string, string] => e.type === 'mahalle' ? [e.name, `Yeni mahalle, ${e.total} / ${TOPLAM}`] : e.type === 'mision' ? ['Görev tamam', e.left ? `${e.text}. Bugün için ${e.left} görev kaldı` : 'Bugünün görevlerini bitirdin'] : e.type === 'medalla' ? [e.name, `Yeni madalya: ${e.text}`] : [e.name, 'Yeni seviyeye geçtin'];
  function next(): void {
    const e = queue.shift(); if (!e) { busy = false; return; } busy = true;
    const [a, b] = text(e);
    replaceChildren(root, el('div', { class: `ev-banner-in is-${e.type}` }, el('span', { class: 'ev-banner-star' }, svgEl('svg', { viewBox: '0 0 48 48', width: 34, height: 34, 'aria-hidden': 'true' }, svgEl('path', { d: starPath(24, 24, 21), pathLength: 1 }))), el('div', null, el('p', { class: 'ev-banner-title' }, a), el('p', { class: 'ev-banner-sub' }, b))));
    window.setTimeout(() => { root.replaceChildren(); window.setTimeout(next, 120); }, queue.length ? 2300 : 3200);
  }
  return { element: root, push(events: GameEvent[]) { queue.push(...events); if (!busy && queue.length) { busy = true; window.setTimeout(next, 700); } } };
}

/** Yükleme ekranı: Tarsus sınırı gerçek ilerlemeyle çizilir. */
export function createLoader() {
  const paths = SILUETA.d.map((d) => svgEl('path', { d, pathLength: 1, class: 'ev-loader-line' })), step = el('p', { class: 'ev-loader-step' }, 'Toroslar yükseliyor');
  const root = el('div', { class: 'ev-loader', role: 'status', 'aria-label': 'Canlı Tarsus yükleniyor' },
    el('div', { class: 'ev-loader-inner' }, svgEl('svg', { viewBox: SILUETA.viewBox, class: 'ev-loader-map', 'aria-hidden': 'true' }, ...SILUETA.d.map((d) => svgEl('path', { d, class: 'ev-loader-ghost' })), ...paths), el('p', { class: 'ev-loader-title' }, 'Canlı Tarsus'), step));
  let last = -1;
  return { element: root, update(s: AppState) {
    const k = s.ready ? 1 : Math.min(1, 0.06 + s.progress * 0.94);
    if (k !== last) { last = k; for (const p of paths) p.style.strokeDashoffset = String(1 - k); setText(step, k < 0.45 ? 'Toroslar yükseliyor' : k < 0.9 ? 'Ova ve dağlar boyanıyor' : 'Canlı veriler geliyor'); }
    if (s.ready !== root.classList.contains('is-done')) { setClass(root, 'is-done', s.ready); setAttr(root, 'aria-hidden', s.ready ? 'true' : null); }
  } };
}
