import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import type { Yer, Feature, Mahalle } from '../../shared/contract.ts';
import { km, nearest, riqueza, within } from './facts.ts';
import { deal, level, load, MEDALS, MISSIONS, nuevo, stars, visit, type Live } from './index.ts';

const yerler = JSON.parse(readFileSync('public/data/yerler.json', 'utf8')) as Yer[], mahalleler = JSON.parse(readFileSync('public/data/mahalleler.json', 'utf8')) as Mahalle[];
const by = (name: string) => yerler.find((c) => c.name === name)!;
const city = (name: string): Feature => ({ kind: 'yer', data: by(name) });
const hava = [['Madrid', 9], ['Soria', -2], ['Sevilla', 14]].concat(Array.from({ length: 10 }, (_, i) => [`x${i}`, 5])).map(([name, tempC], i) => ({ id: String(i), name, tempC, windKmh: i, lon: by(String(name))?.lon ?? 0, lat: by(String(name))?.lat ?? 0 }));
const live = { yerler, mahalleler, layers: { hava: { status: 'ok', items: hava } } } as unknown as Live;

test('la riqueza de una yer sale de sus datos y respeta los huecos', () => {
  const m = riqueza(by('Madrid'), yerler);
  assert.equal(m.total, by('Madrid').incomeEur! * by('Madrid').pop); assert.equal(m.popRank, 1);
  const top = riqueza(by('Pozuelo de Alarcón'), yerler); assert.equal(top.level, 10); assert.ok(top.above! > 99.9 && top.above! < 100); assert.equal(top.top, true); assert.equal(m.top, false);
  const incomes = yerler.flatMap((c) => c.incomeEur ?? []), low = yerler.find((c) => c.incomeEur === Math.min(...incomes))!;
  assert.deepEqual([riqueza(low, yerler).above, riqueza(low, yerler).level], [0, 1]);
  assert.equal(riqueza(yerler.find((c) => c.incomeEur === null)!, yerler).total, null);
});
test('distancias', () => {
  assert.ok(Math.abs(km(by('Madrid'), by('Barcelona')) - 505) < 8);
  assert.equal(nearest([by('Sevilla'), by('Toledo')], by('Madrid'))!.item.name, 'Toledo');
  assert.equal(nearest([by('Sevilla')], by('Madrid'), 100), null); assert.equal(within([by('Sevilla'), by('Getafe')], by('Madrid'), 50), 1);
});
test('una mahalle nueva cuenta una vez y da estrella', () => {
  const a = visit(nuevo(), city('Gijón'), live);
  assert.deepEqual(a.events.map((e) => e.type), ['mahalle', 'medalla']); assert.equal(stars(a.next), 1);
  const b = visit(a.next, city('Oviedo'), live); assert.equal(b.events.length, 0); assert.equal(b.next.yerler.length, 2); assert.equal(stars(b.next), 1);
});
test('misiones: tres al día, estables, y solo las que se pueden cumplir', () => {
  const d = deal(nuevo(), '2026-12-30', live); assert.equal(d.dia.ids.length, 3); assert.equal(deal(d, '2026-12-30', live), d);
  for (let i = 1; i < 40; i++) for (const id of deal(nuevo(), `2027-02-${i}`, live).dia.ids) assert.ok(MISSIONS.find((m) => m.id === id)!.ready(live), id);
  assert.ok(new Set(Array.from({ length: 40 }, (_, i) => deal(nuevo(), `d${i}`, live).dia.ids.join())).size > 15);
  assert.equal(deal(d, '2026-12-31', live).dia.fecha, '2026-12-31');
});
test('misiones: la que se queda sin objetivo se cambia; lo cumplido y lo que aún no ha contestado se quedan', () => {
  const day = (ids: string[], hechas: string[] = []) => ({ ...nuevo(), dia: { fecha: 'x', ids, hechas } }), none = (l: string) => ({ ...live, layers: { ...live.layers, [l]: { status: 'ok', items: [] } } }) as unknown as Live;
  const p = day(['retraso', 'cumbre', 'rica']); assert.equal(MISSIONS.find((m) => m.id === 'retraso')!.layer, 'trenes');
  assert.equal(deal(p, 'x', live), p);
  const q = deal(p, 'x', none('trenes')).dia; assert.ok(!q.ids.includes('retraso') && q.ids.includes('rica') && q.ids.includes('cumbre')); assert.equal(q.ids.length, 3);
  assert.ok(deal(day(['retraso', 'cumbre', 'rica'], ['retraso']), 'x', none('trenes')).dia.ids.includes('retraso'));
  assert.equal(deal(day(['rica']), 'x', live).dia.ids.length, 3);
});
test('un cuaderno con misiones o medallas que ya no existen se abre sin ellas', () => {
  const old = { ...nuevo(), mahalleler: ['28'], medallas: ['primera', 'vieja'], dia: { fecha: 'x', ids: ['vieja', 'rica'], hechas: ['vieja'] } };
  Object.defineProperty(globalThis, 'localStorage', { value: { getItem: () => JSON.stringify(old) }, configurable: true });
  const p = load(); assert.deepEqual([p.mahalleler, p.medallas, p.dia.ids, p.dia.hechas], [['28'], ['primera'], ['rica'], []]);
  Reflect.deleteProperty(globalThis, 'localStorage');
});
test('la capital más fría vale por el dato del hava o por la yer, y se cumple una vez', () => {
  const p = { ...nuevo(), dia: { fecha: 'x', ids: ['frio', 'rica', 'cumbre'], hechas: [] } };
  assert.equal(visit(p, city('Madrid'), live).next.misiones, 0);
  const s = visit(p, city('Soria'), live); assert.equal(s.next.misiones, 1); assert.equal(visit(s.next, city('Soria'), live).next.misiones, 1);
  assert.equal(visit(p, { kind: 'hava', data: hava[1] } as unknown as Feature, live).next.misiones, 1);
  const r = visit(s.next, city('Pozuelo de Alarcón'), live), c = visit(r.next, { kind: 'nokta', data: { elevationM: 3600, biome: 2, lon: 0, lat: 0, mahalle: null, nearest: null } }, live);
  assert.ok(c.next.medallas.includes('dia') && c.next.medallas.includes('techo')); assert.equal(c.next.dia.hechas.length, 3);
});
test('las misiones de municipio tienen solución en los datos', () => {
  for (const m of MISSIONS.filter((x) => x.group === 'municipio')) { assert.ok(yerler.some((c) => m.done({ kind: 'yer', data: c }, live)), m.id); assert.ok(m.hint(live).length > 10); }
});
test('toda España: 52 mahalleler y todas las medallas de zona', () => {
  let p = nuevo(); for (const c of yerler.filter((x) => x.capital)) p = visit(p, { kind: 'yer', data: c }, live).next;
  assert.equal(p.mahalleler.length, 52); for (const id of ['primera', 'islas', 'norte', 'sur', 'toda']) assert.ok(p.medallas.includes(id), id);
  assert.equal(level(p).name, 'Alpinista'); assert.equal(new Set(MEDALS.map((m) => m.id)).size, MEDALS.length);
});
