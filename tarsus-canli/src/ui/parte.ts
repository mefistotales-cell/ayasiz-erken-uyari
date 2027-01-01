import { parte, type GrupoId, type Linea } from '../data/parte';
import { el, replaceChildren, setAttr, setClass, setText } from './dom';
import { fmtInt, SEVIYE } from './format';
import { layerIcon, uiIcon } from './icons';
import type { Actions, AppState } from './types';

/** Dokununca yerine götüren olaylar. */
export const lineas = (lines: Linea[], actions: Actions): HTMLElement =>
  el('ul', { class: 'ev-hechos' }, ...lines.map((l) => {
    const b = el('button', { type: 'button', class: 'ev-hecho', 'data-id': String((l.feature.data as { id?: string }).id) },
      l.level ? el('span', { class: `ev-hecho-mark ev-level-tag is-${l.level}` }, el('span', { class: 'ev-level-dot' }), el('span', { class: 'ev-sr' }, `${SEVIYE[l.level]}. `)) : el('span', { class: 'ev-hecho-mark' }, layerIcon(l.feature.kind as GrupoId, 17)),
      el('span', { class: 'ev-hecho-title' }, l.title), el('span', { class: 'ev-hecho-when' }, l.when), el('span', { class: 'ev-hecho-sub' }, l.sub));
    b.addEventListener('click', () => actions.open(l.feature, l.km));
    return el('li', null, b);
  }));

/** «Tarsus'ta şu an»: teker teker açılan dört satır. Ayrıntı yalnız açınca görünür. */
export function createParte(actions: Actions) {
  const root = el('section', { class: 'ev-parte', 'aria-label': 'Tarsus\'ta şu an' }, el('h2', { class: 'ev-block-title' }, 'Tarsus\'ta şu an'));
  let open: GrupoId | null = null, latest: AppState | null = null, key = '', lit: GrupoId | null = null;
  const rows = (['ayaz', 'olcum', 'yangin', 'deprem'] as GrupoId[]).map((id) => {
    const head = el('strong'), sub = el('span', { class: 'ev-parte-sub' }), list = el('div', { class: 'ev-parte-list', id: `ev-parte-${id}`, hidden: true });
    const btn = el('button', { type: 'button', class: 'ev-parte-btn', 'aria-expanded': 'false', 'aria-controls': list.id }, el('span', { class: 'ev-parte-icon' }, layerIcon(id, 22)), el('span', { class: 'ev-parte-text' }, head, sub), el('span', { class: 'ev-chevron' }, uiIcon('chevron', 15)));
    const box = el('div', { class: 'ev-parte-row' }, btn, list);
    btn.addEventListener('click', () => {
      pick(open === id ? null : id); list.scrollTop = 0;
    });
    root.append(box);
    return { id, head, sub, list, btn, box };
  });
  root.append(el('p', { class: 'ev-parte-note' }, 'Bilgi amaçlıdır, resmî uyarı değildir. Acil durumda 112\'yi ara.'));

  function pick(id: GrupoId | null): void {
    open = id;
    // Listeye bakılırken katmanı açar; zaten açıksa dokunmaz
    if (lit) { actions.toggle(lit, false); lit = null; }
    if (id && !latest?.visible[id]) { actions.toggle(id, true); lit = id; }
    key = ''; if (latest) update(latest);
  }
  function update(s: AppState): void {
    latest = s;
    // Her dakika yenilenir: «bugün», «bu gece» ve «5 dk önce» kendiliğinden değişir
    const next = [open, s.yerler.length, Math.floor(Date.now() / 60_000), ...rows.flatMap(({ id }) => [s.layers[id]?.fetchedAt, s.layers[id]?.status, s.layers[id]?.items.length])].join();
    if (next === key) return; key = next;
    parte(s).forEach((g, i) => {
      if (g.id === 'ayaz') setAttr(root, 'data-level', g.level ?? null);
      const r = rows[i]!, on = open === g.id && g.lines.length > 0;
      setText(r.head, g.head); setText(r.sub, g.sub); setAttr(r.box, 'data-level', g.level ?? null); setAttr(r.box, 'data-status', g.status);
      r.btn.disabled = !g.lines.length; setAttr(r.btn, 'aria-expanded', String(on)); setClass(r.box, 'is-open', on); r.list.hidden = !on; r.sub.hidden = !on && g.status === 'ok' && g.lines.length > 0;
      if (!on) { r.list.replaceChildren(); return; }
      const top = r.list.scrollTop, focused = r.list.contains(document.activeElement) ? (document.activeElement as HTMLElement).dataset.id : undefined;
      replaceChildren(r.list, lineas(g.lines, actions), g.more ? el('p', { class: 'ev-parte-more' }, `Haritada ${fmtInt(g.more)} tane daha var.`) : null);
      r.list.scrollTop = top; if (focused) [...r.list.querySelectorAll<HTMLElement>('[data-id]')].find((b) => b.dataset.id === focused)?.focus({ preventScroll: true });
    });
  }
  return { element: root, update, close() { if (open) pick(null); } };
}
