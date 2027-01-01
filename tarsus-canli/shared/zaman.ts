const istanbul = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Istanbul', dateStyle: 'short', timeStyle: 'medium' });
/** TSİ tarih ve saat: 'YYYY-MM-DD HH:mm:ss' */
export const tsi = (t: number | Date): string => istanbul.format(t);
/** Gecenin adı, başladığı günün tarihidir; sabah 09.00'a kadar o gece sürer (TSİ). */
export const geceAdi = (t: number): string => tsi(t - 9 * 3600e3).slice(0, 10);
