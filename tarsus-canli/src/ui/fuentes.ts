import type { LayerId } from '../../shared/contract';
import { el, replaceChildren, safeHref } from './dom';
import { fmtDateTime } from './format';
import { uiIcon } from './icons';
import type { AppState } from './types';

const LAYER_LABELS: Record<LayerId, string> = {
  ayaz: 'Don tahmini',
  olcum: 'İstasyon ölçümleri',
  hava: 'Hava tahmini',
  yangin: 'Sıcak noktalar',
  deprem: 'Depremler',
  ucak: 'Uçaklar',
  hal: 'Hal fiyatları',
};

export interface FuentesDialogHandle {
  element: HTMLDialogElement;
  open(state: AppState): void;
  close(): void;
}

export function createFuentesDialog(): FuentesDialogHandle {
  const dialog = el('dialog', { class: 'ev-dialog ev-surface', 'aria-labelledby': 'ev-fuentes-title' });

  const header = el(
    'div',
    { class: 'ev-dialog-header' },
    el('h2', { id: 'ev-fuentes-title', class: 'ev-dialog-title' }, 'Kaynaklar ve lisanslar'),
  );
  const closeBtn = el(
    'button',
    { type: 'button', class: 'ev-icon-btn', 'aria-label': 'Kaynakları kapat' },
    uiIcon('close', 16),
  );
  closeBtn.addEventListener('click', () => dialog.close());
  header.append(closeBtn);

  const intro = el(
    'p',
    { class: 'ev-dialog-intro' },
    'Her katman kaynağın verdiği gerçek veri saatini gösterir. Bir kaynak yanıt vermezse son geçerli veri «eski» işaretiyle kalır.',
  );

  const content = el('div', { class: 'ev-dialog-content' });
  dialog.append(header, intro, content);

  dialog.addEventListener('click', (ev) => {
    if (ev.target === dialog) dialog.close();
  });

  function populate(state: AppState): void {
    const liveItems: HTMLElement[] = [];
    const layerIds = Object.keys(LAYER_LABELS) as LayerId[];
    for (const id of layerIds) {
      const layer = state.layers[id];
      if (!layer) continue;
      const href = safeHref(layer.source.url);
      const srcLink = href
        ? el('a', { href, target: '_blank', rel: 'noopener noreferrer', class: 'ev-source-link' }, layer.source.name, uiIcon('external', 11))
        : el('span', { class: 'ev-source-name' }, layer.source.name);
      const statusLabel =
        layer.status === 'ok' ? 'Canlı' : layer.status === 'stale' ? 'Eski veri' : 'Veri yok';
      const updated = fmtDateTime(layer.updatedAt) ?? 'kaynak saat vermiyor';

      liveItems.push(
        el(
          'li',
          { class: 'ev-source-row' },
          el(
            'div',
            { class: 'ev-source-top' },
            el('strong', { class: 'ev-source-what' }, LAYER_LABELS[id]),
            el('span', { class: `ev-source-status is-${layer.status}` }, statusLabel),
          ),
          el('div', { class: 'ev-source-meta' }, srcLink, el('span', null, ` · ${layer.source.license}`)),
          el('div', { class: 'ev-source-time' }, `Veri saati: ${updated}`),
          layer.note ? el('p', { class: 'ev-source-note' }, layer.note) : null,
        ),
      );
    }

    const staticItems = state.fuentes.map((f) => {
      const href = safeHref(f.url);
      const srcLink = href
        ? el('a', { href, target: '_blank', rel: 'noopener noreferrer', class: 'ev-source-link' }, f.name, uiIcon('external', 11))
        : el('span', { class: 'ev-source-name' }, f.name);
      return el(
        'li',
        { class: 'ev-source-row' },
        el('strong', { class: 'ev-source-what' }, f.what),
        el('div', { class: 'ev-source-meta' }, srcLink, el('span', null, ` · ${f.license} · ${f.period}`)),
      );
    });

    replaceChildren(
      content,
      liveItems.length > 0
        ? el('section', { class: 'ev-source-section' }, el('h3', { class: 'ev-source-heading' }, 'Canlı katmanlar'), el('ul', { class: 'ev-source-list' }, ...liveItems))
        : null,
      staticItems.length > 0
        ? el('section', { class: 'ev-source-section' }, el('h3', { class: 'ev-source-heading' }, 'Harita ve sabit veriler'), el('ul', { class: 'ev-source-list' }, ...staticItems))
        : null,
      liveItems.length === 0 && staticItems.length === 0
        ? el('p', { class: 'ev-dialog-empty' }, 'Kaynaklar henüz yüklenmedi.')
        : null,
    );
  }

  return {
    element: dialog,
    open(state: AppState) {
      populate(state);
      if (!dialog.open) dialog.showModal();
    },
    close() {
      if (dialog.open) dialog.close();
    },
  };
}
