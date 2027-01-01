import type { Feature, LayerId, LayerItems, Mahalle, Yer } from '../../shared/contract';
import type { LayerState, ToggleId } from '../ui/types';
import { tsi } from '../../shared/zaman.ts';
import { km } from './facts.ts';

/** Görevlerin sayfadan ihtiyaç duyduğu şeyler. */
export interface Live { layers: LayerState; yerler: Yer[]; mahalleler: Mahalle[] }

export interface Mission {
  id: string; group: 'canli' | 'arazi' | 'yer'; text: string;
  /** İpucu: açılması iyi olan katman ve yardım cümlesi. */
  layer?: ToggleId; hint: (l: Live) => string;
  /** Şu anki veriyle yapılabilir mi? */
  ready: (l: Live) => boolean; done: (f: Feature, l: Live) => boolean;
}

type Id = Exclude<keyof LayerItems, 'hal'>;
const items = <K extends Id>(l: Live, id: K): LayerItems[K][] => { const x = l.layers[id]; return x && x.status !== 'error' ? (x.items as LayerItems[K][]) : []; };
const top = <T>(list: T[], by: (t: T) => number): T | undefined => list.reduce<T | undefined>((a, b) => (a === undefined || by(b) > by(a) ? b : a), undefined);

/** Şu anki havaya göre uçtaki yer; hava yazısına da yerin kendisine de dokunmak sayılır. */
const hava = (id: string, text: string, by: (t: LayerItems['hava']) => number): Mission => ({
  id, group: 'canli', text, layer: 'hava', hint: () => 'Hava katmanını aç, yazan dereceleri ve rüzgârları karşılaştır.',
  ready: (l) => items(l, 'hava').length > 10,
  done: (f, l) => {
    const list = items(l, 'hava'), best = top(list, by); if (!best) return false;
    if (f.kind === 'hava') return by(f.data) >= by(best);
    return f.kind === 'yer' && list.some((t) => by(t) >= by(best) && km(t, f.data) < 1);
  },
});
const point = <K extends Id>(id: string, text: string, layer: K, hint: string, ok: (d: LayerItems[K], all: LayerItems[K][]) => boolean): Mission => ({
  id, group: 'canli', text, layer, hint: () => hint,
  ready: (l) => { const all = items(l, layer); return all.some((d) => ok(d, all)); },
  done: (f, l) => f.kind === layer && ok(f.data as LayerItems[K], items(l, layer)),
});
const nokta = (id: string, text: string, hint: string, ok: (d: Extract<Feature, { kind: 'nokta' }>['data']) => boolean, layer?: ToggleId): Mission => ({ id, group: 'arazi', text, ...(layer ? { layer } : {}), hint: () => hint, ready: () => true, done: (f) => f.kind === 'nokta' && ok(f.data) });
const yer = (id: string, text: string, target: (c: Yer, l: Live) => boolean, hint: (l: Live) => string): Mission => ({ id, group: 'yer', text, layer: 'yerler', hint, ready: (l) => l.yerler.length > 0, done: (f, l) => f.kind === 'yer' && target(f.data, l) });

const koyler = (l: Live) => l.yerler.filter((c) => c.tur === 'koy');
/** Bir ölçüte göre en uçtaki köy. */
const enKoy = (id: string, text: string, by: (c: Yer) => number, hint: (c: Yer) => string): Mission => yer(id, text, (c, l) => c.tur === 'koy' && by(c) >= by(top(koyler(l), by) ?? c), (l) => { const k = top(koyler(l), by); return k ? hint(k) : 'Yer adları yükleniyor.'; });
const bolge = (c: Yer) => (c.rakim > 700 ? 'dağlarda, 700 metrenin üstünde' : c.rakim > 120 ? 'eteklerde' : c.denizKm < 8 ? 'ovada, denize yakın' : 'ovada');

export const MISSIONS: Mission[] = [
  hava('soguk', 'Şu an en soğuk olan yere git', (t) => -t.tempC),
  hava('sicak', 'Şu an en sıcak olan yere git', (t) => t.tempC),
  hava('ruzgar', 'Rüzgârın en sert estiği yere git', (t) => t.windKmh),
  point('ucak', '6.000 metreden yüksekte uçan bir uçak bul', 'ucak', 'Haritadaki uçaklara dokun: kartta yüksekliği yazar.', (d) => d.altM > 6000),
  point('isi', 'Son 24 saatin en güçlü sıcak noktasını bul', 'yangin', 'En büyük işaret en güçlüsüdür.', (d, all) => d.frpMW >= top(all, (x) => x.frpMW)!.frpMW),
  point('sarsinti', 'Son günlerin en büyük depremini bul', 'deprem', 'En geniş halka en büyük depremdir. Haritayı biraz uzaklaştır.', (d, all) => d.mag >= top(all, (x) => x.mag)!.mag),
  point('istasyon', 'Şu an en düşük sıcaklığı ölçen istasyonu bul', 'olcum', 'İstasyonlar ovada, halka biçiminde görünür.', (d, all) => d.tempC <= top(all, (x) => -x.tempC)!.tempC),
  { id: 'don', group: 'canli', text: 'Bu gece en soğuk olması beklenen Ayaz noktasına git', layer: 'ayaz', hint: () => 'Ayaz sekmesindeki liste en soğuktan başlar.', ready: (l) => items(l, 'ayaz').length > 0,
    done: (f, l) => { const e = top(items(l, 'ayaz'), (a) => -a.geceler[0]!.enDusukC); return !!e && (f.kind === 'ayaz' ? f.data.geceler[0]!.enDusukC <= e.geceler[0]!.enDusukC : f.kind === 'yer' && f.data.id === e.id); } },
  nokta('zirve', '2.500 metreden yüksek bir yere dokun', 'Bolkar Dağları ilçenin kuzeybatı ucunda.', (d) => d.elevationM >= 2500),
  nokta('kiyi', 'Deniz seviyesinden en çok 3 metre yüksek bir yere dokun', 'Berdan Çayı\'nın denize vardığı düzlüğe bak.', (d) => d.elevationM <= 3),
  nokta('sulak', 'Bir sulak alana dokun', 'Örtü katmanını aç, kıyıdaki camgöbeği alanlara bak.', (d) => d.biome === 8, 'ortu'),
  nokta('bahce', 'Ovada bir bahçeye dokun', 'Örtü katmanını aç: ovadaki yeşiller bahçe ve ağaçlık.', (d) => d.biome === 6, 'ortu'),
  nokta('orman', 'Toroslarda yüksek orman kuşağına dokun', 'Örtü katmanını aç: koyu yeşil kuşak dağların ortasında.', (d) => d.biome === 4, 'ortu'),
  nokta('maki', 'Makiliğe dokun', 'Örtü katmanını aç: eteklerde, ova ile orman arasında.', (d) => d.biome === 3, 'ortu'),
  enKoy('yuksek', 'En yüksekteki köye git', (c) => c.rakim, (c) => `${c.rakim} metrede, ilçenin ${c.lat > 37.2 ? 'kuzeyinde' : 'ortasında'}.`),
  enKoy('kucuk', 'Haritada en az binası olan köye git', (c) => -c.bina, (c) => `${c.bina} binası var, ${bolge(c)}.`),
  enKoy('uzak', 'İlçe merkezine en uzak köye git', (c) => c.merkezKm, (c) => `Merkeze kuş uçuşu ${Math.round(c.merkezKm)} km, ${bolge(c)}.`),
  enKoy('deniz', 'Denize en yakın köye git', (c) => -c.denizKm, () => 'Kıyıya yaklaş: köy adları yaklaştıkça belirir.'),
  yer('tenha', '100\'den az binası olan bir köye git', (c) => c.tur === 'koy' && c.bina < 100, () => 'Köyün kartı bina sayısını yazar. Arama kutusunda da görünür.'),
  yer('mahalle', 'Şehir merkezinde bir mahalleye git', (c) => c.tur === 'sehir', () => 'Tarsus merkezine yaklaş: mahalle adları belirir.'),
];

export interface Progress { v: 1; yerler: string[]; mahalleler: string[]; misiones: number; medallas: string[]; techo: boolean; dia: { fecha: string; ids: string[]; hechas: string[] } }
export const nuevo = (): Progress => ({ v: 1, yerler: [], mahalleler: [], misiones: 0, medallas: [], techo: false, dia: { fecha: '', ids: [], hechas: [] } });

export const TOPLAM = 180;
export const LEVELS = [
  { at: 0, name: 'Yolcu' }, { at: 4, name: 'Gezgin' }, { at: 12, name: 'Rehber' }, { at: 30, name: 'Kılavuz' }, { at: 60, name: 'Toros yürüyüşçüsü' }, { at: 110, name: 'Kâşif' }, { at: 180, name: 'Tarsus ustası' },
];
/** Her mahalle ve her görev bir yıldız. */
export const stars = (p: Progress): number => p.mahalleler.length + p.misiones;
export function level(p: Progress) { const n = stars(p), i = LEVELS.findLastIndex((l) => n >= l.at); return { index: i, name: LEVELS[i]!.name, next: LEVELS[i + 1] ?? null, stars: n }; }

const say = (p: Progress, l: Live, ok: (c: Yer) => boolean) => l.yerler.filter((c) => c.tur !== 'merkez' && ok(c) && p.mahalleler.includes(c.mah)).length;
export const MEDALS: { id: string; name: string; text: string; got: (p: Progress, l: Live) => boolean }[] = [
  { id: 'ilk', name: 'İlk yıldız', text: 'İlk mahallene git', got: (p) => p.mahalleler.length >= 1 },
  { id: 'gun', name: 'Tam gün', text: 'Bir günün üç görevini de bitir', got: (p) => p.dia.ids.length > 2 && p.dia.hechas.length >= p.dia.ids.length },
  { id: 'sehir', name: 'Çarşı içi', text: 'Merkezin 46 mahallesinin hepsine git', got: (p, l) => say(p, l, (c) => c.tur === 'sehir') >= 46 },
  { id: 'ova', name: 'Ova yolu', text: 'Rakımı 20 metrenin altında 15 köye git', got: (p, l) => say(p, l, (c) => c.tur === 'koy' && c.rakim < 20) >= 15 },
  { id: 'dag', name: 'Dağ yolu', text: '900 metrenin üstünde 8 köye git', got: (p, l) => say(p, l, (c) => c.tur === 'koy' && c.rakim > 900) >= 8 },
  { id: 'zirve', name: 'Bolkar\'ın başı', text: '3.300 metrenin üstünde bir yere dokun', got: (p) => p.techo },
  { id: 'yari', name: 'Yarı yol', text: '90 mahalle ve köye git', got: (p) => p.mahalleler.length >= 90 },
  { id: 'hepsi', name: 'Bütün Tarsus', text: '180 mahalle ve köyün hepsine git', got: (p) => p.mahalleler.length >= TOPLAM },
];

export type GameEvent =
  | { type: 'mahalle'; code: string; name: string; total: number }
  | { type: 'mision'; text: string; left: number }
  | { type: 'medalla'; id: string; name: string; text: string }
  | { type: 'nivel'; name: string };

const hash = (s: string) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); h ^= h >>> 15; h = Math.imul(h, 2246822507); return (h ^ (h >>> 13)) >>> 0; };
/**
 * Günde üç görev, her türden bir tane; veri eksik değilse herkese aynısı.
 * İstendiği kadar çağrılabilir: boşlukları doldurur, hedefi kalmayanı değiştirir. Bitmiş olana dokunmaz.
 */
export function deal(p: Progress, fecha: string, l: Live): Progress {
  const dia = p.dia.fecha === fecha ? p.dia : { fecha, ids: [], hechas: [] };
  // Kayıp: katmanı yanıt vermiş ama görevi karşılayan bir şey yok. Henüz yanıt vermediyse beklenir.
  const lost = (m: Mission) => m.group === 'canli' && !dia.hechas.includes(m.id) && !!l.layers[m.layer as LayerId] && !m.ready(l);
  const ids = (['canli', 'arazi', 'yer'] as const).flatMap((g) => {
    const mine = MISSIONS.find((m) => m.group === g && dia.ids.includes(m.id)); if (mine && !lost(mine)) return mine.id;
    return MISSIONS.filter((m) => m.group === g).sort((a, b) => hash(fecha + a.id) - hash(fecha + b.id)).find((m) => m.ready(l))?.id ?? mine?.id ?? [];
  });
  return dia === p.dia && ids.join() === dia.ids.join() ? p : { ...p, dia: { ...dia, ids } };
}

/** Bir ziyareti işler ve ne kazandırdığını söyler. `p` değişmez. */
export function visit(p: Progress, f: Feature, l: Live): { next: Progress; events: GameEvent[] } {
  const next: Progress = { ...p, dia: { ...p.dia } }, events: GameEvent[] = [];
  if (f.kind === 'yer') {
    if (!p.yerler.includes(f.data.id)) next.yerler = [...p.yerler, f.data.id];
    if (!p.mahalleler.includes(f.data.mah)) {
      next.mahalleler = [...p.mahalleler, f.data.mah];
      events.push({ type: 'mahalle', code: f.data.mah, name: l.mahalleler.find((q) => q.code === f.data.mah)?.name ?? f.data.name, total: next.mahalleler.length });
    }
  }
  if (f.kind === 'nokta' && f.data.elevationM >= 3300) next.techo = true;
  for (const id of p.dia.ids) {
    const m = MISSIONS.find((x) => x.id === id);
    if (!m || next.dia.hechas.includes(id) || !m.done(f, l)) continue;
    next.dia.hechas = [...next.dia.hechas, id]; next.misiones++;
    events.push({ type: 'mision', text: m.text, left: p.dia.ids.length - next.dia.hechas.length });
  }
  for (const m of MEDALS) if (!p.medallas.includes(m.id) && m.got(next, l)) { next.medallas = [...next.medallas, m.id]; events.push({ type: 'medalla', id: m.id, name: m.name, text: m.text }); }
  if (level(next).index > level(p).index) events.push({ type: 'nivel', name: level(next).name });
  return { next, events };
}

const KEY = 'canli-tarsus:defter';
/** Defter yalnız bu tarayıcıda durur. Engelliyse ya da bozuksa hiçbir şeyi bozmadan baştan başlanır. */
export function load(): Progress {
  try {
    const x = JSON.parse(localStorage.getItem(KEY) ?? 'null') as Partial<Progress> | null;
    const list = (v: unknown): string[] => (Array.isArray(v) ? [...new Set(v.filter((i): i is string => typeof i === 'string'))] : []);
    if (x?.v !== 1) return nuevo();
    // Eski bir sürüm artık olmayan görev ya da madalyaları yazmış olabilir
    const known = (v: unknown, of: { id: string }[]) => list(v).filter((id) => of.some((o) => o.id === id));
    return { v: 1, yerler: list(x.yerler), mahalleler: list(x.mahalleler), misiones: Math.max(0, Math.floor(Number(x.misiones)) || 0), medallas: known(x.medallas, MEDALS), techo: x.techo === true, dia: { fecha: String(x.dia?.fecha ?? ''), ids: known(x.dia?.ids, MISSIONS), hechas: known(x.dia?.hechas, MISSIONS) } };
  } catch { return nuevo(); }
}
/** false = tarayıcı kaydetmeye izin vermiyor: oyun sürer, ilerleme kapanınca silinir. */
export function save(p: Progress): boolean { try { localStorage.setItem(KEY, JSON.stringify(p)); return true; } catch { return false; } }
export const today = (now = new Date()): string => tsi(now).slice(0, 10);
