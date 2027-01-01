type Nokta = { lon: number; lat: number };
/** Küre üzerinde km cinsinden uzaklık. */
export function km(a: Nokta, b: Nokta): number {
  const r = Math.PI / 180, s = Math.sin(((b.lat - a.lat) * r) / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(((b.lon - a.lon) * r) / 2) ** 2;
  return 12742 * Math.asin(Math.min(1, Math.sqrt(s)));
}
export function nearest<T extends Nokta>(items: T[], at: Nokta, maxKm = Infinity): { item: T; km: number } | null {
  let item: T | null = null, best = maxKm;
  for (const i of items) { const d = km(at, i); if (d <= best) { best = d; item = i; } }
  return item && { item, km: best };
}
/** Nokta halkalardan birinin içinde mi? */
export function inside({ lon, lat }: Nokta, rings: [number, number][][]): boolean {
  let c = false;
  for (const r of rings) for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [a, b] = r[i]!, [d, e] = r[j]!; if (b > lat !== e > lat && lon < ((d - a) * (lat - b)) / (e - b) + a) c = !c; }
  return c;
}
const YON = ['kuzeyinde', 'kuzeydoğusunda', 'doğusunda', 'güneydoğusunda', 'güneyinde', 'güneybatısında', 'batısında', 'kuzeybatısında'];
/** a noktasından b noktasına bakınca b nerede: «kuzeydoğusunda». */
export function yon(a: Nokta, b: Nokta): string {
  const k = Math.cos((a.lat * Math.PI) / 180), d = (Math.atan2((b.lon - a.lon) * k, b.lat - a.lat) * 180) / Math.PI;
  return YON[Math.round((d + 360) / 45) % 8]!;
}
