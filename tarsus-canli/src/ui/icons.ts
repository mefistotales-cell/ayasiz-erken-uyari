import { svgEl } from './dom';
import type { WeatherCategory } from './format';
import type { ToggleId } from './types';

function makeSvg(size: number, cls?: string): SVGSVGElement {
  return svgEl('svg', {
    width: size,
    height: size,
    viewBox: '0 0 18 18',
    fill: 'none',
    stroke: 'currentColor',
    'stroke-width': 1.4,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    'aria-hidden': 'true',
    class: cls ? `ev-icon ${cls}` : 'ev-icon',
  });
}

/** Her katman için aynı çizgi kalınlığında simgeler. */
export function layerIcon(id: ToggleId, size = 16): SVGSVGElement {
  const s = makeSvg(size);
  switch (id) {
    case 'bulut':
      s.append(
        svgEl('path', { d: 'M4.5 13h8.8a2.7 2.7 0 0 0 .3-5.38A4 4 0 0 0 6 6.4a3.1 3.1 0 0 0-1.5 6.6Z' }),
      );
      break;
    case 'yagmur':
      s.append(
        svgEl('path', { d: 'M4.5 10.5h8.7a2.4 2.4 0 0 0 .25-4.78A3.6 3.6 0 0 0 6.4 4.7a2.8 2.8 0 0 0-1.9 5.8Z' }),
        svgEl('path', { d: 'M6 13.2l-.7 1.8M9.3 13.2l-.7 1.8M12.5 13.2l-.7 1.8' }),
      );
      break;
    case 'simsek':
      s.append(
        svgEl('path', { d: 'M10.4 2.2 4.8 9.6h4.1l-1.3 6.2 5.6-7.4H9.1l1.3-6.2Z' }),
      );
      break;
    case 'ayaz':
      s.append(
        svgEl('path', { d: 'M9 2v14M2.9 5.5l12.2 7M15.1 5.5l-12.2 7' }),
        svgEl('path', { d: 'M7 3.2 9 5l2-1.8M7 14.8 9 13l2 1.8M3 8l2.5-1L5 4.4M15 8l-2.5-1 .5-2.6M3 10l2.5 1-.5 2.6M15 10l-2.5 1 .5 2.6' }),
      );
      break;
    case 'hava':
      s.append(
        svgEl('circle', { cx: 9, cy: 9, r: 3 }),
        svgEl('path', { d: 'M9 2.4v1.7M9 13.9v1.7M2.4 9h1.7M13.9 9h1.7M4.3 4.3l1.2 1.2M12.5 12.5l1.2 1.2M13.7 4.3l-1.2 1.2M5.5 12.5l-1.2 1.2' }),
      );
      break;
    case 'yangin':
      s.append(
        svgEl('path', { d: 'M9.3 2.5c.3 2.4 3.4 3.7 3.4 7.1a3.7 3.7 0 0 1-7.4 0c0-1.6.7-3 1.8-4 .1 1 .6 1.7 1.4 1.9-.3-1.7-.1-3.5.8-5Z' }),
      );
      break;
    case 'deprem':
      s.append(
        svgEl('path', { d: 'M1.8 9.2h3l1.7-4.5 2.4 8.6 2-5.7 1.3 1.6h4' }),
      );
      break;
    case 'olcum':
      s.append(
        svgEl('path', { d: 'M7.2 10.2V4.3a1.8 1.8 0 0 1 3.6 0v5.9a3.3 3.3 0 1 1-3.6 0Z' }),
        svgEl('path', { d: 'M9 7.2v5.2M13.2 4.4h2M13.2 7.2h2' }),
      );
      break;
    case 'ortu':
      s.append(
        svgEl('path', { d: 'M3.6 14.5C3.6 7.5 8.5 3.6 14.5 3.5c-.2 6.2-4 10.9-10.9 11Z' }),
        svgEl('path', { d: 'M3.6 14.5 10.6 7.6' }),
      );
      break;
    case 'ucak':
      s.append(
        svgEl('path', { d: 'M9 2.3 10.2 7l5.3 2.7v1.3l-5.3-1-.4 3.4 1.8 1.4v.9L9 14.8l-2.6.9v-.9l1.8-1.4-.4-3.4-5.3 1V9.7L7.8 7 9 2.3Z' }),
      );
      break;
    case 'yerler':
      s.append(
        svgEl('circle', { cx: 9, cy: 9, r: 2.4 }),
        svgEl('circle', { cx: 9, cy: 9, r: 5.7, 'stroke-dasharray': '2 2.4' }),
      );
      break;
    case 'mahalleler':
      s.append(
        svgEl('path', { d: 'M3.2 5.4 7.6 3.2l6.2 1.8 1.4 5.8-4.5 4.1-6.2-1.4-1.3-8.1Z' }),
      );
      break;
  }
  return s;
}

export function uiIcon(
  name:
    | 'search' | 'close' | 'chevron' | 'plus' | 'minus' | 'layers' | 'external' | 'pin' | 'casa' | 'monte' | 'cuaderno' | 'check' | 'regla'
    | 'arrow-right' | 'nabiz' | 'ilce' | 'ova' | 'su' | 'termo' | 'yol',
  size = 16,
): SVGSVGElement {
  const s = makeSvg(size);
  switch (name) {
    case 'search':
      s.append(
        svgEl('circle', { cx: 8, cy: 8, r: 4.8 }),
        svgEl('path', { d: 'M11.6 11.6 15 15' }),
      );
      break;
    case 'close':
      s.append(svgEl('path', { d: 'M4.5 4.5 13.5 13.5M13.5 4.5 4.5 13.5' }));
      break;
    case 'chevron':
      s.append(svgEl('path', { d: 'M4.8 7 9 11.2 13.2 7' }));
      break;
    case 'plus':
      s.append(svgEl('path', { d: 'M9 3.8v10.4M3.8 9h10.4' }));
      break;
    case 'minus':
      s.append(svgEl('path', { d: 'M3.8 9h10.4' }));
      break;
    case 'layers':
      s.append(
        svgEl('path', { d: 'M9 3.2 15.2 6.6 9 10 2.8 6.6 9 3.2Z' }),
        svgEl('path', { d: 'M2.8 9.8 9 13.2l6.2-3.4' }),
        svgEl('path', { d: 'M2.8 12.8 9 16.2l6.2-3.4' }),
      );
      break;
    case 'arrow-right':
      s.append(svgEl('path', { d: 'M3 9h11.6M10.4 4.8 14.6 9l-4.2 4.2' }));
      break;
    case 'external':
      s.append(
        svgEl('path', { d: 'M10.4 3.4h4.2v4.2M14.5 3.5 8.5 9.5' }),
        svgEl('path', { d: 'M13.6 10.6v2.7a1.3 1.3 0 0 1-1.3 1.3H4.7a1.3 1.3 0 0 1-1.3-1.3V5.7a1.3 1.3 0 0 1 1.3-1.3h2.7' }),
      );
      break;
    case 'pin':
      s.append(
        svgEl('path', { d: 'M9 15.2s4.7-4.2 4.7-7.8a4.7 4.7 0 1 0-9.4 0c0 3.6 4.7 7.8 4.7 7.8Z' }),
        svgEl('circle', { cx: 9, cy: 7.4, r: 1.6 }),
      );
      break;
    case 'casa':
      s.append(svgEl('path', { d: 'M2.6 8.6 9 3.2l6.4 5.4M4.3 7.4v7.2h9.4V7.4M7.4 14.6v-3.8h3.2v3.8' }));
      break;
    case 'monte':
      s.append(svgEl('path', { d: 'M1.8 14.4 7.2 4.6l3.3 5.7 1.7-2.5 4 6.6H1.8ZM5.5 7.7l1.7 1.5 1.6-1.7' }));
      break;
    case 'cuaderno':
      s.append(svgEl('path', { d: 'M4.4 2.8h8.8a1 1 0 0 1 1 1v10.4a1 1 0 0 1-1 1H4.4V2.8ZM2.9 5.6h2.7M2.9 9h2.7M2.9 12.4h2.7M8 6.2h3.6' }));
      break;
    case 'nabiz':
      s.append(svgEl('path', { d: 'M1.9 9.4h3l1.7-5 2.7 9.2 2.2-6.2 1.2 2h3.4' }));
      break;
    case 'ilce':
      s.append(svgEl('path', { d: 'M5.4 2.4 8 3.3l.9 3.1 3.6 1.9-.3 3.3 2.2 1.8-1.6 2.2-3.3-.5-3 .6L5 12.6l.5-3.5-1.8-2.9 1.7-3.8Z' }));
      break;
    case 'ova':
      s.append(svgEl('path', { d: 'M1.9 7.2h14.2M1.9 7.2 4 14.6M16.1 7.2 14 14.6M7.3 7.2l-.5 7.4M10.7 7.2l.5 7.4M12.2 4.4a1.7 1.7 0 1 1-3.4 0 1.7 1.7 0 0 1 3.4 0Z' }));
      break;
    case 'su':
      s.append(svgEl('path', { d: 'M2.6 6.2c1.4-1.2 2.9-1.2 4.3 0s2.9 1.2 4.3 0 2.9-1.2 4.2 0M2.6 9.8c1.4-1.2 2.9-1.2 4.3 0s2.9 1.2 4.3 0 2.9-1.2 4.2 0M2.6 13.4c1.4-1.2 2.9-1.2 4.3 0s2.9 1.2 4.3 0 2.9-1.2 4.2 0' }));
      break;
    case 'termo':
      s.append(svgEl('path', { d: 'M7.2 10.2V4.3a1.8 1.8 0 0 1 3.6 0v5.9a3.3 3.3 0 1 1-3.6 0ZM9 7v5.6' }));
      break;
    case 'yol':
      s.append(svgEl('path', { d: 'M4.4 15.2c0-4.2 9.2-3.4 9.2-7.6 0-2.4-2.4-3-4.6-3M6.6 2.6 4.6 4.6l2 2' }));
      break;
    case 'check':
      s.append(svgEl('path', { d: 'M3.8 9.6 7.4 13l6.8-8' }));
      break;
    case 'regla':
      s.append(svgEl('path', { d: 'M3 3h12v12H3V3ZM3 7h2.5M3 11h2.5M7 15v-2.5M11 15v-2.5' }));
      break;
  }
  return s;
}

export function headingArrow(deg: number, size = 18): SVGSVGElement {
  const s = makeSvg(size, 'ev-heading-arrow');
  s.style.transform = `rotate(${Math.round(deg)}deg)`;
  s.append(
    svgEl('path', { d: 'M9 2.4 13 14.3 9 11.6 5 14.3 9 2.4Z', fill: 'currentColor', 'fill-opacity': '0.18' }),
  );
  return s;
}

export function weatherIcon(cat: WeatherCategory, size = 26): SVGSVGElement {
  const s = svgEl('svg', {
    width: size,
    height: size,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    'stroke-width': 1.5,
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    'aria-hidden': 'true',
    class: 'ev-weather-icon',
  });
  switch (cat) {
    case 'clear':
      s.append(
        svgEl('circle', { cx: 12, cy: 12, r: 4.5 }),
        svgEl('path', { d: 'M12 2.5v2.4M12 19.1v2.4M2.5 12h2.4M19.1 12h2.4M5.3 5.3l1.7 1.7M17 17l1.7 1.7M18.7 5.3 17 7M7 17l-1.7 1.7' }),
      );
      break;
    case 'partly':
      s.append(
        svgEl('circle', { cx: 9.2, cy: 9.2, r: 3.1 }),
        svgEl('path', { d: 'M9.2 3.2v1.3M3.2 9.2h1.3M5 5l1 1M13.4 5l-1 1' }),
        svgEl('path', { d: 'M8.5 18.2h8.8a3.2 3.2 0 0 0 .3-6.38A4.6 4.6 0 0 0 9 10.6a3.4 3.4 0 0 0-.5 7.6Z', fill: 'var(--ev-surface-solid)' }),
      );
      break;
    case 'cloudy':
      s.append(
        svgEl('path', { d: 'M6 17.6h11.4a3.6 3.6 0 0 0 .35-7.18A5.2 5.2 0 0 0 7.9 9a4 4 0 0 0-1.9 8.6Z' }),
      );
      break;
    case 'fog':
      s.append(
        svgEl('path', { d: 'M4 10h16M3 13.8h18M5.5 17.5h13M6.5 6.8h11' }),
      );
      break;
    case 'drizzle':
      s.append(
        svgEl('path', { d: 'M6.2 14h11a3.1 3.1 0 0 0 .3-6.18A4.6 4.6 0 0 0 8.5 6.5 3.6 3.6 0 0 0 6.2 14Z' }),
        svgEl('path', { d: 'M8.5 17v1.2M12.5 17.8V19M16 17v1.2' }),
      );
      break;
    case 'rain':
      s.append(
        svgEl('path', { d: 'M6.2 13.6h11a3.1 3.1 0 0 0 .3-6.18A4.6 4.6 0 0 0 8.5 6.1 3.6 3.6 0 0 0 6.2 13.6Z' }),
        svgEl('path', { d: 'M8.4 16.4 7.2 19.6M12.4 16.4l-1.2 3.2M16.4 16.4l-1.2 3.2' }),
      );
      break;
    case 'snow':
      s.append(
        svgEl('path', { d: 'M6.2 13.6h11a3.1 3.1 0 0 0 .3-6.18A4.6 4.6 0 0 0 8.5 6.1 3.6 3.6 0 0 0 6.2 13.6Z' }),
        svgEl('circle', { cx: 8.2, cy: 17.8, r: 0.9, fill: 'currentColor', stroke: 'none' }),
        svgEl('circle', { cx: 12.2, cy: 19.1, r: 0.9, fill: 'currentColor', stroke: 'none' }),
        svgEl('circle', { cx: 16.1, cy: 17.5, r: 0.9, fill: 'currentColor', stroke: 'none' }),
      );
      break;
    case 'storm':
      s.append(
        svgEl('path', { d: 'M6.2 13.4h11a3.1 3.1 0 0 0 .3-6.18A4.6 4.6 0 0 0 8.5 6 3.6 3.6 0 0 0 6.2 13.4Z' }),
        svgEl('path', { d: 'M12.8 14.3 9.7 18.6h2.8l-.8 3.2 3.2-4.4H12l.8-3.1Z' }),
      );
      break;
  }
  return s;
}

/** Sekiz köşeli yıldız (çapraz iki kare), oyunun mührü. */
export const starPath = (cx: number, cy: number, r: number): string =>
  `M${Array.from({ length: 16 }, (_, k) => { const a = (k * Math.PI) / 8 - Math.PI / 2, q = k % 2 ? r * 0.765 : r; return `${(cx + q * Math.cos(a)).toFixed(2)} ${(cy + q * Math.sin(a)).toFixed(2)}`; }).join('L')}Z`;
export function starIcon(size = 18, filled = true): SVGSVGElement {
  const s = makeSvg(size, 'ev-star');
  s.append(svgEl('path', { d: starPath(9, 9, 7.6), fill: filled ? 'currentColor' : 'none', 'stroke-width': filled ? 0 : 1.3 }));
  return s;
}
