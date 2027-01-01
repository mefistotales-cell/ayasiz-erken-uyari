import { BIOMES, type Feature, type Layer } from '../../shared/contract';
import { konum } from '../data/parte';
import { el, replaceChildren, safeHref, type Child } from './dom';
import { derece, fmt1, fmt2, fmtAge, fmtDateTime, fmtInt, fmtTime, geceYazi, gidisYonu, guvenYazi, havaYazi, ilkBuyuk, isiGucu, ruzgarYonu, SEVIYE, yuzde } from './format';
import { cityCard, visited } from './city';
import { headingArrow, layerIcon, uiIcon, weatherIcon } from './icons';
import type { Actions, AppState } from './types';

const row = (label: string, value: string | Node, extra?: string): HTMLElement =>
  el('div', { class: 'ev-card-stat' }, el('span', { class: 'ev-card-stat-label' }, label), el('span', { class: 'ev-card-stat-value' }, value, extra ? el('span', { class: 'ev-card-stat-extra' }, ` ${extra}`) : null));
const grid = (...c: Child[]) => el('div', { class: 'ev-card-grid' }, ...c);
const num = (v: string, unit: string) => el('div', { class: 'ev-card-big-num' }, v, el('span', { class: 'ev-card-unit' }, ` ${unit}`));
const koordinat = (d: { lon: number; lat: number }) => row('Koordinat', `${fmt2(d.lat)}° K, ${fmt2(d.lon)}° D`);

const layerOf = (f: Feature, s: AppState): Layer<unknown> | undefined => (f.kind === 'yer' || f.kind === 'nokta' ? undefined : (s.layers[f.kind] as Layer<unknown> | undefined));

function buildFooter(f: Feature, s: AppState, onOpenFuentes: () => void): HTMLElement {
  const layer = layerOf(f, s), foot = el('footer', { class: 'ev-card-footer' });
  if (f.kind === 'yer' || f.kind === 'nokta') {
    const b = el('button', { type: 'button', class: 'ev-link-btn' }, 'Kaynakları gör'); b.addEventListener('click', onOpenFuentes); foot.append(b);
    if (f.kind === 'yer') foot.append(el('span', null, 'Tahmin: MET Norway'));
    return foot;
  }
  if (layer?.source.name) {
    const href = safeHref(layer.source.url);
    foot.append(el('span', { class: 'ev-card-source' }, 'Kaynak: ', href ? el('a', { class: 'ev-card-source-link', href, target: '_blank', rel: 'noopener noreferrer' }, layer.source.name, uiIcon('external', 11)) : el('span', null, layer.source.name)));
  }
  const at = f.kind === 'ayaz' ? layer?.updatedAt : f.data.at, age = fmtAge(at);
  if (at) foot.append(el('span', { class: 'ev-card-time' }, age && !age.includes(':') ? `${fmtDateTime(at)}, ${age}` : fmtDateTime(at)));
  if (layer?.status === 'stale') foot.append(el('span', { class: 'ev-card-stale' }, 'Veri güncellenemedi: kaynak yanıt vermiyor.'));
  return foot;
}

export interface FeatureCardHandle { element: HTMLElement; update(state: AppState): void }

export function createFeatureCard(onClose: () => void, onOpenFuentes: () => void, actions: Actions): FeatureCardHandle {
  const root = el('article', { class: 'ev-card ev-surface', role: 'region', 'aria-live': 'polite', 'aria-label': 'Seçilen yerin ayrıntısı', hidden: true });
  const eyebrow = el('span', { class: 'ev-card-eyebrow' }), badge = el('span', { class: 'ev-card-badge' });
  const close = el('button', { type: 'button', class: 'ev-icon-btn ev-card-close', 'aria-label': 'Kartı kapat' }, uiIcon('close', 16)); close.addEventListener('click', onClose);
  const body = el('div', { class: 'ev-card-body' }), footerWrap = el('div', { class: 'ev-card-footer-wrap' });
  root.append(el('div', { class: 'ev-sheet-handle ev-card-handle', 'aria-hidden': 'true' }), el('div', { class: 'ev-card-header' }, badge, eyebrow, close), body, footerWrap);
  let lastKey = '', lastYer = '', lastWho = '';
  const title = (t: string, sub?: Child) => el('div', { class: 'ev-card-hero' }, el('h2', { class: 'ev-card-title ev-hero-display' }, t), sub ? el('p', { class: 'ev-card-subtitle' }, sub) : null);

  function renderContent(f: Feature, s: AppState): void {
    root.removeAttribute('data-level'); root.setAttribute('data-kind', f.kind);
    badge.replaceChildren(f.kind === 'yer' ? visited(s.game.mahalleler.includes(f.data.mah)) : f.kind === 'nokta' ? uiIcon('pin', 18) : layerIcon(f.kind, 18));
    switch (f.kind) {
      case 'ucak': {
        const d = f.data;
        eyebrow.textContent = d.onGround ? 'Yerdeki uçak' : 'Havadaki uçak';
        replaceChildren(body, title(d.callsign.trim() || 'Çağrı adı yok', d.type ? `Model ${d.type}` : null),
          grid(row('Yükseklik', `${fmtInt(Math.round(d.altM))} m`), row('Hız', `${fmtInt(Math.round(d.speedMs * 3.6))} km/sa`), row('Yön', el('span', { class: 'ev-inline-icon' }, headingArrow(d.headingDeg, 16), gidisYonu(d.headingDeg))), row('Durum', d.onGround ? 'Yerde' : 'Uçuyor')),
          d.onGround ? null : el('p', { class: 'ev-card-callout is-muted' }, 'Harita, son okumadaki yön ve hızla uçağın yerini tahmin ederek ilerletir. 1.500 metrenin üstü ekrana sığsın diye alçak çizilir; gerçek yükseklik yukarıdadır.'));
        break;
      }
      case 'ayaz': {
        const d = f.data, g = d.level !== 'dusuk' ? d.geceler[0]! : d.sonraki ?? d.geceler[0]!;
        root.setAttribute('data-level', g.level); eyebrow.textContent = 'Don tahmini';
        replaceChildren(body,
          el('div', { class: 'ev-card-hero' }, el('span', { class: `ev-level-tag is-${g.level}` }, el('span', { class: 'ev-level-dot' }), `${SEVIYE[g.level]}, ${geceYazi(g.gece)}`), el('h2', { class: 'ev-card-title ev-hero-display' }, d.name)),
          num(fmt1(g.enDusukC), '°C en düşük'),
          grid(g.saat ? row('Beklenen saat', g.saat) : null, g.donOlasilik === null ? null : row('0 °C altı olasılığı', yuzde(g.donOlasilik)), g.ayazOlasilik === null ? null : row('2 °C altı olasılığı', yuzde(g.ayazOlasilik)), g.p10 === null || g.p90 === null ? null : row('Olası aralık', `${fmt1(g.p10)} ile ${fmt1(g.p90)} °C`)),
          el('div', { class: 'ev-card-more' }, el('h3', { class: 'ev-card-more-title' }, 'Gece gece'), el('table', { class: 'ev-tablo' }, el('tbody', null, ...d.geceler.map((x) => el('tr', null, el('td', null, el('span', { class: `ev-level-dot ev-nokta-${x.level}` }), ilkBuyuk(geceYazi(x.gece))), el('td', null, derece(x.enDusukC)), el('td', null, x.donOlasilik === null ? '' : yuzde(x.donOlasilik))))))),
          el('p', { class: 'ev-card-callout is-muted' }, 'Model tahmini, ölçüm ya da resmî uyarı değil. 2 metredeki hava içindir; bitki seviyesi daha soğuk olabilir.'));
        break;
      }
      case 'yangin': {
        const d = f.data;
        eyebrow.textContent = 'Uydunun gördüğü sıcak nokta';
        replaceChildren(body, el('div', { class: 'ev-card-hero' }, num(fmt1(d.frpMW), 'MW'), el('p', { class: 'ev-card-subtitle' }, `${isiGucu(d.frpMW)}, ${konum(s.yerler, d)}`)),
          el('p', { class: 'ev-card-callout' }, 'Sıcak nokta her zaman yangın değildir: anız, baca ya da sanayi ısısı da olabilir. Yangın görürsen 112\'yi ara.'),
          grid(row('Uydunun güveni', guvenYazi(d.confidence)), row('Görüldüğü an', fmtDateTime(d.at) ?? d.at), koordinat(d)));
        break;
      }
      case 'deprem': {
        const d = f.data;
        eyebrow.textContent = 'Deprem';
        replaceChildren(body, el('div', { class: 'ev-card-hero' }, num(fmt1(d.mag), 'büyüklüğünde'), el('h2', { class: 'ev-card-title' }, ilkBuyuk(konum(s.yerler, d)))),
          grid(row('Derinlik', d.depthKm === null ? 'Bilinmiyor' : `${fmtInt(Math.round(d.depthKm))} km`), row('Saat', fmtDateTime(d.at) ?? d.at), koordinat(d)));
        break;
      }
      case 'olcum': {
        const d = f.data;
        eyebrow.textContent = d.tur === 'tarla' ? 'Tarla istasyonu, gerçek ölçüm' : 'Havalimanı, gerçek ölçüm';
        replaceChildren(body, title(d.name), num(fmt1(d.tempC), '°C'),
          grid(d.nemPct === null ? null : row('Nem', yuzde(d.nemPct)), d.ruzgarKmh === null ? null : row('Rüzgâr', `${fmt1(d.ruzgarKmh)} km/sa`), d.yagisBugunMm === null ? null : row('Bugünkü yağış', `${fmt1(d.yagisBugunMm)} mm`), d.yagis7gMm === null ? null : row('7 günlük yağış', `${fmt1(d.yagis7gMm)} mm`),
            d.toprakKpa === null ? null : row('Toprak nem gerilimi', `${fmtInt(Math.round(d.toprakKpa))} kPa`), d.rakimM === null ? null : row('Rakım', `${fmtInt(Math.round(d.rakimM))} m`)),
          el('p', { class: 'ev-card-callout is-muted' }, 'İstasyonun ham değeridir, kalite denetiminden geçmemiştir.'));
        break;
      }
      case 'hava': {
        const d = f.data, w = havaYazi(d.code);
        eyebrow.textContent = 'Bu saatin hava tahmini';
        replaceChildren(body, title(d.name), el('div', { class: 'ev-weather-hero' }, el('div', { class: 'ev-weather-icon-wrap' }, weatherIcon(w.category, 38)), el('div', null, num(fmt1(d.tempC), '°C'), el('p', { class: 'ev-card-subtitle' }, w.label))),
          grid(row('Rüzgâr', `${fmtInt(Math.round(d.windKmh))} km/sa`, ruzgarYonu(d.windDeg)), row('Yağış', `${fmt1(d.precipMm)} mm`), row('Bulutluluk', yuzde(d.cloudPct)), row('Saat', fmtTime(d.at) ?? d.at)),
          el('p', { class: 'ev-card-callout is-muted' }, 'Model tahminidir, istasyon ölçümü değildir.'));
        break;
      }
      case 'yer': {
        const fresh = lastYer !== f.data.id, c = cityCard(f.data, s, actions, fresh);
        eyebrow.textContent = c.kicker; root.classList.toggle('is-fresh', fresh); replaceChildren(body, title(c.title), ...c.nodes);
        break;
      }
      case 'nokta': {
        const d = f.data, b = BIOMES[d.biome] ?? null, home = s.yerler.find((y) => y.id === d.mahalle?.code) ?? d.nearest;
        const go = home && el('button', { type: 'button', class: 'ev-btn' }, `${home.name} kartını aç`); go?.addEventListener('click', () => actions.visit(home!));
        eyebrow.textContent = 'Haritada bir nokta';
        replaceChildren(body, el('div', { class: 'ev-card-hero' }, num(fmtInt(Math.round(d.elevationM)), 'm'), el('p', { class: 'ev-card-subtitle' }, 'deniz seviyesinden, yaklaşık')),
          b ? el('div', { class: 'ev-biome-chip' }, el('span', { class: 'ev-biome-swatch', style: `background-color: ${b.color}` }), el('span', { class: 'ev-biome-chip-name' }, b.name)) : null,
          grid(d.mahalle ? row(d.mahalle.sinir === 'osm' ? 'Mahalle' : 'Köy', d.mahalle.name, d.mahalle.sinir === 'osm' ? '' : '(yaklaşık sınır)') : null, koordinat(d)), go);
        break;
      }
    }
    lastYer = f.kind === 'yer' ? f.data.id : '';
    replaceChildren(footerWrap, buildFooter(f, s, onOpenFuentes));
  }

  function update(s: AppState): void {
    const f = s.selected;
    if (!f) { if (lastKey !== '') { lastKey = lastYer = lastWho = ''; root.hidden = true; } return; }
    const layer = layerOf(f, s), t = f.kind === 'yer' ? s.tahmin[f.data.id] : undefined;
    const id = f.kind === 'yer'
      ? [f.data.id, t === null ? 'yok' : t?.fetchedAt, ...(['ayaz', 'olcum', 'yangin', 'deprem'] as const).flatMap((l) => { const x = s.layers[l]; return [x?.fetchedAt, x?.status, x?.items.length]; }), s.game.mahalleler.length, Math.floor(Date.now() / 300_000)].join()
      : f.kind === 'nokta' ? [f.data.lat.toFixed(4), f.data.lon.toFixed(4), f.data.biome, Math.round(f.data.elevationM), f.data.nearest?.id].join() : Object.values(f.data).filter((v) => typeof v !== 'object').join();
    const key = [f.kind, id, layer?.updatedAt, layer?.status, s.mahalleler.length, s.yerler.length].join('|');
    if (key === lastKey) return; lastKey = key; root.hidden = false; renderContent(f, s);
    // Başka bir şey seçildiyse baştan okunur; aynı şey yeni veriyle geldiyse olduğu yerde kalır.
    const who = `${f.kind}|${f.kind === 'nokta' ? id : f.data.id}`; if (who !== lastWho) { lastWho = who; body.scrollTop = 0; }
  }
  return { element: root, update };
}
