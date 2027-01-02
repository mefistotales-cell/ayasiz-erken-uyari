import { el, setAttr, setClass, setText, svgEl } from './dom';
import { fmtHourClock, hourDecimal } from './format';
import { starPath } from './icons';

/** Pusula: iğne haritayı izler, dokununca kuzeye döner. */
export function createCompass(onNorth: () => void): { element: HTMLElement; turn(az: number): void } {
  const rose = svgEl('g', { class: 'ev-compass-rose' }, svgEl('path', { d: starPath(0, 0, 13), class: 'ev-compass-star' }), svgEl('path', { d: 'M0-15 3.6 0H-3.6Z', class: 'ev-compass-n' }), svgEl('path', { d: 'M0 15 3.6 0H-3.6Z', class: 'ev-compass-s' }));
  const button = el('button', { type: 'button', class: 'ev-tool-btn ev-compass', 'aria-label': 'Kuzeye çevir', title: 'Kuzeye çevir' }, svgEl('svg', { viewBox: '-18 -18 36 36', width: 36, height: 36, 'aria-hidden': 'true' }, rose));
  button.addEventListener('click', onNorth);
  let az = 0;
  return { element: button, turn(a) { if (Math.abs(a - az) > 0.002) { az = a; rose.style.transform = `rotate(${a}rad)`; } } };
}

/** Haritadaki ışığın saati. Veriyi değiştirmez. */
export function createLight(onLight: (l: 'ahora' | number) => void): { element: HTMLElement; update(light: 'ahora' | number): void } {
  const range = el('input', { type: 'range', class: 'ev-light-range', id: 'ev-light', min: '0', max: '23.75', step: '0.25' });
  const time = el('span', { class: 'ev-light-time' }), now = el('button', { type: 'button', class: 'ev-link-btn' }, 'Şimdiye dön');
  const root = el('div', { class: 'ev-light' }, el('label', { for: 'ev-light' }, 'Güneş ışığı'), time, now, range);
  range.addEventListener('input', () => onLight(Number(range.value))); now.addEventListener('click', () => { onLight('ahora'); range.focus(); });
  return { element: root, update(light) {
    const h = light === 'ahora' ? hourDecimal() : light, text = light === 'ahora' ? `şu an, ${fmtHourClock(h)}` : `saat ${fmtHourClock(h)}`;
    setText(time, text); setAttr(range, 'aria-valuetext', text); setClass(root, 'is-manual', light !== 'ahora'); now.hidden = light === 'ahora';
    if (light === 'ahora' || document.activeElement !== range) range.value = String(h);
  } };
}
