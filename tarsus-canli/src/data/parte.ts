import type { Ayaz, Deprem, Feature, Level, Olcum, Yangin, Yer } from '../../shared/contract';
import { km, nearest, yon } from '../game/facts.ts';
import type { AppState } from '../ui/types';
import { cuando, derece, fmt1, fmtAge, fmtInt, geceYazi, ilkBuyuk, isiGucu, yuzde } from '../ui/format.ts';
import { bySeverity } from './vigencia.ts';

/** Haritada yeri olan bir olay: dokununca oraya gidilir. `km` kameranın uzaklığıdır (sahne birimi, 100 m). */
export interface Linea { feature: Feature; title: string; sub: string; when: string; level?: Level; km: number }
export type GrupoId = 'ayaz' | 'olcum' | 'yangin' | 'deprem';
export interface Grupo { id: GrupoId; status: 'loading' | 'ok' | 'partial' | 'stale' | 'error'; head: string; sub: string; level?: Level; lines: Linea[]; more: number }

const MAX = 40;
/** Tahmin yalnız bültenin noktaları içindir; bu uzaklıktan sonra bir köye taşınmaz. */
export const AYAZ_KM = 8;
type Nokta = { lon: number; lat: number };
/** «Yenice yakınında» ya da «Tarsus'un 86 km doğusunda». */
export function konum(yerler: Yer[], p: Nokta): string {
  const y = nearest(yerler, p, 8); if (y) return `${y.item.name} yakınında`;
  const m = yerler.find((x) => x.onem === 3); return m ? `Tarsus'un ${fmtInt(Math.round(km(m, p)))} km ${yon(m, p)}` : '';
}
/** Çizilen gecesi: bu gece risk varsa bu gece, yoksa ileride ilk riskli gece. */
export const onemliGece = (a: Ayaz) => (a.level !== 'dusuk' ? a.geceler[0]! : a.sonraki ?? a.geceler[0]!);
export const ayazCizgi = (a: Ayaz): Linea => { const g = onemliGece(a); return { feature: { kind: 'ayaz', data: a }, title: a.name, sub: `En düşük ${derece(g.enDusukC)} bekleniyor${g.donOlasilik === null ? '' : `, don olasılığı ${yuzde(g.donOlasilik)}`}`, when: geceYazi(g.gece), level: g.level, km: 170 }; };
const sicak = (f: Yangin, title: string, sub: string, when: string): Linea => ({ feature: { kind: 'yangin', data: f }, title, sub, when, km: 90 });
const olcumCizgi = (o: Olcum): Linea => ({ feature: { kind: 'olcum', data: o }, title: `${o.name}, ${derece(o.tempC)}`, sub: [o.nemPct === null ? '' : `Nem ${yuzde(o.nemPct)}`, o.ruzgarKmh === null ? '' : `rüzgâr ${fmtInt(Math.round(o.ruzgarKmh))} km/sa`].filter(Boolean).join(', '), when: fmtAge(o.at) ?? '', km: 70 });

/** Tarsus'ta şu an olanlar, kümelenmiş ve acil olan önde. */
export function parte(s: AppState, now = Date.now()): Grupo[] {
  const make = <T>(id: GrupoId, build: (items: T[]) => Omit<Grupo, 'id' | 'status' | 'more'>): Grupo => {
    const l = s.layers[id], name = { ayaz: 'Don tahmini', olcum: 'İstasyon ölçümleri', yangin: 'Sıcak noktalar', deprem: 'Depremler' }[id];
    if (!l || l.status === 'error') return { id, status: l ? 'error' : 'loading', head: name, sub: l ? 'Kaynak şu an yanıt vermiyor' : 'Yükleniyor…', lines: [], more: 0 };
    const g = build(l.items as T[]), old = l.status === 'stale', gap = l.partial?.text;
    // Bir parçaya bakılamadıysa sıfır "yok" demek değildir
    return { id, status: !old && gap ? 'partial' : l.status, ...g, ...(gap && !l.items.length ? { head: name } : {}), sub: old ? `Eski veri: ${fmtAge(l.updatedAt ?? l.fetchedAt, now)}` : gap ?? g.sub, lines: g.lines.slice(0, MAX), more: Math.max(0, g.lines.length - MAX) };
  };
  return [
    make<Ayaz>('ayaz', (all) => {
      const list = [...all].sort(bySeverity), bu = list.filter((a) => a.level !== 'dusuk'), ileri = list.filter((a) => a.level === 'dusuk' && a.sonraki);
      const soguk = [...all].sort((a, b) => a.geceler[0]!.enDusukC - b.geceler[0]!.enDusukC)[0], gece = soguk ? ilkBuyuk(geceYazi(soguk.geceler[0]!.gece, now)) : 'Bu gece';
      return {
        head: !soguk ? 'Güncel don tahmini yok' : bu.length ? `${gece} ${fmtInt(bu.length)} noktada don riski` : `${gece} don riski düşük`,
        sub: soguk ? `En soğuk beklenen yer ${soguk.name}, ${derece(soguk.geceler[0]!.enDusukC)}` : '',
        level: bu[0]?.level, lines: [...bu, ...ileri].map(ayazCizgi),
      };
    }),
    make<Olcum>('olcum', (all) => {
      const list = [...all].sort((a, b) => a.tempC - b.tempC);
      return { head: list.length ? `Şu an en soğuk ölçüm ${derece(list[0]!.tempC)}` : 'Güncel istasyon ölçümü yok', sub: list.length ? `${list[0]!.name}; ${fmtInt(list.length)} istasyon ölçüyor` : '', lines: list.map(olcumCizgi) };
    }),
    make<Yangin>('yangin', (all) => {
      const list = [...all].sort((a, b) => b.frpMW - a.frpMW);
      return { head: list.length ? `24 saatte ${fmtInt(list.length)} sıcak nokta` : '24 saatte sıcak nokta görülmedi', sub: 'Çevredeki uydu gözlemleri; hepsi yangın değildir', lines: list.map((f) => sicak(f, ilkBuyuk(konum(s.yerler, f)) || 'Sıcak nokta', `${isiGucu(f.frpMW)}, ${fmt1(f.frpMW)} MW`, cuando(f.at, new Date(now)))) };
    }),
    make<Deprem>('deprem', (all) => {
      const list = [...all].sort((a, b) => b.mag - a.mag);
      return { head: list.length ? `10 günde ${fmtInt(list.length)} deprem` : '10 günde deprem kaydı yok', sub: list.length ? `Çevredeki en büyüğü ${fmt1(list[0]!.mag)}` : '',
        lines: list.map((q) => ({ feature: { kind: 'deprem', data: q }, title: `Büyüklük ${fmt1(q.mag)}`, sub: konum(s.yerler, q), when: cuando(q.at, new Date(now)), km: 420 })) };
    }),
  ];
}

/** Bir köyü ya da mahalleyi ilgilendirenler. `unknown`, bakılamayan kaynaklar: onlar yokken "bir şey yok" denemez. */
export function cerca(s: AppState, c: Yer, now = Date.now()): { lines: Linea[]; more: number; unknown: string[]; gap: string; loading: boolean } {
  const { ayaz, yangin, deprem } = s.layers, all = [ayaz, yangin, deprem], uzak = (d: number) => `${fmtInt(Math.max(1, Math.round(d)))} km ötede`;
  const by = <T extends Nokta>(items: T[], max: number) => items.map((i) => ({ i, d: km(c, i) })).filter((x) => x.d <= max).sort((a, b) => a.d - b.d);
  const nokta = ayaz?.status === 'ok' && c.ayazKm <= AYAZ_KM ? ayaz.items.find((a) => a.id === c.ayaz) : undefined;
  const fires = yangin?.status === 'ok' ? by(yangin.items, 25) : [], quakes = deprem?.status === 'ok' ? by(deprem.items, 40) : [];
  return {
    lines: [...(nokta && (nokta.level !== 'dusuk' || nokta.sonraki) ? [{ ...ayazCizgi(nokta), title: nokta.id === c.id ? 'Don tahmini' : `Don tahmini, ${nokta.name}` }] : []),
      ...fires.slice(0, 2).map(({ i, d }) => sicak(i, 'Sıcak nokta', `${isiGucu(i.frpMW)}, ${cuando(i.at, new Date(now))}`, uzak(d))),
      ...quakes.slice(0, 2).map(({ i, d }): Linea => ({ feature: { kind: 'deprem', data: i }, title: `Büyüklük ${fmt1(i.mag)} deprem`, sub: cuando(i.at, new Date(now)), when: uzak(d), km: 420 }))],
    more: Math.max(0, fires.length - 2) + Math.max(0, quakes.length - 2),
    unknown: ['don tahmini', 'sıcak noktalar', 'depremler'].filter((_, i) => all[i] && all[i]!.status !== 'ok'),
    gap: yangin?.status === 'ok' ? yangin.partial?.text ?? '' : '', loading: all.some((l) => !l),
  };
}
