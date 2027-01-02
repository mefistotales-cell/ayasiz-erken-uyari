import type { Level } from '../../shared/contract';
import { geceAdi, tsi } from '../../shared/zaman.ts';

const TZ = 'Europe/Istanbul', GUN = 86_400_000;
const nfInt = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nf2 = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const dfDay = new Intl.DateTimeFormat('tr-TR', { timeZone: TZ, day: 'numeric', month: 'long' });
const dfDayYear = new Intl.DateTimeFormat('tr-TR', { timeZone: TZ, day: 'numeric', month: 'long', year: 'numeric' });

export const fmtInt = (n: number): string => nfInt.format(n).replace(/^-0$/, '0');
/** Türkçede eksi sıfır yazılmaz; sıcaklıkta gerçek eksi işareti kullanılır. */
export const fmt1 = (n: number): string => nf1.format(n).replace(/^-0,0$/, '0,0').replace('-', '−');
export const fmt2 = (n: number): string => nf2.format(n);
export const derece = (n: number): string => `${fmt1(n)} °C`;
export const yuzde = (n: number): string => `%${fmtInt(Math.round(n))}`;

/** Aramada büyük-küçük harf ve Türkçe imler fark etmez: «Gülek», «gulek», «GÜLEK». */
export const foldText = (s: string): string => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ı/g, 'i').normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();

export function parseIso(iso: string | null | undefined): Date | null {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? null : d;
}
export function fmtTime(iso: string | null | undefined): string | null { const d = parseIso(iso); return d ? tsi(d).slice(11, 16) : null; }
/** «31 Aralık»; yıl farklıysa yılıyla. */
export function fmtDate(iso: string | null | undefined, now = Date.now()): string | null {
  const d = parseIso(iso && /^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T12:00:00+03:00` : iso);
  return d && (Math.abs(now - d.getTime()) < 200 * GUN ? dfDay : dfDayYear).format(d);
}
export function fmtDateTime(iso: string | null | undefined): string | null { const d = parseIso(iso); return d && `${fmtDate(iso)} ${fmtTime(iso)}`; }

export function fmtAge(iso: string | null | undefined, nowMs = Date.now()): string | null {
  const d = parseIso(iso); if (!d) return null;
  const sn = Math.round((nowMs - d.getTime()) / 1000);
  if (sn < -60) return fmtTime(iso);
  if (sn < 60) return 'az önce';
  const dk = Math.floor(sn / 60); if (dk < 60) return `${dk} dk önce`;
  const sa = Math.floor(dk / 60); if (sa < 24) return `${sa} saat önce`;
  const gun = Math.floor(sa / 24); if (gun < 60) return `${gun} gün önce`;
  return gun < 730 ? `${Math.floor(gun / 30.4)} ay önce` : `${Math.floor(gun / 365.25)} yıl önce`;
}
/** «bugün 18:00», «yarın 09:00», «dün 14:35» ya da tarih. */
export function cuando(iso: string, now = new Date()): string {
  const d = parseIso(iso); if (!d) return iso;
  const day = (x: Date) => Date.parse(tsi(x).slice(0, 10)) / GUN, word = ({ '-1': 'dün', '0': 'bugün', '1': 'yarın' } as Record<string, string>)[day(d) - day(now)];
  return word ? `${word} ${fmtTime(iso)}` : fmtDateTime(iso)!;
}
/** Gece tarihi → «bu gece», «yarın gece», «3 Ocak gecesi». */
export function geceYazi(gece: string, now = Date.now()): string {
  const fark = (Date.parse(gece) - Date.parse(geceAdi(now))) / GUN;
  return fark === 0 ? 'bu gece' : fark === 1 ? 'yarın gece' : `${fmtDate(gece, now)} gecesi`;
}
export const ilkBuyuk = (s: string): string => s.charAt(0).toLocaleUpperCase('tr') + s.slice(1);

export function hourDecimal(date = new Date()): number { const t = tsi(date); return Number(t.slice(11, 13)) + Number(t.slice(14, 16)) / 60; }
export function fmtHourClock(hour: number): string {
  const m = Math.round((((hour % 24) + 24) % 24) * 60) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
}

/** Ayaz bülteninin seviye adları. */
export const SEVIYE: Record<Level, string> = { yuksek: 'Yüksek don riski', orta: 'Orta don riski', dusuk: 'Düşük don riski' };
/** Rüzgârın estiği yön. */
export const ruzgarYonu = (deg: number): string => ['kuzeyden', 'kuzeydoğudan', 'doğudan', 'güneydoğudan', 'güneyden', 'güneybatıdan', 'batıdan', 'kuzeybatıdan'][Math.round((((deg % 360) + 360) % 360) / 45) % 8]!;
/** Uçağın gittiği yön. */
export const gidisYonu = (deg: number): string => ['kuzeye', 'kuzeydoğuya', 'doğuya', 'güneydoğuya', 'güneye', 'güneybatıya', 'batıya', 'kuzeybatıya'][Math.round((((deg % 360) + 360) % 360) / 45) % 8]!;

export type WeatherCategory = 'clear' | 'partly' | 'cloudy' | 'fog' | 'drizzle' | 'rain' | 'snow' | 'storm';
const HAVA: Record<number, [string, WeatherCategory]> = {
  0: ['Açık', 'clear'], 1: ['Az bulutlu', 'partly'], 2: ['Parçalı bulutlu', 'partly'], 3: ['Çok bulutlu', 'cloudy'], 45: ['Sisli', 'fog'],
  61: ['Hafif yağmurlu', 'rain'], 63: ['Yağmurlu', 'rain'], 65: ['Kuvvetli yağmurlu', 'rain'], 66: ['Karla karışık yağmurlu', 'snow'],
  71: ['Hafif kar yağışlı', 'snow'], 73: ['Kar yağışlı', 'snow'], 75: ['Yoğun kar yağışlı', 'snow'], 80: ['Hafif sağanak', 'rain'], 81: ['Sağanak', 'rain'], 82: ['Kuvvetli sağanak', 'rain'],
  85: ['Kar sağanağı', 'snow'], 86: ['Kuvvetli kar sağanağı', 'snow'], 95: ['Gök gürültülü sağanak', 'storm'],
};
export function havaYazi(code: number): { label: string; category: WeatherCategory } { const [label, category] = HAVA[code] ?? ['Değişken', 'cloudy']; return { label, category }; }

export const isiGucu = (mw: number): string => (mw < 10 ? 'Isı gücü düşük' : mw < 50 ? 'Isı gücü orta' : mw < 150 ? 'Isı gücü yüksek' : 'Isı gücü çok yüksek');
export const guvenYazi = (c: string): string => ({ high: 'Yüksek', nominal: 'Olağan', low: 'Düşük' })[c.trim().toLowerCase()] ?? c;
