import '@fontsource/marcellus/latin-400.css';
import '@fontsource/marcellus/latin-ext-400.css';
import '@fontsource/alegreya-sans/latin-400.css';
import '@fontsource/alegreya-sans/latin-500.css';
import '@fontsource/alegreya-sans/latin-700.css';
import './ui.css';
import { createFeatureCard } from './cards';
import { createCompass, createLight } from './dial';
import { el, setAttr, setClass, setText } from './dom';
import { createAyazPanel } from './ayaz';
import { createFuentesDialog } from './fuentes';
import { createBanner, createLoader, createMissions, createNotebook } from './game';
import { layerIcon, starIcon, uiIcon } from './icons';
import { createBiomeLegend, createLayersPanel } from './layers';
import { createParte } from './parte';
import { createSearch } from './search';
import type { Actions, AppState, MountUI, View } from './types';

const PLACES: { id: View; label: string; icon: Parameters<typeof uiIcon>[0] }[] = [
  { id: 'ilce', label: 'Bütün Tarsus', icon: 'ilce' }, { id: 'merkez', label: 'Şehir merkezi', icon: 'casa' }, { id: 'ova', label: 'Tarsus Ovası', icon: 'ova' }, { id: 'kiyi', label: 'Kıyı ve Berdan ağzı', icon: 'su' },
  { id: 'berdan', label: 'Berdan Barajı', icon: 'su' }, { id: 'pamukluk', label: 'Pamukluk Barajı', icon: 'su' }, { id: 'gulek', label: 'Gülek Boğazı', icon: 'monte' }, { id: 'bolkar', label: 'Bolkar Dağları', icon: 'monte' },
];
type Tab = 'simdi' | 'katman' | 'ayaz' | 'gorev';

/** Harita önde: bir arama kutusu, dört sekme ve her seferinde tek açık pano. Kart, panonun yerine geçer. */
export const mount: MountUI = (root: HTMLElement, actions: Actions) => {
  root.classList.add('ev-ui');
  let latest: AppState | null = null, tab: Tab | null = null, last: Tab = 'simdi';
  const mq = matchMedia('(max-width: 899px)');

  const search = createSearch(PLACES.map((p) => ({ ...p, go: () => { actions.select(null); actions.view(p.id); } })), (c) => actions.visit(c));
  const fuentes = createFuentesDialog(), openFuentes = () => { if (latest) fuentes.open(latest); };
  const notebook = createNotebook(actions), card = createFeatureCard(() => actions.select(null), openFuentes, actions);

  // --- Dört bölüm, biri görünür
  const news = createParte(actions), layers = createLayersPanel((id, on) => actions.toggle(id, on)), light = createLight((l) => actions.setLight(l)), ayaz = createAyazPanel(actions);
  const missions = createMissions(actions, () => { if (latest) notebook.open(latest); });
  const sections: Record<Tab, HTMLElement> = { simdi: news.element, katman: el('div', null, layers.element, light.element, layers.detail), ayaz: ayaz.element, gorev: missions.element };
  const drawer = el('div', { class: 'ev-drawer ev-surface', id: 'ev-drawer' }, ...Object.values(sections));
  const tabs = ([['simdi', 'Şimdi', uiIcon('nabiz', 20)], ['katman', 'Katmanlar', uiIcon('layers', 20)], ['ayaz', 'Ayaz', layerIcon('ayaz', 20)], ['gorev', 'Görevler', starIcon(20)]] as [Tab, string, SVGElement][]).map(([id, label, icon]) => {
    const b = el('button', { type: 'button', class: 'ev-tab', 'aria-controls': 'ev-drawer' }, icon, label);
    // Kart açıkken sekme onu kapatır ve kendi panosunu gösterir
    b.addEventListener('click', () => { const covered = !!latest?.selected; if (covered) actions.select(null); show(tab === id && !covered ? null : id); });
    return { id, b };
  });
  const bar = el('nav', { class: 'ev-tabs', 'aria-label': 'Panolar' }, ...tabs.map((t) => t.b));

  function show(id: Tab | null): void {
    tab = id; if (id) last = id; if (id !== 'simdi') news.close();
    drawer.hidden = !id; drawer.scrollTop = 0; setClass(root, 'is-drawer-open', !!id); setAttr(grab, 'aria-expanded', String(!!id));
    for (const [k, s] of Object.entries(sections)) s.hidden = k !== id;
    for (const t of tabs) { setClass(t.b, 'is-active', t.id === id); setAttr(t.b, 'aria-expanded', String(t.id === id)); }
  }

  const head = el('header', { class: 'ev-head ev-surface' }, el('h1', { class: 'ev-title' }, 'Canlı Tarsus'), search.element);
  const tl = el('div', { class: 'ev-tl' }, head, card.element);

  // --- Sağ altta: pusula ve yakınlaştırma
  const compass = createCompass(() => actions.north());
  const tool = (icon: Parameters<typeof uiIcon>[0], label: string, run: () => void) => { const b = el('button', { type: 'button', class: 'ev-tool-btn', 'aria-label': label, title: label }, uiIcon(icon, 18)); b.addEventListener('click', run); return b; };
  const tools = el('div', { class: 'ev-tools ev-surface', role: 'group', 'aria-label': 'Harita görünümü' }, compass.element, el('div', { class: 'ev-zoom' }, tool('plus', 'Yakınlaştır', () => actions.zoom(1.5)), tool('minus', 'Uzaklaştır', () => actions.zoom(1 / 1.5))), tool('ilce', 'Bütün Tarsus\'u göster', () => { actions.select(null); actions.view('ilce'); }));
  const attr = el('button', { type: 'button', class: 'ev-attr' }, el('span', null, '© OpenStreetMap, EOxCloudless, EUMETSAT '), el('u', null, 've öteki kaynaklar')), busy = el('p', { class: 'ev-sr', role: 'status' }); attr.addEventListener('click', openFuentes);
  const legend = createBiomeLegend(), br = el('div', { class: 'ev-br' }, legend.element, el('div', { class: 'ev-br-col' }, tools, attr), busy);

  // --- Telefon: aynı sekmeler ve aynı pano, alttaki yaprakta
  const grab = el('button', { type: 'button', class: 'ev-sheet-grab', 'aria-label': 'Panoyu aç ya da kapat' }); grab.addEventListener('click', () => show(tab ? null : last));
  const sheetTop = el('div', { class: 'ev-sheet-top' }, grab), sheet = el('div', { class: 'ev-sheet ev-surface' }, sheetTop);
  let from: number | null = null;
  sheetTop.addEventListener('pointerdown', (e) => { from = e.clientY; });
  sheetTop.addEventListener('pointerup', (e) => { if (from !== null && Math.abs(e.clientY - from) > 28) show(e.clientY < from ? tab ?? last : null); from = null; });
  function place(): void {
    setClass(root, 'is-mobile', mq.matches);
    if (mq.matches) { sheetTop.append(bar); sheet.append(drawer); } else { head.append(bar); head.after(drawer); }
    show(mq.matches ? null : 'simdi');
  }
  mq.addEventListener('change', place);

  const banner = createBanner(), loader = createLoader();
  root.append(tl, br, sheet, banner.element, fuentes.element, notebook.element, loader.element); place();

  document.addEventListener('keydown', (e) => {
    const t = e.target as HTMLElement | null;
    if (e.key === '/' && !e.metaKey && !e.ctrlKey && !e.altKey && !t?.closest('input, textarea, dialog')) { e.preventDefault(); search.focus(); }
    if (e.key === 'Escape' && tab && !latest?.selected && !document.querySelector('dialog[open]')) { if (drawer.contains(document.activeElement)) tabs.find((x) => x.id === tab)!.b.focus(); show(null); }
  });
  setInterval(() => { if (latest) { news.update(latest); layers.update(latest, Date.now()); light.update(latest.light); } }, 30_000);

  return {
    render(s) {
      latest = s;
      news.update(s); setAttr(tabs[2]!.b, 'data-level', news.element.getAttribute('data-level')); missions.update(s); search.update(s.yerler, s.mahalleler); layers.update(s, Date.now()); light.update(s.light); legend.update(s.visible.ortu); ayaz.update(s);
      card.update(s); setClass(root, 'has-selection', !!s.selected); setClass(tools, 'is-busy', s.busy && s.ready); setText(busy, s.busy && s.ready ? 'Arazi çiziliyor' : ''); loader.update(s);
    },
    frame: (az) => compass.turn(az),
    celebrate: (events) => banner.push(events),
  };
};
