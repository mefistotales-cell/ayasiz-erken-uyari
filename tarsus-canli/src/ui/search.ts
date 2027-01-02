import type { Yer, Mahalle } from '../../shared/contract';
import { el, replaceChildren, setAttr, setClass } from './dom';
import { fmtInt, foldText } from './format';
import { uiIcon } from './icons';

export interface Place { label: string; icon: Parameters<typeof uiIcon>[0]; go(): void }
interface Option { name: string; meta: string; folded: string; tur: string; icon?: Place['icon']; go(): void }

export interface SearchHandle {
  element: HTMLElement;
  update(yerler: Yer[], mahalleler: Mahalle[]): void;
  focus(): void;
}

const MAX_RESULTS = 8, TUR = { merkez: 'ilçe merkezi', sehir: 'mahalle', koy: 'köy' } as const;

/** Arama. Boşken belli yerleri önerir; yazınca 180 mahalle ve köyü de arar. */
export function createSearch(places: Place[], onChoose: (yer: Yer) => void): SearchHandle {
  const input = el('input', {
    type: 'search', class: 'ev-search-input', placeholder: 'Mahalle, köy ya da yer ara', autocomplete: 'off', spellcheck: 'false', role: 'combobox', 'aria-label': 'Mahalle, köy ya da yer ara',
    'aria-autocomplete': 'list', 'aria-expanded': 'false', 'aria-controls': 'ev-search-listbox', 'aria-haspopup': 'listbox',
  });
  const clearBtn = el('button', { type: 'button', class: 'ev-icon-btn ev-search-clear', 'aria-label': 'Aramayı temizle', hidden: true }, uiIcon('close', 14));
  const listbox = el('ul', { id: 'ev-search-listbox', class: 'ev-search-results ev-surface', role: 'listbox', 'aria-label': 'Sonuçlar', hidden: true });
  const root = el('div', { class: 'ev-search' }, el('div', { class: 'ev-search-box' }, el('span', { class: 'ev-search-icon' }, uiIcon('search', 17)), input, clearBtn), listbox);

  const belliYerler: Option[] = places.map((p) => ({ name: p.label, meta: '', folded: foldText(p.label), tur: '', icon: p.icon, go: p.go }));
  let indexed: Option[] = [], lastCities: Yer[] | null = null, lastCount = -1, results: Option[] = [], activeIdx = -1, open = false;

  function setOpen(next: boolean): void {
    if (open === next) return;
    open = next; listbox.hidden = !open; setAttr(input, 'aria-expanded', String(open));
    if (!open) { activeIdx = -1; setAttr(input, 'aria-activedescendant', null); }
  }

  function setActive(idx: number): void {
    activeIdx = idx;
    listbox.querySelectorAll<HTMLLIElement>('[role="option"]').forEach((li, i) => {
      setAttr(li, 'aria-selected', String(i === idx)); setClass(li, 'is-active', i === idx);
      if (i === idx) { setAttr(input, 'aria-activedescendant', li.id); li.scrollIntoView({ block: 'nearest' }); }
    });
  }

  function choose(o: Option): void { input.value = ''; clearBtn.hidden = true; input.blur(); setOpen(false); o.go(); }

  function find(q: string): Option[] {
    if (!q) return belliYerler;
    const prefix: Option[] = [], contains: Option[] = [];
    for (const o of [...belliYerler, ...indexed]) {
      if (o.folded.startsWith(q)) { prefix.push(o); if (prefix.length >= MAX_RESULTS) break; }
      else if (contains.length < MAX_RESULTS && (o.folded.includes(q) || (q.length > 2 && o.tur.startsWith(q)))) contains.push(o);
    }
    return [...prefix, ...contains].slice(0, MAX_RESULTS);
  }

  function run(): void {
    const q = foldText(input.value);
    clearBtn.hidden = !input.value; activeIdx = -1; setAttr(input, 'aria-activedescendant', null); results = find(q);
    if (!results.length) { replaceChildren(listbox, el('li', { class: 'ev-search-empty', role: 'presentation' }, lastCities?.length ? 'Bu adda mahalle ya da köy yok.' : 'Yer adları yükleniyor…')); return; }
    replaceChildren(listbox, ...results.map((o, i) => {
      const li = el('li', { id: `ev-search-opt-${i}`, class: 'ev-search-option', role: 'option', 'aria-selected': 'false' },
        o.icon ? uiIcon(o.icon, 19) : null, el('span', { class: 'ev-search-opt-name' }, o.name), o.meta ? el('span', { class: 'ev-search-opt-meta' }, o.meta) : null);
      // mousedown: kutu odağı kaybetmesin. Seçim click'te, liste parmakla kaydırılabilsin diye.
      li.addEventListener('mousedown', (e) => e.preventDefault()); li.addEventListener('click', () => choose(o));
      return li;
    }));
    if (q) setActive(0);
  }

  const start = () => { run(); setOpen(true); };
  input.addEventListener('focus', start); input.addEventListener('input', start);
  // Kapanmadan önce seçeneğe dokunmaya izin verir
  input.addEventListener('blur', () => { window.setTimeout(() => { if (document.activeElement !== input) setOpen(false); }, 120); });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault(); if (!open) { start(); return; } if (!results.length) return;
      setActive(e.key === 'ArrowDown' ? (activeIdx + 1) % results.length : activeIdx <= 0 ? results.length - 1 : activeIdx - 1);
    } else if (e.key === 'Enter') { const o = open ? results[activeIdx] : undefined; if (o) { e.preventDefault(); choose(o); } }
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); input.blur(); setOpen(false); }
  });
  clearBtn.addEventListener('click', () => { input.value = ''; input.focus(); start(); });

  return {
    element: root,
    update(yerler, mahalleler) {
      if (yerler === lastCities && mahalleler.length === lastCount) return;
      lastCities = yerler; lastCount = mahalleler.length;
      indexed = yerler.map((c) => { const tur = TUR[c.tur]; return { name: c.name, meta: `${tur}, ${fmtInt(c.bina)} bina`, folded: foldText(c.name), tur: foldText(tur), go: () => onChoose(c) }; });
      if (open) run();
    },
    focus() { input.focus(); input.select(); },
  };
}
